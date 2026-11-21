from decimal import Decimal, InvalidOperation
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404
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
            elif action=='tick':
                from .jobs import tick
                result=tick(limit=100)
                notice=f"Checked {result['days_checked']} daily statements; {result['pending_days']} await broker evidence. {result['errors']} processing errors. No orders or payments were sent."
            elif action=='review':
                accept_review(request.user,int(request.POST.get('review_id','')),request.POST.get('reason',''))
                notice='Statement correction recorded.'
            elif action=='resend':
                from .notifications import resend
                resend(request.user,int(request.POST.get('notice_id','')))
                notice='Email queued for the next enabled billing run. A previous uncertain delivery may already have arrived.'
            else:raise ValidationError('Choose a billing action.')
        except (ValidationError,ValueError) as exc:error='; '.join(exc.messages) if isinstance(exc,ValidationError) else 'Choose a valid statement.'
    return response(request,'billing/maintenance.html',{'title':'Billing processing','error':error,
        'schedule':schedule,'notices':BillingNotice.objects.select_related('invoice__subscription__owner').order_by('-pk')[:20],
        'runs':BillingRun.objects.order_by('-pk')[:10],
        'reviews':ProfitReview.objects.filter(resolved_at__isnull=True).select_related('day__subscription__owner','day__invoice')[:50]},notice,400 if error else 200)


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
    return response(request,'billing/refund.html',{'title':'Record a verified refund','invoice':invoice,'error':error,
        'refunds':invoice.adjustments.order_by('-pk')[:50]},notice,400 if error else 200)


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
            elif request.POST.get('action')=='refresh':
                item=get_object_or_404(sub.package_changes,state__in=('waiting','payment'))
                notice=prepare_change(item.pk).explanation
            else:
                target=get_object_or_404(PackageVersion,pk=request.POST.get('package'),active=True)
                notice=request_change(request.user,sub.pk,target.pk,int(request.POST.get('slots','1'))).explanation
        except ValidationError as exc:
            error='; '.join(exc.messages)
        except ValueError as exc:
            error=str(exc) if str(exc).startswith('This plan allows') else 'Choose a valid account allowance.'
    sub.refresh_from_db()
    return response(request,'billing/change.html',{'title':'Change package','sub':sub,'error':error,
        'offers':PackageVersion.objects.filter(active=True),'change':sub.package_changes.order_by('-pk').first()},notice,400 if error else 200)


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
    return response(request,'billing/activation.html',{'title':'Activate paid customer accounts','invoice':invoice,
        'accounts':TradingAccount.objects.filter(owner=invoice.subscription.owner),'error':error,'results':results},
        'Account activation results are shown below.' if results else '',400 if error else 200)
