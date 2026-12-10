"""One-account losing-only reversal qualification. No broker side effects here."""
from decimal import Decimal
from trading_app.p2.shadow.inputs import number
from trading_app.p2.demo.quote_guard import DecisionRejected

POLICY = 'LOSING_OPPOSITE_V1'


def preview(signal, record, facts, settings, now, *, require_losing=True):
    from trading_app.p2.demo.engine import plans
    legs=record.get('legs',[])
    if sorted(l['request']['allocation'] for l in legs)!=record.get('allocations', [1, 2]):
        raise ValueError('P2_DEMO_REPLACEMENT_COMPLETE_PAIR_REQUIRED')
    requests=[l['request'] for l in legs];sides={r['side'] for r in requests}
    keys={r['signal_key'] for r in requests};clients={r['client_key'] for r in requests}
    if len(sides)!=1 or len(keys)!=1:
        raise ValueError('P2_DEMO_REPLACEMENT_COMPLETE_PAIR_REQUIRED')
    if signal.get('entry_kind')!='PROVIDER_PRICE':
        raise ValueError('P2_DEMO_REPLACEMENT_MARKET_ONLY')
    if signal['side'] in sides:
        raise ValueError('P2_DEMO_REPLACEMENT_SAME_DIRECTION')
    positions=facts['positions']
    if (facts['pending_orders'] or not 1<=len(positions)<=len(legs) or
        len({p.get('client_key') for p in positions})!=len(positions) or
        any(p.get('client_key') not in clients or p.get('signal_key') not in keys for p in positions)):
        raise ValueError('P2_DEMO_REPLACEMENT_EXPOSURE_UNKNOWN')
    from trading_app.p2.demo.native_broker import signed
    floating=sum((signed(p['floating_net_usd']) for p in positions),Decimal(0))
    audit=dict(policy=POLICY,floating_open_usd=str(floating),open_allocations=len(positions),
               checked_at=now.isoformat(),quote_at=facts['quote_at'])
    if require_losing and floating>=0:
        raise DecisionRejected('P2_DEMO_REPLACEMENT_NOT_LOSING',audit)
    # Snapshot loss usage ALREADY includes floating losses. Only add closing
    # slippage/cost allowance, never count the same floating loss twice. Keep the
    # currently available margin rather than assuming broker release in advance.
    buffer=number(settings.cost_buffer_usd)+sum(number(p['volume'])*number(facts['contract_size'])*
                                              number(settings.slippage_buffer) for p in positions)
    projected=dict(facts,positions=[],pending_orders=[],
                   loss_used_usd=str(number(facts['loss_used_usd'])+buffer),
                   equity_usd=str(number(facts['equity_usd'])-buffer),
                   margin_free=str(max(Decimal(0),number(facts['margin_free'])-buffer)))
    # Durable JSON object keys are strings; normalize only the numbered targets.
    signal=dict(signal,targets={int(k):v for k,v in signal['targets'].items()})
    requests=plans(signal,projected,settings,now)
    audit.update(close_buffer_usd=str(buffer),projected_loss_used_usd=projected['loss_used_usd'])
    return requests,projected,audit
