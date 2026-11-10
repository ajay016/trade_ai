"""Pending-reply loss through isolated product workers, preserving risk policy."""
from datetime import datetime
from decimal import Decimal, ROUND_CEILING
import json
from pathlib import Path
from demo_pending_acceptance import pending_signature


def verify_reply_loss(faults, broker_count):
    """MT5 may report a resting pending placement as PLACED or DONE."""
    if len(faults)!=broker_count or broker_count<1:
        raise ValueError('Pending/cancel response-loss coverage incomplete')
    for f in faults:
        placements=[f.get('pending_'+str(i),{}) for i in range(1,5)]
        tickets={v.get('order') for v in placements}
        if (len(tickets)!=4 or any(type(t) is not int or t<=0 for t in tickets)
                or any(v.get('retcode') not in (10008,10009) or v.get('deal')!=0 for v in placements)
                or f.get('cancel',{}).get('retcode')!=10009
                or f.get('cancel',{}).get('order') not in tickets):
            raise ValueError('Pending/cancel response-loss coverage incomplete')


def exercise(*,accounts,send,attempts,record,wait_for,supervisor,mid,snapshot,network=None):
    from operations.models import AccountLease
    from django.conf import settings
    from django.utils import timezone
    quotes={a.pk:snapshot(a) for a in accounts}
    if any(s.get('status')!='FRESH_DEMO_QUOTE' or s['positions'] or s['pending'] for s in quotes.values()):
        raise RuntimeError('Fresh flat demo accounts required')
    entry=(max(Decimal(str(s['ask'])) for s in quotes.values())+50).to_integral_value(rounding=ROUND_CEILING)
    def idea(price):
        return (f'NEW TRADE IDEA\nXAUUSD SELL LIMIT {price}\nTP 1 {price-5}\nTP 2 {price-10}\n'
                f'SL @ {price+20}\nTrade accordingly and only trade with money you can afford to LOSE')
    started=False;finished=False
    try:
        started=True;send(mid,idea(entry))
        signatures={a.pk:pending_signature(attempts(a)) for a in accounts}
        if network is None and any(not all(r.get('response_recovered') for r in attempts(a)) for a in accounts):
            raise RuntimeError('Every pending allocation must have recovered its withheld reply')
        send(mid+1,'CANCEL',mid+999999)
        for index,a in enumerate(accounts):
            if pending_signature(attempts(a))!=signatures[a.pk]:raise RuntimeError('Wrong target altered orders')
            peer=supervisor.children[accounts[1-index].pk] if len(accounts)==2 else None
            old=AccountLease.objects.get(pk=a.pk).epoch
            restored_at=None
            if network is not None:
                network.disconnect(a);restored_at=timezone.now()
            else:
                child=supervisor.children[a.pk];child.terminate();child.wait(timeout=10)
            def recovered():
                try:r=json.loads((Path(settings.ACCOUNT_RUNTIME_ROOT)/'workspaces'/str(a.pk)/'runtime.json').read_text())
                except (OSError,ValueError):return False
                return (r.get('state')=='RUNNING' and not r.get('last_error') and (r.get('epoch',0)>old if restored_at is None else datetime.fromisoformat(r['heartbeat_at'])>=restored_at)
                    and AccountLease.objects.filter(pk=a.pk,epoch=r['epoch'],expires_at__gt=timezone.now()).exists())
            wait_for(recovered,150)
            if (peer is not None and peer.poll() is not None) or pending_signature(attempts(a))!=signatures[a.pk]:
                raise RuntimeError('Recovery changed orders or interrupted peer')
            proof=snapshot(a)
            if proof['positions'] or set(proof['pending_tickets'])!={v[0] for v in signatures[a.pk]}:
                raise RuntimeError('Broker pending tickets changed or unexpectedly filled')
            record('network recovery retained pending orders' if network is not None else 'lost-pending worker restart verified',broker=a.broker,same_two_orders=True,peer_continued=True if peer is not None else None)
        send(mid+2,'CANCEL',mid)
        wait_for(lambda:all(all(r['status']=='CANCELED' for r in attempts(a)) for a in accounts),30)
        send(mid+3,idea(entry+5))
        send(mid+4,'CANCEL',mid)  # The first pair must not target its successor.
        for a in accounts:
            rows=attempts(a)
            if len(rows)!=4 or sum(r['status']=='PENDING' for r in rows)!=2:
                raise RuntimeError('Consecutive pending pair or old-reference isolation failed')
        send(mid+5,'CANCEL',mid+3)
        wait_for(lambda:all(len(attempts(a))==4 and all(r['status']=='CANCELED' for r in attempts(a)) for a in accounts),30)
        for a in accounts:
            proof=snapshot(a)
            if proof['pending'] or proof['positions']:raise RuntimeError('Test exposure remains')
            record('pending response sequence settled',broker=a.broker,pending_placements=4,positions=0,pending=0)
        finished=True
        return {a.pk:4 for a in accounts}
    finally:
        if network is not None:network.close()
        if started and not finished:
            for offset,target in ((100,mid),(102,mid+3)):
                send(mid+offset,'CANCEL',target)
                send(mid+offset+1,'Close this here',target)
