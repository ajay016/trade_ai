from datetime import timedelta
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from unittest import skipUnless
from unittest.mock import patch
from uuid import uuid4

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import connection, transaction
from django.test import TransactionTestCase, override_settings
from django.utils import timezone

from billing.models import Invoice, PackageVersion, Subscription
from trading.account_removal import remove
from trading.models import TradingAccount
from .models import AccountExecutionApproval, AccountProcess, AccountRuntimeControl, ParkedTerminal, TerminalCleanup, TerminalPreparation, TerminalSlot
from .runtime_controls import control
from .terminal_capacity import reclaim, verification_slot
from .provisioning import account_path, import_template, prepare, template_path
from .terminal_cleanup import process_cleanup
from .test_provisioning import PreparationFixtures


@override_settings(LOCAL_MT5_NODE='node')
class TerminalCleanupTests(PreparationFixtures, TransactionTestCase):
    @skipUnless(os.name == 'nt', 'Windows process lookup')
    def test_stop_already_absent_terminal_succeeds(self):
        from .terminal_cleanup import stop_terminal
        with tempfile.TemporaryDirectory() as folder:
            stop_terminal(Path(folder)/'terminal64.exe')

    def prepare_pair(self):
        return [Path(prepare(self.root, acct.pk, self.template.pk)['terminal_path'])
                for acct in (self.a, self.b)]

    def parked_with_full_bookings(self):
        from .models import AccountConfiguration, AccountWorker, BrokerEnrollment, WindowsSeat
        target, peer = self.prepare_pair()
        slot = self.a.terminalpreparation.slot
        AccountWorker.objects.filter(pk=self.a.pk).update(slot=slot)
        ParkedTerminal.objects.create(slot=slot,was_enabled=True)
        WindowsSeat.objects.create(owner=self.root,host=self.h)
        row=BrokerEnrollment.objects.create(account=self.a,host=self.h,protected_secret=b'test',verified_at=timezone.now())
        AccountConfiguration.objects.create(actor=self.root,account=self.a,manifest={},digest='x'*64,
            state='APPROVED',enrollment_version=row.version)
        self.client.force_login(self.root)
        return target, peer

    @skipUnless(os.name == 'nt','Windows deletion probe')
    def test_parked_deletion_on_fully_booked_machine_locks_actions_and_leaves_reservations(self):
        from .deletion_check import pending, physical_load
        from .models import WindowsSeat
        target, peer = self.parked_with_full_bookings()
        account = self.a.pk
        root = self.folder/'runtime'
        private=root/'workspaces'/str(account)
        private.mkdir(parents=True)
        (private/'binding.json').write_text('{}')
        (root/'configs').mkdir()
        config=root/'configs'/f'{account}.{"f"*64}.json'
        config.write_text('{}')
        other=root/'configs'/f'{self.b.pk}.json'
        other.write_text('{}')
        def read_only(job):
            self.assertTrue(pending().filter(account=self.a).exists())
            self.assertEqual(physical_load(self.h),2)
            self.assertEqual(Path(job['terminal_path']),target)
            self.assertEqual(WindowsSeat.objects.get().owner,self.root)
            with self.assertRaisesMessage(ValidationError,'Deletion is already'):
                reclaim(account)
            with self.assertRaisesMessage(ValidationError,'Deletion is already'):
                control(self.root,account,'start',uuid4(),'Concurrent activation',source='web')
            locked=self.client.get(f'/users/{self.user.public_id}/accounts/')
            self.assertContains(locked,'Checking before deletion')
            self.assertNotContains(locked,f'/accounts/{account}/delete/')
            self.assertTrue(self.client.get(f'/accounts/activity/?account={account}').json()[str(account)]['deleting'])
            return dict(status='DEMO_LOGIN_VERIFIED',orders_sent=0,snapshot=dict(positions=0,pending=0))
        with override_settings(ACCOUNT_RUNTIME_ROOT=root), patch('operations.deletion_check.stop_terminal'), patch(
                'operations.terminal_cleanup.stop_terminal'), patch('operations.enrollment.run_connection',side_effect=read_only):
            response=self.client.post(f'/accounts/{account}/delete/',{'confirmation':self.a.label})
        self.assertRedirects(response,'/accounts/',fetch_redirect_response=False)
        self.assertFalse(TradingAccount.objects.filter(pk=account).exists())
        self.assertFalse(target.parent.exists() or config.exists() or private.exists())
        self.assertTrue(peer.exists() and other.exists())
        self.assertEqual(WindowsSeat.objects.get().owner,self.root)
        self.assertFalse(TerminalCleanup.objects.exists())
        self.assertEqual(physical_load(self.h),1)

    @skipUnless(os.name == 'nt','Windows deletion probe')
    def test_deletion_failure_keeps_account_and_returns_actionable_error(self):
        from .deletion_check import pending
        from .models import AccountWorker
        target, _ = self.parked_with_full_bookings()
        url=f'/accounts/{self.a.pk}/delete/'
        with patch('operations.enrollment.run_connection') as probe,patch('operations.deletion_check.stop_terminal'):
            self.assertContains(self.client.post(url,{'confirmation':'incorrect'}),'Account not deleted')
            probe.assert_not_called()
            for facts, text in [
                    (dict(status='BROKER_LOGIN_REJECTED'),'rejected the saved login'),
                    (dict(status='DEMO_LOGIN_VERIFIED',orders_sent=0,snapshot=dict(positions=1,pending=2)),'Open positions: 1'),
                    (dict(status='DEMO_LOGIN_VERIFIED',orders_sent=0,snapshot=dict(positions=False,pending=0)),'could not verify'),
                    (dict(status='LIVE_LOGIN_VERIFIED',orders_sent=0,snapshot=dict(positions=0,pending=0)),'could not verify')]:
                probe.return_value=facts
                result=self.client.post(url,{'confirmation':self.a.label})
                self.assertContains(result,text)
                self.assertNotContains(result,'prepare access')
                self.assertFalse(pending().exists())
                self.assertIsNone(AccountWorker.objects.get(pk=self.a.pk).lease_until)
                self.assertTrue(target.exists())
                self.assertFalse(TerminalCleanup.objects.exists())

    def test_disabled_slot_can_be_reused_but_reactivation_respects_machine_limit(self):
        target, peer = self.prepare_pair()
        slot = self.a.terminalpreparation.slot
        TerminalSlot.objects.filter(pk=slot.pk).update(enabled=True)
        with patch('operations.terminal_capacity.stop_terminal') as stop:
            control(self.root,self.a.pk,'stop',uuid4(),'Disable first account',source='web')
            stop.assert_called_once_with(target)
            self.assertEqual(self.h.used_slots(), 1)
            with self.assertRaisesMessage(ValidationError,'Read failed'), verification_slot(self.a.pk):
                self.assertEqual(self.h.used_slots(), 2)
                raise ValidationError('Read failed')
            self.assertEqual(self.h.used_slots(), 1)
            from .host_setup import resize_host
            resize_host(self.root,self.h.name,1,2)
            with self.assertRaisesMessage(ValidationError,'Please wait'):
                reclaim(self.a.pk)
            self.assertTrue(ParkedTerminal.objects.filter(pk=slot.pk).exists())
            control(self.root,self.b.pk,'stop',uuid4(),'Free one place',source='web')
            reclaim(self.a.pk)
            reclaim(self.a.pk)
            slot.refresh_from_db()
            self.assertTrue(slot.enabled)
            self.assertEqual(self.h.used_slots(),1)
            self.assertTrue(target.is_file() and peer.is_file())
        with patch('operations.terminal_cleanup.stop_terminal'):
            remove(self.user,self.b.pk,self.b.label)
        self.assertFalse(peer.exists())
        self.assertFalse(ParkedTerminal.objects.exists())
        self.assertEqual(self.h.used_slots(),1)

    def test_panel_delete_retry_after_restart_preserves_peer_base_and_invoice(self):
        target, peer = self.prepare_pair()
        package = PackageVersion.objects.create(name='Test', mode='fixed', price=18)
        subscription = Subscription.objects.create(owner=self.user, package=package, payment_hold=True)
        now = timezone.now()
        end = now + timedelta(days=1)
        invoice = Invoice.objects.create(subscription=subscription, kind='profit', amount=150, currency='USD',
            period_start=now, period_end=end, access_end=end, maximum_access_end=end)
        self.client.force_login(self.root)
        with patch('operations.terminal_cleanup.stop_terminal', side_effect=PermissionError):
            result = self.client.post(f'/accounts/{self.a.pk}/delete/', {'confirmation': self.a.label})
        self.assertRedirects(result, '/accounts/', fetch_redirect_response=False)
        self.assertFalse(TradingAccount.objects.filter(pk=self.a.pk).exists())
        self.assertTrue(TradingAccount.objects.filter(pk=self.b.pk).exists())
        job = TerminalCleanup.objects.get(account_id=self.a.pk)
        self.assertEqual(job.issue, 'files')
        self.assertFalse(job.slot.enabled)
        self.assertEqual(self.h.slots.count(), 2)
        self.assertTrue(target.is_file())
        page = self.client.get(f'/users/{self.user.public_id}/accounts/')
        self.assertContains(page, 'Deleting terminal')
        self.assertNotContains(self.client.get('/accounts/'), 'Deleting terminal')
        TerminalCleanup.objects.update(retry_at=now)
        with patch('operations.terminal_cleanup.stop_terminal') as stop:
            call_command('product_managed_host', host=str(self.h.pk), owner=self.root.username, scheduled=True)
            process_cleanup(self.h)
        stop.assert_called_once_with(target)
        self.assertFalse(target.parent.exists())
        self.assertEqual(self.h.slots.count(), 1)
        self.assertFalse(TerminalCleanup.objects.exists())
        self.assertEqual(peer.read_bytes(), self.exe.read_bytes())
        self.assertEqual(template_path(self.template).read_bytes(), self.exe.read_bytes())
        invoice.refresh_from_db()
        self.assertIsNone(invoice.paid_at)
        self.assertEqual(invoice.amount, 150)
        subscription.refresh_from_db()
        self.assertTrue(subscription.payment_hold)

    def test_minute_task_releases_only_after_worker_exit(self):
        target, peer = self.prepare_pair()
        worker = AccountProcess.objects.create(account=self.a, host=self.h, state='STOPPING',
                                               supervisor=uuid4(),revision=1)
        with patch('operations.terminal_capacity.stop_terminal') as stop, patch(
                'operations.management.commands.product_fleet.tick', return_value={'orders_sent':0}):
            control(self.root,self.a.pk,'stop',uuid4(),'Finish stopping',source='web')
            call_command('product_fleet','tick',host=self.h.name)
            stop.assert_not_called()
            self.assertEqual(self.h.used_slots(),2)
            worker.state='EXITED'
            worker.save(update_fields=['state'])
            call_command('product_fleet','tick',host=self.h.name)
            call_command('product_fleet','tick',host=self.h.name)
            stop.assert_called_once_with(target)
            self.assertEqual(self.h.used_slots(),1)
            self.assertTrue(peer.is_file())

    def test_reject_misdirected_slot_and_skip_wrong_host(self):
        target, peer = self.prepare_pair()
        slot = self.a.terminalpreparation.slot
        with override_settings(LOCAL_MT5_NODE='other-host'):
            remove(self.user, self.a.pk, self.a.label)
        with override_settings(LOCAL_MT5_NODE='other-host'), patch('operations.terminal_cleanup.stop_terminal') as stop:
            process_cleanup(self.h)
            stop.assert_not_called()
        for unrelated in (self.exe, peer, template_path(self.template)):
            TerminalSlot.objects.filter(pk=slot.pk).update(terminal_path=str(unrelated))
            TerminalCleanup.objects.update(retry_at=timezone.now())
            with patch('operations.terminal_cleanup.stop_terminal') as stop:
                process_cleanup(self.h)
                stop.assert_not_called()
            self.assertEqual(TerminalCleanup.objects.get().issue, 'ownership')
            self.assertTrue(unrelated.is_file())
        self.assertTrue(target.is_file())

    def test_crash_after_removing_files_releases_slot_on_next_run(self):
        target, _ = self.prepare_pair()
        with override_settings(LOCAL_MT5_NODE='web-only'):
            remove(self.user, self.a.pk, self.a.label)
        with patch('operations.terminal_cleanup.stop_terminal'), patch.object(TerminalSlot, 'delete', side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                process_cleanup(self.h)
        self.assertFalse(target.parent.exists())
        self.assertTrue(TerminalCleanup.objects.exists())
        with patch('operations.terminal_cleanup.stop_terminal'):
            process_cleanup(self.h)
        self.assertFalse(TerminalCleanup.objects.exists())
        self.assertEqual(self.h.slots.count(), 1)

    def test_rollback_and_adopted_terminal_preservation(self):
        target, _ = self.prepare_pair()
        with transaction.atomic():
            remove(self.user, self.a.pk, self.a.label)
            transaction.set_rollback(True)
        self.assertTrue(TradingAccount.objects.filter(pk=self.a.pk).exists())
        self.assertFalse(TerminalCleanup.objects.exists())
        TerminalPreparation.objects.filter(pk=self.a.pk).update(code='EXISTING_OBSERVER_PREPARED')
        self.assertIsNone(remove(self.user, self.a.pk, self.a.label))
        self.assertTrue(target.is_file())
        self.assertFalse(TerminalCleanup.objects.exists())

    def test_owner_command_finishes_immediately_after_commit(self):
        target, peer = self.prepare_pair()
        with patch('operations.terminal_cleanup.stop_terminal') as stop:
            call_command('product_account_delete', '--account', str(self.a.pk), '--owner', self.root.username,
                         '--confirm-label', self.a.label)
        stop.assert_called_once_with(target)
        self.assertFalse(TerminalCleanup.objects.exists())
        self.assertFalse(target.parent.exists())
        self.assertTrue(peer.is_file())

    @skipUnless(os.name == 'nt' and os.environ.get('SIGNALDESK_TEST_MT5_BASE'), 'Opt-in Windows MT5 acceptance')
    @override_settings(NATIVE_GRANTS_ENABLED=True, LIVE_SIGNALS_ENABLED=True)
    def test_running_disposable_mt5(self):
        base = Path(os.environ['SIGNALDESK_TEST_MT5_BASE']).resolve(strict=True)
        original = base.stat()
        self.assertEqual(base.name.lower(), 'terminal64.exe')
        test_db = connection.settings_dict
        self.assertEqual((test_db['HOST'], str(test_db['PORT']), test_db['USER']),
                         ('127.0.0.1', '55438', 'platform_bootstrap'))
        self.assertRegex(test_db['NAME'], r'^(?:test_product_templates|test_tradehum_[0-9a-f]{32})$')
        # A fresh portable installation has no broker login or customer profile.
        with tempfile.TemporaryDirectory(prefix='deletion-qa-', dir=base.parent.parent) as private:
            with override_settings(PROVISIONING_ROOT=Path(private)/'SignalDesk'):
                shared = import_template(self.root, self.h.pk, '*', base)
                self.a.server = 'Fixture-Demo'
                self.a.save(update_fields=['server'])
                target = Path(prepare(self.root, self.a.pk, shared.pk)['terminal_path'])
                self.assertEqual(target, account_path(self.h.pk, self.a.pk))
                startup = subprocess.STARTUPINFO()
                startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                process = subprocess.Popen([str(target), '/portable', '/skipupdate'], cwd=target.parent,
                                           startupinfo=startup)
                try:
                    time.sleep(4)
                    self.assertIsNone(process.poll())
                    first_pid = process.pid
                    control(self.root,self.a.pk,'stop',uuid4(),'Disable disposable account',source='web')
                    self.assertIsNotNone(process.poll())
                    self.assertEqual(self.h.used_slots(),0)
                    self.assertTrue(target.is_file())
                    self.assertTrue(ParkedTerminal.objects.filter(slot__terminalpreparation__account=self.a).exists())
                    AccountExecutionApproval.objects.create(account=self.a,actor=self.root,slot=self.a.terminalpreparation.slot,
                        enabled=True,enrollment_version=uuid4(),expires_at=timezone.now()+timedelta(hours=1))
                    control(self.root,self.a.pk,'start',uuid4(),'Re-enable disposable account',source='web')
                    self.assertEqual(self.h.used_slots(),1)
                    self.assertFalse(ParkedTerminal.objects.exists())
                    # Supply the process launch in lieu of a credentialed trading worker.
                    process = subprocess.Popen([str(target), '/portable', '/skipupdate'], cwd=target.parent,
                                               startupinfo=startup)
                    time.sleep(4)
                    self.assertIsNone(process.poll())
                    self.assertNotEqual(process.pid,first_pid)
                    # Exercise deletion with a stopped controller and an open terminal.
                    AccountRuntimeControl.objects.filter(account=self.a).update(desired='stopped')
                    # Windows denies deletion of an open file. This is an actual
                    # file lock, independent of the terminal's own process handle.
                    with (target.parent/'locked-by-test.log').open('wb'):
                        remove(self.user, self.a.pk, self.a.label)
                    self.assertIsNotNone(process.poll())
                    job = TerminalCleanup.objects.get(account_id=self.a.pk)
                    self.assertEqual(job.issue, 'files')
                    self.assertEqual(self.h.slots.count(), 1)
                    TerminalCleanup.objects.filter(pk=job.pk).update(retry_at=timezone.now())
                    # Launch a fresh host process with no in-memory cleanup state.
                    env = {**os.environ, 'WEB_DB_NAME': test_db['NAME'], 'WEB_TEST_DB_NAME': 'test_unused_child',
                           'WEB_LOCAL_MT5_NODE': self.h.name, 'WEB_MT5_INSTALL_ROOT': private}
                    child = subprocess.run([sys.executable, str(settings.BASE_DIR/'manage.py'), 'product_managed_host',
                                    '--scheduled', '--host', str(self.h.pk), '--owner-id', str(self.root.pk)],
                                   env=env, capture_output=True, text=True, timeout=60, creationflags=subprocess.CREATE_NO_WINDOW)
                    self.assertEqual(child.returncode, 0, child.stderr[-1000:])
                    self.assertFalse(target.parent.exists())
                    self.assertFalse(TerminalCleanup.objects.exists())
                    self.assertEqual(self.h.slots.count(), 0)
                    self.assertTrue(template_path(shared).is_file())
                finally:
                    if process.poll() is None:
                        process.terminate()
                        process.wait(timeout=15)
        self.assertEqual((original.st_size, original.st_mtime_ns), (base.stat().st_size, base.stat().st_mtime_ns))
