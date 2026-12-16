from datetime import timedelta
from django.utils import timezone
from .account_auto_recovery import read_private
from .account_configuration import runtime_root
from .models import AccountLease, AccountProcess, AccountRuntimeControl, LiveSignalDelivery
from django.core.exceptions import ValidationError
from django.utils.dateparse import parse_datetime
from .account_messages import health_message


def timestamp(value):
    try:return parse_datetime(value) if isinstance(value,str) else None
    except (ValueError,TypeError,OverflowError):return None


def publisher_snapshot():
    """Use the same collecting heartbeat and stream evidence in the UI and operator report."""
    from django.conf import settings
    path=settings.BASE_DIR.parent/'data/product_platform/telegram_collector/outbox.status.json'
    try:publisher=read_private(path)
    except ValidationError:publisher={}
    stamp=timestamp(publisher.get('heartbeat_at'))
    fresh=bool(stamp and timezone.is_aware(stamp) and timedelta(0)<=timezone.now()-stamp<timedelta(seconds=45))
    healthy=fresh and publisher.get('state')=='COLLECTING' and isinstance(publisher.get('routes'),dict)
    # Stream IDs are positive integers. Strings and booleans are not subscriptions.
    published={value for value in publisher['routes'].values() if type(value) is int and value>0} if healthy else set()
    return publisher, fresh, published


def activities(accounts, *, viewer=None, include_access=True, publisher_status=None):
    accounts=list(accounts)
    keys=[a.pk for a in accounts]
    now=timezone.now()
    from django.db.models import Exists, OuterRef
    from .models import RuntimeControlEvent
    current_resume = RuntimeControlEvent.objects.filter(account_id=OuterRef('pk'), revision=OuterRef('revision'), action='resume')
    controls = {key: (state, revision, resumed) for key, state, revision, resumed in
                AccountRuntimeControl.objects.filter(pk__in=keys).annotate(resumed=Exists(current_resume))
                .values_list('pk', 'desired', 'revision', 'resumed')}
    leases={key:(epoch,status,paired) for key,epoch,status,paired in
            AccountLease.objects.filter(account_id__in=keys,expires_at__gt=now).values_list(
                'pk','epoch','remote_status','account__brokerenrollment__host__hostconnection__worker_id')}
    processes={p.account_id:p for p in AccountProcess.objects.filter(account_id__in=keys)}
    from django.db.models import Count
    deliveries=dict(LiveSignalDelivery.objects.filter(account_id__in=keys,state='done').values_list('account_id').annotate(n=Count('pk')))
    from .publisher_setup import reviewed_routes
    publisher,publisher_fresh,published=publisher_status or publisher_snapshot()
    try:_,routes,_,_=reviewed_routes(keys)
    except ValidationError:routes={}
    results = {}
    for account in accounts:
        key = account.pk
        desired, revision, resumed = controls.get(key, ('stopped', 0, False))
        process = processes.get(key)
        epoch, status, paired = leases.get(key, (None, None, None))
        remote = None
        if paired:
            remote = status if isinstance(status,dict) and status.get('revision') == revision else {}
        result = activity(account, now, desired == 'running', key in leases, None if paired else process, deliveries.get(key, 0),
                          routes.get(key, set()), published, desired_state=desired, expected_epoch=epoch,
                          remote=remote)
        # A blocked observation from the previous worker cannot settle the new request.
        awaiting = (not result['heartbeat_fresh'] if paired else
                    not process or process.revision < revision or process.state in ('STARTING', 'STOPPING'))
        result['resume_pending'] = bool(desired == 'running' and resumed and awaiting)
        if result['state'] == 'Waiting for Telegram publisher':
            result['message'] = 'Your account is connected. New signals are temporarily unavailable. We’ll reconnect automatically.'
            if publisher_fresh and publisher.get('state') == 'WAITING_FOR_GATEWAY':
                result['message'] = 'Your account is connected. Signal delivery is temporarily delayed.'
                count = publisher.get('pending')
                if type(count) is int and count > 0:
                    result['message'] += f' Messages queued: {count}.'
        results[str(key)] = result
    if include_access:
        from .account_access_status import access_status
        for account in accounts:
            result = results[str(account.pk)]
            result['worker_state'] = result['state']
            notice = access_status(account, at=now, viewer=viewer)
            if notice.get('pending_activation'):
                result.update(activated=True, state=notice['title'], message=notice['message'])
            if notice.get('unselected'):
                result['activated'] = False
            result['access_notice'] = notice
            result['partner_feedback'] = account.partner_feedback
            if notice['blocked']:
                # Connectivity is not entry eligibility. Keep the worker evidence
                # separately, but never paint an overdue account as ready to trade.
                result.update(state=notice['title'], message=notice['message'],
                              next_action=notice['action'] or (notice['resume_label'] if notice['can_resume'] else ''),
                              execution_connected=False)
    return results


def activity(account,now,desired,lease,proc,deliveries,routes,published,*,desired_state=None,expected_epoch=None,remote=None):
    folder=runtime_root()/'workspaces'/str(account.pk)
    def saved(name):
        try:return read_private(folder/name)
        except ValidationError:return {}
    runtime=saved('runtime.json') if remote is None else remote
    report=saved('controller.json') if remote is None else {}
    heartbeat=timestamp(runtime.get('heartbeat_at'))
    # The worker may publish between the request's initial clock sample and this
    # file read. Compare with the read completion time, not the earlier request
    # time; genuine future/stale heartbeats still fail the same freshness gate.
    read_at=timezone.now()
    fresh=heartbeat and timezone.is_aware(heartbeat) and timedelta(0)<=read_at-heartbeat<timedelta(seconds=45)
    if expected_epoch is not None:
        fresh=fresh and runtime.get('account_id')==str(account.pk) and type(runtime.get('epoch')) is int and runtime['epoch']==expected_epoch
    if desired_state=='close_only':state='Closing positions only'
    elif not desired:state='Disabled'
    elif fresh and (report.get('execution_paused') or runtime.get('state')=='EXECUTION_PAUSED'):state='Execution paused'
    elif fresh and remote is not None and runtime.get('state') in ('FAILED','STOPPED'):state='Needs attention'
    elif proc and proc.state in ('BLOCKED','ORPHANED','EXITED'):state='Needs attention'
    elif proc and proc.state=='RECOVERING':state='Recovering connection'
    elif proc and proc.state=='RECOVER_WAIT':
        state=('Waiting for gateway' if proc.code=='WAITING_FOR_GATEWAY_RECOVERY' else
               'Waiting for MT5' if proc.code in ('WAITING_FOR_BROKER_RECOVERY','WAITING_FOR_MT5_OBSERVATION') else 'Waiting for recovery')
    elif fresh and runtime.get('state')=='WAITING_FOR_GATEWAY':state='Waiting for gateway'
    elif fresh and (runtime.get('state')=='WAITING_FOR_MT5' or report.get('mode')=='WAITING_FOR_MT5'):state='Waiting for MT5'
    elif fresh and lease and runtime.get('state')=='RUNNING':
        state=('No signal route' if not routes else 'Listening for signals' if routes<=published
               else 'Waiting for Telegram publisher')
    else:state='Waiting for worker'
    reasons=report.get('reasons',{})
    last_error=runtime.get('last_error') or report.get('last_error')
    return {'state':state,'activated':desired,'heartbeat':heartbeat,'last_error':last_error,
            'message':health_message(state,proc.code if proc else None,last_error,bool(fresh)),
            'account_id':str(account.pk),'observed_at':read_at,'requested_state':desired_state or ('running' if desired else 'stopped'),
            'heartbeat_fresh':bool(fresh),'lease_active':lease,'execution_connected':state=='Listening for signals',
            'order_eligibility':'CHECKED_SEPARATELY_PER_SIGNAL',
            'observation_state':runtime.get('state') if fresh else 'unknown',
            'next_action':('Review signal history' if state=='Listening for signals' else
                'Choose Resume trading on this account card' if state in ('Needs attention','Execution paused') else
                'Wait for the automatic read-only recovery result' if state in ('Recovering connection','Waiting for recovery','Waiting for gateway') else
                'We’ll check your MT5 connection again automatically' if state=='Waiting for MT5' else
                'Activate trading when ready' if state=='Disabled' else 'Review account status and recorded reason'),
            'worker_reason':proc.code if proc else None,'last_decision':report.get('last_message_decision') or {},
            'reasons':reasons,'deliveries':deliveries,
            'attempts':report.get('submission_attempts_total',0),'fills':report.get('confirmed_filled_or_closed_total',0)}
