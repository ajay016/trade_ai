from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
from unittest import TestCase

from trading_app.p2.demo.stop_cap import capped_stop
from trading_app.p2.demo.engine import Engine
from trading_app.services.p2_demo import proposed


class StopCapTests(TestCase):
    def setUp(self):
        self.settings=proposed('Exness-Test','XAUUSDm')
        self.facts=dict(equity_usd='100',contract_size='100',tick_size='0.01')

    def test_sell_example_and_equity_boundary(self):
        for equity,expected in [('79.53','4297.50'),('499.99','4297.50'),('500','4300'),('501','4300')]:
            sl,a=capped_stop('4300',Decimal('4273'),'SELL',dict(self.facts,equity_usd=equity),self.settings)
            self.assertEqual(sl,Decimal(expected))
            self.assertEqual(a['provider_sl'],'4300')

    def test_buy_rounding_never_exceeds_cap_and_never_widens(self):
        s=replace(self.settings,max_combined_risk_usd='50.013')
        sl,a=capped_stop('2950',Decimal('3000'),'BUY',self.facts,s)
        self.assertEqual(sl,Decimal('2975.50'))
        self.assertLessEqual((3000-sl)*2+1,Decimal(s.max_combined_risk_usd))
        sl,a=capped_stop('2990',Decimal('3000'),'BUY',self.facts,s)
        self.assertEqual(sl,2990);self.assertFalse(a['adjusted'])

    def test_native_market_freezes_both_stops_and_duplicate_does_not_resend(self):
        import test_p2_native_broker as fixtures
        f=fixtures.NativeBrokerTests();f.setUp();self.addCleanup(f.doCleanups)
        f.row=deepcopy(f.row);f.row['signal_parse']['stop_loss']='2950'
        f.engine=Engine(f.engine.path,f.settings,f.clock.now,stop_cap_enabled=True)
        result=f.execute()
        self.assertEqual(result['state'],'OPEN_PAIR');self.assertEqual(len(f.sends),2)
        self.assertEqual(f.sends[0]['sl'],f.sends[1]['sl'])
        self.assertTrue(result['legs'][0]['request']['stop_audit']['adjusted'])
        f.engine=Engine(f.engine.path,f.settings,f.clock.now,stop_cap_enabled=True)
        f.execute();self.assertEqual(len(f.sends),2)

    def test_native_limit_both_allocations_keep_capped_stop(self):
        import test_p2_pending_native as fixtures
        f=fixtures.PendingNativeTests();f.setUp();self.addCleanup(f.doCleanups)
        f.row['signal_parse'].update(side='SELL',entry_low='3010',entry_high='3011',stop_loss='3040',targets=[[1,'3005'],[2,'3004']])
        f.f.engine.stop_cap_enabled=True
        result=f.execute()
        self.assertEqual([r['sl'] for r in f.calls],[3034.5,3034.5])
        self.assertEqual(result['state'],'PENDING_PAIR')

    def test_disabled_policy_keeps_risk_rejection(self):
        import test_p2_native_broker as fixtures
        f=fixtures.NativeBrokerTests();f.setUp();self.addCleanup(f.doCleanups)
        f.row=deepcopy(f.row);f.row['signal_parse']['stop_loss']='2950'
        with self.assertRaisesRegex(ValueError,'COMBINED_RISK_LIMIT'): f.execute()
        self.assertFalse(f.sends)

    def test_stop_cap_keeps_pair_limit_without_cumulative_loss_gate(self):
        from trading_app.p2.demo.engine import plans
        import test_p2_day_audit as fixtures
        f=fixtures.DayAuditTests();f.setUp()
        snapshot=dict(f.facts,equity_usd='50',loss_used_usd='80',positions=[],pending_orders=[],
                      quote_at=fixtures.iso(fixtures.BASE),bid='3000',ask='3000.2')
        sig=dict(key='x',side='BUY',entry_low='3000',entry_high='3001',sl='2950',targets={1:'3010',2:'3020'},valid_until=fixtures.iso(fixtures.BASE+10000),apply_stop_cap=True)
        requests=plans(sig,snapshot,self.settings,fixtures.datetime.fromisoformat(snapshot['quote_at']))
        self.assertEqual(len(requests),2)
        self.assertLessEqual(Decimal(requests[0]['combined_risk_usd']),Decimal(self.settings.max_combined_risk_usd))


    def test_no_equity_cannot_silently_enable_cap(self):
        with self.assertRaises(KeyError):
            capped_stop('4300',Decimal('4273'),'SELL',{'contract_size':'100','tick_size':'.01'},self.settings)

    def test_signed_policy_rejects_tampering_and_wrong_account(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from trading_app.services.p2_demo_run import stop_cap_approved
        from trading_app.p2.demo.controller import seal
        from trading_app.p2.storage.journal import atomic_json
        with TemporaryDirectory() as d:
            p={k:Path(d)/(k+'.json') for k in ('approval','stop_cap_approval')};secret=b'test-secret'
            atomic_json(p['approval'],seal({'account_key':'owner'},secret))
            self.assertFalse(stop_cap_approved(p,self.settings,secret))
            value=dict(policy='CAP_BELOW_500_V1',scope='owner_demo',settings_digest=self.settings.digest,account_key='owner',equity_below_usd='500')
            atomic_json(p['stop_cap_approval'],seal(value,secret));self.assertTrue(stop_cap_approved(p,self.settings,secret))
            atomic_json(p['stop_cap_approval'],seal(value|{'account_key':'wrong'},secret))
            with self.assertRaisesRegex(ValueError,'STOP_CAP_APPROVAL_INVALID'):stop_cap_approved(p,self.settings,secret)
            atomic_json(p['stop_cap_approval'],seal(value,b'wrong-key'))
            with self.assertRaisesRegex(ValueError,'APPROVAL_INVALID'):stop_cap_approved(p,self.settings,secret)

    def test_lost_ack_cap_preserves_existing_recovery_behavior(self):
        import test_p2_native_broker as fixtures
        f=fixtures.NativeBrokerTests();f.setUp();self.addCleanup(f.doCleanups)
        f.row=deepcopy(f.row);f.row['signal_parse']['stop_loss']='2950'
        f.engine.stop_cap_enabled=True;f.behaviors=['lost_ack']
        # An uncertain send keeps the protected first position and blocks blind retries.
        with self.assertRaises(TimeoutError): f.execute()
        self.assertEqual(len(f.sends),1);self.assertTrue(f.engine.read()['halted'])
        self.assertGreater(f.positions[0].sl,2950)
        with self.assertRaisesRegex(ValueError,'HALTED'):f.execute()
        self.assertEqual(len(f.sends),1)
