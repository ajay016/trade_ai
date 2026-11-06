"""Local owner console for the existing, single-account Exness demo CLI."""
import argparse
from datetime import UTC, datetime
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from uuid import UUID

from trading_app.p2.recorder import read_status
from trading_app.p2.storage.journal import WriterLock, atomic_json
from trading_app.services.p2_demo_run import paths, request_stop

ACTIONS = ('start', 'stop', 'restart', 'resume')
ACTIVE = {'CONNECTED_IDLE', 'RECORDING', 'STARTING', 'EXECUTION_PAUSED'}
DEFAULT_TERMINAL = r'E:\Software\MetaTrader5 Apps\exness_demo_1\terminal64.exe'


def now():
    return datetime.now(UTC)


def locked(root):
    lock = root / '.secrets/p2/demo.lock'
    if not lock.exists():
        return False
    try:
        with WriterLock(lock):
            return False
    except RuntimeError as exc:
        if 'P2_ALREADY_RUNNING' in str(exc):
            return True
        raise


def read_object(path):
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding='utf-8'))


def snapshot(root):
    files = paths(root)
    report = read_status(files['report'])
    decision = report.get('last_message_decision') or {}
    records = [read_object(root / '.secrets/p2/panel'/name) for name in ('last.json','last-stop.json')]
    last = max(records, key=lambda item:item.get('at',''))
    recovery = read_object(files['recovery'])
    return {
        'state':report.get('state'), 'mode':report.get('mode'), 'heartbeat':report.get('heartbeat_at'),
        'started':report.get('started_at'), 'age':report.get('heartbeat_age_seconds'),
        'error':report.get('last_error'), 'exclusive_lock':locked(root),
        'telegram_seen':report.get('telegram_connected_once') is True, 'orders_enabled':report.get('orders_enabled') is True,
        'halt':files['engine'].with_suffix('.stop').exists(), 'stop_requested':files['stop_request'].exists(),
        'recovery':recovery.get('status'), 'recovery_at':recovery.get('checked_at') or recovery.get('heartbeat_at'),
        'decision':{key:decision.get(key) for key in ('decided_at','message_id','outcome','parse_reason')},
        'last_request':last,
    }


def cli(root, verb, terminal, log):
    args = [sys.executable, '-m', 'trading_app.services.p2_demo_run', verb]
    if verb in ('run', 'resume'):
        args += ['--terminal-path', str(terminal)]
    env=os.environ.copy()
    if verb=='run':
        env['P2_PANEL_RUN_REQUEST']=log.stem
    with log.open('wb') as output:
        return subprocess.Popen(args, cwd=root, env=env, stdin=subprocess.DEVNULL, stdout=output,
                                stderr=subprocess.STDOUT, creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))


def exit_reason(log):
    with log.open('rb') as stream:
        stream.seek(0, 2)
        stream.seek(max(0, stream.tell()-8192))
        lines = stream.read().decode('utf-8', errors='replace').splitlines()
    for line in reversed(lines):
        match = re.match(r'^(P2_[A-Z0-9_]+):', line)
        if match:
            return match[1]
    return 'COMMAND_EXITED_CHECK_STATUS'


def wait_for_exit(root, session_start):
    deadline = time.monotonic() + 62
    while time.monotonic() < deadline:
        report = snapshot(root)
        if report['halt'] or report['state'] == 'FAILED':
            raise ValueError('SAVED_HALT_CHECK_RECOVERY')
        if report['started'] and report['started'] != session_start:
            raise ValueError('SESSION_CHANGED_CHECK_STATUS')
        if not report['exclusive_lock'] and report['state'] == 'STOPPED':
            return
        time.sleep(.5)
    raise ValueError('EXIT_NOT_CONFIRMED')


def stop_stamp(root):
    return read_object(root/'.secrets/p2/panel/stop-stamp.json').get('id')


def launch(root, terminal, log, expected_stop):
    existing = snapshot(root)
    if existing['exclusive_lock'] or existing['state'] in ACTIVE:
        raise ValueError('CONTROLLER_OR_CHECK_ACTIVE')
    if existing['halt']:
        raise ValueError('SAVED_HALT_CHECK_RECOVERY')
    if existing['state'] not in ('STOPPED','NOT_STARTED'):
        raise ValueError('CHECK_RECOVERY_BEFORE_START')
    if stop_stamp(root) != expected_stop:
        raise ValueError('START_CANCELLED_BY_STOP')
    process = cli(root, 'run', terminal, log)
    # Hold the panel transition lock until the original CLI has acquired its own
    # lock and published a new heartbeat. Never infer listening from a PID.
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise ValueError(exit_reason(log))
        current = snapshot(root)
        if current['exclusive_lock'] and current['heartbeat'] != existing['heartbeat'] and current['heartbeat']:
            if stop_stamp(root) != expected_stop:
                request_stop(root)
                return 'STOP_REQUESTED_CHECK_EXIT'
            return 'START_ACCEPTED_CHECK_HEARTBEAT'
        time.sleep(.15)
    return 'START_UNCONFIRMED_CHECK_STATUS'


def execute(root, action, terminal, receipt, expected_stop):
    state = snapshot(root)
    if not terminal.is_absolute() or terminal.name.lower() != 'terminal64.exe' or not terminal.is_file():
        raise ValueError('CONFIGURED_EXNESS_TERMINAL_MISSING')
    if action == 'restart':
        if not state['exclusive_lock'] or state['state'] not in ACTIVE or not state['started']:
            raise ValueError('NO_CONFIRMED_SESSION_TO_RESTART')
        request_stop(root)
        wait_for_exit(root, state['started'])
    if action in ('start','restart'):
        return launch(root, terminal, receipt.with_suffix('.log'),expected_stop)
    if state['exclusive_lock'] or state['state'] in ACTIVE:
        raise ValueError('STOP_AND_CONFIRM_EXIT_FIRST')
    process = cli(root, 'resume', terminal, receipt.with_suffix('.log'))
    try:
        code = process.wait(timeout=65)
    except subprocess.TimeoutExpired:
        return 'RECOVERY_UNCONFIRMED_CHECK_STATUS'
    if code:
        raise ValueError(exit_reason(receipt.with_suffix('.log')))
    recovered = snapshot(root)
    if recovered['recovery'] != 'P2_DEMO_RESTART_CHECK_PASSED' or recovered['halt']:
        raise ValueError('RECOVERY_NOT_CONFIRMED')
    return 'P2_DEMO_RESTART_CHECK_PASSED'


def submit(root, action, terminal, request_id, owner):
    if action not in ACTIONS:
        raise ValueError('UNKNOWN_ACTION')
    folder = root / '.secrets/p2/panel'
    receipt = folder / (str(UUID(request_id))+'.json')
    expected_stop=stop_stamp(root)
    with WriterLock(folder/('stop.lock' if action=='stop' else 'transition.lock')):
        if receipt.exists():
            row = read_object(receipt)
            if row['action'] != action or row['owner'] != owner:
                raise ValueError('REQUEST_ID_CONFLICT')
            return row
        row = dict(action=action, request_id=str(UUID(request_id)), owner=owner, at=now().isoformat(), stop_epoch=expected_stop, result='REQUEST_RECORDED')
        atomic_json(receipt,row)
        last_file=folder/('last-stop.json' if action=='stop' else 'last.json')
        atomic_json(last_file,row)
        try:
            if action=='stop':
                atomic_json(folder/'stop-stamp.json',{'id':row['request_id']})
                request_stop(root)
                row['result']='STOP_REQUESTED_CHECK_EXIT'
            else:
                row['result'] = execute(root,action,terminal,receipt,expected_stop)
        except (OSError, ValueError, RuntimeError) as exc:
            reason = str(exc)
            row['result'] = reason if re.fullmatch('[A-Z0-9_]+',reason) else 'COMMAND_UNCONFIRMED_CHECK_STATUS'
        atomic_json(receipt,row)
        atomic_json(last_file,row)
        return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=(*ACTIONS,'status','evidence','coverage'))
    parser.add_argument('--terminal-path', default=DEFAULT_TERMINAL)
    parser.add_argument('--request-id')
    parser.add_argument('--owner')
    parser.add_argument('--search',default='')
    parser.add_argument('--page',type=int,default=1)
    args=parser.parse_args()
    root=Path.cwd().resolve()
    if args.action=='status':
        result=snapshot(root)
    elif args.action in ('evidence','coverage'):
        from trading_app.services.p2_owner_evidence import evidence
        result=evidence(root,args.search,args.page,coverage=args.action=='coverage')
    else:
        try:
            result=submit(root,args.action,Path(args.terminal_path),args.request_id,args.owner)
        except RuntimeError as exc:
            if not str(exc).startswith('P2_ALREADY_RUNNING'):
                raise
            result={'result':'ANOTHER_PANEL_ACTION_IN_PROGRESS'}

    print(json.dumps(result))


if __name__=='__main__':
    main()
