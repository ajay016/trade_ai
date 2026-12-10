"""Main-PC controls for the isolated Phase 3 LAN acceptance database."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PRIVATE = HERE/'private'
sys.path[:0] = [str(ROOT/'src'), str(ROOT/'web')]

# The database guard runs inside the central service, before any ORM operation.
CENTRAL = """
import json,sys
from django.conf import settings
from django.contrib.auth import get_user_model
from operations.host_setup import save_host
from operations.models import WorkerHost
from operations.remote_hosts import invite
from worker_gateway.models import HostConnection
if settings.DATABASES['default']['NAME'] != 'tradehum_phase1_local':
    raise RuntimeError('Phase 3 requires the isolated lab database')
action, machine, build = json.load(sys.stdin)
names = {'lan-main': 'LAN main PC', 'lan-pc2': 'LAN second PC'}
users = get_user_model()
if action == 'prepare':
    from django.db import transaction
    with transaction.atomic():
        owner = users.objects.filter(username='phase3-lab-owner').first()
        if owner is None:
            owner = users.objects.create_superuser('phase3-lab-owner','phase3-lab-owner@example.invalid',password=None)
        if not owner.is_active or not owner.is_superuser or owner.has_usable_password():
            raise RuntimeError('Unexpected lab operator identity')
        for name,label in names.items():
            if not WorkerHost.objects.filter(name=name).exists():
                save_host(owner,name,label,1,1)
elif action == 'invite':
    host = WorkerHost.objects.get(name=machine)
    if HostConnection.objects.filter(host=host,worker__active=True).exists():
        raise RuntimeError('Machine already enrolled; do not replace the active identity')
    print(invite(users.objects.get(username='phase3-lab-owner'),host.pk))
elif action == 'pin':
    from django.db import transaction
    from operations.automation import install_broker_policy
    from operations.models import BrokerAutomationPreset
    from operations.remote_hosts import pin_template
    owner = users.objects.get(username='phase3-lab-owner')
    host = WorkerHost.objects.get(name=machine)
    sha, size = build
    reviewed = BrokerAutomationPreset.objects.filter(template__host__name__startswith='phase2-demo-',
                 template__broker='ic markets',template__sha256=sha,template__size=size)
    source = next((p for p in reviewed if p.policy['settings']['expected_server']=='ICMarketsSC-Demo'
                   and set(p.policy['providers'])=={'-1009876501234'}), None)
    if source is None:
        raise RuntimeError('Reviewed isolated IC Markets demo preset missing for this exact executable')
    with transaction.atomic():
        template = pin_template(owner,host,'ic markets',sha,size)
        install_broker_policy(owner,template.pk,json.dumps({**source.policy,'origin':settings.REMOTE_WORKER_ORIGIN}))
    print(machine, 'demo executable and isolated signal source configured')
elif action == 'status':
    for h in WorkerHost.objects.filter(name__in=names).order_by('name'):
        print(h.name, 'slots:', h.capacity, 'enrolled:',HostConnection.objects.filter(host=h,worker__active=True).exists(),
              'last heartbeat (UTC):',h.heartbeat_at or 'none')
"""


def central(action, machine=None, build=None):
    result = subprocess.run(['docker','compose','-f','deploy/compose.yaml','exec','-T','web','python',
                             'web/manage.py','shell','--no-imports','-c',CENTRAL],cwd=ROOT,
                            input=json.dumps([action,machine,build]),text=True,capture_output=True,timeout=30)
    if result.returncode:
        raise SystemExit(result.stderr.strip().splitlines()[-1] if result.stderr.strip() else 'Central command failed')
    return result.stdout.strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['prepare','invite-pc2','status','start-main','pin-main','pin-pc2'])
    parser.add_argument('--terminal', type=Path)
    args = parser.parse_args()
    if args.action in ('prepare','status'):
        print(central(args.action))
        return
    if args.action == 'invite-pc2':
        print(central('invite','lan-pc2'))
        return
    if args.action in ('pin-main','pin-pc2'):
        with published_kit() as kit:
            build = [kit.read('terminal.sha256').decode(),kit.getinfo('broker/terminal64.exe').file_size]
        print(central('pin','lan-main' if args.action=='pin-main' else 'lan-pc2',build))
        return
    from operations.remote_agent import Agent, enroll, save_state
    from operations.windows_secrets import crypt
    state = PRIVATE/'main-host.dpapi'
    pid_file = PRIVATE/'main.pid'
    if pid_file.exists():
        # Confirm the recorded process is still our lab agent before deciding to skip startup.
        pid = int(pid_file.read_text())
        command = f"(Get-CimInstance Win32_Process -Filter 'ProcessId={pid}').CommandLine"
        proc = subprocess.run(['powershell.exe','-NoProfile','-Command',command],capture_output=True,text=True)
        if str(state).casefold() in proc.stdout.casefold() and 'operations.remote_agent serve' in proc.stdout:
            print('Main lab agent is already running')
            return
        if proc.returncode:
            raise SystemExit('Could not inspect the previous main agent process')
    if not state.exists():
        if not args.terminal or not args.terminal.is_file():
            parser.error('Provide the reviewed demo --terminal for initial main PC enrollment.')
        from ipaddress import IPv4Address
        ip = IPv4Address((PRIVATE/'lan.env').read_text(encoding='ascii').strip().removeprefix('TRADEHUM_LAN_IP='))
        origin = f'https://{ip}:18444'
        with published_kit() as kit:
            expected = kit.read('terminal.sha256').decode()
        from operations.provisioning_files import verify_launch_file
        verify_launch_file(args.terminal,expected)
        data = enroll(origin,central('invite','lan-main'),str(PRIVATE/'gateway-ca.pem'))
        data['template'] = str(args.terminal.resolve())
        save_state(state,data)
    agent = Agent(json.loads(crypt(state.read_bytes(),'tradehum-host-v1',decrypt=True)),state)
    agent.cycle()
    env = os.environ.copy()
    env['PYTHONPATH'] = os.pathsep.join((str(ROOT/'src'),str(ROOT/'web')))
    with (PRIVATE/'main-agent.log').open('ab') as log:
        proc = subprocess.Popen([sys.executable,'-m','operations.remote_agent','serve','--state',str(state)],
                                cwd=ROOT,env=env,stdout=log,stderr=log,stdin=subprocess.DEVNULL,
                                creationflags=subprocess.CREATE_NO_WINDOW)
    pid_file.write_text(str(proc.pid))
    print('Main lab worker started')


def published_kit():
    import re
    folder = PRIVATE/'releases'
    digest = (folder/'current.sha256').read_text(encoding='ascii').strip()
    if not re.fullmatch('[0-9a-f]{64}', digest):
        raise ValueError('Invalid worker release digest')
    return ZipFile(folder/(digest+'.zip'))


if __name__ == '__main__':
    main()
