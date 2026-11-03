"""Persistent per-account language interpretation; deliberately no order capability."""
from datetime import timedelta
import json
import os
from pathlib import Path
import subprocess
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction, OperationalError
from django.db.models import Exists, OuterRef, Q
from django.utils import timezone
from trading.models import TradingAccount
from .services import _root
from .signal_inbox import name_checked
from .models import (SignalStream, SignalDelivery, InterpretationBinding,
                     AccountInterpretation, InterpretationResult, InterpretationAttempt)

PROVIDERS={'fxtradingvision','fxtradingvision_vip'}
PERMANENT={'INTERPRETER_VERSION_CHANGED','INTERPRETER_CONTEXT_LIMIT','INTERPRETER_RESULT_INVALID'}


@transaction.atomic
def bind(actor,name,provider,chat_id):
    _root(actor);name_checked(name)
    if provider not in PROVIDERS or type(chat_id) is not int or not 0<abs(chat_id)<2**63:
        raise ValidationError('Choose a supported provider and nonzero channel ID')
    stream=SignalStream.objects.select_for_update().get(name=name)
    row=InterpretationBinding.objects.filter(stream=stream).first()
    if row:
        if (row.provider,row.chat_id)!=(provider,chat_id):
            raise ValidationError('A stream binding cannot change; create a new stream')
        return row
    return InterpretationBinding.objects.create(stream=stream,provider=provider,chat_id=chat_id,actor=actor)


def probe(payload):
    root=settings.BASE_DIR.parent
    python=root/'venv/Scripts/python.exe' if os.name=='nt' else root/'venv/bin/python'
    raw=json.dumps(payload).encode()
    if len(raw)>4*1024*1024:return {'error':'INTERPRETER_CONTEXT_LIMIT'}
    try:
        run=subprocess.run([str(python),str(Path(__file__).with_name('interpretation_probe.py'))],
            input=raw,capture_output=True,timeout=20,cwd=root,
            creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if len(run.stdout)>8*1024*1024:return {'error':'INTERPRETER_RESULT_INVALID'}
        result=json.loads(run.stdout)
        if not isinstance(result,dict):return {'error':'INTERPRETER_RESULT_INVALID'}
        if run.returncode and 'error' not in result:return {'error':'INTERPRETER_FAILED'}
        return result
    except subprocess.TimeoutExpired:return {'error':'INTERPRETER_TIMEOUT'}
    except (OSError,ValueError):return {'error':'INTERPRETER_UNAVAILABLE'}


def process_once(actor,account_id,name,*,at=None):
    _root(actor);name_checked(name)
    now=at or timezone.now()
    if timezone.is_naive(now):raise ValidationError('An aware clock is required')
    try:
        with transaction.atomic():
            # Hold one account lock through context+result commit. A crash rolls
            # both back; another account can continue. Busy accounts are skipped.
            account=TradingAccount.objects.select_for_update(nowait=True).get(pk=account_id)
            if account.environment!='demo':raise ValidationError('Demo replay accounts only')
            binding=InterpretationBinding.objects.get(stream__name=name)
            state,_=AccountInterpretation.objects.get_or_create(account=account,binding=binding)
            if state.code in PERMANENT or state.failures>=3:
                return {'status':'INTERPRETER_REVIEW_REQUIRED','cause':state.code,'orders_sent':0}
            if state.retry_at and state.retry_at>now:
                return {'status':'INTERPRETER_BACKOFF','orders_sent':0}
            delivery=SignalDelivery.objects.select_related('envelope').filter(account=account,
                envelope__stream=binding.stream,envelope__sequence__gt=state.sequence).order_by('envelope__sequence').first()
            if not delivery:return {'status':'NO_INTERPRETATION_DUE','orders_sent':0}
            event=delivery.envelope
            scope={'account':str(account.pk),'stream':binding.stream_id,'sequence':event.sequence,'digest':event.digest}
            payload={'scope':scope,'provider':binding.provider,'chat_id':binding.chat_id,
                'grammar':state.grammar,'context':state.context,'event':{
                    'message_id':event.provider_message_id,'kind':event.kind,'reply_to':event.reply_to,
                    'text':event.text,'published_at':event.published_at.isoformat(),'received_at':event.received_at.isoformat()}}
            answer=probe(payload)
            code=answer.get('error') if isinstance(answer,dict) else 'INTERPRETER_RESULT_INVALID'
            if code and not isinstance(code,str):code='INTERPRETER_RESULT_INVALID'
            if not code:
                result=answer.get('result',{})
                context=answer.get('context',{})
                if (answer.get('scope')!=scope or answer.get('orders_enabled') is not False
                    or not isinstance(answer.get('grammar'),str) or not answer['grammar'] or len(answer['grammar'])>80
                    or not isinstance(context,dict) or context.get('provider')!=binding.provider
                    or context.get('chat_id')!=binding.chat_id or not isinstance(result,dict)
                    or not isinstance(result.get('intent'),dict) or not isinstance(result['intent'].get('status'),str)
                    or result.get('execution_eligible') is not False or result.get('broker_targets')!=[]):
                    code='INTERPRETER_RESULT_INVALID'
            if code:
                allowed=PERMANENT|{'INTERPRETER_TIMEOUT','INTERPRETER_UNAVAILABLE','INTERPRETER_FAILED'}
                state.code=code if code in allowed else 'INTERPRETER_FAILED'
                state.failures+=1;state.retry_at=now+timedelta(seconds=60);state.save()
                InterpretationAttempt.objects.create(interpretation=state,actor=actor,sequence=event.sequence,code=state.code)
                return {'status':state.code,'sequence':event.sequence,'orders_sent':0}
            InterpretationResult.objects.create(interpretation=state,delivery=delivery,
                grammar=answer['grammar'],result=result)
            state.sequence=event.sequence;state.grammar=answer['grammar'];state.context=answer['context']
            state.code='INTERPRETATION_RECORDED';state.failures=0;state.retry_at=None;state.save()
            InterpretationAttempt.objects.create(interpretation=state,actor=actor,sequence=event.sequence,code=state.code)
            return {'status':state.code,'sequence':state.sequence,'intent':result['intent']['status'],
                    'resolution':result.get('resolution'),'orders_sent':0,'execution_eligible':False}
    except OperationalError as exc:
        # Only a contested row lock is routine; database outages must surface.
        if getattr(exc.__cause__,'sqlstate',None)=='55P03':
            return {'status':'INTERPRETER_BUSY','orders_sent':0}
        raise


@transaction.atomic
def retry(actor,account_id,name):
    _root(actor);name_checked(name)
    TradingAccount.objects.select_for_update().get(pk=account_id)
    state=AccountInterpretation.objects.select_for_update().get(account_id=account_id,binding__stream__name=name)
    if state.code in PERMANENT:raise ValidationError('Review version, size or response binding before retrying')
    state.failures=0;state.retry_at=None;state.code='RETRY_REQUESTED';state.save()
    InterpretationAttempt.objects.create(interpretation=state,actor=actor,sequence=state.sequence,code=state.code)
    return {'status':state.code,'sequence':state.sequence,'orders_sent':0}


def tick(actor,name):
    """One fair, bounded interpretation step. No terminals or trading workers."""
    _root(actor);name_checked(name)
    binding=InterpretationBinding.objects.get(stream__name=name)
    # Bulk initialize only accounts that actually received a routed envelope.
    # A disabled future route must not discard already delivered management.
    account_ids=SignalDelivery.objects.filter(envelope__stream=binding.stream,
        account__environment='demo').values_list('account_id',flat=True).distinct()
    AccountInterpretation.objects.bulk_create(
        [AccountInterpretation(account_id=a,binding=binding) for a in account_ids],ignore_conflicts=True,batch_size=300)
    pending=SignalDelivery.objects.filter(account_id=OuterRef('account_id'),
        envelope__stream=binding.stream,envelope__sequence__gt=OuterRef('sequence'))
    candidates=AccountInterpretation.objects.filter(binding=binding,failures__lt=3).exclude(code__in=PERMANENT).filter(
        Q(retry_at__isnull=True)|Q(retry_at__lte=timezone.now())).filter(Exists(pending)).order_by('updated_at','account_id')
    # A busy account cannot starve other accounts. Bound lock-contention scanning.
    for account_id in candidates.values_list('account_id',flat=True)[:10]:
        result=process_once(actor,account_id,name)
        if result['status']!='INTERPRETER_BUSY':
            return {'status':'INTERPRETATION_TICK','account':str(account_id),'result':result,'orders_sent':0}
    return {'status':'NO_INTERPRETATION_DUE_OR_BUSY','orders_sent':0}
