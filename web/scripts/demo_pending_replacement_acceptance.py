"""Opt-in isolated two-broker replacement acceptance; no direct order API."""
from decimal import Decimal, ROUND_CEILING
from demo_pending_acceptance import pending_signature


def exercise_replacement(*,accounts,send,attempts,record,wait_for,mid,snapshot):
    quotes={a.pk:snapshot(a) for a in accounts}
    if any(s.get('status')!='FRESH_DEMO_QUOTE' or s['positions'] or s['pending'] for s in quotes.values()):
        raise RuntimeError('Fresh flat demo accounts required for replacement acceptance')
    entry=(max(Decimal(str(s['ask'])) for s in quotes.values())+50).to_integral_value(rounding=ROUND_CEILING)
    def contract(price):
        return (f'NEW TRADE IDEA\nXAUUSD SELL LIMIT {price}\nTP 1 {price-5}\nTP 2 {price-10}\n'
                f'SL @ {price+20}\nTrade accordingly and only trade with money you can afford to LOSE')
    started=False;completed=False
    try:
        started=True;send(mid,contract(entry))
        original={a.pk:pending_signature(attempts(a)) for a in accounts}
        send(mid+1,'Change sell limit to this\n'+contract(entry+5),mid)
        def replaced(a):
            rows=attempts(a)
            return (len(rows)==4 and sum(r['status']=='CANCELED' for r in rows)==2
                    and sum(r['status']=='PENDING' for r in rows)==2)
        wait_for(lambda:all(replaced(a) for a in accounts),30)
        signatures={a.pk:pending_signature([r for r in attempts(a) if r['status']=='PENDING']) for a in accounts}
        for a in accounts:
            if set(signatures[a.pk]) & set(original[a.pk]):raise RuntimeError('Replacement reused original identity')
            record('replacement verified',broker=a.broker,original_canceled=2,new_pending=2)
        # Old reply identity must not resolve to the replacement's orders.
        send(mid+2,'CANCEL',mid)
        for a in accounts:
            if pending_signature([r for r in attempts(a) if r['status']=='PENDING'])!=signatures[a.pk]:
                raise RuntimeError('Old reference changed replacement orders')
        send(mid+3,'CANCEL',mid+1)
        wait_for(lambda:all(len(attempts(a))==4 and all(r['status']=='CANCELED' for r in attempts(a)) for a in accounts),30)
        for a in accounts:
            proof=snapshot(a)
            if proof['positions'] or proof['pending']:raise RuntimeError('Replacement acceptance not flat')
            record('replacement cancellation verified',broker=a.broker,positions=0,pending=0)
        completed=True
        return {a.pk:4 for a in accounts}
    finally:
        if started and not completed:
            # Cleanup remains exact-message scoped; a fill race is never hidden.
            for offset,target in ((100,mid),(102,mid+1)):
                send(mid+offset,'CANCEL',target)
                send(mid+offset+1,'Close this here',target)
