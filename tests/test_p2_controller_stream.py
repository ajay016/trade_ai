"""Whole receive loop/supervisor/native-adapter sequences; external APIs are fake."""
import asyncio
from dataclasses import replace
import json
import os
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

import test_p2_stop_distance as fixtures
from trading_app.p2.demo.run_control import supervise
from trading_app.p2.schemas import CaptureMode
from trading_app.p2.storage.journal import atomic_json
from trading_app.p2.telegram_gateway.recorder_source import HistoryPage, RetryableSourceError


class Stream:
    """Deliver at poll boundaries, including reconnect history and queued batches."""
    def __init__(self, fixture, steps):
        self.f, self.steps = fixture, list(steps)
        self.index = self.connects = self.closes = 0
        self.trace = []
        self.history_events = ()
        self.history_delivered = False

    async def connect(self):
        self.connects += 1

    async def close(self):
        self.closes += 1

    async def health(self):
        pass

    async def verify(self, chat, ids):
        return (), []

    async def history(self, chat, before, limit):
        events = self.history_events if self.connects > 1 and not self.history_delivered else ()
        if events:
            self.history_delivered = True
        return HistoryPage(events, 0, True)

    def snapshot(self):
        f = self.f
        report = json.loads(f.c.report_path.read_text())
        self.trace.append(dict(after_step=self.index, entries=len(f.n.sends),
            management_calls=len(f.calls), positions=len(f.n.positions),
            state=report['state'], mode=report['mode'],
            halted=f.c.engine.read()['halted'], last_error=report.get('last_error'),
            decisions=[dict(message=r['observation']['message_id'],
                            outcome=r['demo_decision']['outcome'])
                       for r in f.f.journal.rows.values() if 'demo_decision' in r]))

    async def poll(self, timeout):
        await asyncio.sleep(0)
        if timeout < .01:  # Startup/reconnect drain does not manufacture live data.
            return ()
        self.snapshot()
        if self.index == len(self.steps):
            atomic_json(self.f.c.stop_path, {'requested_at': 'test-complete'})
            await asyncio.sleep(.01)
            return ()
        step = self.steps[self.index]
        self.index += 1
        return step() or ()


class ControllerStreamTests(TestCase):
    def setUp(self):
        fixture = fixtures.StopLifecycleTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.f = fixture.f
        self.f.c.expires_at = None
        self.f.c.retention_days = 36500  # Synthetic clock must not expire fixtures.
        self.f.c.stop_path = self.f.n.root/'stream-stop.json'
        self.saved = {}
        self.traces = []
        self.addCleanup(self.save_trace)

    def test_controller_reuses_one_broker_snapshot_in_reconciliation(self):
        self.f.emit('OPEN GOLD BUYS', 1)
        self.assertEqual(len(self.f.n.sends), 2)
        with patch.object(self.f.b, 'snapshot', wraps=self.f.b.snapshot) as snapshot:
            self.f.c.reconcile()
        snapshot.assert_called_once_with(require_fresh_quote=False, closed_proofs={})
        self.assertEqual(len(self.f.c.result['positions']), 2)
        self.assertEqual(len(self.f.n.sends), 2)

    def save_trace(self):
        if os.environ.get('P2_STREAM_RESULTS'):
            folder = Path(os.environ['P2_STREAM_RESULTS'])
            folder.mkdir(parents=True, exist_ok=True)
            (folder/(self._testMethodName+'.json')).write_text(
                json.dumps(self.traces, indent=2), encoding='utf-8')

    def message(self, mid, text, reply=None, before=None):
        def step():
            if before:
                before()
            event = self.f.event(text, mid, reply_to_message_id=reply)
            self.saved[mid] = event
            return (event,)
        return step

    def assert_state(self, entries, positions, *, healthy=True):
        f = self.f
        self.assertEqual(len(f.n.sends), entries, [
            (r['observation']['message_id'], r.get('demo_decision', {}).get('outcome'))
            for r in f.f.journal.rows.values()])
        self.assertEqual(len(f.n.positions), positions)
        self.assertEqual(f.c.engine.read()['halted'], not healthy)
        if healthy:
            self.assertIsNone(f.c.execution_error)

    def run_stream(self, steps, *, complete=True):
        f = self.f
        source = Stream(f, steps)
        f.c.source = source
        async def backoff(seconds):
            f.n.clock.sleep(seconds)
            f.m.raw.time_msc = int(f.n.clock.now().timestamp()*1000)
            await asyncio.sleep(0)
        f.c.sleep = backoff
        # Use the production async run + supervisor. Only transport and native
        # broker boundaries are fake; parsing, persistence and execution are real.
        try:
            asyncio.run(asyncio.wait_for(supervise(f.c, None), 45))
        finally:
            source.snapshot()
            self.traces.append(dict(steps=len(steps), consumed=source.index,
                connections=source.connects, source_closes=source.closes, trace=source.trace))
        self.assertGreater(source.closes, 0)
        if complete:
            self.assertEqual(source.index, len(steps))
            self.assertIsNone(f.c.execution_error)
            self.assertFalse(f.c.engine.read()['halted'])
        return source

    def price(self, bid, ask):
        self.f.m.raw.bid, self.f.m.raw.ask = bid, ask

    def test_rejected_sltp_recovers_and_full_consecutive_overlap_stream_continues(self):
        from types import SimpleNamespace
        f=self.f;original=f.m.order_send;rejected=[]
        def send(request):
            if request.get('action')==f.m.TRADE_ACTION_SLTP and not rejected:
                rejected.append(dict(request))
                return SimpleNamespace(retcode=10011)
            return original(request)
        def sleep(seconds):
            f.n.clock.sleep(seconds)
            f.m.raw.time_msc=int(f.n.clock.now().timestamp()*1000)
        f.m.order_send=send
        with patch('trading_app.p2.demo.native_broker.time.sleep',side_effect=sleep):
            self.test_three_consecutive_groups_overlap_details_sl_tp_closes_and_restart()
        self.assertEqual(len(rejected),1)

    def test_runner_retry_pending_allows_opposite_entry_then_recovers_and_closes(self):
        from types import SimpleNamespace
        f=self.f;original=f.m.order_send;reject=[False];rejected=[]
        def send(request):
            if request.get('action')==f.m.TRADE_ACTION_SLTP and reject[0]:
                rejected.append(dict(request));return SimpleNamespace(retcode=10011)
            return original(request)
        def sleep(seconds):
            f.n.clock.sleep(seconds)
            f.m.raw.time_msc=int(f.n.clock.now().timestamp()*1000)
        def tp1():
            reject[0]=True
            self.price(3011,3011.2)
            f.n.close(0,5);f.n.deals[-1].reason=5
            sleep(6)
        def recover():
            reject[0]=False;sleep(6)
        def protected():
            buy=next(p for p in f.n.positions if p.type==f.m.ORDER_TYPE_BUY)
            self.assertEqual(buy.sl,buy.price_open)
        f.m.order_send=send
        with patch('trading_app.p2.demo.native_broker.time.sleep',side_effect=sleep):
            self.run_stream([
                self.message(1,'OPEN GOLD BUYS'),
                self.message(2,'NEW TRADE IDEA\nBUY GOLD @ 3001\nTP1: 3010\nTP2: 3020\nSL: 2981\n'
                             'Trade accordingly and only trade with money you can afford to LOSE',1),
                tp1,lambda:self.assert_state(2,1),
                self.message(3,'OPEN GOLD SELLS'),lambda:self.assert_state(4,3),
                recover,protected,
                self.message(4,'Close TP2 here',2),lambda:self.assert_state(4,2),
                self.message(5,'Close this here',3),lambda:self.assert_state(4,0),
                self.message(6,'OPEN GOLD SELLS'),lambda:self.assert_state(6,2)])
        self.assertGreaterEqual(len(rejected),3)

    def test_three_consecutive_groups_overlap_details_sl_tp_closes_and_restart(self):
        f = self.f
        steps = [
            self.message(1, 'OPEN GOLD BUYS'),
            self.message(2, 'NEW TRADE IDEA\nBUY GOLD @ 3001\nTP1: 3010\nTP2: 3020\nSL: 2981\n'
                         'Trade accordingly and only trade with money you can afford to LOSE', 1),
            self.message(3, 'OPEN EXTRA GOLD BUYS', 2),
            lambda: self.assert_state(4, 4),
            self.message(4, 'Move TP2 to 3030', 2),
            self.message(5, 'Move SL to 3003', 3, lambda: self.price(3007, 3007.2)),
            self.message(6, 'Close TP1 here and move SL to entry', 2),
            lambda: self.assert_state(4, 3),
            self.message(7, 'Close TP2 here', 2),
            self.message(8, 'Close this here', 3),
            lambda: self.assert_state(4, 0),
            self.message(9, 'OPEN GOLD SELLS'),
            lambda: self.assert_state(6, 2),
            self.message(10, 'Close TP1 here and move SL to entry', 9,
                         lambda: self.price(3003, 3003.2)),
            self.message(11, 'Close TP2 here', 9),
            lambda: self.assert_state(6, 0)]
        self.run_stream(steps)
        self.assertTrue(any(c.get('tp') == 3030 for c in f.calls))
        # A new supervisor/controller uses the same durable journals.
        f.c = f.f.make_controller()
        f.c.expires_at = None
        f.c.retention_days = 36500
        f.c.stop_path = f.n.root/'second-stop.json'
        self.run_stream([lambda: (self.saved[1], self.saved[3], self.saved[9]),
                         lambda: self.assert_state(6, 0),
                         self.message(12, 'OPEN GOLD SELLS'),
                         lambda: self.assert_state(8, 2)])

    def test_unscoped_extra_details_close_alias_and_next_signal(self):
        f=self.f
        original={}
        def remember():
            original.update({p.identifier:(p.sl,p.tp) for p in f.n.positions})
        def untouched():
            self.assertEqual({p.identifier:(p.sl,p.tp) for p in f.n.positions
                              if p.identifier in original},original)
        self.run_stream([
            self.message(1,'OPEN NEW GOLD SELLS'),remember,
            self.message(2,'OPEN EXTRA GOLD SELLSSS'),
            self.message(3,'NEW TRADE IDEA\nSELL GOLD @ 3000\nTP1: 2996\nTP2: 2990\nSL: 3018\n'
                         'Trade accordingly and only trade with money you can afford to LOSE'),
            lambda:self.assert_state(4,4),untouched,
            self.message(4,'Close this here',3),
            lambda:self.assert_state(4,2),untouched,
            self.message(5,'OPEN NEW GOLD SELLS'),
            lambda:self.assert_state(6,4)])
        self.assertEqual(f.decision(3)['outcome'],'PROVISIONAL_DETAILS_UPDATED')

    def test_skipped_entry_extra_details_management_and_next_extra_in_receive_loop(self):
        f=self.f;older={}
        def remember():
            older.update({p.identifier:(p.sl,p.tp) for p in f.n.positions})
        def untouched():
            self.assertEqual({p.identifier:(p.sl,p.tp) for p in f.n.positions
                              if p.identifier in older},older)
        def duplicate():
            return (self.saved[3],)
        self.run_stream([
            self.message(1,'NEW TRADE IDEA\nSELL GOLD @ 3000\nTP1: 2996\nTP2: 2990\nSL: 3018\n'
                         'Trade accordingly and only trade with money you can afford to LOSE'),remember,
            self.message(2,'NEW TRADE IDEA\nSELL GOLD @ 3010\nTP1: 3006\nTP2: 3000\nSL: 3028\n'
                         'Trade accordingly and only trade with money you can afford to LOSE'),
            lambda:self.assert_state(2,2),
            self.message(3,'OPEN EXTRA GOLD SELLS.'),duplicate,
            lambda:self.assert_state(4,4),
            self.message(4,'NEW TRADE IDEA\nSELL GOLD @ 3000\nTP1: 2996\nTP2: 2990\nSL: 3018\n'
                         'Trade accordingly and only trade with money you can afford to LOSE'),
            self.message(5,'Move TP2 to 2985',4),
            self.message(6,'Move SL to 3015',4),untouched,
            self.message(7,'Close this here',2),
            lambda:self.assert_state(4,4),
            self.message(8,'Close TP1 here and move SL to entry',4,
                         lambda:self.price(2995,2995.2)),
            lambda:self.assert_state(4,3),untouched,
            self.message(9,'Close TP2 here',4),
            lambda:self.assert_state(4,2),untouched,
            self.message(10,'OPEN EXTRA GOLD SELLS'),
            lambda:self.assert_state(6,4),
            self.message(11,'OPEN EXTRA GOLD SELLS'),
            lambda:self.assert_state(6,4)])
        self.assertEqual(f.decision(4)['outcome'],'PROVISIONAL_DETAILS_UPDATED')
        self.assertEqual(f.decision(11)['outcome'],'P2_GROUP_COUNT_LIMIT')

    def test_queued_batch_close_before_next_entry_and_capacity_rejection(self):
        f = self.f
        def batch():
            return tuple(self.message(mid, body, reply)()[0] for mid, body, reply in [
                (3, 'OPEN GOLD SELLS', None), (4, 'Close this here', 1),
                (5, 'OPEN GOLD SELLS', None)])
        self.run_stream([self.message(1, 'OPEN GOLD SELLS'),
                         self.message(2, 'OPEN EXTRA GOLD SELLS', 1),
                         batch, lambda: self.assert_state(6, 4),
                         self.message(6, 'Close this here', 2),
                         self.message(7, 'Close this here', 5),
                         lambda: self.assert_state(6, 0)])
        self.assertEqual(f.decision(3)['outcome'], 'P2_GROUP_COUNT_LIMIT')

    def test_queued_close_received_before_fill_is_not_applied_to_future_position(self):
        # An entry and its close both arrived before we could fill the entry.
        # This is deliberately different from a close for an already-open trade.
        def batch():
            return (self.message(1, 'OPEN GOLD SELLS')()[0],
                    self.message(2, 'Close this here', 1)()[0])
        self.run_stream([batch, lambda: self.assert_state(2, 2),
                         self.message(3, 'Close this here', 1),
                         lambda: self.assert_state(2, 0),
                         self.message(4, 'OPEN GOLD SELLS'),
                         lambda: self.assert_state(4, 2)])
        self.assertEqual(self.f.decision(2)['outcome'], 'MANAGEMENT_PARTIAL_OR_BLOCKED')

    def test_partial_later_close_does_not_release_full_close_dependency(self):
        def batch():
            return (self.message(1, 'OPEN GOLD SELLS')()[0],
                    self.message(2, 'Close this here', 1)()[0])
        self.run_stream([batch,
                         self.message(3, 'Close TP1 here', 1, lambda: self.price(2997, 2997.2)),
                         self.message(4, 'OPEN GOLD SELLS'),
                         lambda: self.assert_state(2, 1)])
        self.assertEqual(self.f.decision(4)['outcome'], 'P2_ENTRY_PRIOR_CLOSE_NOT_CONFIRMED')

    def test_unrelated_later_close_does_not_release_full_close_dependency(self):
        def batch():
            return (self.message(1, 'OPEN GOLD SELLS')()[0],
                    self.message(2, 'Close this here', 1)()[0])
        self.run_stream([self.message(10, 'OPEN GOLD BUYS'), batch,
                         self.message(3, 'Close this here', 10),
                         self.message(4, 'OPEN GOLD SELLS'),
                         lambda: self.assert_state(4, 2)])
        self.assertEqual(self.f.decision(4)['outcome'], 'P2_ENTRY_PRIOR_CLOSE_NOT_CONFIRMED')

    def test_stale_quote_and_oversized_stop_skip_then_fresh_signal_executes(self):
        f = self.f
        def stale():
            events = self.message(1, 'OPEN GOLD SELLS')()
            f.n.clock.sleep(5)
            return events
        self.run_stream([
            stale, lambda: self.assert_state(0, 0),
            self.message(2, 'NEW TRADE IDEA\nSELL GOLD @ 3000.8\nTP1: 2995\nTP2: 2990\nSL: 3031\n'
                         'Trade accordingly and only trade with money you can afford to LOSE'),
            lambda: self.assert_state(0, 0),
            self.message(3, 'OPEN GOLD SELLS'),
            lambda: self.assert_state(2, 2)])

    def test_telegram_disconnect_recovers_without_replaying_history_as_orders(self):
        def disconnect():
            f = self.f
            f.c.source.history_events = (
                replace(self.saved[1], capture_mode=CaptureMode.BACKFILL),
                replace(f.event('OPEN GOLD SELLS', 20), capture_mode=CaptureMode.BACKFILL))
            raise RetryableSourceError()
        source = self.run_stream([
            self.message(1, 'OPEN GOLD SELLS'), disconnect,
            lambda: self.assert_state(2, 2),
            self.message(2, 'Close this here', 1),
            self.message(3, 'OPEN GOLD SELLS'),
            lambda: self.assert_state(4, 2)])
        self.assertEqual(source.connects, 2)
        self.assertTrue(source.history_delivered)

    def test_transient_history_failure_after_fill_continues_to_next_signal(self):
        f = self.f
        lookup = f.m.history_deals_get
        failures = []
        def history(*args, **kwargs):
            if len(f.n.sends) == 1 and len(failures) < 2:
                failures.append(True)
                return None
            return lookup(*args, **kwargs)
        with patch.object(f.m, 'history_deals_get', side_effect=history):
            self.run_stream([self.message(1, 'OPEN GOLD SELLS'),
                             self.message(2, 'Close this here', 1),
                             self.message(3, 'OPEN GOLD SELLS'),
                             lambda: self.assert_state(4, 2)])
        self.assertEqual(len(failures), 2)

    def test_tp_closes_during_snapshot_then_management_overlap_and_next_signal(self):
        f = self.f
        original = f.b._snapshot_once
        fired = []
        enabled = []
        def snapshot(**kwargs):
            if not enabled or fired:
                return original(**kwargs)
            evidence = f.b.evidence
            def close_during_read(request, **kwargs):
                if not fired:
                    fired.append(True)
                    f.n.close(0, 6)
                return evidence(request, **kwargs)
            with patch.object(f.b, 'evidence', side_effect=close_during_read):
                return original(**kwargs)
        with patch.object(f.b, '_snapshot_once', side_effect=snapshot):
            self.run_stream([
                self.message(1, 'OPEN GOLD BUYS'),
                lambda: enabled.append(True) and None,
                self.message(2, 'Move SL to entry', 1, lambda: self.price(3007, 3007.2)),
                lambda: self.assert_state(2, 1),
                self.message(3, 'OPEN EXTRA GOLD BUYS', 1),
                lambda: self.assert_state(4, 3),
                self.message(4, 'Move TP2 to 3030', 1),
                self.message(5, 'Close TP2 here', 1),
                self.message(6, 'Close this here', 3),
                lambda: self.assert_state(4, 0),
                self.message(7, 'OPEN GOLD SELLS'),
                lambda: self.assert_state(6, 2)])
        self.assertEqual(len(fired), 1)
        self.assertEqual(f.b.last_snapshot_diagnostics['outcome'], 'RECOVERED')
        self.assertTrue(any(call.get('tp') == 3030 for call in f.calls))

    def test_monitor_account_outage_recovers_then_management_and_entry(self):
        f = self.f
        account = f.m.account_info
        def outage():
            f.n.clock.sleep(6)
            f.m.account_info = lambda: None
        def restore():
            self.assertEqual(json.loads(f.c.report_path.read_text())['mode'], 'WAITING_FOR_MT5')
            f.m.account_info = account
            f.n.clock.sleep(6)
            f.m.raw.time_msc = int(f.n.clock.now().timestamp()*1000)
        self.run_stream([self.message(1, 'OPEN GOLD SELLS'), outage, restore,
                         self.message(2, 'Close this here', 1),
                         self.message(3, 'OPEN GOLD SELLS'),
                         lambda: self.assert_state(4, 2)])

    def test_quote_changes_between_allocations_then_next_group(self):
        f = self.f
        check = f.b.check
        rejected = []
        def moving(request):
            if len(f.n.sends) == 1 and len(rejected) < 2:
                rejected.append(True)
                raise ValueError('P2_DEMO_PRICE_MOVED_RECHECK_REQUIRED')
            return check(request)
        with patch.object(f.b, 'check', side_effect=moving):
            self.run_stream([self.message(1, 'OPEN GOLD SELLS'),
                             self.message(2, 'Close this here', 1),
                             self.message(3, 'OPEN GOLD SELLS'),
                             lambda: self.assert_state(4, 2)])
        self.assertEqual(len(rejected), 2)

    def test_uncertain_second_fill_pauses_execution_and_never_sends_third(self):
        f = self.f
        f.n.behaviors = ['filled', 'lost_ack']
        self.run_stream([self.message(1, 'OPEN GOLD SELLS'),
                         self.message(2, 'OPEN EXTRA GOLD SELLS', 1)], complete=False)
        self.assert_state(2, 2, healthy=False)
        self.assertIsNotNone(f.c.execution_error)
        self.assertTrue(f.b.engine_path.with_suffix('.stop').exists())

    def test_lost_close_ack_with_broker_proof_continues_without_duplicate_close(self):
        f = self.f
        def lose_ack():
            f.behavior = 'lost'
            self.price(2998, 2998.2)  # short runner can protect entry after TP1
        self.run_stream([self.message(1, 'OPEN GOLD SELLS'),
                         self.message(2, 'Close TP1 here', 1, lose_ack),
                         self.message(3, 'OPEN GOLD SELLS')], complete=False)
        self.assert_state(4, 3)
        self.assertEqual(sum(r['action'] != f.m.TRADE_ACTION_SLTP for r in f.calls), 1)
        self.assertEqual(sum(r['action'] == f.m.TRADE_ACTION_SLTP for r in f.calls), 1)
        from trading_app.p2.demo.management_execution import read
        self.assertTrue(all(a['status']=='CONFIRMED' for a in read(f.b)['actions'].values()))
        self.assertEqual(len(f.calls),len({(r['position'],r['action']) for r in f.calls}))

    def test_lost_sl_ack_with_broker_proof_continues_without_resending(self):
        f = self.f
        def lose_ack():
            f.behavior = 'lost'
        self.run_stream([self.message(1, 'OPEN GOLD SELLS'),
                         self.message(2, 'Move SL to 3018', 1, lose_ack),
                         self.message(3, 'OPEN GOLD SELLS')], complete=False)
        self.assert_state(4, 4)
        self.assertEqual(len(f.calls), 2)  # Both allocations, once each.
        from trading_app.p2.demo.management_execution import read
        self.assertTrue(all(a['status']=='CONFIRMED' for a in read(f.b)['actions'].values()))
        self.assertEqual(len(f.calls),len({(r['position'],r['action']) for r in f.calls}))

    def test_unproved_management_timeout_is_not_treated_as_confirmed(self):
        f=self.f
        original=f.m.order_send
        calls=[]
        def timeout(request):
            if 'position' in request:
                calls.append(dict(request))
                raise TimeoutError('No effect and no acknowledgement')
            return original(request)
        def lose_unproved_ack():f.m.order_send=timeout
        self.run_stream([self.message(1,'OPEN GOLD SELLS'),
                         self.message(2,'Close TP1 here',1,lose_unproved_ack),
                         self.message(3,'OPEN GOLD SELLS')],complete=False)
        self.assert_state(2,2,healthy=False)
        self.assertEqual(len(calls),1)

    def test_journal_write_failure_never_sends_new_orders(self):
        f = self.f
        commit = f.f.journal.commit
        def failure(events, *args):
            if any(e.message_id == 3 for e in events):
                raise OSError('injected journal write failure')
            return commit(events, *args)
        with patch.object(f.f.journal, 'commit', side_effect=failure):
            with self.assertRaisesRegex(OSError, 'journal write failure'):
                self.run_stream([self.message(1, 'OPEN GOLD SELLS'),
                                 self.message(2, 'Close this here', 1),
                                 self.message(3, 'OPEN GOLD SELLS')], complete=False)
        self.assertEqual(len(f.n.sends), 2)
        self.assertFalse(f.n.positions)
        self.assertGreater(f.c.source.closes, 0)
