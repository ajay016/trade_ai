"""Controller-to-native integration using invented messages and broker effects."""
from dataclasses import replace
from unittest import TestCase
from unittest.mock import patch

import test_p2_management_execution as fixtures
from trading_app.p2.demo.management_execution import read, refresh
from trading_app.p2.demo.workflow_execution import process
from trading_app.p2.schemas import CaptureMode


class WorkflowExecutionTests(TestCase):
    def setUp(self):
        self.f=fixtures.ManagementExecutionTests();self.f.setUp();self.addCleanup(self.f.doCleanups)
        self.c=self.f.c;self.b=self.f.b;self.m=self.f.m

    def update(self,body,**kw):return self.f.update(body,**kw)

    def event_state(self):
        return next(v for v in read(self.b)['events'].values() if v.get('workflow_version'))

    def test_split_profit_annotation_closes_tp2(self):
        self.update('Close tp 2 here\n+ 100 pips\nProfit')
        self.assertEqual(len(self.f.calls),1)
        self.assertEqual(self.f.f.f.positions[0].tp,3010)
        self.assertEqual(self.event_state()['status'],'PROCESSED')

    def test_claim_plus_successful_amendment_is_not_reported_as_blocked(self):
        self.m.raw.bid=3007;self.m.raw.ask=3007.2
        self.update('TP1 hit\nMove SL to 3005')
        self.assertEqual(len(self.f.calls),2)
        self.assertEqual(self.event_state()['status'],'PROCESSED')
        self.assertIn('CONTEXT_OR_DEPENDENCY_ONLY',self.event_state()['outcomes'])
        refresh(self.b)
        self.assertEqual(self.event_state()['status'],'PROCESSED')
        self.assertEqual(len(self.f.calls),2)

    def test_claim_cannot_hide_rejected_amendment(self):
        self.update('TP1 hit\nMove SL to 2980')
        self.assertFalse(self.f.calls)
        self.assertEqual(self.event_state()['status'],'PARTIAL_OR_BLOCKED')
        refresh(self.b)
        self.assertEqual(self.event_state()['status'],'PARTIAL_OR_BLOCKED')

    def test_unexecuted_entry_clause_remains_a_reporting_blocker(self):
        from trading_app.p2.demo.workflow_execution import blocking_operations
        plan=dict(operations=[dict(targets=[],reason='CONTEXT_OR_DEPENDENCY_ONLY',operation=dict(action='PRECURSOR'))])
        self.assertTrue(blocking_operations(plan))

    def test_directional_basket_close_targets_both_owned_legs(self):
        positions = self.f.f.f.positions
        self.m.raw.bid, self.m.raw.ask = 2998, 2998.2
        self.assertTrue(all(p.sl < self.m.raw.bid < p.price_open for p in positions))
        self.update('Close gold buys with - 20 pips',reply_to_chat_id=None)
        self.assertEqual(len(self.f.calls),2)
        self.assertFalse(self.f.f.f.positions)
        self.assertEqual(list(self.event_state()['target_outcomes'].values()),['CONFIRMED','CONFIRMED'])

    def test_directional_amend_keeps_other_side_unselected(self):
        self.m.raw.bid=3007;self.m.raw.ask=3007.2
        e=replace(self.f.f.event(3),text='Move SL of gold sells back to entry\nMove gold buy stoplosses to 3005',reply_to_message_id=None)
        self.c.persist([e])
        self.assertEqual(len(self.f.calls),2)
        self.assertTrue(all(p.sl==3005 for p in self.f.f.f.positions))
        self.assertEqual(self.event_state()['status'],'PARTIAL_OR_BLOCKED')

    def test_risk_widening_remains_blocked(self):
        self.m.raw.bid=3007;self.m.raw.ask=3007.2
        self.update('Move gold buy stoplosses to 2980')
        self.assertFalse(self.f.calls)
        self.assertTrue(all('RISK_INCREASE' in v for v in self.event_state()['target_outcomes'].values()))

    def test_conflicting_stop_commands_do_not_send_either(self):
        self.update('Move SL to 3003\nMove SL to 3005')
        self.assertFalse(self.f.calls)
        row=next(r for r in self.c.journal.rows.values() if r['observation']['message_id']==3)
        self.assertEqual(row['demo_decision']['outcome'],'P2_WORKFLOW_CONFLICTING_TARGET_ACTIONS')

    def test_exact_stop_correction_uses_new_price_without_rewriting_old(self):
        self.m.raw.bid=3007;self.m.raw.ask=3007.2
        self.update('Move SL to 2980')
        self.assertFalse(self.f.calls)
        self.f.f.f.clock.sleep(1)
        self.m.raw.time_msc=int(self.c.clock().timestamp()*1000)
        self.update('I mean 3005* lol',mid=4)
        self.assertEqual(len(self.f.calls),2)
        self.assertTrue(all(p.sl==3005 for p in self.f.f.f.positions))
        events=list(read(self.b)['events'].values())
        self.assertEqual(len(events),2)
        self.assertTrue(any(e['status']=='PARTIAL_OR_BLOCKED' for e in events))

    def test_pending_conditional_instruction_does_not_close_now(self):
        self.update("If it didn't hit for you\nHold till 3015")
        self.update('And close there tp 1',mid=4)
        self.assertFalse(self.f.calls)

    def test_explicit_hedge_does_not_trigger_opposite_replacement(self):
        self.c.persist([replace(self.f.f.event(3),text='We gonna hedge')])
        self.f.f.f.clock.sleep(1)
        original=self.f.f.event(4)
        signal=replace(original,text=original.text.replace('BUY GOLD','SELL GOLD').replace('2990','3030').replace('3010','2990').replace('3020','2980'))
        self.c.persist([signal])
        self.assertFalse(self.f.calls)
        row=next(r for r in self.c.journal.rows.values() if r['observation']['message_id']==4)
        self.assertEqual(row['demo_decision']['outcome'],'P2_WORKFLOW_HEDGE_NOT_ENABLED')

    def test_crash_after_first_confirmed_close_no_replay_of_remaining_leg(self):
        with patch('trading_app.p2.demo.workflow_execution.record_outcome',side_effect=RuntimeError('injected crash')):
            e=self.update('Close this here')
        self.assertEqual(len(self.f.calls),1)
        refresh(self.b)
        state=self.event_state()
        self.assertEqual(state['status'],'PARTIAL_OR_BLOCKED')
        self.assertIn('NOT_ATTEMPTED',state['outcomes'])
        row=next(r for r in self.c.journal.rows.values() if r['observation']['message_id']==e.message_id)
        self.assertEqual(process(self.c,row),'MANAGEMENT_DUPLICATE')
        self.assertEqual(len(self.f.calls),1)

    def test_second_close_lost_ack_preserves_first_and_reconciles_without_send(self):
        send=self.m.order_send
        def wrapped(request):
            if len(self.f.calls)==1:self.f.behavior='lost'
            return send(request)
        with patch.object(self.m,'order_send',side_effect=wrapped):self.update('Close this here')
        self.assertEqual(len(self.f.calls),2)
        # Exact closed-deal readback already proves both closes after the lost
        # reply. A transport failure alone must not demand a global halt.
        self.assertFalse(self.b.engine_path.with_suffix('.stop').exists())
        self.assertIsNone(self.c.execution_error)
        refresh(self.b)
        self.assertEqual(self.event_state()['status'],'PROCESSED')
        self.assertFalse(self.f.f.f.positions)
        self.assertEqual(len(self.f.calls),2)

    def test_unconfirmed_first_close_blocks_second(self):
        self.f.behavior='reject'
        with patch('trading_app.p2.demo.native_broker.time.sleep'):self.update('Close this here')
        self.assertEqual(len(self.f.calls),1)
        self.assertEqual(len(self.f.f.f.positions),2)
        self.assertTrue(self.b.engine_path.with_suffix('.stop').exists())

    def test_frozen_position_ticket_change_cannot_redirect_send(self):
        manage=self.b.manage
        def wrapped(request,operation,key,deadline):
            self.f.f.f.positions[0].ticket+=100
            return manage(request,operation,key,deadline)
        with patch.object(self.b,'manage',side_effect=wrapped):self.update('Close TP1')
        self.assertFalse(self.f.calls)
        self.assertIn('P2_MANAGEMENT_FROZEN_TARGET_CHANGED',self.event_state()['outcomes'])

    def test_revised_compound_and_backfill_are_not_executed(self):
        e=replace(self.f.f.event(3),text='Close gold buys with - 20 pips',capture_mode=CaptureMode.BACKFILL)
        self.c.persist([e]);self.assertFalse(self.f.calls)

    def test_audit_includes_expanded_instruction_and_all_actions(self):
        self.update('Close tp 2 here\n+ 100 pips\nProfit');self.c.reconcile()
        from trading_app.p2.demo.management_audit import summarize
        result=summarize(self.c.journal.rows,self.b.read(),self.c.engine.read(),read(self.b),{},
                         now=self.c.clock(),retention_days=10,policy_active=True)
        self.assertTrue(any(i['action_ids'] for i in result['instructions']))
