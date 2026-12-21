"""Authenticated billing screens; all writes reuse the audited service layer."""
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.http import HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .commercial import configure_policy, publish_package, choose_plan, record_payment, payment_balance, cancel_subscription, set_customer_rate, calculate_day, request_paid_access, void_partial_payment
from .forms import PolicyForm, PackageForm, ProfitPackageForm, TrialForm, MonthlyGraceForm, MonthlyPlanForm, PaymentForm, SelectionForm, RateForm
from .models import BillingPolicy, PackageVersion, Subscription, Invoice, DailyProfit
from .services import entitlement, extend_trial, subscription_revision
from .commercial import edit_paid_allowance, revise_package


@never_cache
@require_http_methods(['GET', 'POST'])
def edit_package(request, package_id):
    from django.http import Http404
    denied = access(request, True)
    if denied:
        return denied
    try:
        plan = PackageVersion.catalogue_record(package_id)
    except PackageVersion.DoesNotExist:
        raise Http404 from None
    if plan.removed_at:
        raise Http404
    data = request.POST if request.method == 'POST' else None
    if plan.billing_type == 'monthly':
        form = MonthlyPlanForm(data, plan=plan)
    else:
        initial = {key:getattr(plan, key) for key in ProfitPackageForm.Meta.fields}
        form = ProfitPackageForm(data, initial={**initial, 'currency':'USD'},
                                 instance=PackageVersion(mode='bundle', billing_type='profit_share'))
    if request.method == 'POST' and form.is_valid():
        try:
            terms = form.cleaned_data.copy()
            if 'description' not in request.POST:
                terms.pop('description')
            if not any(key in request.POST for key in PackageVersion.DISCOUNT_FIELDS):
                for key in PackageVersion.DISCOUNT_FIELDS:
                    terms.pop(key, None)
            revised = revise_package(request.user, plan.pk, terms)
        except (ValidationError, IntegrityError) as exc:
            form.add_error(None, ' '.join(exc.messages) if isinstance(exc, ValidationError) else 'The package has changed. Reload the catalogue.')
        else:
            messages.success(request, f'{revised.name} saved.')
            return redirect('/packages/')
    return render(request, 'billing/edit_package.html', {'title':'Edit package','plan':plan,'form':form},
                  status=400 if form.errors else 200)


def access(request, root=False):
    from portal.views import allowed
    if not allowed(request):
        return redirect('/login/')
    if root and not request.user.is_superuser:
        return HttpResponseForbidden('Administrator access required.')


def response(request, template, context, result='', status=200):
    if request.headers.get('X-Requested-With')=='XMLHttpRequest':
        from django.template.loader import render_to_string
        return JsonResponse({'html':render_to_string(template,context,request=request),'message':result},status=status)
    if result:
        messages.success(request,result)
    return render(request,template,context,status=status)


@never_cache
@require_http_methods(['GET','POST'])
def settings(request, section=None):
    denied = access(request, True)
    if denied:
        return denied
    legacy = section is None
    posting = request.method == 'POST'
    if legacy:
        section = 'profit' if request.GET.get('type') == 'profit_share' else 'trial'
        if not posting:
            return redirect('profit-settings' if section == 'profit' else 'trial-settings')
        if request.POST.get('action') == 'package':
            section = 'profit' if request.POST.get('billing_type') == 'profit_share' else 'monthly'

    titles = {'trial':'Free trial settings', 'monthly':'Monthly plans', 'profit':'Profit sharing'}
    policy = BillingPolicy.objects.filter(pk=1).first() or BillingPolicy()
    active = PackageVersion.objects.filter(active=True, billing_type='profit_share').first() if section == 'profit' else None
    data = request.POST if posting else None
    if legacy and request.POST.get('action') == 'package':
        form = PackageForm(data)
    elif legacy:
        form = PolicyForm(data, instance=policy)
    elif section == 'profit':
        initial = {}
        if active:
            initial = {key:getattr(active,key) for key in ProfitPackageForm.Meta.fields}
            initial['currency'] = 'USD'
        form = ProfitPackageForm(data, initial=initial, instance=PackageVersion(mode='bundle',billing_type='profit_share'))
    else:
        form = (TrialForm if section == 'trial' else MonthlyGraceForm)(data, instance=policy)

    message = ''
    status = 200
    if posting:
        if legacy and request.POST.get('action') not in ('policy','package'):
            form.add_error(None, 'Unknown billing action.')
            status = 400
        elif form.is_valid():
            try:
                if isinstance(form, PackageForm):
                    terms = dict(form.cleaned_data)
                    if section == 'profit' and active and 'description' not in data:
                        terms['description'] = active.description
                    if not legacy:
                        terms.update(billing_type='profit_share', mode='bundle')
                    if section == 'profit' and active:
                        terms.pop('billing_type', None)
                        revise_package(request.user, active.pk, terms)
                    else:
                        publish_package(request.user, **terms)
                    message = 'Package saved. Existing subscribers keep their terms.'
                else:
                    changes = form.cleaned_data.copy()
                    if 'trial_description' not in data:
                        changes.pop('trial_description', None)
                    configure_policy(request.user, **changes)
                    message = 'Trial settings saved.' if section == 'trial' else 'Monthly grace settings saved.'
            except (ValidationError, IntegrityError) as exc:
                form.add_error(None, ' '.join(exc.messages) if isinstance(exc, ValidationError)
                               else 'Another package already uses that name.')
                status = 400
        else:
            status = 400
        if legacy:
            if status == 400:
                return JsonResponse({'error':'invalid_settings','detail':form.errors.get_json_data()},status=status)
            messages.success(request,message)
            return redirect({'trial':'trial-settings','monthly':'monthly-settings','profit':'profit-settings'}[section])
        if status == 200 and section == 'profit':
            active = PackageVersion.objects.get(active=True,billing_type='profit_share')
            initial = dict(form.cleaned_data, currency='USD')
            form = ProfitPackageForm(initial=initial,instance=PackageVersion(mode='bundle',billing_type='profit_share'))

    return response(request,'billing/settings.html', {'section':section, 'title':titles[section],
        'settings_form':form, 'active_offer':active,
        'saved_policy':(BillingPolicy.objects.filter(pk=1).first() or BillingPolicy()) if section == 'trial' else None,
        'has_offer':PackageVersion.objects.filter(active=True).exists() if section == 'trial' else None,
        'monthly_count':PackageVersion.objects.filter(active=True,billing_type='monthly').count() if section == 'monthly' else None},
        message,status)


@never_cache
@require_http_methods(['GET','POST'])
def enterprise_card(request):
    denied = access(request, True)
    if denied:
        return denied
    policy = BillingPolicy.objects.filter(pk=1).first() or BillingPolicy()
    value = policy.enterprise_description
    error = ''
    if request.method == 'POST':
        value = request.POST.get('enterprise_description', '')
        try:
            configure_policy(request.user, enterprise_description=value)
        except ValidationError as exc:
            error = ' '.join(exc.messages)
        else:
            messages.success(request, 'Enterprise card saved.')
            return redirect('enterprise-card')
    return render(request, 'billing/enterprise_card.html', {'title':'Edit Enterprise card', 'value':value, 'error':error},
                  status=400 if error else 200)


PACKAGE_ACTIONS = {
    'activate': ('Activate', 'Customers will see this package in their panel and can subscribe to it.'),
    'deactivate': ('Deactivate', 'Customers will no longer be able to start a new subscription to this package. Existing customers keep their agreed terms.'),
    'delete': ('Delete', 'Remove this package from the catalogue? Unused packages are permanently deleted. If it has customer history, existing subscriptions and invoices keep their original terms.'),
}


@never_cache
@require_http_methods(['GET','POST'])
def package_action(request, package_id, operation):
    from django.http import Http404
    from .commercial import manage_package
    denied = access(request, True)
    if denied:
        return denied
    if operation not in PACKAGE_ACTIONS:
        raise Http404
    verb, explanation = PACKAGE_ACTIONS[operation]
    if request.method == 'POST':
        try:
            message = manage_package(request.user, package_id, operation)
        except ValidationError as exc:
            error = ' '.join(exc.messages)
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({'error':error}, status=409)
            messages.error(request, error)
        else:
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({'message':message})
            messages.success(request, message)
        return redirect('/packages/')
    try:
        package = PackageVersion.catalogue_record(package_id)
    except PackageVersion.DoesNotExist:
        raise Http404 from None
    return render(request, 'billing/package_action.html', {'title':f'{verb} package',
        'package':package, 'verb':verb, 'explanation':explanation})


@never_cache
@require_http_methods(['GET','POST'])
def choose(request):
    denied=access(request)
    if denied:return denied
    if request.method == 'GET':return redirect('customer-offers')
    if Subscription.objects.filter(owner=request.user).exists():return redirect('/billing/')
    form=SelectionForm(request.POST or None)
    if request.method=='POST' and form.is_valid():
        try:
            chosen = choose_plan(request.user,form.cleaned_data['package'].pk,trial=form.cleaned_data['trial'],slots=form.cleaned_data['slots'])
            if form.cleaned_data['trial']:
                return redirect('/billing/')
            elif chosen.invoices.filter(paid_at__isnull=False, amount=0).exists():
                messages.success(request,'Your offer covers the package. Access is active.')
            else:
                messages.success(request,'Package selected. Payment must be confirmed before paid access begins.')
            return redirect('/billing/')
        except (ValidationError,ValueError) as exc:form.add_error(None,'; '.join(exc.messages) if isinstance(exc,ValidationError) else str(exc))
    policy=BillingPolicy.objects.filter(pk=1).first() or BillingPolicy()
    return render(request,'billing/choose.html',{'title':'Choose your package','selection_form':form,'policy':policy,
        'offers':form.fields['package'].queryset})


@never_cache
@require_http_methods(['GET','POST'])
def customer(request, customer_id=None):
    denied=access(request,customer_id is not None)
    if denied:return denied
    owner=get_object_or_404(get_user_model(),public_id=customer_id) if customer_id else request.user
    # A refresh of another open tab must leave the hosted return for the user.
    if request.method == 'GET' and customer_id is None and request.headers.get('X-Billing-Refresh') != '1':
        returning_invoice = request.session.pop('hosted_checkout_invoice', None)
        if returning_invoice and Invoice.objects.filter(pk=returning_invoice, subscription__owner=owner).exists():
            return redirect('invoice-result', returning_invoice)
    sub=Subscription.objects.select_related('package').filter(owner=owner).first()
    rate_form=RateForm(initial={'rate':sub.share_percent_override if sub else None})
    error=''; result=''
    if request.method=='POST':
        if not sub:return HttpResponseForbidden('No subscription to update.')
        try:
            if request.POST.get('action')=='cancel':
                cancel_subscription(request.user,sub.pk)
                result='Cancellation recorded. Monthly access lasts through the paid cycle; profit-sharing new entries stop.'
            elif request.POST.get('action')=='extend_trial' and request.user.is_superuser:
                with transaction.atomic():
                    trial=Subscription.objects.select_for_update().get(pk=sub.pk)
                    if subscription_revision(trial)!=request.POST.get('expected_revision'):
                        raise ValidationError('The trial changed. Check its current deadline before submitting again.')
                    days=request.POST.get('days','')
                    reason=request.POST.get('reason','').strip()
                    if not days.isdecimal() or not 1 <= int(days) <= 366 or not 1 <= len(reason) <= 300:
                        raise ValidationError('Enter 1 to 366 whole days and a reason of up to 300 characters.')
                    if trial.paid_through or trial.profit_started_at:
                        raise ValidationError('This subscription already has paid access.')
                    updated=extend_trial(request.user,trial.pk,int(days),reason)
                result=updated.trial_end.strftime('Trial extended through %d %b %Y at %H:%M UTC.')
            elif request.POST.get('action') == 'allowance' and request.user.is_superuser:
                edit_paid_allowance(request.user, sub.pk, int(request.POST.get('slots','')),
                                    int(request.POST.get('previous_slots','')), request.POST.get('reason',''))
                result = 'Account allowance saved. The next renewal uses the updated allowance.'
            elif request.POST.get('action') in ('invoice', 'open_first_payment'):
                try:slots=int(request.POST.get('slots','1'))
                except ValueError:raise ValidationError('Choose a whole account allowance.')
                invoice = request_paid_access(request.user,sub.pk,slots)
                if request.POST['action'] == 'open_first_payment':
                    return redirect('invoice-checkout', invoice.pk)
                result='Invoice prepared. Paid access begins only after payment is verified.'
            elif request.POST.get('action') in ('renewal_invoice', 'open_renewal'):
                from .commercial import request_renewal_invoice
                invoice = request_renewal_invoice(request.user, sub.pk, expected_start=request.POST.get('renew_period'))
                if request.POST['action'] == 'open_renewal':
                    return redirect('billing-invoice' if request.user.is_superuser else 'invoice-checkout', invoice.pk)
                result='Renewal bill prepared. Open the bill below to arrange payment.'
            elif request.POST.get('action')=='rate' and request.user.is_superuser:
                rate_form=RateForm(request.POST)
                if rate_form.is_valid():
                    set_customer_rate(request.user,sub.pk,rate_form.cleaned_data['rate']);result='Customer rate scheduled for the next UTC day.' if sub.profit_started_at else 'Customer rate saved.'
                else:error='Enter a percentage from 0 to 100, or leave it blank for the package default.'
            elif request.POST.get('action')=='calculate' and request.user.is_superuser:
                from datetime import date
                try:day=date.fromisoformat(request.POST.get('day',''))
                except ValueError:raise ValidationError('Choose a valid UTC date.')
                calculation=calculate_day(sub.pk,day)
                result='Daily profit calculated.' if calculation.status=='ready' else calculation.explanation
            else:return HttpResponseForbidden('Action unavailable.')
        except (ValidationError,ValueError) as exc:error='; '.join(exc.messages) if isinstance(exc,ValidationError) else str(exc)
        sub.refresh_from_db()
    from portal.tables import paginate
    rows=[];paging=None
    current_rate=None;scheduled_rate=None
    if sub:
        from django.utils import timezone
        from datetime import timezone as utc
        today=timezone.now().astimezone(utc.utc).date()
        current_rate=sub.share_percent_override if sub.share_percent_override is not None else sub.package.share_percent
        change=sub.rate_changes.filter(effective_day__lte=today).order_by('-effective_day').first()
        if change:current_rate=change.rate if change.rate is not None else sub.package.share_percent
        scheduled_rate=sub.rate_changes.filter(effective_day__gt=today).order_by('effective_day').first()
        from .presentation import checkout_status, invoice_rows, invoice_state
        query=invoice_rows(sub.invoices.select_related('billed_package'))
        state_filter=request.GET.get('payment','all');kind_filter=request.GET.get('charge','all')
        if state_filter not in ('all','unpaid','paid','review','withdrawn') or kind_filter not in ('all','monthly','profit','joining','package_change'):
            return HttpResponseForbidden('Choose a valid invoice filter.')
        if state_filter=='unpaid':query=query.filter(paid_at__isnull=True,review_required=False)
        elif state_filter=='paid':query=query.filter(paid_at__isnull=False)
        elif state_filter=='review':
            from django.db.models import Q
            query=query.filter(Q(review_required=True) | Q(checkout_state='review')).exclude(review_reason__in=Invoice.WITHDRAWN_REASONS)
        elif state_filter=='withdrawn':query=query.filter(review_required=True, review_reason__in=Invoice.WITHDRAWN_REASONS)
        if kind_filter=='profit':query=query.filter(kind__in=('profit','profit_adjustment'))
        elif kind_filter!='all':query=query.filter(kind=kind_filter)
        try:rows,paging,_=paginate(request,query,{'time':'period_start','amount':'amount'},'-time')
        except ValueError:return HttpResponseForbidden('Invalid table filter.')
        for inv in rows:
            inv.track_checkout = bool(checkout_status(inv))
            inv.balance=inv.remaining
            inv.state_key,inv.state_label=invoice_state(inv)
    from .presentation import billing_summary
    from .models import PackageAccountChoice
    from trading.models import TradingAccount
    from .models import BillingAudit
    timeline = BillingAudit.objects.filter(subscription=sub) if sub else BillingAudit.objects.none()
    try:
        events, event_pages, _ = paginate(request, timeline, {'date':'recorded_at'}, '-date', prefix='history_')
        days, days_page = (), None
        if sub:
            days, days_page, _ = paginate(request, sub.profit_days.select_related('invoice'), {'day':'day'}, '-day', prefix='profit_')
    except ValueError:
        from django.http import HttpResponseBadRequest
        return HttpResponseBadRequest('Choose a valid history page.')
    for event in events:
        event.caption = event.action.replace('_', ' ').capitalize()
    from .customer_access import trading_access
    from .presentation import current_receipt, first_payment_invoice, subscription_display
    access_state = trading_access(owner, sub) if sub else None
    summary = billing_summary(owner,viewer=request.user)
    initial_invoice = first_payment_invoice(sub)
    before_paid_access = bool(sub and not sub.paid_through and not sub.profit_started_at and not sub.cancelled_at)
    display = subscription_display(sub, access_state, initial_invoice) if sub else {}
    renewal_price = None
    renewal_unit = None
    if sub and sub.package.billing_type == 'monthly' and access_state['state'] in ('paid','grace'):
        try:
            renewal_plan = summary.get('current_package', sub.package)
            price_at = max(timezone.now(), sub.paid_through) if sub.paid_through else timezone.now()
            renewal_unit = renewal_plan.cost(1, price_at)
            renewal_price = renewal_plan.cost(access_state['slots'], price_at)
            quoted = sub.invoices.filter(kind='monthly', paid_at__isnull=True, review_required=False,
                                         period_start=sub.paid_through).first()
            if quoted:
                renewal_price = quoted.amount
        except ValueError:
            # Older subscriptions can exceed a subsequently introduced fixed limit.
            # Keep their invoices accessible without displaying an invalid quote.
            pass
    capacity_choice = (sub and access_state['state'] in ('paid', 'grace') and
                       PackageAccountChoice.objects.filter(account__owner=owner, selected=False).exists() and
                       TradingAccount.objects.filter(owner=owner,team_included=False).count() > access_state['slots'])
    from .trials import requests as trial_requests
    trial_request = trial_requests().filter(owner=owner).first()
    return response(request,'billing/customer.html',{'trial_request':trial_request, 'title':'Customer billing' if customer_id else 'My billing',
        'billing_summary':summary, 'is_billing_overview':True, **display,
        'current_receipt':current_receipt(sub, sub.active_package()) if sub else None,
        'initial_invoice':initial_invoice, 'can_open_first_payment':before_paid_access and not initial_invoice and not sub.payment_hold,
        'billing_owner':owner,'selected_customer':owner if customer_id else None,'events':events,'event_pages':event_pages,
        'free_accounts':TradingAccount.objects.filter(owner=owner,environment='live',team_included=False) if summary.get('complimentary') and owner==request.user else (),
        'free_selected':summary.get('free_selected'),
        'capacity_choice':capacity_choice,'sub':sub,'access_state':access_state,'renewal_price':renewal_price,'renewal_unit':renewal_unit,'invoices':rows,
        'trial_revision':subscription_revision(sub) if request.user.is_superuser and sub and sub.trial_end
                        and not owner.ever_paid_at and not sub.paid_through and not sub.profit_started_at else None,
        'paging':paging,'profit_days':days,'days_page':days_page,'error':error,'rate_form':rate_form,
        'current_rate':current_rate,'scheduled_rate':scheduled_rate},result,400 if error else 200)


@never_cache
@require_http_methods(['GET'])
def invoice_detail(request, invoice_id):
    denied=access(request)
    if denied:return denied
    permitted=Invoice.objects.select_related('subscription__owner','subscription__package')
    if not request.user.is_superuser:permitted=permitted.filter(subscription__owner=request.user)
    from .presentation import checkout_status, invoice_state, billing_summary, confirmed_receipts, with_payment_deadline, payment_progress
    invoice=get_object_or_404(with_payment_deadline(permitted),pk=invoice_id)
    invoice.track_checkout = bool(checkout_status(invoice))
    invoice.remaining=payment_balance(invoice)
    state,label=invoice_state(invoice)
    statement = DailyProfit.objects.filter(subscription_id=invoice.subscription_id).defer('evidence')
    if invoice.kind == 'profit_adjustment':
        daily = statement.filter(pk=invoice.correction_day_id).first()
    else:
        daily = statement.filter(invoice=invoice).first() if invoice.kind == 'profit' else None
    positions = statement_positions(request, daily) if daily else {}
    return render(request,'billing/invoice.html',dict(title='Invoice',invoice=invoice,is_invoice_document=True,
        remaining=invoice.remaining, credited_amount=invoice.amount-invoice.remaining, state_key=state,state_label=label,
        watch_status=payment_progress(invoice),
        deadline=invoice.deadline,
        daily=daily, **positions,
        billing_summary=billing_summary(invoice.subscription.owner,viewer=request.user),
        receipts=confirmed_receipts(invoice)))


@never_cache
@require_http_methods(['GET'])
def daily_report(request, day_id):
    denied=access(request)
    if denied:return denied
    permitted=DailyProfit.objects.select_related('subscription__owner','invoice')
    if not request.user.is_superuser:permitted=permitted.filter(subscription__owner=request.user)
    day=get_object_or_404(permitted.defer('evidence'),pk=day_id)
    return render(request, 'billing/day.html', {
        'title': 'Daily profit details', 'day': day, **statement_positions(request, day),
    })


def statement_positions(request, day):
    from django.core.paginator import Paginator
    from django.db.models import CharField, Func, IntegerField, JSONField, Value
    from django.db.models.functions import Cast
    from portal.tables import page_window
    from trading.models import TradingAccount

    # The saved statement, including archived positions, is the billing source.
    # Fetch only this page from its PostgreSQL JSON array in the recorded order.
    statement = DailyProfit.objects.filter(pk=day.pk)
    count = statement.values_list(Func('evidence', function='jsonb_array_length',
                                       output_field=IntegerField()), flat=True).get()
    page = Paginator(range(count), 10).get_page(request.GET.get('page'))
    if count:
        path = f'$[{page.start_index() - 1} to {page.end_index() - 1}]'
        rows = statement.values_list(Func('evidence', Value(path), function='jsonb_path_query_array',
                                          output_field=JSONField()), flat=True).get()
        accounts = TradingAccount.objects.filter(owner_id=day.subscription.owner_id)
        labels = dict(accounts.annotate(key=Cast('pk', CharField())).filter(
            key__in={row['account'] for row in rows}).values_list('key', 'label'))
        page.object_list = [dict(row, label=labels.get(row['account'], 'Archived account')) for row in rows]
    return {'evidence': page, 'page_numbers': page_window(page.number, page.paginator.num_pages)}


@never_cache
@require_http_methods(['GET','POST'])
def payment(request, invoice_id):
    denied=access(request,True)
    if denied:return denied
    invoice=get_object_or_404(Invoice.objects.select_related('subscription__owner'),pk=invoice_id)
    correcting=request.POST.get('action')=='void'
    form=PaymentForm(request.POST if request.method=='POST' and not correcting else None,initial={'amount':payment_balance(invoice),'currency':invoice.currency})
    result='';status=200;correction_error=''
    if request.method=='POST':
        if correcting:
            try:
                try:receipt_id=int(request.POST.get('payment_id',''))
                except ValueError:raise ValidationError('Choose a receipt from this invoice.')
                receipt=get_object_or_404(invoice.manual_payments,pk=receipt_id)
                void_partial_payment(request.user,receipt.pk,request.POST.get('reason',''))
                result='Partial receipt voided. Its history is retained and the remaining balance is updated.'
                form=PaymentForm(initial={'amount':payment_balance(invoice),'currency':invoice.currency})
            except ValidationError as exc:
                correction_error='; '.join(exc.messages);status=400
        elif form.is_valid():
            values=dict(form.cleaned_data);values.pop('confirmed')
            try:
                record_payment(request.user,invoice.pk,**values)
                invoice.refresh_from_db()
                result='Payment recorded. Invoice paid; account eligibility will be checked automatically.' if invoice.paid_at else 'Partial payment recorded. The remaining amount is still due.'
                form=PaymentForm(initial={'amount':payment_balance(invoice),'currency':invoice.currency})
            except (ValidationError,IntegrityError) as exc:
                form.add_error(None,'; '.join(exc.messages) if isinstance(exc,ValidationError) else 'This payment reference was already recorded. Refresh before retrying.')
                status=400
        else:status=400
    from portal.tables import paginate
    try:receipts,receipt_pages,_=paginate(request,invoice.manual_payments.select_related('actor','voided_by'),{'time':'recorded_at'},'-time',prefix='receipts_')
    except ValueError:return HttpResponseForbidden('Invalid receipt page.')
    return response(request,'billing/payment.html',{'title':'Record payment','invoice':invoice,'payment_form':form,
        'remaining':payment_balance(invoice),'correction_error':correction_error,
        'receipts':receipts,'receipt_pages':receipt_pages},result,status)
