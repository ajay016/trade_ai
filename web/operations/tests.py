from django.test import override_settings
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import close_old_connections
from django.test import TestCase, TransactionTestCase
from django.utils import timezone
from trading.models import TradingAccount
from .models import PlatformControl, ExecutionCommand, CommandBatch
from .services import request_simulation, acquire_lease, begin_dispatch, acknowledge, resolve_simulated_flat
from .fake import FakeBroker, run_fake


@override_settings(REQUIRE_ROOT_MFA=False)
@override_settings(REQUIRE_VERIFIED_EMAIL=False)
class OperationTests(TestCase):
    def setUp(self):
        User=get_user_model()
        self.root=User.objects.create_superuser('root','root@example.test')
        self.user=User.objects.create_user('customer','customer@example.test')
        self.a=TradingAccount.objects.create(owner=self.user,label='Account A',broker='Fixture',server='Fixture',masked_login='***1')
        self.b=TradingAccount.objects.create(owner=self.user,label='Account B',broker='Fixture',server='Fixture',masked_login='***2')
        self.worker=uuid.uuid4()

    def batch(self):
        return request_simulation(self.root,uuid.uuid4(),'close_all','Fixture acceptance')[0]

    def execute(self, command, mode='ok'):
        account=command.account
        lease=acquire_lease(account,self.worker)
        broker=FakeBroker(str(account.pk),positions={'bot':{'origin':'bot'},'manual':{'origin':'manual'}},pending={'pending':{}},mode=mode)
        return run_fake(command.pk,self.worker,lease.epoch,broker),broker,lease

    def test_global_simulation_deduplicates_without_changing_live_state(self):
        PlatformControl.objects.create(pk=1,entries_blocked=False)
        key=uuid.uuid4()
        first,created=request_simulation(self.root,key,'close_all','Test')
        second,created2=request_simulation(self.root,key,'close_all','Test')
        self.assertTrue(created);self.assertFalse(created2);self.assertEqual(first.pk,second.pk)
        self.assertEqual(first.commands.count(),2)
        self.assertFalse(PlatformControl.objects.get(pk=1).entries_blocked)
        self.assertEqual(PlatformControl.objects.get(pk=1).stop_epoch,0)
        with self.assertRaises(ValidationError):request_simulation(self.root,key,'close_all','Changed')

    def test_customer_staff_and_inactive_root_denied(self):
        self.user.is_staff=True;self.user.save()
        for actor in (self.user,self.root):
            if actor==self.root:actor.is_active=False
            with self.assertRaises(PermissionDenied):request_simulation(actor,uuid.uuid4(),'close_all','No')
        self.assertEqual(CommandBatch.objects.count(),0)

    def test_close_all_closes_manual_bot_and_pending_then_confirms_flat(self):
        command=self.batch().commands.get(account=self.a)
        result,broker,lease=self.execute(command)
        self.assertEqual(result.state,'acknowledged');self.assertEqual(result.result_snapshot,{'positions':0,'pending':0})
        self.assertEqual(broker.actions,['cancel_pending','close_positions'])
        self.assertEqual(broker.positions,{});self.assertEqual(broker.pending,{})
        run_fake(command.pk,self.worker,lease.epoch,broker)
        self.assertEqual(len(broker.actions),2)
        self.assertEqual(list(result.transitions.values_list('state',flat=True)),['queued','dispatching','acknowledged'])

    def test_one_account_failure_does_not_stop_another(self):
        batch=self.batch()
        failed,_,_=self.execute(batch.commands.get(account=self.a),'reject')
        passed,_,_=self.execute(batch.commands.get(account=self.b))
        self.assertEqual(failed.state,'failed');self.assertEqual(passed.state,'acknowledged')

    def test_unknown_ack_does_not_resend_and_requires_reconciliation(self):
        command=self.batch().commands.get(account=self.a)
        result,broker,lease=self.execute(command,'lost_ack')
        self.assertEqual(result.state,'uncertain');self.assertEqual(broker.positions,{})
        run_fake(command.pk,self.worker,lease.epoch,broker);self.assertEqual(len(broker.actions),2)
        next_command=self.batch().commands.get(account=self.a)
        with self.assertRaises(ValidationError):run_fake(next_command.pk,self.worker,lease.epoch,broker)
        resolved=resolve_simulated_flat(command.pk,self.worker,lease.epoch,{'positions':0,'pending':0})
        self.assertEqual(resolved.result_code,'SIMULATION_RECONCILED_FLAT')
        self.assertEqual(len(broker.actions),2)

    def test_nonflat_reconciliation_cannot_claim_success(self):
        command=self.batch().commands.get(account=self.a)
        result,broker,lease=self.execute(command,'late_fill')
        self.assertEqual(result.state,'uncertain');self.assertEqual(result.result_code,'SIMULATION_NOT_FLAT')
        with self.assertRaises(ValidationError):resolve_simulated_flat(command.pk,self.worker,lease.epoch,{'positions':1,'pending':0})

    def test_crash_after_action_is_uncertain(self):
        result,broker,_=self.execute(self.batch().commands.get(account=self.a),'crash')
        self.assertEqual(result.state,'uncertain');self.assertEqual(result.result_code,'SIMULATION_WORKER_EXCEPTION')

    def test_live_adapter_or_wrong_account_cannot_enter_fake_runner(self):
        command=self.batch().commands.get(account=self.a);lease=acquire_lease(self.a,self.worker)
        class NotAFake(FakeBroker):pass
        for broker in (NotAFake(str(self.a.pk)),FakeBroker(str(self.b.pk)),object()):
            with self.assertRaises(ValidationError):run_fake(command.pk,self.worker,lease.epoch,broker)
        command.refresh_from_db();self.assertEqual(command.state,'queued')

    def test_exclusive_lease_and_expired_token_rejected(self):
        now=timezone.now();first=acquire_lease(self.a,self.worker,at=now)
        with self.assertRaises(ValidationError):acquire_lease(self.a,uuid.uuid4(),at=now)
        next_worker=uuid.uuid4();second=acquire_lease(self.a,next_worker,at=now+timedelta(seconds=31))
        self.assertGreater(second.epoch,first.epoch)
        command=self.batch().commands.get(account=self.a)
        with self.assertRaises(ValidationError):begin_dispatch(command.pk,self.worker,first.epoch,at=now+timedelta(seconds=31))

    def test_crashed_dispatch_transitions_to_uncertain_on_takeover(self):
        command=self.batch().commands.get(account=self.a);now=timezone.now()
        lease=acquire_lease(self.a,self.worker,at=now)
        begin_dispatch(command.pk,self.worker,lease.epoch,at=now)
        new_worker=uuid.uuid4();acquire_lease(self.a,new_worker,at=now+timedelta(seconds=31))
        command.refresh_from_db();self.assertEqual(command.state,'uncertain')
        self.assertEqual(command.result_code,'LEASE_EXPIRED_AFTER_DISPATCH')
        with self.assertRaises(ValidationError):acknowledge(command.pk,self.worker,lease.epoch,'acknowledged','SIMULATION_FLAT_CONFIRMED',snapshot={'positions':0,'pending':0})

    def test_reconcile_snapshot_does_not_close_or_clear_stop_latch(self):
        PlatformControl.objects.create(pk=1,entries_blocked=True)
        self.batch()
        batch,_=request_simulation(self.root,uuid.uuid4(),'reconcile','Inspect only',self.a)
        result,broker,_=self.execute(batch.commands.get())
        self.assertEqual(result.result_snapshot,{'positions':2,'pending':1})
        self.assertEqual(broker.actions,[]);self.assertTrue(PlatformControl.objects.get(pk=1).entries_blocked)

    def test_acknowledgement_requires_matching_intent_and_truthful_snapshot(self):
        command=self.batch().commands.get(account=self.a);lease=acquire_lease(self.a,self.worker)
        with self.assertRaises(ValidationError):acknowledge(command.pk,self.worker,lease.epoch,'acknowledged','SIMULATION_FLAT_CONFIRMED',snapshot={'positions':0,'pending':0})
        begin_dispatch(command.pk,self.worker,lease.epoch)
        with self.assertRaises(ValidationError):acknowledge(command.pk,self.worker,lease.epoch,'acknowledged','SIMULATION_FLAT_CONFIRMED',snapshot={'positions':1,'pending':0})
        with self.assertRaises(ValidationError):acknowledge(command.pk,self.worker,lease.epoch,'acknowledged','SIMULATION_FLAT_CONFIRMED')

    def test_root_history_read_only_and_customer_denied(self):
        self.batch();self.client.force_login(self.user)
        self.assertEqual(self.client.get('/api/v1/root/commands/').status_code,403)
        self.client.force_login(self.root)
        response=self.client.get('/api/v1/root/commands/')
        self.assertEqual(len(response.json()['commands']),2)
        self.assertFalse(response.json()['controls_enabled']);self.assertIn('no-store',response['Cache-Control'])
        self.assertEqual(self.client.post('/api/v1/root/commands/',{},content_type='application/json').status_code,503)
        self.assertEqual(CommandBatch.objects.count(),1)


@override_settings(REQUIRE_ROOT_MFA=False)
@override_settings(REQUIRE_VERIFIED_EMAIL=False)
class CommandRaceTests(TransactionTestCase):
    def test_duplicate_root_batches_create_only_one_account_command(self):
        root=get_user_model().objects.create_superuser('root','root@example.test')
        TradingAccount.objects.create(owner=root,label='Fixture',broker='Fixture',server='Fixture',masked_login='***1')
        key=uuid.uuid4()
        def submit(_):
            close_old_connections()
            try:return request_simulation(root,key,'close_all','Race')[1]
            finally:close_old_connections()
        with ThreadPoolExecutor(max_workers=4) as pool:results=list(pool.map(submit,range(4)))
        self.assertEqual(sum(results),1);self.assertEqual(ExecutionCommand.objects.count(),1)
