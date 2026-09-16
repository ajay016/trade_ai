"""Bounded Exness demo discovery and sparse history probes; never sends orders."""
import argparse
from dataclasses import replace
from datetime import timedelta
import json
import multiprocessing
from pathlib import Path
import re
import uuid

from trading_app.config import HistoryOffsetMode, load_settings
from trading_app.p2.config import local_path
from trading_app.p2.shadow.quote_capture import GOLD_SYMBOLS, LocalMT5Source
from trading_app.p2.shadow.exness_history import read_batch, summarize, write_batch
from trading_app.p2.storage.journal import WriterLock, atomic_json, utcnow


def inspect_terminal(module, settings, *, broker_symbol=None, clock=utcnow, progress=lambda report: None, skip_history=False,
                     history_method='count', history_days=(1, 30, 89), history_dir=None):
    now = clock()
    report = {'checked_at': now.isoformat(), 'broker': 'Exness', 'orders_enabled': False,
              'status': 'P2_EXNESS_CHECK_BLOCKED', 'history_probes': [],
              'coverage': 'SPARSE_PROBES_NOT_THREE_MONTH_COVERAGE',
              'account_pricing_confirmed': False}
    try:
        if history_method not in {'range', 'count'} or not history_days or len(history_days)>3 or any(type(d) is not int or not 0<=d<=90 for d in history_days) or len(set(history_days)) != len(history_days):
            raise ValueError('P2_HISTORY_PROBE_BOUNDS')
        report['phase'] = 'CONNECTING'; progress(report)
        options = {'timeout': 10000}
        if settings.mt5_terminal_path:
            options['path'] = str(settings.mt5_terminal_path)
        if not module.initialize(**options):
            raise ValueError('P2_MT5_CONNECTION_FAILED')
        account = module.account_info()
        server = getattr(account, 'server', '') or ''
        # Discover only an Exness USD demo identity; never print the login/name.
        if (getattr(account, 'trade_mode', None) != 0 or 'exness' not in server.lower()
                or getattr(account, 'currency', None) != 'USD'):
            raise ValueError('P2_EXNESS_USD_DEMO_REQUIRED')
        report['server'] = server
        report['margin_mode'] = {0: 'NETTING', 1: 'EXCHANGE', 2: 'HEDGING'}.get(getattr(account, 'margin_mode', None), 'UNKNOWN')
        if getattr(module.terminal_info(), 'connected', False) is not True:
            raise ValueError('P2_MT5_DISCONNECTED')
        candidates = sorted({s.name for s in (module.symbols_get(group='XAUUSD*') or [])
                             if s.name in GOLD_SYMBOLS['Exness']})
        report['gold_symbols'] = candidates
        symbol = broker_symbol or (candidates[0] if len(candidates) == 1 else None)
        if symbol not in candidates:
            raise ValueError('P2_EXNESS_SELECT_BROKER_SYMBOL')
        config = replace(settings, broker_name='Exness', broker_server=server, broker_symbol=symbol,
                         mt5_history_offset_mode=HistoryOffsetMode.FIXED, mt5_history_time_offset_hours=0)
        source = LocalMT5Source(config, module=module, clock=clock, source_clock='utc')
        report['specification'] = source.specification()
        report['latest_quote'] = source.poll()
        report['phase'] = 'QUOTE_CHECKED'; progress(report)
        for days in (() if skip_history else history_days):
            start = (now-timedelta(days=days)).replace(hour=12, minute=0, second=0, microsecond=0)
            while start.weekday() >= 5:
                start -= timedelta(days=1)
            source.check_identity()
            report['phase'] = f'HISTORY_{days}_DAYS'; progress(report)
            details = {}
            if history_method == 'count':
                page = read_batch(source, start)
                details = summarize(page)
                raw = page['rows']
                if history_dir is not None:
                    path = history_dir/f'd{days:02d}.json'
                    write_batch(path, page)
                    details['saved_batch'] = path.relative_to(history_dir.parent.parent.parent).as_posix()
            else:
                raw = module.copy_ticks_range(symbol, start, start+timedelta(minutes=1), module.COPY_TICKS_ALL)
            # Counts only: these probes establish availability at three points,
            # not completeness or permission to backdate historical receipts.
            source.check_identity()
            report['history_probes'].append({'start_utc': start.isoformat(), 'method': history_method,
                'end_utc': (start+timedelta(minutes=1)).isoformat() if history_method == 'range' else None,
                'received_at': page['received_at'] if history_method == 'count' else clock().isoformat(),
                'rows_returned': len(raw) if raw is not None else None,
                'result': 'REQUEST_FAILED' if raw is None else 'ROWS_RETURNED' if len(raw) else 'EMPTY', **details})
            progress(report)
        report['status'] = ('P2_EXNESS_CHECK_OK' if report['latest_quote']['quality'] == 'OK'
                            else 'P2_EXNESS_QUOTES_REQUIRE_REVIEW')
        report['phase'] = 'FINISHED'
    except Exception as error:
        code = str(error).partition(':')[0]
        report['error'] = code if re.fullmatch(r'P2_[A-Z0-9_]{1,70}', code) else 'P2_EXNESS_CHECK_FAILED'
    finally:
        module.shutdown()
    return report


def _worker(settings, broker_symbol, path, skip_history, history_method, history_days, history_dir):
    import MetaTrader5 as module
    report = inspect_terminal(module, settings, broker_symbol=broker_symbol,
                              progress=lambda value: atomic_json(path, value), skip_history=skip_history,
                              history_method=history_method, history_days=history_days, history_dir=history_dir)
    atomic_json(path, report)


def bounded_worker(worker, path, timeout=60):
    """Native MT5 history calls can ignore initialization timeout. Isolate them.

    The parent retains the writer lock until the child exits, including timeout
    and Ctrl+C. A killed check cannot continue querying beside a new recorder.
    """
    worker.start()
    try:
        worker.join(timeout)
        if worker.is_alive():
            worker.terminate(); worker.join()
            report = json.loads(path.read_text())
            report.update(status='P2_EXNESS_CHECK_BLOCKED', error='P2_MT5_CHECK_TIMEOUT')
            atomic_json(path, report)
        elif worker.exitcode != 0:
            report = json.loads(path.read_text())
            report.update(status='P2_EXNESS_CHECK_BLOCKED', error='P2_EXNESS_WORKER_FAILED')
            atomic_json(path, report)
        return json.loads(path.read_text())
    except BaseException:
        report = json.loads(path.read_text())
        report.update(status='P2_EXNESS_CHECK_BLOCKED', error='P2_EXNESS_CHECK_INTERRUPTED')
        atomic_json(path, report)
        raise
    finally:
        if worker.is_alive():
            worker.terminate(); worker.join()


def run(root, *, terminal_path=None, broker_symbol=None, module=None, skip_history=False,
        history_method='count', history_days=(1,30,89)):
    if not (root/'pyproject.toml').is_file():
        raise ValueError('P2_RUN_FROM_REPOSITORY_ROOT')
    settings = load_settings(root/'.env')
    if not settings.allow_real_mt5:
        raise ValueError('P2_CAPTURE_CONFIG_INVALID')
    if terminal_path:
        settings = replace(settings, mt5_terminal_path=Path(terminal_path))
    with WriterLock(local_path(root, '.secrets/p2/quotes.lock')):
        path = local_path(root, 'data/p2/reports/exness_check.json')
        history_dir = local_path(root, 'data/p2/market/exness_probes/'+utcnow().strftime('%Y%m%dT%H%M%SZ')+'-'+uuid.uuid4().hex[:8])
        if not skip_history and history_method == 'count':
            history_dir.mkdir(parents=True, exist_ok=False)
        atomic_json(path, {'status': 'P2_EXNESS_CHECK_STARTING', 'phase': 'STARTING', 'orders_enabled': False})
        if module is None:
            worker = multiprocessing.get_context('spawn').Process(target=_worker,
                args=(settings, broker_symbol, path, skip_history, history_method, history_days, history_dir))
            report = bounded_worker(worker, path)
        else:
            report = inspect_terminal(module, settings, broker_symbol=broker_symbol, skip_history=skip_history,
                                      history_method=history_method, history_days=history_days, history_dir=history_dir)
            atomic_json(path, report)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--terminal-path')
    parser.add_argument('--broker-symbol')
    parser.add_argument('--skip-history', action='store_true', help='Check identity/current quote only')
    parser.add_argument('--history-method', choices=('range','count'), default='count')
    parser.add_argument('--history-days', nargs='+', type=int, default=[1,30,89])
    args = parser.parse_args(argv)
    try:
        report = run(Path.cwd().resolve(), **vars(args))
        print(json.dumps(report, indent=2))
        return 0 if report['status'] == 'P2_EXNESS_CHECK_OK' else 2
    except Exception:
        print('P2_EXNESS_CHECK_FAILED: inspect local setup; private details suppressed')
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
