"""Read-only native-adapter account inspection; no activation/submission command."""
import argparse
from dataclasses import replace
import json
import multiprocessing
from tempfile import TemporaryDirectory
from pathlib import Path

from trading_app.config import HistoryOffsetMode, load_settings
from trading_app.p2.config import local_path
from trading_app.p2.demo.engine import Engine, Settings
from trading_app.p2.demo.native_checks import NativeChecks
from trading_app.p2.demo.native_broker import NativeBroker, signed
from trading_app.p2.shadow.inputs import number
from trading_app.p2.shadow.quote_capture import LocalMT5Source
from trading_app.p2.storage.journal import WriterLock, atomic_json, utcnow
from trading_app.services.p2_demo_shadow import safe_code
from trading_app.services.p2_exness_check import bounded_worker


def inspect(source, draft, root):
    try:
        source.initialize()
        ledger = local_path(root, 'data/p2/demo/owner_demo/native.json')
        reconciled = None
        if ledger.exists():
            # Never recreate a missing identity key over an existing execution ledger.
            secret = local_path(root, '.secrets/p2/owner_demo.key').read_bytes()
            broker = NativeBroker(source, draft, ledger, local_path(root, 'data/p2/demo/owner_demo/engine.json'), secret)
            reconciled = broker.reconcile()
            if broker.engine_path.exists():
                Engine(broker.engine_path, draft, utcnow).reconcile(broker)
        else:
            broker = NativeChecks(source)
        facts = broker.snapshot()
        account = source.module.account_info()
        balance = number(account.balance, positive=True)
        report = {'status': 'P2_DEMO_ACCOUNT_INSPECTED', 'checked_at': utcnow().isoformat(),
                  'scope': 'owner_demo', 'native_adapter_implemented': True, 'orders_sent_this_command': 0,
                  'orders_enabled': False, 'proposal_approved': False, 'balance_usd': str(balance),
                  'requested_start_balance_usd': '100', 'balance_matches_requested_start': balance == 100,
                  'equity_usd': str(number(account.equity, positive=True)), 'free_margin_usd': facts['margin_free'],
                  'demo': facts['demo'], 'hedging': facts['hedging'], 'connected': facts['connected'],
                  'trade_allowed': facts['trade_allowed'], 'open_position_count': len(facts['positions']),
                  'pending_order_count': len(facts['pending_orders']), 'ledger_exists': reconciled is not None,
                  'loss_used_usd': facts['loss_used_usd'] if reconciled else None,
                  'loss_basis': facts['loss_basis'] if reconciled else 'NOT_STARTED',
                  'realized_net_usd': facts.get('realized_net_usd'),
                  'tracked_attempts': len(reconciled['attempts']) if reconciled else 0,
                  'interpretation': 'READ_ONLY_NOT_EXECUTION_APPROVAL'}
        for field in ('profit', 'commission', 'swap', 'fee'):
            report['tracked_' + field + '_usd'] = (str(sum(signed(a['evidence']['broker_amounts_signed'][field])
                for a in reconciled['attempts'].values())) if reconciled and reconciled['attempts'] else None)
        return report
    finally:
        source.close()


def worker(root, settings, draft, path, scratch=None):
    try:
        source = LocalMT5Source(settings, source_clock='utc')
        if scratch is not None:
            from trading_app.p2.demo.recovery_inspection import inspect_recovery
            result = inspect_recovery(source, draft, root, scratch)
        else:
            result = inspect(source, draft, root)
        atomic_json(path, result)
    except Exception as error:
        atomic_json(path, {'status': 'P2_DEMO_ACCOUNT_BLOCKED', 'checked_at': utcnow().isoformat(),
                          'error': safe_code(error), 'orders_enabled': False, 'orders_sent_this_command': 0})


def run(root, terminal_path=None, *, recovery_check=False):
    if not (root/'pyproject.toml').is_file():
        raise ValueError('P2_RUN_FROM_REPOSITORY_ROOT')
    proposal = json.loads(local_path(root, 'data/p2/demo/settings.proposed.json').read_text())
    draft = Settings(**proposal['proposal'])
    if proposal['settings_digest'] != draft.digest:
        raise ValueError('P2_DEMO_SETTINGS_CHANGED')
    settings = replace(load_settings(root/'.env'), broker_name='Exness', broker_server=draft.expected_server,
                       broker_symbol=draft.broker_symbol, mt5_history_offset_mode=HistoryOffsetMode.FIXED,
                       mt5_history_time_offset_hours=0)
    if terminal_path:
        settings = replace(settings, mt5_terminal_path=Path(terminal_path))
    with WriterLock(local_path(root, '.secrets/p2/demo.lock')), WriterLock(local_path(root, '.secrets/p2/quotes.lock')):
        path = local_path(root, 'data/p2/reports/demo_recovery_inspection.json' if recovery_check else 'data/p2/reports/demo_account.json')
        atomic_json(path, {'status': 'P2_DEMO_ACCOUNT_STARTING', 'orders_enabled': False, 'orders_sent_this_command': 0})
        # Parent owns cleanup, including when a hung MT5 worker is terminated.
        # Scratch journals stay in ignored runtime storage, never the source ledger.
        with TemporaryDirectory(prefix='recovery-check-', dir=path.parent) as scratch:
            process = multiprocessing.get_context('spawn').Process(target=worker,
                args=(root, settings, draft, path, Path(scratch) if recovery_check else None))
            return bounded_worker(process, path, timeout=30)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('inspect', 'status', 'recovery-check', 'recovery-status'))
    parser.add_argument('--terminal-path')
    args = parser.parse_args(argv)
    root = Path.cwd().resolve()
    try:
        report = (run(root, args.terminal_path, recovery_check=args.command=='recovery-check')
                  if args.command in ('inspect','recovery-check') else
                  json.loads(local_path(root, 'data/p2/reports/demo_recovery_inspection.json'
                      if args.command=='recovery-status' else 'data/p2/reports/demo_account.json').read_text()))
        print(json.dumps(report, indent=2))
        return 0 if report['status'] in ('P2_DEMO_ACCOUNT_INSPECTED','P2_RECOVERY_INSPECTION_PASSED') else 2
    except Exception as error:
        print(safe_code(error) + ': inspect local setup; private details suppressed')
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
