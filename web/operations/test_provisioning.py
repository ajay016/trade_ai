from concurrent.futures import ThreadPoolExecutor
from io import StringIO
from pathlib import Path
import tempfile
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management import call_command
from django.db import connections
from django.test import TestCase, TransactionTestCase, override_settings
from .fleet import register_host, enqueue, place
from .models import TerminalSlot, TerminalPreparation, PreparationEvent
from .provisioning import import_template, prepare, prepare_next, account_path, template_path, reserve
from .test_fleet import account


class PreparationFixtures:
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)
        self.config = override_settings(LOCAL_MT5_NODE=getattr(self, 'fixture_local_node', 'node'), PROVISIONING_ROOT=self.folder/'private', REQUIRE_ROOT_MFA=False,
                                        REQUIRE_VERIFIED_EMAIL=False)
        self.config.enable(); self.addCleanup(self.config.disable)
        self.root = get_user_model().objects.create_superuser('operator', 'owner@example.test')
        self.user = get_user_model().objects.create_user('customer')
        self.a, self.b = account(self.user, 101), account(self.user, 102)
        self.h = register_host('node', 'mt5_readonly', 2, 1)
        from django.utils import timezone
        self.h.heartbeat_at = timezone.now()
        self.h.save(update_fields=['heartbeat_at'])
        for a in (self.a, self.b): enqueue(a)
        self.exe = self.folder/'terminal64.exe'
        self.exe.write_bytes(b'MZ'+b'fixture-not-an-executable'*100)
        (self.folder/'accounts.dat').write_text('fixture-secret-do-not-copy')
        self.template = import_template(self.root, self.h.pk, 'Fixture', self.exe)


class PreparationTests(PreparationFixtures, TestCase):
    def test_third_customer_joins_shared_base_without_disturbing_two_activated_accounts(self):
        from .automation import connection_template
        from .models import AccountRuntimeControl,AccountWorker
        self.h.capacity=3;self.h.save()
        shared=import_template(self.root,self.h.pk,'*',self.exe)
        for idx,acct in enumerate((self.a,self.b)):
            acct.broker=['First Broker','Second Broker'][idx]
            acct.server=['First-Demo01','Second-Trade02'][idx];acct.save()
            self.assertEqual(connection_template(acct),shared)
            result=prepare(self.root,acct.pk,shared.pk)
            AccountRuntimeControl.objects.create(account=acct,desired='running')
            self.assertEqual(result['orders_sent'],0)
        customer=get_user_model().objects.create_user('third-customer','third@example.test')
        third=account(customer,103)
        third.broker='Third Brand';third.server='DifferentCompany-Demo03';third.save();enqueue(third)
        self.assertEqual(connection_template(third),shared)
        path=Path(prepare(self.root,third.pk,shared.pk)['terminal_path'])
        self.assertEqual(path.read_bytes(),self.exe.read_bytes())
        self.assertEqual(TerminalSlot.objects.values('terminal_path').distinct().count(),3)
        self.assertEqual(AccountRuntimeControl.objects.filter(desired='running').count(),2)
        self.assertEqual(third.terminalpreparation.slot.broker,'third brand')
        self.assertFalse(third.terminalpreparation.slot.enabled)
        self.assertFalse(AccountWorker.objects.get(pk=third.pk).slot_id)

    def test_shared_base_rejects_customer_network_destinations(self):
        from .automation import connection_template
        shared=import_template(self.root,self.h.pk,'*',self.exe)
        self.a.broker='Other'
        for server in ('fake.example','127.0.0.1:443','https://bad.invalid','../bad'):
            self.a.server=server;self.a.save()
            with self.subTest(server=server),self.assertRaises(ValidationError):
                connection_template(self.a)
            with self.assertRaises(ValidationError):prepare(self.root,self.a.pk,shared.pk)
        self.assertFalse(TerminalSlot.objects.exists())

    def test_copies_only_executable_and_leaves_slots_disabled(self):
        first = prepare(self.root, self.a.pk, self.template.pk)
        second = prepare(self.root, self.b.pk, self.template.pk)
        self.assertEqual(first['status'], 'PREPARED_AWAITING_VERIFIED_LOGIN')
        self.assertNotEqual(first['terminal_path'], second['terminal_path'])
        for result in (first, second):
            path = Path(result['terminal_path'])
            self.assertEqual([f.name for f in path.parent.iterdir()], ['terminal64.exe'])
            self.assertEqual(path.read_bytes(), self.exe.read_bytes())
            self.assertFalse(result['terminal_started']); self.assertEqual(result['orders_sent'], 0)
        self.assertEqual(TerminalSlot.objects.filter(enabled=True).count(), 0)
        self.assertEqual(place(self.h.pk), 0)

    def test_repeated_import_and_prepare_do_not_consume_another_slot(self):
        again = import_template(self.root, self.h.pk, 'FIXTURE', self.exe)
        self.assertEqual(again.pk, self.template.pk)
        for _ in range(3): prepare(self.root, self.a.pk, self.template.pk)
        self.assertEqual(TerminalSlot.objects.count(), 1)
        self.assertEqual(TerminalPreparation.objects.get(pk=self.a.pk).attempts, 3)

    def test_copy_failure_retains_reservation_and_recovers(self):
        with patch('operations.provisioning.os.link', side_effect=OSError('private-path-secret')):
            result = prepare(self.root, self.a.pk, self.template.pk)
        self.assertEqual(result['status'], 'PREPARATION_FAILED_RETRYABLE')
        self.assertNotIn('private-path-secret', str(result))
        self.assertEqual(TerminalSlot.objects.count(), 1)
        self.assertFalse(list(account_path(self.h.pk, self.a.pk).parent.glob('.prepare-*')))
        result = prepare(self.root, self.a.pk, self.template.pk)
        self.assertEqual(result['status'], 'PREPARED_AWAITING_VERIFIED_LOGIN')
        self.assertEqual(TerminalSlot.objects.count(), 1)

    def test_crash_after_file_publication_retries_without_overwriting(self):
        reserve(self.root, self.a.pk, self.template.pk)
        with patch.object(TerminalPreparation, 'save', side_effect=RuntimeError('simulated crash')):
            with self.assertRaises(RuntimeError):
                prepare(self.root, self.a.pk, self.template.pk)
        self.assertEqual(TerminalPreparation.objects.get(pk=self.a.pk).code, 'PREPARATION_RESERVED')
        self.assertTrue(account_path(self.h.pk, self.a.pk).exists())
        self.assertEqual(prepare(self.root, self.a.pk, self.template.pk)['status'], 'PREPARED_AWAITING_VERIFIED_LOGIN')

    def test_tampered_template_and_existing_destination_never_enabled(self):
        template_path(self.template).write_bytes(b'MZ'+b'changed'*50)
        self.assertEqual(prepare(self.root, self.a.pk, self.template.pk)['status'], 'PREPARATION_FAILED_RETRYABLE')
        template_path(self.template).write_bytes(self.exe.read_bytes())
        prepare(self.root, self.a.pk, self.template.pk)
        target = account_path(self.h.pk, self.a.pk)
        target.write_bytes(b'MZ'+b'other-installation'*50)
        original = target.read_bytes()
        self.assertEqual(prepare(self.root, self.a.pk, self.template.pk)['status'], 'PREPARATION_FAILED_RETRYABLE')
        self.assertEqual(target.read_bytes(), original)
        self.assertFalse(TerminalSlot.objects.get().enabled)

    def test_capacity_and_broker_identity(self):
        prepare(self.root, self.a.pk, self.template.pk)
        prepare(self.root, self.b.pk, self.template.pk)
        c = account(self.user, 103); enqueue(c)
        from .provisioning import check_registration_capacity
        with self.assertRaisesMessage(ValidationError, 'Please wait'):
            check_registration_capacity(c.broker)
        with self.assertRaisesMessage(ValidationError, 'Please wait'):
            prepare(self.root, c.pk, self.template.pk)
        self.a.broker = 'Other'; self.a.save()
        with self.assertRaises(ValidationError): prepare(self.root, self.a.pk, self.template.pk)

    def test_live_account_can_prepare_only_a_disabled_slot_for_login_proof(self):
        self.a.environment='live'; self.a.save()
        result=prepare(self.root,self.a.pk,self.template.pk)
        self.assertEqual(result['status'],'PREPARED_AWAITING_VERIFIED_LOGIN')
        self.assertFalse(self.a.terminalpreparation.slot.enabled)

    def test_disabled_customer_and_assigned_worker_rejected(self):
        self.user.is_active = False; self.user.save()
        with self.assertRaises(ValidationError): prepare(self.root, self.a.pk, self.template.pk)
        self.user.is_active = True; self.user.save()
        slot = TerminalSlot.objects.create(host=self.h, name='existing', terminal_path='C:/existing/terminal64.exe', broker='fixture', server='demo')
        self.a.accountworker.slot = slot; self.a.accountworker.save()
        with self.assertRaisesMessage(ValidationError, 'already has a terminal'):
            prepare(self.root, self.a.pk, self.template.pk)

    def test_queue_skips_ready_and_backs_off_failed_account(self):
        with patch('operations.provisioning.copy_verified', side_effect=OSError):
            prepare_next(self.root, self.h.pk)
        result = prepare_next(self.root, self.h.pk)
        self.assertEqual(result['account'], str(self.b.pk))
        self.assertEqual(result['status'], 'PREPARED_AWAITING_VERIFIED_LOGIN')
        self.assertEqual(prepare_next(self.root, self.h.pk)['status'], 'NO_PENDING_PREPARATION')

    def test_unauthorized_and_bad_paths_and_template_update(self):
        with self.assertRaises(PermissionDenied): prepare(self.user, self.a.pk, self.template.pk)
        for path in ['terminal64.exe', '//server/share/terminal64.exe', str(self.folder/'..'/'terminal64.exe')]:
            with self.assertRaises(ValidationError): import_template(self.root, self.h.pk, 'Other', path)
        self.exe.write_bytes(b'MZ'+b'newversion'*100)
        with self.assertRaisesMessage(ValidationError, 'different bytes'):
            import_template(self.root, self.h.pk, 'Fixture', self.exe)

    def test_cli_and_browser_use_same_scope_and_customer_forbidden(self):
        out = StringIO()
        call_command('product_provision', 'prepare', owner='operator', account=str(self.a.pk), template=str(self.template.pk), stdout=out)
        self.assertIn('PREPARED_AWAITING_VERIFIED_LOGIN', out.getvalue())
        self.client.force_login(self.root)
        self.assertContains(self.client.get('/controllers/provisioning/'), 'Terminal preparation')
        self.client.post('/controllers/provisioning/', {'action':'prepare', 'account':self.a.pk, 'template':self.template.pk})
        self.assertEqual(TerminalSlot.objects.count(), 1)
        self.assertEqual(list(PreparationEvent.objects.filter(preparation_id=self.a.pk).values_list('source', flat=True)), ['system','cli','web'])
        self.client.force_login(self.user)
        self.assertEqual(self.client.get('/controllers/provisioning/').status_code, 403)
        self.assertEqual(self.client.post('/controllers/provisioning/', {'action':'tick', 'host':self.h.pk}).status_code, 403)

    def test_csrf_required_and_mfa_session_guard(self):
        from django.test import Client
        client = Client(enforce_csrf_checks=True); client.force_login(self.root)
        self.assertEqual(client.post('/controllers/provisioning/', {'action':'tick','host':self.h.pk}).status_code,403)
        with override_settings(REQUIRE_ROOT_MFA=True):
            self.assertEqual(client.get('/controllers/provisioning/').status_code,302)


class PreparationConcurrencyTests(PreparationFixtures, TransactionTestCase):
    def test_simultaneous_retry_and_capacity_reservations(self):
        def run(a):
            try:
                actor = get_user_model().objects.get(pk=self.root.pk)
                return prepare(actor, a.pk, self.template.pk)['status']
            finally: connections.close_all()
        with ThreadPoolExecutor(max_workers=3) as pool:
            results = list(pool.map(run, [self.a, self.a, self.b]))
        self.assertEqual(results, ['PREPARED_AWAITING_VERIFIED_LOGIN']*3)
        self.assertEqual(TerminalSlot.objects.count(), 2)
        self.assertEqual(TerminalPreparation.objects.count(), 2)
