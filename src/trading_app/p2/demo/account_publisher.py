"""Durable channel outbox. It publishes evidence and has no broker dependency."""
from datetime import datetime, timezone
import json
from pathlib import Path
from uuid import uuid4
from .account_authorization_client import GrantClient
from trading_app.p2.storage.journal import atomic_json, encode, utcnow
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
                previous['last_live_ids'] = {str(k):v for k,v in previous.get('last_live_ids', {}).items() if int(k) in unchanged}
                previous['publish_timings'] = [row for row in previous.get('publish_timings', []) if row['stream'] in unchanged]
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
        return self._publish_head(self.read(),client)

    def _publish_head(self,state,client):
        if not state['pending']:return 'EMPTY'
        row=state['pending'][0]
        started = utcnow()
        result=client.publish(row['stream'],row['payload'])
        if result.get('status') not in ('LIVE_RECEIPT_RECORDED','ALREADY_RECORDED'):
            raise ValueError('PRODUCT_PUBLISH_ACK_UNCONFIRMED')
        timings = state.get('publish_timings', [])[-31:]
        timings.append(dict(stream=row['stream'], message_id=row['payload']['message_id'],
                            observed_at=row['payload']['observed_at'], started_at=started.isoformat(),
                            acknowledged_at=utcnow().isoformat(), status=result['status']))
        state['publish_timings'] = timings
        if row['payload']['capture_mode'] == 'LIVE_CAPTURE':
            checkpoint = state.setdefault('last_live_ids', {})
            key = str(row['stream'])
            checkpoint[key] = max(checkpoint.get(key, 0), row['payload']['message_id'])
        state['pending'].pop(0);atomic_json(self.path,state)
        return 'PUBLISHED'


class LivePublisherOutbox(PublisherOutbox):
    """Only the live collector owns this queue and its private review archive."""

    @staticmethod
    def review_reason(row):
        payload = row['payload']
        # These comparisons involve only the immutable receipt. Transport timeouts,
        # credential failures and differences from the gateway's current clock
        # must never be misclassified as permanent defects in a message.
        try:
            observed = datetime.fromisoformat(payload['observed_at'])
            published = datetime.fromisoformat(payload['published_at']) if payload['published_at'] else None
            edited = datetime.fromisoformat(payload['edited_at']) if payload['edited_at'] else None
            # The gateway requires a publication time for content and an edit
            # time for edits. Retrying an immutable incomplete message cannot repair it.
            if payload['kind'] in ('new', 'edit') and published is None:
                return 'INVALID_MESSAGE_TIMESTAMPS'
            if payload['kind'] == 'edit' and edited is None:
                return 'INVALID_MESSAGE_TIMESTAMPS'
            if observed.utcoffset() is None or published and published.utcoffset() is None or edited and edited.utcoffset() is None:
                return 'INVALID_MESSAGE_TIMESTAMPS'
            if published and published > observed or edited and (not published or not published <= edited <= observed):
                return 'INVALID_MESSAGE_TIMESTAMPS'
        except (ValueError, TypeError, KeyError):
            return 'INVALID_MESSAGE_TIMESTAMPS'
        if payload['capture_mode'] == 'HISTORICAL_BACKFILL':
            return 'HISTORICAL_CAPTURE'
        return None

    def _archive(self, state, rows, remaining, reason):
        import hashlib
        # One durable batch before the queue commit. A crash between writes
        # produces the same file on retry, without publishing the batch.
        batch = {'reason': reason, 'routes': self.binding, 'rows': rows}
        name = hashlib.sha256(encode(batch)).hexdigest()
        folder = self.path.parent / 'receipt_review'
        if folder.is_symlink() or folder.is_junction():
            raise ValueError('PRODUCT_PUBLISHER_PATH_REDIRECTED')
        atomic_json(folder / (name + '.json'), batch)
        state['pending'] = remaining
        state['reviewed_count'] = state.get('reviewed_count', 0) + len(rows)
        state['last_review'] = {'batch': name, 'reason': reason, 'count': len(rows),
                                'at': utcnow().isoformat()}
        atomic_json(self.path, state)

    def recover_interrupted_queue(self):
        state = self.read()
        pending = state['pending']
        if not pending or self.review_reason(pending[0]) != 'INVALID_MESSAGE_TIMESTAMPS':
            return
        # The old collector stopped at this head. Later events were collected
        # during the outage, including amendments and exits. Never release the
        # accumulated batch as fresh instructions when removing the blockage.
        self._archive(state, pending, [], 'INTERRUPTED_BEHIND_INVALID_MESSAGE')

    def flush_one(self, client):
        state = self.read()
        if state['pending']:
            row = state['pending'][0]
            reason = self.review_reason(row)
            if reason:
                self._archive(state, [row], state['pending'][1:], reason)
                return 'ARCHIVED'
        return self._publish_head(state, client)


def reconnect_checkpoints(outbox):
    state = outbox.read()
    checkpoints = dict(state.get('last_live_ids', {}))
    # Older live collectors already persisted acknowledged receipt timings.
    for timing in state.get('publish_timings', []):
        key = str(timing['stream'])
        if key not in state.get('last_live_ids', {}):
            checkpoints[key] = max(checkpoints.get(key, 0), timing['message_id'])
    return checkpoints


async def audit_reconnect(source, outbox, checkpoints):
    """Archive visible posts during disconnection as history, outside the trading queue."""
    import asyncio
    from trading_app.p2.telegram_gateway.recorder_source import SourceError, RetryableSourceError
    async def recover_stream(chat, stream):
        floor = checkpoints.get(str(stream))
        if not hasattr(source, 'history') or not getattr(source, 'live_since', None):
            return
        folder = outbox.path.parent / 'receipt_review' / ('stream-' + str(stream))
        if folder.is_symlink() or folder.is_junction() or folder.parent.is_symlink() or folder.parent.is_junction():
            raise ValueError('PRODUCT_PUBLISHER_PATH_REDIRECTED')
        cursor = folder / 'recovery.json'
        previous = json.loads(cursor.read_text('utf-8')) if cursor.exists() else {}
        if previous.get('chat') == chat and previous.get('state') == 'pending':
            floor = min(floor, previous['floor']) if floor else previous['floor']
        if not floor:
            return
        # Restart from the newest page on each reconnect. This includes any new
        # outage while a prior gap was being scanned. Files are keyed by message.
        marker = dict(state='pending', chat=chat, floor=floor, until=source.live_since.isoformat())
        atomic_json(cursor, marker)
        before = 0
        while True:
            try:
                page = await source.history(chat, before, 100)
            except RetryableSourceError as exc:
                atomic_json(cursor, {**marker, 'issue': exc.code})
                await asyncio.sleep(max(2, exc.retry_after))
                continue
            except SourceError:
                atomic_json(cursor, {**marker, 'issue': 'HISTORY_UNAVAILABLE'})
                break
            for event in page.events:
                if event.message_id <= floor or event.published_at is None:
                    continue
                if event.published_at >= source.live_since or event.kind in (MessageEventKind.REDACT, MessageEventKind.DELETE):
                    continue
                await asyncio.to_thread(atomic_json, folder / (str(event.message_id) + '.json'), {
                    'stream': stream, 'message_id': event.message_id, 'capture_mode': 'HISTORICAL_BACKFILL',
                    'published_at': event.published_at.isoformat(), 'text': event.text or event.caption or '',
                    'reason': 'RECOVERED_AFTER_DISCONNECT', 'orders_enabled': False})
            if page.exhausted or page.next_before <= floor:
                atomic_json(cursor, {**marker, 'state': 'complete'})
                break
            if before and page.next_before >= before:
                atomic_json(cursor, {**marker, 'issue': 'HISTORY_CURSOR_INVALID'})
                break
            before = page.next_before
            await asyncio.sleep(0)

    async with asyncio.TaskGroup() as jobs:
        for chat, stream in outbox.routes.items():
            jobs.create_task(recover_stream(chat, stream))


async def collect(source,outbox,client,stop_path,*,max_polls=None,sleep=None,reload_path=None):
    """Receive-only collector with bounded reconnects and no history-as-live."""
    import asyncio
    from trading_app.p2.telegram_gateway.recorder_source import RetryableSourceError
    from trading_app.p2.storage.journal import status_json,utcnow
    sleep=sleep or asyncio.sleep
    polls=failures=0;connected=False
    recovery = None
    async def finish_recovery():
        if recovery is not None:
            recovery.cancel()
            await asyncio.gather(recovery, return_exceptions=True)
    def report(state,code=None):
        nonlocal pending
        queue = outbox.read()
        pending = bool(queue['pending'])
        status_json(outbox.path.with_suffix('.status.json'),dict(state=state,heartbeat_at=utcnow().isoformat(),
            routes=outbox.binding,pending=len(queue['pending']),last_review=queue.get('last_review'),
            reviewed_count=queue.get('reviewed_count',0),last_error=code,
            history_audit=('REVIEW_REQUIRED' if recovery and recovery.done() and not recovery.cancelled()
                           and recovery.exception() else 'IDLE' if not recovery or recovery.done() else 'RUNNING'),
            orders_enabled=False))
    pending = bool(outbox.read()['pending'])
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
                    await finish_recovery()
                    await source.connect();connected=True
                    baseline = reconnect_checkpoints(outbox)
                    recovery = asyncio.create_task(audit_reconnect(source, outbox, baseline))
                events=await source.poll(.001 if pending else .5)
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
        await finish_recovery()
        await source.close()
    report('STOPPED')
