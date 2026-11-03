from concurrent.futures import ThreadPoolExecutor
from io import StringIO
from unittest.mock import Mock
import json
import uuid
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management import call_command, CommandError
from django.db import connections
from django.test import TestCase, TransactionTestCase, override_settings
from django.utils import timezone
from .controls import account_status, control_observer, relocate_observer
from .fleet import enqueue, place, claim, finish, request_recheck
from .test_fleet import account, host, READY
from .models import AccountWorker, WorkerControlRequest


@override_settings(REQUIRE_ROOT_MFA=False, REQUIRE_VERIFIED_EMAIL=False)
class ControlTests(TestCase):
    def setUp(self):
        U = get_user_model()
        self.root = U.objects.create_superuser('operator', 'operator@example.test')
        self.user = U.objects.create_user('customer', 'customer@example.test')
        self.a, self.b = account(self.user, 41), account(self.user, 42)
        self.h = host()
        for a in (self.a, self.b): enqueue(a, 'simulation')
        place(self.h.pk)

    def control(self, action, **kwargs):
        return control_observer(self.root, self.a.pk, action, kwargs.get('key', uuid.uuid4()),
                                'Acceptance check', source=kwargs.get('source', 'web'))

    def test_stop_during_read_preserves_result_but_blocks_next_read(self):
        job = claim(self.a.pk, self.h.pk)
        receipt, _ = self.control('stop')
        self.assertEqual(receipt.result_code, 'OBSERVER_STOPPED_READ_FINISHING')
        self.assertTrue(finish(job, READY))
        self.assertIsNone(claim(self.a.pk, self.h.pk))
        self.assertIsNotNone(claim(self.b.pk, self.h.pk))
        s = account_status(self.root, self.a.pk)
        self.assertFalse(s['enabled']); self.assertFalse(s['connection_confirmed'])
        self.assertEqual(s['snapshot']['positions'], 2)

    def test_pause_prevents_assignment_until_resumed(self):
        AccountWorker.objects.filter(pk=self.a.pk).update(slot=None)
        self.control('stop')
        self.assertEqual(place(self.h.pk), 0)
        self.control('resume')
        self.assertEqual(place(self.h.pk), 1)

    def test_resume_does_not_delete_events_or_claim_ready(self):
        job = claim(self.a.pk, self.h.pk)
        finish(job, {'status':'IDENTITY_MISMATCH', 'orders_sent':0})
        self.control('resume')
        status = account_status(self.root, self.a.pk)
        self.assertFalse(status['connection_confirmed'])
        self.assertIn('IDENTITY_MISMATCH', [e['code'] for e in status['events']])
        new_job = claim(self.a.pk, self.h.pk)
        self.assertFalse(finish(job, READY))
        self.assertTrue(finish(new_job, READY))
        self.assertTrue(account_status(self.root, self.a.pk)['connection_confirmed'])

    def test_duplicate_retry_cross_channel_no_effect_and_changed_target_rejected(self):
        key = uuid.uuid4()
        receipt, created = self.control('stop', key=key)
        self.control('resume')
        same, created = self.control('stop', key=key, source='cli')
        self.assertFalse(created); self.assertEqual(same.pk, receipt.pk)
        self.assertTrue(AccountWorker.objects.get(pk=self.a.pk).enabled)
        with self.assertRaises(ValidationError):
            control_observer(self.root, self.b.pk, 'stop', key, 'Acceptance check', source='cli')

    def test_restart_refuses_active_read_and_no_duplicate_probe(self):
        job = claim(self.a.pk, self.h.pk)
        for action in ('start', 'resume', 'restart', 'recheck'):
            with self.assertRaises(ValidationError): self.control(action)
        self.assertEqual(WorkerControlRequest.objects.count(), 0)
        self.assertEqual(str(AccountWorker.objects.get(pk=self.a.pk).token), job['token'])

    def test_recheck_cannot_bypass_stop_or_inactive_customer(self):
        self.control('stop')
        with self.assertRaises(ValidationError): self.control('recheck')
        with self.assertRaises(ValidationError): request_recheck(self.a.pk)
        self.user.is_active=False; self.user.save()
        with self.assertRaises(ValidationError): self.control('start')

    def test_permissions_unknown_actions_and_invalid_reason(self):
        with self.assertRaises(PermissionDenied): account_status(self.user, self.a.pk)
        with self.assertRaises(PermissionDenied):
            control_observer(self.user, self.a.pk, 'stop', uuid.uuid4(), 'No', source='web')
        for action, reason in [('trade', 'No'), ('stop', ''), ('stop', 'x'*301)]:
            with self.assertRaises(ValidationError):
                control_observer(self.root, self.a.pk, action, uuid.uuid4(), reason, source='web')

    def test_cli_status_stop_resume_and_unavailable_trading(self):
        out = StringIO()
        call_command('product_account_control', 'stop', owner=self.root.username,
                     account=self.a.pk, reason='Server check', stdout=out)
        result = json.loads(out.getvalue()); self.assertEqual(result['orders_sent'], 0)
        out = StringIO()
        call_command('product_account_control', 'status', owner=self.root.username, account=self.a.pk, stdout=out)
        self.assertFalse(json.loads(out.getvalue())['enabled'])
        for owner, component in [(self.user.username, 'observer'), (self.root.username, 'trading')]:
            with self.assertRaises(CommandError):
                call_command('product_account_control', 'start', owner=owner, account=self.a.pk,
                             component=component, reason='Forbidden', stdout=StringIO())
        self.assertFalse(AccountWorker.objects.get(pk=self.a.pk).enabled)

    def test_browser_boundary_get_no_effect_and_customer_denied(self):
        path=f'/controllers/accounts/{self.a.pk}/'
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(path).status_code, 403)
        self.assertEqual(self.client.post(path, {}).status_code, 403)
        self.client.force_login(self.root)
        self.assertEqual(self.client.get(path).status_code, 200)
        self.assertEqual(WorkerControlRequest.objects.count(), 0)
        self.client.post(path, {'action':'stop','reason':'Browser stop','request_id':uuid.uuid4()})
        self.assertFalse(AccountWorker.objects.get(pk=self.a.pk).enabled)
        self.assertEqual(WorkerControlRequest.objects.get().source, 'web')

    def test_csrf_and_root_mfa_still_required(self):
        from django.test import Client
        path=f'/controllers/accounts/{self.a.pk}/'
        client=Client(enforce_csrf_checks=True); client.force_login(self.root)
        self.assertEqual(client.post(path, {'action':'stop'}).status_code, 403)
        with override_settings(REQUIRE_ROOT_MFA=True):
            self.client.force_login(self.root)
            self.assertEqual(self.client.get(path).status_code, 302)

    def native_worker(self):
        w=AccountWorker.objects.select_related('slot').get(pk=self.a.pk)
        w.mode='mt5_readonly';w.save()
        w.slot.fingerprint=self.a.identity_fingerprint;w.slot.save()
        return w

    def test_relocation_verified_identity_preserves_pause_and_history(self):
        self.native_worker(); self.control('stop')
        runner=Mock(return_value=READY)
        result=relocate_observer(self.root,self.a.pk,'E:/replacement/terminal64.exe',probe_runner=runner)
        w=AccountWorker.objects.select_related('slot').get(pk=self.a.pk)
        self.assertEqual(result['orders_sent'],0);self.assertFalse(w.enabled)
        self.assertEqual(w.slot.terminal_path, 'e:\\replacement\\terminal64.exe')
        relocate_observer(self.root,self.a.pk,'E:/replacement/terminal64.exe',probe_runner=runner)
        self.assertEqual(WorkerControlRequest.objects.filter(action='relocate').count(),1)
        self.assertEqual(runner.call_args.args[0]['fingerprint'],self.a.identity_fingerprint)

    def test_relocation_wrong_account_and_busy_read_cannot_change_binding(self):
        w=self.native_worker(); original=w.slot.terminal_path
        with self.assertRaises(ValidationError):
            relocate_observer(self.root,self.a.pk,'E:/replacement/terminal64.exe',probe_runner=lambda _:dict(status='IDENTITY_MISMATCH',orders_sent=0))
        claim(self.a.pk,self.h.pk)
        with self.assertRaises(ValidationError):
            relocate_observer(self.root,self.a.pk,'E:/replacement/terminal64.exe',probe_runner=lambda _:READY)
        w.slot.refresh_from_db();self.assertEqual(w.slot.terminal_path,original)

    def test_relocation_invalid_path_and_customer_denied_before_probe(self):
        self.native_worker();runner=Mock(return_value=READY)
        with self.assertRaises(PermissionDenied):
            relocate_observer(self.user,self.a.pk,'E:/replacement/terminal64.exe',probe_runner=runner)
        with self.assertRaises(ValidationError):
            relocate_observer(self.root,self.a.pk,'../terminal64.exe',probe_runner=runner)
        runner.assert_not_called()


class ControlRaceTests(TransactionTestCase):
    def test_same_request_concurrently_records_once(self):
        root=get_user_model().objects.create_superuser('rootrace','rootrace@example.test')
        a=account(root, 90); enqueue(a, 'simulation')
        key=uuid.uuid4()
        def run():
            try:
                return control_observer(root,a.pk,'stop',key,'Concurrent request',source='cli')[1]
            finally: connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as pool:
            results=list(pool.map(lambda _:run(), range(2)))
        self.assertEqual(sorted(results), [False, True])
        self.assertEqual(WorkerControlRequest.objects.count(), 1)
