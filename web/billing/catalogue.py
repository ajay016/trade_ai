"""Customer package selection and the owner's custom-plan enquiry inbox."""
from uuid import UUID
from django.contrib import messages
from django import forms
from django.core.exceptions import ValidationError
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods
from portal.tables import paginate
from trading.models import TradingAccount
from .commercial import choose_plan, request_paid_access, trial_available
from .models import BillingPolicy, PackageVersion, SalesEnquiry, Subscription
from .portal import access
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


def public_context():
    policy = BillingPolicy.objects.filter(pk=1).first() or BillingPolicy()
    plans = list(published())
    return {'choices': [(p, p.price) for p in plans], 'public_catalogue': True,
            'trial_days': policy.trial_days if policy.trial_enabled and plans else None}


@require_http_methods(['GET'])
def pricing(request):
    return render(request, 'billing/pricing.html', public_context())


@never_cache
@require_http_methods(['GET'])
def select_offer(request, choice):
    request.session.pop('preferred_offer', None)
    if choice not in ('trial', 'sales'):
        try:
            choice = str(UUID(choice))
        except ValueError:
            return HttpResponseBadRequest('Choose an available package.')
        if not published().filter(pk=choice).exists():
            messages.info(request, 'That offer is no longer available. Choose a current package.')
            return redirect('public-pricing')
    request.session['preferred_offer'] = choice
    return redirect('customer-offers' if request.user.is_authenticated else '/login/')


def landing(request, owner_only=False):
    if owner_only:
        return '/admin/'
    if request.session.get('preferred_offer'):
        return '/billing/offers/'
    if not request.user.is_superuser:
        from .services import entitlement
        sub = Subscription.objects.filter(owner=request.user).select_related('package').first()
        if not sub or entitlement(sub)['state'] not in ('paid', 'grace'):
            return '/billing/offers/'
    return '/overview/'


@never_cache
@require_http_methods(['GET', 'POST'])
def offers(request):
    denied = access(request)
    if denied:
        return denied
    preview = request.user.is_superuser
    if preview and request.method == 'POST':
        return HttpResponseBadRequest('Customer preview is read-only.')
    sub = Subscription.objects.select_related('package').filter(owner=request.user).first()
    current_count = TradingAccount.objects.filter(owner=request.user).count()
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
    if form.is_valid():
        count = form.cleaned_data['accounts']
        for offer in published():
            try:
                total = offer.cost(count)
            except ValueError:
                continue
            choices.append((offer, total))
        if request.method == 'POST':
            if data.get('package') == 'trial':
                if can_trial:
                    try:
                        choose_plan(request.user, trial_plan.pk, trial=True)
                        request.session.pop('preferred_offer', None)
                        messages.success(request, 'Your free trial has started. You can now add a trading account.')
                        return redirect('/accounts/')
                    except ValidationError as exc:
                        form.add_error(None, ' '.join(exc.messages))
                else:
                    form.add_error(None, 'A new trial is unavailable. Choose a paid package.')
            else:
                chosen = next((p for p, _ in choices if str(p.pk) == data.get('package')), None)
                if chosen is None:
                    form.add_error(None, 'Choose a published package that covers the requested accounts.')
                else:
                    try:
                        if sub is None:
                            choose_plan(request.user, chosen.pk, slots=count)
                        elif sub.package_id == chosen.pk and not sub.paid_through and not sub.profit_started_at:
                            request_paid_access(request.user, sub.pk, count)
                        else:
                            request_change(request.user, sub.pk, chosen.pk, count)
                            request.session.pop('preferred_offer', None)
                            return redirect(f'/billing/subscriptions/{sub.pk}/change/')
                        request.session.pop('preferred_offer', None)
                        return redirect('/billing/')
                    except PackageVersion.DoesNotExist:
                        form.add_error(None, 'This package is no longer available. Refresh to see current offers.')
                    except (ValueError, ValidationError) as exc:
                        form.add_error(None, ' '.join(exc.messages) if isinstance(exc, ValidationError) else str(exc))
    trial_label = ''
    if not can_trial:
        if request.user.ever_paid_at:
            trial_label = 'Unavailable after paid membership'
        elif sub and sub.trial_end:
            trial_label = 'Trial active' if sub.trial_end > timezone.now() else 'Trial already used'
        else:
            trial_label = 'Trial unavailable'
    return render(request, 'billing/offers.html', {'title':'Choose a package', 'form':form, 'choices':choices,
                  'count':form.cleaned_data.get('accounts'), 'sub':sub, 'preview':preview,
                  'trial_days':policy.trial_days if policy.trial_enabled and trial_plan else None,
                  'trial_label':trial_label, 'preferred_offer':preference})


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
