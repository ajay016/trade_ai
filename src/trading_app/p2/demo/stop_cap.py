"""Owner-approved stop clipping for new pairs only, below $500 current equity."""
from decimal import ROUND_CEILING, ROUND_FLOOR
from trading_app.p2.shadow.inputs import number

POLICY = 'CAP_BELOW_500_V1'


def capped_stop(provider_sl, worst_entry, side, snapshot, settings):
    equity = number(snapshot['equity_usd'], positive=True)
    original = number(provider_sl, positive=True)
    cap = number(settings.max_combined_risk_usd, positive=True)
    scale = number(snapshot['contract_size'], positive=True)*number(settings.lots_per_allocation, positive=True)*2
    buffer = number(settings.cost_buffer_usd)
    effective = original
    if equity < 500 and abs(worst_entry-original)*scale+buffer > cap:
        distance = (cap-buffer)/scale
        if distance <= 0:
            raise ValueError('P2_DEMO_STOP_CAP_NO_ROOM')
        tick = number(snapshot['tick_size'], positive=True)
        long = side == 'BUY'
        bound = worst_entry-distance if long else worst_entry+distance
        # Round toward entry, never beyond the dollar cap. Broker stop/freeze,
        # loss-budget and margin checks still decide whether this is tradable.
        effective = (bound/tick).to_integral_value(rounding=ROUND_CEILING if long else ROUND_FLOOR)*tick
        if (long and effective < original) or (not long and effective > original):
            raise ValueError('P2_DEMO_STOP_CAP_WOULD_WIDEN')
    return effective, {'policy': POLICY, 'equity_at_selection': str(equity),
        'provider_sl': str(original), 'effective_sl': str(effective),
        'adjusted': effective != original, 'pair_risk_cap_usd': str(cap)}
