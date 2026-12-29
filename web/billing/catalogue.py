"""Customer package selection and the owner's custom-plan enquiry inbox."""
from uuid import UUID
from django.templatetags.static import static
from django.contrib import messages
from django import forms
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods
from portal.tables import paginate
from accounts.views import session_denial
from marketing import journey
from trading.models import TradingAccount
from .commercial import choose_plan, request_paid_access, request_renewal_invoice, trial_available
from .customer_access import grant_for
from .models import BillingPolicy, CustomerAccessGrant, PackageVersion, SalesEnquiry, Subscription
from .presentation import current_receipt, first_payment_invoice, payment_progress
from .portal import access
from .public_offers import align_terms
from .transitions import request_change


class AccountCountForm(forms.Form):
    accounts = forms.IntegerField(min_value=1, max_value=1000, label='Accounts needed')


class EnquiryForm(forms.ModelForm):
    class Meta:
        model = SalesEnquiry
        fields = ('accounts', 'message')
        labels = {'accounts':'Accounts needed', 'message':'What do you need?'}
        widgets = {'message':forms.Textarea(attrs={'rows':3, 'maxlength':500})}


def published():
    return PackageVersion.objects.filter(active=True).order_by('billing_type', 'price', 'name', 'pk')


def trial_unavailable_reason(user, sub, policy):
    if user.is_superuser:
        return 'Included with owner access'
    from operations.models import TrialRequest
    decision = TrialRequest.objects.filter(owner=user).values_list('state', flat=True).first()
    if not user.ever_paid_at and decision in ('pending', 'declined'):
        return 'Pending approval' if decision == 'pending' else 'Trial request declined'
    if trial_available(user, sub, policy):
        return ''
    if user.ever_paid_at or (sub and (sub.paid_through or sub.profit_started_at)):
        return 'Unavailable after paid membership'
    if sub and sub.trial_end:
        return 'Trial active' if sub.trial_end > timezone.now() else 'Trial already used'
    return 'Trial unavailable'


def first_invoice_context(sub):
    invoice = first_payment_invoice(sub)
    if not invoice:
        return {}
    package = invoice.billed_package or sub.package
    return {'initial_checkout':invoice, 'initial_package_key':package.catalogue_key or package.pk,
            'initial_name':package.name, 'initial_status':payment_progress(invoice)}


def public_context(request):
    from .public_offers import catalogue
    policy = BillingPolicy.objects.filter(pk=1).first() or BillingPolicy()
    plans = list(published())
    trial_days = policy.trial_days if policy.trial_enabled and plans else None
    # The public homepage and /pricing/ display only published catalogue terms (see public_offers).
    workspace_url = landing(request) if session_denial(request) is None else None
    trial_label = ''
    sub = Subscription.objects.select_related('package').filter(owner=request.user).first() if workspace_url else None
    if workspace_url and trial_days:
        trial_label = trial_unavailable_reason(request.user, sub, policy)
    # Never include tracking parameters or visitor-specific data in a shared URL.
    return {'share_url': request.build_absolute_uri(request.path),
            'share_image': request.build_absolute_uri(static('portal/public/tradehum-share.jpg')),
            'page_title': 'TradeHum · Gold trading across your MT5 accounts.',
            'page_description': 'Manage automated gold trading across your Exness MT5 accounts. Set per-account lot rules and review each trading decision.',
            'workspace_url': workspace_url, 'trial_label': trial_label,
            'active_package_key': sub.active_catalogue_key() if sub else None,
            'choices': [(p, p.effective_price) for p in plans], 'public_catalogue': True,
            'trial_description':policy.trial_description, 'enterprise_description':policy.enterprise_description,
            'trial_account_limit': policy.trial_account_limit, **first_invoice_context(sub), **catalogue(plans, trial_days)}


@never_cache
@require_http_methods(['GET', 'HEAD'])
def pricing(request):
    context = public_context(request)
    trial = f", with a {context['trial_days']}-day free trial" if context['trial_days'] else ''
    context.update(public_page='pricing', page_title='Packages · TradeHum',
                   page_description=f'TradeHum packages: pay for the trading accounts you run. Every feature on every plan{trial}.')
    return render(request, 'billing/pricing.html', context)


@never_cache
@require_http_methods(['GET'])
def select_offer(request, choice):
    request.session.pop('preferred_offer', None)
    if choice not in ('trial', 'sales'):
        try:
            choice = str(UUID(choice))
        except ValueError:
            return HttpResponseBadRequest('Choose an available package.')
        offer = published().filter(pk=choice).first()
        if offer is None:
            messages.info(request, 'That offer is no longer available. Choose a current package.')
            return redirect('public-pricing')
        if session_denial(request) is None:
            sub = Subscription.objects.select_related('package').filter(owner=request.user).first()
            if sub and sub.active_catalogue_key() == (offer.catalogue_key or offer.pk):
                return redirect('/billing/')
    request.session['preferred_offer'] = choice
    return redirect('customer-offers' if session_denial(request) is None else '/login/')


def after_login(request, owner_only=False):
    destination = request.session.pop('payment_result_return', None)
    if destination and not owner_only:
        from django.urls import reverse
        url = reverse('invoice-result', args=[destination['invoice']])
        return url + ('?cancelled=1' if destination['cancelled'] else '')
    if request.session.get('team_generation'):
        from django.urls import reverse
        return reverse('team:home')
    return landing(request, owner_only)


def landing(request, owner_only=False):
    if owner_only:
        return '/admin/'
    if request.session.get('preferred_offer'):
        return '/billing/offers/'
    if not request.user.is_superuser:
        from .trials import pending
        if pending().filter(owner=request.user).exists():
            return '/billing/'
        sub = Subscription.objects.filter(owner=request.user).select_related('package').first()
        from .customer_access import trading_access
        access = trading_access(request.user, sub)
        if access['state'] not in ('paid', 'grace', 'complimentary'):
            if access['state'] == 'expired' and first_payment_invoice(sub):
                return '/billing/'
            return '/billing/offers/'
    return '/overview/'


@never_cache
@require_http_methods(['GET', 'POST'])
def offers(request):
    if request.method == 'POST':
        trial = request.POST.get('package') == 'trial' and not session_denial(request)
        try:
            with transaction.atomic():
                response = _offers(request)
        except Exception:
            # Measure after rollback and preserve the original exception.
            if trial:
                journey.record(request, 'trial_clicked_at', 'trial_error_at')
            raise
        if trial:
            if response.status_code == 302:
                journey.record(request, 'trial_clicked_at')
            else:
                journey.record(request, 'trial_clicked_at', 'trial_error_at')
        return response
    return _offers(request)


def _offers(request):
    denied = access(request)
    if denied:
        return denied
    preview = request.user.is_superuser
    if preview and request.method == 'POST':
        return HttpResponseBadRequest('Customer preview is read-only.')
    subscriptions = Subscription.objects.select_related('package')
    if request.method == 'POST':
        subscriptions = subscriptions.select_for_update(of=('self',))
    sub = subscriptions.filter(owner=request.user).first()
    active = sub.active_package() if sub else None
    active_package_key = (active.catalogue_key or active.pk) if active else None
    current_count = TradingAccount.objects.filter(owner=request.user, team_included=False).count()
    suggested = current_count + 1 if request.GET.get('upgrade') else 1
    data = request.POST if request.method == 'POST' else request.GET
    form = AccountCountForm(data if 'accounts' in data or request.method == 'POST' else {'accounts':suggested})
    policy = BillingPolicy.objects.filter(pk=1).first() or BillingPolicy()
    trial_plan = published().first()
    can_trial = bool(policy.trial_enabled and trial_plan and (preview or trial_available(request.user, sub, policy)))
    preference = request.session.get('preferred_offer')
    if preference and preference != 'sales' and not (can_trial if preference == 'trial' else published().filter(pk=preference).exists()):
        messages.info(request, 'Your selected offer is unavailable. Review the current packages below.')
        request.session.pop('preferred_offer', None)
        preference = None
    choices = []
    paid_monthly = bool(sub and sub.paid_through and sub.package.billing_type == 'monthly')
    open_bill = sub.invoices.filter(kind__in=('monthly','joining'), review_required=False, paid_at__isnull=True).order_by('period_start').first() if sub else None
    current_price = None
    if paid_monthly:
        current_price = sub.package.price if sub.package.mode == 'fixed' else sub.package.list_cost(sub.slots)
    if form.is_valid():
        count = form.cleaned_data['accounts']
        now = timezone.now()
        for offer in published():
            try:
                list_total = offer.list_cost(count)
            except ValueError:
                continue
            offer.card_slots = count
            offer.card_at = now
            if paid_monthly and offer.billing_type == 'monthly':
                offer.same_allowance = offer.mode == 'fixed' or list_total == current_price or ('accounts' not in data and 'upgrade' not in data)
                if offer.pk == sub.package_id and offer.same_allowance and not sub.cancelled_at:
                    offer.card_slots = 1 if offer.mode == 'fixed' else sub.slots
                    offer.card_at = max(now, sub.paid_through)
                elif offer.currency == sub.package.currency and now < sub.paid_through:
                    seats = offer.bundle_size if offer.mode == 'fixed' else ((count + offer.bundle_size - 1) // offer.bundle_size) * offer.bundle_size
                    if list_total < current_price or (list_total == current_price and seats < sub.slots):
                        offer.switch_label = 'Downgrade to'
                        offer.card_at = sub.paid_through
                    elif list_total == current_price and seats == sub.slots:
                        offer.switch_label = 'Resume' if offer.pk == sub.package_id else 'Switch to'
                        offer.card_at = sub.paid_through
                    elif seats >= sub.slots and (list_total > current_price or seats > sub.slots):
                        offer.switch_label = 'Upgrade to'
            total = offer.cost(offer.card_slots, offer.card_at)
            if open_bill and open_bill.billed_package_id == offer.pk and open_bill.amount != total:
                offer.existing_quote = open_bill
            choices.append((offer, total))
        if request.method == 'POST':
            if data.get('package') == 'trial':
                if can_trial:
                    try:
                        choose_plan(request.user, trial_plan.pk, trial=True)
                        request.session.pop('preferred_offer', None)
                        return redirect('/billing/')
                    except ValidationError as exc:
                        form.add_error(None, ' '.join(exc.messages))
                else:
                    form.add_error(None, 'A new trial is unavailable. Choose a paid package.')
            else:
                chosen = next((p for p, _ in choices if str(p.pk) == data.get('package')), None)
                if chosen is None:
                    form.add_error(None, 'Choose a published package that covers the requested accounts.')
                elif active_package_key == (chosen.catalogue_key or chosen.pk):
                    request.session.pop('preferred_offer', None)
                    messages.info(request, 'Your package is active. Manage it in Subscription.')
                    return redirect('/billing/')
                else:
                    try:
                        if sub is None:
                            selected = choose_plan(request.user, chosen.pk, slots=count)
                            invoice = selected.invoices.get(kind='joining' if chosen.billing_type == 'profit_share' else 'monthly')
                        elif sub.package_id == chosen.pk and paid_monthly and chosen.same_allowance and not sub.cancelled_at:
                            invoice = request_renewal_invoice(request.user, sub.pk)
                        elif sub.package_id == chosen.pk and not sub.paid_through and not sub.profit_started_at:
                            invoice = request_paid_access(request.user, sub.pk, count)
                        else:
                            change = request_change(request.user, sub.pk, chosen.pk, count)
                            request.session.pop('preferred_offer', None)
                            if change.state == 'payment' and change.invoice_id:
                                return redirect('invoice-checkout', change.invoice_id)
                            return redirect(f'/billing/subscriptions/{sub.pk}/change/')
                        request.session.pop('preferred_offer', None)
                        return redirect('invoice-checkout', invoice.pk)
                    except PackageVersion.DoesNotExist:
                        form.add_error(None, 'This package is no longer available. Refresh to see current offers.')
                    except (ValueError, ValidationError) as exc:
                        form.add_error(None, ' '.join(exc.messages) if isinstance(exc, ValidationError) else str(exc))
    trial_label = trial_unavailable_reason(request.user, sub, policy)
    profit_offer = next((offer for offer, _ in choices if offer.billing_type == 'profit_share'), None)
    selection = first_invoice_context(sub)
    coverage = {}
    if active and not preview:
        from .customer_access import trading_access
        from django.utils.dateparse import parse_datetime
        access_state = trading_access(request.user, sub)
        until = access_state.get('access_until')
        coverage = {'current_plan': active, 'current_receipt':current_receipt(sub, active),
                    'plan_slots':access_state['slots'], 'plan_active':access_state['state'] == 'paid',
                    'plan_until':parse_datetime(until) if until else None}
    offer_trial = can_trial and not preview and not trial_label
    welcome = (offer_trial and request.user.email_verified_at and not sub and not current_count
               and preference in (None, 'trial') and 'upgrade' not in data
               and not grant_for(request.user, CustomerAccessGrant.FREE))
    response = render(request, 'billing/offers.html', {'title':'Packages' if welcome or coverage or selection else 'Choose a package', 'form':form,
                  'welcome':welcome, 'trial_button_token':journey.button_token(request) if offer_trial else '',
                  'trial_problem':request.method == 'POST' and data.get('package') == 'trial' and form.errors,
                  'active_package_key': active_package_key, **coverage, **selection, 'align':align_terms(profit_offer) if profit_offer else None,
                  'monthly_choices':[(offer, total) for offer, total in choices if offer.billing_type == 'monthly'],
                  'count':form.cleaned_data.get('accounts'), 'sub':sub, 'preview':preview,
                  'trial_account_limit':policy.trial_account_limit, 'trial_description':policy.trial_description,
                  'enterprise_description':policy.enterprise_description,
                  'trial_days':policy.trial_days if policy.trial_enabled and trial_plan else None,
                  'trial_label':trial_label, 'preferred_offer':preference})
    if request.method == 'GET' and 'prefetch' not in (request.headers.get('Sec-Purpose', '') + request.headers.get('Purpose', '')):
        if offer_trial:
            journey.record(request, 'packages_at', 'trial_offered_at')
        else:
            journey.record(request, 'packages_at')
    return response


@never_cache
@require_http_methods(['GET', 'POST'])
def sales(request):
    denied = access(request)
    if denied:
        return denied
    if request.user.is_superuser:
        if request.method == 'POST':
            raw_id = request.POST.get('enquiry', '')
            if not raw_id.isascii() or not raw_id.isdecimal() or len(raw_id) > 18:
                return HttpResponseBadRequest('Choose an enquiry to review.')
            enquiry = get_object_or_404(SalesEnquiry, pk=int(raw_id))
            SalesEnquiry.objects.filter(pk=enquiry.pk, reviewed_at__isnull=True).update(reviewed_at=timezone.now())
            return redirect('sales-enquiries')
        try:
            items, paging, _ = paginate(request, SalesEnquiry.objects.select_related('customer'),
                                        {'date':'created_at'}, '-date')
        except ValueError:
            return HttpResponseBadRequest('Choose a valid enquiry page.')
        return render(request, 'billing/sales.html', {'title':'Sales enquiries',
                      'items':items, 'paging':paging})
    form = EnquiryForm(request.POST if request.method == 'POST' else None)
    pending = SalesEnquiry.objects.filter(customer=request.user, reviewed_at__isnull=True).first()
    if request.method == 'POST' and form.is_valid():
        SalesEnquiry.objects.get_or_create(customer=request.user, reviewed_at__isnull=True,
                                          defaults=form.cleaned_data)
        request.session.pop('preferred_offer', None)
        return redirect('sales-enquiries')
    return render(request, 'billing/sales.html', {'title':'Contact sales', 'form':form, 'pending':pending})
