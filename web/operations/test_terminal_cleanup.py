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
from trading.account_removal import remove, process_deletions, confirm_removal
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

    def test_parked_deletion_on_fully_booked_machine_locks_actions_and_leaves_reservations(self):
        from .deletion_check import pending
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
        with override_settings(ACCOUNT_RUNTIME_ROOT=root), patch('trading.account_removal.wake_deletion') as wake, patch(
                'operations.terminal_cleanup.stop_terminal') as stop, patch('operations.enrollment.run_connection') as probe:
            response=self.client.post(f'/accounts/{account}/delete/',{'confirmation':self.a.label})
            wake.assert_called_once_with(account)
            stop.assert_not_called()
            self.assertTrue(pending().filter(account=self.a).exists())
            self.assertEqual(self.h.used_slots(),1)
            self.assertEqual(WindowsSeat.objects.get().owner,self.root)
            with self.assertRaisesMessage(ValidationError,'Deletion is already'):
                reclaim(account)
            with self.assertRaisesMessage(ValidationError,'Deletion is already'):
                control(self.root,account,'start',uuid4(),'Concurrent activation',source='web')
            from .controls import control_observer
            from .services import acquire_lease
            with self.assertRaisesMessage(ValidationError,'Deletion is already'):
                control_observer(self.root,account,'resume',uuid4(),'Stale observer control',source='cli')
            with self.assertRaisesMessage(ValidationError,'Deletion is already'):
                acquire_lease(self.a,uuid4())
            locked=self.client.get(f'/users/{self.user.public_id}/accounts/')
            self.assertContains(locked,'Deletion in progress')
            self.assertNotContains(locked,f'/accounts/{account}/delete/')
            self.assertTrue(self.client.get(f'/accounts/activity/?account={account}').json()[str(account)]['deleting'])
            process_deletions()
            probe.assert_not_called()
        self.assertRedirects(response,'/accounts/',fetch_redirect_response=False)
        self.assertFalse(TradingAccount.objects.filter(pk=account).exists())
        self.assertFalse(target.parent.exists() or config.exists() or private.exists())
        self.assertTrue(peer.exists() and other.exists())
        self.assertEqual(WindowsSeat.objects.get().owner,self.root)
        self.assertFalse(TerminalCleanup.objects.exists())
        self.assertEqual(self.h.used_slots(),1)

    def test_rejected_credentials_and_stale_worker_cannot_block_deletion(self):
        from .models import (AccountDeletion, AccountWorker, AccountConfiguration, BrokerEnrollment,
                             AccountLease, WindowsSeat)
        from billing.background import perform
        target, peer = self.parked_with_full_bookings()
        key = self.a.pk
        url = f'/accounts/{key}/delete/'
        status = f'/accounts/removals/?account={key}'
        until = timezone.now() + timedelta(minutes=3)
        AccountConfiguration.objects.filter(account=self.a).update(check_until=until, check_token=uuid4(),
            recovery_result={'open_position_count': 3, 'pending_order_count': 1})
        BrokerEnrollment.objects.filter(pk=key).update(code='BROKER_LOGIN_REJECTED',lease_until=until)
        AccountWorker.objects.filter(pk=key).update(lease_until=until)
        AccountLease.objects.create(account=self.a, worker=uuid4(), expires_at=until)
        AccountProcess.objects.create(account=self.a, host=self.h, state='ORPHANED', supervisor=uuid4(), revision=1)
        AccountRuntimeControl.objects.create(account=self.a,desired='running')
        WindowsSeat.objects.create(host=self.h,owner=self.user,account=self.a)
        ajax = {'HTTP_X_REQUESTED_WITH': 'XMLHttpRequest'}
        with patch('operations.enrollment.run_connection',side_effect=AssertionError) as login, patch(
                'operations.account_configuration.reconcile',side_effect=AssertionError) as reconcile, patch(
                'trading.account_removal.wake_deletion') as wake, patch('operations.terminal_cleanup.stop_terminal') as stop:
            self.assertContains(self.client.post(url,{'confirmation':'incorrect'}),'Account not deleted')
            self.assertEqual(self.client.post(url,{'confirmation':'incorrect'},**ajax).status_code,400)
            self.assertFalse(AccountDeletion.objects.exists())
            for _ in range(2):
                result = self.client.post(url,{'confirmation':self.a.label},**ajax)
                self.assertEqual(result.status_code,202)
            wake.assert_called_once_with(key)
            stop.assert_not_called()
            self.assertTrue(target.exists())
            self.assertEqual(self.client.get(status).json(),{str(key):'removing'})
            self.assertFalse(WindowsSeat.objects.filter(account=self.a).exists())
            self.assertFalse(AccountWorker.objects.get(pk=key).enabled)
            self.assertFalse(BrokerEnrollment.objects.get(pk=key).protected_secret)
            self.assertEqual(AccountRuntimeControl.objects.get(pk=key).desired,'stopped')
            self.assertLess(AccountLease.objects.get(pk=key).expires_at,timezone.now())
            with patch('trading.account_removal._erase_records',side_effect=RuntimeError), self.assertLogs('trading.account_removal'):
                process_deletions()
            self.assertEqual(self.client.get(status).json(),{str(key):'retrying'})
            AccountDeletion.objects.filter(pk=key).update(retry_at=timezone.now())
            perform('capacity',timezone.now(),10,1)
            self.assertEqual(self.client.get(status).json(),{})
            stop.assert_called_once_with(target)
            login.assert_not_called()
            reconcile.assert_not_called()
        self.assertFalse(TradingAccount.objects.filter(pk=key).exists())
        self.assertFalse(target.exists())
        self.assertTrue(peer.exists())
        self.assertFalse(TerminalCleanup.objects.exists())

    def test_only_the_owner_can_delete_or_track_an_account(self):
        from django.contrib.auth import get_user_model
        self.parked_with_full_bookings()
        key = self.a.pk
        self.client.force_login(get_user_model().objects.create_user('unrelated', 'unrelated@example.test'))
        self.assertEqual(self.client.post(f'/accounts/{key}/delete/',{'confirmation':self.a.label}).status_code,404)
        confirm_removal(self.root,self.a,self.a.label,schedule=False)
        self.assertEqual(self.client.get(f'/accounts/removals/?account={key}').json(),{})
        self.assertEqual(self.client.get('/accounts/removals/?account=no').status_code,400)
        self.assertEqual(self.client.get('/accounts/removals/',{'account':[str(key)]*101}).status_code,400)
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(f'/accounts/removals/?account={key}').json(),{str(key):'removing'})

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
        with patch('trading.account_removal.wake_deletion'), patch('operations.terminal_cleanup.stop_terminal', side_effect=PermissionError):
            result = self.client.post(f'/accounts/{self.a.pk}/delete/', {'confirmation': self.a.label})
            process_deletions()
        self.assertRedirects(result, '/accounts/', fetch_redirect_response=False)
        self.assertFalse(TradingAccount.objects.filter(pk=self.a.pk).exists())
        self.assertTrue(TradingAccount.objects.filter(pk=self.b.pk).exists())
        job = TerminalCleanup.objects.get(account_id=self.a.pk)
        self.assertEqual(job.issue, 'files')
        self.assertFalse(job.slot.enabled)
        self.assertEqual(self.h.slots.count(), 2)
        self.assertTrue(target.is_file())
        page = self.client.get(f'/users/{self.user.public_id}/accounts/')
        self.assertContains(page, 'We couldn’t finish removing this account yet. We’ll retry automatically.')
        self.assertNotContains(page, 'Deleting terminal')
        self.assertNotContains(self.client.get('/accounts/'), 'We couldn’t finish removing this account yet.')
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

    def test_roaming_profile_requires_matching_origin_before_slot_release(self):
        from .test_terminal_profile import make_profile
        target, peer = self.prepare_pair()
        roaming = self.folder / 'roaming'
        profile = make_profile(roaming, target)
        other = make_profile(roaming, peer)
        marker = profile / 'origin.txt'
        marker.write_text(str(peer.parent), encoding='utf-16')
        with override_settings(LOCAL_MT5_NODE='web-only'):
            remove(self.user, self.a.pk, self.a.label)
        with patch.dict(os.environ, APPDATA=str(roaming)), patch('operations.terminal_cleanup.stop_terminal'):
            process_cleanup(self.h)
            self.assertEqual(TerminalCleanup.objects.get().issue, 'ownership')
            self.assertEqual(self.h.slots.count(), 2)
            self.assertTrue(marker.exists())
            marker.write_text(str(target.parent), encoding='utf-16')
            TerminalCleanup.objects.update(retry_at=timezone.now())
            process_cleanup(self.h)
        self.assertFalse(TerminalCleanup.objects.exists() or target.parent.exists() or profile.exists())
        self.assertTrue(other.is_dir() and peer.is_file())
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

    def test_imported_installation_keeps_external_files_but_releases_tradehum_data(self):
        target, peer = self.prepare_pair()
        TerminalPreparation.objects.filter(pk=self.a.pk).update(code='EXISTING_OBSERVER_PREPARED')
        root = self.folder / 'runtime'
        workspace = root / 'workspaces' / str(self.a.pk)
        workspace.mkdir(parents=True)
        (workspace / 'binding.json').write_text('{}')
        (root / 'configs').mkdir()
        config = root / 'configs' / f'{self.a.pk}.json'
        config.write_text('{}')
        with override_settings(ACCOUNT_RUNTIME_ROOT=root), patch('operations.terminal_cleanup.stop_terminal') as stop:
            confirm_removal(self.user,self.a,self.a.label,schedule=False)
            process_deletions()
            stop.assert_not_called()
        self.assertTrue(target.exists() and peer.exists())
        self.assertFalse(workspace.exists() or config.exists())
        self.assertFalse(TerminalCleanup.objects.exists())
        self.assertEqual(self.h.used_slots(),1)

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
        from .terminal_profile import profile_path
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
                profile = profile_path(os.environ['APPDATA'], target.parent)
                self.assertFalse(profile.exists())
                startup = subprocess.STARTUPINFO()
                startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                process = subprocess.Popen([str(target), '/portable', '/skipupdate'], cwd=target.parent,
                                           startupinfo=startup)
                try:
                    # Cold startup and antivirus scans can delay the roaming marker.
                    # Still require MT5 to create its own complete ownership record.
                    marker = profile / 'origin.txt'
                    deadline = time.monotonic() + 30
                    while process.poll() is None and time.monotonic() < deadline:
                        try:
                            if Path(marker.read_text(encoding='utf-16').rstrip('\0')) == target.parent:
                                break
                        except (FileNotFoundError, PermissionError, UnicodeError):
                            pass
                        time.sleep(0.25)
                    self.assertIsNone(process.poll())
                    self.assertEqual(Path(marker.read_text(encoding='utf-16').rstrip('\0')), target.parent)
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
                    # Explicit deletion fences the running controller without an MT5 login.
                    confirm_removal(self.user, self.a, self.a.label, schedule=False)
                    # Windows denies deletion of an open file. This is an actual
                    # file lock, independent of the terminal's own process handle.
                    with (target.parent/'locked-by-test.log').open('wb'):
                        process_deletions()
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
                    self.assertFalse(profile.exists())
                    self.assertFalse(TerminalCleanup.objects.exists())
                    self.assertEqual(self.h.slots.count(), 0)
                    self.assertTrue(template_path(shared).is_file())
                finally:
                    if process.poll() is None:
                        process.terminate()
                        process.wait(timeout=15)
        self.assertEqual((original.st_size, original.st_mtime_ns), (base.stat().st_size, base.stat().st_mtime_ns))
