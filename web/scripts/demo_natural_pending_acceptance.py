"""One bounded pending pair per broker, natural fills and actual entry-stop proof."""
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR
import time


def can_move_to_entry(snapshot):
    positions=snapshot.get('position_details',[])
    if snapshot.get('quote_status')!='FRESH_DEMO_QUOTE' or not positions or snapshot.get('pending'):
        return False
    gap=max(Decimal(str(snapshot['stops_distance'])),Decimal(str(snapshot['freeze_distance'])))
    gap+=Decimal(str(snapshot['tick_size']))
    return all((Decimal(str(snapshot['bid']))-Decimal(str(p['price_open'])) if p['type']==0
                else Decimal(str(p['price_open']))-Decimal(str(snapshot['ask'])))>gap for p in positions)


def all_entry_stops(snapshot,initial):
    positions=snapshot.get('position_details',[])
    original={p['identifier']:p for p in initial.get('position_details',[])}
    tick=Decimal(str(snapshot.get('tick_size',0)))
    return bool(positions) and tick>0 and not snapshot.get('pending') and all(
        p['identifier'] in original and p['volume']==original[p['identifier']]['volume']
        and p['type']==original[p['identifier']]['type']
        and abs(Decimal(str(p['sl']))-Decimal(str(p['price_open'])))<tick/1000 for p in positions)


def limit_levels(snaps,side):
    if side not in ('BUY','SELL'):raise ValueError('Explicit pending test side required')
    gap=max(Decimal('1'),*(Decimal(str(s['stops_distance']))+Decimal(str(s['tick_size'])) for s in snaps))
    entry=((max(Decimal(str(s['ask'])) for s in snaps)+gap).to_integral_value(rounding=ROUND_CEILING)
        if side=='SELL' else (min(Decimal(str(s['bid'])) for s in snaps)-gap).to_integral_value(rounding=ROUND_FLOOR))
    sign=1 if side=='BUY' else -1
    return entry,entry+sign*5,entry+sign*10,entry-sign*20


def exercise_natural(*,accounts,send,attempts,record,pump,wait_for,mid,snapshot,disconnect,side='SELL'):
    snaps={a.pk:snapshot(a) for a in accounts}
    if any(s.get('status')!='FRESH_DEMO_QUOTE' or s['positions'] or s['pending'] for s in snaps.values()):
        raise RuntimeError('Fresh flat demo accounts required')
    # Same gold contract and existing lot/SL rules. One resting pair only;
    # never chase the price or turn an unfilled limit into a market order.
    entry,tp1,tp2,sl=limit_levels(list(snaps.values()),side)
    text=(f'NEW TRADE IDEA\nXAUUSD {side} LIMIT {entry}\nTP 1 {tp1}\nTP 2 {tp2}\n'
          f'SL @ {sl}\nTrade accordingly and only trade with money you can afford to LOSE')
    try:
        send(mid,text)
        ids={a.pk:sorted(r.get('order_ticket',0) for r in attempts(a)) for a in accounts}
        if any(len(ids[a.pk])!=2 or not all(ids[a.pk]) for a in accounts):
            raise RuntimeError('Both pending allocations must have verified native tickets')
        record('natural pending accepted',entry=str(entry),brokers=[a.broker for a in accounts])
        disconnect(30)
        if any(sorted(r.get('order_ticket',0) for r in attempts(a))!=ids[a.pk] for a in accounts):
            raise RuntimeError('Gateway recovery changed original order identities')
        record('gateway restored',seconds=30,order_identities_unchanged=True)
        deadline=time.monotonic()+180
        fills={};entry_proof={a.broker:False for a in accounts}
        sent_be=False
        while time.monotonic()<deadline:
            for _ in range(2):pump()
            snaps={a.pk:snapshot(a) for a in accounts}
            for a in accounts:
                rows=attempts(a)
                fills[a.broker]=sum(r['status'] in ('FILLED','CLOSED') and bool(r.get('position_id')) for r in rows)
            if all(can_move_to_entry(s) for s in snaps.values()) and not sent_be:
                initial=snaps
                send(mid+1,'Move SL to entry',mid);sent_be=True
                observed={a.pk:snapshot(a) for a in accounts}
                entry_proof={a.broker:all_entry_stops(observed[a.pk],initial[a.pk]) for a in accounts}
                record('entry stop broker evidence',confirmed=entry_proof)
                if all(entry_proof.values()):break
            if all(len(attempts(a))==2 and all(r['status']=='CLOSED' for r in attempts(a)) for a in accounts):break
        record('natural fill coverage',filled_allocations=fills,entry_stops=entry_proof,
               market_decided=True,timeout_seconds=180)
    finally:
        # Always reconcile cancellation/closure of this exact test receipt. A
        # fill during cancellation is managed as a position, never assumed flat.
        cleanup_errors=[]
        for offset,text in ((100,'CANCEL'),(101,'Close this here')):
            try:send(mid+offset,text,mid)
            except Exception as error:
                # Still attempt the second exact-target instruction if delivery
                # of the first fails; neither absence nor a queue ack proves flat.
                cleanup_errors.append(type(error).__name__)
                record('cleanup delivery not confirmed',instruction=text,error_type=type(error).__name__)
        wait_for(lambda:all(len(attempts(a))==2 and all(r['status'] in ('CLOSED','CANCELED','EXPIRED')
            for r in attempts(a)) for a in accounts),30)
        if any(snapshot(a)['pending'] or snapshot(a)['positions'] for a in accounts):
            raise RuntimeError('Test exposure remains after cleanup')
        record('gateway delivery and broker cleanup verified after reconnect',cleanup_delivery_errors=cleanup_errors)
    return {a.pk:2 for a in accounts}
