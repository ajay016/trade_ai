"""One bounded independent calendar M1 acquisition, separate from sealed experiments."""
from datetime import UTC, datetime, timedelta
import hashlib
import json
from pathlib import Path

import numpy as np

from trading_app.p2.config import local_path
from trading_app.p2.storage.journal import WriterLock, atomic_json, replace_with_retry

OUTPUT = 'data/p2/market/exness_m1_extension_v1'
MAX_ROWS = 527040


def summarize(rows, start, end):
    required = {'time', 'open', 'high', 'low', 'close', 'tick_volume', 'spread', 'real_volume'}
    if rows.dtype.names is None or set(rows.dtype.names) != required or len(rows) > MAX_ROWS:
        raise ValueError('P2_M1_EXTENSION_SCHEMA_OR_BOUND')
    times = rows['time']
    prices = np.column_stack([rows[k] for k in ('open', 'high', 'low', 'close')])
    invalid = (~np.isfinite(prices).all(axis=1) | (prices <= 0).any(axis=1)
               | (rows['low'] > np.minimum(rows['open'], rows['close']))
               | (rows['high'] < np.maximum(rows['open'], rows['close']))
               | (rows['spread'] < 0))
    gaps = np.diff(times)
    return dict(rows=len(rows), invalid_rows=int(invalid.sum()),
                duplicate_or_regressing_times=int((gaps <= 0).sum()),
                gaps_over_one_minute=int((gaps > 60).sum()),
                out_of_requested_range=int(((times < start.timestamp()) | (times >= end.timestamp())).sum()),
                first_raw_epoch=int(times[0]) if len(rows) else None,
                last_raw_epoch=int(times[-1]) if len(rows) else None,
                timestamp_interpretation='MT5_API_EPOCH_BROKER_ALIGNMENT_NOT_YET_VERIFIED',
                missing_minutes_interpretation='Gaps include market closures; not automatically data loss')


def collect(root, source, *, now=None, retry_failed=False):
    root = Path(root).resolve()
    folder = local_path(root, OUTPUT)
    end = (now or datetime.now(UTC)).astimezone(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    start = end - timedelta(days=365)
    with WriterLock(local_path(root, '.secrets/p2/market_bar_extension.lock')):
        manifest = local_path(root, OUTPUT + '/manifest.json')
        attempts = []
        if manifest.exists():
            previous = json.loads(manifest.read_text(encoding='utf-8'))
            if not retry_failed or previous.get('state') != 'FAILED':
                raise ValueError('P2_M1_EXTENSION_ALREADY_ATTEMPTED')
            # Retry only a failed connection/query against the original calendar
            # window, never overwrite a saved archive or drift dates with retries.
            start = datetime.fromisoformat(previous['requested_from'])
            end = datetime.fromisoformat(previous['requested_until_exclusive'])
            attempts = previous.get('failed_attempts', []) + [{k: previous.get(k) for k in (
                'retrieval_started_at', 'finished_at', 'error')}]
        report = dict(version='exness-m1-extension-v1', state='STARTING',
                      selection='INDEPENDENT_CALENDAR_NO_TELEGRAM_OR_P1_JOIN',
                      requested_from=start.isoformat(), requested_until_exclusive=end.isoformat(),
                      source='Exness MT5 XAUUSD M1', orders_sent=0, training_fits=0,
                      training_ready=False, retrieval_started_at=datetime.now(UTC).isoformat())
        report['failed_attempts'] = attempts
        atomic_json(manifest, report)
        try:
            source.initialize()
            source.specification()
            rows = source.read_bars(start, end)
            report['received_at'] = datetime.now(UTC).isoformat()
            if rows is None:
                raise ValueError('P2_M1_EXTENSION_QUERY_FAILED')
            report['quality'] = summarize(rows, start, end)
            target = local_path(root, OUTPUT + '/bars.npz')
            tmp = local_path(root, OUTPUT + '/bars.npz.tmp')
            # Preserve all returned rows for audit; do not repair bad bars or
            # pretend retrieval time was their original local arrival time.
            with tmp.open('wb') as stream:
                np.savez_compressed(stream, bars=rows)
            replace_with_retry(tmp, target)
            report.update(state='SAVED_UNVALIDATED' if len(rows) else 'NO_ROWS_RETURNED',
                          sha256=hashlib.sha256(target.read_bytes()).hexdigest(), bytes=target.stat().st_size,
                          limits=['M1 cannot resolve intrabar SL/TP ordering',
                                  'Broker clock alignment, costs and training eligibility not certified',
                                  'No complete requested-year coverage claim; terminal history may be limited'])
        except Exception as error:
            import re
            from trading_app.p2.storage.diagnostics import record_error
            record_error(root / 'data/p2/logs', 'market_bar_extension_collect', error)
            code = str(error)
            report.update(state='FAILED', error=code if re.fullmatch('P2_[A-Z0-9_]+', code)
                          else 'P2_M1_EXTENSION_FAILED')
        finally:
            try:
                source.close()
            finally:
                report['finished_at'] = datetime.now(UTC).isoformat()
                atomic_json(manifest, report)
        return report
