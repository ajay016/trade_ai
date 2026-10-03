"""Registered calendar collection, isolated from trading and old research artifacts."""
from datetime import UTC, datetime, timedelta
import hashlib
from io import BytesIO
import json
from pathlib import Path

import numpy as np

from trading_app.p2.config import local_path
from trading_app.p2.independent_history import page_quality
from trading_app.p2.market_bar_extension import summarize
from trading_app.p2.storage.journal import WriterLock, atomic_json, replace_with_retry

OUTPUT = 'data/p2/market/prospective_exit_v1'
LOCK = '.secrets/p2/prospective_exit.lock'
MAX_BYTES = 512_000_000
MAX_ROWS = 10_000_000


def clock():
    return datetime.now(UTC)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def register(root, *, now=None):
    now = now or clock()
    if now.tzinfo is None:
        raise ValueError('P2_PROSPECTIVE_TIMEZONE_REQUIRED')
    folder = local_path(Path(root), OUTPUT)
    with WriterLock(local_path(Path(root), LOCK)):
        if (folder / 'manifest.json').exists():
            return inspect(root)
        start = now.astimezone(UTC).replace(second=0, microsecond=0) + timedelta(minutes=1)
        plan = dict(version='prospective-exit-v1', registered_at=now.isoformat(),
            start=start.isoformat(), end=(start + timedelta(days=10)).isoformat(),
            page_seconds=300, warmup_minutes=180, max_bytes=MAX_BYTES, max_rows=MAX_ROWS,
            selection='PRE_REGISTERED_CALENDAR_BROKER_ONLY', orders_enabled=False)
        atomic_json(folder / 'plan.json', plan)
        report = dict(state='REGISTERED', plan_sha256=digest((folder / 'plan.json').read_bytes()),
            next_from=plan['start'], pages=[], rows=0, bytes=0, source_identity=None,
            orders_sent=0, training_fits=0, training_ready=False, last_error=None)
        atomic_json(folder / 'manifest.json', report)
        return report


def inspect(root):
    folder = local_path(Path(root), OUTPUT)
    report = json.loads((folder / 'manifest.json').read_bytes())
    raw = (folder / 'plan.json').read_bytes(); plan = json.loads(raw)
    if digest(raw) != report['plan_sha256'] or plan['orders_enabled']:
        raise ValueError('P2_PROSPECTIVE_PLAN_CHANGED')
    cursor = plan['start']; rows = size = 0
    for i, p in enumerate(report['pages']):
        if p['file'] != f'p{i:05d}.npz' or p['start'] != cursor:
            raise ValueError('P2_PROSPECTIVE_CHECKPOINT_INVALID')
        a, b = datetime.fromisoformat(p['start']), datetime.fromisoformat(p['end'])
        if b != min(a + timedelta(seconds=300), datetime.fromisoformat(plan['end'])):
            raise ValueError('P2_PROSPECTIVE_PAGE_INTERVAL')
        path = folder / p['file']
        if path.stat().st_size != p['bytes'] or digest(path.read_bytes()) != p['sha256']:
            raise ValueError('P2_PROSPECTIVE_PAGE_CHANGED')
        cursor = p['end']; rows += p['tick_rows']; size += p['bytes']
    if (cursor != report['next_from'] or rows != report['rows'] or size != report['bytes'] or
            rows > MAX_ROWS or size > MAX_BYTES):
        raise ValueError('P2_PROSPECTIVE_CHECKPOINT_INVALID')
    return report


def collect(root, source, *, max_pages=12, now=None, receipt_clock=clock):
    """Only closed pages are requested. Commit bytes before cursor; retry failed page."""
    if not 1 <= max_pages <= 12:
        raise ValueError('P2_PROSPECTIVE_PAGE_BUDGET')
    root = Path(root); folder = local_path(root, OUTPUT)
    with WriterLock(local_path(root, LOCK)):
        report = inspect(root); plan = json.loads((folder / 'plan.json').read_bytes())
        stop = datetime.fromisoformat(plan['end'])
        available = (now or clock()).astimezone(UTC) - timedelta(seconds=5)
        cursor = datetime.fromisoformat(report['next_from'])
        if cursor >= stop or report['state'] == 'BUDGET_REACHED':
            return report
        if min(cursor + timedelta(seconds=300), stop) > available:
            report['state'] = 'WAITING_FOR_CLOSED_PAGE'
            atomic_json(folder / 'manifest.json', report); return report
        report.update(state='COLLECTING', last_error=None)
        atomic_json(folder / 'manifest.json', report)
        try:
            source.initialize()
            identity = source.market_identity()
            if report['source_identity'] is not None and report['source_identity'] != identity:
                raise ValueError('P2_PROSPECTIVE_BROKER_CHANGED')
            report['source_identity'] = identity
            # Persist identity before any request, including attempts that fail.
            atomic_json(folder / 'manifest.json', report)
            for _ in range(max_pages):
                end = min(cursor + timedelta(seconds=300), stop)
                if cursor >= stop or end > available: break
                started = receipt_clock()
                raw = source.read(cursor, end); ticks_received = receipt_clock()
                ticks, quality = page_quality(raw, cursor, end)
                bar_start = cursor - timedelta(minutes=180)
                bars = source.read_bars(bar_start, end); bars_received = receipt_clock()
                if not started <= ticks_received <= bars_received or ticks_received < end:
                    raise ValueError('P2_PROSPECTIVE_RECEIPT_CLOCK_INVALID')
                if bars is None: raise ValueError('P2_PROSPECTIVE_BARS_UNAVAILABLE')
                if len(bars) > 185: raise ValueError('P2_PROSPECTIVE_BAR_BOUND')
                bar_quality = summarize(bars, bar_start, end)
                stream = BytesIO(); np.savez_compressed(stream, ticks=ticks, bars=bars)
                payload = stream.getvalue()
                if report['rows'] + len(ticks) > MAX_ROWS or report['bytes'] + len(payload) > MAX_BYTES:
                    report['state'] = 'BUDGET_REACHED'; break
                name = f'p{len(report["pages"]):05d}.npz'
                target = folder / name
                # An orphan from a crash is replaced only at the uncommitted cursor.
                # Already checkpointed pages are verified above and never overwritten.
                temp = folder / (name + '.tmp')
                with temp.open('wb') as stream:
                    import os
                    stream.write(payload); stream.flush(); os.fsync(stream.fileno())
                replace_with_retry(temp, target)
                first = int(ticks['time_msc'][0]) if len(ticks) else None
                last = int(ticks['time_msc'][-1]) if len(ticks) else None
                lo, hi = int(cursor.timestamp() * 1000), int(end.timestamp() * 1000)
                # Edge/internal gaps are evidence of incomplete quotes, not deletions
                # or proof the market was open. Empty weekends remain unknown paths.
                edges_ok = first is not None and first - lo <= 5000 and hi - last <= 5000
                quotes_ok = edges_ok and not any(quality[k] for k in (
                    'invalid_price_rows', 'regressing_timestamps', 'gaps_over_5_seconds',
                    'conflicting_same_timestamp', 'out_of_window_rows'))
                bar_times = set(map(int, bars['time']))
                bars_ok = all(t in bar_times for t in range(int(bar_start.timestamp()), int(end.timestamp()), 60))
                bars_ok = bars_ok and not any(bar_quality[k] for k in (
                    'invalid_rows', 'duplicate_or_regressing_times', 'out_of_requested_range'))
                page = dict(file=name, sha256=digest(payload), bytes=len(payload), start=cursor.isoformat(),
                    end=end.isoformat(), tick_rows=len(ticks), bar_rows=len(bars),
                    request_started_at=started.isoformat(), ticks_received_at=ticks_received.isoformat(),
                    bars_received_at=bars_received.isoformat(),
                    provenance='REGISTERED_WINDOW_RETRIEVAL_NOT_LIVE_RECEIPTS', warmup_provenance='HISTORICAL_BACKFILL',
                    retrieval_lag_seconds=(ticks_received-end).total_seconds(), first_tick_msc=first, last_tick_msc=last,
                    quality=quality, bar_quality=bar_quality,
                    coverage='CONTIGUOUS_OBSERVED_PAGE' if quotes_ok and bars_ok else 'INCOMPLETE_OR_NO_QUOTES')
                report['pages'].append(page); report['rows'] += len(ticks); report['bytes'] += len(payload)
                cursor = end; report['next_from'] = end.isoformat()
                report['heartbeat_at'] = bars_received.isoformat()
                atomic_json(folder / 'manifest.json', report)
            if report['state'] != 'BUDGET_REACHED':
                report['state'] = 'WINDOW_QUERIED' if cursor >= stop else 'CHECKPOINTED'
        except Exception as error:
            import re
            report.update(state='RETRYABLE_FAILURE', last_error=str(error) if re.fullmatch(r'P2_[A-Z0-9_]+', str(error)) else 'P2_PROSPECTIVE_READ_FAILED')
            from trading_app.p2.storage.diagnostics import record_error
            record_error(root / 'data/p2/logs', 'prospective_market', error)
        finally:
            try: source.close()
            finally: atomic_json(folder / 'manifest.json', report)
        return report


def compact(report):
    return {**{k: report[k] for k in ('state', 'next_from', 'rows', 'bytes', 'orders_sent', 'training_fits', 'training_ready', 'last_error')},
        'pages': len(report['pages']),
        'contiguous_pages': sum(p['coverage'] == 'CONTIGUOUS_OBSERVED_PAGE' for p in report['pages']),
        'note': 'Page continuity is not a resolved exit episode or verified broker clock alignment.'}
