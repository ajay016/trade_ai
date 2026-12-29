from copy import deepcopy
from datetime import timedelta
import json
from uuid import uuid4
from unittest.mock import patch
from django.test import TestCase, TransactionTestCase, override_settings
from django.core.exceptions import ValidationError
from django.db import transaction
from worker_gateway.models import Worker, Credential, SecurityEvent, HostConnection
from worker_gateway.security import issue_key, verify, signature, Rejected
from .test_entry_access import EntryAccessFixtures
from .models import AccountConfiguration, AccountExecutionApproval, AccountLease, AccountRuntimeControl, BrokerEnrollment
from . import account_configuration as config
from .runtime_lease import renew


class RolloverFixtures(EntryAccessFixtures):
    paired = False

    def setUp(self):
        EntryAccessFixtures.setUp(self)
        override=override_settings(ACCOUNT_RUNTIME_ROOT=self.folder/'runtime')
        override.enable();self.addCleanup(override.disable)
        identity=Worker.objects.create(pk=self.worker,label='Private synthetic rotation test')
        identity.accounts.add(self.a)
        if self.paired:
            self.host_agent = Worker.objects.create(label='Paired fixture')
            HostConnection.objects.create(host=self.h, worker=self.host_agent)
            identity.host_agent = self.host_agent
            identity.save(update_fields=['host_agent'])
        self.key,self.secret=issue_key(identity,{'native.authorize','signals.consume','runtime.lease'})
        self.key.expires_at=self.now+timedelta(hours=12);self.key.save()
        AccountLease.objects.filter(account=self.a).update(expires_at=self.now-timedelta(seconds=1))
        self.manifest=dict(version=1,binding=dict(account_id=str(self.a.pk),identity_fingerprint=self.a.identity_fingerprint,
            terminal_path=self.a.terminalpreparation.slot.terminal_path),settings_digest='d'*64,
            settings=dict(broker_name=self.a.broker,expected_server=self.a.server),
            workspace=config.manifest_workspace(self.a),expires_at=(self.now+timedelta(hours=1)).isoformat(),key_id=str(self.key.pk))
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


@override_settings(WORKER_ENCRYPTION_KEY='MDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDA=')
class RolloverTests(RolloverFixtures,TestCase):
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
class RolloverConcurrencyTests(RolloverFixtures,TransactionTestCase):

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


@override_settings(WORKER_ENCRYPTION_KEY='MDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDA=')
class PairedRenewalStatusTests(RolloverFixtures, TestCase):
    paired = True

    def setUp(self):
        super().setUp()
        AccountRuntimeControl.objects.filter(account=self.a).update(revision=7)
        self.marker = f'7:{self.row.digest}'
        self.observation = dict(account_id=str(self.a.pk), epoch=self.lease.epoch,
                                state='RUNNING', heartbeat_at=self.now.isoformat())

    def poll(self, marker=None, **changes):
        from .remote_hosts import sync
        body = dict(action='work', account=str(self.a.pk), running=self.marker if marker is None else marker,
                    runtime={**self.observation, **changes})
        response = sync(self.h.pk, self.host_agent.pk, json.dumps(body).encode())
        self.lease.refresh_from_db()
        return response

    def owner_renewal(self):
        from django.utils import timezone
        self.now = timezone.now()
        self.observation['heartbeat_at'] = self.now.isoformat()
        self.a.owner = self.root
        self.a.save(update_fields=['owner'])
        self.key.expires_at = self.now + timedelta(days=30)
        self.key.save(update_fields=['expires_at'])
        result = self.renew()
        self.assertNotIn('credential_rollover', result)
        self.assertEqual(result['orders_sent'], 0)
        self.approval.refresh_from_db()
        self.assertNotEqual(self.approval.manifest_digest, self.row.digest)

    def test_expiry_only_renewal_recovers_stale_heartbeat_without_restarting(self):
        from .account_activity import activities
        self.assertEqual(self.poll(), {'action':'continue', 'revision':self.marker})
        self.owner_renewal()
        AccountLease.objects.filter(account=self.a).update(remote_status=dict(
            self.observation, revision=7, heartbeat_at=(self.now-timedelta(hours=22)).isoformat()))
        self.lease.refresh_from_db()
        expires = self.lease.expires_at
        with patch('operations.publisher_setup.reviewed_routes', return_value=({}, {self.a.pk:{1}}, set(), [])):
            def status():
                return activities([self.a], include_access=False,
                                  publisher_status=({'state':'COLLECTING'}, True, {1}))[str(self.a.pk)]
            self.assertEqual(status()['state'], 'Waiting for worker')
            self.assertEqual(self.poll(), {'action':'existing'})
            self.assertEqual(self.lease.remote_status, dict(self.observation, revision=7))
            self.assertEqual(status()['state'], 'Listening for signals')
            self.assertEqual(self.lease.expires_at, expires)
            self.assertEqual(self.lease.epoch, self.observation['epoch'])

    def test_original_process_survives_two_renewals_and_reports_pauses(self):
        from .approval_renewal import renew_if_delegated
        self.owner_renewal()
        later = self.now + timedelta(days=6, minutes=1)
        # Time jump with the same lease epoch, as if it kept renewing for six days.
        AccountLease.objects.filter(account=self.a).update(expires_at=later+timedelta(seconds=30))
        with patch('django.utils.timezone.now', return_value=later):
            renew_if_delegated(self.a, self.approval, self.worker, later)
            self.assertEqual(AccountConfiguration.objects.filter(
                account=self.a, code='ACCOUNT_PERMISSION_RENEWED').count(), 2)
            self.assertEqual(self.poll(heartbeat_at=later.isoformat(), state='EXECUTION_PAUSED'),
                             {'action':'existing'})
            self.assertEqual(self.lease.remote_status['state'], 'EXECUTION_PAUSED')
            self.poll(heartbeat_at=(later-timedelta(seconds=1)).isoformat())
            self.assertEqual(self.lease.remote_status['state'], 'EXECUTION_PAUSED')

    def test_customer_renewal_and_confirmed_key_rollover_keep_reporting(self):
        from .models import BrokerAutomationPreset
        preset = BrokerAutomationPreset.objects.create(template=self.template, server=self.a.server,
            actor=self.root, policy={'reviewed':'unchanged'}, renew_while_active=True)
        self.row.renewal_preset = preset
        self.row.renewal_policy_digest = config.digest(preset.policy)
        self.row.save()
        result = self.renew()
        self.assertTrue(AccountConfiguration.objects.filter(account=self.a,
            state='APPROVED', code='ACTIVE_POLICY_RENEWED').exists())
        self.renew(result['credential_rollover']['key_id'])
        self.key.refresh_from_db()
        self.assertFalse(self.key.active)
        self.assertEqual(self.poll(), {'action':'existing'})
        self.assertEqual(self.lease.remote_status, dict(self.observation, revision=7))

    def test_key_rollover_alone_keeps_reporting_without_continuation_authority(self):
        self.renew()
        self.assertTrue(AccountConfiguration.objects.filter(account=self.a,
            state='APPROVED', code='WORKER_KEY_ROLLED_OVER').exists())
        self.assertEqual(self.poll(), {'action':'existing'})
        self.assertEqual(self.lease.remote_status, dict(self.observation, revision=7))

    def test_renewal_never_bridges_another_revision_epoch_account_or_stale_report(self):
        self.owner_renewal()
        for marker in ('', False, '6:'+self.row.digest, '07:'+self.row.digest,
                       '7:'+'0'*64, self.marker+'0', '7:bad'):
            with self.subTest(marker=marker):
                self.assertEqual(self.poll(marker), {'action':'existing'})
                self.assertIsNone(self.lease.remote_status)
        for changes in (dict(epoch=self.lease.epoch+1), dict(account_id=str(self.b.pk)),
                        dict(state='UNKNOWN'), dict(extra='invalid'),
                        dict(heartbeat_at=(self.now-timedelta(seconds=45)).isoformat()),
                        dict(heartbeat_at=(self.now+timedelta(minutes=5)).isoformat())):
            with self.subTest(changes=changes):
                self.poll(**changes)
                self.assertIsNone(self.lease.remote_status)
        AccountLease.objects.filter(account=self.a).update(purpose='close_all')
        self.poll()
        self.assertIsNone(self.lease.remote_status)
        AccountLease.objects.filter(account=self.a).update(purpose='runtime', worker=uuid4())
        self.poll()
        self.assertIsNone(self.lease.remote_status)

    def test_changed_settings_or_preparation_cannot_inherit_a_running_badge(self):
        self.owner_renewal()
        active = AccountConfiguration.objects.get(account=self.a, state='APPROVED')
        for changes in (dict(prepared_at=active.prepared_at+timedelta(seconds=1)),
                        dict(code='APPROVED_START_SEPARATELY'), dict(enrollment_version=uuid4()),
                        dict(account_key='b'*64)):
            with self.subTest(changes=changes):
                AccountConfiguration.objects.filter(pk=active.pk).update(**changes)
                self.poll()
                self.assertIsNone(self.lease.remote_status)
                active.save()
        active.manifest['settings']['expected_server'] = 'different'
        active.digest = config.digest(active.manifest)
        active.save()
        self.approval.manifest_digest = active.digest
        self.approval.save()
        self.poll()
        self.assertIsNone(self.lease.remote_status)

    def test_disabled_approval_and_wrong_worker_credentials_block_renewed_status(self):
        self.owner_renewal()
        AccountExecutionApproval.objects.filter(pk=self.a.pk).update(enabled=False)
        self.assertEqual(self.poll(), {'action':'idle'})
        self.assertIsNone(self.lease.remote_status)
        self.approval.save()
        Credential.objects.filter(pk=self.key.pk).update(worker=self.host_agent)
        self.poll()
        self.assertIsNone(self.lease.remote_status)
