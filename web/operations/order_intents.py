"""Order-intent persistence exercised only with injected rehearsal outcomes.

No MT5 import or submit function exists here. The production adapter still needs
fresh risk/entitlement checks and evidence from the correct bound terminal.
"""
from decimal import Decimal,InvalidOperation
from datetime import datetime
import hashlib
import json
import uuid
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from trading.models import TradingAccount
from .models import AccountOrderIntent,OrderIntentEvent,InterpretationResult
from .services import _root,checked_lease


def checked_time(value=None):
    now=value or timezone.now()
    if timezone.is_naive(now):raise ValidationError('Aware time required')
    return now


def change(row,state,code,evidence=None):
    row.state=state;row.code=code;row.save()
    OrderIntentEvent.objects.create(intent=row,state=state,code=code,
        attempt_token=row.attempt_token,evidence=evidence or {})


@transaction.atomic
def record_rehearsal(actor,account_id,source_id,request_key,allocation,operation,request,valid_until):
    _root(actor)
    if not isinstance(valid_until,datetime):raise ValidationError('An explicit deadline is required')
    checked_time(valid_until)
    account=TradingAccount.objects.select_for_update().get(pk=account_id)
    source=InterpretationResult.objects.get(pk=source_id,interpretation__account_id=account_id)
    if account.environment!='demo' or type(allocation) is not int or allocation not in (1,2):
        raise ValidationError('Demo account and allocation 1 or 2 required')
    if not isinstance(operation,str) or operation not in {'entry','modify','close','cancel'} or not isinstance(request,dict):
        raise ValidationError('Unsupported rehearsal request')
    if set(request)!={'symbol','side','volume','sl','tp','ticket'}:
        raise ValidationError('Exact bounded request fields required')
    if (not isinstance(request['symbol'],str) or not 1<=len(request['symbol'])<=32
        or request['side'] not in ('BUY','SELL')):raise ValidationError('Invalid symbol or side')
    for key in ('volume','sl','tp'):
        value=request[key]
        try:
            if not isinstance(value,str) or len(value)>30 or not Decimal(value).is_finite() or Decimal(value)<=0:
                raise ValidationError('Positive finite decimal strings required')
        except InvalidOperation:raise ValidationError('Invalid decimal') from None
    ticket=request['ticket']
    if operation=='entry' and ticket is not None or operation!='entry' and (type(ticket) is not int or not 0<ticket<2**63):
        raise ValidationError('Existing-position actions need an explicit ticket')
    key=uuid.UUID(str(request_key))
    digest=hashlib.sha256(json.dumps([str(source.pk),allocation,operation,request,valid_until.isoformat()],sort_keys=True).encode()).hexdigest()
    previous=AccountOrderIntent.objects.filter(account=account,request_key=key).first()
    # A caller generating a new request UUID must not duplicate the same signal
    # effect. Basket modifications are distinguished by their explicit ticket.
    semantic=hashlib.sha256(json.dumps([source.pk,allocation,operation,ticket]).encode()).hexdigest()
    previous=previous or AccountOrderIntent.objects.filter(account=account,semantic_key=semantic).first()
    if previous:
        if previous.digest!=digest:raise ValidationError('Idempotency key reused with different request')
        return previous
    row=AccountOrderIntent.objects.create(account=account,source=source,request_key=key,allocation=allocation,
        operation=operation,request=request,digest=digest,semantic_key=semantic,valid_until=valid_until)
    change(row,'queued','REHEARSAL_INTENT_RECORDED')
    return row


def locked(intent_id,account_id,worker,epoch,now):
    TradingAccount.objects.select_for_update().get(pk=account_id)
    checked_lease(account_id,worker,epoch,now)
    row=AccountOrderIntent.objects.select_for_update().get(pk=intent_id,account_id=account_id)
    if not row.rehearsal:raise ValidationError('Real account adapter is not connected')
    return row


@transaction.atomic
def begin_rehearsal(intent_id,account_id,worker,epoch,*,at=None):
    now=checked_time(at);row=locked(intent_id,account_id,worker,epoch,now)
    if row.state not in {'queued','no_send'}:return None
    if row.valid_until<=now:
        change(row,'expired','EXPIRED_WITHOUT_SEND');return None
    if row.attempts>=3:
        change(row,'failed','NO_SEND_RETRY_LIMIT');return None
    # Unknown submissions block only their account. This is not a global halt.
    if AccountOrderIntent.objects.filter(account_id=account_id,state__in=['submitting','unknown']).exclude(pk=row.pk).exists():
        return None
    row.worker=uuid.UUID(str(worker));row.epoch=epoch;row.attempt_token=uuid.uuid4();row.attempts+=1
    change(row,'submitting','REHEARSAL_SUBMISSION_STARTED')
    return {'intent':str(row.pk),'account':str(account_id),'attempt':str(row.attempt_token),'digest':row.digest,
            'request':row.request,'orders_enabled':False}


@transaction.atomic
def finish_rehearsal(intent_id,account_id,worker,epoch,token,outcome,*,at=None):
    now=checked_time(at);row=locked(intent_id,account_id,worker,epoch,now)
    codes={'confirmed':'REHEARSAL_BROKER_CONFIRMED','no_send':'REHEARSAL_DEFINITIVE_NO_SEND',
           'unknown':'REHEARSAL_ACK_UNKNOWN'}
    if outcome not in codes:raise ValidationError('Typed outcome required')
    if str(row.attempt_token)!=str(token) or str(row.worker)!=str(worker) or row.epoch!=epoch:
        raise ValidationError('Stale or wrong-account submission result')
    if row.state==outcome:return row
    if row.state!='submitting':raise ValidationError('No matching submission to finish')
    # A timeout/exception is UNKNOWN, never proof that nothing reached a broker.
    change(row,outcome,codes[outcome]);return row


@transaction.atomic
def recover_rehearsal(account_id,worker,epoch,*,at=None):
    now=checked_time(at)
    TradingAccount.objects.select_for_update().get(pk=account_id)
    checked_lease(account_id,worker,epoch,now)
    rows=AccountOrderIntent.objects.select_for_update().filter(account_id=account_id,rehearsal=True,state='submitting')
    count=0
    for row in rows:
        if row.epoch!=epoch or str(row.worker)!=str(worker):
            change(row,'unknown','REHEARSAL_WORKER_LOST_AFTER_DISPATCH');count+=1
    return {'status':'REHEARSAL_RECOVERY_RECORDED','unknown':count,'orders_sent':0}


@transaction.atomic
def reconcile_rehearsal(intent_id,account_id,worker,epoch,evidence,*,at=None):
    row=locked(intent_id,account_id,worker,epoch,checked_time(at))
    if row.state!='unknown':raise ValidationError('Only uncertain rehearsal results can be reconciled')
    expected={'account':str(account_id),'digest':row.digest,'attempt':str(row.attempt_token),'result':'confirmed'}
    if evidence!=expected:raise ValidationError('Exact account, request and attempt evidence required')
    # No automatic re-send from absence of a matching position in one snapshot.
    change(row,'confirmed','REHEARSAL_RECONCILED',evidence)
    return row
