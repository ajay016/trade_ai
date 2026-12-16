from datetime import timedelta
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4
from zipfile import ZipFile

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TransactionTestCase, override_settings
from django.utils import timezone
from fastapi.testclient import TestClient

from operations.fleet import register_host
from operations.remote_hosts import approve_pairing, invite, revoke
from operations.worker_download import pairing_code, wait_for_approval
from operations.worker_release import apply_reviewed_preset, compatible_presets, installation_command
from worker_gateway.api import app
from worker_gateway.models import HostConnection


@override_settings(WORKER_GATEWAY_ENABLED=True, WORKER_ALLOWED_HOSTS=['worker.test'],
                   REMOTE_WORKER_ORIGIN='https://worker.test', REQUIRE_ROOT_MFA=False)
class WorkerReleaseTests(TransactionTestCase):
    def setUp(self):
        self.folder = TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.owner = get_user_model().objects.create_superuser('release-owner','owner@example.invalid')
        self.host = register_host('new-host', 'mt5_readonly', 1, 1)
        # Enrollment reads the template manifest when a reference machine is configured.
        binary = b'MZ' * 50
        release = BytesIO()
        with ZipFile(release, 'w') as archive:
            archive.writestr('terminal.sha256', sha256(binary).hexdigest())
            archive.writestr('broker/terminal64.exe', binary)
        self.payload = release.getvalue()
        self.digest = sha256(self.payload).hexdigest()
        folder = Path(self.folder.name)
        (folder / (self.digest + '.zip')).write_bytes(self.payload)
        (folder / 'current.sha256').write_text(self.digest)
        self.enable = override_settings(WORKER_RELEASE_DIR=str(folder), WORKER_RELEASE_CA='')
        self.enable.enable()
        self.addCleanup(self.enable.disable)
        self.path = f'/v1/hosts/{self.host.pk}/installer/{self.digest}/'
        self.secret = invite(self.owner, self.host.pk).split('.')[1]
        self.headers = {'Authorization':'Bearer ' + self.secret}
        self.client_api = TestClient(app,base_url='https://worker.test')
        self.addCleanup(self.client_api.close)

    def test_enrolled_update_kit_contains_only_verified_code_and_host_binding(self):
        from zipfile import ZipFile
        from .worker_release import update_kit
        from .remote_hosts import enroll_host
        from .models import WorkerReleaseReport
        from .remote_hosts import sync
        from worker_gateway.security import Rejected
        with self.assertRaises(ValidationError):
            update_kit(self.owner,self.host)
        enroll_host(self.host.pk,self.secret)
        worker_id = HostConnection.objects.get(host=self.host).worker_id
        buf = BytesIO()
        with ZipFile(buf,'w') as z:
            for name in ('Update-Worker.ps1','worker_boot.py','windows-worker.zip','wheels/sample.whl'):
                z.writestr(name,name.encode())
        digest = sha256(buf.getvalue()).hexdigest()
        folder = Path(self.folder.name)
        (folder / (digest+'.zip')).write_bytes(buf.getvalue())
        (folder / 'current.sha256').write_text(digest)
        with self.assertRaises(PermissionDenied):
            update_kit(get_user_model().objects.create_user('member'),self.host)
        with ZipFile(BytesIO(update_kit(self.owner,self.host))) as kit:
            self.assertEqual(set(kit.namelist()),{'Update-Worker.ps1','worker_boot.py','update.json','windows-worker.zip'})
            self.assertEqual(json.loads(kit.read('update.json')),dict(host=str(self.host.pk),digest=digest,
                payload=sha256(kit.read('windows-worker.zip')).hexdigest()))
        from django.urls import reverse
        url = reverse('hosting-server',args=[self.host.pk])
        self.client.force_login(self.owner)
        self.assertContains(self.client.get(url), 'Unreported')
        self.assertEqual(self.client.get(url+'?download=update').status_code,200)
        for outcome,active in [('running',digest),('rollback','')]:
            payload = json.dumps(dict(action='release_status',target=digest,active=active,outcome=outcome)).encode()
            sync(self.host.pk,worker_id,payload)
            self.assertEqual(WorkerReleaseReport.objects.get(host=self.host).outcome,outcome)
            self.assertContains(self.client.get(url),'Up to date' if outcome=='running' else 'Rolled back from')
            with self.assertRaises(Rejected):
                sync(self.host.pk,uuid4(),payload)
        (folder / (digest+'.zip')).write_bytes(b'damaged')
        with self.assertRaisesMessage(ValidationError,'checksum'):
            update_kit(self.owner,self.host)
        revoke(self.owner,self.host.pk)
        self.assertContains(self.client.get(url),'Worker enrollment required')
        self.assertNotContains(self.client.get(url),'Download worker update')

    def test_release_is_host_scoped_and_separate_from_enrollment(self):
        client = self.client_api
        self.assertEqual(client.get(self.path).status_code, 401)
        self.assertEqual(client.get(self.path.replace(str(self.host.pk),str(uuid4())),headers=self.headers).status_code,401)
        self.assertEqual(client.get(self.path.replace(self.digest,'0'*64),headers=self.headers).status_code,409)
        self.assertEqual(client.get('http://worker.test'+self.path,headers=self.headers).status_code,403)
        self.assertEqual(client.get(self.path,headers=self.headers).content,self.payload)
        row = HostConnection.objects.get(host=self.host)
        self.assertIsNone(row.worker_id)
        self.assertTrue(row.invitation_digest)
        revoke(self.owner,self.host.pk)
        self.assertEqual(client.get(self.path,headers=self.headers).status_code,401)

    def test_expired_invite_and_disabled_host(self):
        self.host.enabled=False
        self.host.save()
        self.assertEqual(self.client_api.get(self.path,headers=self.headers).status_code,401)
        self.host.enabled=True
        self.host.save()
        HostConnection.objects.filter(host=self.host).update(invitation_expires=timezone.now()-timedelta(seconds=1))
        self.assertEqual(self.client_api.get(self.path,headers=self.headers).status_code,401)

    def test_shared_owner_command_contains_no_invitation(self):
        command=installation_command()
        self.assertNotIn(self.secret,command)
        self.assertIn('Install-Worker.ps1',command)
        self.assertNotIn('192.168.',command)
        self.assertNotIn('PC2',command)

    @override_settings(WORKER_REFERENCE_HOST='source-host')
    def test_enrollment_inherits_only_reviewed_source_build(self):
        from zipfile import ZipFile
        from .models import BrokerTerminalTemplate
        from .remote_hosts import enroll_host
        source = register_host('source-host','mt5_readonly',1,1)
        with ZipFile(Path(self.folder.name)/(self.digest+'.zip'),'w') as archive:
            archive.writestr('terminal.sha256','a'*64)
            archive.writestr('broker/terminal64.exe',b'MZ'*50)
        BrokerTerminalTemplate.objects.create(host=source,broker='*',actor=self.owner,sha256='a'*64,size=100)
        BrokerTerminalTemplate.objects.create(host=source,broker='other',actor=self.owner,sha256='b'*64,size=100)
        enroll_host(self.host.pk,self.secret)
        self.assertEqual(list(BrokerTerminalTemplate.objects.filter(host=self.host).values_list('broker',flat=True)),['*'])

    def test_public_bootstrap_has_no_invitation_and_requires_https(self):
        from zipfile import ZipFile
        path = '/setup/windows/'
        self.assertEqual(self.client_api.get('http://worker.test'+path).status_code,403)
        response = self.client_api.get(path)
        self.assertEqual(response.status_code,200)
        with ZipFile(BytesIO(response.content)) as bundle:
            self.assertEqual(set(bundle.namelist()), {'Start TradeHum.cmd','worker_download.py','deployment.json','Setup.ps1'})
            self.assertEqual(json.loads(bundle.read('deployment.json')), ['https://worker.test', self.digest, ''])
            for name in bundle.namelist():
                self.assertNotIn(self.secret.encode(),bundle.read(name))

    def test_setup_is_one_verified_command_and_does_not_create_an_invitation(self):
        from .worker_release import setup_command, pairing_installer
        self.client.force_login(self.owner)
        command = self.client.post('/controllers/hosts/pairing/', {'action':'worker_setup_command'}).json()['command']
        self.assertEqual(command, setup_command(self.owner))
        self.assertEqual(len(command.splitlines()), 1)
        self.assertIn(sha256(pairing_installer()).hexdigest(), command)
        self.assertNotIn(self.secret, command)
        self.assertNotIn('--insecure', command)
        self.assertNotIn('-Update', command)
        with self.settings(REMOTE_WORKER_ORIGIN="https://bad'host"):
            with self.assertRaises(ValidationError):
                setup_command(self.owner)

    def test_paused_empty_update_is_scoped_expires_and_cannot_enroll(self):
        from django.urls import reverse
        from .worker_release import setup_command
        from .remote_hosts import enroll_host, sync
        from .models import WindowsSeat
        from worker_gateway.security import Rejected
        from time import time
        import re
        url = reverse('hosting-server',args=[self.host.pk])
        other=get_user_model().objects.create_user('other','other@example.invalid',email_verified_at=timezone.now())
        self.client.force_login(other)
        self.assertEqual(self.client.post(url,{'action':'update-command'}).status_code,403)
        self.client.force_login(self.owner)
        enroll_host(self.host.pk,self.secret)
        worker_id=HostConnection.objects.get(host=self.host).worker_id
        self.assertEqual(self.client.post(url,{'action':'update-command'}).status_code,409)
        self.host.draining=True
        self.host.save(update_fields=['draining'])
        command=self.client.post(url,{'action':'update-command'}).json()['command']
        self.assertEqual(len(command.splitlines()),1)
        token=re.search(str(self.host.pk)+r"\.([^']+)' \|",command)[1]
        self.assertIn('-Update',command)
        headers={'Authorization':'Bearer '+token}
        path=self.path.replace('/installer/','/update/')
        def check(code):
            self.assertEqual(self.client_api.get(path,headers=headers).status_code,code)
        check(200)
        self.assertEqual(self.client_api.get(self.path,headers=headers).status_code,401)
        self.assertEqual(self.client_api.get(path.replace(str(self.host.pk),str(uuid4())),headers=headers).status_code,403)
        self.assertEqual(self.client_api.get(path,headers={'Authorization':'Bearer '+token+'x'}).status_code,403)
        self.assertEqual(self.client_api.get(path.replace(self.digest,'a'*64),headers=headers).status_code,403)
        with patch('django.core.signing.time.time',return_value=time()+610):
            check(403)
        data=b'{"action":"idle_release_probe"}'
        self.assertEqual(sync(self.host.pk,worker_id,data)['status'],'READY')
        seat=WindowsSeat.objects.create(owner=other, host=self.host)
        check(403)
        with self.assertRaises(Rejected):
            sync(self.host.pk,worker_id,data)
        with self.assertRaises(ValidationError):
            setup_command(self.owner,self.host)
        seat.delete()
        self.host.draining=False
        self.host.save(update_fields=['draining'])
        check(403)

    def test_panel_download_uses_main_origin_and_requires_owner(self):
        from zipfile import ZipFile
        url = '/controllers/hosts/windows-installer/'
        self.assertEqual(self.client.get(url).status_code,302)
        self.client.force_login(get_user_model().objects.create_user('plain-customer',email='customer@example.invalid',
                                                                    email_verified_at=timezone.now()))
        self.assertEqual(self.client.get(url).status_code,403)
        self.client.force_login(self.owner)
        response = self.client.get(url)
        self.assertEqual(response.status_code,200)
        with ZipFile(BytesIO(response.content)) as archive:
            self.assertEqual(json.loads(archive.read('deployment.json'))[:2],['https://worker.test',self.digest])

    def test_device_approval_through_owner_page_download_and_enroll(self):
        device = 'ab'*32
        code = pairing_code(device)
        def poll(secret):
            return self.client_api.post('/v1/setup/approval/',json={'device_secret':secret}).json()
        self.assertEqual(poll(device), {'status':'waiting'})
        self.client.force_login(self.owner)
        url = '/controllers/hosts/pairing/'
        self.assertContains(self.client.get(url), 'Approve Windows worker')
        response = self.client.post(url, {'action':'approve_worker_pairing','host':self.host.pk,
                                          'code':'-'.join(code[i:i+4] for i in (0,4,8))})
        self.assertEqual(response.status_code,200)
        self.assertEqual(poll('ac'*32), {'status':'waiting'})
        claimed = poll(device)
        self.assertEqual(claimed,poll(device))
        host,token = claimed['invitation'].split('.')
        self.assertEqual(host,str(self.host.pk))
        self.assertEqual(self.client_api.get(self.path,headers=self.headers).status_code,401)
        self.assertEqual(self.client_api.get(self.path,headers={'Authorization':'Bearer '+token}).content,self.payload)
        enroll = f'/v1/hosts/{host}/enroll/'
        self.assertEqual(self.client_api.post(enroll,json={'token':token}).status_code,200)
        self.assertEqual(self.client_api.post(enroll,json={'token':token}).status_code,401)
        self.assertEqual(poll(device), {'status':'waiting'})
        with self.assertRaises(ValidationError):
            approve_pairing(self.owner,self.host.pk,code)

    def test_approval_validation_revocation_and_expiry(self):
        device = 'da'*32
        code = pairing_code(device)
        with self.assertRaises(PermissionDenied):
            approve_pairing(get_user_model().objects.create_user('ordinary'), self.host.pk, code)
        with self.assertRaises(ValidationError):
            approve_pairing(self.owner,self.host.pk,'bad')
        approve_pairing(self.owner,self.host.pk,code)
        second = register_host('another','mt5_readonly',1,1)
        with self.assertRaises(ValidationError):
            approve_pairing(self.owner,second.pk,code)
        path='/v1/setup/approval/'
        self.assertEqual(self.client_api.post(path,json={'device_secret':code}).status_code,400)
        HostConnection.objects.filter(host=self.host).update(invitation_expires=timezone.now()-timedelta(seconds=1))
        self.assertEqual(self.client_api.post(path,json={'device_secret':device}).json(),{'status':'waiting'})
        revoke(self.owner,self.host.pk)
        self.assertIsNone(HostConnection.objects.get(host=self.host).pairing_code)

    def test_windows_installer_polls_until_the_owner_approves_its_code(self):
        device = 'a9'*32
        with (patch('operations.worker_download.secrets.token_hex',return_value=device),
              patch('operations.worker_download.HTTPSConnection') as connect,
              patch('operations.worker_download.time.sleep') as pause,
              patch('builtins.print') as display):
            connection = connect.return_value
            def respond():
                method, path, body = connection.request.call_args.args
                response = self.client_api.request(method, path, json=json.loads(body))
                from types import SimpleNamespace
                return SimpleNamespace(status=response.status_code,read=lambda size:response.content)
            connection.getresponse.side_effect = respond
            def approve_after_first_poll(seconds):
                self.assertGreater(seconds,0)
                shown_code = display.call_args.args[0]
                approve_pairing(self.owner,self.host.pk,shown_code)
            pause.side_effect = approve_after_first_poll
            invitation = wait_for_approval('https://worker.test','')
            self.assertEqual(connection.request.call_count,2)
            self.assertEqual(invitation.split('.')[0],str(self.host.pk))

    def test_preset_requires_matching_released_build_and_an_enrolled_target(self):
        from zipfile import ZipFile
        from operations.models import BrokerTerminalTemplate, BrokerAutomationPreset
        path = Path(self.folder.name) / (self.digest + '.zip')
        with ZipFile(path,'w') as release:
            release.writestr('terminal.sha256', 'a'*64)
            release.writestr('broker/terminal64.exe', b'MZ'*50)
        source=register_host('source-host','mt5_readonly',1,1)
        template=BrokerTerminalTemplate.objects.create(host=source,broker='test',actor=self.owner,sha256='a'*64,size=100)
        preset=BrokerAutomationPreset.objects.create(template=template,server='*',actor=self.owner,
            policy={'settings':{'broker_name':'test','expected_server':'Test-Demo'}})
        self.assertEqual(list(compatible_presets()),[preset])
        with self.assertRaises(PermissionDenied):
            apply_reviewed_preset(get_user_model().objects.create_user('customer','customer@example.invalid'),self.host.pk,preset.pk)
        with self.assertRaises(ValidationError):
            apply_reviewed_preset(self.owner,self.host.pk,preset.pk)
        template.sha256='b'*64
        template.save()
        self.assertFalse(compatible_presets().exists())
