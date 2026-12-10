from copy import deepcopy
from datetime import timedelta
import json
from uuid import uuid4
from unittest.mock import patch
from django.test import TestCase, TransactionTestCase, override_settings
from django.core.exceptions import ValidationError
from django.db import transaction
from worker_gateway.models import Worker, Credential, SecurityEvent
from worker_gateway.security import issue_key, verify, signature, Rejected
from .test_entry_access import EntryAccessFixtures
from .models import AccountConfiguration, AccountExecutionApproval, AccountLease, AccountRuntimeControl, BrokerEnrollment
from . import account_configuration as config
from .runtime_lease import renew


@override_settings(WORKER_ENCRYPTION_KEY='MDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDA=')
class RolloverTests(EntryAccessFixtures,TestCase):
    def setUp(self):
        EntryAccessFixtures.setUp(self)
        override=override_settings(ACCOUNT_RUNTIME_ROOT=self.folder/'runtime')
        override.enable();self.addCleanup(override.disable)
        identity=Worker.objects.create(pk=self.worker,label='Private synthetic rotation test')
        identity.accounts.add(self.a)
        self.key,self.secret=issue_key(identity,{'native.authorize','signals.consume','runtime.lease'})
        self.key.expires_at=self.now+timedelta(hours=12);self.key.save()
        AccountLease.objects.filter(account=self.a).update(expires_at=self.now-timedelta(seconds=1))
        self.manifest=dict(version=1,binding=dict(account_id=str(self.a.pk),identity_fingerprint=self.a.identity_fingerprint,
            terminal_path=self.a.terminalpreparation.slot.terminal_path),settings_digest='d'*64,
            settings=dict(broker_name=self.a.broker,expected_server=self.a.server),
            workspace=str(config.runtime_root()/'workspaces'),expires_at=(self.now+timedelta(hours=1)).isoformat(),key_id=str(self.key.pk))
        row=config.stage(self.root,self.a.pk,json.dumps(self.manifest),inspector=lambda value:None)
        row=config.prepare(self.root,self.a.pk,row.pk,runner=lambda value,secret:dict(status='ACCOUNT_PREPARED_NO_ORDERS',
            account_id=str(self.a.pk),settings_digest='d'*64,account_key='a'*64,orders_sent=0))
        self.row=config.approve(self.root,self.a.pk,row.pk,row.digest)
        self.approval=AccountExecutionApproval.objects.get(pk=self.a.pk)
        self.lease=AccountLease.objects.get(pk=self.a.pk)
        self.lease.expires_at=self.now+timedelta(seconds=30);self.lease.save()
        AccountRuntimeControl.objects.create(account=self.a,desired='running')

    def renew(self,key=None,**changes):
        values=dict(account_id=self.a.pk,worker=self.worker,epoch=self.lease.epoch,settings_digest='d'*64,
            account_key='a'*64,identity=self.a.identity_fingerprint,terminal_path=self.approval.terminal_path,
            credential_id=key or self.key.pk,at=self.now)
        values.update(changes)
        return renew(**values)

    def authenticate(self,key,secret):
        target=f'/v1/accounts/{self.a.pk}/runtime-lease/'
        stamp=str(int(self.now.timestamp()));nonce=uuid4().hex
        headers={'x-worker-key':str(key),'x-worker-timestamp':stamp,'x-worker-nonce':nonce,
                 'x-worker-signature':signature(secret,key,'POST',target,stamp,nonce,b'{}')}
        return verify(headers,'POST',target,b'{}',self.a.pk,'runtime.lease',now=self.now)

    def test_lost_response_reuses_successor_then_authenticated_handover_retires_old_key(self):
        first=self.renew();second=self.renew()
        self.assertEqual(first['credential_rollover'],second['credential_rollover'])
        value=first['credential_rollover']
        self.assertEqual(Credential.objects.count(),2)
        self.assertEqual(self.authenticate(value['key_id'],value['secret']),self.worker)
        final=self.renew(value['key_id'])
        self.assertNotIn('credential_rollover',final)
        with self.assertRaises(Rejected):self.authenticate(self.key.pk,self.secret)
        self.approval.refresh_from_db()
        row=AccountConfiguration.objects.get(state='APPROVED',account=self.a)
        expected=deepcopy(self.manifest);expected['key_id']=value['key_id']
        self.assertEqual(row.manifest,expected)
        self.assertEqual(self.approval.settings_digest,'d'*64)
        self.assertEqual(self.approval.expires_at.isoformat(),self.manifest['expires_at'])
        self.assertEqual(final['epoch'],self.lease.epoch)
        self.assertTrue(SecurityEvent.objects.filter(code='KEY_ROLLOVER_CONFIRMED').exists())
        self.assertNotIn(value['secret'],json.dumps(row.manifest))
        self.assertNotIn(value['secret'],str(list(SecurityEvent.objects.values())))

    def test_fresh_revoked_expired_scoped_and_wrong_epoch_keys_never_rotate(self):
        self.key.expires_at=self.now+timedelta(days=4);self.key.save()
        self.assertNotIn('credential_rollover',self.renew())
        for changes in ({'active':False},{'expires_at':self.now},{'scopes':['runtime.lease']}):
            with self.subTest(changes=changes):
                Credential.objects.filter(pk=self.key.pk).update(**changes)
                with self.assertRaises(ValidationError):self.renew()
                self.key.save()
        self.key.worker.accounts.add(self.b)
        with self.assertRaises(ValidationError):self.renew()
        self.key.worker.accounts.remove(self.b)
        with self.assertRaises(ValidationError):self.renew(epoch=self.lease.epoch+1)
        self.assertEqual(Credential.objects.count(),1)

    def test_revoked_successor_and_old_key_cannot_be_resurrected(self):
        value=self.renew()['credential_rollover']
        Credential.objects.filter(pk=value['key_id']).update(active=False)
        with self.assertRaises(ValidationError):self.renew()
        self.assertEqual(Credential.objects.count(),2)

    def test_manifest_write_failure_rolls_back_rotation_and_keeps_original_authority(self):
        with patch.object(config,'write_manifest',side_effect=OSError('fixture')):
            self.assertNotIn('credential_rollover',self.renew())
        self.approval.refresh_from_db();self.key.refresh_from_db()
        self.assertEqual(self.approval.manifest_digest,self.row.digest)
        self.assertTrue(self.key.active)
        self.assertEqual(Credential.objects.count(),1)

    def test_real_mode_rotates_same_policy_and_rejects_mode_mismatch(self):
        self.a.environment='live';self.a.save()
        BrokerEnrollment.objects.filter(account=self.a).update(code='LIVE_LOGIN_VERIFIED')
        with self.assertRaises(ValidationError):self.renew()
        self.row.manifest['binding']['environment']='live'
        self.row.digest=config.digest(self.row.manifest);self.row.save()
        self.approval.manifest_digest=self.row.digest;self.approval.save()
        result=self.renew()
        self.assertIn('credential_rollover',result)
        self.assertEqual(result['lot_overrides'],self.a.lot_overrides)
        self.assertFalse(result['channel_lot_increases'])

    def test_lease_supplies_only_this_accounts_opt_in(self):
        self.assertFalse(self.renew()['channel_lot_increases'])
        self.a.channel_lot_increases=True
        self.a.save(update_fields=['channel_lot_increases'])
        self.assertTrue(self.renew()['channel_lot_increases'])

    def test_owner_lease_rolls_key_and_renews_policy_without_preset(self):
        self.a.owner=self.root
        self.a.save(update_fields=['owner'])
        result=self.renew()
        self.approval.refresh_from_db()
        self.assertGreater(self.approval.expires_at,self.key.expires_at)
        self.assertEqual(result['policy_expires_at'],self.approval.expires_at.isoformat())
        self.assertEqual(result['epoch'],self.lease.epoch)
        self.assertEqual(result['orders_sent'],0)
        row=AccountConfiguration.objects.get(account=self.a,state='APPROVED')
        self.assertEqual(row.manifest,{**self.manifest,'expires_at':result['policy_expires_at'],
                                       'key_id':result['credential_rollover']['key_id']})
        self.renew(result['credential_rollover']['key_id'])
        self.assertEqual(AccountConfiguration.objects.filter(code='ACCOUNT_PERMISSION_RENEWED').count(),1)

    def test_policy_renewal_uses_successor_without_changing_risk(self):
        from .models import BrokerAutomationPreset
        preset=BrokerAutomationPreset.objects.create(template=self.template,server=self.a.server,actor=self.root,
            policy={'reviewed':'unchanged'},renew_while_active=True)
        self.row.renewal_preset=preset;self.row.renewal_policy_digest=config.digest(preset.policy);self.row.save()
        result=self.renew()
        self.approval.refresh_from_db()
        self.assertGreater(self.approval.expires_at,self.key.expires_at)
        self.assertEqual(self.approval.settings_digest,'d'*64)
        self.assertEqual(AccountConfiguration.objects.filter(account=self.a,state='APPROVED').count(),1)
        self.assertEqual(result['epoch'],self.lease.epoch)

    def test_stop_or_disabled_approval_never_issues_key(self):
        AccountRuntimeControl.objects.filter(account=self.a).update(desired='stopped')
        self.assertEqual(self.renew()['status'],'RUNTIME_STOP_REQUESTED')
        AccountRuntimeControl.objects.filter(account=self.a).update(desired='running')
        AccountExecutionApproval.objects.filter(account=self.a).update(enabled=False)
        with self.assertRaises(ValidationError):self.renew()
        self.assertEqual(Credential.objects.count(),1)


@override_settings(WORKER_ENCRYPTION_KEY='MDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDA=')
class RolloverConcurrencyTests(EntryAccessFixtures,TransactionTestCase):
    setUp=RolloverTests.setUp
    renew=RolloverTests.renew

    def test_concurrent_valid_renewals_publish_only_one_successor(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        from django.db import connections
        barrier=Barrier(2)
        def call():
            try:
                barrier.wait(timeout=10)
                return self.renew()['credential_rollover']
            finally:connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as pool:
            first=pool.submit(call);second=pool.submit(call)
            self.assertEqual(first.result(timeout=20),second.result(timeout=20))
        self.assertEqual(Credential.objects.count(),2)
        self.assertEqual(AccountConfiguration.objects.filter(account=self.a,state='APPROVED').count(),1)
