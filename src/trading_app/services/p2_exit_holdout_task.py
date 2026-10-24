"""Install/manage the current user's Windows task for read-only ML collection."""
import argparse
from contextlib import redirect_stdout, redirect_stderr
from datetime import datetime, UTC, timedelta
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

from trading_app.p2 import exit_holdout as holdout
from trading_app.p2.storage.journal import WriterLock
from trading_app.services import p2_exit_holdout_auto as auto

NS='http://schemas.microsoft.com/windows/2004/02/mit/task'
ET.register_namespace('',NS)


def task_name(root):
    token=hashlib.sha256(str(Path(root).resolve()).casefold().encode()).hexdigest()[:12]
    return 'TradeAI-ML-Holdout-'+token


def action(root,terminal):
    python=Path(root).resolve()/'venv/Scripts/pythonw.exe'
    return dict(executable=str(python),arguments=subprocess.list2cmdline([
        '-m','trading_app.services.p2_exit_holdout_task','work','--terminal-path',str(terminal)]),
        working_directory=str(Path(root).resolve()))


def task_xml(root,terminal,sid,*,now=None):
    now=now or datetime.now(UTC);a=action(root,terminal)
    t=ET.Element('{'+NS+'}Task',version='1.2')
    def node(parent,name,value=None):
        e=ET.SubElement(parent,'{'+NS+'}'+name)
        if value is not None:e.text=str(value)
        return e
    info=node(t,'RegistrationInfo');node(info,'Description','TradeAI read-only ML holdout collection; no trading or AI service.')
    triggers=node(t,'Triggers');timer=node(triggers,'TimeTrigger');repeat=node(timer,'Repetition')
    node(repeat,'Interval','PT15M');node(repeat,'StopAtDurationEnd','false')
    node(timer,'StartBoundary',(now+timedelta(minutes=1)).isoformat(timespec='seconds'));node(timer,'Enabled','true')
    login=node(triggers,'LogonTrigger');node(login,'Enabled','true');node(login,'UserId',sid)
    principal=node(node(t,'Principals'),'Principal');principal.set('id','Owner')
    node(principal,'UserId',sid);node(principal,'LogonType','InteractiveToken');node(principal,'RunLevel','LeastPrivilege')
    settings=node(t,'Settings')
    # No stored Windows password, administrator token, wake request or parallel
    # collectors. If Windows misses a run, checkpointed collection catches up.
    for k,v in [('MultipleInstancesPolicy','IgnoreNew'),('DisallowStartIfOnBatteries','false'),
                ('StopIfGoingOnBatteries','false'),('StartWhenAvailable','true'),('AllowStartOnDemand','true'),
                ('Enabled','true'),('Hidden','true'),('WakeToRun','false'),('ExecutionTimeLimit','PT35M')]:node(settings,k,v)
    actions=node(t,'Actions');actions.set('Context','Owner');exe=node(actions,'Exec')
    node(exe,'Command',a['executable']);node(exe,'Arguments',a['arguments']);node(exe,'WorkingDirectory',a['working_directory'])
    return ET.tostring(t,encoding='unicode')


def powershell(script,**values):
    if os.name!='nt':raise ValueError('P2_HOLDOUT_TASK_WINDOWS_REQUIRED')
    env=dict(os.environ,**{'P2_TASK_'+k.upper():str(v) for k,v in values.items()})
    r=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',
        "$ErrorActionPreference='Stop'; "+script],env=env,capture_output=True,text=True,
        timeout=60,creationflags=subprocess.CREATE_NO_WINDOW)
    if r.returncode:
        # Native diagnostics stay local; do not leak Windows identity/path data.
        raise ValueError('P2_HOLDOUT_TASK_WINDOWS_COMMAND_FAILED: '+r.stderr.strip())
    return r.stdout.strip()


def inspect_task(root):
    raw=powershell("$t=Get-ScheduledTask | Where-Object { $_.TaskName -eq $env:P2_TASK_NAME -and $_.TaskPath -eq '\\' }; "
        "if (!$t) { @{exists=$false} | ConvertTo-Json -Compress; exit }; "
        "$i=Get-ScheduledTaskInfo -TaskName $env:P2_TASK_NAME; "
        "@{exists=$true;state=[string]$t.State;executable=$t.Actions[0].Execute;arguments=$t.Actions[0].Arguments;"
        "working_directory=$t.Actions[0].WorkingDirectory;action_count=@($t.Actions).Count;"
        "last_result=$i.LastTaskResult;last_run=$i.LastRunTime.ToUniversalTime().ToString('o');"
        "next_run=$i.NextRunTime.ToUniversalTime().ToString('o')} | ConvertTo-Json -Compress",name=task_name(root))
    return json.loads(raw)


def verify_owned(root,terminal,state):
    # Never overwrite, disable or remove a task with an unexpected action, even
    # if somebody gives it our deterministic project-specific name.
    if state.get('exists') and (state.get('action_count')!=1 or any(
            state.get(k)!=v for k,v in action(root,terminal).items())):
        raise ValueError('P2_HOLDOUT_TASK_ACTION_MISMATCH')


def control(root,terminal,command):
    state=inspect_task(root);verify_owned(root,terminal,state);name=task_name(root)
    if command=='install':
        if not Path(action(root,terminal)['executable']).is_file():raise ValueError('P2_HOLDOUT_TASK_PYTHON_MISSING')
        sid=powershell('[System.Security.Principal.WindowsIdentity]::GetCurrent().User.Value')
        target=holdout.workspace(root)/'windows_task.xml'
        target.parent.mkdir(parents=True,exist_ok=True);target.write_text(task_xml(root,terminal,sid),encoding='utf-8')
        powershell("Register-ScheduledTask -TaskName $env:P2_TASK_NAME -Xml (Get-Content -LiteralPath $env:P2_TASK_XML -Raw) -Force | Out-Null",name=name,xml=target)
        actual=inspect_task(root);verify_owned(root,terminal,actual)
        if not actual.get('exists'):raise ValueError('P2_HOLDOUT_TASK_INSTALL_NOT_VERIFIED')
        auto.configure(root,True,windows_task=name)
    elif command=='status':return dict(task_name=name,windows=state,collector=auto.status(root))
    elif command=='work':raise ValueError('P2_HOLDOUT_TASK_INVALID_CONTROL')
    else:
        if not state.get('exists'):raise ValueError('P2_HOLDOUT_TASK_NOT_INSTALLED')
        scripts={
            'run':"Start-ScheduledTask -TaskName $env:P2_TASK_NAME",
            'disable':"Disable-ScheduledTask -TaskName $env:P2_TASK_NAME | Out-Null",
            'enable':"Enable-ScheduledTask -TaskName $env:P2_TASK_NAME | Out-Null",
            'remove':"Unregister-ScheduledTask -TaskName $env:P2_TASK_NAME -Confirm:$false"}
        powershell(scripts[command],name=name)
        if command in ('disable','enable','remove'):auto.configure(root,command=='enable',windows_task=name if command!='remove' else '')
    return dict(task_name=name,windows=inspect_task(root),collector=auto.status(root))


def work(root,terminal):
    w=holdout.workspace(root);w.mkdir(parents=True,exist_ok=True)
    try:
        with WriterLock(w/'windows_worker.lock'):
            # Keep only latest and previous console logs. Full collector failures
            # and page checkpoints already have their own durable diagnostics.
            log=w/'windows_task.log'
            if log.exists():log.replace(w/'windows_task.previous.log')
            with log.open('w',encoding='utf-8',buffering=1) as stream,redirect_stdout(stream),redirect_stderr(stream):
                result=auto.tick(root,terminal);print(json.dumps(result,indent=2))
                if result['state'] in ('FINISHED','DISABLED'):control(root,terminal,'disable')
                return 2 if result['state']=='BLOCKED' else 0
    except RuntimeError as error:
        if auto.safe_code(error)=='P2_ALREADY_RUNNING':return 0
        raise


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=('install','status','run','disable','enable','remove','work'))
    p.add_argument('--terminal-path',default=r'C:\Program Files\MetaTrader 5\terminal64.exe')
    a=p.parse_args(argv);root=Path.cwd()
    try:
        if a.command=='work':return work(root,a.terminal_path)
        print(json.dumps(control(root,a.terminal_path,a.command),indent=2));return 0
    except Exception as error:
        from trading_app.p2.storage.diagnostics import record_error
        record_error(root/'data/p2/logs','holdout_windows_task',error)
        print(auto.safe_code(error));return 2


if __name__=='__main__':raise SystemExit(main())
