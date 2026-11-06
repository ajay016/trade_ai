"""Durable channel outbox. It publishes evidence and has no broker dependency."""
from datetime import timezone
import json
from pathlib import Path
from uuid import uuid4
from .account_authorization_client import GrantClient
from trading_app.p2.storage.journal import atomic_json
from trading_app.p2.schemas import MessageEventKind


class PublisherClient(GrantClient):
    def publish(self,stream,payload):
        if type(stream) is not int or stream<1:raise ValueError('PRODUCT_STREAM_INVALID')
        return self.post(f'/v1/streams/{stream}/receipts/',payload)


class PublisherOutbox:
    """Caller holds the process lock for the entire collector lifetime.

    A durable UUID survives HTTP timeouts and process restarts. Removing a row
    requires a confirmed server receipt; ordering is preserved across retries.
    """
    def __init__(self,path,routes):
        self.path=Path(path);self.routes=dict(routes)
        if not self.path.is_absolute() or not routes or any(type(k) is not int or type(v) is not int or v<1 for k,v in routes.items()) or len(set(routes.values()))!=len(routes):
            raise ValueError('PRODUCT_PUBLISHER_CONFIG_INVALID')
        for p in (self.path,*self.path.parents):
            if p.is_symlink() or getattr(p,'is_junction',lambda:False)():raise ValueError('PRODUCT_PUBLISHER_PATH_REDIRECTED')
        self.binding={str(k):v for k,v in self.routes.items()}
        if self.path.exists():
            previous=json.loads(self.path.read_text(encoding='utf-8'))
            if previous.get('routes')!=self.binding:
                # Never redirect queued receipts. Unchanged pending streams may drain;
                # removed streams with undelivered events need explicit reconciliation.
                old_routes=previous.get('routes')
                pending=previous.get('pending')
                if previous.get('version')!=1 or not isinstance(old_routes,dict) or not isinstance(pending,list):
                    raise ValueError('PRODUCT_PUBLISHER_STATE_INVALID')
                unchanged={stream for channel,stream in old_routes.items() if self.binding.get(channel)==stream}
                if any(not isinstance(row,dict) or row.get('stream') not in unchanged for row in pending):
                    raise ValueError('PRODUCT_PUBLISHER_ROUTES_CHANGED')
                atomic_json(self.path,{**previous,'routes':self.binding})
            self.read()

    def read(self):
        if not self.path.exists():return dict(version=1,routes=self.binding,pending=[])
        value=json.loads(self.path.read_text(encoding='utf-8'))
        if value.get('routes')!=self.binding:raise ValueError('PRODUCT_PUBLISHER_ROUTES_CHANGED')
        if value.get('version')!=1 or not isinstance(value.get('pending'),list):
            raise ValueError('PRODUCT_PUBLISHER_STATE_INVALID')
        return value

    def enqueue(self,events):
        state=self.read();rows=[]
        for event in events:
            if event.chat_id not in self.routes:raise ValueError('PRODUCT_PUBLISHER_CHANNEL_DENIED')
            if event.transport!='telegram-mtproto':raise ValueError('PRODUCT_PUBLISHER_TRANSPORT_INVALID')
            tombstone=event.kind in (MessageEventKind.DELETE,MessageEventKind.REDACT)
            def stamp(value):return value.astimezone(timezone.utc).isoformat() if value else None
            payload=dict(event_key=str(uuid4()),message_id=event.message_id,kind=event.kind.value.lower(),
                reply_to=event.reply_to_message_id,reply_to_chat_id=event.reply_to_chat_id,
                text='' if tombstone else event.text or event.caption or '',
                published_at=stamp(event.published_at),observed_at=stamp(event.observed_at),
                edited_at=stamp(event.edited_at),capture_mode=event.capture_mode.value)
            if len(payload['text'])>16000:raise ValueError('PRODUCT_PUBLISHER_MESSAGE_TOO_LARGE')
            if tombstone:
                # Do not resend queued private text after its deletion/redaction.
                # The receiver still gets the tombstone if a previous publish
                # succeeded but its acknowledgement was lost.
                for pending in state['pending']+rows:
                    if pending['stream']==self.routes[event.chat_id] and pending['payload']['message_id']==event.message_id:
                        pending['superseded']=True
            rows.append(dict(stream=self.routes[event.chat_id],payload=payload))
        state['pending']=[r for r in state['pending']+rows if not r.get('superseded')]
        if len(state['pending'])>1000:raise ValueError('PRODUCT_PUBLISHER_BACKLOG_FULL')
        atomic_json(self.path,state)

    def flush_one(self,client):
        state=self.read()
        if not state['pending']:return 'EMPTY'
        row=state['pending'][0]
        result=client.publish(row['stream'],row['payload'])
        if result.get('status') not in ('LIVE_RECEIPT_RECORDED','ALREADY_RECORDED'):
            raise ValueError('PRODUCT_PUBLISH_ACK_UNCONFIRMED')
        state['pending'].pop(0);atomic_json(self.path,state)
        return 'PUBLISHED'


async def collect(source,outbox,client,stop_path,*,max_polls=None,sleep=None,reload_path=None):
    """Receive-only collector with bounded reconnects and no history-as-live."""
    import asyncio
    from trading_app.p2.telegram_gateway.recorder_source import RetryableSourceError
    from trading_app.p2.storage.journal import status_json,utcnow
    sleep=sleep or asyncio.sleep
    polls=failures=0;connected=False
    def report(state,code=None):
        status_json(outbox.path.with_suffix('.status.json'),dict(state=state,heartbeat_at=utcnow().isoformat(),
            routes=outbox.binding,pending=len(outbox.read()['pending']),last_error=code,orders_enabled=False))
    try:
        while max_polls is None or polls<max_polls:
            if Path(stop_path).exists():break
            polls+=1
            try:
                if reload_path and Path(reload_path).exists():
                    # Preserve captured events under their original route before changing subscriptions.
                    if await asyncio.to_thread(outbox.flush_one,client)=='EMPTY':
                        break
                    continue
                if not connected:
                    await source.connect();connected=True
                events=await source.poll(.5)
                if events:outbox.enqueue(events)
                # A slow HTTPS request cannot block Telethon's receive callbacks.
                await asyncio.to_thread(outbox.flush_one,client)
                if polls%20==0:await source.health()
                failures=0;report('COLLECTING')
            except RetryableSourceError as error:
                failures+=1;connected=False
                await source.close();report('WAITING_FOR_TELEGRAM',error.code)
                if failures>=5:raise
                await sleep(max(error.retry_after,min(2**failures,30)))
            except ValueError as error:
                if str(error)!='PRODUCT_GRANT_UNAVAILABLE':raise
                failures+=1;report('WAITING_FOR_GATEWAY',str(error))
                if failures>=5:raise
                await sleep(min(2**failures,15))
    except BaseException:
        report('FAILED','PRODUCT_COLLECTOR_FAILED')
        raise
    finally:
        await source.close()
    report('STOPPED')
