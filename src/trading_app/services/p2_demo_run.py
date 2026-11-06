"""Approved single-account foreground demo controller. Never a real-money service."""
import argparse
import asyncio
from contextlib import ExitStack, contextmanager
from dataclasses import asdict, replace
from datetime import timedelta
import json
import multiprocessing
import os
from pathlib import Path
import secrets
import signal
import time
from uuid import UUID

from trading_app.config import HistoryOffsetMode, load_settings
from trading_app.p2.config import load_recorder_settings, local_path
from trading_app.p2.demo.controller import DemoController, consent, seal, unseal
from trading_app.p2.demo.engine import Engine, Settings
from trading_app.p2.demo.native_broker import NativeBroker
from trading_app.p2.demo.native_checks import NativeChecks
from trading_app.p2.demo.run_control import recover_halt, supervise
from trading_app.p2.recorder import read_status
from trading_app.p2.shadow.inputs import fingerprint, number
from trading_app.p2.shadow.quote_capture import LocalMT5Source
from trading_app.p2.storage.diagnostics import failure_diagnostics, record_error
from trading_app.p2.storage.journal import Journal, WriterLock, atomic_json, utcnow
from trading_app.p2.telegram_gateway.telethon_source import TelethonSource
from trading_app.services.p2_demo_shadow import safe_code


def paths(root):
    return {name: local_path(root, value) for name, value in {
        'key': '.secrets/p2/owner_demo.key', 'approval': 'data/p2/demo/owner_demo/approval.json',
        'pending_approval': 'data/p2/demo/owner_demo/pending_approval.json',
        'stop_cap_approval': 'data/p2/demo/owner_demo/stop_cap_approval.json',
        'replacement_approval': 'data/p2/demo/owner_demo/replacement_approval.json',
        'management_approval': 'data/p2/demo/owner_demo/management_approval.json',
        'proof': 'data/p2/demo/owner_demo/shadow_proof.json', 'ledger': 'data/p2/demo/owner_demo/native.json',
        'engine': 'data/p2/demo/owner_demo/engine.json', 'report': 'data/p2/reports/demo_controller.json',
        'stop_request': 'data/p2/demo/owner_demo/stop_request.json',
        'recovery': 'data/p2/reports/demo_restart.json',
    }.items()}


def pending_approved(p,settings,secret):
    if not p['pending_approval'].exists():
        return False
    value=unseal(p['pending_approval'],secret)
    if (value.get('policy')!='PENDING_V1' or value.get('settings_digest')!=settings.digest or
            value.get('scope')!='owner_demo' or value.get('expiry_seconds')!=3600 or
            value.get('entry_endpoint')!='near'):
        raise ValueError('P2_DEMO_PENDING_APPROVAL_INVALID')
    return True


def management_approved(p,settings,secret):
    if not p['management_approval'].exists():return False
    from trading_app.p2.demo.management_execution import POLICY
    value=unseal(p['management_approval'],secret);approval=unseal(p['approval'],secret)
    if (value.get('policy')!=POLICY or value.get('settings_digest')!=settings.digest or
            value.get('account_key')!=approval.get('account_key') or value.get('scope')!='owner_demo'):
        raise ValueError('P2_MANAGEMENT_APPROVAL_INVALID')
    return True


def adopt_management(root):
    from trading_app.p2.demo.management_execution import POLICY
    p=paths(root);settings=draft(root)
    with WriterLock(local_path(root,'.secrets/p2/demo.lock')):
        secret=p['key'].read_bytes();approval=unseal(p['approval'],secret)
        if approval['settings_digest']!=settings.digest or not approval.get('account_key'):
            raise ValueError('P2_MANAGEMENT_APPROVAL_INVALID')
        if management_approved(p,settings,secret):
            return dict(status='P2_MANAGEMENT_POLICY_ALREADY_SAVED',orders_sent=0)
        atomic_json(p['management_approval'],seal(dict(policy=POLICY,scope='owner_demo',
            settings_digest=settings.digest,account_key=approval['account_key'],approved_at=utcnow().isoformat()),secret))
    return dict(status='P2_MANAGEMENT_POLICY_SAVED',orders_sent=0,
                interpretation='NEXT_RUN_ONLY_EXISTING_SIZE_AND_RISK_UNCHANGED')


def stop_cap_approved(p, settings, secret):
    if not p['stop_cap_approval'].exists():
        return False
    from trading_app.p2.demo.stop_cap import POLICY
    value=unseal(p['stop_cap_approval'],secret)
    approval=unseal(p['approval'],secret)
    if (value.get('policy')!=POLICY or value.get('settings_digest')!=settings.digest or
            value.get('account_key')!=approval.get('account_key') or
            value.get('scope')!='owner_demo' or value.get('equity_below_usd')!='500'):
        raise ValueError('P2_DEMO_STOP_CAP_APPROVAL_INVALID')
    return True


def adopt_stop_cap(root):
    from trading_app.p2.demo.stop_cap import POLICY
    p=paths(root); settings=draft(root)
    with WriterLock(local_path(root,'.secrets/p2/demo.lock')):
        secret=p['key'].read_bytes(); approval=unseal(p['approval'],secret)
        if approval['settings_digest']!=settings.digest or not approval.get('account_key'):
            raise ValueError('P2_DEMO_STOP_CAP_APPROVAL_INVALID')
        atomic_json(p['stop_cap_approval'],seal({'policy':POLICY,'scope':'owner_demo',
            'settings_digest':settings.digest,'account_key':approval['account_key'],
            'equity_below_usd':'500','approved_at':utcnow().isoformat()},secret))
    return {'status':'P2_DEMO_STOP_CAP_SAVED','policy':POLICY,'orders_enabled':False,
            'interpretation':'APPLIES_TO_NEW_PAIRS_ON_NEXT_RUN_EXISTING_POSITIONS_UNCHANGED'}


def draft(root):
    if not (root/'pyproject.toml').is_file():
        raise ValueError('P2_RUN_FROM_REPOSITORY_ROOT')
    from trading_app.p2.demo.settings_migration import guard
    guard(root)
    value = json.loads(local_path(root, 'data/p2/demo/settings.proposed.json').read_text())
    settings = Settings(**value['proposal'])
    if value['settings_digest'] != settings.digest:
        raise ValueError('P2_DEMO_SETTINGS_CHANGED')
    return settings


def replacement_mode(p,settings,secret):
    from trading_app.p2.demo.replacement import POLICY
    if not p['replacement_approval'].exists():return 'DISABLED'
    value=unseal(p['replacement_approval'],secret);approval=unseal(p['approval'],secret)
    if (value.get('policy')!=POLICY or value.get('settings_digest')!=settings.digest or
        value.get('account_key')!=approval.get('account_key') or not value.get('account_key') or
        value.get('scope')!='owner_demo' or value.get('mode') not in ('SHADOW','EXECUTE','DISABLED')):
        raise ValueError('P2_DEMO_REPLACEMENT_APPROVAL_INVALID')
    return value['mode']


def adopt_replacement(root,mode='EXECUTE'):
    """Persist the selected demo-only policy; never connects, closes or starts."""
    from trading_app.p2.demo.replacement import POLICY
    if mode not in ('SHADOW','EXECUTE','DISABLED'):raise ValueError('P2_DEMO_REPLACEMENT_MODE_INVALID')
    p=paths(root);settings=draft(root)
    with WriterLock(local_path(root,'.secrets/p2/demo.lock')):
        secret=p['key'].read_bytes();approval=unseal(p['approval'],secret)
        if approval['settings_digest']!=settings.digest or not approval.get('account_key'):
            raise ValueError('P2_DEMO_REPLACEMENT_APPROVAL_INVALID')
        atomic_json(p['replacement_approval'],seal(dict(policy=POLICY,scope='owner_demo',
            settings_digest=settings.digest,account_key=approval['account_key'],mode=mode,
            approved_at=utcnow().isoformat()),secret))
    return dict(status='P2_DEMO_REPLACEMENT_POLICY_SAVED',policy=POLICY,mode=mode,orders_enabled=False,
                interpretation='NEXT_RUN_ONLY_NO_CONNECTION_OR_ORDER_SENT')


def approve(root, digest):
    settings = draft(root)
    if digest != settings.digest:
        raise ValueError('P2_DEMO_SETTINGS_NOT_APPROVED')
    p = paths(root)
    with WriterLock(local_path(root, '.secrets/p2/demo.lock')):
        if not p['key'].exists():
            if any(p[k].exists() for k in ('approval', 'proof', 'ledger', 'engine')):
                raise ValueError('P2_DEMO_IDENTITY_KEY_MISSING')
            p['key'].parent.mkdir(parents=True, exist_ok=True)
            with p['key'].open('xb') as handle:
                handle.write(secrets.token_bytes(32))
        value = consent(p['approval'], settings, p['key'].read_bytes(), utcnow(), digest)
    return {'status': 'P2_DEMO_SETTINGS_APPROVED', 'settings_digest': digest,
            'approved_at': value['approved_at'], 'orders_enabled': False,
            'interpretation': 'APPROVAL_SAVED_RUN_STILL_REQUIRES_ACCOUNT_AND_FRESH_SHADOW'}


def revise_delivery(root, old_digest, seconds):
    """Explicit owner-directed timing correction ONLY before any execution attempt."""
    if seconds not in (60,120,300):
        raise ValueError('P2_DEMO_DELIVERY_BOUND_NOT_TESTED')
    p=paths(root)
    with WriterLock(local_path(root,'.secrets/p2/demo.lock')):
        proposal_path=local_path(root,'data/p2/demo/settings.proposed.json')
        proposal=json.loads(proposal_path.read_text())
        secret=p['key'].read_bytes(); approval=unseal(p['approval'],secret)
        if (proposal['settings_digest']!=old_digest or fingerprint(proposal['proposal'])!=old_digest or
                approval['settings_digest']!=old_digest or approval['settings']!=proposal['proposal']):
            raise ValueError('P2_DEMO_SETTINGS_CHANGED')
        if p['engine'].exists() or p['engine'].with_suffix('.stop').exists():
            raise ValueError('P2_DEMO_TIMING_MIGRATION_REQUIRES_UNUSED_ACCOUNT')
        ledger=json.loads(p['ledger'].read_text()) if p['ledger'].exists() else None
        if ledger and (ledger['attempts'] or ledger['settings_digest']!=old_digest):
            raise ValueError('P2_DEMO_TIMING_MIGRATION_REQUIRES_UNUSED_ACCOUNT')
        settings=replace(Settings(**proposal['proposal']),max_signal_age_seconds=str(seconds),max_processing_age_seconds='10')
        revised=approval | {'settings_digest':settings.digest,'settings':asdict(settings),
            'timing_correction_at':utcnow().isoformat(),'previous_settings_digest':old_digest,
            'correction_basis':'OWNER_REQUESTED_MINUTE_DELAY_SUPPORT_FIXED_DELAY_AUDIT'}
        # Preserve the anchor, epoch, account binding and original consent. A crash
        # between writes leaves mismatched digests and blocks entry, never resets risk.
        atomic_json(p['approval'].with_name('approval.before_timing_correction.json'),seal(approval,secret))
        if ledger:
            atomic_json(p['ledger'],ledger | {'settings_digest':settings.digest})
        atomic_json(p['approval'],seal(revised,secret))
        atomic_json(proposal_path,proposal | {'proposal':asdict(settings),'settings_digest':settings.digest,
            'proposal_approved':True,'native_submission_implemented':True,'orders_enabled':False})
        return {'status':'P2_DEMO_DELIVERY_POLICY_REVISED','settings_digest':settings.digest,
            'publication_age_seconds':seconds,'processing_age_seconds':10,'orders_enabled':False}



def session(root, settings, telegram_settings, proposed, seconds, recovery=False):
    # Parent owns Ctrl+C: request cooperative shutdown before forced termination.
    # Ignore console SIGINT only in the spawned worker, never in the owner shell.
    if multiprocessing.parent_process() is not None:
        signal.signal(signal.SIGINT, signal.SIG_IGN)
    p = paths(root)
    source = LocalMT5Source(settings, source_clock='utc')
    controller = None
    try:
        source.initialize()
        facts = NativeChecks(source).snapshot(require_fresh_quote=False)
        if not all(facts[k] for k in ('demo', 'hedging', 'connected', 'trade_allowed')):
            raise ValueError('P2_DEMO_ACCOUNT_OR_TERMINAL_INVALID')
        if not p['ledger'].exists():
            # Do not create an unusable permanent loss anchor on the wrong starting
            # balance or an account already carrying someone else's positions.
            if number(source.module.account_info().balance) != 100 or facts['positions'] or facts['pending_orders']:
                raise ValueError('P2_DEMO_INITIAL_ACCOUNT_NOT_EMPTY_100')
        secret = p['key'].read_bytes()
        broker = NativeBroker(source, proposed, p['ledger'], p['engine'], secret,
                              pending_enabled=pending_approved(p,proposed,secret))
        from trading_app.p2.demo.concurrency import configure
        configure(broker,p['ledger'].with_name('concurrency_approval.json'),secret)
        broker.stop_cap_enabled=stop_cap_approved(p,proposed,secret)
        broker.management_enabled=management_approved(p,proposed,secret)
        def management_guard():
            if not management_approved(p,proposed,secret):raise ValueError('P2_MANAGEMENT_NOT_APPROVED')
        broker.management_guard=management_guard
        mode=replacement_mode(p,proposed,secret)
        broker.replacement_enabled=mode=='EXECUTE';broker.replacement_shadow=mode=='SHADOW'
        if mode!='DISABLED':
            def replacement_guard():
                if replacement_mode(p,proposed,secret)!=mode:
                    raise ValueError('P2_DEMO_REPLACEMENT_APPROVAL_INVALID')
            broker.replacement_guard=replacement_guard
        if broker.stop_cap_enabled:
            def stop_cap_guard():
                if not stop_cap_approved(p,proposed,secret):
                    raise ValueError('P2_DEMO_STOP_CAP_APPROVAL_INVALID')
            broker.stop_cap_guard=stop_cap_guard
        if broker.pending_enabled:
            def pending_guard():
                if not pending_approved(p,proposed,secret):
                    raise ValueError('P2_DEMO_PENDING_APPROVAL_INVALID')
            broker.pending_guard=pending_guard
        if recovery:
            result = recover_halt(broker, proposed, p['approval'], secret, p['recovery'], utcnow)
            atomic_json(p['report'], {'status': 'P2_DEMO_READY_TO_START', 'state': 'STOPPED',
                'mode': 'READY_TO_START', 'heartbeat_at': utcnow().isoformat(), 'orders_enabled': False,
                'settings_digest': proposed.digest, 'owner_approved': True, 'last_error': None,
                'submission_attempts_total': result['tracked_attempts'],
                **{k: result[k] for k in ('balance_usd', 'equity_usd', 'realized_net_usd',
                                          'loss_used_usd', 'open_position_count', 'recovered_partial_pairs')}})
            return
        journal = Journal(local_path(root, 'data/p2/raw/journal.jsonl'), telegram_settings.providers)
        if set(telegram_settings.providers.values()) & journal.blocked:
            raise ValueError('P2_PROVIDER_BLOCKED')
        journal.record_policy(telegram_settings.retention_days, telegram_settings.terms_reviewed_on)
        telegram = TelethonSource(telegram_settings, local_path(root, '.secrets/p2/user'))
        from trading_app.p2.demo.exit_comparison import ExitComparison, read_ticks
        exit_observer = ExitComparison(journal, proposed, lambda a,b: read_ticks(source,a,b), utcnow())
        controller = DemoController(telegram, journal, local_path(root, 'data/p2/state/status.json'),
            telegram_settings.retention_days, broker=broker, settings=proposed, report_path=p['report'],
            approval_path=p['approval'], proof_path=p['proof'], secret=secret,
            expires_at=(utcnow()+timedelta(seconds=seconds)).isoformat() if seconds else None,
            stop_path=p['stop_request'], exit_observer=exit_observer)
        controller.reconcile()
        asyncio.run(supervise(controller, seconds))
    except Exception as error:
        record_error(root/'data/p2/logs', 'demo_session', error)
        if controller:
            controller.fail(error)
        atomic_json(p['recovery'] if recovery else p['report'], {'status': 'P2_DEMO_RESTART_BLOCKED' if recovery else 'P2_DEMO_CONTROLLER_BLOCKED', 'state': 'FAILED',
            'heartbeat_at': utcnow().isoformat(), 'last_error': safe_code(error), 'orders_enabled': False,
            'submission_attempts_total': None, 'owner_approved': True,
            **failure_diagnostics(error),
            'interpretation': 'CHECK_PERSISTENT_LEDGER_NEVER_ASSUME_NO_FILL_AFTER_FAILURE'})
    finally:
        if controller:
            controller.broker.permit = None
        source.close()


@contextmanager
def stop_transition(root):
    deadline=time.monotonic()+3
    with ExitStack() as stack:
        while True:
            try:
                stack.enter_context(WriterLock(local_path(root,'.secrets/p2/stop-transition.lock')))
                break
            except RuntimeError as exc:
                if not str(exc).startswith('P2_ALREADY_RUNNING') or time.monotonic()>=deadline:
                    raise
                time.sleep(.02)
        yield


def clear_start_stop_request(root, marker):
    # A delayed web launch must never erase a stop submitted after its admission.
    # The manual CLI still clears its previous session's stop on explicit start.
    with stop_transition(root):
        token=os.environ.get('P2_PANEL_RUN_REQUEST')
        if token:
            folder=local_path(root,'.secrets/p2/panel')
            receipt=json.loads((folder/(str(UUID(token))+'.json')).read_text(encoding='utf-8'))
            latest=json.loads((folder/'last.json').read_text(encoding='utf-8'))
            epoch_path=folder/'stop-stamp.json'
            epoch=json.loads(epoch_path.read_text(encoding='utf-8'))['id'] if epoch_path.exists() else None
            stop=json.loads(marker.read_text(encoding='utf-8')) if marker.exists() else {}
            if (latest.get('request_id')!=token or receipt.get('stop_epoch')!=epoch or
                    stop.get('requested_at','')>=receipt['at']):
                raise ValueError('P2_DEMO_PANEL_START_CANCELLED')
        marker.unlink(missing_ok=True)


def request_stop(root):
    with stop_transition(root):
        atomic_json(paths(root)['stop_request'], {'requested_at': utcnow().isoformat()})
    return {'status': 'P2_DEMO_STOP_REQUESTED', 'orders_enabled': False,
            'interpretation': 'WAIT_FOR_STOPPED_DOES_NOT_CLOSE_POSITIONS'}


def run(root, seconds=None, terminal_path=None, *, recovery=False, pending_policy=None):
    if seconds is not None and not 1 <= seconds <= 3600:
        raise ValueError('P2_DEMO_RUN_DURATION_INVALID')
    proposed = draft(root); p = paths(root)
    with ExitStack() as stack:
        for name in ('demo', 'quotes', 'process'):
            stack.enter_context(WriterLock(local_path(root, f'.secrets/p2/{name}.lock')))
        approval = unseal(p['approval'], p['key'].read_bytes())
        if approval['settings_digest'] != proposed.digest:
            raise ValueError('P2_DEMO_SETTINGS_CHANGED')
        if pending_policy:
            if recovery or pending_policy!='PENDING_V1':
                raise ValueError('P2_DEMO_PENDING_POLICY_INVALID')
            # An additive signed policy preserves account binding, rehearsal proof,
            # original loss anchor and all attempts; no ledger migration/reset.
            atomic_json(p['pending_approval'],seal({'policy':pending_policy,
                'settings_digest':proposed.digest,'approved_at':utcnow().isoformat(),
                'scope':'owner_demo','expiry_seconds':3600,'entry_endpoint':'near'},p['key'].read_bytes()))
        if not recovery and p['engine'].with_suffix('.stop').exists():
            raise ValueError('P2_DEMO_HALTED')
        telegram_settings = None if recovery else load_recorder_settings(root)
        settings = replace(load_settings(root/'.env'), broker_name='Exness', broker_server=proposed.expected_server,
            broker_symbol=proposed.broker_symbol, mt5_history_offset_mode=HistoryOffsetMode.FIXED,
            mt5_history_time_offset_hours=0)
        if terminal_path:
            settings = replace(settings, mt5_terminal_path=Path(terminal_path))
        if settings.mt5_terminal_path:
            from trading_app.p2.demo.account_session import terminal_session_lock
            workspace=os.environ.get('P2_ACCOUNT_WORKSPACES') or local_path(root,'data/product_platform/account_runtime/workspaces')
            stack.enter_context(terminal_session_lock(workspace,settings.mt5_terminal_path))
        target = p['recovery'] if recovery else p['report']
        if not recovery:
            clear_start_stop_request(root,p['stop_request'])
        atomic_json(target, {'status': 'P2_DEMO_RESTART_CHECKING' if recovery else 'P2_DEMO_CONTROLLER_STARTING', 'state': 'STARTING',
            'heartbeat_at': utcnow().isoformat(), 'owner_approved': True, 'orders_enabled': False})
        worker = multiprocessing.get_context('spawn').Process(
            target=session, args=(root, settings, telegram_settings, proposed, seconds, recovery))
        worker.start()
        try:
            deadline = time.monotonic()+45 if recovery else time.monotonic()+seconds+45 if seconds else float('inf')
            progress, mtime = time.monotonic(), target.stat().st_mtime_ns
            stopping_at = None
            next_report = 0
            while worker.is_alive() and time.monotonic() < deadline:
                worker.join(1)
                current = target.stat().st_mtime_ns
                if current != mtime:
                    progress, mtime = time.monotonic(), current
                if time.monotonic()-progress > 45:
                    break
                if not recovery and time.monotonic() >= next_report:
                    # Report failure never authorizes orders or stops supervision.
                    try:
                        from trading_app.services.p2_account_report import build
                        build(root)
                    except Exception as error:
                        record_error(root/'data/p2/logs', 'account_report_refresh', error)
                    try:
                        from trading_app.services.p2_exit_comparison import build as comparison_report
                        comparison_report(root)
                    except Exception as error:
                        record_error(root/'data/p2/logs', 'exit_comparison_report_refresh', error)
                    next_report = time.monotonic()+15
                if not recovery and p['stop_request'].exists():
                    stopping_at = stopping_at or time.monotonic()
                    if time.monotonic()-stopping_at > 45:
                        break
            if worker.is_alive() or worker.exitcode != 0:
                raise RuntimeError('P2_DEMO_CONTROLLER_WORKER_FAILED')
        except KeyboardInterrupt:
            request_stop(root)
            try:
                worker.join(45)
            except BaseException:
                # A second Ctrl+C must not bypass the uncertain-outcome halt.
                pass
            if worker.is_alive() or worker.exitcode != 0:
                atomic_json(p['engine'].with_suffix('.stop'), {'stopped': True})
                if worker.is_alive():
                    worker.terminate()
                worker.join()
                atomic_json(target, {'status': 'P2_DEMO_CONTROLLER_INTERRUPTED', 'state': 'FAILED',
                    'heartbeat_at': utcnow().isoformat(), 'orders_enabled': False,
                    'last_error': 'P2_DEMO_RECONCILIATION_REQUIRED'})
        except BaseException:
            # Killing a hung native call cannot prove it did not fill. A durable
            # stop survives the worker; only read-only reconciliation follows.
            atomic_json(p['engine'].with_suffix('.stop'), {'stopped': True})
            if worker.is_alive():
                worker.terminate()
            worker.join()
            atomic_json(target, {'status': 'P2_DEMO_CONTROLLER_INTERRUPTED', 'state': 'FAILED',
                'heartbeat_at': utcnow().isoformat(), 'orders_enabled': False, 'owner_approved': True,
                'submission_attempts_total': None, 'last_error': 'P2_DEMO_RECONCILIATION_REQUIRED'})
            raise
        finally:
            if worker.is_alive():
                worker.terminate()
            worker.join()
        return json.loads(target.read_text())


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('approve', 'run', 'status', 'stop', 'resume', 'revise-delivery', 'adopt-stop-cap','adopt-replacement','adopt-management'))
    parser.add_argument('--settings-digest')
    parser.add_argument('--seconds', type=int, help='Optional bounded check (1–3600 seconds); omit to run until stopped')
    parser.add_argument('--terminal-path')
    parser.add_argument('--publication-age-seconds',type=int)
    parser.add_argument('--pending-policy',choices=['PENDING_V1'],help='Adopt near-entry LIMIT orders with one-hour server expiry; saved for future runs')
    parser.add_argument('--replacement-mode',choices=['SHADOW','EXECUTE','DISABLED'],help='Saved by adopt-replacement only; defaults to EXECUTE and applies on the next controller start')
    args = parser.parse_args(argv); root = Path.cwd().resolve()
    if args.replacement_mode is not None and args.command!='adopt-replacement':
        parser.error('--replacement-mode belongs to adopt-replacement, not run')
    try:
        if args.command == 'adopt-management':
            result=adopt_management(root)
        elif args.command == 'adopt-replacement':
            result=adopt_replacement(root,args.replacement_mode or 'EXECUTE')
        elif args.command == 'adopt-stop-cap':
            result = adopt_stop_cap(root)
        elif args.command == 'revise-delivery':
            result = revise_delivery(root,args.settings_digest,args.publication_age_seconds)
        elif args.command == 'approve':
            result = approve(root, args.settings_digest)
        elif args.command == 'run':
            print('P2_DEMO_RUN: may place approved DEMO orders on the first eligible signal after inline validation; status/stop in another terminal.', flush=True)
            result = run(root, args.seconds, args.terminal_path, pending_policy=args.pending_policy)
        elif args.command == 'stop':
            result = request_stop(root)
        elif args.command == 'resume':
            result = run(root, terminal_path=args.terminal_path, recovery=True)
        else:
            result = read_status(paths(root)['report'])
            if result.get('state') in ('STALE_PROCESS', 'CLOCK_REGRESSION', 'NOT_STARTED'):
                result['orders_enabled'] = False
            if paths(root)['stop_request'].exists():
                result.update(stop_requested=True, orders_enabled=False)
        print(json.dumps(result, indent=2))
        if args.command in ('approve', 'run', 'stop', 'resume','revise-delivery','adopt-replacement'):
            from trading_app.services.p2_account_report import build
            build(root)
        return 2 if result.get('state') == 'FAILED' else 0
    except KeyboardInterrupt:
        print('P2_DEMO_INTERRUPTED: stop saved; inspect broker positions before restarting')
        return 130
    except Exception as error:
        record_error(root/'data/p2/logs', 'demo_command', error)
        code = safe_code(error)
        if code == 'P2_DEMO_HALTED':
            try:
                saved = json.loads(paths(root)['report'].read_text()).get('last_error')
                cause = safe_code(ValueError(saved)) if isinstance(saved, str) else 'UNKNOWN'
            except (OSError, ValueError):
                cause = 'UNKNOWN'
            print('P2_DEMO_HALTED: saved cause='+cause+'. No orders sent. '
                  'Run python -m trading_app.services.p2_demo_run resume with the same '
                  '--terminal-path for read-only reconciliation. Only after '
                  'P2_DEMO_RESTART_CHECK_PASSED, run your original command. '
                  'Do not delete the halt or ledger files.')
        else:
            print(code+': see docs/p2_demo_controller.md; private details suppressed')
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
