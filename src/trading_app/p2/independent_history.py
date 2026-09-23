"""One bounded calendar-selected history job, isolated from execution and signals."""
from collections import Counter
from datetime import UTC, datetime, timedelta
import hashlib
from io import BytesIO
import json
from pathlib import Path
import time

import numpy as np

from trading_app.p2.config import local_path
from trading_app.p2.ml_preparation import digest, read_metadata
from trading_app.p2.storage.journal import atomic_json

RELATIVE = 'data/p2/market/independent_v1'
DTYPE = np.dtype([('time_msc', '<i8'), ('bid', '<f8'), ('ask', '<f8')])
MAX_PAGE_ROWS = 1_000_000


def registered(root):
    saved, _, _ = read_metadata(local_path(root, 'data/p2/reports/ml_preparation/protocol.json'))
    current, _, _ = read_metadata(root / 'docs/p2_ml_protocol.json')
    if saved.get('digest') != digest(saved.get('protocol')) or saved['digest'] != digest(current):
        raise ValueError('P2_HISTORY_PROTOCOL_MISMATCH')
    source = current['source']; budget = source['acquisition_budget']
    start = datetime.fromisoformat(source['from_utc'])
    end = datetime.fromisoformat(source['until_utc_exclusive'])
    if (source['broker'] != 'Exness' or source['selection'] != 'CONTIGUOUS_CALENDAR_BROKER_ONLY'
            or start.tzinfo is None or end.tzinfo is None or not start < end <= datetime.now(UTC)
            or (end-start).total_seconds() > budget['max_days']*86400
            or budget != dict(jobs=1, max_days=365, max_rows=30000000,
                              max_bytes=4000000000, max_wall_seconds=3600)):
        raise ValueError('P2_HISTORY_PROTOCOL_BOUNDS')
    return saved


def claim(root, registration):
    folder = local_path(root, RELATIVE)
    # Atomic directory creation consumes the one job, even after interruption.
    # No resume/retry command can quietly expand the frozen acquisition budget.
    try:
        folder.mkdir(parents=True, exist_ok=False)
    except FileExistsError:
        raise ValueError('P2_HISTORY_JOB_ALREADY_ATTEMPTED_USE_INSPECT') from None
    source = registration['protocol']['source']
    report = {'version': 'p2-independent-history-v1', 'protocol_digest': registration['digest'],
              'state': 'STARTING', 'readiness': 'NOT_READY', 'pages': [], 'rows': 0,
              'payload_bytes': 0, 'selection': source['selection'],
              'requested_from_utc': source['from_utc'], 'requested_until_utc_exclusive': source['until_utc_exclusive'],
              'started_at': datetime.now(UTC).isoformat(), 'orders_sent': 0, 'training_fits': 0,
              'quality': {}, 'split_rows': {}, 'first_event_at': None, 'last_event_at': None,
              'unverified': ['historical session calendar and full coverage', 'historical costs and symbol constraints',
                             'training eligibility evidence', 'causal episodes and sample independence']}
    atomic_json(folder / 'manifest.json', report)
    return report


def page_quality(ticks, start, end, previous=None):
    """Keep valid in-window rows without sorting, deduping or concealing ambiguity."""
    if len(ticks) > MAX_PAGE_ROWS:
        raise ValueError('P2_HISTORY_PAGE_ROW_LIMIT')
    rows = np.empty(len(ticks), dtype=DTYPE)
    for name in DTYPE.names:
        rows[name] = ticks[name]
    lo, hi = int(start.timestamp()*1000), int(end.timestamp()*1000)
    inside = (rows['time_msc'] >= lo) & (rows['time_msc'] < hi)
    q = Counter(out_of_window_rows=int((~inside).sum()))
    rows = rows[inside]
    valid = np.isfinite(rows['bid']) & np.isfinite(rows['ask']) & (rows['bid'] > 0) & (rows['ask'] >= rows['bid'])
    q['invalid_price_rows'] = int((~valid).sum())
    # Invalid values stay in the stored page for audit; downstream use must censor.
    values = rows if previous is None else np.concatenate([np.array([previous], dtype=DTYPE), rows])
    gaps = np.diff(values['time_msc'])
    q['regressing_timestamps'] = int((gaps < 0).sum())
    q['gaps_over_5_seconds'] = int((gaps > 5000).sum())
    equal = gaps == 0
    same = (values['bid'][1:] == values['bid'][:-1]) & (values['ask'][1:] == values['ask'][:-1])
    q['duplicate_rows'] = int((equal & same).sum())
    q['conflicting_same_timestamp'] = int((equal & ~same).sum())
    q['max_observed_gap_seconds'] = max(0., float(gaps.max())/1000) if len(gaps) else 0.
    return rows, dict(q)


def compact(report):
    return {k: report.get(k) for k in ('state', 'readiness', 'rows', 'payload_bytes',
        'first_event_at', 'last_event_at', 'split_rows', 'quality', 'stop_reason', 'orders_sent')}


def collect(folder, registration, source, *, monotonic=time.monotonic, clock=lambda: datetime.now(UTC)):
    """Commit each page before advancing the checkpoint. No broker order methods."""
    folder = Path(folder)
    report = json.loads((folder / 'manifest.json').read_text())
    protocol = registration['protocol']; budget = protocol['source']['acquisition_budget']
    start = datetime.fromisoformat(report['requested_from_utc'])
    end = datetime.fromisoformat(report['requested_until_utc_exclusive'])
    began = monotonic(); previous = None; quality = Counter(); split_rows = Counter()
    report['state'] = 'RUNNING'
    try:
        source.initialize()
        report['current_specification_only'] = source.specification()
        cursor = start
        while cursor < end:
            if monotonic()-began >= budget['max_wall_seconds']:
                report['stop_reason'] = 'TIME_LIMIT'; break
            if report['rows'] >= budget['max_rows']:
                report['stop_reason'] = 'ROW_LIMIT'; break
            stop = min(cursor+timedelta(hours=6), end)
            report['request_in_flight'] = {'start': cursor.isoformat(), 'end_exclusive': stop.isoformat()}
            atomic_json(folder / 'manifest.json', report)
            raw = source.read(cursor, stop)
            received = clock().isoformat()  # Actual completion time, never historical arrival.
            rows, counts = page_quality(raw, cursor, stop, previous)
            if report['rows'] + len(rows) > budget['max_rows']:
                report['stop_reason'] = 'ROW_LIMIT_PAGE_NOT_SAVED'; break
            output = BytesIO(); np.savez_compressed(output, ticks=rows)
            payload = output.getvalue()
            # Reserve space for manifests and crash temporaries within the 4GB cap.
            if report['payload_bytes'] + len(payload) + 10_000_000 > budget['max_bytes']:
                report['stop_reason'] = 'BYTE_LIMIT_PAGE_NOT_SAVED'; break
            if monotonic()-began >= budget['max_wall_seconds']:
                report['stop_reason'] = 'TIME_LIMIT_PAGE_NOT_SAVED'; break
            name = f'p{len(report["pages"]):04d}.npz'
            temporary = folder / (name+'.tmp')
            with temporary.open('wb') as stream:
                import os
                stream.write(payload); stream.flush(); os.fsync(stream.fileno())
            temporary.replace(folder / name)
            page = {'file': name, 'sha256': hashlib.sha256(payload).hexdigest(), 'bytes': len(payload),
                    'rows': len(rows), 'requested_from_utc': cursor.isoformat(),
                    'requested_until_utc_exclusive': stop.isoformat(), 'received_at': received,
                    'provenance': 'HISTORICAL_BACKFILL', 'quality': counts}
            report['pages'].append(page)
            report['rows'] += len(rows); report['payload_bytes'] += len(payload)
            max_gap = max(quality.get('max_observed_gap_seconds', 0), counts['max_observed_gap_seconds'])
            quality.update({k: v for k, v in counts.items() if k != 'max_observed_gap_seconds'})
            quality['max_observed_gap_seconds'] = max_gap
            quality['empty_pages'] += int(not len(rows))
            if len(rows):
                previous = tuple(rows[-1])
                first = datetime.fromtimestamp(int(rows['time_msc'].min())/1000, UTC).isoformat()
                last = datetime.fromtimestamp(int(rows['time_msc'].max())/1000, UTC).isoformat()
                report['first_event_at'] = min(report['first_event_at'] or first, first)
                report['last_event_at'] = max(report['last_event_at'] or last, last)
                for key in ('train', 'validation', 'test'):
                    a, b = (int(datetime.fromisoformat(s).timestamp()*1000) for s in protocol['split'][key])
                    split_rows[key] += int(((rows['time_msc'] >= a) & (rows['time_msc'] < b)).sum())
            report['quality'] = dict(quality); report['split_rows'] = dict(split_rows)
            cursor = stop; report['queried_until_utc_exclusive'] = cursor.isoformat()
            report.pop('request_in_flight', None)
            atomic_json(folder / 'manifest.json', report)
            if len(report['pages']) % 24 == 0:
                print(json.dumps({'pages': len(report['pages']), 'rows': report['rows'], 'queried_until': cursor.isoformat()}), flush=True)
        report['state'] = 'QUERY_COMPLETE' if cursor == end else 'BOUNDED_STOP'
        # Query completion never asserts continuous coverage or ML readiness.
        report['coverage'] = 'ACCESSIBLE_ROWS_ONLY_SESSION_AND_GAP_COVERAGE_UNVERIFIED'
    except BaseException as error:
        report['state'] = 'INTERRUPTED' if isinstance(error, KeyboardInterrupt) else 'FAILED'
        import re
        code = str(error)
        report['stop_reason'] = code if re.fullmatch(r'P2_[A-Z0-9_]+', code) else 'P2_HISTORY_READ_FAILED'
        from trading_app.p2.storage.diagnostics import record_error
        record_error(folder.parent.parent / 'logs', 'independent_history', error)
    finally:
        report['finished_at'] = clock().isoformat()
        atomic_json(folder / 'manifest.json', report)
        source.close()
    return report


def inspect(root):
    folder = local_path(root, RELATIVE)
    manifest = folder / 'manifest.json'
    if not manifest.exists():
        raise ValueError('P2_HISTORY_JOB_NOT_STARTED')
    if manifest.stat().st_size > 10_000_000:
        raise ValueError('P2_HISTORY_MANIFEST_TOO_LARGE')
    report = json.loads(manifest.read_text())
    if report['protocol_digest'] != registered(root)['digest']:
        raise ValueError('P2_HISTORY_PROTOCOL_MISMATCH')
    if len(report['pages']) > 1460:
        raise ValueError('P2_HISTORY_PAGE_COUNT_INVALID')
    total = 0
    for n, page in enumerate(report['pages']):
        if page['file'] != f'p{n:04d}.npz':
            raise ValueError('P2_HISTORY_PAGE_NAME_INVALID')
        path = local_path(root, RELATIVE+'/'+page['file'])
        if path.stat().st_size != page['bytes'] or page['bytes'] > 30_000_000:
            raise ValueError('P2_HISTORY_PAGE_SIZE_INVALID')
        sha = hashlib.sha256()
        with path.open('rb') as stream:
            while chunk := stream.read(1_000_000):
                sha.update(chunk)
        if sha.hexdigest() != page['sha256']:
            raise ValueError('P2_HISTORY_PAGE_HASH_MISMATCH')
        total += page['rows']
    if total != report['rows']:
        raise ValueError('P2_HISTORY_ROW_TOTAL_MISMATCH')
    return compact(report) | {'verified_page_hashes': len(report['pages']),
                              'requested_from_utc': report['requested_from_utc'],
                              'requested_until_utc_exclusive': report['requested_until_utc_exclusive']}
