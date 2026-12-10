from datetime import timedelta
from pathlib import PureWindowsPath
from uuid import uuid4
from django.test import TestCase
from django.core.exceptions import ValidationError
from .test_entry_access import EntryAccessFixtures
from .models import AccountExecutionApproval, NativeGrantEvent, BrokerEnrollment, AccountLease, PlatformControl,AccountRuntimeControl
from .native_authorization import authorize,approval_status
from django.core.management import call_command
from django.core.management.base import CommandError
from io import StringIO
import json


class NativeAuthorizationFixtures(EntryAccessFixtures):
    def worker_reported_slot(self, account):
        slot = account.terminalpreparation.slot
        if not PureWindowsPath(slot.terminal_path).is_absolute():
            # Preparation used a Linux temporary folder. The worker reports its Windows path.
            slot.terminal_path = str(PureWindowsPath("C:/TradeHum-fixture") / str(account.pk) / "terminal64.exe")
            slot.save(update_fields=["terminal_path"])
        return slot

    def setUp(self):
        super().setUp()
        AccountRuntimeControl.objects.create(account=self.a,desired='running')
        enrollment=BrokerEnrollment.objects.get(pk=self.a.pk)
        slot=self.worker_reported_slot(self.a)
        self.approval=AccountExecutionApproval.objects.create(account=self.a,actor=self.root,slot=slot,
            terminal_path=slot.terminal_path,enrollment_version=enrollment.version,
            identity_fingerprint=self.a.identity_fingerprint,account_key='a'*64,settings_digest='b'*64,
            enabled=True,expires_at=self.now+timedelta(minutes=5))

    def grant(self,**changes):
        values=dict(account_id=self.a.pk,worker=self.worker,epoch=3,operation='entry',request_digest='c'*64,
            account_key='a'*64,settings_digest='b'*64,identity=self.a.identity_fingerprint,
            terminal_path=self.approval.terminal_path,at=self.now)
        values.update(changes)
        return authorize(**values)


class NativeAuthorizationTests(NativeAuthorizationFixtures,TestCase):
    def test_expired_customer_deliveries_never_wait_for_renewal(self):
        from .interpretation import bind
        from .live_signals import configure_route, ingest, retire_expired_permission_deliveries
        from .models import LiveSignalDelivery, SignalStream
        from .test_live_signals import payload
        stream = SignalStream.objects.create(name='expiry-check')
        bind(self.root, stream.name, 'fxtradingvision_vip', -100123)
        configure_route(self.root, stream.pk, self.a.pk, True)
        ingest(stream.pk, self.worker, payload(1))
        first = LiveSignalDelivery.objects.get(account=self.a)
        self.approval.expires_at = first.receipt.received_at + timedelta(microseconds=1)
        self.approval.save()
        ingest(stream.pk, self.worker, payload(2))
        second = LiveSignalDelivery.objects.get(receipt__sequence=2)
        self.assertEqual((second.state, second.outcome, second.attempts), ('done','TRADING_PERMISSION_EXPIRED',0))
        LiveSignalDelivery.objects.filter(pk=second.pk).update(state='queued', outcome='', completed_at=None)
        self.assertEqual(retire_expired_permission_deliveries(self.a.pk), 1)
        self.assertEqual(retire_expired_permission_deliveries(self.a.pk), 0)
        first.refresh_from_db()
        self.assertEqual(first.state, 'queued')
        self.a.owner = self.root
        self.a.save(update_fields=['owner'])
        ingest(stream.pk, self.worker, payload(3))
        self.assertEqual(LiveSignalDelivery.objects.get(receipt__sequence=3).state, 'queued')

    def test_legacy_customer_exness_account_requires_verification_for_new_entries_only(self):
        self.a.environment, self.a.broker = 'live', 'Exness'
        self.a.save(update_fields=['environment', 'broker'])
        slot = self.approval.slot
        slot.broker = 'Exness'
        slot.save(update_fields=['broker'])
        BrokerEnrollment.objects.filter(account=self.a).update(code='LIVE_LOGIN_VERIFIED')
        with self.assertRaisesMessage(ValidationError, 'PARTNER_VERIFICATION_REQUIRED'):
            self.grant()
        for operation in ('management', 'cancel', 'replacement_close'):
            self.assertEqual(self.grant(operation=operation)['operation'], operation)
        self.a.partner_status = 'verified'
        self.a.save(update_fields=['partner_status'])
        self.assertEqual(self.grant()['operation'], 'entry')

    def test_real_account_uses_identical_per_send_checks_and_verified_mode(self):
        self.a.environment='live';self.a.save()
        with self.assertRaises(ValidationError):self.grant()
        BrokerEnrollment.objects.filter(account=self.a).update(code='LIVE_LOGIN_VERIFIED')
        for operation in ('entry','management','cancel','replacement_close'):
            self.assertEqual(self.grant(operation=operation)['operation'],operation)
        self.sub.trial_end=self.now;self.sub.save()
        with self.assertRaisesMessage(ValidationError,'SUBSCRIPTION_EXPIRED'):self.grant()
        self.assertEqual(self.grant(operation='management')['operation'],'management')

    def test_grant_matches_native_adapter_contract_and_durable_audit(self):
        result=self.grant()
        self.assertEqual(set(result),{'account_id','account_key','settings_digest','operation','request_digest','expires_at'})
        self.assertEqual(result['account_id'],str(self.a.pk))
        self.assertEqual(result['expires_at'],(self.now+timedelta(seconds=3)).isoformat())
        self.assertEqual(NativeGrantEvent.objects.get().code,'NATIVE_SEND_GRANT_ISSUED')
        self.assertFalse(approval_status(self.a.pk)['orders_enabled'])

    def test_grant_expires_with_lease_or_owner_approval(self):
        AccountLease.objects.filter(pk=self.a.pk).update(expires_at=self.now+timedelta(seconds=1))
        self.assertEqual(self.grant()['expires_at'],(self.now+timedelta(seconds=1)).isoformat())
        self.approval.expires_at=self.now+timedelta(milliseconds=500);self.approval.save()
        self.assertEqual(self.grant()['expires_at'],self.approval.expires_at.isoformat())

    def test_disabled_expired_or_demoted_approval_blocks_sends(self):
        for change in (dict(enabled=False),dict(expires_at=self.now)):
            AccountExecutionApproval.objects.filter(pk=self.a.pk).update(**change)
            with self.assertRaisesMessage(ValidationError,'ACCOUNT_EXECUTION_APPROVAL_REQUIRED'):self.grant()
            self.approval.save()
        self.root.is_superuser=False;self.root.save()
        with self.assertRaises(ValidationError):self.grant()
        self.assertEqual(NativeGrantEvent.objects.filter(code='ACCOUNT_EXECUTION_APPROVAL_REQUIRED').count(),3)

    def test_changed_request_bindings_and_rotated_credentials_fail_closed(self):
        for changed in (dict(account_key='d'*64),dict(settings_digest='d'*64),dict(identity='d'*64),
                        dict(terminal_path='C:/other/terminal64.exe')):
            with self.subTest(changed=changed),self.assertRaisesMessage(ValidationError,'ACCOUNT_EXECUTION_BINDING_CHANGED'):
                self.grant(**changed)
        BrokerEnrollment.objects.filter(pk=self.a.pk).update(version=uuid4())
        with self.assertRaisesMessage(ValidationError,'ACCOUNT_EXECUTION_BINDING_CHANGED'):self.grant()
        self.assertFalse(NativeGrantEvent.objects.filter(code='NATIVE_SEND_GRANT_ISSUED').exists())

    def test_revocation_between_allocations_and_management_after_expiry(self):
        self.grant(request_digest='1'*64)
        self.sub.trial_end=self.now;self.sub.save()
        with self.assertRaisesMessage(ValidationError,'SUBSCRIPTION_EXPIRED'):self.grant(request_digest='2'*64)
        PlatformControl.objects.update(entries_blocked=True)
        self.assertEqual(self.grant(operation='management')['operation'],'management')
        self.assertEqual(self.grant(operation='cancel')['operation'],'cancel')

    def test_stale_epoch_other_account_and_bad_protocol_rejected(self):
        for changes in (dict(epoch=4),dict(worker=uuid4()),dict(account_id=self.b.pk),
                        dict(operation='invalid'),dict(request_digest='not-a-hash'),dict(epoch=True),
                        dict(terminal_path='relative.exe'),dict(at=self.now.replace(tzinfo=None))):
            with self.subTest(changes=changes),self.assertRaises(ValidationError):self.grant(**changes)

    def test_no_approval_is_inferred_from_read_only_enrollment(self):
        self.approval.delete()
        with self.assertRaisesMessage(ValidationError,'ACCOUNT_EXECUTION_APPROVAL_REQUIRED'):self.grant()
        self.assertFalse(approval_status(self.a.pk)['approval_recorded'])

    def test_status_cli_is_owner_only_and_cannot_activate(self):
        output=StringIO()
        call_command('product_native_authorization','status',owner=self.root.username,account=str(self.a.pk),stdout=output)
        result=json.loads(output.getvalue())
        self.assertTrue(result['approval_recorded']);self.assertFalse(result['orders_enabled'])
        self.assertEqual(NativeGrantEvent.objects.count(),0)
        with self.assertRaises(CommandError):
            call_command('product_native_authorization','status',owner=self.user.username,account=str(self.a.pk),stdout=StringIO())
