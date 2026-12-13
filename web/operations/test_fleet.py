"""PostgreSQL placement, actual subprocess recovery and read-only MT5 contracts."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import hashlib
import hmac
import json
from types import SimpleNamespace
from unittest.mock import Mock, patch
import uuid
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import connections
from django.test import TestCase, TransactionTestCase, SimpleTestCase, override_settings
from django.utils import timezone
from trading.models import TradingAccount
from .fleet import register_host, register_slot, enqueue, place, claim, finish, status_rows, request_recheck
from .fleet_runtime import tick, run_probe
from .fleet_probe import probe
from .models import AccountWorker, WorkerHost, WorkerEvent

KEY = 'fixture-fingerprint-key-not-for-production-12345'
READY = {'status':'READ_ONLY_READY', 'snapshot':{'positions':2,'pending':1}, 'orders_sent':0}


def account(owner, index=1):
    return TradingAccount.objects.create(owner=owner, label=f'Account {index}', broker='Fixture',
        server='Demo', masked_login='***', identity_fingerprint=hashlib.sha256(str(index).encode()).hexdigest())


def host(name='local', capacity=2, concurrency=2):
    h = register_host(name, 'simulation', capacity, concurrency)
    WorkerHost.objects.filter(pk=h.pk).update(heartbeat_at=timezone.now())
    for i in range(capacity):
        register_slot(h, f'slot-{i}', f'C:/fixture/{name}/{i}/terminal64.exe', 'Fixture', 'Demo')
    return h


@override_settings(REQUIRE_ROOT_MFA=False, REQUIRE_VERIFIED_EMAIL=False)
class FleetTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user('customer')
        self.a, self.b = account(self.user), account(self.user, 2)
        self.h = host()
        enqueue(self.a, 'simulation'); enqueue(self.b, 'simulation')

    def test_readonly_cli_slot_accepts_both_registered_modes(self):
        from io import StringIO
        from django.core.management import call_command
        h=register_host('cli-mode-parity','mt5_readonly',2,1)
        for index,mode in enumerate(('demo','live')):
            a=(self.a,self.b)[index];a.environment=mode;a.save()
            output=StringIO()
            call_command('product_fleet','slot',host=h.name,slot=f'mode-{mode}',
                account=str(a.pk),terminal_path=f'C:/fixture/{mode}/terminal64.exe',stdout=output)
            self.assertEqual(json.loads(output.getvalue())['orders_sent'],0)

    def test_placement_is_idempotent_and_unique(self):
        self.assertEqual(place(self.h.pk), 2)
        self.assertEqual(place(self.h.pk), 0)
        self.assertEqual(AccountWorker.objects.exclude(slot=None).count(), 2)
        self.assertEqual(enqueue(self.a, 'simulation')[1], False)

    def test_later_customer_uses_spare_capacity_without_another_host(self):
        AccountWorker.objects.filter(pk=self.b.pk).delete()
        place(self.h.pk)
        later = get_user_model().objects.create_user('later', 'later@example.test')
        c = account(later, 3)
        enqueue(c, 'simulation')
        self.assertEqual(place(self.h.pk), 1)
        self.assertEqual(AccountWorker.objects.get(pk=c.pk).slot.host_id, self.h.pk)

    def test_capacity_exhaustion_queue_and_new_host_drain(self):
        c = account(self.user, 3); enqueue(c, 'simulation')
        self.assertEqual(place(self.h.pk), 2)
        self.assertEqual(AccountWorker.objects.get(pk=c.pk).state, 'waiting_capacity')
        other = host('second', 1, 1)
        self.assertEqual(place(other.pk), 1)
        self.assertEqual(AccountWorker.objects.get(pk=c.pk).slot.host_id, other.pk)

    def test_disabled_stale_and_future_hosts_do_not_accept_new_accounts(self):
        for when in [None, timezone.now()-timedelta(seconds=91), timezone.now()+timedelta(minutes=2)]:
            WorkerHost.objects.filter(pk=self.h.pk).update(heartbeat_at=when)
            self.assertEqual(place(self.h.pk), 0)
        WorkerHost.objects.filter(pk=self.h.pk).update(enabled=False, heartbeat_at=timezone.now())
        self.assertEqual(place(self.h.pk), 0)

    def test_incompatible_broker_and_live_accounts_not_assigned(self):
        TradingAccount.objects.filter(pk=self.a.pk).update(broker='Other')
        TradingAccount.objects.filter(pk=self.b.pk).update(environment='live')
        self.assertEqual(place(self.h.pk), 0)
        self.b.refresh_from_db()
        with self.assertRaises(ValidationError): enqueue(self.b, 'simulation')

    def test_slot_path_aliases_and_capacity_are_rejected(self):
        with self.assertRaises(ValidationError):
            register_slot(self.h, 'duplicate', 'c:\\FIXTURE\\LOCAL\\0\\terminal64.exe', 'Fixture', 'Demo')
        with self.assertRaises(ValidationError):
            register_slot(self.h, 'relative', 'relative/terminal64.exe', 'Fixture', 'Demo')
        with self.assertRaises(ValidationError): register_host('local', 'simulation', 3, 2)

    def test_real_slot_requires_fingerprint_and_matches_exact_account(self):
        h = register_host('real-host', 'mt5_readonly', 1, 1)
        WorkerHost.objects.filter(pk=h.pk).update(heartbeat_at=timezone.now())
        with self.assertRaises(ValidationError): register_slot(h, 'one', 'C:/mt/terminal64.exe', 'Fixture', 'Demo')
        register_slot(h, 'one', 'C:/mt/terminal64.exe', 'Fixture', 'Demo', self.a.identity_fingerprint)
        AccountWorker.objects.all().delete()
        enqueue(self.b); enqueue(self.a)
        self.assertEqual(place(h.pk), 1)
        self.assertIsNotNone(AccountWorker.objects.get(pk=self.a.pk).slot_id)
        self.assertIsNone(AccountWorker.objects.get(pk=self.b.pk).slot_id)

    def test_claim_fences_duplicate_and_wrong_host(self):
        place(self.h.pk)
        now = timezone.now()
        job = claim(self.a.pk, self.h.pk, at=now)
        self.assertIsNone(claim(self.a.pk, self.h.pk, at=now))
        self.assertIsNone(claim(self.b.pk, uuid.uuid4(), at=now))
        successor = claim(self.a.pk, self.h.pk, at=now+timedelta(seconds=61))
        self.assertEqual(successor['generation'], job['generation']+1)
        self.assertFalse(finish(job, READY, at=now+timedelta(seconds=62)))
        self.assertTrue(finish(successor, READY, at=now+timedelta(seconds=62)))

    def test_expired_result_cannot_mark_worker_healthy(self):
        place(self.h.pk); now=timezone.now()
        job=claim(self.a.pk,self.h.pk,at=now)
        self.assertFalse(finish(job,READY,at=now+timedelta(seconds=60)))

    def test_transient_failure_retries_then_recovers_without_affecting_peer(self):
        place(self.h.pk); now=timezone.now()
        job=claim(self.a.pk,self.h.pk,at=now)
        finish(job,{'status':'MT5_DISCONNECTED','orders_sent':0},at=now)
        self.assertIsNone(claim(self.a.pk,self.h.pk,at=now+timedelta(seconds=4)))
        other=claim(self.b.pk,self.h.pk,at=now)
        self.assertTrue(finish(other,READY,at=now))
        retry=claim(self.a.pk,self.h.pk,at=now+timedelta(seconds=5))
        finish(retry,READY,at=now+timedelta(seconds=5))
        saved=AccountWorker.objects.get(pk=self.a.pk)
        self.assertEqual((saved.state,saved.failures),('observing',0))
        self.assertEqual(list(saved.events.values_list('code',flat=True)),
            ['ASSIGNED_READ_ONLY','READ_ONLY_CHECK','MT5_DISCONNECTED','READ_ONLY_CHECK','READ_ONLY_READY'])

    def test_short_retries_only_for_running_mt5_observer_and_never_identity_errors(self):
        from .models import AccountRuntimeControl
        place(self.h.pk)
        AccountWorker.objects.filter(pk=self.a.pk).update(mode='mt5_readonly')
        AccountRuntimeControl.objects.create(account=self.a, desired='running')
        now=timezone.now()
        for i in range(19):
            job=claim(self.a.pk,self.h.pk,at=now)
            self.assertTrue(finish(job,{'status':'MT5_CONNECTION_FAILED','orders_sent':0},at=now))
            row=AccountWorker.objects.get(pk=self.a.pk)
            self.assertEqual(row.state,'retry_wait')
            self.assertEqual((row.next_attempt_at-now).total_seconds(),2 if i<6 else 5 if i<18 else 30)
            now=row.next_attempt_at
        job=claim(self.a.pk,self.h.pk,at=now)
        self.assertTrue(finish(job,{'status':'IDENTITY_MISMATCH','orders_sent':0},at=now))
        self.assertIsNone(claim(self.a.pk,self.h.pk,at=now+timedelta(hours=1)))

    def test_retry_delay_caps_and_does_not_globally_halt(self):
        place(self.h.pk); now=timezone.now()
        for _ in range(12):
            job=claim(self.a.pk,self.h.pk,at=now)
            finish(job,{'status':'WORKER_CRASH','orders_sent':0},at=now)
            w=AccountWorker.objects.get(pk=self.a.pk)
            self.assertLessEqual((w.next_attempt_at-now).total_seconds(),300)
            now=w.next_attempt_at
        self.assertIsNotNone(claim(self.b.pk,self.h.pk))

    def test_identity_mismatch_blocks_only_affected_account(self):
        place(self.h.pk); job=claim(self.a.pk,self.h.pk)
        finish(job,{'status':'IDENTITY_MISMATCH','orders_sent':0})
        self.assertIsNone(claim(self.a.pk,self.h.pk,at=timezone.now()+timedelta(days=1)))
        self.assertIsNotNone(claim(self.b.pk,self.h.pk))

    def test_recheck_keeps_incident_evidence_and_cannot_interrupt_active_reader(self):
        place(self.h.pk); job=claim(self.a.pk,self.h.pk)
        with self.assertRaises(ValidationError): request_recheck(self.a.pk)
        finish(job,{'status':'IDENTITY_MISMATCH','orders_sent':0})
        request_recheck(self.a.pk)
        self.assertTrue(WorkerEvent.objects.filter(worker_id=self.a.pk,code='IDENTITY_MISMATCH').exists())
        new_job=claim(self.a.pk,self.h.pk)
        self.assertEqual(new_job['generation'],job['generation']+1)

    def test_malformed_or_sensitive_result_never_persisted(self):
        place(self.h.pk)
        job=claim(self.a.pk,self.h.pk)
        finish(job,{'status':'secret password','orders_sent':0,'details':'credential'})
        w=AccountWorker.objects.get(pk=self.a.pk)
        self.assertEqual(w.code,'INVALID_RESULT'); self.assertEqual(w.snapshot,{})
        job=claim(self.b.pk,self.h.pk)
        finish(job,{'status':'READ_ONLY_READY','orders_sent':False,'snapshot':{'positions':0,'pending':0}})
        self.assertEqual(AccountWorker.objects.get(pk=self.b.pk).code,'INVALID_RESULT')

    def test_real_subprocesses_and_tick_fault_isolation(self):
        # Both child interpreters really run; MT5 is never imported in simulation.
        result=tick(self.h.pk)
        self.assertEqual(result['checked'],2)
        self.assertEqual(set(AccountWorker.objects.values_list('code',flat=True)),{'READ_ONLY_READY'})
        AccountWorker.objects.update(next_attempt_at=timezone.now())
        def runner(job):
            if job['account']==str(self.a.pk): job={**job,'fixture_mode':'crash'}
            return run_probe(job)
        result=tick(self.h.pk,runner=runner)
        self.assertEqual(AccountWorker.objects.get(pk=self.a.pk).code,'WORKER_CRASH')
        self.assertEqual(AccountWorker.objects.get(pk=self.b.pk).code,'READ_ONLY_READY')
        AccountWorker.objects.filter(pk=self.a.pk).update(next_attempt_at=timezone.now())
        tick(self.h.pk)
        self.assertEqual(AccountWorker.objects.get(pk=self.a.pk).state,'observing')

    def test_actual_child_timeout_is_bounded(self):
        result=run_probe({'mode':'simulation','fixture_mode':'hang'},timeout=0.5)
        self.assertEqual(result,{'status':'WORKER_TIMEOUT','orders_sent':0})

    def test_tick_exception_is_per_account_and_disabled_host_does_nothing(self):
        def broken(job):raise RuntimeError('private details')
        tick(self.h.pk,runner=broken)
        self.assertEqual(set(AccountWorker.objects.values_list('code',flat=True)),{'WORKER_CRASH'})
        WorkerHost.objects.filter(pk=self.h.pk).update(enabled=False)
        self.assertEqual(tick(self.h.pk)['status'],'HOST_DISABLED')

    def test_owner_only_api_no_paths_tokens_or_fingerprints(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get('/api/v1/root/fleet/').status_code,403)
        root=get_user_model().objects.create_superuser('root', 'root@example.test')
        self.client.force_login(root)
        result=self.client.get('/api/v1/root/fleet/')
        self.assertEqual(result.status_code,200)
        self.assertNotIn(self.a.identity_fingerprint,result.content.decode())
        self.assertNotIn('terminal_path',result.content.decode())
        self.assertEqual(self.client.get('/api/v1/root/fleet/?fleet_offset=-1').status_code,400)
        self.assertEqual(self.client.post('/api/v1/root/fleet/').status_code,405)


class FleetConcurrencyTests(TransactionTestCase):
    def test_two_hosts_racing_for_one_account(self):
        user=get_user_model().objects.create_user('race')
        a=account(user);enqueue(a,'simulation')
        hosts=[host('one',1,1),host('two',1,1)]
        def run(h):
            try:return place(h.pk)
            finally:connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sum(pool.map(run,hosts)),1)
        self.assertEqual(AccountWorker.objects.exclude(slot=None).count(),1)

    def test_two_supervisors_cannot_run_same_host(self):
        import threading
        user=get_user_model().objects.create_user('lease')
        a=account(user);enqueue(a,'simulation');h=host('lease',1,1)
        entered,release=threading.Event(),threading.Event()
        def runner(job):
            entered.set();release.wait(10);return READY
        def first():
            try:return tick(h.pk,runner=runner)
            finally:connections.close_all()
        with ThreadPoolExecutor(max_workers=1) as pool:
            future=pool.submit(first)
            try:
                self.assertTrue(entered.wait(10))
                self.assertEqual(tick(h.pk)['status'],'HOST_BUSY')
            finally:release.set()
            self.assertEqual(future.result()['checked'],1)

    def test_100_200_300_customers_two_accounts_each(self):
        # 600 durable accounts across hosts, not 600 real terminals. Progressively
        # larger cohorts exercise growth without resetting the queue or workers.
        hosts=[host(f'scale-{i}',100,16) for i in range(6)]
        for cohort in range(3):
            for i in range(cohort*100,(cohort+1)*100):
                user=get_user_model().objects.create_user(f'customer-{i}', f'customer-{i}@example.test')
                for j in range(2):enqueue(account(user,1000+i*2+j),'simulation')
            for h in hosts:place(h.pk)
            expected=(cohort+1)*200
            self.assertEqual(AccountWorker.objects.exclude(slot=None).count(),expected)
            self.assertEqual(AccountWorker.objects.values('slot_id').distinct().count(),expected)
        # Execute a bounded fake observation wave on every host; this proves
        # scheduling/DB scale only, not CPU/RAM or broker execution throughput.
        total=sum(tick(h.pk,runner=lambda job: READY)['checked'] for h in hosts)
        self.assertEqual(total,96)
        self.assertEqual(AccountWorker.objects.filter(state='observing').count(),96)


class NativeProbeTests(SimpleTestCase):
    def setUp(self):
        identity=json.dumps(['fixture','demo','12345'])
        self.job={'terminal_path':'C:/fixture/terminal64.exe','broker':'Fixture','server':'Demo',
                  'fingerprint':hmac.new(KEY.encode(),identity.encode(),hashlib.sha256).hexdigest()}
        self.a=SimpleNamespace(login=12345,server='Demo',trade_mode=0)
        self.mt=Mock(ACCOUNT_TRADE_MODE_DEMO=0)
        self.mt.initialize.return_value=True
        self.mt.terminal_info.return_value=SimpleNamespace(connected=True)
        self.mt.account_info.return_value=self.a
        self.mt.positions_get.return_value=[1,2]
        self.mt.orders_get.return_value=[1]

    def test_reads_identity_and_positions_without_order_or_login_calls(self):
        self.assertEqual(probe(self.mt,self.job,KEY,lambda p:True),READY)
        self.mt.order_send.assert_not_called();self.mt.login.assert_not_called()
        self.mt.shutdown.assert_called_once()

    def test_managed_probe_pins_portable_mode_and_rejects_another_data_directory(self):
        from pathlib import Path
        job=dict(self.job,portable=True);folder=Path(job['terminal_path']).resolve().parent
        self.mt.terminal_info.return_value=SimpleNamespace(connected=True,path=str(folder),data_path=str(folder))
        self.assertEqual(probe(self.mt,job,KEY,lambda p:True),READY)
        self.mt.initialize.assert_called_with(str(folder/'terminal64.exe'),timeout=10000,portable=True)
        self.mt.terminal_info.return_value.data_path=str(folder/'other')
        self.assertEqual(probe(self.mt,job,KEY,lambda p:True)['status'],'TERMINAL_PATH_MISMATCH')
        self.mt.order_send.assert_not_called();self.mt.login.assert_not_called()

    def test_absent_terminal_never_initializes_or_launches(self):
        self.assertEqual(probe(self.mt,self.job,KEY,lambda p:False)['status'],'WAITING_FOR_MT5')
        self.mt.initialize.assert_not_called()

    def test_wrong_account_and_live_accounts_refused(self):
        self.a.login=999
        self.assertEqual(probe(self.mt,self.job,KEY,lambda p:True)['status'],'IDENTITY_MISMATCH')
        self.mt.positions_get.assert_not_called()
        self.a.trade_mode=2
        self.assertEqual(probe(self.mt,self.job,KEY,lambda p:True)['status'],'ACCOUNT_MODE_MISMATCH')

    def test_account_switch_during_read_refused(self):
        self.mt.account_info.side_effect=[self.a,SimpleNamespace(login=999,server='Demo',trade_mode=0)]
        self.assertEqual(probe(self.mt,self.job,KEY,lambda p:True)['status'],'ACCOUNT_CHANGED')

    def test_disconnected_and_incomplete_snapshots_retry(self):
        self.mt.terminal_info.return_value=SimpleNamespace(connected=False)
        self.assertEqual(probe(self.mt,self.job,KEY,lambda p:True)['status'],'MT5_DISCONNECTED')
        self.mt.terminal_info.return_value=SimpleNamespace(connected=True)
        self.mt.positions_get.return_value=None
        self.assertEqual(probe(self.mt,self.job,KEY,lambda p:True)['status'],'MT5_READ_FAILED')
