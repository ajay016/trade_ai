"""One bounded automatic collection tick; never starts trading or evaluates ML."""
import argparse
import json
import os
from pathlib import Path
import subprocess

from trading_app.p2 import exit_holdout as holdout, prospective_market as market
from trading_app.p2.storage.journal import WriterLock, atomic_json
from trading_app.services.p2_demo_shadow import safe_code


def terminal_running(terminal):
    """Match the actual executable path, not a different logged-in MT5 instance."""
    if os.name!='nt':raise ValueError('P2_HOLDOUT_AUTO_WINDOWS_REQUIRED')
    env=dict(os.environ,P2_HOLDOUT_TERMINAL=str(Path(terminal).resolve()))
    # The terminal path is data in the environment, never interpolated shell code.
    script="@(Get-Process -Name terminal64 -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq $env:P2_HOLDOUT_TERMINAL }).Count -gt 0"
    result=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',script],
        env=env,capture_output=True,text=True,timeout=15,creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode or result.stdout.strip() not in ('True','False'):
        raise ValueError('P2_HOLDOUT_AUTO_PROCESS_CHECK_FAILED')
    return result.stdout.strip()=='True'


def config(root):
    p=holdout.workspace(root)/'automation.json'
    return json.loads(p.read_bytes()) if p.exists() else dict(enabled=False,automation_id=None)


def configure(root,enabled,automation_id=None,*,windows_task=None):
    # This flag controls research only. It is not a trading approval or risk setting.
    with WriterLock(holdout.workspace(root)/'automation_config.lock'):
        value=config(root)
        value.update(enabled=enabled)
        if automation_id is not None:value['automation_id']=automation_id
        if windows_task is not None:
            value.update(automation_id=None,scheduler='WINDOWS_TASK_SCHEDULER',windows_task=windows_task)
        atomic_json(holdout.workspace(root)/'automation.json',value)
    return value


def status(root):
    p=holdout.workspace(root)/'automation_status.json'
    return dict(config=config(root),last_tick=json.loads(p.read_bytes()) if p.exists() else None)


def tick(root,terminal):
    from trading_app.services import p2_exit_holdout as collector
    w=holdout.workspace(root)
    try:
        with WriterLock(w/'automation_tick.lock'):
            def finish(state,**details):
                result=dict(state=state,checked_at=market.clock().isoformat(),orders_sent=0,
                    training_fits=0,evaluation_started_by_command=False,controller_changed=False,**details)
                atomic_json(w/'automation_status.json',result)
                return result
            if not config(root)['enabled']:return finish('DISABLED')
            try:
                current=holdout.inspect(root)
                state=current['collection']['state']
                # Terminal/budget completion is determined before checking MT5.
                # No new model fits, evaluation, or window extension is scheduled.
                if current['evaluation_started'] or state in ('WINDOW_QUERIED','BUDGET_REACHED'):
                    configure(root,False)
                    return finish('FINISHED',collection=current['collection'],reason=state)
                if not terminal_running(terminal):return finish('WAITING_FOR_MT5')
                result=collector.download(root,terminal,24,require_running=True)
                return finish(result['operations']['state'],collection=result['collection'])
            except Exception as error:
                code=safe_code(error)
                if code=='P2_ALREADY_RUNNING':return finish('COLLECTOR_BUSY')
                return finish('BLOCKED',error=code)
    except RuntimeError as error:
        if safe_code(error)!='P2_ALREADY_RUNNING':raise
        # Do not overwrite the currently running tick's status or steal its lock.
        return dict(state='AUTO_TICK_BUSY',orders_sent=0,controller_changed=False)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=('tick','status','enable','disable'))
    parser.add_argument('--terminal-path',default=r'C:\Program Files\MetaTrader 5\terminal64.exe')
    parser.add_argument('--automation-id')
    args=parser.parse_args(argv);root=Path.cwd()
    if args.command=='tick':result=tick(root,args.terminal_path)
    elif args.command=='status':result=status(root)
    else:result=configure(root,args.command=='enable',args.automation_id)
    print(json.dumps(result,indent=2))
    return 2 if result.get('state')=='BLOCKED' else 0


if __name__=='__main__':raise SystemExit(main())
