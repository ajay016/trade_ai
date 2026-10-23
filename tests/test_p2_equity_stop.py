"""Equity90/cap32 arithmetic and full fake-broker message sequences; no real orders."""
from dataclasses import replace
from decimal import Decimal
from unittest import TestCase
from unittest.mock import patch

import test_p2_demo as demo
import test_p2_stop_distance as lifecycle
import test_p2_quote_retry as retry
import test_p2_pending_sequences as pending
from trading_app.p2.demo.equity_stop import POLICY, select
from trading_app.p2.demo.equity_sizing import POLICY as SIZING
from trading_app.p2.demo.engine import candidate, plans
from trading_app.p2.demo.management_execution import read


class SelectionTests(TestCase):
    def test_both_sides_threshold_inclusive_and_no_skip30(self):
        for side,sign in [('BUY',1),('SELL',-1)]:
            for loss,cap in [('359.99',False),('360',False),('360.01',True)]:
                stop=Decimal(3000)-sign*40
                value,audit=select(stop,3000,side,'.01',400,loss)
                self.assertEqual(value,3000-sign*(32 if cap else 40))
                self.assertEqual(audit['capped'],cap)
            for distance in (20,30,32):
                value,_=select(3000-sign*distance,3000,side,'.01',400,500)
                self.assertEqual(value,3000-sign*distance)
            value,_=select(3000-sign*40,'3000.003',side,'.01',400,500)
            self.assertLessEqual(sign*(Decimal('3000.003')-value),32)

    def test_break_even_profit_side_and_invalid_inputs(self):
        for side,sign in [('BUY',1),('SELL',-1)]:
            for price in (3000,3000+sign):
                self.assertEqual(select(price,3000,side,'.01',400,0,management=True)[0],price)
                with self.assertRaises(ValueError):select(price,3000,side,'.01',400,0)
        for equity in (0,-1,'NaN'):
            with self.assertRaises(ValueError):select(2960,3000,'BUY','.01',equity,100)

    def test_market_and_pending_pair_risk_uses_two_lots(self):
        f=demo.DemoTests();f.setUp();self.addCleanup(f.doCleanups)
        settings=replace(f.settings,lots_per_allocation=SIZING,max_combined_risk_usd=POLICY,
                         slippage_buffer='0',cost_buffer_usd='0')
        snapshot=dict(f.facts,equity_usd='400')
        base=candidate(f.row,f.now,settings)
        for side,sign,entry,targets in [('BUY',1,Decimal('3001'),{1:'3010',2:'3020'}),
                                       ('SELL',-1,Decimal('3000.8'),{1:'2990',2:'2980'})]:
            for kind in ('PROVIDER_PRICE','LIMIT'):
                actual=entry if kind=='PROVIDER_PRICE' else entry-sign*2
                for distance,expected in [(30,30),(90,90),(91,32)]:
                    signal=dict(base,side=side,entry_kind=kind,entry_low=str(actual),entry_high=str(actual),
                                sl=str(actual-sign*distance),targets=targets)
                    pair=plans(signal,snapshot,settings,f.now)
                    self.assertEqual([Decimal(r['sl']) for r in pair],[actual-sign*expected]*2)
                    self.assertEqual([r['volume'] for r in pair],['0.02']*2)
                    self.assertEqual(Decimal(pair[0]['stop_audit']['projected_loss_usd']),distance*4)


class LifecycleTests(TestCase):
    def setUp(self):
        fixture=lifecycle.StopLifecycleTests()
        with patch.object(lifecycle,'POLICY',POLICY):fixture.setUp()
        self.addCleanup(fixture.doCleanups);self.f=fixture.f

    def test_independent_extra_after_skipped_entry_preserves_equity_policy(self):
        f=self.f;digest=f.c.settings.digest
        f.emit('NEW TRADE IDEA\nBUY GOLD @ 2990\nTP1: 3000\nTP2: 3010\nSL: 2970\n'
               'Trade accordingly and only trade with money you can afford to LOSE',1)
        self.assertFalse(f.n.sends)
        f.emit('OPEN EXTRA GOLD BUYS',2)
        self.assertEqual(len(f.n.sends),2,f.decision(2))
        self.assertEqual([p.volume for p in f.n.positions],[.03,.03])
        self.assertEqual([p.sl for p in f.n.positions],[2981,2981])
        f.detail(mid=3,reply=2,sl=2901)
        self.assertEqual([p.sl for p in f.n.positions],[2969,2969],f.decision(3))
        self.assertEqual(f.c.settings.digest,digest)
        self.assertEqual(f.c.settings.max_combined_risk_usd,POLICY)

    def test_open_extra_details_widen_noop_tp1_entry_tp2_then_next_signal(self):
        f=self.f
        f.emit('OPEN GOLD BUYS',1)
        self.assertEqual(len(f.n.positions),2,f.decision(1))
        first={p.identifier for p in f.n.positions}
        f.emit('OPEN EXTRA GOLD BUYS',2,reply_to_message_id=1)
        self.assertEqual(len(f.n.positions),4,f.decision(2))
        f.detail(mid=3,reply=2,sl=2961)  # 40-unit channel stop; 2x0.03 risk240 <=540.
        self.assertEqual(f.decision(3)['outcome'],'PROVISIONAL_DETAILS_UPDATED')
        self.assertEqual([p.sl for p in f.n.positions if p.identifier in first],[2981]*2)
        self.assertEqual([p.sl for p in f.n.positions if p.identifier not in first],[2961]*2)
        f.emit('Move SL to 2951',4,reply_to_message_id=3)
        self.assertEqual([p.sl for p in f.n.positions if p.identifier not in first],[2951]*2)
        count=len(f.calls)
        with patch.object(f.m,'order_check',side_effect=AssertionError('no-change must not call broker')):
            f.emit('Move SL to 2951',5,reply_to_message_id=3)
        self.assertEqual(len(f.calls),count)
        f.emit('Move TP2 to 3021',6,reply_to_message_id=3)
        self.assertEqual([p.tp for p in f.n.positions if p.identifier not in first],[3010,3021])
        f.m.raw.bid=3005;f.m.raw.ask=3005.2
        f.emit('Close TP1 here and move SL to entry',7,reply_to_message_id=3)
        runner=[p for p in f.n.positions if p.identifier not in first]
        self.assertEqual(len(runner),1,f.decision(7));self.assertEqual(runner[0].sl,runner[0].price_open)
        f.emit('Close TP2 here',8,reply_to_message_id=3)
        self.assertEqual({p.identifier for p in f.n.positions},first)
        f.emit('Close this here',9,reply_to_message_id=1)
        self.assertFalse(f.n.positions)
        f.emit('OPEN GOLD SELLS',10)
        self.assertEqual(len(f.n.positions),2,f.decision(10))
        self.assertFalse(f.c.engine.read()['halted'])

    def test_unfunded_details_and_numeric_update_cap32_without_skip(self):
        f=self.f;f.emit('OPEN GOLD BUY',1)
        f.detail(sl=2800)
        self.assertEqual([p.sl for p in f.n.positions],[2969]*2,f.decision(2))
        f.emit('Move SL to 2700',3,reply_to_message_id=2)
        self.assertEqual([p.sl for p in f.n.positions],[2969]*2)
        self.assertTrue(any(a['status']=='ALREADY_PROTECTED' for a in read(f.b)['actions'].values()))

    def test_equity_change_during_preflight_does_not_send_wide_stop(self):
        f=self.f;f.emit('OPEN GOLD BUY',1);before=len(f.calls)
        check=f.m.order_check
        def changed(request):
            if request['action']==6:f.m.account.equity=100
            return check(request)
        with patch.object(f.m,'order_check',side_effect=changed):
            f.emit('Move SL to 2961',2,reply_to_message_id=1)
        # First allocation cannot use the stale600 equity. The other can only use cap32.
        self.assertTrue(all(p.sl>=2969 for p in f.n.positions),f.decision(2))
        self.assertTrue(all(r['sl']>=2969 for r in f.calls[before:]))

    def test_management_unknown_profit_and_wrong_reply_send_nothing(self):
        f=self.f;f.emit('OPEN GOLD BUY',1);before=len(f.calls)
        f.emit('Move SL to 2961',2,reply_to_message_id=999)
        self.assertEqual(len(f.calls),before)
        with patch.object(f.m,'order_calc_profit',return_value=None):
            f.emit('Move SL to 2961',3,reply_to_message_id=1)
        self.assertEqual(len(f.calls),before)


class RetryTests(retry.QuoteRetryTests):
    """Run existing complete stream/fault tests with the new signed policy."""
    def setUp(self):
        with patch.object(lifecycle,'POLICY',POLICY):super().setUp()

    def wide_signal(self):
        return ('NEW TRADE IDEA\nSELL GOLD @ 3000\nTP1: 2996\nTP2: 2990\nSL: 3100\n'
                'Trade accordingly and only trade with money you can afford to LOSE')

    def test_first_native_check_race_then_overlapping_extra_details_closes_and_next_group(self):
        # Unlike SL20, unchanged provisional20 protection needs no reservation
        # rewrite after a quote move. The whole receive loop must still continue.
        s,f=self.stream,self.f
        with self.race(failures=2):
            s.run_stream([s.message(1,'OPEN GOLD SELLS'),self.details(2,1),
                s.message(3,'OPEN EXTRA GOLD SELLS',1),self.details(4,3),
                lambda:s.assert_state(4,4),s.message(5,'Close this here',4),
                s.message(6,'Close this here',2),lambda:s.assert_state(4,0),
                s.message(7,'OPEN GOLD BUYS'),lambda:s.assert_state(6,2)])
        self.assertFalse(f.c.engine.read()['halted'])

    def test_refresh_disk_failure_sends_nothing_and_halts(self):
        original=self.stream.message
        def wide(mid,text,*args):return original(mid,self.wide_signal(),*args)
        with patch.object(self.stream,'message',side_effect=wide):
            super().test_refresh_disk_failure_sends_nothing_and_halts()

    def test_refresh_refuses_changed_target_or_volume_or_lineage_or_native_attempt(self):
        original=self.f.emit
        def wide(text,mid,**kw):return original(self.wide_signal(),mid,**kw)
        with patch.object(self.f,'emit',side_effect=wide):
            super().test_refresh_refuses_changed_target_or_volume_or_lineage_or_native_attempt()


class PendingTests(pending.PendingSequenceTests):
    def stream(self,*args,**kwargs):
        with patch.object(lifecycle,'POLICY',POLICY):return super().stream(*args,**kwargs)

