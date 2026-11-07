"""Pre-send timing races with real adapter/journals and a fake MT5 boundary."""
from datetime import timedelta
from unittest import TestCase
from unittest.mock import patch

import test_p2_management_execution as fixtures
from trading_app.p2.demo.management_execution import (
    ManagementPreflightRejected, path, read, protect_runner,
)
from trading_app.p2.storage.journal import atomic_json


class UnsentManagementTests(TestCase):
    def setUp(self):
        self.f=fixtures.ManagementExecutionTests();self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.b,self.c,self.m=self.f.b,self.f.c,self.f.m
        self.clock=self.f.f.f.clock
        self.m.raw.time_msc=int(self.clock.now().timestamp()*1000)

    def advance(self,seconds,fresh=True):
        self.clock.sleep(seconds)
        if fresh:self.m.raw.time_msc=int(self.clock.now().timestamp()*1000)

    def delayed_intent(self,delay,*,limit=1,fail_proof=False):
        count=[]
        def write(file,value):
            actions=value.get('actions',{})
            if fail_proof and any(a['status'].startswith('NOT_SENT') for a in actions.values()):
                raise OSError('injected unsent proof storage failure')
            atomic_json(file,value)
            if (file==path(self.b) and len(count)<limit
                    and any(a['status']=='ATTEMPTED' for a in actions.values())):
                count.append(1);self.advance(delay)
        return patch('trading_app.p2.demo.native_broker.atomic_json',side_effect=write)

    def assert_healthy(self):
        self.assertFalse(self.b.engine_path.with_suffix('.stop').exists())
        self.assertFalse(self.c.engine.read()['halted'])

    def test_expired_after_intent_is_durable_unsent_not_attempted(self):
        with self.delayed_intent(11):
            with self.assertRaisesRegex(ManagementPreflightRejected,'P2_MANAGEMENT_EXPIRED'):
                self.f.direct(dict(action='MOVE_SL_TO_ENTRY',allocation=2))
        action=read(self.b)['actions']['x']
        self.assertEqual(action['status'],'NOT_SENT_EXPIRED')
        self.assertEqual(action['send_count'],0)
        self.assertFalse(action['unsent_checks'][0]['native_send_attempted'])
        self.assertEqual(self.f.calls,[])
        self.assert_healthy();self.c.reconcile()

    def test_stale_after_intent_rebuilds_and_sends_once(self):
        with self.delayed_intent(float(self.b.settings.max_quote_age_seconds)+.1):
            self.assertEqual(self.f.direct(dict(action='AMEND_TP',allocation=2,price='3025')),'CONFIRMED')
        action=read(self.b)['actions']['x']
        self.assertEqual(action['send_count'],1)
        self.assertEqual(len(action['unsent_checks']),1)
        self.assertEqual(len(self.f.calls),1)
        self.assertEqual(self.f.calls[0]['tp'],3025)
        self.assert_healthy()

    def test_stale_after_order_check_is_retried_without_fake_attempt(self):
        original=self.m.order_check;checks=[]
        def check(request):
            value=original(request)
            if request['action']==6 and not checks:
                checks.append(1);self.advance(float(self.b.settings.max_quote_age_seconds)+.1)
            return value
        with patch.object(self.m,'order_check',side_effect=check):
            self.assertEqual(self.f.direct(dict(action='MOVE_SL_TO_ENTRY',allocation=2)),'CONFIRMED')
        self.assertEqual(read(self.b)['actions']['x']['send_count'],1)
        self.assertEqual(len(self.f.calls),1);self.assert_healthy()

    def test_stale_snapshot_read_recovers_before_any_send_intent(self):
        original=self.b.snapshot;reads=[]
        def snapshot(*args,**kw):
            reads.append(1)
            if len(reads)==1:raise ValueError('P2_DEMO_STALE_QUOTE')
            return original(*args,**kw)
        with patch.object(self.b,'snapshot',side_effect=snapshot):
            self.assertEqual(self.f.direct(dict(action='MOVE_SL_TO_ENTRY',allocation=2)),'CONFIRMED')
        self.assertEqual(len(self.f.calls),1);self.assert_healthy()

    def test_frozen_stale_snapshot_does_not_pause_runner(self):
        self.f.f.f.close(0,5);self.f.f.f.deals[-1].reason=5
        self.c.reconcile()
        with patch.object(self.b,'snapshot',side_effect=ValueError('P2_DEMO_STALE_QUOTE')) as poll:
            protect_runner(self.c)
        self.assertEqual(poll.call_count,3)
        self.assertEqual(self.f.calls,[]);self.assert_healthy()
        protect_runner(self.c)
        self.assertEqual(len(self.f.calls),1)

    def test_repeated_staleness_is_bounded_and_next_instruction_works(self):
        with self.delayed_intent(float(self.b.settings.max_quote_age_seconds)+.1,limit=3):
            with self.assertRaisesRegex(ManagementPreflightRejected,'P2_MANAGEMENT_QUOTE_STALE'):
                self.f.direct(dict(action='AMEND_TP',allocation=2,price='3025'))
        action=read(self.b)['actions']['x']
        self.assertEqual(action['status'],'NOT_SENT_QUOTE_STALE')
        self.assertEqual(action['send_count'],0)
        self.assertEqual(len(action['unsent_checks']),3)
        self.assertEqual(self.f.calls,[]);self.assert_healthy()
        self.assertEqual(self.f.direct(dict(action='MOVE_SL_TO_ENTRY',allocation=2),'new'),'CONFIRMED')
        # The later instruction supersedes a stale old one; never undo it.
        self.assertEqual(self.f.direct(dict(action='AMEND_TP',allocation=2,price='3025')),'SUPERSEDED_UPDATE')
        self.assertEqual(len(self.f.calls),1)

    def test_expired_deadline_is_never_extended_by_stale_retry(self):
        deadline=(self.clock.now()+timedelta(seconds=3)).isoformat()
        self.c.arm()
        with self.delayed_intent(4):
            with self.assertRaisesRegex(ManagementPreflightRejected,'P2_MANAGEMENT_EXPIRED'):
                self.b.manage(self.f.requests[2],dict(action='MOVE_SL_TO_ENTRY',allocation=2),'x',deadline)
        with self.assertRaisesRegex(ManagementPreflightRejected,'P2_MANAGEMENT_EXPIRED'):
            self.b.manage(self.f.requests[2],dict(action='MOVE_SL_TO_ENTRY',allocation=2),'x',deadline)
        self.assertEqual(self.f.calls,[]);self.assert_healthy()

    def test_unsent_proof_write_failure_remains_blocked(self):
        with self.delayed_intent(11,fail_proof=True):
            with self.assertRaises(OSError):
                self.f.direct(dict(action='MOVE_SL_TO_ENTRY',allocation=2))
        self.assertEqual(read(self.b)['actions']['x']['status'],'ATTEMPTED')
        self.assertEqual(self.f.calls,[])
        self.assertTrue(self.b.engine_path.with_suffix('.stop').exists())

    def test_same_named_error_after_send_never_gets_unsent_retry(self):
        calls=[]
        def send(request):
            calls.append(request)
            raise ManagementPreflightRejected('P2_MANAGEMENT_QUOTE_STALE')
        with patch.object(self.m,'order_send',side_effect=send):
            with self.assertRaisesRegex(ValueError,'P2_MANAGEMENT_UNCONFIRMED'):
                self.f.direct(dict(action='MOVE_SL_TO_ENTRY',allocation=2))
        self.assertEqual(len(calls),1)
        self.assertEqual(read(self.b)['actions']['x']['status'],'ATTEMPTED')
        self.assertTrue(self.b.engine_path.with_suffix('.stop').exists())

    def test_old_uncertain_intent_is_not_reclassified_when_expired(self):
        # Unlike a lost response with a visible effect, this send has no proof either way.
        with patch.object(self.m,'order_send',side_effect=TimeoutError('unknown outcome')) as sender:
            with self.assertRaisesRegex(ValueError,'P2_MANAGEMENT_UNCONFIRMED'):
                self.f.direct(dict(action='MOVE_SL_TO_ENTRY',allocation=2))
            sender.assert_called_once()
        # A missing response cannot prove no send; persistence keeps its history.
        action=read(self.b)['actions']['x']
        self.assertEqual(action['status'],'ATTEMPTED')
        self.assertNotIn('unsent_checks',action)
        self.assertEqual(action['send_count'],1)

    def test_runner_can_retry_next_monitor_after_known_unsent_expiry(self):
        self.f.f.f.close(0,5);self.f.f.f.deals[-1].reason=5
        self.c.reconcile()
        with self.delayed_intent(11):protect_runner(self.c)
        self.assertEqual(self.f.calls,[]);self.assert_healthy()
        protect_runner(self.c)
        self.assertEqual(len(self.f.calls),1)
        runner=self.f.f.f.positions[0]
        self.assertEqual(runner.sl,runner.price_open)

    def test_stale_retry_cannot_retarget_a_changed_position(self):
        original=self.b._manage_once;first=[True]
        def once(*args):
            try:return original(*args)
            except ManagementPreflightRejected:
                if first[0]:
                    first[0]=False;self.f.f.f.positions[1].sl=2991
                raise
        with patch.object(self.b,'_manage_once',side_effect=once),self.delayed_intent(2.1):
            with self.assertRaisesRegex(ValueError,'P2_MANAGEMENT_RETRY_POSITION_CHANGED'):
                self.f.direct(dict(action='MOVE_SL_TO_ENTRY',allocation=2))
        self.assertEqual(self.f.calls,[])
