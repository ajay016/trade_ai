"""Opt-in, real demo acceptance on isolated PostgreSQL. No real channel impersonation in the product DB.

Run from the repository root with web/.venv/Scripts/python.exe and --run-demo.
Only the two stopped, flat, enrolled owner demo accounts can be used. The separate
test database, terminal folders and evidence are retained so failures can be audited.
"""
import argparse
import base64
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'web'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE','config.settings')


def bootstrap(use_existing=False,retry=None,setup_only=False, recovery_test=False):
    import django
    django.setup()
    import psycopg
    from psycopg import sql
    from operations.models import AccountConfiguration,AccountProcess,AccountRuntimeControl,AccountLease
    from django.utils import timezone as clock
    from operations.account_configuration import reconcile
    accounts=list(AccountConfiguration.objects.filter(state='APPROVED',account__environment='demo',
                 account__owner__username='platformowner').select_related('account__owner'))
    if len(accounts)!=2 or {c.account.broker for c in accounts}!={'Exness','IC Markets'}:
        raise RuntimeError('Expected one approved Exness and one approved IC Markets owner demo.')
    if AccountRuntimeControl.objects.exclude(desired='stopped').exists() or AccountLease.objects.filter(expires_at__gt=clock.now()).exists():
        raise RuntimeError('Stop the product workers before isolated acceptance.')
    items=[]
    for cfg in accounts:
        proof=reconcile(cfg.account.owner,cfg.account_id,cfg.pk).recovery_result
        if proof.get('open_position_count')!=0 or proof.get('pending_order_count')!=0 or proof.get('orders_sent')!=0:
            raise RuntimeError(f'{cfg.account.broker}: fresh flat reconciliation required.')
        enrollment=cfg.account.brokerenrollment
        items.append(dict(use_existing=use_existing,broker=cfg.account.broker,server=cfg.account.server,id=str(cfg.account_id),
                          host=str(enrollment.host_id),version=str(enrollment.version),
                          ciphertext=base64.b64encode(bytes(enrollment.protected_secret)).decode(),
                          manifest=cfg.manifest))
    name='acceptance_demo_'+datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')+'_'+uuid4().hex[:6]
    work=ROOT/'data/product_platform/acceptance'/name
    if retry:
        import re
        if not re.fullmatch(r'acceptance_demo_\d{8}_\d{6}_[a-f0-9]{6}',retry):raise ValueError('Invalid acceptance run')
        name=retry;work=ROOT/'data/product_platform/acceptance'/name
    work.mkdir(parents=True,exist_ok=bool(retry))
    secret=(ROOT/'data/product_platform/bootstrap-password').read_text().strip()
    with psycopg.connect(host='127.0.0.1',port=55438,user='platform_bootstrap',password=secret,
                         dbname='postgres',autocommit=True) as db:
        if not retry:db.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(name)))
    env=dict(os.environ, WEB_DB_HOST='127.0.0.1',WEB_DB_PORT='55438',WEB_DB_NAME=name,
             WEB_DB_USER='platform_bootstrap',WEB_DB_PASSWORD=secret,WEB_ACCOUNT_RUNTIME_ROOT=str(work/'runtime'),
             WEB_WORKER_GATEWAY_ENABLED='1',WEB_LIVE_SIGNALS_ENABLED='1',WEB_NATIVE_GRANTS_ENABLED='1')
    subprocess.run([sys.executable,str(ROOT/'web/manage.py'),'migrate','--noinput','--verbosity','0'],env=env,check=True)
    result=subprocess.run([sys.executable,__file__,'--isolated']+(['--setup-only'] if setup_only else [])+(['--test-recovery'] if recovery_test else []),input=json.dumps(items),env=env,text=True)
    print('Acceptance evidence:',work,flush=True)
    return result.returncode


def exercise(items,setup_only=False, recovery_test=False):
    if not os.environ['WEB_DB_NAME'].startswith('acceptance_demo_') or os.environ['WEB_DB_PORT']!='55438':
        raise RuntimeError('Dedicated local acceptance database required')
    import django
    django.setup()
    from django.conf import settings
    from django.contrib.auth import get_user_model
    from django.utils import timezone as clock
    from unittest.mock import patch
    from operations import automation,provisioning,enrollment
    from operations.account_supervisor import Supervisor
    from operations.fleet import register_host
    from operations.fleet_runtime import tick
    from operations.live_signals import ingest
    from operations.models import BrokerAutomationPreset,AccountRuntimeControl,AccountProcess,AccountLease,RuntimeControlEvent
    from operations.models import LiveSignalDelivery,LiveSignalRoute,NativeGrantEvent
    from operations.windows_secrets import unseal
    from trading.services import create_draft_account
    from billing.models import PackageVersion
    from billing.services import grant_trial
    runtime=Path(settings.ACCOUNT_RUNTIME_ROOT)
    runtime.mkdir(parents=True,exist_ok=True)
    users=get_user_model()
    root=users.objects.filter(username='pair_owner').first() or users.objects.create_superuser(username='pair_owner',email='owner@example.test',password=None)
    customer=users.objects.filter(username='pair_customer').first() or users.objects.create_user(username='pair_customer',email='customer@example.test')
    package,_=PackageVersion.objects.get_or_create(name='Demo acceptance',defaults={'mode':'per_account','price':'25'})
    if not hasattr(customer,'subscription'):grant_trial(root,customer,package)
    host=register_host('acceptance-node','mt5_readonly',2,2)
    results={'source':'isolated synthetic messages on verified demo accounts','broker':{},'steps':[]}
    def record(stage, **value):
        results['steps'].append({'stage':stage,**value})
        (runtime.parent/('recovery-test.json' if recovery_test else 'setup-only.json' if setup_only else 'result.json')).write_text(json.dumps(results,indent=2),encoding='utf8')
        print(stage,value,flush=True)
    accounts=[]
    from operations.account_supervisor import launch
    supervisor=Supervisor(str(host.pk),runtime/'configs',launcher=lambda path,secret:launch(path,secret,profile=runtime/(path.stem+'.prof')))
    gateway=subprocess.Popen([sys.executable,str(ROOT/'web/manage.py'),'product_gateway_tls','serve'],
            cwd=ROOT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    next_tick=0
    def pump():
        nonlocal next_tick
        if gateway.poll() is not None: raise RuntimeError('Isolated HTTPS gateway did not start.')
        if time.monotonic()>=next_tick:
            tick(host.pk);next_tick=time.monotonic()+10
        supervisor.step()
        time.sleep(.5)
    def wait_for(fn, seconds):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            pump()
            if fn():return
        raise RuntimeError('Acceptance stage timed out.')
    try:
        for i,item in enumerate(items):
            actor=root if i==0 else customer
            cred=unseal(base64.b64decode(item['ciphertext']),item['id'],item['host'],item['version'])
            src=item['manifest']
            template=provisioning.import_template(root,host.pk,item['broker'],src['binding']['terminal_path'])
            policy={k:src[k] for k in automation.PRESET_FIELDS}
            # The isolated fixture stream cannot be confused with a production Telegram chat.
            policy['providers']={'-1000000000999':next(iter(policy['providers'].values()))}
            preset,_=BrokerAutomationPreset.objects.update_or_create(template=template,server=item['server'].casefold(),defaults={'actor':root,'policy':policy})
            from trading.models import TradingAccount
            account=TradingAccount.objects.filter(owner=actor,broker=item['broker']).first()
            if not account:account,_=create_draft_account(actor,dict(label=item['broker']+' test',broker=item['broker'],
                server=item['server'],environment='demo',request_id=str(uuid4()),login=cred['login']))
            accounts.append(account)
            if item['use_existing']:
                from operations.fleet import register_slot
                from operations.models import AccountWorker
                slot=register_slot(host,'test-'+str(i),src['binding']['terminal_path'],account.broker,account.server,account.enrollment_fingerprint)
                AccountWorker.objects.filter(pk=account.pk).update(slot=slot)
                provisioning.adopt_existing(root,account.pk,template.pk)
            automation.ensure_provisioned(account,preset)
            if not enrollment.status(actor,account.pk)['credentials_saved']:
                enrollment.enroll(actor,account.pk,cred['login'],cred['password'])
            del cred
            verified=(dict(status='DEMO_LOGIN_VERIFIED') if enrollment.status(actor,account.pk)['code']=='DEMO_LOGIN_VERIFIED' else enrollment.connect_once(root,account.pk))
            record('fresh registration and login',broker=account.broker,result=verified['status'])
            if verified['status']!='DEMO_LOGIN_VERIFIED':raise RuntimeError(verified['status'])
            # The separate fixture starts its own real gateway and supervisor and never connects Telegram.
            with patch('operations.automation.ensure_host',return_value=None):
                automation.set_automation(actor,account.pk,True)
        before={a.pk:set(json.loads((runtime/'workspaces'/str(a.pk)/'native.json').read_text())['attempts']) for a in accounts}
        def online():
            return AccountLease.objects.filter(expires_at__gt=clock.now()).count()==2
        wait_for(online,60)
        record('two account leases active')
        if recovery_test:
            if not setup_only:raise ValueError('Fault injection requires the order-free setup test.')
            first,peer=(a.pk for a in accounts)
            def running(a):
                report=runtime/'workspaces'/str(a)/'runtime.json'
                return report.is_file() and json.loads(report.read_text())['state']=='RUNNING'
            wait_for(lambda:all(running(a.pk) for a in accounts),30)
            original=supervisor.children[first]
            unaffected=supervisor.children[peer]
            epoch=AccountLease.objects.get(pk=first).epoch
            # Terminate only our own isolated test child by its Popen handle.
            original.terminate()
            original.wait(timeout=10)
            wait_for(lambda:AccountLease.objects.filter(pk=first,epoch__gt=epoch,expires_at__gt=clock.now()).exists() and running(first),120)
            if supervisor.children[peer] is not unaffected or unaffected.poll() is not None:
                raise RuntimeError('Peer worker was interrupted')
            record('interrupted worker recovered',broker=accounts[0].broker,new_epoch=AccountLease.objects.get(pk=first).epoch,
                   peer_worker_continued=True,trade_instructions=0)
        if setup_only:
            record('setup verified without publishing an order instruction')
            return 0
        stream=LiveSignalRoute.objects.get(account=accounts[0],enabled=True).stream
        publisher=uuid4()
        def send(mid,text,reply=None):
            at=clock.now().isoformat()
            payload=dict(event_key=str(uuid4()),message_id=mid,kind='new',reply_to=reply,
                 reply_to_chat_id=None,text=text,published_at=at,observed_at=at,edited_at=None,capture_mode='LIVE_CAPTURE')
            ack=ingest(stream.pk,publisher,payload)
            wait_for(lambda:LiveSignalDelivery.objects.filter(receipt__event_key=payload['event_key'],state='done').count()==2,30)
            record('test instruction',message=mid,text=text,deliveries=ack['deliveries'])
        mid=int(time.time())
        send(mid,'OPEN NEW GOLD SELLS\nTRIPLE LOTSIZE JUST DO IT')
        send(mid+1,'Close TP1 here and move SL to entry',mid)
        send(mid+2,'Close TP2 here',mid)
        # A delivery acknowledgement records interpretation, not a broker close.
        # Leave workers running for accepted retries through the original deadline.
        def both_closed():
            for a in accounts:
                attempts=json.loads((runtime/'workspaces'/str(a.pk)/'native.json').read_text())['attempts']
                recent=[v for k,v in attempts.items() if k not in before[a.pk]]
                if len(recent)!=2 or any(v['status']!='CLOSED' for v in recent):return False
            return True
        end=time.monotonic()+15
        while not both_closed() and time.monotonic()<end:pump()
        for account in accounts:
            automation.set_automation(account.owner,account.pk,False)
        wait_for(lambda:not supervisor.children,30)
        from operations.account_configuration import reconcile
        from operations.models import AccountConfiguration
        for account in accounts:
            cfg=AccountConfiguration.objects.get(account=account,state='APPROVED')
            checked=reconcile(root,account.pk,cfg.pk).recovery_result
            folder=runtime/'workspaces'/str(account.pk)
            native=json.loads((folder/'native.json').read_text(encoding='utf8'))
            result=[{'state':a['status'],'allocation':a['request']['allocation'],'lots':a['request']['volume']}
                    for key,a in native['attempts'].items() if key not in before[account.pk]]
            results['broker'][account.broker]=result
            record('broker evidence',broker=account.broker,attempts=result,recovery=checked,
                   grants=NativeGrantEvent.objects.filter(account=account).count())
        for account in accounts:
            if len(results['broker'][account.broker])!=2 or any(r['state']!='CLOSED' for r in results['broker'][account.broker]):
                raise RuntimeError('At least one broker did not confirm both test trades closed.')
    finally:
        from operations.runtime_controls import control
        for account in accounts:
            control(root,account.pk,'stop',uuid4(),'End bounded demo test',source='cli')
        try:
            wait_for(lambda:not supervisor.children,30)
        finally:
            supervisor.fence_owned()
            gateway.terminate()
            gateway.wait(timeout=10)
    return 0


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--run-demo',action='store_true')
    group.add_argument('--isolated',action='store_true')
    parser.add_argument('--existing-terminals',action='store_true')
    parser.add_argument('--retry-run')
    parser.add_argument('--setup-only',action='store_true',help='Register, connect and verify two workers without publishing a signal.')
    parser.add_argument('--test-recovery',action='store_true',help='In setup-only mode, interrupt one isolated worker and verify its peer continues.')
    options=parser.parse_args()
    if options.test_recovery and not options.setup_only:parser.error('--test-recovery requires --setup-only')
    raise SystemExit(bootstrap(options.existing_terminals,options.retry_run,options.setup_only,options.test_recovery) if options.run_demo else exercise(json.load(sys.stdin),options.setup_only,options.test_recovery))
