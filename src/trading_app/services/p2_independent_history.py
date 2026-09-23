"""Bounded read-only Exness calendar history: download once, inspect offline."""
import argparse
from dataclasses import replace
from datetime import timedelta
import json
import multiprocessing
from pathlib import Path
import re
import time

from trading_app.p2.config import local_path
from trading_app.p2.independent_history import RELATIVE, claim, collect, compact, inspect, registered
from trading_app.p2.storage.journal import WriterLock, atomic_json


class BrokerHistory:
    def __init__(self, root, terminal):
        from trading_app.config import load_settings, HistoryOffsetMode
        from trading_app.services.p2_demo_run import draft
        from trading_app.p2.shadow.quote_capture import LocalMT5Source
        settings = draft(root)
        configured = replace(load_settings(root / '.env'), broker_name='Exness',
            broker_server=settings.expected_server, broker_symbol=settings.broker_symbol,
            mt5_history_offset_mode=HistoryOffsetMode.FIXED, mt5_history_time_offset_hours=0,
            mt5_terminal_path=Path(terminal))
        self.source = LocalMT5Source(configured, source_clock='utc')

    def initialize(self):
        self.source.initialize()

    def specification(self):
        return self.source.specification()

    def read(self, start, end):
        self.source.check_identity()
        m = self.source.module
        if getattr(m.terminal_info(), 'connected', False) is not True:
            raise ValueError('P2_HISTORY_TERMINAL_DISCONNECTED')
        # MT5 range end is inclusive. Adjacent pages use disjoint millisecond ranges.
        rows = m.copy_ticks_range(self.source.settings.broker_symbol, start,
                                 end-timedelta(milliseconds=1), m.COPY_TICKS_ALL)
        self.source.check_identity()
        if rows is None:
            raise ValueError('P2_HISTORY_BROKER_REQUEST_FAILED')
        return rows

    def close(self):
        self.source.close()


def worker(root, terminal, registration):
    root = Path(root)
    try:
        source = BrokerHistory(root, terminal)
        collect(local_path(root, RELATIVE), registration, source)
    except Exception as error:
        from trading_app.p2.storage.diagnostics import record_error
        record_error(root / 'data/p2/logs', 'independent_history_worker', error)
        folder = local_path(root, RELATIVE)
        value = json.loads((folder / 'manifest.json').read_text())
        value.update(state='FAILED', stop_reason='P2_HISTORY_WORKER_FAILED')
        atomic_json(folder / 'manifest.json', value)


def download(root, terminal):
    registration = registered(root)
    with WriterLock(local_path(root, '.secrets/p2/independent_history.lock')):
        claim(root, registration)
        process = multiprocessing.get_context('spawn').Process(target=worker, args=(str(root), terminal, registration))
        process.start()
        deadline = time.monotonic()+registration['protocol']['source']['acquisition_budget']['max_wall_seconds']
        reason = None
        try:
            while process.is_alive() and time.monotonic() < deadline:
                process.join(timeout=1)
            if process.is_alive():
                reason = 'TIME_LIMIT'
        except KeyboardInterrupt:
            reason = 'OWNER_INTERRUPTED'
        finally:
            if process.is_alive():
                # Kill only our read-only worker, never MT5 or the demo controller.
                process.terminate(); process.join(timeout=5)
                if process.is_alive():
                    process.kill(); process.join(timeout=5)
            path = local_path(root, RELATIVE+'/manifest.json')
            report = json.loads(path.read_text())
            if reason or report['state'] in {'STARTING', 'RUNNING'}:
                report.update(state='INTERRUPTED', stop_reason=reason or 'WORKER_EXITED_WITHOUT_FINAL_CHECKPOINT')
                atomic_json(path, report)
        return compact(report)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['download', 'inspect'])
    parser.add_argument('--terminal-path', default=r'C:\Program Files\MetaTrader 5\terminal64.exe')
    args = parser.parse_args(argv)
    try:
        result = download(Path.cwd(), args.terminal_path) if args.command == 'download' else inspect(Path.cwd())
        print(json.dumps(result, indent=2))
        return 2 if result['state'] in {'FAILED', 'INTERRUPTED'} else 0
    except Exception as error:
        from trading_app.p2.storage.diagnostics import record_error
        record_error(Path.cwd() / 'data/p2/logs', 'independent_history_cli', error)
        code = str(error)
        print(code if re.fullmatch(r'P2_[A-Z0-9_]+', code) else 'P2_HISTORY_UNAVAILABLE')
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
