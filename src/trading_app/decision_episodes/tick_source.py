"""Read only protocol-bound quote chunks; bounded rolling cache, no MT5 imports."""

import gzip
import json
from array import array
from pathlib import Path

import numpy as np

from trading_app.decision_episodes.artifacts import _contained, _dataset_root, _reject_constant, _unique_pairs, read_metadata
from trading_app.decision_episodes.chart_dataset import file_hash
from trading_app.decision_episodes.chart_features import utc
from trading_app.decision_episodes.protocol import content_hash
from trading_app.decision_episodes.tick_outcomes import QuoteWindow, ms


def tick_chunks(workspace, protocol):
    source = protocol['binding']['sources']['ticks']
    root = _dataset_root(workspace, source['root'], 'data/raw/mt5/xauusd/tick_history')
    request, digest, _ = read_metadata(_contained(root, root/'request.json'))
    if digest != source['request_sha256']:
        raise ValueError('tick request changed')
    unsigned = dict(request)
    if unsigned.pop('content_sha256', None) != content_hash(unsigned):
        raise ValueError('tick request content hash mismatch')
    expected = {'source': 'mt5_compressed_tick_history', 'broker_name': 'ICMarkets',
                'account_type': 'demo', 'broker_pricing_type': 'STANDARD', 'broker_symbol': 'XAUUSD',
                'tick_time_rule': 'BROKER_SEASONAL_OFFSET', 'orders_enabled': False}
    if any(request.get(k) != v for k, v in expected.items()):
        raise ValueError('tick source identity/safety mismatch')
    paths = sorted(p.relative_to(root).as_posix() for p in (root/'chunks').glob('*/manifest.json'))
    if paths != [p['path'] for p in source['manifests']]:
        raise ValueError('tick chunk inventory changed')
    cutoff = ms(utc(protocol['specification']['cutoff_exclusive']))
    request_start, request_end = ms(utc(request['requested_start'])), ms(utc(request['requested_end']))
    result, last_end = [], None
    for item in source['manifests']:
        path = _contained(root, root/item['path'])
        m, digest, _ = read_metadata(path)
        if digest != item['sha256']:
            raise ValueError('tick manifest changed')
        unsigned = dict(m)
        if unsigned.pop('content_sha256', None) != content_hash(unsigned):
            raise ValueError('tick manifest content hash mismatch')
        if m.get('source') != 'mt5_compressed_tick_history_chunk' or m.get('orders_enabled') is not False:
            raise ValueError('unsafe tick manifest')
        if m.get('range_semantics') != 'start_inclusive_end_exclusive' or m['chunk_id'] != path.parent.name:
            raise ValueError('tick chunk identity/range mismatch')
        start, end = ms(utc(m['requested_start'])), ms(utc(m['requested_end']))
        if not request_start <= start < end <= min(request_end, cutoff) or (last_end is not None and start < last_end):
            raise ValueError('tick chunk range overlaps or crosses cutoff')
        if m['file']['path'] != 'ticks.jsonl.gz' or m['quality']['out_of_order_tick_count'] != 0:
            raise ValueError('unsafe tick payload or chronology')
        payload = _contained(path.parent, path.parent/'ticks.jsonl.gz')
        if payload.stat().st_size != m['file']['bytes'] or file_hash(payload) != m['file']['sha256']:
            raise ValueError('tick payload hash/size mismatch')
        result.append((payload, m, start, end))
        last_end = end
    if not result:
        raise ValueError('no bound tick chunks')
    return result


def read_tick_chunk(item):
    payload, manifest, start, end = item
    times, bids, asks = array('q'), array('d'), array('d')
    previous = None
    with gzip.open(payload, 'rt', encoding='utf-8') as handle:
        for line in handle:
            r = json.loads(line, parse_constant=_reject_constant, object_pairs_hook=_unique_pairs)
            if r.get('canonical_symbol') != 'XAUUSD' or r.get('broker_symbol') != 'XAUUSD':
                raise ValueError('tick row symbol mismatch')
            at = ms(utc(r['event_time']))
            if not start <= at < end or (previous is not None and at < previous):
                raise ValueError('tick row outside range or out of order')
            # Retrieval can have microsecond precision; market timestamps must
            # be ms-aligned. They have different roles and must not be shifted.
            if utc(r['retrieved_at']) < utc(r['event_time']):
                raise ValueError('tick retrieval precedes event')
            times.append(at)
            bids.append(float(r['bid']))
            asks.append(float(r['ask']))
            previous = at
    quality = manifest['quality']
    if len(times) != quality['tick_count'] or not times or times[0] != ms(utc(quality['first_tick_time'])) or times[-1] != ms(utc(quality['last_tick_time'])):
        raise ValueError('tick source counts/bounds mismatch')
    # Rehash the compressed bytes after decoding as well as before: changed
    # source files cannot yield a published output from a mixed read.
    if file_hash(payload) != manifest['file']['sha256']:
        raise ValueError('tick payload changed during read')
    return np.asarray(times, dtype=np.int64), np.asarray(bids), np.asarray(asks)


class TickCache:
    """At most previous/current/next day; each compressed chunk decoded once."""

    def __init__(self, chunks, progress=None):
        self.chunks = chunks
        self.starts = [x[2] for x in chunks]
        self.cache = {}
        self.loaded = set()
        self.tick_count = 0
        self.progress = progress
        self.window_index, self.window = None, None

    def load(self, index):
        if index not in self.cache:
            values = read_tick_chunk(self.chunks[index])
            self.cache[index] = values
            if index not in self.loaded:
                self.loaded.add(index)
                self.tick_count += len(values[0])
                if self.progress:
                    self.progress(f"read tick_chunk={self.chunks[index][1]['chunk_id']} quotes={len(values[0])}")
        return self.cache[index]

    def at(self, timestamp):
        import bisect
        i = bisect.bisect_right(self.starts, timestamp)-1
        if i < 0 or timestamp >= self.chunks[i][3]:
            return None
        if i != self.window_index:
            indices = range(max(0, i-1), min(len(self.chunks), i+2))
            for j in list(self.cache):
                if j not in indices:
                    del self.cache[j]
            pieces = [self.load(j) for j in indices]
            self.window = QuoteWindow(*(np.concatenate([x[k] for x in pieces]) for k in range(3)),
                                      coverage_end=self.chunks[min(len(self.chunks)-1, i+1)][3])
            self.window_index = i
        return self.window

    def finish(self):
        # Even a day with no eligible M1 checkpoint still has its declared
        # payload checked and counted; it cannot disappear from provenance.
        for i in range(len(self.chunks)):
            if i not in self.loaded:
                self.load(i)
                del self.cache[i]
