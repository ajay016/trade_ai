from datetime import timedelta
from django.utils import timezone
from .account_auto_recovery import read_private
from .account_configuration import runtime_root
from .models import AccountLease, AccountProcess, AccountRuntimeControl, LiveSignalDelivery
from django.core.exceptions import ValidationError
from django.utils.dateparse import parse_datetime


def activities(accounts):
    accounts=list(accounts)
    keys=[a.pk for a in accounts]
    now=timezone.now()
    desired=set(AccountRuntimeControl.objects.filter(account_id__in=keys,desired='running').values_list('pk',flat=True))
    leases=set(AccountLease.objects.filter(account_id__in=keys,expires_at__gt=now).values_list('pk',flat=True))
    processes={p.account_id:p for p in AccountProcess.objects.filter(account_id__in=keys)}
    from django.db.models import Count
    deliveries=dict(LiveSignalDelivery.objects.filter(account_id__in=keys,state='done').values_list('account_id').annotate(n=Count('pk')))
    from django.conf import settings
    from .publisher_setup import reviewed_routes
    path=settings.BASE_DIR.parent/'data/product_platform/telegram_collector/outbox.status.json'
    try:publisher=read_private(path)
    except ValidationError:publisher={}
    stamp=parse_datetime(publisher.get('heartbeat_at','')) if publisher.get('heartbeat_at') else None
    publisher_read_at=timezone.now()
    healthy=(stamp and timezone.is_aware(stamp) and timedelta(0)<=publisher_read_at-stamp<timedelta(seconds=45)
             and publisher.get('state')=='COLLECTING' and isinstance(publisher.get('routes'),dict))
    try:_,routes,_,_=reviewed_routes(keys)
    except ValidationError:routes={}
    published=set((publisher.get('routes') or {}).values()) if healthy else set()
    return {str(a.pk):activity(a,now,a.pk in desired,a.pk in leases,processes.get(a.pk),deliveries.get(a.pk,0),
            routes.get(a.pk,set()),published) for a in accounts}


def activity(account,now,desired,lease,proc,deliveries,routes,published):
    folder=runtime_root()/'workspaces'/str(account.pk)
    def saved(name):
        try:return read_private(folder/name)
        except ValidationError:return {}
    runtime=saved('runtime.json')
    report=saved('controller.json')
    heartbeat=parse_datetime(runtime.get('heartbeat_at','')) if runtime.get('heartbeat_at') else None
    # The worker may publish between the request's initial clock sample and this
    # file read. Compare with the read completion time, not the earlier request
    # time; genuine future/stale heartbeats still fail the same freshness gate.
    read_at=timezone.now()
    fresh=heartbeat and timezone.is_aware(heartbeat) and timedelta(0)<=read_at-heartbeat<timedelta(seconds=45)
    if not desired:state='Disabled'
    elif report.get('execution_paused') and fresh:state='Execution paused'
    elif fresh and lease and runtime.get('state')=='RUNNING':
        state=('No signal route' if not routes else 'Listening for signals' if routes<=published
               else 'Waiting for Telegram publisher')
    elif proc and proc.state in ('BLOCKED','ORPHANED','EXITED'):state='Needs attention'
    else:state='Waiting for worker'
    reasons=report.get('reasons',{})
    return {'state':state,'activated':desired,'heartbeat':heartbeat,'last_error':runtime.get('last_error') or report.get('last_error'),
            'worker_reason':proc.code if proc else None,'last_decision':report.get('last_message_decision') or {},
            'reasons':reasons,'deliveries':deliveries,
            'attempts':report.get('submission_attempts_total',0),'fills':report.get('confirmed_filled_or_closed_total',0)}
