"""Read-only, resumable future-window quotes and bars; never sends orders."""
import argparse
import json
import multiprocessing
from pathlib import Path
import re
import time

from trading_app.p2.prospective_market import register, inspect, collect, compact, digest, OUTPUT, LOCK
from trading_app.p2.config import local_path
from trading_app.p2.storage.journal import WriterLock, atomic_json


def failure_code(error):
    code = str(error).partition(':')[0]
    return code if re.fullmatch(r'P2_[A-Z0-9_]+', code) else 'P2_PROSPECTIVE_READ_FAILED'


def failure_summary(root, error):
    """Show saved cause before exiting; no exception text, account data or secrets."""
    report = compact(inspect(root))
    report['command_error'] = failure_code(error)
    code = report['last_error'] or report['command_error']
    if code in ('P2_MT5_CONNECTION_FAILED', 'P2_HISTORY_TERMINAL_DISCONNECTED',
                'P2_PROSPECTIVE_WORKER_TIMEOUT', 'P2_MT5_ACCOUNT_INFO_UNAVAILABLE'):
        report['next_action'] = 'Open the configured MT5 terminal and connect the approved Exness demo; retry the same collect/watch command. Saved pages and cursor are preserved.'
    elif 'IDENTITY' in code or 'BROKER_CHANGED' in code:
        report['next_action'] = 'Verify the approved Exness demo and configured symbol/server. Do not delete bindings or change trading approval.'
    else:
        report['next_action'] = 'Inspect the saved cause and content-free diagnostics under data/p2/logs. Preserve all source pages and checkpoints.'
    return report


def worker(root, terminal, pages):
    from trading_app.services.p2_market_bar_extension import BarSource
    class Source(BarSource):
        def market_identity(self):
            self.source.check_identity()
            s = self.source.settings
            return dict(broker=s.broker_name, symbol=s.broker_symbol,
                server_sha256=digest(s.broker_server.encode()))
    try:
        result = collect(Path(root), Source(Path(root), terminal), max_pages=pages)
    except Exception as error:
        from trading_app.p2.storage.diagnostics import record_error
        record_error(Path(root) / 'data/p2/logs', 'prospective_market_worker', error)
        code = failure_code(error)
        # Constructor/config failures occur before collect() can save a cause.
        # Never write through another collector's lock or replace a corrupt source.
        try:
            with WriterLock(local_path(Path(root), LOCK)):
                report = inspect(Path(root))
                report.update(state='RETRYABLE_FAILURE', last_error=code)
                atomic_json(local_path(Path(root), OUTPUT + '/manifest.json'), report)
        except Exception:
            pass  # Original error still goes to terminal and diagnostics.
        print(code, flush=True)
        raise SystemExit(2) from None
    if result['state'] == 'RETRYABLE_FAILURE': raise SystemExit(2)


def bounded_read(root, terminal, pages, *, timeout=120):
    process = multiprocessing.get_context('spawn').Process(target=worker, args=(str(root), terminal, pages))
    process.start()
    reason = None
    try:
        process.join(timeout)
        if process.is_alive(): raise ValueError('P2_PROSPECTIVE_WORKER_TIMEOUT')
        if process.exitcode: raise ValueError('P2_PROSPECTIVE_WORKER_FAILED')
    except KeyboardInterrupt:
        reason = 'P2_PROSPECTIVE_OWNER_INTERRUPTED'
        raise
    except Exception as error:
        reason = str(error)
        raise
    finally:
        # Only this read-only worker is terminated; never MT5 or trading processes.
        if process.is_alive():
            process.terminate(); process.join(5)
            if process.is_alive(): process.kill(); process.join(5)
        if reason:
            with WriterLock(local_path(root, LOCK)):
                report = inspect(root)
                report.update(state='RETRYABLE_FAILURE', last_error=report.get('last_error') or reason)
                atomic_json(local_path(root, OUTPUT + '/manifest.json'), report)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('register', 'status', 'collect', 'watch'))
    parser.add_argument('--terminal-path', default=r'C:\Program Files\MetaTrader 5\terminal64.exe')
    parser.add_argument('--pages', type=int, choices=range(1, 13), default=12)
    parser.add_argument('--batches', type=int, choices=range(1, 121), default=1,
        help='collect only: up to 120 checkpointed batches, without watch sleeps')
    parser.add_argument('--hours', type=float, default=8)
    args = parser.parse_args(argv); root = Path.cwd()
    try:
        if not 0 < args.hours <= 24: raise ValueError('P2_PROSPECTIVE_WATCH_BOUND')
        if args.command == 'register': report = register(root)
        elif args.command == 'status': report = inspect(root)
        else:
            # Registration is explicit: never silently slide a window to newer data.
            inspect(root)
            deadline = time.monotonic() + args.hours * 3600
            batches = 0
            with WriterLock(local_path(root, '.secrets/p2/prospective_watch.lock')):
                while True:
                    try: bounded_read(root, args.terminal_path, args.pages, timeout=min(120, max(1, deadline-time.monotonic())))
                    except ValueError as error:
                        print(json.dumps(failure_summary(root, error), indent=2), flush=True)
                        if args.command != 'watch': return 2
                    report = inspect(root); print(json.dumps(compact(report)), flush=True)
                    batches += 1
                    if report['state'] in ('WINDOW_QUERIED', 'BUDGET_REACHED'): break
                    if args.command == 'collect' and (batches >= args.batches or report['state'] == 'WAITING_FOR_CLOSED_PAGE'): break
                    remaining = deadline-time.monotonic()
                    if remaining <= 0: break
                    if args.command == 'watch': time.sleep(min(60, remaining))
            return 0
        print(json.dumps(compact(report), indent=2)); return 0
    except KeyboardInterrupt:
        print('P2_PROSPECTIVE_STOPPED: restart watch to resume; no trading process changed.'); return 0
    except Exception as error:
        print(failure_code(error)); return 2


if __name__ == '__main__': raise SystemExit(main())
