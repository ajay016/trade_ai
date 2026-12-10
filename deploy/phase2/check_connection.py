"""Exercise Windows → Linux TLS, DPAPI, host isolation, rotation and revocation."""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'web')]
from operations.remote_agent import Agent, enroll, save_state
from operations.windows_secrets import crypt

def central(code):
    guard="from django.conf import settings; assert settings.DATABASES['default']['NAME']=='tradehum_phase1_local'; "
    command=['docker','compose','-f','deploy/compose.yaml','-f','deploy/compose.worker.yaml','exec','-T',
             'web','python','web/manage.py','shell','--no-imports','-c',guard+code]
    result=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,timeout=20)
    if result.returncode:
        raise RuntimeError('Isolated control plane command failed: '+result.stderr.splitlines()[-1][:250])
    return result.stdout.strip()

def main():
    alias='phase2-check-'+uuid4().hex[:10]
    prefix=("from django.contrib.auth import get_user_model; from operations.host_setup import save_host; "
            "from operations.remote_hosts import invite,revoke; from operations.models import WorkerHost; "
            "from worker_gateway.models import HostConnection; ")
    central(prefix+f"owner=get_user_model().objects.create_superuser('{alias}','{alias}@example.invalid'); save_host(owner,'{alias}','Acceptance machine',1,1)")
    prefix+=f"owner=get_user_model().objects.get(username='{alias}'); host=WorkerHost.objects.get(name='{alias}'); "
    origin='https://localhost:18443'
    ca=str(HERE/'private'/'ca.pem')
    def invitation():
        return central(prefix+'print(invite(owner,host.pk))')
    try:
        first=invitation()
        data=enroll(origin,first,ca)
        with TemporaryDirectory() as directory:
            file=Path(directory)/'host.dpapi'
            save_state(file,data)
            assert data['secret'].encode() not in file.read_bytes()
            agent=Agent(json.loads(crypt(file.read_bytes(),'tradehum-host-v1',decrypt=True)))
            assert agent.post('list')=={'accounts':[]}
            assert central(prefix+'print(host.heartbeat_at is not None)')=='True'
            print('PASS verified TLS, Windows DPAPI reload and Linux database heartbeat')
            try: enroll(origin,first,ca)
            except ValueError: pass
            else: raise AssertionError('Invitation reused')
            replacement=Agent(enroll(origin,invitation(),ca))
            try: agent.post('list')
            except ValueError: pass
            else: raise AssertionError('Replaced host credential accepted')
            assert replacement.post('list')=={'accounts':[]}
            central(prefix+'revoke(owner,host.pk)')
            try: replacement.post('list')
            except ValueError: pass
            else: raise AssertionError('Revoked worker still connected')
            print('PASS single-use invitation, host credential rotation and revocation')
            from zipfile import ZipFile
            from package_worker import main as package
            package()
            with ZipFile(HERE/'private'/'windows-worker.zip') as bundle:
                folder=Path(directory)/'bundle'
                bundle.extractall(folder)
            request=file.with_name('enrollment.json')
            request.write_text(json.dumps(dict(origin=origin,invitation=invitation(),ca=ca,
                                               template=str(folder/'terminal64.exe'))))
            cmd=[sys.executable,'-E','-s','-m','operations.remote_agent']
            subprocess.run([*cmd,'bootstrap','--state',str(file)],cwd=folder,check=True,timeout=25)
            assert not request.exists()
            for _ in range(2):
                subprocess.run([*cmd,'once','--state',str(file)],cwd=folder,check=True,timeout=25)
            print('PASS extracted worker package, first-start enrollment and two independent restarts')
            previous=json.loads(crypt(file.read_bytes(),'tradehum-host-v1',decrypt=True))
            expiry=central(prefix+"from worker_gateway.models import Credential; from django.utils import timezone; "
                "from datetime import timedelta; exp=timezone.now()+timedelta(days=5); "
                "Credential.objects.filter(worker=host.hostconnection.worker,active=True).update(expires_at=exp); print(exp.isoformat())")
            save_state(file,{**previous,'expires_at':expiry})
            subprocess.run([*cmd,'once','--state',str(file)],cwd=folder,check=True,timeout=25)
            renewed=json.loads(crypt(file.read_bytes(),'tradehum-host-v1',decrypt=True))
            assert renewed['key_id']!=previous['key_id']
            try: Agent(previous).post('list')
            except ValueError: pass
            else: raise AssertionError('Predecessor accepted after automatic rollover')
            print('PASS running worker automatically renewed its key and retired the predecessor')
    finally:
        central(prefix+'revoke(owner,host.pk); host.enabled=False; host.save(update_fields=["enabled"]); owner.is_active=False; owner.save(update_fields=["is_active"])')

if __name__=='__main__':
    main()
