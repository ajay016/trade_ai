"""Causal chart-pattern proxies, not observations of institutional orders.

All definitions are fixed before the comparison. Completed M5/M15/H1 candles
only; recursive indicators advance on observed candles, with gaps disclosed.
No swing is retrospectively declared and no old feature row is rewritten.
"""

from collections import deque
from datetime import timedelta
from math import nan

from trading_app.decision_episodes.chart_features import Bar, utc

FRAMES = {'M5': 5, 'M15': 15, 'H1': 60}
FIELDS = {
    'SWEEP': ('bull_reclaim', 'bear_reclaim', 'low_breach_atr', 'high_breach_atr',
              'low_reclaim_atr', 'high_reclaim_atr', 'near_prior_high_bars', 'near_prior_low_bars'),
    'ZONES': tuple(f'{kind}_{side}_{field}' for kind in ('fvg', 'ob')
                   for side in ('bull', 'bear') for field in ('present', 'width_atr', 'distance_atr', 'age')),
    'INDICATORS': ('macd_atr', 'signal_atr', 'histogram_atr', 'plus_di', 'minus_di', 'adx', 'stochastic_k', 'stochastic_d'),
    'CANDLES': ('bull_engulf', 'bear_engulf', 'inside', 'outside', 'close_location',
                'range_atr', 'tick_activity_ratio', 'tick_weighted_mean_distance_atr'),
    'METADATA': ('observed_bars', 'last_gap_minutes', 'gaps_in_last_61'),
}
SCHEMA = [{'name': f'CONCEPT.{frame}.{field}', 'group': family, 'categories': None}
          for frame in FRAMES for family, fields in FIELDS.items() for field in fields]


class ConceptState:
    """One frame. Zone candidates become usable only at confirmation close."""

    def __init__(self, minutes):
        self.minutes = minutes
        self.bars = deque(maxlen=61)
        self.tr = deque(maxlen=20)
        self.dm = deque(maxlen=14)
        self.dx = deque(maxlen=14)
        self.ks = deque(maxlen=3)
        self.macds = deque(maxlen=9)
        self.ema = {12: None, 26: None}
        self.signal = self.wilder = self.adx = None
        self.zones = {}
        self.count = 0
        self.result = None

    def push(self, b):
        if b.end-b.start != timedelta(minutes=self.minutes) or int(b.start.timestamp()) % (60*self.minutes):
            raise ValueError('unaligned/incomplete concept candle')
        old = list(self.bars)
        p = old[-1] if old else None
        if p and b.start < p.end:
            raise ValueError('duplicate/overlapping concept candle')
        gap = (b.start-p.end).total_seconds()/60 if p else 0.
        contiguous = p is not None and gap == 0
        v = {key: nan for fields in FIELDS.values() for key in fields}
        # Use PREVIOUS candles for the event threshold: a large current candle
        # must not inflate the threshold used to decide whether it is large.
        atr = sum(self.tr)/20 if len(self.tr) == 20 else None
        scale = atr if atr is not None and atr > 0 else None
        if gap:
            self.zones.clear()  # don't call a weekend jump a fresh FVG/retest
        if p:
            tr = max(b.high-b.low, abs(b.high-p.close), abs(b.low-p.close))
            up, down = b.high-p.high, p.low-b.low
            dm = (tr, max(up, 0) if up > down else 0., max(down, 0) if down > up else 0.)
            self.tr.append(tr)
            self.dm.append(dm)
            if self.wilder is None and len(self.dm) == 14:
                self.wilder = [sum(t[i] for t in self.dm)/14 for i in range(3)]
            elif self.wilder is not None:
                self.wilder = [(13*a+x)/14 for a, x in zip(self.wilder, dm)]
            if self.wilder is not None and self.wilder[0] > 0:
                plus, minus = [100*x/self.wilder[0] for x in self.wilder[1:]]
                dx = 100*abs(plus-minus)/(plus+minus) if plus+minus else 0.
                self.dx.append(dx)
                if self.adx is None and len(self.dx) == 14:
                    self.adx = sum(self.dx)/14
                elif self.adx is not None:
                    self.adx = (13*self.adx+dx)/14
                v.update(plus_di=plus, minus_di=minus, adx=self.adx if self.adx is not None else nan)
        self.count += 1
        self.bars.append(b)
        bars = list(self.bars)
        for n in self.ema:
            if self.ema[n] is None and len(bars) >= n:
                self.ema[n] = sum(x.close for x in bars[-n:])/n
            elif self.ema[n] is not None:
                self.ema[n] += 2/(n+1)*(b.close-self.ema[n])
        if self.ema[26] is not None:
            macd = self.ema[12]-self.ema[26]
            self.macds.append(macd)
            if self.signal is None and len(self.macds) == 9:
                self.signal = sum(self.macds)/9
            elif self.signal is not None:
                self.signal += .2*(macd-self.signal)
            if scale:
                v['macd_atr'] = macd/scale
                if self.signal is not None:
                    v.update(signal_atr=self.signal/scale, histogram_atr=(macd-self.signal)/scale)
        if len(bars) >= 14:
            hi, lo = max(x.high for x in bars[-14:]), min(x.low for x in bars[-14:])
            if hi > lo:
                k = 100*(b.close-lo)/(hi-lo)
                self.ks.append(k)
                v['stochastic_k'] = k
                if len(self.ks) == 3:
                    v['stochastic_d'] = sum(self.ks)/3
            else:
                self.ks.clear()
        if contiguous:
            v.update(bull_engulf=float(p.close < p.open and b.close > b.open and b.open <= p.close and b.close >= p.open),
                     bear_engulf=float(p.close > p.open and b.close < b.open and b.open >= p.close and b.close <= p.open),
                     inside=float(b.high < p.high and b.low > p.low),
                     outside=float(b.high > p.high and b.low < p.low))
        if b.high > b.low:
            v['close_location'] = (b.close-b.low)/(b.high-b.low)
        if scale:
            v['range_atr'] = (b.high-b.low)/scale
            if len(old) >= 20:
                prior = old[-20:]
                hi, lo = max(x.high for x in prior), min(x.low for x in prior)
                # Counts are bars near an extreme, NOT independent touches or
                # known pools of stop orders. Both directions are represented.
                v.update(near_prior_high_bars=sum(abs(x.high-hi) <= .1*scale for x in prior),
                         near_prior_low_bars=sum(abs(x.low-lo) <= .1*scale for x in prior))
                if contiguous:
                    v.update(bull_reclaim=float(b.low < lo and b.close > lo),
                             bear_reclaim=float(b.high > hi and b.close < hi),
                             low_breach_atr=max(0, lo-b.low)/scale, high_breach_atr=max(0, b.high-hi)/scale,
                             low_reclaim_atr=(b.close-lo)/scale, high_reclaim_atr=(hi-b.close)/scale)
                volume = sum(x.tick_volume for x in prior)
                if volume > 0:
                    weighted = sum(((x.high+x.low+x.close)/3)*x.tick_volume for x in prior)/volume
                    v.update(tick_activity_ratio=b.tick_volume/(volume/20),
                             tick_weighted_mean_distance_atr=(b.close-weighted)/scale)
            # Invalidate existing zones BEFORE registering new confirmations.
            for key, (lo, hi, birth) in list(self.zones.items()):
                bull = key.endswith('bull')
                invalid = (b.low <= lo if bull else b.high >= hi) if key.startswith('fvg') else (b.close < lo if bull else b.close > hi)
                if invalid or self.count-birth > 20:
                    del self.zones[key]
            if contiguous and len(old) >= 2 and old[-2].end == p.start:
                if b.low > old[-2].high:
                    self.zones['fvg_bull'] = (old[-2].high, b.low, self.count)
                if b.high < old[-2].low:
                    self.zones['fvg_bear'] = (b.high, old[-2].low, self.count)
            if contiguous and len(old) >= 5 and all(a.end == c.start for a, c in zip(old[-5:], old[-4:])):
                bull = b.close > b.open
                breaks = b.close > max(x.high for x in old[-5:]) if bull else b.close < min(x.low for x in old[-5:])
                if breaks and abs(b.close-b.open) >= scale:
                    opposite = next((x for x in reversed(old[-5:]) if (x.close < x.open if bull else x.close > x.open)), None)
                    if opposite is not None:
                        self.zones['ob_bull' if bull else 'ob_bear'] = (opposite.low, opposite.high, self.count)
            for kind in ('fvg', 'ob'):
                for side in ('bull', 'bear'):
                    key = f'{kind}_{side}'
                    v[key+'_present'] = float(key in self.zones)
                    if key in self.zones:
                        lo, hi, birth = self.zones[key]
                        v.update({key+'_width_atr': (hi-lo)/scale, key+'_distance_atr': (b.close-(lo+hi)/2)/scale,
                                  key+'_age': self.count-birth})
        v.update(observed_bars=min(self.count, 61), last_gap_minutes=gap,
                 gaps_in_last_61=sum(a.end < c.start for a, c in zip(bars, bars[1:])))
        self.result = [float(v[k]) for fields in FIELDS.values() for k in fields]


class ConceptStream:
    """Read bound complete-frame snapshots and keep exact parent row alignment."""

    def __init__(self):
        self.states = {f: ConceptState(n) for f, n in FRAMES.items()}
        self.previous = None

    def push(self, row):
        checkpoint = utc(row['checkpoint_utc'])
        if utc(row['available_at']) != checkpoint or checkpoint.second or checkpoint.microsecond or checkpoint.minute % 5:
            raise ValueError('invalid concept checkpoint')
        if self.previous and checkpoint <= self.previous:
            raise ValueError('unordered concept checkpoints')
        self.previous = checkpoint
        result = []
        for frame, state in self.states.items():
            snap = row['values'][frame]
            values = snap['values']
            if values is None:
                if snap.get('missing_reason') != 'NO_COMPLETE_EXPECTED_BUCKET':
                    raise ValueError('unexpected missing concept frame')
                result.extend([nan]*sum(map(len, FIELDS.values())))
                continue
            end = utc(snap['input_end'])
            if utc(snap['available_at']) != end or int(end.timestamp()) != int(checkpoint.timestamp())//(state.minutes*60)*(state.minutes*60):
                raise ValueError('future/stale concept candle')
            b = Bar(end-timedelta(minutes=state.minutes), end,
                    *(float(values[k]) for k in ('open', 'high', 'low', 'close', 'spread_price')), values['tick_volume'])
            if state.bars and state.bars[-1].end == end:
                if b != state.bars[-1]:
                    raise ValueError('completed candle changed')
            else:
                state.push(b)
            result.extend(state.result)
        return result
