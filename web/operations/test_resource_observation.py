from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from io import StringIO
import json
from threading import Event
from uuid import uuid4
from unittest.mock import Mock,patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError,PermissionDenied
from django.core.management import call_command
from django.db import connections
from django.test import TestCase,TransactionTestCase,override_settings,Client
from django.utils import timezone
from . import resource_observation as service
from .models import ResourceObservation,TerminalResourceSample


def sample(pid=1,cpu=2,terminals=True):
    rows=[dict(pid=pid,process_started_at='stable',stable_process=True,rss_bytes=2000,
        private_bytes=1000,handles=10,machine_cpu_percent=cpu,matching_slots=[])] if terminals else []
    return dict(machine='fixture',terminals=rows,terminal_count=len(rows),available_bytes=8000,physical_bytes=16000,
        elapsed_seconds=2,logical_processors=4,capacity_accepted=False,orders_sent=0,controller_changed=False)


@override_settings(REQUIRE_ROOT_MFA=False,REQUIRE_VERIFIED_EMAIL=False)
class ResourceObservationTests(TestCase):
    def setUp(self):
        U=get_user_model();self.owner=U.objects.create_superuser('owner','owner@example.test')
        self.other=U.objects.create_superuser('other','other@example.test')
        self.customer=U.objects.create_user('customer','customer@example.test')
        self.now=timezone.now();self.run=service.start(self.owner,uuid4(),seconds=60,interval=15,now=self.now)

    def tick(self,seconds=0,**kwargs):
        return service.tick(self.owner,self.run.pk,now=self.now+timedelta(seconds=seconds),sampler=kwargs.get('sampler',sample))

    def test_repeated_start_tick_and_cli_are_idempotent(self):
        self.assertEqual(service.start(self.owner,self.run.request_id,seconds=60,interval=15).pk,self.run.pk)
        sampler=Mock(side_effect=sample)
        self.tick(sampler=sampler);self.tick(sampler=sampler);sampler.assert_called_once()
        self.assertEqual(self.run.samples.count(),1)
        out=StringIO();call_command('product_resource_observation','status',owner='owner',run=str(self.run.pk),stdout=out)
        self.assertEqual(json.loads(out.getvalue())['captured_samples'],1)

    def test_changed_request_and_second_active_window_rejected(self):
        with self.assertRaises(ValidationError):service.start(self.owner,self.run.request_id,seconds=300)
        with self.assertRaises(ValidationError):service.start(self.owner,uuid4())
        for seconds in (True,0,59,3600):
            with self.subTest(seconds=seconds),self.assertRaises(ValidationError):service.start(self.other,uuid4(),seconds=seconds)

    def test_cli_interrupt_stops_observation_only(self):
        output=StringIO();messages=StringIO()
        with patch('operations.resource_observation.tick',side_effect=KeyboardInterrupt):
            call_command('product_resource_observation','observe',owner=self.other.username,stdout=output,stderr=messages)
        self.assertEqual(json.loads(output.getvalue())['state'],'STOPPED')
        self.assertIn('RESOURCE_OBSERVATION_STARTED',messages.getvalue())
        self.assertEqual(TerminalResourceSample.objects.count(),0)

    def test_full_window_records_coverage_and_not_capacity_acceptance(self):
        for offset in (0,15,30,45):self.tick(offset)
        self.tick(60)
        result=service.status(self.owner,self.run.pk,now=self.now+timedelta(seconds=61))
        self.assertEqual(result['state'],'FINISHED');self.assertEqual(result['captured_samples'],4)
        self.assertEqual(result['missing_due_samples'],0);self.assertEqual(result['sampled_seconds'],8)
        self.assertFalse(result['capacity_accepted']);self.assertEqual(result['orders_sent'],0)
        self.assertEqual(result['p95_cpu_percent'],2)

    def test_closed_browser_gaps_are_not_backfilled_with_fake_samples(self):
        self.tick();self.tick(45);self.tick(60)
        result=service.status(self.owner,self.run.pk,now=self.now+timedelta(seconds=61))
        self.assertEqual(result['missing_due_samples'],2);self.assertEqual(result['captured_samples'],2)

    def test_probe_failure_waits_until_next_slot_and_later_recovers(self):
        probe=Mock(side_effect=ValidationError('PRIVATE_MACHINE_ERROR'))
        self.tick(sampler=probe);self.tick(sampler=probe);probe.assert_called_once()
        self.tick(15)
        result=service.status(self.owner,self.run.pk,now=self.now+timedelta(seconds=16))
        self.assertEqual(result['failures'],1);self.assertEqual(result['last_error'],'')
        self.assertEqual(result['missing_due_samples'],1)
        self.assertNotIn('PRIVATE_MACHINE_ERROR',json.dumps(result))

    def test_pid_change_and_empty_samples_are_not_zero_cpu_success(self):
        self.tick(sampler=lambda:sample(cpu=None));self.tick(15,sampler=lambda:sample(pid=2,cpu=4))
        self.tick(30,sampler=lambda:sample(terminals=False))
        result=service.status(self.owner,self.run.pk,now=self.now+timedelta(seconds=31))
        self.assertEqual(result['cpu_samples'],1);self.assertEqual(result['empty_samples'],1)
        self.assertEqual(result['process_set_changes'],2);self.assertEqual(result['min_terminals'],0)

    def test_stop_prevents_later_samples_and_preserves_stop_time(self):
        self.tick();service.stop(self.owner,self.run.pk,now=self.now+timedelta(seconds=5))
        probe=Mock(side_effect=sample);self.tick(45,sampler=probe);probe.assert_not_called()
        result=service.status(self.owner,self.run.pk,now=self.now+timedelta(seconds=50))
        self.assertEqual(result['state'],'STOPPED');self.assertEqual(result['elapsed_seconds'],5)
        self.assertEqual(result['due_samples'],1)

    def test_stop_while_probe_runs_does_not_attach_a_late_sample(self):
        def probe():
            service.stop(self.owner,self.run.pk);return sample()
        self.tick(sampler=probe)
        self.assertEqual(self.run.samples.count(),0)
        self.assertEqual(TerminalResourceSample.objects.count(),1)

    def test_owner_isolation_customer_denial_and_role_revocation(self):
        with self.assertRaises(PermissionDenied):service.start(self.customer,uuid4())
        with self.assertRaises(ResourceObservation.DoesNotExist):service.status(self.other,self.run.pk)
        get_user_model().objects.filter(pk=self.owner.pk).update(is_superuser=False)
        with self.assertRaises(PermissionDenied):self.tick()

    def test_wrong_machine_and_clock_reversal_do_not_probe(self):
        ResourceObservation.objects.filter(pk=self.run.pk).update(machine='different-host')
        with self.assertRaises(ValidationError):self.tick()
        import socket
        ResourceObservation.objects.filter(pk=self.run.pk).update(machine=socket.gethostname())
        with self.assertRaises(ValidationError):self.tick(-1)

    def test_finished_status_read_does_not_write_and_new_window_can_start(self):
        result=service.status(self.owner,self.run.pk,now=self.now+timedelta(seconds=61))
        self.assertEqual(result['state'],'FINISHED');self.run.refresh_from_db();self.assertEqual(self.run.state,'ACTIVE')
        new=service.start(self.owner,uuid4(),now=self.now+timedelta(seconds=61))
        self.assertNotEqual(new.pk,self.run.pk)

    def test_api_requires_owner_csrf_and_scoped_run(self):
        self.client.force_login(self.customer)
        self.assertEqual(self.client.get('/controllers/resources/observation/',{'run':str(self.run.pk)}).status_code,403)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get('/controllers/resources/observation/',{'run':str(self.run.pk)}).status_code,404)
        csrf=Client(enforce_csrf_checks=True);csrf.force_login(self.owner)
        self.assertEqual(csrf.post('/controllers/resources/observation/',{'action':'stop','run':str(self.run.pk)}).status_code,403)
        self.client.force_login(self.owner)
        response=self.client.get('/controllers/resources/observation/',{'run':str(self.run.pk)})
        self.assertEqual(response.status_code,200);self.assertEqual(response['Cache-Control'],'no-store')


class ResourceObservationConcurrencyTests(TransactionTestCase):
    def test_concurrent_tabs_cannot_duplicate_the_probe(self):
        owner=get_user_model().objects.create_superuser('owner','owner@example.test')
        now=timezone.now();run=service.start(owner,uuid4(),seconds=60,now=now)
        entered=Event();release=Event();calls=[]
        def probe():
            calls.append(1);entered.set();release.wait(10);return sample()
        def first():
            try:service.tick(owner,run.pk,now=now,sampler=probe)
            finally:connections.close_all()
        with ThreadPoolExecutor(max_workers=1) as pool:
            job=pool.submit(first);self.assertTrue(entered.wait(5))
            service.tick(owner,run.pk,now=now,sampler=lambda:calls.append(2))
            release.set();job.result(timeout=10)
        self.assertEqual(calls,[1]);self.assertEqual(run.samples.count(),1)
