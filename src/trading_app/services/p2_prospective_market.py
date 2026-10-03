"""Read-only, resumable future-window quotes and bars; never sends orders."""
import argparse
import json
import multiprocessing
from pathlib import Path
import time

from trading_app.p2.prospective_market import register, inspect, collect, compact, digest, OUTPUT, LOCK
from trading_app.p2.config import local_path
from trading_app.p2.storage.journal import WriterLock, atomic_json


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
        from trading_app.services.p2_demo_shadow import safe_code
        from trading_app.p2.storage.diagnostics import record_error
        record_error(Path(root) / 'data/p2/logs', 'prospective_market_worker', error)
        print(safe_code(error), flush=True)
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
            with WriterLock(local_path(root, '.secrets/p2/prospective_watch.lock')):
                while True:
                    try: bounded_read(root, args.terminal_path, args.pages, timeout=min(120, max(1, deadline-time.monotonic())))
                    except ValueError as error:
                        print(str(error), flush=True)
                        if args.command != 'watch': return 2
                    report = inspect(root); print(json.dumps(compact(report)), flush=True)
                    if args.command != 'watch' or report['state'] in ('WINDOW_QUERIED', 'BUDGET_REACHED'): break
                    remaining = deadline-time.monotonic()
                    if remaining <= 0: break
                    time.sleep(min(60, remaining))
            return 0
        print(json.dumps(compact(report), indent=2)); return 0
    except KeyboardInterrupt:
        print('P2_PROSPECTIVE_STOPPED: restart watch to resume; no trading process changed.'); return 0
    except Exception as error:
        from trading_app.services.p2_demo_shadow import safe_code
        print(safe_code(error)); return 2


if __name__ == '__main__': raise SystemExit(main())
