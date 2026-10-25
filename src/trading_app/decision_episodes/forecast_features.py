"""Explicit past-only inputs for market forecasting, independent of positions."""

from math import isfinite

from trading_app.decision_episodes.chart_features import FRAMES, utc
from trading_app.decision_episodes.setup_states import FAMILIES, SETUP_FRAMES

STATES = ('ABSENT', 'FORMING', 'TRIGGERED', 'FAILED', 'INVALIDATED', 'EXPIRED')
BASIC = (
    'return_1', 'return_3', 'return_5', 'return_20', 'return_60',
    'efficiency_5', 'efficiency_20', 'efficiency_60',
    'body_fraction', 'upper_wick_fraction', 'lower_wick_fraction',
    'atr20', 'range', 'gap', 'tick_volume',
)
GRAPH = (
    'distance_prior20_high_V', 'distance_prior20_low_V', 'donchian_position',
    'compression20_60', 'expansion', 'range_break_up', 'range_break_down',
    'ema20_distance_V', 'ema20_slope_V', 'ema60_distance_V', 'ema60_slope_V',
    'sma20_distance_V', 'sma60_distance_V', 'rsi14', 'rsi14_slope',
    'bollinger_width_V', 'bollinger_position', 'deceleration',
)
PIVOT = ('high_age_bars', 'low_age_bars', 'high_spacing', 'low_spacing',
         'high_rsi_divergence', 'low_rsi_divergence', 'break_up', 'break_down')
CHANNEL = ('upper_slope_V', 'lower_slope_V', 'upper_distance_V', 'lower_distance_V')
STRENGTHS = ('distance_V', 'touch_count', 'age_bars', 'rejection_wick_fraction', 'break_distance_V')


def feature_schema():
    """Fixed allowlist prevents accidental inclusion of labels or identifiers."""
    columns = []
    def add(name, group, categories=None):
        columns.append({'name': name, 'group': group, 'categories': categories})
    for name in ('utc_hour', 'utc_weekday'):
        add(name, 'BASIC')
    for frame in FRAMES:
        for key in BASIC:
            add(f'{frame}.{key}', 'BASIC')
        for key in GRAPH:
            add(f'{frame}.{key}', 'GRAPH')
        for k in (2, 5):
            for key in PIVOT:
                add(f'{frame}.k{k}_{key}', 'GRAPH')
            add(f'{frame}.k{k}_structure', 'GRAPH', ['DOWN', 'MIXED', 'UP'])
            for key in CHANNEL:
                add(f'{frame}.k{k}_channel.{key}', 'GRAPH')
    for frame in SETUP_FRAMES:
        for k in (2, 5):
            for side in ('LONG', 'SHORT'):
                for family in FAMILIES:
                    prefix = f'{frame}.k{k}.{side}.{family}'
                    add(prefix + '.state', 'SETUP', list(STATES))
                    add(prefix + '.entered_triggered', 'SETUP')
                    for field in STRENGTHS:
                        add(prefix + '.' + field, 'SETUP')
    return columns


SCHEMA = feature_schema()


def number(value):
    if value is None:
        return float('nan')
    if not isinstance(value, (int, float)) or not isfinite(value):
        raise ValueError('non-numeric or nonfinite feature')
    return float(value)


def expected_end(timestamp, minutes):
    return int(timestamp.timestamp()) // (minutes * 60) * minutes * 60


def chart_inputs(row):
    """No label argument: future answers cannot influence feature selection."""
    time = utc(row['checkpoint_utc'])
    if utc(row['available_at']) != time:
        raise ValueError('chart availability differs from decision')
    values, missing = [time.hour, time.weekday()], {}
    for frame, minutes in FRAMES.items():
        snap = row['values'][frame]
        v = snap['values']
        if v is None:
            if not snap.get('missing_reason'):
                raise ValueError('missing chart frame lacks reason')
            missing[frame] = snap['missing_reason']
            v = {}
        else:
            end = utc(snap['input_end'])
            if end != utc(snap['available_at']) or end.timestamp() != expected_end(time, minutes):
                raise ValueError('future or stale chart frame')
            for key, value in v.items():
                if key.endswith(('_confirmed_at', '_pivot_at')) and value is not None and utc(value) > end:
                    raise ValueError('future pivot timestamp')
        values.extend(number(v.get(k)) for k in BASIC)
        values.extend(number(v.get(k)) for k in GRAPH)
        for k in (2, 5):
            values.extend(number(v.get(f'k{k}_{key}')) for key in PIVOT)
            structure = v.get(f'k{k}_structure')
            if structure not in (None, 'DOWN', 'MIXED', 'UP'):
                raise ValueError('unknown structure category')
            values.append(float('nan') if structure is None else ['DOWN', 'MIXED', 'UP'].index(structure))
            channel = v.get(f'k{k}_channel') or {}
            values.extend(number(channel.get(key)) for key in CHANNEL)
    # These frames remain deliberately unavailable; no fabricated calendar.
    missing.update({f: 'UNBOUND_TRADING_CALENDAR' for f in ('H4', 'D1')})
    return values, missing


def setup_inputs(cache, timestamp):
    """As-of join only the latest expected completed bucket, never stale state."""
    values, missing = [], {}
    for frame, minutes in SETUP_FRAMES.items():
        snap = cache.get(frame)
        if snap is None or utc(snap['available_at']).timestamp() != expected_end(timestamp, minutes):
            missing[frame] = 'NO_COMPLETE_EXPECTED_BUCKET'
            rows = {}
        else:
            rows = {(r['pivot_k'], r['side'], r['family']): r for r in snap['setups']}
            expected = {(k, s, f) for k in (2, 5) for s in ('LONG', 'SHORT') for f in FAMILIES}
            if set(rows) != expected or len(snap['setups']) != len(expected):
                raise ValueError('setup identity inventory mismatch')
        for k in (2, 5):
            for side in ('LONG', 'SHORT'):
                for family in FAMILIES:
                    r = rows.get((k, side, family))
                    if r is None:
                        values.extend([float('nan')] * 7)
                        continue
                    at = utc(r['available_at'])
                    if at != utc(snap['available_at']) or at > timestamp:
                        raise ValueError('future setup state')
                    if r['origin_at'] is not None and utc(r['origin_at']) > at:
                        raise ValueError('future setup origin')
                    if r['state'] not in STATES or type(r['entered_triggered']) is not bool:
                        raise ValueError('invalid setup state')
                    # Unknown context is not a genuine ABSENT observation.
                    unavailable = bool(r['missing_reason'])
                    values.extend([float('nan') if unavailable else STATES.index(r['state']),
                                   float('nan') if unavailable else float(r['entered_triggered'])])
                    values.extend(number(r['strengths'].get(key)) for key in STRENGTHS)
    return values, missing
