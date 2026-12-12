import base64
from datetime import timedelta
import hashlib
import hmac
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

from django.conf import settings
from django.core.exceptions import ValidationError
from django.test import SimpleTestCase,TestCase,override_settings
from django.urls import reverse
from django.utils import timezone

from worker_gateway.models import HostConnection,Worker
from worker_gateway.security import Rejected
from . import host_transfer as service
from .account_configuration import digest
from .fleet import register_host
from .models import (AccountConfiguration,AccountWorker,BrokerEnrollment,BrokerTerminalTemplate,
    ParkedTerminal,TerminalPreparation,TerminalSlot,TerminalTransfer,WorkerReleaseReport)
from .remote_hosts import sync,seal_remote,open_remote
from .test_native_authorization import NativeAuthorizationFixtures
from .transfer_files import archive_workspace,install_workspace


class WorkspaceTransferTests(SimpleTestCase):
    def test_roundtrip_includes_management_state_stops_and_message_history(self):
        account,move=str(uuid4()),str(uuid4())
        with TemporaryDirectory() as temp:
            root=Path(temp)/'source'
            folder=root/account
            folder.mkdir(parents=True)
            (folder/'binding.json').write_text(json.dumps(dict(version=1,account_id=account,
                identity_fingerprint='f'*64,settings_digest='b'*64)))
            (folder/'native.json').write_text('{"epoch":"fixture"}')
            (folder/'engine.stop').touch()
            (folder/'messages.jsonl').write_text('fixture')
            (folder/'session.lock').touch()
            raw=archive_workspace(root,account,'f'*64,'b'*64)
            sha=hashlib.sha256(raw).hexdigest()
            dest=Path(temp)/'destination'
            for _ in range(2):
                restored=install_workspace(dest,account,move,sha,raw,'f'*64,'b'*64)
                self.assertTrue((restored/'engine.stop').is_file())
                self.assertEqual((restored/'messages.jsonl').read_text(),'fixture')
                self.assertFalse((restored/'session.lock').exists())
            with self.assertRaisesRegex(ValueError,'EXISTS'):
                install_workspace(dest,account,str(uuid4()),sha,raw,'f'*64,'b'*64)
            with self.assertRaisesRegex(ValueError,'DAMAGED'):
                install_workspace(dest,account,move,'0'*64,raw,'f'*64,'b'*64)
            (folder/'private.env').touch()
            with self.assertRaisesRegex(ValueError,'UNKNOWN_WORKSPACE'):
                archive_workspace(root,account,'f'*64,'b'*64)


    def test_worker_exports_and_retries_download_without_overwriting_a_peer(self):
        import sys
        from unittest.mock import Mock
        from uuid import UUID
        with patch.object(sys,'path',[str(settings.BASE_DIR.parent/'src'),*sys.path]):
            from . import transfer_agent,remote_agent
        account,move=str(uuid4()),str(uuid4())
        data,parts={},{}
        accepted=[]
        def exchange(action,op,**payload):
            self.assertEqual((action,payload['move']),('transfer',move))
            if op=='source':
                return dict(path=str(terminal()),fingerprint='f'*64,settings_digest='b'*64,stored=len(parts))
            if op=='upload':
                parts[payload['number']]=payload['bytes']
            elif op=='exported':
                data.update(payload)
            elif op=='destination':
                return dict(path=str(terminal()),hash=data['sha256'],parts=len(parts),fingerprint='f'*64,settings_digest='b'*64)
            elif op=='download':
                return {'bytes':parts[payload['number']]}
            elif op=='accept':
                accepted.append(payload)
                return {'status':'complete'}
            elif op=='cleanup':
                return {'status':'complete'}
            return {}
        def terminal():
            return remote_agent.TERMINALS/UUID(account).hex/'terminal64.exe'
        agent=Mock(children={},checks={},post=exchange)
        with TemporaryDirectory() as temp, patch.object(transfer_agent,'stop_terminal') as stop:
            for phase in ('export','import'):
                root=Path(temp)/phase/'worker'
                with patch.object(remote_agent,'ROOT',root),patch.object(remote_agent,'TERMINALS',root.parent/'terminals'):
                    if phase=='export':
                        folder=root/'workspaces'/account
                        folder.mkdir(parents=True)
                        (folder/'native.json').write_text('{"epoch":"original"}')
                        (folder/'binding.json').write_text(json.dumps(dict(version=1,account_id=account,
                            identity_fingerprint='f'*64,settings_digest='b'*64)))
                    with patch.object(transfer_agent,'check_destination',return_value={'orders_sent':0}):
                        transfer_agent.run_job(agent,dict(account=account,id=move,phase=phase))
                    if phase=='import':
                        self.assertEqual((root/'workspaces'/account/'native.json').read_text(),'{"epoch":"original"}')
                        transfer_agent.run_job(agent,dict(account=account,id=move,phase='clean_target'))
            self.assertEqual(stop.call_count,1)
            self.assertEqual(accepted[0]['sha256'],data['sha256'])


@override_settings(WORKER_ENCRYPTION_KEY='MDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDA=',
    ACCOUNT_FINGERPRINT_KEY='transfer-test-key-only-with-sufficient-length')
class TransferTests(NativeAuthorizationFixtures,TestCase):
    def setUp(self):
        super().setUp()
        self.source=self.h
        self.source.draining=True
        self.source.save(update_fields=['draining'])
        self.dest=register_host('destination','mt5_readonly',1,1)
        self.dest.heartbeat_at=self.now
        self.dest.save(update_fields=['heartbeat_at'])
        for h in (self.source,self.dest):
            HostConnection.objects.create(host=h,worker=Worker.objects.create(label=h.name))
            WorkerReleaseReport.objects.create(host=h,transfer_protocol=1,reported_at=self.now)
        BrokerTerminalTemplate.objects.create(host=self.dest,broker=self.template.broker,actor=self.root,
            size=self.template.size,sha256=self.template.sha256)
        self.slot=self.a.terminalpreparation.slot
        self.slot.terminal_path=service.private_path(self.a)
        canonical=json.dumps([self.a.broker.lower(),self.a.server.lower(),'1234'])
        fp=hmac.new(settings.ACCOUNT_FINGERPRINT_KEY.encode(),canonical.encode(),hashlib.sha256).hexdigest()
        self.a.identity_fingerprint=self.slot.fingerprint=fp
        self.a.save(update_fields=['identity_fingerprint'])
        self.slot.save(update_fields=['fingerprint','terminal_path'])
        row=self.a.brokerenrollment
        row.protected_secret=seal_remote({'login':'1234','password':'test-only'},self.a.pk,self.source.pk,row.version)
        row.save(update_fields=['protected_secret'])
        manifest=dict(binding=dict(account_id=str(self.a.pk),identity_fingerprint=fp,terminal_path=self.slot.terminal_path),
            settings_digest='b'*64,key_id=str(uuid4()),expires_at=self.approval.expires_at.isoformat())
        self.cfg=AccountConfiguration.objects.create(account=self.a,actor=self.root,state='APPROVED',account_key='a'*64,
            digest=digest(manifest),manifest=manifest,enrollment_version=row.version)
        self.approval.manifest_digest=self.cfg.digest
        self.approval.terminal_path=self.slot.terminal_path
        self.approval.identity_fingerprint=fp
        self.approval.save()

    def begin(self):
        self.move=service.start(self.root,self.a.pk,self.dest.name)
        TerminalTransfer.objects.filter(pk=self.move.pk).update(created_at=self.now-timedelta(seconds=15))

    def post(self,host,op,**data):
        return sync(host.pk,host.hostconnection.worker_id,json.dumps(dict(action='transfer',move=str(self.move.pk),
            op=op,**data)).encode())

    def upload(self):
        raw=b'test-ledger'
        self.sha=hashlib.sha256(raw).hexdigest()
        for _ in range(2):
            self.post(self.source,'upload',number=0,bytes=base64.b64encode(raw).decode())
        self.post(self.source,'exported',size=len(raw),sha256=self.sha)
        self.post(self.dest,'destination')

    def test_deletion_during_transfer_requires_both_host_receipts(self):
        from trading.account_removal import confirm_removal, process_deletions
        from .models import TerminalCleanup
        self.begin()
        confirm_removal(self.root, self.a, self.a.label, schedule=False)
        self.assertFalse(service.listing(self.source, timezone.now()))
        process_deletions()
        self.assertEqual(TerminalCleanup.objects.filter(account_id=self.a.pk).count(), 2)
        for host, slot, remaining in [(self.dest, self.move.destination_slot_id, 1),
                                      (self.source, self.move.source_slot_id, 0)]:
            def send(action, **data):
                return sync(host.pk, host.hostconnection.worker_id, json.dumps(dict(
                    action=action, account=str(self.a.pk), slot=str(slot), **data)).encode())
            claim = send('claim_cleanup')['claim']
            self.assertEqual(send('confirm_cleanup', claim=claim)['status'], 'REMOVED')
            self.assertEqual(TerminalCleanup.objects.filter(account_id=self.a.pk).count(), remaining)
            self.assertFalse(TerminalSlot.objects.filter(pk=slot).exists())

    def test_two_host_transfer_preserves_binding_and_rejects_foreign_or_stale_receipts(self):
        self.begin()
        self.assertEqual(service.start(self.root,self.a.pk,self.dest.name).pk,self.move.pk)
        self.assertEqual((self.source.used_slots(),self.dest.used_slots()),(1,1))
        with self.assertRaises(ValidationError):
            self.grant()
        with self.assertRaises(Rejected):
            self.post(self.dest,'source')
        self.upload()
        with self.assertRaises(Rejected):
            self.post(self.source,'download',number=0)
        self.assertEqual(base64.b64decode(self.post(self.dest,'download',number=0)['bytes']),b'test-ledger')
        result=dict(status='ACCOUNT_RECONCILED_START_SEPARATELY',account_id=str(self.a.pk),
            account_key='a'*64,settings_digest='b'*64,open_position_count=2,pending_order_count=1,
            close_unresolved=0,close_evidence=[],orders_sent=0,checked_at=self.now.isoformat())
        with self.assertRaises(ValidationError):
            self.post(self.dest,'accept',sha256=self.sha,result={**result,'account_key':'0'*64})
        self.assertEqual(self.source.used_slots(),1)
        for _ in range(2):
            self.assertEqual(self.post(self.dest,'accept',sha256=self.sha,result=result)['status'],'complete')
        self.assertEqual((self.source.used_slots(),self.dest.used_slots()),(0,1))
        row=BrokerEnrollment.objects.get(pk=self.a.pk)
        self.assertEqual(open_remote(row)['login'],'1234')
        self.assertEqual(row.host,self.dest)
        self.assertFalse(self.move.parts.exists())
        self.approval.refresh_from_db()
        self.assertEqual(self.approval.account_key,result['account_key'])
        self.assertEqual(self.approval.slot.host,self.dest)
        self.assertEqual(AccountWorker.objects.get(pk=self.a.pk).snapshot,{'positions':2,'pending':1})
        # A late exit from the old supervisor cannot fence the new worker.
        from types import SimpleNamespace
        from unittest.mock import Mock
        from .account_supervisor import Supervisor
        from .models import AccountLease, AccountProcess
        record,_=AccountProcess.objects.update_or_create(pk=self.a.pk,defaults=dict(host=self.dest,
            supervisor=uuid4(),revision=1,state='RUNNING',code='DESTINATION_ACTIVE'))
        lease=AccountLease.objects.get(pk=self.a.pk)
        lease.expires_at=self.now+timedelta(seconds=20)
        lease.save()
        stale=SimpleNamespace(host_id=str(self.source.pk),children={self.a.pk:Mock()},healthy_since={},
            recovery_jobs={},owns_recovery_executor=False)
        Supervisor.fence_owned(stale)
        Supervisor.observe_child(stale,self.a.pk,stale.children[self.a.pk],self.now)
        record.refresh_from_db()
        lease.refresh_from_db()
        self.assertEqual(record.code,'DESTINATION_ACTIVE')
        self.assertGreater(lease.expires_at,self.now)
        self.assertFalse(stale.children)

    def test_permission_expiry_moves_claimed_destination_to_cleanup_without_activating(self):
        self.begin()
        self.upload()
        self.approval.expires_at=self.now-timedelta(seconds=1)
        self.approval.save()
        self.assertEqual(self.post(self.dest,'download',number=0)['status'],'rolling_back')
        self.assertEqual(self.post(self.dest,'cleanup')['status'],'clean_target')
        self.post(self.dest,'cleaned')
        self.post(self.source,'returned')
        self.assertEqual((self.source.used_slots(),self.dest.used_slots()),(1,0))

    def test_repaired_host_cannot_use_earlier_move_and_returned_cleanup_is_inert(self):
        self.begin()
        self.upload()
        with self.assertRaises(Rejected):
            self.post(self.dest,'cleanup')
        replacement=Worker.objects.create(label='Replacement')
        HostConnection.objects.filter(host=self.dest).update(worker=replacement)
        with self.assertRaises(Rejected):
            service.exchange(self.dest.pk,replacement.pk,dict(move=str(self.move.pk),op='download',number=0))
        self.assertEqual(self.dest.used_slots(),1)

    @override_settings(REMOTE_WORKER_ORIGIN='https://remote.example.test')
    def test_matching_renewal_policy_required_before_source_is_fenced(self):
        from .models import BrokerAutomationPreset
        policy=dict(origin='https://local.example.test',settings={'max':1})
        original=BrokerAutomationPreset.objects.create(template=self.template,server='demo',actor=self.root,
            policy=policy,renew_while_active=True)
        self.cfg.renewal_preset=original
        self.cfg.renewal_policy_digest=digest(policy)
        self.cfg.save()
        with self.assertRaisesRegex(ValidationError,'same approved'):
            service.start(self.root,self.a.pk,self.dest.name)
        self.assertEqual(self.dest.used_slots(),0)
        dest=BrokerAutomationPreset.objects.create(template=BrokerTerminalTemplate.objects.get(host=self.dest),
            server='demo',actor=self.root,renew_while_active=True,policy={**policy,'origin':'https://remote.example.test'})
        self.assertEqual(service.renewal_preset(self.cfg,dest.template),dest)
        self.begin()

    def test_native_windows_source_moves_saved_state_to_scoped_remote_worker(self):
        import os
        if os.name!='nt':
            self.skipTest('Native Windows source uses Windows data protection.')
        from .local_transfer import export_local
        from .remote_runtime import local_ledger_secret, payload, WORKSPACE
        from .provisioning import account_path
        from .windows_secrets import seal
        HostConnection.objects.filter(host=self.source).delete()
        row=BrokerEnrollment.objects.get(pk=self.a.pk)
        row.protected_secret=seal({'login':'1234','password':'test-only'},row.pk,self.source.pk,row.version)
        row.save()
        path=account_path(self.source.pk,self.a.pk)
        self.slot.terminal_path=str(path).casefold()
        self.slot.save()
        self.cfg.manifest['binding']['terminal_path']=self.slot.terminal_path
        self.cfg.manifest['workspace']=str(self.folder/'workspaces')
        self.cfg.digest=digest(self.cfg.manifest)
        self.cfg.save()
        self.approval.terminal_path=self.slot.terminal_path
        self.approval.manifest_digest=self.cfg.digest
        self.approval.save()
        folder=self.folder/'workspaces'/str(self.a.pk)
        folder.mkdir(parents=True)
        (folder/'native.json').write_text('{"epoch":"preserved"}')
        (folder/'binding.json').write_text(json.dumps({**self.cfg.manifest['binding'],
            'version':1,'settings_digest':'b'*64}))
        with override_settings(ACCOUNT_RUNTIME_ROOT=self.folder,REMOTE_WORKER_ORIGIN='https://gateway.example.test'):
            self.begin()
            with patch('operations.terminal_process.stop_terminal') as stop:
                export_local(self.move.pk,self.source)
                stop.assert_called_once_with(path)
            self.move.refresh_from_db()
            self.assertEqual(self.move.phase,'import')
            self.assertEqual(self.source.used_slots(),1)
            body=self.post(self.dest,'destination')
            self.assertEqual(body['manifest']['workspace'],WORKSPACE)
            self.assertEqual(body['ledger_secret'],local_ledger_secret(self.a.pk))
            self.assertEqual(body['probe']['credentials']['login'],'1234')
            result=dict(status='ACCOUNT_RECONCILED_START_SEPARATELY',account_id=str(self.a.pk),
                account_key='a'*64,settings_digest='b'*64,open_position_count=1,pending_order_count=0,
                checked_at=self.now.isoformat(),close_unresolved=0,close_evidence=[],orders_sent=0)
            self.post(self.dest,'accept',sha256=self.move.archive_hash,result=result)
            row=BrokerEnrollment.objects.get(pk=self.a.pk)
            self.assertTrue(row.local_ledger_origin)
            from .managed_host import active_controls
            self.assertTrue(active_controls(self.source).filter(account=self.a).exists())
            updated=AccountConfiguration.objects.get(account=self.a,state='APPROVED')
            self.assertEqual(payload(row,self.dest.hostconnection.worker_id,updated)['secrets']['ledger_secret'],
                local_ledger_secret(self.a.pk))
            self.move.refresh_from_db()
            self.assertFalse(bytes(self.move.sealed_source_login))
            self.assertEqual((self.source.used_slots(),self.dest.used_slots()),(0,1))

    def test_rollback_requires_receipt_from_each_host_and_keeps_old_ledger_binding(self):
        self.begin()
        self.upload()
        service.cancel(self.root,self.move.pk)
        with self.assertRaises(Rejected):
            self.post(self.source,'returned')
        self.assertEqual(self.post(self.dest,'cleanup')['status'],'clean_target')
        self.post(self.dest,'cleaned')
        self.assertEqual(self.dest.used_slots(),1)
        self.post(self.source,'returned')
        self.assertEqual((self.source.used_slots(),self.dest.used_slots()),(1,0))
        self.assertEqual(TerminalPreparation.objects.get(pk=self.a.pk).slot,self.slot)
        self.assertFalse(self.move.parts.exists())

    def test_owner_page_paginates_destinations_and_requires_confirmation(self):
        url=reverse('hosting-transfer',args=[self.a.pk])
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(url).status_code,403)
        self.client.force_login(self.root)
        for i in range(11):
            host=register_host('extra-'+str(i),'mt5_readonly',1,1)
            host.heartbeat_at=self.now
            host.save(update_fields=['heartbeat_at'])
            HostConnection.objects.create(host=host,worker=Worker.objects.create(label=host.name))
            WorkerReleaseReport.objects.create(host=host,transfer_protocol=1,reported_at=self.now)
            BrokerTerminalTemplate.objects.create(host=host,broker=self.template.broker,
                actor=self.root,sha256=self.template.sha256,size=self.template.size)
        response=self.client.get(url,{'server_page':2})
        self.assertContains(response,'<td>11</td>',html=True)
        self.assertEqual(len(response.context['choices']),2)
        self.client.post(url,{'action':'transfer','destination':self.dest.name})
        self.assertFalse(TerminalTransfer.objects.exists())
        self.client.post(url,{'action':'transfer','destination':self.dest.name,'confirm':'yes'})
        self.assertEqual(TerminalTransfer.objects.count(),1)
