"""Bounded foreground Telegram-to-Exness request rehearsal. No order submission."""
import argparse
import asyncio
from contextlib import ExitStack
from dataclasses import replace
import json
import multiprocessing
from pathlib import Path
import re
import time

from trading_app.config import HistoryOffsetMode, load_settings
from trading_app.p2.config import load_recorder_settings, local_path
from trading_app.p2.demo.coordinator import ShadowRecorder
from trading_app.p2.demo.engine import Settings
from trading_app.p2.demo.native_checks import NativeChecks
from trading_app.p2.recorder import read_status
from trading_app.p2.shadow.quote_capture import LocalMT5Source
from trading_app.p2.storage.journal import Journal, WriterLock, atomic_json, utcnow
from trading_app.p2.telegram_gateway.telethon_source import TelethonSource


def safe_code(error):
    code = str(error).partition(':')[0]
    return code if re.fullmatch(r'P2_[A-Z0-9_]+', code) else 'P2_DEMO_SHADOW_FAILED'


def session(root, settings, telegram_settings, draft, seconds, path):
    source = LocalMT5Source(settings, source_clock='utc')
    try:
        source.initialize()
        broker = NativeChecks(source)
        facts = broker.snapshot()
        if not all(facts[k] for k in ('demo', 'hedging', 'connected', 'trade_allowed')):
            raise ValueError('P2_DEMO_ACCOUNT_OR_TERMINAL_INVALID')
        if facts['positions'] or facts['pending_orders']:
            raise ValueError('P2_DEMO_EXPOSURE_LIMIT')
        journal = Journal(local_path(root, 'data/p2/raw/journal.jsonl'), telegram_settings.providers)
        if set(telegram_settings.providers.values()) & journal.blocked:
            raise ValueError('P2_PROVIDER_BLOCKED')
        journal.record_policy(telegram_settings.retention_days, telegram_settings.terms_reviewed_on)
        telegram = TelethonSource(telegram_settings, local_path(root, '.secrets/p2/user'))
        recorder = ShadowRecorder(telegram, journal, local_path(root, 'data/p2/state/status.json'),
                                  telegram_settings.retention_days, broker=broker, settings=draft, report_path=path)
        asyncio.run(recorder.run(history_pages=0, live_seconds=seconds))
    except Exception as error:
        atomic_json(path, {'status': 'P2_DEMO_SHADOW_FAILED', 'state': 'FAILED',
                          'heartbeat_at': utcnow().isoformat(), 'error': safe_code(error),
                          'orders_sent': 0, 'orders_enabled': False, 'fresh_signal_shadow_verified': False})
    finally:
        source.close()


def run(root, seconds, terminal_path=None):
    if not (root / 'pyproject.toml').is_file():
        raise ValueError('P2_RUN_FROM_REPOSITORY_ROOT')
    if not 1 <= seconds <= 3600:
        raise ValueError('P2_DEMO_SHADOW_DURATION_INVALID')
    with ExitStack() as stack:
        for name in ('demo', 'quotes', 'process'):
            stack.enter_context(WriterLock(local_path(root, f'.secrets/p2/{name}.lock')))
        proposal = json.loads(local_path(root, 'data/p2/demo/settings.proposed.json').read_text())
        draft = Settings(**proposal['proposal'])
        if proposal.get('settings_digest') != draft.digest or proposal.get('proposal_approved') is not False:
            raise ValueError('P2_DEMO_SHADOW_PROPOSAL_INVALID')
        telegram_settings = load_recorder_settings(root)
        settings = replace(load_settings(root / '.env'), broker_name='Exness', broker_server=draft.expected_server,
                           broker_symbol=draft.broker_symbol, mt5_history_offset_mode=HistoryOffsetMode.FIXED,
                           mt5_history_time_offset_hours=0)
        if terminal_path:
            settings = replace(settings, mt5_terminal_path=Path(terminal_path))
        path = local_path(root, 'data/p2/reports/demo_shadow.json')
        atomic_json(path, {'status': 'P2_DEMO_SHADOW_STARTING', 'state': 'STARTING',
                          'heartbeat_at': utcnow().isoformat(), 'orders_sent': 0, 'orders_enabled': False})
        worker = multiprocessing.get_context('spawn').Process(
            target=session, args=(root, settings, telegram_settings, draft, seconds, path))
        worker.start()
        try:
            # Native calls can hang beyond their advertised timeout. The parent
            # owns every process lock until the child is stopped, even on Ctrl+C.
            deadline = time.monotonic() + seconds + 45
            last_progress, last_mtime = time.monotonic(), path.stat().st_mtime_ns
            while worker.is_alive() and time.monotonic() < deadline:
                worker.join(1)
                mtime = path.stat().st_mtime_ns
                if mtime != last_mtime:
                    last_progress, last_mtime = time.monotonic(), mtime
                if time.monotonic() - last_progress > 45:
                    break
            if worker.is_alive() or worker.exitcode != 0:
                raise RuntimeError('P2_DEMO_SHADOW_WORKER_TIMEOUT_OR_FAILURE')
        except BaseException:
            atomic_json(path, {'status': 'P2_DEMO_SHADOW_INTERRUPTED', 'state': 'FAILED',
                              'heartbeat_at': utcnow().isoformat(), 'orders_sent': 0,
                              'orders_enabled': False, 'fresh_signal_shadow_verified': False})
            raise
        finally:
            if worker.is_alive():
                worker.terminate()
            worker.join()
        return json.loads(path.read_text())


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('run', 'status'))
    parser.add_argument('--seconds', type=int, default=60)
    parser.add_argument('--terminal-path')
    args = parser.parse_args(argv)
    root = Path.cwd().resolve()
    try:
        if args.command == 'status':
            report = read_status(local_path(root, 'data/p2/reports/demo_shadow.json'))
        else:
            print('P2_DEMO_SHADOW_STARTING: no orders; status may run in another terminal; Ctrl+C stops.', flush=True)
            report = run(root, args.seconds, args.terminal_path)
        print(json.dumps(report, indent=2))
        return 2 if report.get('state') == 'FAILED' else 0
    except KeyboardInterrupt:
        print('P2_DEMO_SHADOW_INTERRUPTED: no orders sent')
        return 130
    except Exception as error:
        print(safe_code(error) + ': see docs/p2_demo_shadow.md; private details suppressed')
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
