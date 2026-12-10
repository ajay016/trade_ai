"""Trade group layout. Quantities use exact Decimal broker increments."""
from decimal import Decimal, ROUND_CEILING
from math import lcm

from trading_app.p2.shadow.inputs import number


def volumes(base, target_count, minimum, step):
    if target_count not in (2, 3):
        raise ValueError('P2_DEMO_PROTECTION_INVALID')
    minimum = number(minimum, positive=True)
    step = number(step, positive=True)
    scale = 10 ** max(2, -step.as_tuple().exponent)
    unit = Decimal(lcm(int(step * scale), scale // 100)) / scale
    if base % unit or base < minimum:
        raise ValueError('P2_DEMO_VOLUME_INVALID')
    if target_count == 2:
        return {1: base, 2: base}
    units = int(2 * base / unit)
    smallest = int((minimum / unit).to_integral_value(rounding=ROUND_CEILING))
    if units < 3 * smallest:
        return {1: base, 3: base}
    each, remainder = divmod(units, 3)
    return {i: unit * (each + (i <= remainder)) for i in (1, 2, 3)}


def valid_group(allocations):
    return sorted(allocations) in ([1, 2], [1, 3], [1, 2, 3])
