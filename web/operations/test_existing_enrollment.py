from datetime import timedelta
from unittest.mock import Mock, patch
from django.core.exceptions import ValidationError, PermissionDenied
from django.test import TestCase
from django.utils import timezone
from .test_provisioning import PreparationFixtures
from .test_enrollment import ConnectionProbeTests, READY
from .provisioning import adopt_existing
from .models import TerminalSlot, AccountWorker, TerminalPreparation, AccountRuntimeControl


class ExistingPreparationTests(PreparationFixtures,TestCase):
    def setUp(self):
        super().setUp()
        self.slot=TerminalSlot.objects.create(host=self.h,name='already-installed',terminal_path=str(self.exe).casefold(),
            broker='fixture',server='demo',fingerprint=self.a.identity_fingerprint)
        AccountWorker.objects.filter(pk=self.a.pk).update(slot=self.slot)

    def test_idempotent_adoption_retains_files_account_and_slot(self):
        before=set(self.folder.rglob('*'))
        for _ in range(2):
            result=adopt_existing(self.root,self.a.pk,self.template.pk)
            self.assertEqual(result['status'],'EXISTING_OBSERVER_PREPARED')
            self.assertEqual(result['orders_sent'],0)
        self.assertEqual(TerminalPreparation.objects.count(),1)
        self.assertEqual(TerminalSlot.objects.count(),1)
        self.assertEqual(set(self.folder.rglob('*')),before)
        self.assertEqual(AccountWorker.objects.get(pk=self.a.pk).slot_id,self.slot.pk)

    def test_wrong_template_identity_busy_and_customer_denied(self):
        with self.assertRaises(PermissionDenied):adopt_existing(self.user,self.a.pk,self.template.pk)
        AccountWorker.objects.filter(pk=self.a.pk).update(lease_until=timezone.now()+timedelta(seconds=30))
        with self.assertRaises(ValidationError):adopt_existing(self.root,self.a.pk,self.template.pk)
        AccountWorker.objects.filter(pk=self.a.pk).update(lease_until=None)
        control=AccountRuntimeControl.objects.create(account=self.a,desired='running')
        with self.assertRaises(ValidationError):adopt_existing(self.root,self.a.pk,self.template.pk)
        control.desired='stopped';control.save()
        self.exe.write_bytes(b'MZ'+b'changed'*100)
        with self.assertRaises(ValidationError):adopt_existing(self.root,self.a.pk,self.template.pk)
        self.assertFalse(TerminalPreparation.objects.exists())

    def test_adopted_claim_uses_original_path_and_blocks_active_execution(self):
        from .models import BrokerEnrollment
        from .enrollment import claim
        adopt_existing(self.root,self.a.pk,self.template.pk)
        BrokerEnrollment.objects.create(account=self.a,host=self.h,protected_secret=b'fixture',code='CREDENTIALS_ENROLLED')
        control=AccountRuntimeControl.objects.create(account=self.a,desired='running')
        self.assertIsNone(claim(self.root,self.a.pk))
        control.desired='stopped';control.save()
        job=claim(self.root,self.a.pk)
        self.assertTrue(job['existing_observer'])
        self.assertEqual(job['terminal_path'].casefold(),self.slot.terminal_path)


class ExistingProbeTests(ConnectionProbeTests):
    def test_existing_process_keeps_nonportable_profile_and_never_launches(self):
        self.job['existing_observer']=True
        self.running.return_value=True
        self.mt5.terminal_info.return_value.path=str(self.path.parent)
        self.mt5.terminal_info.return_value.data_path='C:/existing/profile'
        self.mt5.account_info.side_effect=[self.account,self.account,self.account]
        result=self.check()
        self.assertTrue(result['capabilities']['hedging'])
        self.assertEqual({k:result[k] for k in READY},READY)
        self.start.assert_not_called()
        self.mt5.initialize.assert_called_once_with(str(self.path),timeout=10000,portable=False)

    def test_absent_or_wrong_existing_terminal_never_launches_or_logs_in(self):
        self.job['existing_observer']=True
        self.assertEqual(self.check()['status'],'MT5_CONNECTION_FAILED')
        self.start.assert_not_called();self.mt5.initialize.assert_not_called()
        self.running.return_value=True
        self.mt5.terminal_info.return_value.path='C:/wrong'
        self.assertEqual(self.check()['status'],'PORTABLE_PATH_MISMATCH')
        self.mt5.login.assert_not_called()

    def test_existing_without_identity_does_not_switch_account(self):
        self.job['existing_observer']=True;self.running.return_value=True
        self.mt5.terminal_info.return_value.path=str(self.path.parent)
        self.assertEqual(self.check()['status'],'MT5_READ_FAILED')
        self.mt5.login.assert_not_called()
