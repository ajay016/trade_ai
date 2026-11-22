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
from .forms import PolicyForm, PackageForm, ProfitPackageForm, TrialForm, MonthlyGraceForm, PaymentForm, SelectionForm, RateForm
from .models import BillingPolicy, PackageVersion, Subscription, Invoice, DailyProfit
from .services import entitlement, extend_trial, subscription_revision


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
            initial['version'] += 1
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
                    if not legacy:
                        terms.update(billing_type='profit_share', mode='bundle')
                    publish_package(request.user, **terms)
                    message = 'Package version published. Existing subscribers keep their terms.'
                else:
                    configure_policy(request.user, **form.cleaned_data)
                    message = 'Trial settings saved.' if section == 'trial' else 'Monthly grace settings saved.'
            except (ValidationError, IntegrityError) as exc:
                form.add_error(None, ' '.join(exc.messages) if isinstance(exc, ValidationError)
                               else 'This package version already exists. Choose a new version.')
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
            initial = dict(form.cleaned_data, version=active.version+1)
            form = ProfitPackageForm(initial=initial,instance=PackageVersion(mode='bundle',billing_type='profit_share'))

    return response(request,'billing/settings.html', {'section':section, 'title':titles[section],
        'settings_form':form, 'active_offer':active,
        'saved_policy':(BillingPolicy.objects.filter(pk=1).first() or BillingPolicy()) if section == 'trial' else None,
        'has_offer':PackageVersion.objects.filter(active=True).exists() if section == 'trial' else None,
        'monthly_count':PackageVersion.objects.filter(active=True,billing_type='monthly').count() if section == 'monthly' else None},
        message,status)


PACKAGE_ACTIONS = {
    'activate': ('Activate', 'Customers will be able to select this package at signup.'),
    'deactivate': ('Deactivate', 'New signups will close. Existing customers keep their agreed terms.'),
    'delete': ('Delete', 'This permanently removes an unused package. A package with customer or billing history must be kept.'),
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
    package = get_object_or_404(PackageVersion, pk=package_id)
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
            choose_plan(request.user,form.cleaned_data['package'].pk,trial=form.cleaned_data['trial'],slots=form.cleaned_data['slots'])
            messages.success(request,'Trial started.' if form.cleaned_data['trial'] else 'Package selected. Payment must be confirmed before paid access begins.')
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
            elif request.POST.get('action')=='invoice':
                try:slots=int(request.POST.get('slots','1'))
                except ValueError:raise ValidationError('Choose a whole account allowance.')
                request_paid_access(request.user,sub.pk,slots)
                result='Invoice prepared. Paid access begins only after payment is verified.'
            elif request.POST.get('action') in ('renewal_invoice', 'open_renewal'):
                from .commercial import request_renewal_invoice
                invoice = request_renewal_invoice(request.user, sub.pk)
                if request.POST['action'] == 'open_renewal':
                    return redirect('billing-invoice', invoice.pk)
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
        from .presentation import invoice_rows, invoice_state
        query=invoice_rows(sub.invoices.all())
        state_filter=request.GET.get('payment','all');kind_filter=request.GET.get('charge','all')
        if state_filter not in ('all','unpaid','paid','review') or kind_filter not in ('all','monthly','profit','joining','package_change'):
            return HttpResponseForbidden('Choose a valid invoice filter.')
        if state_filter=='unpaid':query=query.filter(paid_at__isnull=True,review_required=False)
        elif state_filter=='paid':query=query.filter(paid_at__isnull=False)
        elif state_filter=='review':query=query.filter(review_required=True)
        if kind_filter=='profit':query=query.filter(kind__in=('profit','profit_adjustment'))
        elif kind_filter!='all':query=query.filter(kind=kind_filter)
        try:rows,paging,_=paginate(request,query,{'time':'period_start','amount':'amount'},'-time')
        except ValueError:return HttpResponseForbidden('Invalid table filter.')
        for inv in rows:
            inv.balance=0 if inv.paid_at else inv.remaining
            inv.state_key,inv.state_label=invoice_state(inv)
    from .presentation import billing_summary
    from .models import PackageAccountChoice
    from trading.models import TradingAccount
    capacity_choice = (sub and entitlement(sub)['state'] in ('paid', 'grace') and
                       PackageAccountChoice.objects.filter(account__owner=owner, selected=False).exists() and
                       TradingAccount.objects.filter(owner=owner).count() > sub.slots)
    return response(request,'billing/customer.html',{'title':'Customer billing' if customer_id else 'My billing',
        'billing_summary':billing_summary(owner,viewer=request.user),
        'billing_owner':owner,'capacity_choice':capacity_choice,'sub':sub,'access_state':entitlement(sub) if sub else None,'invoices':rows,
        'trial_revision':subscription_revision(sub) if request.user.is_superuser and sub and sub.trial_end
                        and not owner.ever_paid_at and not sub.paid_through and not sub.profit_started_at else None,
        'paging':paging,'profit_days':sub.profit_days.select_related('invoice').order_by('-day')[:31] if sub else [],'error':error,'rate_form':rate_form,
        'current_rate':current_rate,'scheduled_rate':scheduled_rate},result,400 if error else 200)


@never_cache
@require_http_methods(['GET'])
def invoice_detail(request, invoice_id):
    denied=access(request)
    if denied:return denied
    permitted=Invoice.objects.select_related('subscription__owner','subscription__package')
    if not request.user.is_superuser:permitted=permitted.filter(subscription__owner=request.user)
    invoice=get_object_or_404(permitted,pk=invoice_id)
    from .presentation import invoice_state, billing_summary
    from .payment_providers import get_provider
    from django.conf import settings
    invoice.remaining=payment_balance(invoice)
    state,label=invoice_state(invoice)
    available=False
    if not invoice.paid_at and not invoice.review_required:
        try:
            get_provider(settings.CRYPTO_PROVIDER).configuration()
            available=True
        except ValidationError:pass
    statement = DailyProfit.objects.filter(subscription_id=invoice.subscription_id).defer('evidence')
    if invoice.kind == 'profit_adjustment':
        daily = statement.filter(pk=invoice.correction_day_id).first()
    else:
        daily = statement.filter(invoice=invoice).first() if invoice.kind == 'profit' else None
    positions = statement_positions(request, daily) if daily else {}
    return render(request,'billing/invoice.html',dict(title='Your bill',invoice=invoice,
        remaining=invoice.remaining,state_key=state,state_label=label,
        deadline=invoice.due_at or invoice.access_end,online_payment_available=available,
        daily=daily, **positions,
        billing_summary=billing_summary(invoice.subscription.owner,viewer=request.user),
        receipts=invoice.manual_payments.filter(voided_at__isnull=True).order_by('-paid_at')[:10]))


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
