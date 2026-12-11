"""Opt-in, real demo acceptance on isolated PostgreSQL. No real channel impersonation in the product DB.

Use --clean-login with --base-terminal for browser verification with all execution disabled.
Use --run-demo only for separately authorized order-enabled acceptance.
Only the two stopped, flat, enrolled owner demo accounts can be used. The separate
test database, terminal folders and evidence are retained so failures can be audited.
"""
from contextlib import contextmanager, nullcontext
import hashlib
import argparse
import base64
from datetime import datetime, timezone
import json
import os
import socket
from pathlib import Path
import subprocess
import sys
import time
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'web'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE','config.settings')


def source_workers_idle(account_ids):
    """Fence only the source demo identities, never unrelated customer accounts."""
    from operations.models import AccountRuntimeControl,AccountLease
    from django.utils import timezone
    return not (AccountRuntimeControl.objects.filter(account_id__in=account_ids).exclude(desired='stopped').exists()
                or AccountLease.objects.filter(account_id__in=account_ids,expires_at__gt=timezone.now()).exists())


@contextmanager
def isolate_source_demo(account_id):
    """Hold the terminal/reporting exclusion before pausing a running source demo."""
    import django
    django.setup()
    from django.db import connection
    from operations.automation import set_automation
    from operations.models import AccountConfiguration, AccountRuntimeControl, ParkedTerminal

    config = AccountConfiguration.objects.select_related('account__owner','account__terminalpreparation__slot').get(
        account_id=account_id, state='APPROVED', account__environment='demo', account__owner__username='platformowner')
    account = config.account
    slot = account.terminalpreparation.slot
    if ParkedTerminal.objects.filter(pk=slot.pk).exists():
        raise RuntimeError('The demo slot is released. Restore it before testing.')
    # A separate session is essential: the normal stop path also tries this lock.
    # Pausing fleet history collection prevents another MT5 client attaching
    # while the test owns the terminal. Native signal dispatch stays independent.
    key = int.from_bytes(hashlib.sha256(('fleet-reports:'+str(slot.host_id)).encode()).digest()[:8], 'big', signed=True)
    guard = connection.copy(alias='demo_acceptance_guard')
    try:
        with guard.cursor() as cursor:
            until = time.monotonic()+45
            while True:
                cursor.execute('SELECT pg_try_advisory_lock(%s)', [key])
                if cursor.fetchone()[0]:break
                if time.monotonic() >= until:raise RuntimeError('Fleet is still collecting history.')
                time.sleep(0.5)
        restore = AccountRuntimeControl.objects.filter(account=account, desired='running').exists()
        try:
            if restore:
                set_automation(account.owner,account.pk,False)
            until=time.monotonic()+70
            while not source_workers_idle([account.pk]):
                if time.monotonic()>=until:raise RuntimeError('Demo lease is still active')
                time.sleep(1)
            yield
        finally:
            if restore:
                set_automation(account.owner,account.pk,True)
    finally:
        guard.close()


def isolated_gateway():
    if not os.environ.get('WEB_DB_NAME','').startswith('acceptance_demo_') or os.environ.get('WEB_DB_PORT')!='55438':
        raise RuntimeError('Isolated acceptance database required for test gateway')
    import django;django.setup()
    from django.conf import settings
    from operations.gateway_tls import directory,status
    import uvicorn
    folder=directory();status(folder)
    port=int(os.environ['SIGNALDESK_ACCEPTANCE_GATEWAY_PORT'])
    if not 1024<=port<=65535:raise RuntimeError('Invalid test gateway port')
    from worker_gateway.api import app, configure_private_server
    configure_private_server()
    uvicorn.run(app,host='127.0.0.1',port=port,
                ssl_certfile=str(folder/'server.pem'),ssl_keyfile=str(folder/'server-key.pem'),
                ssl_keyfile_password=settings.WORKER_ENCRYPTION_KEY,proxy_headers=False,access_log=False)


def bootstrap(use_existing=False,retry=None,setup_only=False, recovery_test=False, clean_base=None, execution=False,full_sequence=False,pending_sequence=False,pending_replacement=False,natural_pending=False,natural_side="SELL",gateway_outage_seconds=0,terminal_recovery=False,entry_stop_only=False,entry_stop_side="BUY",lost_responses=False,broker_read_outage_seconds=0,lost_pending_responses=False,acceptance_broker=None,partial_reduction=False,network_outage=False,source_demo=None,three_targets=False):
    from demo_gateway_recovery import validate_outage
    validate_outage(gateway_outage_seconds,setup_only)
    import django
    django.setup()
    import psycopg
    from psycopg import sql
    from operations.models import AccountConfiguration,AccountProcess,AccountRuntimeControl,AccountLease
    from django.utils import timezone as clock
    from operations.account_configuration import reconcile
    accounts=list(AccountConfiguration.objects.filter(state='APPROVED',account__environment='demo',
                 account__owner__username='platformowner').select_related('account__owner'))
    if source_demo is not None:
        if not entry_stop_only or retry or acceptance_broker:
            raise ValueError('A single source demo requires a fresh entry-stop pair test.')
        accounts = [cfg for cfg in accounts if cfg.account_id == source_demo]
        if len(accounts) != 1:
            raise ValueError('Expected exactly one approved owner demo with the selected ID.')
    elif len(accounts)!=2 or {c.account.broker for c in accounts}!={'Exness','IC Markets'}:
        raise RuntimeError('Expected one approved Exness and one approved IC Markets owner demo.')
    if acceptance_broker:
        if not (lost_pending_responses or partial_reduction or network_outage) or acceptance_broker not in ('Exness','IC Markets'):
            raise ValueError('Single broker scope requires a supported bounded acceptance scenario')
        accounts=[c for c in accounts if c.account.broker==acceptance_broker]
    if not source_workers_idle([c.account_id for c in accounts]):
        raise RuntimeError('Stop only the selected source demo workers before isolated acceptance.')
    items=[]
    for cfg in accounts:
        proof = {}
        if not clean_base:
            # A disabled source worker can still be releasing its process lock.
            # Only a fresh, successful, flat reconciliation permits sharing the demo terminal.
            for attempt in range(5):
                if not source_workers_idle([cfg.account_id]):
                    raise RuntimeError('Source demo worker resumed before acceptance')
                proof = reconcile(cfg.account.owner, cfg.account_id, cfg.pk, activate_terminal=three_targets).recovery_result
                if proof.get('status') == 'ACCOUNT_RECONCILED_START_SEPARATELY' or not three_targets:
                    break
                if attempt < 4:
                    time.sleep(2)
        if not clean_base and (proof.get('open_position_count')!=0 or proof.get('pending_order_count')!=0 or proof.get('orders_sent')!=0):
            raise RuntimeError(f'{cfg.account.broker}: fresh flat reconciliation required ({proof.get("failure_code", proof.get("status"))}).')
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
                         dbname='postgres',autocommit=True,connect_timeout=5) as db:
        if not retry:db.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(name)))
    env=dict(os.environ, WEB_DB_HOST='127.0.0.1',WEB_DB_PORT='55438',WEB_DB_NAME=name,
             WEB_DB_USER='platform_bootstrap',WEB_DB_PASSWORD=secret,WEB_ACCOUNT_RUNTIME_ROOT=str(work/'runtime'),
             WEB_WORKER_GATEWAY_ENABLED='1',WEB_LIVE_SIGNALS_ENABLED='1',WEB_NATIVE_GRANTS_ENABLED='1')
    env['WEB_LOCAL_MT5_NODE'] = 'clean-host' if clean_base and not execution else 'acceptance-node'
    # A separate loopback port prevents the fixture gateway from colliding with
    # or sending acceptance traffic into the running operational gateway.
    with socket.socket() as port_probe:
        port_probe.bind(('127.0.0.1',0))
        env['SIGNALDESK_ACCEPTANCE_GATEWAY_PORT']=str(port_probe.getsockname()[1])
    if clean_base and not execution:
        env.update(WEB_WORKER_GATEWAY_ENABLED='0',WEB_LIVE_SIGNALS_ENABLED='0',WEB_NATIVE_GRANTS_ENABLED='0')
    subprocess.run([sys.executable,str(ROOT/'web/manage.py'),'migrate','--noinput','--verbosity','0'],env=env,check=True)
    result=subprocess.run([sys.executable,__file__,'--isolated']+(['--three-targets'] if three_targets else [])+(['--setup-only'] if setup_only else [])+(['--gateway-outage-seconds',str(gateway_outage_seconds)] if gateway_outage_seconds else [])+(['--test-recovery'] if recovery_test else [])+(['--terminal-recovery'] if terminal_recovery else [])+(['--full-sequence'] if full_sequence else [])+(['--lost-responses'] if lost_responses else [])+(['--lost-pending-responses'] if lost_pending_responses else [])+(['--partial-reduction'] if partial_reduction else [])+(['--network-outage'] if network_outage else [])+(['--broker-read-outage-seconds',str(broker_read_outage_seconds)] if broker_read_outage_seconds else [])+(['--pending-sequence'] if pending_sequence else [])+(['--entry-stop-only','--entry-stop-side',entry_stop_side] if entry_stop_only else [])+(['--pending-replacement'] if pending_replacement else [])+(['--natural-pending','--natural-side',natural_side] if natural_pending else [])+(['--base-terminal',str(clean_base)] if clean_base else [])+(['--execution'] if execution else []),input=json.dumps(items),env=env,text=True)
    print('Acceptance evidence:',work,flush=True)
    if source_demo and three_targets:
        # The normal worker must recognize the isolated broker deals before it
        # reconciles. The importer verifies each closed trade and account identity.
        journals = list((work / 'runtime' / 'workspaces').glob('*/native.json'))
        if any(json.loads(journal.read_text())['attempts'] for journal in journals):
            from django.core.management import call_command
            call_command('product_demo_test_evidence', owner='platformowner', run=name)
    return result.returncode


def _browser_logins(items, base):
    """Read-only acceptance from two empty portable profiles in a disposable product database."""
    if not os.environ['WEB_DB_NAME'].startswith('acceptance_demo_') or os.environ['WEB_DB_PORT']!='55438':
        raise RuntimeError('Dedicated local acceptance database required')
    import django
    django.setup()
    from django.conf import settings
    from django.contrib.auth import get_user_model
    from billing.models import PackageVersion
    from tests.trial_fixtures import legacy_trial as grant_trial
    from operations import automation, provisioning
    from operations.fleet import register_host
    from operations.windows_secrets import unseal
    if any((settings.WORKER_GATEWAY_ENABLED,settings.NATIVE_GRANTS_ENABLED,settings.LIVE_SIGNALS_ENABLED)):
        raise RuntimeError('Clean login requires execution disabled.')
    users=get_user_model()
    owner=users.objects.create_superuser('clean-owner','owner@example.test')
    customer=users.objects.create_user('clean-customer','customer@example.test')
    package=PackageVersion.objects.create(name='Acceptance',mode='per_account',price='25')
    grant_trial(owner,customer,package)
    host=register_host('clean-host','mt5_readonly',3,2)
    host.heartbeat_at=datetime.now(timezone.utc)
    host.save(update_fields=['heartbeat_at'])
    base=provisioning.safe_path(base)
    if not base.is_relative_to(provisioning.safe_path(settings.MT5_INSTALL_ROOT)):
        raise RuntimeError('Base must be inside the configured installation folder.')
    template=provisioning.import_template(owner,host.pk,provisioning.SHARED_BASE,base)
    from shared_base_browser import website,register
    web_password=uuid4().hex
    for user in (owner,customer):user.set_password(web_password);user.save()
    result=[]
    with website() as url:
        for item in sorted(items,key=lambda row:row['broker']):
            actor=owner if not result else customer
            cred=unseal(base64.b64decode(item['ciphertext']),item['id'],item['host'],item['version'])
            proof=register(url,actor,web_password,item,cred,base)
            del cred
            from trading.models import TradingAccount
            account=TradingAccount.objects.get(owner=actor,broker=item['broker'])
            prepared=account.terminalpreparation
            if prepared.template_id!=template.pk or Path(prepared.slot.terminal_path)!=provisioning.account_path(host.pk,account.pk):
                raise RuntimeError('Account connected through the wrong installation.')
            status=account.brokerenrollment.code
            record=dict(broker=item['broker'],role='owner' if actor==owner else 'customer',terminal=prepared.slot.terminal_path,
                        status=status,capabilities=account.brokerenrollment.capabilities,orders_sent=0,**proof)
            result.append(record)
            path=Path(settings.ACCOUNT_RUNTIME_ROOT).parent/'clean-login.json'
            path.write_text(json.dumps(result,indent=2),encoding='utf8')
            print(item['broker'],status,flush=True)
            if status!='DEMO_LOGIN_VERIFIED':continue
            # Review exactly the existing per-broker policy in this isolated database.
            # No signal collection, runtime leases, controllers or order capability.
            from operations import account_configuration as config
            from operations.fleet_runtime import tick
            policy={key:item['manifest'][key] for key in automation.PRESET_FIELDS}
            preset=automation.install_broker_policy(owner,template.pk,json.dumps(policy))
            tick(host.pk)
            account.refresh_from_db()
            row=automation.verified_manifest(account,preset)
            checked=config.reconcile(owner,account.pk,row.pk,activate_terminal=True)
            record.update(readiness=checked.recovery_result.get('status',checked.code),
                          positions=checked.recovery_result.get('open_position_count'),
                          pending=checked.recovery_result.get('pending_order_count'),
                          activation='DENIED_ON_EXECUTION_DISABLED_HOST')
            path.write_text(json.dumps(result,indent=2),encoding='utf8')
            print(item['broker'],record['readiness'],flush=True)
    return int(not all(r.get('readiness')=='ACCOUNT_RECONCILED_START_SEPARATELY' for r in result))


def clean_login(items, base):
    import django
    django.setup()
    from django.conf import settings
    from operations.models import TerminalPreparation
    from operations.provisioning import account_path,safe_path
    if not os.environ['WEB_DB_NAME'].startswith('acceptance_demo_') or os.environ['WEB_DB_PORT']!='55438':
        raise RuntimeError('Refusing to touch terminals outside the disposable test')
    try:
        return _browser_logins(items,base)
    finally:
        for row in TerminalPreparation.objects.select_related('slot'):
            target=safe_path(account_path(row.slot.host_id,row.account_id))
            if target!=Path(row.slot.terminal_path) or not target.is_relative_to(safe_path(settings.PROVISIONING_ROOT)):
                raise RuntimeError('Test terminal path changed')
            env=dict(os.environ,SIGNALDESK_TEST_EXE=str(target))
            # Only the disposable account's exact executable may be closed. This test never arms a worker.
            command="""$ErrorActionPreference='Stop'; foreach($p in @(Get-Process -Name terminal64 -ErrorAction SilentlyContinue)){
                if($p.Path -eq $env:SIGNALDESK_TEST_EXE){$null=$p.CloseMainWindow();
                    if(-not $p.WaitForExit(4000)){ $p.Kill(); $p.WaitForExit(4000) | Out-Null }
                }}"""
            subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',command],
                           env=env,timeout=20,check=True,creationflags=subprocess.CREATE_NO_WINDOW)


def read_demo(manifest, *, inspect_exposure=False):
    from django.conf import settings
    from operations.account_supervisor import private_env
    child=subprocess.run([str(ROOT/'venv/Scripts/python.exe'),str(ROOT/'web/scripts/demo_acceptance_probe.py')],
        input=json.dumps(dict(manifest=manifest,identity=settings.ACCOUNT_FINGERPRINT_KEY,inspect_exposure=inspect_exposure)),
        capture_output=True,text=True,timeout=20,env=private_env(),creationflags=subprocess.CREATE_NO_WINDOW)
    if child.returncode:raise RuntimeError('Read-only acceptance probe failed; no broker readiness claimed.')
    return json.loads(child.stdout)


def exercise(items,setup_only=False, recovery_test=False,base=None,full_sequence=False,pending_sequence=False,pending_replacement=False,natural_pending=False,natural_side="SELL",gateway_outage_seconds=0,terminal_recovery=False,entry_stop_only=False,entry_stop_side="BUY",lost_responses=False,broker_read_outage_seconds=0,lost_pending_responses=False,partial_reduction=False,network_outage=False,three_targets=False):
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
    from operations.models import AccountConfiguration,BrokerAutomationPreset,AccountRuntimeControl,AccountProcess,AccountLease,RuntimeControlEvent
    from operations.models import LiveSignalDelivery,LiveSignalRoute,NativeGrantEvent
    from operations.windows_secrets import unseal
    from trading.services import create_draft_account
    from billing.models import PackageVersion
    from tests.trial_fixtures import legacy_trial as grant_trial
    runtime=Path(settings.ACCOUNT_RUNTIME_ROOT)
    runtime.mkdir(parents=True,exist_ok=True)
    users=get_user_model()
    root=users.objects.filter(username='pair_owner').first() or users.objects.create_superuser(username='pair_owner',email='owner@example.test',password=None)
    if three_targets:
        from operations.entry_control import group_size, set_group_size
        set_group_size(root, '3', str(group_size()))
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
    preflights={}
    from operations.account_supervisor import launch
    def test_launch(path,secret):
        if not (lost_responses or broker_read_outage_seconds or lost_pending_responses):return launch(path,secret,profile=runtime/(path.stem+'.prof'))
        from operations.account_supervisor import worker_command
        def command(action,config):
            args=worker_command(action,config)
            return [args[0],str(ROOT/'web/scripts/demo_response_fault_worker.py')]+(['--lose-replies'] if lost_responses else [])+(['--lose-pending-replies'] if lost_pending_responses else [])+args[3:]
        with patch('operations.account_supervisor.worker_command',side_effect=command):
            return launch(path,secret)
    supervisor=Supervisor(str(host.pk),runtime/'configs',launcher=test_launch)
    gateway=subprocess.Popen([sys.executable,__file__,'--isolated-gateway'],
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
    def disconnect(seconds):
        nonlocal gateway
        # Only this disposable gateway is interrupted. Preserve broker-side
        # stops, all terminals, and the unrelated operational customer worker.
        gateway.terminate();gateway.wait(timeout=10)
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            tick(host.pk);supervisor.step();time.sleep(.5)
        gateway=subprocess.Popen([sys.executable,__file__,'--isolated-gateway'],
            cwd=ROOT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),
            stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        restored=clock.now()
        def renewed():
            for a in accounts:
                try:state=json.loads((runtime/'workspaces'/str(a.pk)/'runtime.json').read_text())
                except (OSError,ValueError):return False
                from demo_gateway_recovery import ready_report
                now=clock.now()
                lease=AccountLease.objects.filter(pk=a.pk,expires_at__gt=now).first()
                if not lease or not ready_report(state,a.pk,restored,now,lease.epoch):return False
            return True
        # Process-alive alone is not proof. Require a new post-outage successful
        # iteration, authenticated lease, and later cleanup receipt processing.
        wait_for(renewed,120)
        record('gateway authenticated worker recovery',epochs={a.broker:AccountLease.objects.get(pk=a.pk).epoch for a in accounts})
    try:
        for i,item in enumerate(items):
            actor=root if i==0 else customer
            cred=unseal(base64.b64decode(item['ciphertext']),item['id'],item['host'],item['version'])
            src=item['manifest']
            # This disposable host runs the local agent. Account admission needs a
            # current heartbeat and an approved public enrollment template as well.
            host.heartbeat_at = clock.now()
            host.save(update_fields=['heartbeat_at'])
            if not base and i == 0 and item['broker'].casefold() != 'exness':
                provisioning.import_template(root,host.pk,provisioning.SHARED_BASE,src['binding']['terminal_path'])
            template=provisioning.import_template(root,host.pk,provisioning.SHARED_BASE if base else item['broker'],
                                                  base or src['binding']['terminal_path'])
            policy={k:src[k] for k in automation.PRESET_FIELDS}
            policy['origin']='https://localhost:'+os.environ['SIGNALDESK_ACCEPTANCE_GATEWAY_PORT']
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
            if base:
                from shared_base_browser import virgin_profile
                record('new terminal isolation',broker=account.broker,
                       **virgin_profile(actor,account.broker,account.server,base))
            verified=(dict(status='DEMO_LOGIN_VERIFIED') if enrollment.status(actor,account.pk)['code']=='DEMO_LOGIN_VERIFIED' else enrollment.connect_once(root,account.pk))
            record('fresh registration and login',broker=account.broker,result=verified['status'])
            if verified['status']!='DEMO_LOGIN_VERIFIED':raise RuntimeError(verified['status'])
            # Inspect exposure before a worker takes terminal ownership. Preserve the exact
            # existing numerical policy; a weekend quote cannot qualify as an order test.
            from operations import account_configuration as config
            tick(host.pk)
            account.refresh_from_db()
            row=automation.verified_manifest(account,preset)
            checked=config.reconcile(root,account.pk,row.pk,activate_terminal=True)
            if checked.code!='ACCOUNT_RECONCILED_START_SEPARATELY':raise RuntimeError(checked.code)
            proof=read_demo(row.manifest)
            preflights[account.pk]=proof
            record('read-only execution preflight',broker=account.broker,**proof)
            if proof.get('positions')!=0 or proof.get('pending')!=0:
                raise RuntimeError('Both acceptance accounts must be flat before the test.')
            # The separate fixture starts its own real gateway and supervisor and never connects Telegram.
            with patch('operations.automation.ensure_host',return_value=None):
                automation.set_automation(actor,account.pk,True)
        before={a.pk:set(json.loads((runtime/'workspaces'/str(a.pk)/'native.json').read_text())['attempts']) for a in accounts}
        counts_before=(NativeGrantEvent.objects.count(),LiveSignalDelivery.objects.count())
        def online():
            return AccountLease.objects.filter(expires_at__gt=clock.now()).count()==len(accounts)
        wait_for(online,60)
        record('account leases active',count=len(accounts))
        if recovery_test:
            def running(a):
                report=runtime/'workspaces'/str(a)/'runtime.json'
                return report.is_file() and json.loads(report.read_text())['state']=='RUNNING'
            wait_for(lambda:all(running(a.pk) for a in accounts),30)
            # Faults occur while flat and before any instruction is published, in both roles.
            for index,account in enumerate(accounts):
                first=account.pk;peer=accounts[1-index].pk
                original=supervisor.children[first]
                unaffected=supervisor.children[peer]
                epoch=AccountLease.objects.get(pk=first).epoch
                original.terminate()
                original.wait(timeout=10)
                wait_for(lambda:AccountLease.objects.filter(pk=first,epoch__gt=epoch,expires_at__gt=clock.now()).exists() and running(first),120)
                if supervisor.children[peer] is not unaffected or unaffected.poll() is not None:
                    raise RuntimeError('Peer worker was interrupted')
                record('interrupted worker recovered',broker=account.broker,new_epoch=AccountLease.objects.get(pk=first).epoch,
                       peer_worker_continued=True,trade_instructions=0)
            # Use the same service as the customer's Disable/Activate buttons, while its peer stays up.
            customer_account=accounts[1];peer=supervisor.children[accounts[0].pk]
            automation.set_automation(customer_account.owner,customer_account.pk,False)
            wait_for(lambda:customer_account.pk not in supervisor.children,30)
            with patch('operations.automation.ensure_host',return_value=None):
                automation.set_automation(customer_account.owner,customer_account.pk,True)
            wait_for(lambda:online() and running(customer_account.pk),60)
            if supervisor.children[accounts[0].pk] is not peer or peer.poll() is not None:
                raise RuntimeError('Customer stop/start interrupted the owner account')
            record('customer disable and activate passed',peer_worker_continued=True,trade_instructions=0)
        if terminal_recovery:
            if any(item['use_existing'] for item in items):
                raise RuntimeError('Terminal fault injection requires isolated fresh terminals')
            for index,account in enumerate(accounts):
                cfg=AccountConfiguration.objects.get(account=account,state='APPROVED')
                proof=read_demo(cfg.manifest)
                if proof['positions'] or proof['pending']:
                    raise RuntimeError('Terminal fault requires flat demo account')
                peer=supervisor.children[accounts[1-index].pk]
                epoch=AccountLease.objects.get(pk=account.pk).epoch
                lost_at=clock.now()
                close_fresh_terminal(account)
                def terminal_restored():
                    from demo_gateway_recovery import ready_report
                    lease=AccountLease.objects.filter(pk=account.pk,epoch__gt=epoch,expires_at__gt=clock.now()).first()
                    try:state=json.loads((runtime/'workspaces'/str(account.pk)/'runtime.json').read_text())
                    except (OSError,ValueError):return False
                    return bool(lease and ready_report(state,account.pk,lost_at,clock.now(),lease.epoch))
                wait_for(terminal_restored,210)
                if peer.poll() is not None or supervisor.children[accounts[1-index].pk] is not peer:
                    raise RuntimeError('Terminal loss interrupted peer worker')
                from demo_gateway_recovery import no_order_proof
                after={a.pk:set(json.loads((runtime/'workspaces'/str(a.pk)/'native.json').read_text())['attempts']) for a in accounts}
                proof=no_order_proof(before,after,counts_before,
                    (NativeGrantEvent.objects.count(),LiveSignalDelivery.objects.count()),
                    [read_demo(AccountConfiguration.objects.get(account=a,state='APPROVED').manifest) for a in accounts])
                record('terminal disconnect automatically recovered',broker=account.broker,
                    new_epoch=AccountLease.objects.get(pk=account.pk).epoch,peer_worker_continued=True,**proof)
        if gateway_outage_seconds:
            disconnect(gateway_outage_seconds)
            from demo_gateway_recovery import no_order_proof
            after={a.pk:set(json.loads((runtime/'workspaces'/str(a.pk)/'native.json').read_text())['attempts']) for a in accounts}
            proof=no_order_proof(before,after,counts_before,
                (NativeGrantEvent.objects.count(),LiveSignalDelivery.objects.count()),
                [read_demo(AccountConfiguration.objects.get(account=a,state='APPROVED').manifest) for a in accounts])
            record('extended gateway outage verified',seconds=gateway_outage_seconds,**proof)
        if broker_read_outage_seconds:
            # Deliberate native-bridge read loss, not a claim of network failure.
            from demo_gateway_recovery import ready_report, no_order_proof
            for index,account in enumerate(accounts):
                paths=list((runtime/'configs').glob('*.json'))
                paths=[p for p in paths if json.loads(p.read_text()).get('binding',{}).get('account_id')==str(account.pk)]
                if len(paths)!=1:raise RuntimeError('Exact acceptance config required')
                fault=paths[0].with_suffix('.read-outage.json')
                peer=supervisor.children[accounts[1-index].pk]
                until=time.time()+broker_read_outage_seconds
                fault.write_text(json.dumps({'until':until}),encoding='utf8')
                record('native broker read outage started',broker=account.broker,seconds=broker_read_outage_seconds)
                while time.time()<until:pump()
                restored=clock.now()
                def recovered():
                    try:report=json.loads((runtime/'workspaces'/str(account.pk)/'runtime.json').read_text())
                    except (OSError,ValueError):return False
                    lease=AccountLease.objects.filter(pk=account.pk).first()
                    return bool(lease and ready_report(report,account.pk,restored,clock.now(),lease.epoch))
                wait_for(recovered,180)
                if supervisor.children[accounts[1-index].pk] is not peer or peer.poll() is not None:
                    raise RuntimeError('Peer worker interrupted by broker read outage')
                after={a.pk:set(json.loads((runtime/'workspaces'/str(a.pk)/'native.json').read_text())['attempts']) for a in accounts}
                proof=no_order_proof(before,after,counts_before,
                    (NativeGrantEvent.objects.count(),LiveSignalDelivery.objects.count()),
                    [read_demo(AccountConfiguration.objects.get(account=a,state='APPROVED').manifest) for a in accounts])
                record('native broker read outage recovered',broker=account.broker,peer_worker_continued=True,**proof)
        if setup_only:
            record('setup verified without publishing an order instruction')
            return 0
        # Registration/worker startup may take minutes. Re-read each identity
        # rather than deciding order admission from the old setup quote.
        for account in accounts:
            manifest=AccountConfiguration.objects.get(account=account,state='APPROVED').manifest
            end=time.monotonic()+10
            while True:
                preflights[account.pk]=read_demo(manifest)
                if preflights[account.pk]['status']!='STALE_QUOTE' or time.monotonic()>=end:break
                pump()
        if any(p['status']!='FRESH_DEMO_QUOTE' for p in preflights.values()):
            record('order sequence blocked',reason='Fresh executable quotes required on both brokers',orders_sent=0)
            return 2
        stream=LiveSignalRoute.objects.get(account=accounts[0],enabled=True).stream
        publisher=uuid4()
        if three_targets:
            import ssl
            from urllib.request import Request, urlopen
            from operations.gateway_tls import directory
            from worker_gateway.models import Worker
            from worker_gateway.security import issue_key, signature
            fixture_publisher = Worker.objects.create(id=publisher, label='Isolated demo latency test')
            fixture_publisher.streams.add(stream)
            key, secret = issue_key(fixture_publisher, ['signals.publish'])
            route = f'/v1/streams/{stream.pk}/receipts/'
            endpoint = 'https://localhost:' + os.environ['SIGNALDESK_ACCEPTANCE_GATEWAY_PORT'] + route
            tls = ssl.create_default_context(cafile=str(directory()/'ca.pem'))
        def send(mid,text,reply=None):
            at=clock.now().isoformat()
            payload=dict(event_key=str(uuid4()),message_id=mid,kind='new',reply_to=reply,
                 reply_to_chat_id=None,text=text,published_at=at,observed_at=at,edited_at=None,capture_mode='LIVE_CAPTURE')
            if three_targets:
                body = json.dumps(payload).encode()
                stamp, nonce = str(int(time.time())), uuid4().hex
                headers = {'Content-Type':'application/json', 'X-Worker-Key':str(key.pk),
                           'X-Worker-Timestamp':stamp, 'X-Worker-Nonce':nonce,
                           'X-Worker-Signature':signature(secret,key.pk,'POST',route,stamp,nonce,body)}
                with urlopen(Request(endpoint, data=body, headers=headers), context=tls, timeout=4) as response:
                    ack = json.load(response)
            else:
                ack=ingest(stream.pk,publisher,payload)
            wait_for(lambda:LiveSignalDelivery.objects.filter(receipt__event_key=payload['event_key'],state='done').count()==len(accounts),30)
            decisions=list(LiveSignalDelivery.objects.filter(receipt__event_key=payload['event_key']).values('account__broker','state','outcome','decision'))
            record('test instruction',message=mid,text=text,captured_at=at,deliveries=ack['deliveries'],decisions=decisions)
            return decisions
        def current_attempts(account):
            attempts=json.loads((runtime/'workspaces'/str(account.pk)/'native.json').read_text())['attempts']
            return [v for k,v in attempts.items() if k not in before[account.pk]]
        mid=int(time.time())
        expected={a.pk:2 for a in accounts}
        terminal_states={'CLOSED'}
        if partial_reduction:
            from demo_partial_acceptance import exercise as partial_test
            expected=partial_test(accounts=accounts,send=send,attempts=current_attempts,record=record,
                wait_for=wait_for,supervisor=supervisor,mid=mid,
                snapshot=lambda a:read_demo(AccountConfiguration.objects.get(account=a,state='APPROVED').manifest,inspect_exposure=True))
        elif lost_pending_responses or network_outage:
            from demo_pending_reply_acceptance import exercise as pending_reply
            outage=None
            try:
                if network_outage:
                    from demo_network_outage import NetworkOutage
                    if len(accounts)!=1:raise ValueError('One broker per actual network test')
                    outage=NetworkOutage(accounts[0],AccountConfiguration.objects.get(account=accounts[0],state='APPROVED').manifest,pump,record)
                    outage.prepare()
                expected=pending_reply(accounts=accounts,send=send,attempts=current_attempts,record=record,
                    wait_for=wait_for,supervisor=supervisor,mid=mid,network=outage,
                    snapshot=lambda a:read_demo(AccountConfiguration.objects.get(account=a,state='APPROVED').manifest,inspect_exposure=True))
            finally:
                if outage is not None:outage.close()
            terminal_states={'CANCELED'}
        elif three_targets:
            from demo_pending_acceptance import exercise_three_targets
            expected = exercise_three_targets(accounts=accounts, send=send, attempts=current_attempts,
                record=record, wait_for=wait_for, mid=mid, snapshot=lambda a:read_demo(
                    AccountConfiguration.objects.get(account=a,state='APPROVED').manifest,inspect_exposure=True))
        elif entry_stop_only:
            from demo_pending_acceptance import exercise_entry_stop
            expected=exercise_entry_stop(accounts=accounts,send=send,attempts=current_attempts,record=record,
                pump=pump,wait_for=wait_for,mid=mid,side=entry_stop_side,
                snapshot=lambda a:read_demo(AccountConfiguration.objects.get(account=a,state='APPROVED').manifest,inspect_exposure=True))
        elif pending_sequence or pending_replacement or natural_pending:
            from demo_pending_acceptance import exercise_pending
            from demo_pending_replacement_acceptance import exercise_replacement
            from demo_natural_pending_acceptance import exercise_natural
            runner=exercise_natural if natural_pending else exercise_replacement if pending_replacement else exercise_pending
            expected=runner(accounts=accounts,send=send,attempts=current_attempts,record=record,
                wait_for=wait_for,mid=mid,**(dict(pump=pump,disconnect=disconnect,side=natural_side) if natural_pending else {} if pending_replacement else dict(pump=pump,supervisor=supervisor)),
                snapshot=lambda a:read_demo(AccountConfiguration.objects.get(account=a,state='APPROVED').manifest,
                                           inspect_exposure=True))
            terminal_states={'CLOSED','CANCELED','EXPIRED'}
        else:
            send(mid,'OPEN NEW GOLD SELLS\nTRIPLE LOTSIZE JUST DO IT')
        if full_sequence:
            from decimal import Decimal
            if any(len(current_attempts(a))!=2 or any(v['status']!='FILLED' for v in current_attempts(a)) for a in accounts):
                raise RuntimeError('Both initial pairs must fill before overlap acceptance.')
            entry=Decimal(current_attempts(accounts[0])[0]['request']['price']).quantize(Decimal('.01'))
            decisions=send(mid+1,'OPEN EXTRA GOLD SELLS',mid)
            for account in accounts:
                decision=next(d['decision'] for d in decisions if d['account__broker']==account.broker)
                if decision['outcome'] not in ('PROVISIONAL_OPEN_PAIR','P2_GROUP_MARGIN_LIMIT'):
                    raise RuntimeError('Unexpected EXTRA outcome: '+decision['outcome'])
                expected[account.pk]=6 if decision['outcome']=='PROVISIONAL_OPEN_PAIR' else 4
            record('overlap admission',expected_closed_allocations={a.broker:expected[a.pk] for a in accounts})
            send(mid+2,f'NEW TRADE IDEA\nSELL GOLD @ {entry}\nTP1: {entry-5}\nTP2: {entry-10}\nSL: {entry+20}\nTrade accordingly and only trade with money you can afford to LOSE',mid+1)
            send(mid+3,f'Move TP2 to {entry-12}',mid+2)
            send(mid+4,f'Move SL to {entry+19}',mid+2)
            send(mid+5,'Close this here',mid+999999)
            send(mid+6,'Close TP1 here and move SL to entry',mid+2)
            send(mid+7,'Close TP2 here',mid+2)
            send(mid+8,'Close this here',mid)
            send(mid+9,'OPEN NEW GOLD BUYS')
            send(mid+10,'Close this here',mid+9)
        elif lost_responses:
            from decimal import Decimal
            entry=Decimal(current_attempts(accounts[0])[0]['request']['price']).quantize(Decimal('.01'))
            send(mid+1,f'Move SL to {entry+19}',mid)
            send(mid+2,f'Move TP2 to {entry-11}',mid)
            send(mid+3,'Close TP1 here',mid)
            send(mid+4,'Close TP2 here',mid)
        elif not (pending_sequence or pending_replacement or natural_pending or entry_stop_only or lost_pending_responses or partial_reduction or network_outage):
            # Only isolated acceptance state is touched. Existing positions must
            # remain manageable without a proof authorizing the next entry.
            if not os.environ.get('WEB_DB_NAME','').startswith('acceptance_demo_'):
                raise RuntimeError('Entry-proof recovery test requires isolated acceptance database.')
            for account in accounts:
                proof=runtime/'workspaces'/str(account.pk)/'proof.json'
                if proof.resolve()!=proof.absolute():raise RuntimeError('Redirected test proof refused.')
                proof.replace(proof.with_name('entry-proof-before-management.json'))
            record('entry validation proof withheld',orders_sent=0,scope='isolated acceptance workspaces')
            send(mid+1,'Close TP1 here and move SL to entry',mid)
            send(mid+2,'Close TP2 here',mid)
        # A delivery acknowledgement records interpretation, not a broker close.
        # Leave workers running for accepted retries through the original deadline.
        def both_closed():
            for a in accounts:
                recent=current_attempts(a)
                if len(recent)!=expected[a.pk] or any(v['status'] not in terminal_states for v in recent):return False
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
            if len(results['broker'][account.broker])!=expected[account.pk] or any(r['state'] not in terminal_states for r in results['broker'][account.broker]):
                raise RuntimeError('At least one broker did not confirm all admitted test trades closed.')
        if lost_pending_responses:
            faults=[json.loads(p.read_text()) for p in (runtime/'configs').glob('*.reply-loss.json')]
            from demo_pending_reply_acceptance import verify_reply_loss
            verify_reply_loss(faults,len(accounts))
            record('lost pending replies verified',brokers=len(accounts),placements_per_broker=4,cancel_reply_hidden_per_broker=1)
        if lost_responses:
            faults=[json.loads(p.read_text()) for p in (runtime/'configs').glob('*.reply-loss.json')]
            coverage={kind:sum(kind in f and f[kind].get('retcode')==10009 for f in faults)
                      for kind in ('entry','protection','close')}
            record('lost-response coverage',brokers=len(accounts),confirmed_native_calls_hidden=coverage)
            # Full overlap may reject EXTRA under unchanged margin policy. The
            # small standalone pair is the required all-action coverage test.
            if not full_sequence and (len(faults)!=len(accounts) or any(n!=len(accounts) for n in coverage.values())):
                raise RuntimeError('Lost-response test did not exercise every requested action on both brokers')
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
            # New test terminals may be closed only after broker evidence proves flat.
            # Never shut a terminal with residual/unknown exposure just to tidy a test.
            if base:
                for account in accounts:
                    from operations.models import AccountConfiguration
                    cfg=AccountConfiguration.objects.filter(account=account,state='APPROVED').first()
                    if not cfg:continue
                    try:proof=read_demo(cfg.manifest)
                    except Exception:
                        record('terminal retained',broker=account.broker,reason='Flatness could not be verified')
                        continue
                    record('final broker exposure',broker=account.broker,**proof)
                    if proof.get('positions')==0 and proof.get('pending')==0:
                        close_fresh_terminal(account)
    return 0


def close_fresh_terminal(account):
    from django.conf import settings
    from operations.provisioning import account_path,safe_path
    slot=account.terminalpreparation.slot
    target=safe_path(account_path(slot.host_id,account.pk))
    if target!=Path(slot.terminal_path) or not target.is_relative_to(safe_path(settings.PROVISIONING_ROOT)):
        raise RuntimeError('Acceptance terminal path mismatch')
    command="""$ErrorActionPreference='Stop'; foreach($p in @(Get-Process -Name terminal64 -ErrorAction SilentlyContinue)){
      if($p.Path -eq $env:SIGNALDESK_TEST_EXE){$null=$p.CloseMainWindow();
        if(-not $p.WaitForExit(4000)){ $p.Kill(); $p.WaitForExit(4000) | Out-Null }}}"""
    subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',command],
        env=dict(os.environ,SIGNALDESK_TEST_EXE=str(target)),timeout=20,check=True,creationflags=subprocess.CREATE_NO_WINDOW)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--run-demo',action='store_true')
    group.add_argument('--clean-login',action='store_true')
    parser.add_argument('--base-terminal',type=Path)
    parser.add_argument('--execution',action='store_true',help=argparse.SUPPRESS)
    group.add_argument('--isolated',action='store_true')
    group.add_argument('--isolated-gateway',action='store_true',help=argparse.SUPPRESS)
    parser.add_argument('--existing-terminals',action='store_true')
    parser.add_argument('--retry-run')
    parser.add_argument('--setup-only',action='store_true',help='Register, connect and verify two workers without publishing a signal.')
    parser.add_argument('--terminal-recovery',action='store_true',help='Flat isolated demo-terminal disconnect and automatic reconnect; cannot use existing terminals.')
    parser.add_argument('--test-recovery',action='store_true',help='While flat, interrupt each isolated worker and verify its peer continues before any order sequence.')
    parser.add_argument('--broker-read-outage-seconds',type=int,choices=(0,180),default=0,help='Withhold native account reads for 180 seconds per isolated demo worker; not a network outage.')
    parser.add_argument('--network-outage',action='store_true',help='UAC-approved 240-second per-terminal firewall outage with pending-order recovery.')
    parser.add_argument('--partial-reduction',action='store_true',help='One demo pair, manual 0.01 reduction, worker recovery, targeted closes and consecutive pair.')
    parser.add_argument('--acceptance-broker',choices=('Exness','IC Markets'),help='Select one enrolled owner demo broker for a supported bounded scenario.')
    parser.add_argument('--lost-pending-responses',action='store_true',help='Two consecutive pending pairs per demo broker with placement/cancel replies withheld and worker restart.')
    parser.add_argument('--lost-responses',action='store_true',help='Isolated demo only: withhold first entry, amendment and close replies after native execution.')
    parser.add_argument('--full-sequence',action='store_true',help='Opt-in OPEN/EXTRA/details/SL/TP/wrong-target/close/consecutive-entry demo sequence.')
    parser.add_argument('--entry-stop-only',action='store_true',help='One bounded market pair per broker to verify TP1 close, entry SL and TP2 close.')
    parser.add_argument('--entry-stop-side',choices=('BUY','SELL'),default='BUY')
    from uuid import UUID
    parser.add_argument('--source-demo',type=UUID,help='Exact approved owner demo for a single-account entry-stop test.')
    parser.add_argument('--pending-sequence',action='store_true',help='Pending placement, wrong-target cancellation, worker recovery, cancellation and bounded break-even acceptance.')
    parser.add_argument('--pending-replacement',action='store_true',help='Replace and cancel resting pending pairs on both demo brokers; no planned market entry.')
    parser.add_argument('--natural-pending',action='store_true',help='One natural pending pair, bounded entry-stop observation and isolated gateway disconnect; sends demo orders.')
    parser.add_argument('--natural-side',choices=('BUY','SELL'),default='SELL',help='Side of the one bounded natural pending test pair.')
    parser.add_argument('--gateway-outage-seconds',type=int,choices=(0,90,180),default=0,help='Flat --setup-only isolated gateway outage; no signal orders.')
    parser.add_argument('--three-targets', action='store_true', help='Exercise one three-target BUY on the selected demo in the isolated database.')
    options=parser.parse_args()
    if options.three_targets and not (options.entry_stop_only and (options.source_demo or options.isolated)):
        parser.error('--three-targets requires a single-demo entry-stop test')
    if options.source_demo and not (options.run_demo and options.entry_stop_only):
        parser.error('--source-demo requires --run-demo and --entry-stop-only')
    from demo_gateway_recovery import validate_outage
    try:validate_outage(options.gateway_outage_seconds,options.setup_only)
    except ValueError as error:parser.error(str(error))
    if (options.pending_sequence or options.pending_replacement or options.natural_pending) and (options.full_sequence or options.test_recovery or options.setup_only or options.clean_login or sum((options.pending_sequence,options.pending_replacement,options.natural_pending))>1):
        parser.error('Pending sequence is a separate order-enabled acceptance scenario.')
    if options.entry_stop_only and any((options.pending_sequence,options.pending_replacement,options.natural_pending,options.full_sequence,options.test_recovery,options.setup_only,options.clean_login)):
        parser.error('Entry-stop acceptance is a separate bounded order sequence.')
    if options.lost_pending_responses and any((options.full_sequence,options.test_recovery,options.setup_only,options.clean_login,options.lost_responses,options.pending_sequence,options.pending_replacement,options.natural_pending,options.entry_stop_only,options.terminal_recovery,options.broker_read_outage_seconds)):
        parser.error('Pending reply loss is a separate bounded scenario.')
    if options.terminal_recovery and (options.existing_terminals or options.clean_login):
        parser.error('Terminal disconnect test requires isolated fresh demo terminals.')
    if options.lost_responses and any((options.setup_only,options.pending_sequence,options.pending_replacement,options.natural_pending,options.entry_stop_only,options.clean_login)):
        parser.error('Lost-response test requires its standalone pair or --full-sequence.')
    if options.network_outage and (any((options.full_sequence,options.test_recovery,options.setup_only,options.clean_login,options.lost_responses,options.lost_pending_responses,options.pending_sequence,options.pending_replacement,options.natural_pending,options.entry_stop_only,options.terminal_recovery,options.broker_read_outage_seconds,options.gateway_outage_seconds,options.partial_reduction)) or (options.run_demo and not options.acceptance_broker)):
        parser.error('Network outage requires a separate single-broker acceptance run.')
    if options.partial_reduction and (any((options.full_sequence,options.test_recovery,options.setup_only,options.clean_login,options.lost_responses,options.lost_pending_responses,options.pending_sequence,options.pending_replacement,options.natural_pending,options.entry_stop_only,options.terminal_recovery,options.broker_read_outage_seconds,options.gateway_outage_seconds)) or (options.run_demo and not options.acceptance_broker)):
        parser.error('Partial reduction requires a separate single-broker acceptance run.')
    if options.acceptance_broker and (not options.run_demo or not (options.lost_pending_responses or options.partial_reduction or options.network_outage) or options.retry_run):
        parser.error('Broker selection requires a fresh supported --run-demo scenario.')
    if options.isolated_gateway:
        isolated_gateway();raise SystemExit(0)
    if options.clean_login:
        if not options.base_terminal or options.retry_run or options.existing_terminals:
            parser.error('Use --clean-login with --base-terminal and fresh account folders.')
        raise SystemExit(bootstrap(clean_base=options.base_terminal))
    if options.base_terminal and (options.existing_terminals or options.retry_run):
        parser.error('Fresh-base acceptance cannot reuse an existing account installation.')
    if options.execution and not options.isolated:parser.error('Internal option')
    if options.isolated and options.base_terminal and not options.execution:
        raise SystemExit(clean_login(json.load(sys.stdin),options.base_terminal))
    guard = isolate_source_demo(options.source_demo) if options.run_demo and options.three_targets else nullcontext()
    with guard:
        raise SystemExit(bootstrap(options.existing_terminals,options.retry_run,options.setup_only,options.test_recovery,
                                  clean_base=options.base_terminal,execution=True,full_sequence=options.full_sequence,pending_sequence=options.pending_sequence,pending_replacement=options.pending_replacement,natural_pending=options.natural_pending,natural_side=options.natural_side,gateway_outage_seconds=options.gateway_outage_seconds,terminal_recovery=options.terminal_recovery,entry_stop_only=options.entry_stop_only,entry_stop_side=options.entry_stop_side,lost_responses=options.lost_responses,broker_read_outage_seconds=options.broker_read_outage_seconds,lost_pending_responses=options.lost_pending_responses,acceptance_broker=options.acceptance_broker,partial_reduction=options.partial_reduction,network_outage=options.network_outage,source_demo=options.source_demo,three_targets=options.three_targets) if options.run_demo else
                         exercise(json.load(sys.stdin),options.setup_only,options.test_recovery,base=options.base_terminal,full_sequence=options.full_sequence,pending_sequence=options.pending_sequence,pending_replacement=options.pending_replacement,natural_pending=options.natural_pending,natural_side=options.natural_side,gateway_outage_seconds=options.gateway_outage_seconds,terminal_recovery=options.terminal_recovery,entry_stop_only=options.entry_stop_only,entry_stop_side=options.entry_stop_side,lost_responses=options.lost_responses,broker_read_outage_seconds=options.broker_read_outage_seconds,lost_pending_responses=options.lost_pending_responses,partial_reduction=options.partial_reduction,network_outage=options.network_outage,three_targets=options.three_targets))
