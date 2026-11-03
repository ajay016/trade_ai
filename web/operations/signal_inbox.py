"""Account-scoped message transport, currently replay-only and broker-free."""
from datetime import datetime,timedelta,timezone as dt_timezone
import hashlib
import json
import re
import uuid
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from trading.models import TradingAccount
from .models import SignalStream,SignalRoute,SignalEnvelope,SignalDelivery,SignalRouteChange
from .services import _root


def name_checked(value):
    if not isinstance(value,str) or not re.fullmatch(r'[a-z0-9-]{1,50}',value):
        raise ValidationError('Use a bounded stream name containing lowercase letters, digits and hyphens')
    return value


@transaction.atomic
def route(actor,name,account_id,enabled=True):
    _root(actor);name_checked(name)
    if type(enabled) is not bool:raise ValidationError('A boolean route setting is required')
    account=TradingAccount.objects.get(pk=account_id)
    if account.environment!='demo':raise ValidationError('Demo replay accounts only')
    stream,_=SignalStream.objects.get_or_create(name=name)
    # Routing and fan-out use the same lock. New routes receive future arrivals,
    # never retroactive entry signals from before they were connected.
    stream=SignalStream.objects.select_for_update().get(pk=stream.pk)
    row,_=SignalRoute.objects.update_or_create(stream=stream,account=account,
        defaults={'enabled':enabled,'actor':actor})
    SignalRouteChange.objects.create(route=row,actor=actor,enabled=enabled)
    return row


def payload_checked(payload):
    expected={'event_key','message_id','kind','reply_to','text','published_at'}
    if not isinstance(payload,dict) or set(payload)!=expected:
        raise ValidationError('Exact message envelope fields required')
    try:
        key=uuid.UUID(str(payload['event_key']))
        published=datetime.fromisoformat(payload['published_at'])
    except (ValueError,TypeError,AttributeError):
        raise ValidationError('Invalid event identifier or publication timestamp') from None
    if timezone.is_naive(published):raise ValidationError('Publication time needs a timezone')
    for field in ('message_id','reply_to'):
        value=payload[field]
        if field=='reply_to' and value is None:continue
        if type(value) is not int or not 0<value<2**63:
            raise ValidationError('Provider message identifiers must be positive integers')
    if not isinstance(payload['kind'],str) or payload['kind'] not in {'new','edit','delete'} or not isinstance(payload['text'],str) or len(payload['text'])>16000:
        raise ValidationError('Invalid message kind or text size')
    if payload['kind']=='delete' and payload['text']:
        raise ValidationError('Deletion event must not replace stored text')
    clean={**payload,'event_key':str(key),'published_at':published.astimezone(dt_timezone.utc).isoformat()}
    try:digest=hashlib.sha256(json.dumps(clean,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    except UnicodeEncodeError:raise ValidationError('Invalid Unicode message text') from None
    return key,published,digest


@transaction.atomic
def ingest(actor,name,payload):
    _root(actor);name_checked(name)
    key,published,digest=payload_checked(payload)
    stream=SignalStream.objects.select_for_update().get(name=name)
    old=SignalEnvelope.objects.filter(stream=stream,event_key=key).first()
    if old:
        if old.digest!=digest:raise ValidationError('Event identifier reused with changed contents')
        return {'status':'ALREADY_RECORDED','sequence':old.sequence,'deliveries':SignalDelivery.objects.filter(envelope=old).count(),'orders_sent':0}
    stream.sequence+=1;stream.save(update_fields=['sequence'])
    event=SignalEnvelope.objects.create(stream=stream,sequence=stream.sequence,event_key=key,
        provider_message_id=payload['message_id'],kind=payload['kind'],reply_to=payload['reply_to'],
        text=payload['text'],published_at=published,digest=digest,actor=actor)
    # Billing expiry must not erase management messages for existing positions.
    # Subscription/risk checks belong immediately before a future entry send.
    targets=SignalRoute.objects.filter(stream=stream,enabled=True,account__environment='demo').values_list('account_id',flat=True)
    batch=[];count=0
    for account_id in targets.iterator(chunk_size=300):
        batch.append(SignalDelivery(envelope=event,account_id=account_id));count+=1
        if len(batch)==300:SignalDelivery.objects.bulk_create(batch);batch=[]
    if batch:SignalDelivery.objects.bulk_create(batch)
    return {'status':'REPLAY_MESSAGE_RECORDED','sequence':event.sequence,'deliveries':count,'orders_sent':0}


@transaction.atomic
def claim_replay(actor,account_id,name,*,at=None):
    _root(actor);name_checked(name)
    now=at or timezone.now()
    if timezone.is_naive(now):raise ValidationError('An aware clock is required')
    TradingAccount.objects.select_for_update().get(pk=account_id)
    first=SignalDelivery.objects.select_related('envelope').filter(account_id=account_id,
        envelope__stream__name=name).exclude(state='replay_done').order_by('envelope__sequence').first()
    if not first:return None
    if first.state not in {'replay_queued','replay_claimed'}:
        raise ValidationError('Unexpected delivery state requires review')
    # Do not skip a busy predecessor: later details/closes must not overtake OPEN.
    if first.lease_until and first.lease_until>now:return None
    first.state='replay_claimed';first.token=uuid.uuid4();first.lease_until=now+timedelta(seconds=30)
    first.attempts+=1;first.save()
    return {'delivery':first.pk,'token':str(first.token),'sequence':first.envelope.sequence,
        'message_id':first.envelope.provider_message_id,'kind':first.envelope.kind,
        'reply_to':first.envelope.reply_to,'text':first.envelope.text,'orders_enabled':False}


@transaction.atomic
def acknowledge_replay(actor,account_id,delivery_id,token,*,at=None):
    _root(actor);now=at or timezone.now()
    if timezone.is_naive(now):raise ValidationError('An aware clock is required')
    TradingAccount.objects.select_for_update().get(pk=account_id)
    row=SignalDelivery.objects.select_for_update().get(pk=delivery_id,account_id=account_id)
    if str(row.token)!=str(token):raise ValidationError('Replay acknowledgement token is stale')
    if row.state=='replay_done':return
    if row.state!='replay_claimed' or not row.lease_until or row.lease_until<=now:
        raise ValidationError('Replay acknowledgement lease expired')
    row.state='replay_done';row.completed_at=now;row.lease_until=None;row.save()


def replay_once(actor,account_id,name):
    job=claim_replay(actor,account_id,name)
    if job is None:return {'status':'NO_REPLAY_DUE_OR_BUSY','orders_sent':0}
    # Receipt-only exercise: do not call a parser, strategy, terminal or broker.
    acknowledge_replay(actor,account_id,job['delivery'],job['token'])
    return {'status':'REPLAY_RECEIPT_RECORDED','sequence':job['sequence'],'orders_sent':0}


@transaction.atomic
def import_batch(actor,name,content):
    _root(actor)
    if not isinstance(content,bytes) or len(content)>2*1024*1024:
        raise ValidationError('Replay file must be at most2MB')
    try:rows=json.loads(content)
    except (ValueError,UnicodeDecodeError):raise ValidationError('Invalid JSON replay file') from None
    if not isinstance(rows,list) or not 1<=len(rows)<=200:
        raise ValidationError('Replay file needs1–200 envelopes')
    results=[ingest(actor,name,row) for row in rows]
    return {'status':'REPLAY_BATCH_RECORDED','events':len(results),
            'new_events':sum(r['status']=='REPLAY_MESSAGE_RECORDED' for r in results),'orders_sent':0}
