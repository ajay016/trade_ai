"""Bounded pending/recovery scenario for the isolated, explicitly enabled demo runner.

No risk overrides or direct order sender: every instruction uses the product
receipt -> account worker -> native authorization path. Broker prices decide
whether break-even can be attempted; a timeout is recorded as missing evidence.
"""
from decimal import Decimal, ROUND_CEILING
import json
from pathlib import Path
import time


def favorable_entry_stop(snapshot):
    if snapshot.get('quote_status')!='FRESH_DEMO_QUOTE':return False
    positions=snapshot.get('position_details',[])
    if len(positions)!=2 or snapshot.get('pending')!=0:return False
    # Add one tick beyond stop/freeze distance to avoid a boundary-only assertion.
    gap=max(Decimal(str(snapshot['stops_distance'])),Decimal(str(snapshot['freeze_distance'])))
    gap+=Decimal(str(snapshot['tick_size']))
    return all((Decimal(str(snapshot['bid']))-Decimal(str(p['price_open'])) if p['type']==0
                else Decimal(str(p['price_open']))-Decimal(str(snapshot['ask'])))>gap for p in positions)


def entry_stop_confirmed(snapshot, initial):
    positions=snapshot.get('position_details',[])
    if len(positions)!=1 or snapshot.get('pending')!=0:return False
    p=positions[0]
    original={row['identifier']:row for row in initial.get('position_details',[])}.get(p['identifier'])
    if not original or p['volume']!=original['volume'] or p['type']!=original['type']:return False
    tick=Decimal(str(snapshot['tick_size']))
    # Same normalization tolerance used for the broker's binary float tails.
    return tick>0 and abs(Decimal(str(p['sl']))-Decimal(str(p['price_open'])))<tick/1000


def pending_signature(attempts):
    if len(attempts)!=2 or any(a['status']!='PENDING' or not a.get('order_ticket') for a in attempts):
        raise RuntimeError('Expected two verified resting limit orders')
    return sorted((a['order_ticket'],a['request']['client_key']) for a in attempts)


def exercise_pending(*,accounts,send,attempts,record,pump,wait_for,supervisor,mid,snapshot):
    from operations.models import AccountLease
    from django.utils import timezone
    from django.conf import settings
    def recovered(a,old_epoch):
        path=Path(settings.ACCOUNT_RUNTIME_ROOT)/'workspaces'/str(a.pk)/'runtime.json'
        try:state=json.loads(path.read_text())
        except (OSError,ValueError):return False
        return (state.get('state')=='RUNNING' and state.get('epoch',0)>old_epoch
                and state.get('account_id')==str(a.pk))
    snapshots={a.pk:snapshot(a) for a in accounts}
    if any(s.get('status')!='FRESH_DEMO_QUOTE' or s['positions'] or s['pending'] for s in snapshots.values()):
        raise RuntimeError('Fresh flat demo accounts required for pending acceptance')
    # Integer price is valid for the enrolled gold contracts; choose above both
    # executable quotes, never alter a configured lot/margin/risk allowance.
    entry=(max(Decimal(str(s['ask'])) for s in snapshots.values())+10).to_integral_value(rounding=ROUND_CEILING)
    text=(f'NEW TRADE IDEA\nXAUUSD SELL LIMIT {entry}\nTP 1 {entry-5}\nTP 2 {entry-10}\n'
          f'SL @ {entry+20}\nTrade accordingly and only trade with money you can afford to LOSE')
    pending_started=False;market_started=False
    try:
        pending_started=True
        send(mid,text)
        signatures={a.pk:pending_signature(attempts(a)) for a in accounts}
        record('pending pair confirmed',brokers=[a.broker for a in accounts])
        send(mid+1,'CANCEL',mid+999999)
        if any(pending_signature(attempts(a))!=signatures[a.pk] for a in accounts):
            raise RuntimeError('Wrong-reference cancellation altered a pending order')
        record('wrong-reference pending cancellation isolated')
        for index,a in enumerate(accounts):
            peer=supervisor.children[accounts[1-index].pk]
            epoch=AccountLease.objects.get(pk=a.pk).epoch
            child=supervisor.children[a.pk];child.terminate();child.wait(timeout=10)
            wait_for(lambda: AccountLease.objects.filter(pk=a.pk,epoch__gt=epoch,
                expires_at__gt=timezone.now()).exists() and a.pk in supervisor.children and recovered(a,epoch),120)
            # Wait for native reconciliation, then prove the exact same orders.
            wait_for(lambda: all(row['status']=='PENDING' for row in attempts(a)),30)
            if pending_signature(attempts(a))!=signatures[a.pk] or peer.poll() is not None:
                raise RuntimeError('Pending recovery duplicated orders or interrupted peer')
            record('worker recovered with resting orders',broker=a.broker,
                   new_epoch=AccountLease.objects.get(pk=a.pk).epoch,orders_unchanged=True)
        send(mid+2,'CANCEL',mid)
        wait_for(lambda:all(len(attempts(a))==2 and all(r['status']=='CANCELED' for r in attempts(a)) for a in accounts),30)
        if any(snapshot(a)['pending'] or snapshot(a)['positions'] for a in accounts):
            raise RuntimeError('Broker exposure remains after pending cancellation')
        pending_started=False
        record('both allocations canceled with verified history')
        market_started=True
        send(mid+3,'OPEN NEW GOLD BUYS')
        initial={a.pk:snapshot(a) for a in accounts}
        if any(len(s.get('position_details',[]))!=2 for s in initial.values()):
            raise RuntimeError('Expected next market pair after cancellation')
        ready=initial;deadline=time.monotonic()+180
        while not all(favorable_entry_stop(s) for s in ready.values()) and time.monotonic()<deadline:
            for _ in range(4):pump()
            ready={a.pk:snapshot(a) for a in accounts}
        if all(favorable_entry_stop(s) for s in ready.values()):
            send(mid+4,'Close TP1 here and move SL to entry',mid+3)
        else:
            send(mid+4,'Close TP1 here',mid+3)
        observed={a.pk:snapshot(a) for a in accounts}
        record('broker break-even evidence',brokers={a.broker:
            ('CONFIRMED' if entry_stop_confirmed(observed[a.pk],initial[a.pk]) else 'NOT_CONFIRMED') for a in accounts},
            favorable_quote_before_instruction=all(favorable_entry_stop(s) for s in ready.values()))
        send(mid+5,'Close TP2 here',mid+3)
        wait_for(lambda:all(len(attempts(a))==4 and all(r['status'] in ('CLOSED','CANCELED') for r in attempts(a)) for a in accounts),30)
        market_started=False
        record('pending cancel then consecutive market pair closed')
        return {a.pk:4 for a in accounts}
    finally:
        # A failed assertion must not leave test-owned resting orders unattended.
        # Target only this scenario's receipts, through the normal ownership checks.
        if pending_started:
            send(mid+100,'CANCEL',mid)
            send(mid+101,'Close this here',mid)
        if market_started:send(mid+102,'Close this here',mid+3)


def exercise_entry_stop(*,accounts,send,attempts,record,pump,wait_for,mid,snapshot,side):
    """One bounded pair per broker; no pending setup or extra trial entries."""
    if side not in ('BUY','SELL'):raise ValueError('Invalid entry-stop test side')
    if any(snapshot(a)['positions'] or snapshot(a)['pending'] for a in accounts):
        raise RuntimeError('Entry-stop acceptance requires flat accounts')
    started=False
    try:
        started=True
        send(mid,'OPEN NEW GOLD '+('BUYS' if side=='BUY' else 'SELLS'))
        initial={a.pk:snapshot(a) for a in accounts}
        if any(len(s.get('position_details',[]))!=2 for s in initial.values()):
            raise RuntimeError('Expected one filled pair per broker')
        ready=initial;deadline=time.monotonic()+180
        while not all(favorable_entry_stop(s) for s in ready.values()) and time.monotonic()<deadline:
            for _ in range(4):pump()
            ready={a.pk:snapshot(a) for a in accounts}
        favorable=all(favorable_entry_stop(s) for s in ready.values())
        send(mid+1,'Close TP1 here and move SL to entry' if favorable else 'Close TP1 here',mid)
        observed={a.pk:snapshot(a) for a in accounts}
        record('broker break-even evidence',side=side,favorable_quote_before_instruction=favorable,
               brokers={a.broker:('CONFIRMED' if entry_stop_confirmed(observed[a.pk],initial[a.pk]) else 'NOT_CONFIRMED') for a in accounts},
               observed_positions={a.broker:observed[a.pk].get('position_details',[]) for a in accounts})
        send(mid+2,'Close TP2 here',mid)
        wait_for(lambda:all(len(attempts(a))==2 and all(r['status']=='CLOSED' for r in attempts(a)) for a in accounts),30)
        started=False
        record('entry-stop pair closed',side=side)
        return {a.pk:2 for a in accounts}
    finally:
        if started:send(mid+100,'Close this here',mid)
