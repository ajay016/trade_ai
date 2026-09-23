"""Causal broker-only minute features and nonoverlapping episode candidates.

These are inputs, never trade outcomes or certified training examples.
"""
from collections import Counter, deque
from datetime import UTC, datetime
import gzip
import hashlib
from io import BytesIO
import json
import math
from pathlib import Path

import numpy as np

from trading_app.p2.config import local_path
from trading_app.p2.independent_history import RELATIVE, DTYPE, registered
from trading_app.p2.ml_preparation import digest
from trading_app.p2.storage.journal import WriterLock, atomic_json

OUTPUT = 'data/p2/research/hold_replace_v2'
SPLITS = ('train', 'validation', 'test')
MINUTE = 60000


def milliseconds(value):
    at = datetime.fromisoformat(value)
    if at.tzinfo is None:
        raise ValueError('P2_INPUT_TIMEZONE_REQUIRED')
    return int(at.timestamp()*1000)


def iso(value):
    return datetime.fromtimestamp(value/1000, UTC).isoformat()


def minute_bars(ticks, received_at):
    """Aggregate one aligned six-hour page; no fill-forward and no future close."""
    if not len(ticks):
        return
    stamp, bid, ask = (ticks[k] for k in DTYPE.names)
    if np.any(np.diff(stamp) < 0):
        raise ValueError('P2_INPUT_REGRESSING_SOURCE')
    starts = np.r_[0, np.flatnonzero(np.diff(stamp//MINUTE)) + 1]
    stops = np.r_[starts[1:], len(ticks)]
    for a, b in zip(starts, stops):
        t, x, y = stamp[a:b], bid[a:b], ask[a:b]
        begin = int(t[0]//MINUTE*MINUTE); end = begin+MINUTE
        invalid = not bool(np.all(np.isfinite(x) & np.isfinite(y) & (x > 0) & (y >= x)))
        conflict = (np.diff(t) == 0) & ((np.diff(x) != 0) | (np.diff(y) != 0))
        closing = t == t[-1]
        close_ambiguous = bool(np.any(x[closing] != x[-1]) or np.any(y[closing] != y[-1]))
        gap = bool(t[0]-begin > 5000 or end-t[-1] > 5000 or np.any(np.diff(t) > 5000))
        reasons = [name for name, flag in [('INVALID_PRICE', invalid), ('QUOTE_GAP', gap),
                   ('AMBIGUOUS_CLOSE', close_ambiguous)] if flag]
        yield {'close_msc': end, 'received_at': received_at, 'ticks': int(b-a),
               'valid': not reasons, 'reasons': reasons, 'ambiguous_tick_pairs': int(conflict.sum()),
               'bid_high': float(x.max()) if not invalid else None,
               'bid_low': float(x.min()) if not invalid else None,
               'bid_close': float(x[-1]) if not invalid else None,
               'mid_close': float((x[-1]+y[-1])/2) if not invalid else None,
               'spread_close': float(y[-1]-x[-1]) if not invalid else None}


class FeatureStream:
    def __init__(self, protocol):
        self.bounds = {k: tuple(milliseconds(v) for v in protocol['split'][k]) for k in SPLITS}
        self.history = deque(maxlen=61)
        self.split = None; self.prior = None; self.next_candidate = 0

    def push(self, bar):
        at = bar['close_msc']
        split = next((k for k, (a,b) in self.bounds.items() if a <= at < b), None)
        if split is None:
            return None
        # Reset on split boundaries and missing minutes; no earlier-fold warmup.
        if split != self.split or self.prior is None or at != self.prior+MINUTE:
            self.history.clear()
        if split != self.split:
            self.next_candidate = 0
        self.split, self.prior = split, at
        row = {'split': split, 'available_at': iso(at), 'source_received_at': bar['received_at'],
               'basis': 'HISTORICAL_SOURCE_TIME_RECONSTRUCTION', 'status': 'WARMUP',
               'side': None, 'candidate': False, 'features': None, 'position_features': None,
               'label': None, 'quality_reasons': bar['reasons'],
               'ambiguous_tick_pairs': bar['ambiguous_tick_pairs']}
        if not bar['valid']:
            self.history.clear(); row['status'] = 'INVALID_BAR'; return row
        # A bar ending exactly at split start belongs to the earlier interval.
        if at-MINUTE < self.bounds[split][0]:
            self.history.clear(); row['status'] = 'BOUNDARY_WARMUP'; return row
        self.history.append(bar)
        if len(self.history) < 61:
            return row
        bars = list(self.history); current = bars[-1]
        ranges = [max(bars[i]['bid_high']-bars[i]['bid_low'],
                      abs(bars[i]['bid_high']-bars[i-1]['bid_close']),
                      abs(bars[i]['bid_low']-bars[i-1]['bid_close'])) for i in range(47,61)]
        atr = sum(ranges)/14
        if atr <= 0:
            row['status'] = 'ZERO_VOLATILITY'; return row
        high = max(b['bid_high'] for b in bars[-21:-1])
        low = min(b['bid_low'] for b in bars[-21:-1])
        side = 1 if current['bid_close'] > high else -1 if current['bid_close'] < low else 0
        mid = current['mid_close']
        features = {f'mid_return_{n}m': mid/bars[-1-n]['mid_close']-1 for n in (1,5,15,60)}
        minute = (at//MINUTE) % 1440
        features.update(atr14=atr, atr14_over_mid=atr/mid,
            spread_over_atr14=current['spread_close']/atr,
            breakout_distance_atr14=((current['bid_close']-high) if side==1 else
                                    (low-current['bid_close']) if side==-1 else 0)/atr,
            utc_minute_sin=math.sin(2*math.pi*minute/1440), utc_minute_cos=math.cos(2*math.pi*minute/1440))
        row.update(status='NO_ACTION' if not side else 'BREAKOUT',
                   side='BUY' if side==1 else 'SELL' if side==-1 else None, features=features)
        if side:
            if at < self.bounds[split][0]+120*MINUTE:
                row['status'] = 'SPLIT_EMBARGO'
            elif at+120*MINUTE >= self.bounds[split][1]:
                row['status'] = 'HORIZON_CROSSES_SPLIT'
            elif at < self.next_candidate:
                row['status'] = 'EXISTING_CANDIDATE_WINDOW'
            else:
                row.update(status='ORIGINAL_CANDIDATE', candidate=True, horizon_until=iso(at+120*MINUTE))
                self.next_candidate = at+120*MINUTE
        return row


def load_plan(root):
    path = root / 'docs/p2_ml_protocol_v2.json'
    if path.stat().st_size > 100000:
        raise ValueError('P2_INPUT_PROTOCOL_TOO_LARGE')
    plan = json.loads(path.read_text())
    if (plan['version'] != 'p2-hold-replace-broker-only-v2' or plan['training_enabled']
            or plan['orders_enabled'] or plan['independent_setup']['warmup_bars'] != 61):
        raise ValueError('P2_INPUT_PROTOCOL_INVALID')
    bounds = [tuple(milliseconds(v) for v in plan['split'][k]) for k in SPLITS]
    if any(a >= b for a,b in bounds) or any(a[1] != b[0] for a,b in zip(bounds,bounds[1:])):
        raise ValueError('P2_INPUT_SPLIT_INVALID')
    return plan


def source_bars(root, manifest):
    last_end = None; total = 0
    for index, page in enumerate(manifest['pages']):
        name = f'p{index:04d}.npz'
        if page['file'] != name:
            raise ValueError('P2_INPUT_SOURCE_PAGE_NAME')
        a = milliseconds(page['requested_from_utc']); b = milliseconds(page['requested_until_utc_exclusive'])
        if a % MINUTE or b % MINUTE or a >= b or (last_end is not None and a != last_end):
            raise ValueError('P2_INPUT_SOURCE_PAGE_INTERVAL')
        last_end = b
        path = local_path(root, RELATIVE+'/'+name)
        if path.stat().st_size != page['bytes'] or page['bytes'] > 30000000:
            raise ValueError('P2_INPUT_SOURCE_PAGE_SIZE')
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != page['sha256']:
            raise ValueError('P2_INPUT_SOURCE_HASH_MISMATCH')
        # Hash the exact bytes subsequently decoded, not an earlier file read.
        with np.load(BytesIO(raw), allow_pickle=False) as archive:
            ticks = archive['ticks']
            if ticks.dtype != DTYPE or ticks.ndim != 1 or len(ticks) != page['rows'] or len(ticks)>1000000:
                raise ValueError('P2_INPUT_SOURCE_ROWS_INVALID')
            if len(ticks) and (int(ticks['time_msc'].min()) < a or int(ticks['time_msc'].max()) >= b):
                raise ValueError('P2_INPUT_SOURCE_OUT_OF_WINDOW')
            total += len(ticks)
            if total > 30000000:
                raise ValueError('P2_INPUT_SOURCE_ROW_BOUND')
            yield from minute_bars(ticks, page['received_at'])
    if total != manifest['rows']:
        raise ValueError('P2_INPUT_SOURCE_TOTAL_MISMATCH')


def readiness(counts, plan):
    minima = dict(zip(SPLITS, (plan['readiness']['min_train_resolved_decisions'],
        plan['readiness']['min_validation_resolved_decisions'], plan['readiness']['min_test_resolved_nonoverlapping_decisions'])))
    missing = ['PAIRED_POSITION_REPLAY_AND_LABELS_NOT_BUILT', 'HISTORICAL_COST_AND_CONSTRAINT_EVIDENCE',
               'TRAINING_ELIGIBILITY_EVIDENCE', 'FINAL_CENSORING_AND_INDEPENDENCE_AUDIT']
    for key in SPLITS:
        if counts[key].get('ORIGINAL_CANDIDATE', 0) < minima[key]:
            missing.append(key.upper()+'_CANDIDATE_UPPER_BOUND_BELOW_REQUIRED_DECISIONS')
    return {'status': 'NOT_READY', 'missing_evidence': missing,
            'candidate_counts_are_upper_bounds': True, 'resolved_training_examples': 0,
            'minimum_resolved_decisions': minima, 'training_fits': 0, 'orders_sent': 0}


def build(root):
    root = Path(root).resolve(); plan = load_plan(root)
    folder = local_path(root, OUTPUT)
    source_path = local_path(root, RELATIVE+'/manifest.json')
    raw_manifest = source_path.read_bytes()
    if len(raw_manifest) > 10000000:
        raise ValueError('P2_INPUT_SOURCE_MANIFEST_BOUND')
    source = json.loads(raw_manifest)
    if (source['protocol_digest'] != registered(root)['digest'] or source['state'] != 'QUERY_COMPLETE'
            or len(source['pages']) > 1460 or source['rows'] > 30000000):
        raise ValueError('P2_INPUT_SOURCE_NOT_COMPLETE')
    binding = {'protocol_digest': digest(plan), 'source_sha256': hashlib.sha256(raw_manifest).hexdigest()}
    with WriterLock(local_path(root, '.secrets/p2/causal_inputs.lock')):
        if (folder/'manifest.json').exists():
            saved = inspect(root)
            if saved['binding'] != binding:
                raise ValueError('P2_INPUT_BINDING_CHANGED')
            return saved['report']
        if folder.exists():
            raise ValueError('P2_INPUT_PARTIAL_BUILD_REQUIRES_REVIEW')
        folder.mkdir(parents=True)
        atomic_json(folder/'protocol.json', {'binding': binding, 'protocol': plan})
        machine = FeatureStream(plan); counts = {k: Counter() for k in SPLITS}; days = {k:set() for k in SPLITS}
        outputs = {}; rows = 0
        from contextlib import ExitStack
        with ExitStack() as stack:
            streams = {k: stack.enter_context(gzip.open(folder/(k+'.inputs.jsonl.gz'), 'wt', encoding='utf-8')) for k in SPLITS}
            for bar in source_bars(root, source):
                row = machine.push(bar)
                if row is None:
                    continue
                rows += 1
                if rows > 527040:
                    raise ValueError('P2_INPUT_MINUTE_BOUND')
                key = row['split']; counts[key][row['status']] += 1
                counts[key]['rows'] += 1
                counts[key]['ambiguous_tick_pairs'] += row['ambiguous_tick_pairs']
                for reason in row['quality_reasons']:
                    counts[key]['quality_'+reason] += 1
                if row['features'] is not None:
                    days[key].add(row['available_at'][:10]); counts[key]['feature_rows'] += 1
                streams[key].write(json.dumps(row, allow_nan=False, separators=(',', ':'))+'\n')
        if hashlib.sha256(source_path.read_bytes()).hexdigest() != binding['source_sha256']:
            raise ValueError('P2_INPUT_SOURCE_CHANGED_DURING_BUILD')
        for key in SPLITS:
            path = folder/(key+'.inputs.jsonl.gz')
            outputs[key] = {'file': path.name, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                            'bytes': path.stat().st_size}
        result = readiness(counts, plan)
        result.update(counts={k:dict(v) for k,v in counts.items()}, feature_market_dates={k:len(v) for k,v in days.items()},
                      source_ticks=source['rows'], input_rows=rows, labels_created=0,
                      protocol_version=plan['version'], generated_at=datetime.now(UTC).isoformat())
        if len(days['test']) < plan['readiness']['min_test_market_days']:
            result['missing_evidence'].append('FEWER_THAN_REQUIRED_TEST_FEATURE_DATES')
        atomic_json(folder/'manifest.json', {'binding':binding, 'files':outputs, 'report':result})
        return result


def inspect(root):
    root = Path(root).resolve(); folder = local_path(root, OUTPUT)
    saved = json.loads((folder/'manifest.json').read_text())
    registration = json.loads((folder/'protocol.json').read_text())
    if (registration['binding'] != saved['binding'] or digest(registration['protocol']) != saved['binding']['protocol_digest']
            or digest(load_plan(root)) != saved['binding']['protocol_digest']):
        raise ValueError('P2_INPUT_PROTOCOL_BINDING_MISMATCH')
    if hashlib.sha256(local_path(root, RELATIVE+'/manifest.json').read_bytes()).hexdigest() != saved['binding']['source_sha256']:
        raise ValueError('P2_INPUT_SOURCE_BINDING_MISMATCH')
    for key in SPLITS:
        item = saved['files'][key]
        if item['file'] != key+'.inputs.jsonl.gz':
            raise ValueError('P2_INPUT_OUTPUT_NAME_INVALID')
        path = local_path(root, OUTPUT+'/'+item['file'])
        if path.stat().st_size != item['bytes'] or item['bytes'] > 200000000:
            raise ValueError('P2_INPUT_OUTPUT_SIZE_INVALID')
        if hashlib.sha256(path.read_bytes()).hexdigest() != item['sha256']:
            raise ValueError('P2_INPUT_OUTPUT_HASH_MISMATCH')
    return saved
