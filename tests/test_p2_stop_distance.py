"""Approved price-distance boundaries and native fake lifecycle; no real orders."""
from dataclasses import replace
from decimal import Decimal
from unittest import TestCase

import test_p2_demo as demo
import test_p2_provisional as provisional
from trading_app.p2.demo.engine import candidate, plans
from trading_app.p2.demo.equity_sizing import POLICY as SIZE_POLICY
from trading_app.p2.demo.stop_distance import POLICY, select


class StopDistanceTests(TestCase):
    def test_buy_sell_boundaries_and_tick_rounding(self):
        for side, sign in (('BUY', 1), ('SELL', -1)):
            for distance in ('0.1', '19.999', '20', '20.001', '29.999', '30', '31'):
                d=Decimal(distance); stop=Decimal(3000)-sign*d
                with self.subTest(side=side,distance=distance):
                    if d>=30:
                        with self.assertRaisesRegex(ValueError,'30_OR_MORE'):
                            select(stop,3000,side,'.001')
                    else:
                        value,audit=select(stop,3000,side,'.001')
                        self.assertEqual(value,Decimal(3000)-sign*min(d,20))
                        self.assertEqual(audit['capped'],d>20)
            value,_=select(Decimal('3000.003')-sign*25,'3000.003',side,'.01')
            self.assertLessEqual(sign*(Decimal('3000.003')-value),20)

    def test_entry_and_profit_side_management(self):
        for side,stop in (('BUY',3001),('SELL',2999)):
            with self.assertRaisesRegex(ValueError,'PROTECTION_INVALID'):
                select(stop,3000,side,'.01')
            self.assertEqual(select(stop,3000,side,'.01',management=True)[0],stop)
        self.assertEqual(select(3000,3000,'BUY','.01',management=True)[0],3000)

    def test_market_and_limit_use_executable_entry_and_keep_targets(self):
        f=demo.DemoTests();f.setUp();self.addCleanup(f.doCleanups)
        settings=replace(f.settings,lots_per_allocation=SIZE_POLICY,max_combined_risk_usd=POLICY)
        snapshot=dict(f.facts,equity_usd='438.55')
        base=candidate(f.row,f.now,settings)
        for side,entry,targets in (('BUY',Decimal('3001'),{1:'3010',2:'3020'}),
                                   ('SELL',Decimal('3000.8'),{1:'2990',2:'2980'})):
            sign=1 if side=='BUY' else -1
            for kind in ('PROVIDER_PRICE','LIMIT'):
                actual=entry if kind=='PROVIDER_PRICE' else entry-sign*2
                for distance in (19,20,25,30,31):
                    signal=dict(base,side=side,entry_kind=kind,entry_low=str(actual),
                                entry_high=str(actual),sl=str(actual-sign*distance),targets=targets)
                    with self.subTest(side=side,kind=kind,distance=distance):
                        if distance>=30:
                            with self.assertRaisesRegex(ValueError,'30_OR_MORE'):
                                plans(signal,snapshot,settings,f.now)
                        else:
                            requests=plans(signal,snapshot,settings,f.now)
                            self.assertEqual([r['sl'] for r in requests],[str(actual-sign*min(distance,20))]*2)
                            self.assertEqual([r['tp'] for r in requests],list(targets.values()))
                            self.assertEqual([r['volume'] for r in requests],['0.02']*2)
                            self.assertEqual(requests[0]['stop_audit']['policy'],POLICY)


class StopLifecycleTests(TestCase):
    def setUp(self):
        from trading_app.p2.demo.controller import consent,seal
        from trading_app.p2.demo.native_broker import NativeBroker
        from trading_app.p2.demo.concurrency import configure, POLICY as GROUP_POLICY
        from trading_app.p2.storage.journal import atomic_json
        f=provisional.ProvisionalTests();f.setUp();self.addCleanup(f.doCleanups);self.f=f
        settings=replace(f.f.settings,lots_per_allocation=SIZE_POLICY,max_combined_risk_usd=POLICY)
        f.m.account.equity=f.m.account.margin_free=f.m.account.balance=600
        f.b=NativeBroker(f.n.source,settings,f.n.root/'distance-native.json',
                        f.n.root/'distance-engine.json',f.f.secret,clock=f.n.clock.now)
        f.b.management_enabled=True;f.b.management_guard=lambda:None
        f.n.broker=f.b;f.n.settings=settings;f.f.settings=settings
        f.f.approval=f.n.root/'distance-approval.json';f.f.proof=f.n.root/'distance-proof.json'
        approval=consent(f.f.approval,settings,f.f.secret,f.n.clock.now(),settings.digest)
        atomic_json(f.f.approval,seal(dict(approval,account_key=f.b.account_key()),f.f.secret))
        policy=f.n.root/'distance-concurrent.json'
        atomic_json(policy,seal(dict(policy=GROUP_POLICY,scope='owner_demo',account_key=f.b.account_key(),
                    settings_digest=settings.digest,max_groups=2,linked_entries=True,
                    gross_risk_limit_usd=POLICY),f.f.secret))
        configure(f.b,policy,f.f.secret);f.c=f.f.make_controller()
        f.m.order_calc_profit=lambda side,symbol,volume,start,end:(end-start)*volume*100*(1 if side==0 else -1)

    def test_short_call_capped_details_closes_and_restart(self):
        f=self.f
        f.emit('OPEN GOLD BUYS',1)
        self.assertEqual(len(f.n.positions),2,f.decision(1))
        details=f.detail(sl=2976)  # Actual fill3001 ->25; cap to2981.
        self.assertEqual([p.sl for p in f.n.positions],[2981,2981],f.decision(2))
        self.assertEqual([p.tp for p in f.n.positions],[3010,3020])
        f.c=f.f.make_controller();f.c.persist([details])
        self.assertEqual(len(f.calls),2)
        f.m.raw.bid=3005;f.m.raw.ask=3005.2
        f.emit('Close TP1 here and move SL to entry',3,reply_to_message_id=2)
        self.assertEqual(len(f.n.positions),1,f.decision(3))
        self.assertEqual(f.n.positions[0].sl,f.n.positions[0].price_open)
        f.emit('Close TP2 here',4,reply_to_message_id=2)
        self.assertFalse(f.n.positions,f.decision(4))

    def test_thirty_unit_details_preserve_provisional_protection(self):
        f=self.f;f.emit('OPEN GOLD BUY',1);f.detail(sl=2971)
        self.assertEqual(f.decision(2)['outcome'],'P2_STOP_DISTANCE_30_OR_MORE')
        self.assertFalse(f.calls)
        self.assertEqual([p.sl for p in f.n.positions],[2981,2981])
        self.assertEqual(len(f.n.sends),2)

    def test_full_signal_thirty_rejected_without_native_send(self):
        f=self.f
        f.emit('NEW TRADE IDEA\nBUY GOLD @ 3001\nTP1: 3010\nTP2: 3020\nSL: 2971\n'
               'Trade accordingly and only trade with money you can afford to LOSE',1)
        self.assertFalse(f.n.sends,f.decision(1))
        row=next(r for r in f.f.journal.rows.values() if r['observation']['message_id']==1)
        self.assertIn('P2_STOP_DISTANCE_30_OR_MORE',row['demo_shadow']['blockers'])

    def test_numeric_sl_is_capped_and_break_even_still_works(self):
        f=self.f;f.emit('OPEN GOLD BUY',1)
        f.emit('Move SL to 2976',2,reply_to_message_id=1)
        self.assertEqual([p.sl for p in f.n.positions],[2981,2981])
        self.assertEqual(len(f.calls),0,f.decision(2))  # Capped SL is already set; no native no-op.
        f.m.raw.bid=3005;f.m.raw.ask=3005.2
        f.emit('Move SL to entry',3,reply_to_message_id=1)
        self.assertEqual([p.sl for p in f.n.positions],[3001,3001],f.decision(3))
