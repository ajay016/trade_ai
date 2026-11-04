"""One authenticated receipt at a time; no scheduler or automatic trading start."""
from datetime import datetime
import hashlib
import json
from uuid import UUID
from trading_app.p2.schemas import MessageObservation,MessageEventKind,CaptureMode
from .account_authorization_client import GrantClient


class MessageClient(GrantClient):
    def claim(self,account_id):
        account_id=str(UUID(account_id))
        return self.post(f'/v1/accounts/{account_id}/message-claim/',{'epoch':self.epoch},limit=131072)

    def acknowledge(self,account_id,job):
        account_id=str(UUID(account_id))
        return self.post(f'/v1/accounts/{account_id}/message-ack/',dict(epoch=self.epoch,
            delivery=job['delivery'],token=job['token'],outcome='PROCESSING_RECORDED'))


def observation(session,job):
    """Validate the signed-response scope; never substitute current receipt time."""
    try:
        controller=session.controller
        if (job['account_id']!=session.binding.account_id or type(job['delivery']) is not int
            or job['delivery']<1 or type(job['sequence']) is not int or job['sequence']<1
            or str(UUID(job['token']))!=job['token']
            or controller.journal.providers.get(job['chat_id'])!=job['provider']):raise ValueError
        row=job['payload']
        if set(row)!={'event_key','message_id','kind','reply_to','reply_to_chat_id','text',
                     'published_at','observed_at','edited_at','capture_mode'}:raise ValueError
        expected=hashlib.sha256(json.dumps(row,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
        if expected!=job['digest']:raise ValueError
        def stamp(value):return datetime.fromisoformat(value) if value else None
        now=controller.clock()
        if not stamp(row['observed_at'])<=stamp(job['server_received_at'])<=now<stamp(job['lease_until']):raise ValueError
        if row['kind'] in ('delete','redact') and row['text']:raise ValueError
        if row['kind'] not in ('delete','redact') and row['published_at'] is None:raise ValueError
        if row['published_at'] and stamp(row['published_at'])>stamp(row['observed_at']):raise ValueError
        if row['edited_at'] and not stamp(row['published_at'])<=stamp(row['edited_at'])<=stamp(row['observed_at']):raise ValueError
        return MessageObservation(transport='telegram-mtproto',chat_id=job['chat_id'],message_id=row['message_id'],
            kind=MessageEventKind(row['kind'].upper()),capture_mode=CaptureMode(row['capture_mode']),
            observed_at=stamp(row['observed_at']),published_at=stamp(row['published_at']),edited_at=stamp(row['edited_at']),
            reply_to_message_id=row['reply_to'],reply_to_chat_id=row['reply_to_chat_id'],text=row['text'],
            delivery_context='HISTORY_RETRIEVAL' if row['capture_mode']=='HISTORICAL_BACKFILL' else 'TIMELINESS_UNVERIFIED',
            adapter_version='product-receipt-v1')
    except (KeyError,ValueError,TypeError,AttributeError,UnicodeError):
        raise ValueError('PRODUCT_MESSAGE_RECEIPT_INVALID') from None


def process_once(session,client):
    if not session.active:raise ValueError('PRODUCT_SESSION_NOT_ACTIVE')
    job=client.claim(session.binding.account_id)
    if job.get('status') in ('EMPTY','BUSY'):return {'status':job['status'],'message_processed':False}
    if job.get('status')!='CLAIMED':raise ValueError('PRODUCT_MESSAGE_RECEIPT_INVALID')
    event=observation(session,job)
    session.deliver([event])
    # A lost HTTP acknowledgement can cause delivery again. The same original
    # receipt reaches the durable account journal; it cannot become a new entry.
    result=client.acknowledge(session.binding.account_id,job)
    if result.get('status') not in ('PROCESSING_ACKNOWLEDGED','ALREADY_ACKNOWLEDGED'):
        raise ValueError('PRODUCT_MESSAGE_ACK_UNCONFIRMED')
    return {'status':'PROCESSING_RECORDED','delivery':job['delivery'],'broker_fill_claimed':False}
