"""Past-only observed-candle context, distinct from continuous clock-time inputs.

No reset at a time gap, no synthetic candle, and no assumption about why a gap
exists. Recursive EMA/RSI advance once per observed COMPLETE bucket, not per hour
on a wall clock. The original strict ChartState implementation is unchanged.
"""

from collections import deque
from datetime import timedelta
from math import isfinite
from statistics import median

from trading_app.decision_episodes.chart_features import Bar, utc
from trading_app.decision_episodes.context_audit import FRAMES, REQUIRED

FIELDS = tuple(REQUIRED)
METADATA = ('bars_retained', 'span_minutes', 'missing_minutes', 'gap_count',
            'max_gap_minutes', 'bucket_age_minutes', 'cumulative_gap_count')
SCHEMA = [{'name': f'OBS_{frame}.{key}', 'group': 'OBSERVED_CONTEXT', 'categories': None}
          for frame in FRAMES for key in (*FIELDS, *METADATA)]


class ObservedContext:
    """Ten frozen measurements plus explicit gap/span metadata for one frame."""

    def __init__(self, minutes, tick_size):
        if minutes not in FRAMES.values() or not isfinite(tick_size) or tick_size <= 0:
            raise ValueError('unsupported context frame or tick size')
        self.minutes, self.tick_size = minutes, tick_size
        self.bars = deque(maxlen=61)
        self.tr = deque(maxlen=20)
        self.changes = deque(maxlen=14)
        self.ema = {20: None, 60: None}
        self.previous_ema = dict(self.ema)
        self.gain = self.loss = self.rsi = None
        self.total = self.gaps = 0
        self.cached = None

    def push(self, bar):
        if bar.end-bar.start != timedelta(minutes=self.minutes) or int(bar.start.timestamp()) % (self.minutes*60):
            raise ValueError('not a complete aligned context bucket')
        previous = self.bars[-1] if self.bars else None
        if previous is not None and bar.start < previous.end:
            raise ValueError('duplicate or overlapping context bucket')
        if previous is not None:
            self.gaps += int(bar.start > previous.end)
            # The price jump is observed at the next completed candle. Include
            # it in true range; do not invent intermediate candles or prices.
            self.tr.append(max(bar.high-bar.low, abs(bar.high-previous.close), abs(bar.low-previous.close)))
            change = bar.close-previous.close
            self.changes.append(change)
            if self.gain is None and len(self.changes) == 14:
                self.gain = sum(max(v, 0) for v in self.changes)/14
                self.loss = sum(max(-v, 0) for v in self.changes)/14
            elif self.gain is not None:
                self.gain = (13*self.gain+max(change, 0))/14
                self.loss = (13*self.loss+max(-change, 0))/14
            if self.gain is not None:
                self.rsi = 50. if self.gain+self.loss == 0 else 100*self.gain/(self.gain+self.loss)
        self.bars.append(bar)
        self.total += 1
        self.previous_ema = dict(self.ema)
        for n in self.ema:
            if self.ema[n] is None and len(self.bars) >= n:
                self.ema[n] = sum(b.close for b in list(self.bars)[-n:])/n
            elif self.ema[n] is not None:
                self.ema[n] += 2/(n+1)*(bar.close-self.ema[n])
        self.cached = None

    def values(self, checkpoint):
        if not self.bars:
            return [float('nan')]*len((*FIELDS, *METADATA))
        end = self.bars[-1].end
        expected = int(checkpoint.timestamp())//(self.minutes*60)*(self.minutes*60)
        if int(end.timestamp()) != expected or checkpoint < end:
            raise ValueError('stale or future context bucket')
        if self.cached is None:
            bars = list(self.bars)
            closes = [b.close for b in bars]
            atr = sum(self.tr)/20 if len(self.tr) == 20 else None
            scale = max(atr, median(b.spread for b in bars[-20:]), self.tick_size) if atr is not None else None
            v = dict.fromkeys(FIELDS)
            v.update(rsi14=self.rsi, atr20=atr)
            for n in (20, 60):
                if len(bars) > n:
                    v[f'return_{n}'] = (closes[-1]-closes[-n-1])/closes[-n-1]
                if scale is not None and self.ema[n] is not None:
                    v[f'ema{n}_distance_V'] = (closes[-1]-self.ema[n])/scale
            if len(bars) >= 60 and scale is not None:
                v['sma60_distance_V'] = (closes[-1]-sum(closes[-60:])/60)/scale
            if self.previous_ema[60] is not None and scale is not None:
                v['ema60_slope_V'] = (self.ema[60]-self.previous_ema[60])/scale
            if len(bars) == 61:
                travel = sum(abs(closes[i]-closes[i-1]) for i in range(1, 61))
                v['efficiency_60'] = abs(closes[-1]-closes[0])/travel if travel else None
                width60 = max(b.high for b in bars[:-1])-min(b.low for b in bars[:-1])
                width20 = max(b.high for b in bars[-21:-1])-min(b.low for b in bars[-21:-1])
                v['compression20_60'] = width20/width60 if width60 else None
            gaps = [(b.start-a.end).total_seconds()/60 for a, b in zip(bars, bars[1:])]
            # Window metadata describes the retained 61 buckets. Cumulative
            # gap count also exposes earlier gaps in recursive EMA/RSI state.
            v.update(bars_retained=len(bars), span_minutes=(end-bars[0].start).total_seconds()/60,
                     missing_minutes=sum(gaps), gap_count=sum(g > 0 for g in gaps),
                     max_gap_minutes=max(gaps, default=0), cumulative_gap_count=self.gaps)
            self.cached = v
        v = {**self.cached, 'bucket_age_minutes': (checkpoint-end).total_seconds()/60}
        return [float('nan') if v[k] is None else float(v[k]) for k in (*FIELDS, *METADATA)]


class ContextStream:
    """Extract complete candles from bound snapshots without reopening raw MT5."""

    def __init__(self, tick_size):
        self.states = {f: ObservedContext(n, tick_size) for f, n in FRAMES.items()}
        self.previous = None

    def push(self, row):
        checkpoint = utc(row['checkpoint_utc'])
        if utc(row['available_at']) != checkpoint or checkpoint.second or checkpoint.microsecond or checkpoint.minute % 5:
            raise ValueError('invalid checkpoint availability/cadence')
        if self.previous is not None and checkpoint <= self.previous:
            raise ValueError('duplicate or unordered context checkpoints')
        self.previous = checkpoint
        result = []
        for frame, state in self.states.items():
            snapshot = row['values'][frame]
            values = snapshot['values']
            if values is None:
                if snapshot.get('missing_reason') != 'NO_COMPLETE_EXPECTED_BUCKET':
                    raise ValueError('unexpected missing-frame reason')
                # Retain past state internally but never publish stale context
                # while the expected current complete bucket is unavailable.
                result.extend([float('nan')]*len((*FIELDS, *METADATA)))
                continue
            end = utc(snapshot['input_end'])
            expected = int(checkpoint.timestamp())//(state.minutes*60)*(state.minutes*60)
            if utc(snapshot['available_at']) != end or int(end.timestamp()) != expected:
                raise ValueError('future or stale source frame')
            bar = Bar(end-timedelta(minutes=state.minutes), end,
                      *(float(values[k]) for k in ('open', 'high', 'low', 'close', 'spread_price')),
                      values['tick_volume'])
            if state.bars and state.bars[-1].end == end:
                if state.bars[-1] != bar:
                    raise ValueError('same completed bucket changed across snapshots')
            else:
                state.push(bar)
            result.extend(state.values(checkpoint))
        return result
