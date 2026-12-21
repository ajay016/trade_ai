import os
from decimal import Decimal, InvalidOperation
from django.core.exceptions import ValidationError
from django.http import HttpResponseBadRequest
from portal.tables import paginate_ordered
from django.shortcuts import get_object_or_404, redirect
from django.utils.dateparse import parse_datetime
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods
from .portal import access,response
from .models import Invoice,ProfitReview,BillingRun,Subscription,PackageVersion,BillingNotice
from .adjustments import record_refund,accept_review,release_hold
from .transitions import request_change,prepare_change


@never_cache
@require_http_methods(['GET','POST'])
def maintenance(request):
    from operations.delivery import MODELS, retry_delivery, review_rows
    from .background import control, run_now, status
    denied=access(request,True)
    if denied:return denied
    error='';notice='';schedule=None
    if request.method=='POST':
        try:
            action=request.POST.get('action')
            if action in ('Install','Status','Disable'):
                from .scheduler import configure
                schedule=configure(request.user,action)
                notice=('Automatic billing is enabled while this Windows user is signed in.' if schedule.get('enabled') else 'Automatic billing is not enabled.')
            elif action == 'retry_delivery':
                retry_delivery(request.user, request.POST.get('kind'), request.POST.get('record'))
                notice = 'Delivery queued after owner review.'
            elif action == 'job_control':
                from .job_groups import LABELS
                operation, group = request.POST.get('operation'), request.POST.get('group')
                control(request.user, operation, group)
                subject = LABELS.get(group, 'All background jobs')
                notice = (f'Check requested for {subject.lower()}.' if operation == 'retry'
                          else f'{subject} now use the {operation.capitalize()} scheduler.')
            elif action=='tick':
                result = run_now(request.user)
                notice = f"{len(result['queued'])} Celery checks requested. " if result['queued'] else ""
                if result['status'] != 'NO_LEGACY_JOBS_CLAIMED':
                    notice += f"Checked {result['days_checked']} daily statements. {result['errors']} processing errors."
                else:
                    notice += "Check each job’s last start and success below."
                notice += " No orders or payments were sent."
            elif action=='review':
                accept_review(request.user,int(request.POST.get('review_id','')),request.POST.get('reason',''))
                notice='Statement correction recorded.'
            elif action=='resend':
                from .notifications import resend
                resend(request.user,int(request.POST.get('notice_id','')))
                notice='Email queued for the next enabled billing run. A previous uncertain delivery may already have arrived.'
            else:raise ValidationError('Choose a billing action.')
        except (ValidationError,ValueError) as exc:error='; '.join(exc.messages) if isinstance(exc,ValidationError) else 'Choose a valid statement.'
    sections = {
        'notices': BillingNotice.objects.select_related('invoice__subscription__owner').order_by('-pk'),
        'runs': BillingRun.objects.order_by('-pk'),
        'reviews': ProfitReview.objects.filter(resolved_at__isnull=True).select_related('day__subscription__owner','day__invoice').order_by('pk'),
    }
    context = {'interrupted': []}
    try:
        for kind in MODELS:
            rows, page = paginate_ordered(request, review_rows(kind), prefix=kind + '_delivery_')
            context['interrupted'].append(dict(rows=rows, page=page, kind=kind, title=f'Unconfirmed {kind} deliveries'))
        for name, records in sections.items():
            context[name], context[name+'_page'] = paginate_ordered(request,records,prefix=name+'_')
    except ValueError:
        return HttpResponseBadRequest('Invalid billing page.')
    return response(request,'billing/maintenance.html',{'title':'Billing processing','error':error,
        'schedule':schedule, 'jobs':status(), 'windows_scheduler':os.name == 'nt',
        **context},notice,400 if error else 200)


@never_cache
@require_http_methods(['GET','POST'])
def refund(request,invoice_id):
    denied=access(request,True)
    if denied:return denied
    invoice=get_object_or_404(Invoice.objects.select_related('subscription__owner'),pk=invoice_id)
    error='';notice=''
    if request.method=='POST':
        try:
            if request.POST.get('confirmed')!='on':raise ValidationError('Confirm that you independently verified the external refund.')
            paid=parse_datetime(request.POST.get('refunded_at',''))
            if paid is None:raise ValidationError('Enter the actual refund date and time in UTC.')
            from datetime import timezone as utc
            if paid.tzinfo is None:paid=paid.replace(tzinfo=utc.utc)
            record_refund(request.user,invoice.pk,amount=Decimal(request.POST.get('amount','')),reference=request.POST.get('reference',''),
                reason=request.POST.get('reason',''),refunded_at=paid,revoke_access=request.POST.get('hold')=='on')
            notice='Refund evidence recorded. No money was transferred by this action.'
        except (ValidationError,InvalidOperation) as exc:error='; '.join(exc.messages) if isinstance(exc,ValidationError) else 'Enter a valid refund amount.'
    try:
        refunds, paging = paginate_ordered(request, invoice.adjustments.order_by('-pk'), prefix='refund_')
    except ValueError:
        return HttpResponseBadRequest('Invalid refund page.')
    return response(request,'billing/refund.html',{'title':'Record a verified refund','invoice':invoice,'error':error,
        'refunds':refunds, 'paging':paging},notice,400 if error else 200)


@never_cache
@require_http_methods(['GET','POST'])
def change(request,subscription_id):
    denied=access(request)
    if denied:return denied
    queryset=Subscription.objects.select_related('package','owner')
    if not request.user.is_superuser:queryset=queryset.filter(owner=request.user)
    sub=get_object_or_404(queryset,pk=subscription_id)
    error='';notice=''
    if request.method=='POST':
        try:
            if request.POST.get('action')=='release' and request.user.is_superuser:
                release_hold(request.user,sub.pk,request.POST.get('reason',''));notice='Billing hold released; normal entitlement checks still apply.'
            elif request.POST.get('action') == 'retain_accounts':
                from .downgrade import save_selection
                save_selection(request.user, sub.pk, int(request.POST.get('change_id','')), request.POST.getlist('retained'),
                    page_token=request.POST.get('selection_token',''))
                notice = 'Your account selection was saved.'
            elif request.POST.get('action') == 'keep_and_renew':
                from .transitions import keep_current_and_renew
                bill = keep_current_and_renew(request.user, sub.pk, int(request.POST.get('change_id','')))
                return redirect('billing-invoice' if request.user.is_superuser else 'invoice-checkout', bill.pk)
            elif request.POST.get('action')=='refresh':
                item=get_object_or_404(sub.package_changes,state__in=('waiting','payment'))
                prepare_change(item.pk)
                notice = 'Readiness checked.'
            else:
                target=get_object_or_404(PackageVersion,pk=request.POST.get('package'),active=True)
                slots = int(request.POST.get('slots', sub.slots))
                target.cost(slots)
                if target.pk == sub.package_id and sub.paid_through and not sub.cancelled_at and (
                        target.mode == 'fixed' or target.list_cost(slots) == target.list_cost(sub.slots)):
                    return redirect(f'/users/{sub.owner.public_id}/billing/' if request.user.is_superuser else '/billing/')
                change_item = request_change(request.user, sub.pk, target.pk, slots)
                if request.POST.get('action') == 'select_package' and change_item.state == 'payment':
                    return redirect('invoice-checkout', change_item.invoice_id)
                notice = change_item.explanation
        except ValidationError as exc:
            error='; '.join(exc.messages)
        except ValueError as exc:
            error=str(exc) if str(exc).startswith('This plan allows') else 'Choose a valid account allowance.'
    sub.refresh_from_db()
    changes = sub.package_changes.exclude(state='prepaid_return').order_by('-pk')
    change_item = changes.filter(state__in=('waiting','payment','scheduled')).first() or changes.filter(state='prepaid_switch').first() or changes.first()
    can_keep = bool(change_item and change_item.state in ('waiting','payment') and sub.paid_through
                    and not sub.payment_hold and not changes.filter(state='prepaid_switch').exists())
    if can_keep and change_item.invoice_id:
        bill = change_item.invoice
        can_keep = not (bill.paid_at or bill.review_required or hasattr(bill,'crypto_checkout')
                        or bill.manual_payments.exists() or bill.payment_quotes.exists())
    if change_item and change_item.state == 'waiting' and change_item.explanation.startswith('Your existing monthly access continues until ') and sub.paid_through:
        change_item.explanation = f'Your existing monthly access continues until {sub.paid_through:%d %b %Y at %H:%M UTC}. The new package can begin afterward.'
    from .downgrade import candidates, selection, selection_token, OPEN
    smaller = sub.package_changes.filter(state__in=OPEN, slots__lt=sub.slots).order_by('requested_at', 'pk').first()
    options, retained, selection_page, token = [], [], None, ''
    if smaller:
        accounts = candidates(sub)
        try:
            options, selection_page = paginate_ordered(request,accounts,prefix='account_')
        except ValueError:
            return HttpResponseBadRequest('Invalid account page.')
        retained = selection(smaller, accounts)
        token = selection_token(smaller, options)
    return response(request,'billing/change.html',{'title':'Change package','sub':sub,'error':error,
        'offers':PackageVersion.objects.filter(active=True),'change':change_item,'can_keep':can_keep, 'smaller':smaller, 'options':options, 'retained':retained, 'selection_page':selection_page, 'selection_token':token},notice,400 if error else 200)


@never_cache
@require_http_methods(['GET','POST'])
def activation(request,invoice_id):
    denied=access(request,True)
    if denied:return denied
    invoice=get_object_or_404(Invoice.objects.select_related('subscription__owner'),pk=invoice_id)
    error='';results=[]
    if request.method=='POST':
        try:
            if request.POST.get('confirmed')!='on':raise ValidationError('Confirm that the selected accounts may begin automated trading.')
            from .activation import activate_selected
            results=activate_selected(request.user,invoice.pk,request.POST.getlist('accounts'))
        except ValidationError as exc:error='; '.join(exc.messages)
    from trading.models import TradingAccount
    accounts=list(TradingAccount.objects.filter(owner=invoice.subscription.owner,team_included=False).order_by('label','pk')[:26])
    return response(request,'billing/activation.html',{'title':'Activate paid customer accounts','invoice':invoice,
        'accounts':accounts[:25],'search_accounts':len(accounts)>25,'error':error,'results':results},
        'Account activation results are shown below.' if results else '',400 if error else 200)
