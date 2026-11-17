"""Execution pause preserves the receive loop; TP-only drift preserves stop risk."""
import json
from dataclasses import replace
from datetime import timedelta
from unittest import TestCase
from unittest.mock import patch
import test_p2_management_execution as management
import test_p2_controller_stream as stream
from trading_app.p2.demo.engine import confirmed
from trading_app.p2.storage.journal import atomic_json


class DeliveryBoundaryTests(TestCase):
    def test_first_snapshot_edit_boundaries_and_prior_revision(self):
        from datetime import datetime, UTC
        from types import SimpleNamespace
        from trading_app.p2.demo.delivery import delivery_blocker
        now=datetime(2026,10,29,14,8,8,tzinfo=UTC)
        obs=dict(kind='NEW',capture_mode='LIVE_CAPTURE',published_at=now.isoformat(),
                 edited_at=now.isoformat(),observed_at=now.isoformat())
        row=dict(key='source',revision='one',observation=obs)
        j=SimpleNamespace(rows={'one':row})
        self.assertIsNone(delivery_blocker(j,row,now))
        for field,value in [('capture_mode','BACKFILL'),('kind','DELETE'),
                           ('edited_at',(now+timedelta(seconds=1)).isoformat()),
                           ('edited_at',(now-timedelta(seconds=1)).isoformat())]:
            with self.subTest(field=field,value=value):
                self.assertEqual(delivery_blocker(j,dict(row,observation=dict(obs,**{field:value})),now),
                                 'NOT_FRESH_LIVE_MESSAGE')
        self.assertEqual(delivery_blocker(j,row,now+timedelta(seconds=1)),'EDIT_PREDATES_SESSION')
        j.rows['prior']=dict(row,revision='prior')
        self.assertEqual(delivery_blocker(j,row,now),'EDIT_HAS_PRIOR_SNAPSHOT')


class ProtectionDriftTests(TestCase):
    def setUp(self):
        f=management.ManagementExecutionTests();f.setUp();self.addCleanup(f.doCleanups)
        self.f=f;self.b=f.b;self.c=f.c;self.positions=f.f.f.positions

    def monitor(self):
        self.f.f.f.clock.sleep(6)
        self.f.m.raw.time_msc=int(self.f.f.f.clock.now().timestamp()*1000)
        self.c.status('CONNECTED_IDLE')

    def test_tp_only_warning_preserves_native_target_and_explicit_management(self):
        r=self.f.requests[2];self.positions[1].tp=3021
        self.c.reconcile();self.c.status('CONNECTED_IDLE')
        e=self.b.evidence(r)
        self.assertTrue(confirmed(r,e));self.assertEqual(e['tp_drift']['expected_tp'],'3020')
        self.assertFalse(self.c.engine.read()['halted'])
        self.assertEqual(json.loads(self.c.report_path.read_text())['protection_warnings'][0]['observed_tp'],'3021')
        self.f.direct(dict(action='MOVE_SL_TO_ENTRY',allocation=2))
        self.assertEqual(self.positions[1].tp,3021)
        self.assertEqual(self.positions[1].sl,self.positions[1].price_open)
        self.f.update('Close TP2 here')
        self.assertEqual(len(self.positions),1)
        self.assertEqual(self.b.read()['attempts'][r['client_key']]['request']['tp'],'3020')

    def test_wrong_side_or_missing_tp_is_not_downgraded(self):
        for tp in (0,2990):
            with self.subTest(tp=tp):
                self.positions[1].tp=tp
                self.assertFalse(confirmed(self.f.requests[2],self.b.evidence(self.f.requests[2])))

    def test_changed_sl_even_with_tp_difference_still_blocks(self):
        self.positions[1].tp=3021;self.positions[1].sl=2980
        self.monitor()
        report=json.loads(self.c.report_path.read_text())
        self.assertTrue(report['execution_paused']);self.assertFalse(report['orders_enabled'])
        self.assertEqual(report['state'],'EXECUTION_PAUSED')
        self.assertTrue(report['message_collection_active'])

    def test_missing_sl_still_blocks_and_keeps_collection(self):
        self.positions[1].sl=0
        self.monitor()
        self.assertEqual(self.c.execution_error,'P2_DEMO_POSITION_STOP_MISSING')
        self.assertEqual(json.loads(self.c.report_path.read_text())['state'],'EXECUTION_PAUSED')

    def test_changed_volume_still_blocks(self):
        self.positions[1].volume=.005
        self.monitor()
        self.assertTrue(self.c.execution_error)
        self.assertFalse(json.loads(self.c.report_path.read_text())['orders_enabled'])

    def test_new_fill_wrong_tp_has_no_monitoring_allowance(self):
        r=self.f.requests[2]
        state=self.b.read();a=state['attempts'][r['client_key']]
        a.pop('protection_verified',None);atomic_json(self.b.path,state)
        engine=self.c.engine.read()
        for record in engine['signals'].values():
            for leg in record['legs']:
                if leg['request']==r:leg['status']='ATTEMPTED';leg.pop('fill_warning',None)
        atomic_json(self.c.engine.path,engine)
        self.positions[1].tp=3021
        self.assertFalse(confirmed(r,self.b.evidence(r)))

    def test_legacy_verified_incident_recovers_without_rewriting_original_request(self):
        r=self.f.requests[2];state=self.b.read()
        state['attempts'][r['client_key']].pop('protection_verified',None)
        atomic_json(self.b.path,state)
        engine=self.c.engine.read()
        for record in engine['signals'].values():
            for leg in record['legs']:
                if leg['request']==r:
                    leg.update(status='UNKNOWN',confirmation_error='P2_DEMO_POSITION_PROTECTION_MISMATCH',
                               fill_warning='P2_DEMO_SLIPPAGE_EXCEEDED',adverse_slippage='0.445')
        atomic_json(self.c.engine.path,engine)
        self.positions[1].tp=3021
        self.assertTrue(confirmed(r,self.b.evidence(r)))
        self.assertEqual(self.b.read()['attempts'][r['client_key']]['request'],r)


class ExecutionIsolationStreamTests(TestCase):
    def setUp(self):
        f=stream.ControllerStreamTests();f.setUp();self.addCleanup(f.doCleanups)
        self.h=f;self.f=f.f

    def test_tp_drift_then_extra_details_closes_and_next_entry(self):
        h=self.h;f=self.f;old={}
        def drift():
            old['ticket']=f.n.positions[0].ticket
            f.n.positions[0].tp-=.565
            f.n.clock.sleep(6);f.m.raw.time_msc=int(f.n.clock.now().timestamp()*1000)
        h.run_stream([
            h.message(1,'OPEN GOLD SELLS'),drift,
            h.message(2,'OPEN EXTRA GOLD SELLS'),lambda:h.assert_state(4,4),
            h.message(3,'NEW TRADE IDEA\nSELL GOLD @ 3000\nTP1: 2996\nTP2: 2990\nSL: 3018\n'
                      'Trade accordingly and only trade with money you can afford to LOSE',2),
            h.message(4,'Move SL to 3015',2),
            h.message(5,'Close this here',2),lambda:h.assert_state(4,2),
            h.message(6,'Close this here',1),lambda:h.assert_state(4,0),
            h.message(7,'OPEN GOLD SELLS'),lambda:h.assert_state(6,2)])
        self.assertTrue(any(t.get('last_error') is None for t in h.traces[0]['trace']))

    def test_volume_mismatch_records_future_signals_without_sending(self):
        h=self.h;f=self.f
        def drift():
            f.n.positions[0].volume=.01
            f.n.clock.sleep(6);f.m.raw.time_msc=int(f.n.clock.now().timestamp()*1000)
        source=h.run_stream([h.message(1,'OPEN GOLD SELLS'),drift,
            h.message(2,'OPEN EXTRA GOLD SELLS'),h.message(3,'Close TP1'),
            h.message(4,'Move SL to entry')],complete=False)
        self.assertEqual(source.index,5)
        self.assertEqual(len(f.n.sends),2)
        for mid in (2,3,4):self.assertEqual(f.decision(mid)['outcome'],'SESSION_NOT_ACCEPTING_ORDERS')
        self.assertTrue(any(t['state']=='EXECUTION_PAUSED' for t in source.trace))

    def test_lost_close_ack_records_next_signals_without_duplicate_close(self):
        h=self.h;f=self.f
        def lose():f.behavior='lost_unconfirmed'
        source=h.run_stream([h.message(1,'OPEN GOLD SELLS'),
            h.message(2,'Close TP1 here',1,lose),
            h.message(3,'OPEN EXTRA GOLD SELLS'),h.message(4,'Close TP2 here',1)],complete=False)
        self.assertEqual(source.index,4);self.assertEqual(len(f.calls),1)
        self.assertEqual(f.decision(3)['outcome'],'SESSION_NOT_ACCEPTING_ORDERS')
        self.assertEqual(f.decision(4)['outcome'],'SESSION_NOT_ACCEPTING_ORDERS')

    def test_wrong_account_read_does_not_kill_recorder_or_send(self):
        h=self.h;f=self.f
        def change():
            f.m.account.login=str(f.m.account.login)+'_changed';f.n.clock.sleep(6)
        source=h.run_stream([h.message(1,'OPEN GOLD SELLS'),change,
            h.message(2,'OPEN EXTRA GOLD SELLS'),h.message(3,'Close this here',1)],complete=False)
        self.assertEqual(source.index,4);self.assertEqual(len(f.n.sends),2)
        self.assertTrue(f.c.execution_error)

    def test_lost_ack_in_burst_records_every_remaining_message_and_duplicates(self):
        h=self.h;f=self.f;saved=[]
        def burst():
            f.behavior='lost_unconfirmed'
            saved.extend([f.event('Close TP1 here',2,reply_to_message_id=1),
                f.event('OPEN EXTRA GOLD SELLS',3),f.event('Close TP2 here',4,reply_to_message_id=1)])
            return saved
        source=h.run_stream([h.message(1,'OPEN GOLD SELLS'),burst,lambda:saved],complete=False)
        self.assertEqual(source.index,3);self.assertEqual(len(f.calls),1)
        self.assertEqual(len(f.n.sends),2)
        for mid in (3,4):self.assertEqual(f.decision(mid)['outcome'],'SESSION_NOT_ACCEPTING_ORDERS')

    def test_unwritable_journal_still_stops_instead_of_unaudited_execution(self):
        from trading_app.p2.recorder import Recorder
        h=self.h;f=self.f
        with patch.object(Recorder,'persist',side_effect=OSError('injected journal disk failure')):
            with self.assertRaisesRegex(OSError,'injected journal disk failure'):
                h.run_stream([h.message(1,'OPEN GOLD SELLS')],complete=False)
        self.assertEqual(len(f.n.sends),0)

    def test_new_already_edited_extra_details_and_close_sequence(self):
        h=self.h;f=self.f;saved=[]
        def edited(mid,text,reply=None):
            def step():
                # Actual Oct 29 delivery shape: NEW, edit one second after
                # publication, first observation 1.5 seconds after publication.
                e=f.event(text,mid,reply_to_message_id=reply)
                e=replace(e,published_at=e.observed_at-timedelta(seconds=1.5),
                    edited_at=e.observed_at-timedelta(seconds=.5))
                saved.append(e);return (e,)
            return step
        def advance():f.n.clock.sleep(2);f.m.raw.time_msc=int(f.n.clock.now().timestamp()*1000)
        h.run_stream([h.message(1,'OPEN GOLD SELLS'),advance,
            edited(2,'OPEN EXTRA GOLD SELLS'),lambda:h.assert_state(4,4),
            edited(3,'NEW TRADE IDEA\nSELL GOLD @ 3000\nTP1: 2996\nTP2: 2990\nSL: 3018\n'
                'Trade accordingly and only trade with money you can afford to LOSE',2),
            edited(4,'Move SL to 3015',2),
            # This test targets edited-message routing. Put SELL in profit so
            # the approved crossed-entry fallback does not also close TP2.
            lambda:h.price(2995,2995.2),edited(5,'Close TP1 here',2),
            lambda:h.assert_state(4,3),edited(6,'Close TP2 here',2),
            lambda:h.assert_state(4,2),lambda:saved,
            h.message(7,'Close this here',1),lambda:h.assert_state(4,0),
            h.message(8,'OPEN EXTRA GOLD SELLS'),lambda:h.assert_state(6,2)])
        self.assertEqual(len(f.n.sends),6)
