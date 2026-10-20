"""Owner price-distance policy; never a dollar loss limit or an order sender."""
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR

from trading_app.p2.shadow.inputs import number

POLICY = 'SL20_SKIP30_V1'


def select(stop, entry, side, tick, *, management=False):
    stop, entry, tick = (number(v, positive=True) for v in (stop, entry, tick))
    if side not in ('BUY', 'SELL'):
        raise ValueError('P2_STOP_DISTANCE_SIDE_INVALID')
    sign = Decimal(1) if side == 'BUY' else Decimal(-1)
    distance = sign * (entry - stop)
    if distance >= 30:
        raise ValueError('P2_STOP_DISTANCE_30_OR_MORE')
    if distance <= 0 and not management:
        raise ValueError('P2_DEMO_PROTECTION_INVALID')
    effective = stop
    if distance > 20:
        # Round toward entry so a broker tick cannot widen the requested cap.
        effective = ((entry-sign*20)/tick).to_integral_value(
            rounding=ROUND_CEILING if sign == 1 else ROUND_FLOOR)*tick
    return effective, dict(policy=POLICY, reference_entry=str(entry),
                           provider_sl=str(stop), provider_distance=str(distance),
                           effective_sl=str(effective), capped=effective != stop)
