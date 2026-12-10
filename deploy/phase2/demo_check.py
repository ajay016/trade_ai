"""Check an idle owner's Exness demo on an isolated Linux control plane and Windows terminal."""
from datetime import datetime,timezone
from pathlib import Path
from threading import Event,Thread
from uuid import UUID,uuid4
import hashlib
import json
import os
import subprocess
import sys
import time

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path[:0]=[str(ROOT/'web'),str(ROOT/'src')]
from operations.remote_agent import Agent,ROOT as WORKER_ROOT,TERMINALS,enroll,save_state

def central(action,name,**fields):
    source=(HERE/'demo_linux.py').read_text()
    command=['docker','compose','-f','deploy/compose.yaml','-f','deploy/compose.worker.yaml','exec','-T',
             'web','python','web/manage.py','shell','--no-imports','-c',source]
    result=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,timeout=225,
                          input=json.dumps(dict(action=action,name=name,**fields)))
    if result.returncode:
        raise RuntimeError('Linux '+action+' failed: '+result.stderr.splitlines()[-1][:250])
    return json.loads(result.stdout)


def run():
    os.environ.setdefault('DJANGO_SETTINGS_MODULE','config.settings')
    import django
    django.setup()
    from trading.models import TradingAccount
    from operations.models import AccountConfiguration,AccountLease
    from operations.windows_secrets import unseal
    from operations.automation import PRESET_FIELDS
    from django.utils import timezone as clock
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--source',choices=('Exness demo','IC Markets demo'),default='Exness demo')
    parser.add_argument('--reuse',help='Use a retired acceptance fixture in the isolated database')
    parser.add_argument('--exercise-orders',action='store_true',help='Send a fresh two-leg demo instruction and close the group')
    parser.add_argument('--cold-restart',action='store_true',help='Restart only this flat demo process tree and terminal')
    args=parser.parse_args()
    source=args.source
    account=TradingAccount.objects.get(label=source,owner__is_superuser=True,environment='demo',
        accountruntimecontrol__desired='stopped')
    if AccountLease.objects.filter(pk=account.pk,expires_at__gt=clock.now()).exists():
        raise RuntimeError('Source demo worker is busy')
    enrollment=account.brokerenrollment
    path=Path(account.terminalpreparation.slot.terminal_path)
    with path.open('rb') as stream:
        digest=hashlib.file_digest(stream,'sha256').hexdigest()
    manifest=AccountConfiguration.objects.filter(account=account,state='APPROVED').latest('pk').manifest
    policy={k:manifest[k] for k in PRESET_FIELDS}
    policy['origin']='https://localhost:18443'
    policy['providers']={'-1009876501234':next(iter(policy['providers'].values()))}
    creds=unseal(bytes(enrollment.protected_secret),account.pk,enrollment.host_id,enrollment.version)
    name=args.reuse or 'phase2-demo-'+uuid4().hex[:10]
    invitation=central('reuse' if args.reuse else 'new',name)['invitation']
    proc=None
    safe_to_retire=True
    state=WORKER_ROOT/(name+'.dpapi')
    try:
        data=enroll(policy['origin'],invitation,str(HERE/'private'/'ca.pem'))
        data['template']=str(path)
        save_state(state,data)
        row=central('bind',name,broker=account.broker,server=account.server,sha256=digest,size=path.stat().st_size,
                    policy=policy,**creds)
        print('Isolated demo registered',row['account'],flush=True)
        env={k:v for k,v in os.environ.items() if k.upper() in {'SYSTEMROOT','WINDIR','PATH','TEMP','TMP',
                       'USERPROFILE','APPDATA','LOCALAPPDATA','PROGRAMDATA'}}
        env.update(PYTHONPATH=os.pathsep.join((str(ROOT/'web'),str(ROOT/'src'))),PYTHONUTF8='1')
        def start_agent():
            return subprocess.Popen([str(ROOT/'venv/Scripts/python.exe'),'-m','operations.remote_agent','serve',
                        '--state',str(state)],cwd=ROOT,env=env,creationflags=subprocess.CREATE_NO_WINDOW)
        proc=start_agent()
        previous=None
        for _ in range(34):
            status=central('status',name)
            if status['code']!=previous:
                print('Linux verification:',status['code'],flush=True)
                previous=status['code']
            if previous=='DEMO_LOGIN_VERIFIED': break
            if previous not in ('DEMO_LOGIN_CHECKING','CREDENTIALS_ENROLLED'): break
            time.sleep(3)
        if previous!='DEMO_LOGIN_VERIFIED':
            raise RuntimeError('Broker login acceptance stopped: '+str(previous))
        if status['snapshot']!={'positions':0,'pending':0}:
            raise RuntimeError('Exclusive flat broker account required')
        if status['capabilities'].get('broker_trading_allowed') is False:
            raise RuntimeError('Broker trading permission is disabled')
        print('Verified flat demo; requesting normal activation',flush=True)
        central('activate',name)
        for _ in range(12):
            if central('status',name)['lease']:
                print('PASS: remote native demo worker holds a central lease',flush=True)
                break
            time.sleep(2)
        else:
            raise RuntimeError('Native worker lease not confirmed')
        if args.cold_restart:
            state_before=central('status',name)
            if state_before['snapshot']!={'positions':0,'pending':0} or not state_before['epoch']:
                raise RuntimeError('Cold restart requires a flat, leased demo')
            # Only the PID returned by this fixture's Popen and its descendants.
            if proc.poll() is None:
                subprocess.run(['taskkill','/PID',str(proc.pid),'/T','/F'],capture_output=True,check=True)
                proc.wait(timeout=12)
            from operations.provisioning_files import close_terminal_window
            from reporting.mt5_source import running_terminal
            path=TERMINALS/UUID(row['account']).hex/'terminal64.exe'
            if running_terminal(path):
                close_terminal_window(path)
            proc=start_agent()
            for _ in range(38):
                recovered=central('status',name)
                if recovered['epoch'] and recovered['epoch']>state_before['epoch']:
                    print('PASS: cold worker and terminal recovered; lease epoch',recovered['epoch'],flush=True)
                    break
                time.sleep(2)
            else:
                raise RuntimeError('Cold worker lease recovery not confirmed')
        if args.exercise_orders:
            from trading_app.p2.demo.account_authorization_client import GrantClient
            pub=central('publisher',name)
            os.environ['PRODUCT_WORKER_CA_FILE']=data['ca']
            client=GrantClient(data['origin'],pub['key'],pub['secret'],1)
            msg=int(time.time())
            endpoint=f"/v1/streams/{pub['stream']}/receipts/"
            def send(text,i,reply=None):
                at=datetime.now(timezone.utc).isoformat()
                return client.post(endpoint,dict(event_key=str(uuid4()),message_id=i,kind='new',reply_to=reply,
                    reply_to_chat_id=-1009876501234 if reply else None,text=text,
                    published_at=at,observed_at=at,edited_at=None,capture_mode='LIVE_CAPTURE'))
            def decision(i):
                for _ in range(8):
                    d=central('delivery',name,message=i)
                    if d['state']=='done':
                        return d
                    time.sleep(1)
                return d
            def broker(tickets):
                req=dict(account=row['account'],login=creds['login'],server=account.server,tickets=tickets)
                r=subprocess.run([str(ROOT/'venv/Scripts/python.exe'),str(HERE/'demo_broker_evidence.py')],
                    env=env,input=json.dumps(req),capture_output=True,text=True,timeout=15)
                if r.returncode:
                    raise RuntimeError('Unable to confirm demo broker evidence')
                return json.loads(r.stdout)
            before=broker([])
            if before['positions'] or before['pending']:
                raise RuntimeError('Demo broker is not flat')
            safe_to_retire=False
            try:
                send('OPEN GOLD BUYS',msg)
                d=decision(msg)
                print('Panel result:',d,flush=True)
                tickets=[l['order'] for l in d.get('decision',{}).get('legs',[]) if l['state']=='FILLED' and l['order']]
                evidence=broker(tickets)
                print('Broker evidence:',evidence,flush=True)
                if (len(set(tickets))!=2 or {v['order'] for v in evidence['fills']}!=set(tickets)
                        or set(d.get('tickets_rendered',[]))!=set(tickets) or d.get('page_status')!=200):
                    raise RuntimeError('Two broker fills and matching panel tickets were not established')
            finally:
                send('CLOSE NOW',msg+1,reply=msg)
                print('Close result:',decision(msg+1),flush=True)
                final=broker([])
                safe_to_retire=final['positions']==0 and final['pending']==0
                print('Final broker exposure:',final,flush=True)
    finally:
        if not safe_to_retire:
            raise RuntimeError('Demo exposure unconfirmed; isolated worker retained for management: '+name)
        central('retire',name)
        if proc:
            proc.terminate()
            proc.wait(timeout=12)
        state.unlink(missing_ok=True)
        if 'row' in locals():
            from operations.provisioning_files import close_terminal_window
            from reporting.mt5_source import running_terminal
            terminal=TERMINALS/UUID(row['account']).hex/'terminal64.exe'
            if running_terminal(terminal):
                close_terminal_window(terminal)

if __name__=='__main__':
    run()
