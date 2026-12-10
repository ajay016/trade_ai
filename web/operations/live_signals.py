"""Separate live collector transport; replay imports cannot enter this queue."""
from datetime import datetime,timedelta,timezone as utc
import hashlib
import json
import re
import uuid
from django.core.exceptions import ValidationError
from django.conf import settings
from django.db import DatabaseError, transaction
from django.db.models import Count, F
from django.utils import timezone
from trading.models import TradingAccount
from .models import SignalStream,InterpretationBinding,LiveSignalRoute,LiveSignalReceipt,LiveSignalDelivery,LiveSignalRouteChange
from .services import checked_lease,_root


def checked(payload):
    fields={'event_key','message_id','kind','reply_to','reply_to_chat_id','text',
            'published_at','observed_at','edited_at','capture_mode'}
    if not isinstance(payload,dict) or set(payload)!=fields:raise ValidationError('LIVE_ENVELOPE_INVALID')
    try:
        clean=dict(payload,event_key=str(uuid.UUID(payload['event_key'])))
        dates={}
        for name in ('observed_at','published_at','edited_at'):
            value=payload[name]
            if value is None and name!='observed_at':dates[name]=None;continue
            dates[name]=datetime.fromisoformat(value)
            if timezone.is_naive(dates[name]):raise ValueError
        for name,value in dates.items():clean[name]=value.astimezone(utc.utc).isoformat() if value else None
        if dates['observed_at']>timezone.now():raise ValueError
        if dates['published_at'] and dates['published_at']>dates['observed_at']:raise ValueError
        if dates['edited_at'] and (not dates['published_at'] or not dates['published_at']<=dates['edited_at']<=dates['observed_at']):raise ValueError
        if payload['kind'] not in ('new','edit','delete','redact') or payload['capture_mode'] not in ('LIVE_CAPTURE','HISTORICAL_BACKFILL'):raise ValueError
        if payload['kind'] not in ('delete','redact') and not dates['published_at']:raise ValueError
        if payload['kind']=='edit' and not dates['edited_at']:raise ValueError
        if not isinstance(payload['text'],str) or len(payload['text'])>16000:raise ValueError
        if payload['kind'] in ('delete','redact') and payload['text']:raise ValueError
        for name in ('message_id','reply_to','reply_to_chat_id'):
            value=payload[name]
            if value is None and name!='message_id':continue
            if type(value) is not int or not 0<abs(value)<2**63 or name!='reply_to_chat_id' and value<0:raise ValueError
        digest=hashlib.sha256(json.dumps(clean,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    except (ValueError,TypeError,AttributeError,UnicodeError):raise ValidationError('LIVE_ENVELOPE_INVALID') from None
    return clean,digest


@transaction.atomic
def configure_route(actor,stream_id,account_id,enabled=False):
    _root(actor)
    if type(enabled) is not bool:raise ValidationError('LIVE_ROUTE_INVALID')
    stream=SignalStream.objects.select_for_update().get(pk=stream_id)
    account=TradingAccount.objects.get(pk=account_id)
    if account.environment not in ('demo','live'):raise ValidationError('ACCOUNT_MODE_INVALID')
    route=LiveSignalRoute.objects.update_or_create(stream=stream,account=account,
        defaults={'actor':actor,'enabled':enabled})[0]
    LiveSignalRouteChange.objects.create(route=route,actor=actor,enabled=enabled)
    return route


def retire_expired_permission_deliveries(account_id, *, at=None):
    """Finalize untouched deliveries received during a customer's expired approval."""
    now = at or timezone.now()
    return LiveSignalDelivery.objects.filter(
        account_id=account_id, account__owner__is_superuser=False, state='queued', attempts=0,
        account__accountexecutionapproval__expires_at__lte=now,
        receipt__received_at__gte=F('account__accountexecutionapproval__expires_at'),
    ).update(state='done', outcome='TRADING_PERMISSION_EXPIRED', completed_at=now)


@transaction.atomic
def ingest(stream_id,publisher,payload):
    clean,digest=checked(payload)
    stream=SignalStream.objects.select_for_update().get(pk=stream_id)
    # Binding is owner configured, not supplied by a message or collector.
    binding=InterpretationBinding.objects.filter(stream=stream).first()
    if not binding:raise ValidationError('LIVE_STREAM_BINDING_REQUIRED')
    old=LiveSignalReceipt.objects.filter(stream=stream,event_key=clean['event_key']).first()
    if old:
        if old.digest!=digest or str(old.publisher)!=str(publisher):raise ValidationError('LIVE_EVENT_CHANGED')
        return {'status':'ALREADY_RECORDED','sequence':old.sequence,'orders_sent':0}
    stream.live_sequence+=1;stream.save(update_fields=['live_sequence'])
    receipt=LiveSignalReceipt.objects.create(stream=stream,sequence=stream.live_sequence,
        event_key=clean['event_key'],publisher=publisher,payload=clean,digest=digest,
        provider=binding.provider,chat_id=binding.chat_id)
    targets=LiveSignalRoute.objects.filter(stream=stream,enabled=True,account__environment__in=('demo','live'),
        account__owner__is_active=True,account__accountruntimecontrol__desired='running')
    batch=[];count=0
    wake_accounts=[]
    for account_id, owner, expiry in targets.values_list(
            'account_id', 'account__owner__is_superuser', 'account__accountexecutionapproval__expires_at'
    ).iterator(chunk_size=300):
        delivery = LiveSignalDelivery(receipt=receipt, account_id=account_id)
        if not owner and expiry is not None and expiry <= receipt.received_at:
            delivery.state = 'done'
            delivery.outcome = 'TRADING_PERMISSION_EXPIRED'
            delivery.completed_at = receipt.received_at
        else:
            wake_accounts.append(account_id)
        batch.append(delivery)
        count += 1
        if len(batch)==300:LiveSignalDelivery.objects.bulk_create(batch);batch=[]
    if batch:LiveSignalDelivery.objects.bulk_create(batch)
    from worker_gateway.signal_wakeup import notify
    transaction.on_commit(lambda: notify(wake_accounts))
    return {'status':'LIVE_RECEIPT_RECORDED','sequence':receipt.sequence,'deliveries':count,'orders_sent':0}


@transaction.atomic
def claim(account_id,worker,epoch,*,at=None):
    now=at or timezone.now()
    if type(epoch) is not int or epoch<1 or timezone.is_naive(now):raise ValidationError('LIVE_LEASE_INVALID')
    account = TradingAccount.objects.select_for_update().get(pk=account_id)
    lease=checked_lease(account_id,worker,epoch,now)
    # Preserve committed arrival order within each stream. A busy predecessor
    # cannot be bypassed by a later CLOSE or new entry from that stream.
    row=LiveSignalDelivery.objects.select_related('receipt__stream').filter(account_id=account_id).exclude(state='done').order_by('receipt_id').first()
    if row is None:return {'status':'EMPTY','orders_sent':0}
    if row.state not in ('queued','claimed'):raise ValidationError('LIVE_DELIVERY_STATE_INVALID')
    if row.lease_until and row.lease_until>now:return {'status':'BUSY','orders_sent':0}
    extra = {}
    mode = settings.SIGNAL_FALLBACK_MODE
    # Older deployments explicitly enrolled demo accounts only. Preserve that grant
    # and its wire format until the operator configures the shared execute mode.
    legacy_demo = (mode == "demo" and account.environment == "demo"
                   and str(account.pk) in settings.SIGNAL_FALLBACK_DEMO_ACCOUNTS)
    enrolled = mode == "execute" and (
        "*" in settings.SIGNAL_FALLBACK_ACCOUNTS or str(account.pk) in settings.SIGNAL_FALLBACK_ACCOUNTS)
    if row.attempts == 0 and (enrolled or legacy_demo):
        try:
            with transaction.atomic():
                from .fallback_service import fallback_delivery
                extra = fallback_delivery(row.receipt, now)
                if extra and legacy_demo:
                    extra = {"demo_fallback": extra["fallback_proposal"]}
        except (DatabaseError, ImportError, ValueError, TypeError, KeyError, ArithmeticError):
            # Even a missing observer table must leave the original delivery usable.
            import logging
            logging.getLogger(__name__).warning("Interpretation unavailable; delivering original receipt")
            extra = {}
        if extra is None:
            # No lease is taken. Heartbeats and position management continue;
            # a newer receipt ends this wait on the next poll.
            return {'status':'EMPTY','orders_sent':0}
    row.state='claimed';row.worker=worker;row.epoch=epoch;row.token=uuid.uuid4()
    row.lease_until=min(lease.expires_at,now+timedelta(seconds=30));row.attempts+=1;row.save()
    if not row.receipt.provider or not row.receipt.chat_id:raise ValidationError('LIVE_RECEIPT_BINDING_MISSING')
    return {'status':'CLAIMED','delivery':row.pk,'token':str(row.token),'account_id':str(account_id),
        'stream_id':row.receipt.stream_id,'sequence':row.receipt.sequence,'digest':row.receipt.digest,
        'provider':row.receipt.provider,'chat_id':row.receipt.chat_id,'payload':row.receipt.payload,
        'server_received_at':row.receipt.received_at.isoformat(),'gateway_claimed_at':now.isoformat(),'lease_until':row.lease_until.isoformat(),
        'orders_sent':0, **extra}


@transaction.atomic
def acknowledge(account_id,worker,epoch,delivery,token,outcome,*,decision=None,at=None):
    now=at or timezone.now()
    if type(epoch) is not int or epoch<1 or type(delivery) is not int or delivery<1 or timezone.is_naive(now):raise ValidationError('LIVE_ACK_INVALID')
    if not isinstance(outcome,str) or not re.fullmatch('[A-Z][A-Z0-9_]{0,63}',outcome):raise ValidationError('LIVE_ACK_INVALID')
    TradingAccount.objects.select_for_update().get(pk=account_id)
    checked_lease(account_id,worker,epoch,now)
    row=LiveSignalDelivery.objects.select_for_update().filter(pk=delivery,account_id=account_id).first()
    if row is None or str(row.worker)!=str(worker) or row.epoch!=epoch or str(row.token)!=str(token):raise ValidationError('LIVE_ACK_SCOPE_INVALID')
    if row.state=='done':
        if row.outcome!=outcome:raise ValidationError('LIVE_ACK_CHANGED')
        return {'status':'ALREADY_ACKNOWLEDGED','orders_sent':0}
    if row.state!='claimed' or not row.lease_until or row.lease_until<=now:raise ValidationError('LIVE_ACK_EXPIRED')
    if decision:
        def code(value):
            return isinstance(value,str) and re.fullmatch('[A-Z][A-Z0-9_]{0,95}',value)
        def attempt_stamp(leg):
            if 'attempted_at' not in leg:return True
            value=leg['attempted_at']
            if not isinstance(value,str) or len(value)>40:return False
            try:return timezone.is_aware(datetime.fromisoformat(value))
            except ValueError:return False
        if (not isinstance(decision,dict) or set(decision)!={'revision','outcome','reason','legs','management'}
                or not isinstance(decision['revision'],str) or not re.fullmatch('[a-f0-9]{64}',decision['revision'])
                or not code(decision['outcome']) or decision['reason']!='' and not code(decision['reason'])
                or not isinstance(decision['legs'],list) or len(decision['legs'])>3
                or not isinstance(decision['management'],list) or len(decision['management'])>100
                or not all(code(c) for c in decision['management'])
                or not all(isinstance(leg,dict) and set(leg) in ({'allocation','order','state'},{'allocation','order','state','attempted_at'}) and attempt_stamp(leg)
                           and type(leg['allocation']) is int and leg['allocation'] in (1,2,3) and code(leg['state'])
                           and type(leg['order']) is int and leg['order']>=0 for leg in decision['legs'])):
            raise ValidationError('LIVE_DECISION_INVALID')
        row.decision=decision
    row.state='done';row.outcome=outcome;row.completed_at=now;row.lease_until=None;row.save()
    # This acknowledges processing, never claims that the broker filled a trade.
    return {'status':'PROCESSING_ACKNOWLEDGED','orders_sent':0}


def status(account_id):
    from .models import AccountRuntimeControl
    from django.conf import settings
    counts={row['state']:row['count'] for row in LiveSignalDelivery.objects.filter(account_id=account_id).values('state').annotate(count=Count('pk'))}
    return dict(account_id=str(account_id),transport_enabled=settings.LIVE_SIGNALS_ENABLED,
        active_routes=LiveSignalRoute.objects.filter(account_id=account_id,enabled=True).count(),
        queued=counts.get('queued',0),claimed=counts.get('claimed',0),processed=counts.get('done',0),
        orders_enabled=False,execution_launcher='ACCOUNT_WORKER_REQUESTED' if AccountRuntimeControl.objects.filter(pk=account_id,desired='running').exists() else 'DISABLED',
        interpretation='PROCESSING_ACKNOWLEDGEMENT_IS_NOT_A_BROKER_FILL')
