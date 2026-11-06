"""Equity-tier boundaries and real execution paths against a fake native broker."""
from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
from unittest import TestCase

import test_p2_demo as demo
import test_p2_native_broker as native
from trading_app.p2.demo.equity_sizing import POLICY, PROVIDER_RISK, TIERS, allocation_lots, freeze, validate
from trading_app.p2.demo.engine import Engine, candidate, plans
from trading_app.p2.demo.native_broker import NativeBroker
from trading_app.p2.demo.provisional import envelope
from trading_app.services.p2_equity_sizing import preview


class EquitySizingTests(TestCase):
    def setUp(self):
        self.f=demo.DemoTests();self.f.setUp();self.addCleanup(self.f.doCleanups)
        self.settings=replace(self.f.settings,lots_per_allocation=POLICY,max_combined_risk_usd=PROVIDER_RISK)
        self.snapshot=dict(self.f.facts,equity_usd='600')
        self.signal=candidate(self.f.row,self.f.now,self.settings)

    def test_every_boundary_and_just_below(self):
        for index,(threshold,lot) in enumerate(TIERS):
            if index==0:continue
            with self.subTest(threshold=threshold):
                self.assertEqual(allocation_lots(threshold),Decimal(lot))
                self.assertEqual(allocation_lots(Decimal(threshold)-Decimal('.01')),Decimal(TIERS[index-1][1]))
        self.assertEqual(allocation_lots('100000'),Decimal('.25'))
        self.assertEqual(allocation_lots('.01'),Decimal('.01'))

    def test_invalid_equity_and_binding(self):
        for value in ('0','-1','NaN','Infinity','garbage',None):
            with self.subTest(value=value),self.assertRaises((ValueError,TypeError)):
                allocation_lots(value)
        for field,value in (('policy','OTHER'),('lots_per_allocation','.25'),('total_lots','.50')):
            with self.subTest(field=field),self.assertRaises(ValueError):
                validate(dict(freeze('600'),**{field:value}))

    def test_offline_preview_never_configures_or_sends(self):
        result=preview('10000','20','100')
        self.assertEqual(result['total_lots'],'0.50')
        self.assertEqual(result['illustrative_loss_both_allocations'],'1000.00')
        self.assertFalse(result['settings_changed'])
        self.assertFalse(result['orders_enabled'])

    def test_no_half_selected_policy(self):
        with self.assertRaisesRegex(ValueError,'SETTINGS_MISMATCH'):
            replace(self.f.settings,lots_per_allocation=POLICY)

    def test_plan_sizes_both_targets_retains_provider_stop_over_fifty(self):
        p=plans(self.signal,self.snapshot,self.settings,self.f.now)
        self.assertEqual([r['volume'] for r in p],['0.03','0.03'])
        self.assertEqual([r['tp'] for r in p],['3010','3020'])
        self.assertEqual([r['sl'] for r in p],['2990','2990'])
        self.assertGreater(Decimal(p[0]['combined_risk_usd']),50)

    def test_frozen_tier_survives_equity_crossing_between_legs(self):
        p=plans(self.signal,self.snapshot,self.settings,self.f.now)
        signal=dict(self.signal,equity_sizing=p[0]['equity_sizing'])
        second=plans(signal,dict(self.snapshot,equity_usd='99'),self.settings,self.f.now)
        self.assertEqual(second[1]['volume'],'0.03')
        fresh=plans(self.signal,dict(self.snapshot,equity_usd='99'),self.settings,self.f.now)
        self.assertEqual(fresh[0]['volume'],'0.01')

    def test_volume_step_is_not_rounded_up(self):
        with self.assertRaisesRegex(ValueError,'VOLUME_INVALID'):
            plans(self.signal,dict(self.snapshot,volume_step='.02'),self.settings,self.f.now)

    def test_limit_uses_same_tier(self):
        p=plans(dict(self.signal,entry_kind='LIMIT',entry_low='2999',entry_high='2999'),
                self.snapshot,self.settings,self.f.now)
        self.assertEqual([r['volume'] for r in p],['0.03','0.03'])
        self.assertTrue(all(r['entry_kind']=='LIMIT' for r in p))

    def test_legacy_cap_still_applies_without_migration(self):
        with self.assertRaisesRegex(ValueError,'RISK_LIMIT'):
            plans(self.signal,self.snapshot,replace(self.f.settings,lots_per_allocation='.03'),self.f.now)

    def test_new_policy_does_not_apply_legacy_stop_cap(self):
        p=plans(dict(self.signal,apply_stop_cap=True),self.snapshot,self.settings,self.f.now)
        self.assertEqual(p[0]['sl'],'2990')

    def test_provisional_buy_and_sell_approved_price_distances(self):
        for side in ('BUY','SELL'):
            row=deepcopy(self.f.row);row['observation']['text']='OPEN GOLD '+side
            r=envelope(row,self.snapshot,self.settings,2)['signal_parse']
            direction=1 if side=='BUY' else -1
            entry=Decimal(r['entry_low'])
            self.assertEqual(direction*(entry-Decimal(r['stop_loss'])),20)
            self.assertEqual([direction*(Decimal(v)-entry) for _,v in r['targets']],[5,10])


class EquityNativeTests(TestCase):
    def setUp(self):
        self.f=native.NativeBrokerTests();self.f.setUp();self.addCleanup(self.f.doCleanups)
        f=self.f
        f.settings=replace(f.settings,lots_per_allocation=POLICY,max_combined_risk_usd=PROVIDER_RISK)
        f.m.account.equity=f.m.account.balance=f.m.account.margin_free=600
        f.m.order_calc_profit=lambda side,symbol,volume,start,end:(end-start)*volume*100*(1 if side==0 else -1)
        f.broker=NativeBroker(f.source,f.settings,f.root/'equity-native.json',f.root/'equity-engine.json',
                              b'invented-private-key-for-tests-only',clock=f.clock.now)
        f.engine=Engine(f.broker.engine_path,f.settings,f.clock.now)
        f.arm()

    def test_native_entry_two_allocations_and_duplicate_restart(self):
        f=self.f
        self.assertEqual(f.execute()['state'],'OPEN_PAIR')
        self.assertEqual([r['volume'] for r in f.sends],[.03,.03])
        self.assertEqual(f.execute()['state'],'OPEN_PAIR')
        self.assertEqual(len(f.sends),2)

    def test_native_equity_change_after_first_fill_does_not_resize_second(self):
        f=self.f;original=f.m.order_send
        def send(r):
            result=original(r);f.m.account.equity=599
            return result
        f.m.order_send=send
        self.assertEqual(f.execute()['state'],'OPEN_PAIR')
        self.assertEqual([r['volume'] for r in f.sends],[.03,.03])

    def test_insufficient_margin_still_prevents_orders(self):
        self.f.m.account.margin_free=1
        result=self.f.execute()
        self.assertEqual(result['state'],'SETTLED')
        self.assertIn('MARGIN_LIMIT',result['retry_rejection'])
        self.assertFalse(self.f.engine.read()['halted'])
        self.assertEqual(self.f.sends,[])


class EquityMigrationTests(TestCase):
    def setUp(self):
        import test_p2_settings_migration as migration
        self.f=migration.MigrationTests();self.f.setUp();self.addCleanup(self.f.doCleanups)

    def test_existing_concurrent_policy_migrates_without_rewriting_requests(self):
        import json
        from trading_app.p2.demo.settings_migration import migrate
        from trading_app.p2.demo.concurrency import configure
        from trading_app.p2.demo.native_groups import NativeGroups
        f=self.f
        f.run_migration()
        old=replace(f.old,lots_per_allocation='0.02')
        before=json.loads(f.p['ledger'].read_text())
        result=migrate(f.native.source,old,f.root,f.root/'equity-scratch',POLICY,2,f.native.clock.now)
        self.assertEqual(result['status'],'P2_SETTINGS_APPLIED')
        from trading_app.p2.demo.stop_distance import POLICY as STOP_POLICY
        revised=replace(old,lots_per_allocation=POLICY,max_combined_risk_usd=STOP_POLICY)
        b=NativeBroker(f.native.source,revised,f.p['ledger'],f.p['engine'],f.secret,clock=f.native.clock.now)
        configure(b,f.root/'concurrency_approval.json',f.secret)
        self.assertEqual(b.read()['attempts'],before['attempts'])
        self.assertIsNone(NativeGroups(b).store().read()['binding']['risk_limit'])
        self.assertEqual(f.p['engine'].with_suffix('.stop').read_bytes(),f.halt)
        self.assertEqual(len(f.native.sends),f.sends)
        again=migrate(f.native.source,revised,f.root,f.root/'equity-again',POLICY,2,f.native.clock.now)
        self.assertEqual(again['status'],'P2_SETTINGS_ALREADY_APPLIED')

    def test_new_policy_crash_rolls_back_old_binding(self):
        import json
        from unittest.mock import patch
        from trading_app.p2.demo.settings_migration import migrate,rollback
        from trading_app.p2.storage.journal import atomic_json
        f=self.f;original=f.p['ledger'].read_bytes()
        def crash(path,value):
            if path==f.p['engine']:raise OSError('injected failure')
            atomic_json(path,value)
        with patch('trading_app.p2.demo.settings_migration.atomic_json',side_effect=crash):
            with self.assertRaises(OSError):
                migrate(f.native.source,f.old,f.root,f.root/'equity-crash',POLICY,2,f.native.clock.now)
        rollback(f.root,f.secret)
        self.assertEqual(json.loads(f.p['ledger'].read_bytes()),json.loads(original))
        self.assertEqual(len(f.native.sends),f.sends)


class AccountCustomSizingTests(TestCase):
    def test_new_floor_and_override_use_the_accounts_own_frozen_size(self):
        from trading_app.p2.demo.equity_sizing import allocation_lots, freeze, validate
        from decimal import Decimal
        rules=[['100','0.03'],['15000','0.30']]
        self.assertEqual(allocation_lots('200',rules),Decimal('.03'))
        self.assertEqual(allocation_lots('200'),Decimal('.02'))
        self.assertEqual(freeze('15000',rules)['total_lots'],'0.60')
        with self.assertRaises(ValueError):validate(freeze('200',rules))
