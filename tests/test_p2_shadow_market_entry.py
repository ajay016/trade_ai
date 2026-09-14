"""Receipt-based market-entry integration; invented messages and quotes only."""
from copy import deepcopy
from datetime import datetime
from unittest import TestCase

import test_p2_shadow_replay as fixtures
from trading_app.p2.schemas import CaptureMode
from trading_app.p2.shadow.synthetic import assumptions,at,message,quote
from trading_app.p2.signals.synthetic import PROVIDER,envelope
from trading_app.p2.shadow.scenario import draft,validate,bind,bound_assumptions
from trading_app.p2.shadow.inputs import fingerprint


class ShadowMarketTests(TestCase):
    setUp=fixtures.ReplayTests.setUp
    build=fixtures.ReplayTests.build

    def policy(self,**changes):
        return assumptions(entry_policy='market-on-availability',max_entry_deviation_price_units='2',**changes)

    def state(self,result):
        return next(iter(result['signals'].values()))

    def test_enters_after_actual_receipt_and_delay_not_publication(self):
        r=self.build([message(observed_at=datetime.fromisoformat(at(5)))],
                     [quote(2,3001,3002),quote(5,3001,3002),quote(6,3001,3002),quote(7,3001,3002)],
                     self.policy(latency_seconds='1'))
        s=self.state(r);self.assertEqual(s['entry_at'],at(7));self.assertEqual(s['entry'],'3002.1')
        self.assertFalse(r['orders_enabled'])

    def test_cap_includes_slippage_and_rejection_does_not_retry(self):
        r=self.build(quotes=[quote(1,3003,3004),quote(2,3000,3001)],policy=self.policy())
        self.assertEqual(self.state(r)['reason'],'ENTRY_DEVIATION_LIMIT')
        self.assertNotIn('entry',self.state(r))

    def test_spread_rejection_is_terminal_for_market_policy(self):
        r=self.build(quotes=[quote(1,2999,3002),quote(2,3000,3001)],policy=self.policy())
        self.assertEqual(self.state(r)['state'],'REJECTED')
        self.assertEqual(self.state(r)['reason'],'ENTRY_SPREAD_REJECTED')

    def test_market_entry_retains_combined_risk_gate(self):
        r=self.build(quotes=[quote(1,3001,3002)],policy=self.policy(max_combined_risk_usd='1'))
        self.assertEqual(self.state(r)['reason'],'COMBINED_RISK_LIMIT')

    def test_backfill_is_still_excluded(self):
        r=self.build([message(capture_mode=CaptureMode.BACKFILL)],policy=self.policy())
        self.assertEqual(self.state(r)['reason'],'HISTORICAL_BACKFILL_NOT_FRESH')

    def test_cancel_prevents_market_entry(self):
        r=self.build([message(),message(2,.5,'CANCEL',1)],[quote(1,3001,3002)],self.policy())
        self.assertEqual(self.state(r)['state'],'CANCELLED')

    def test_sell_uses_bid_and_keeps_stop_exits(self):
        r=self.build([message(body=envelope('SELL GOLD 3001\nSL 3010\nTP1 2990\nTP2 2980'))],
                     [quote(1,3000,3001),quote(2,3010,3011)],self.policy())
        s=self.state(r);self.assertEqual(s['entry'],'2999.9')
        self.assertEqual([l['exit_reason'] for l in s['legs']],['STOP','STOP'])

    def test_market_policy_and_cap_are_bound_before_capture_and_legacy_is_unchanged(self):
        values=assumptions(evidence='UNVERIFIED_SCENARIO').to_dict()
        plan=draft(PROVIDER,values)
        plan['parameters'].update({k:v for k,v in values.items() if k not in {'valid_from','valid_until'}})
        legacy=deepcopy(plan)
        for key in ('entry_policy','max_entry_deviation_price_units'):del legacy['parameters'][key]
        original=fingerprint(legacy);b=bind(legacy,values,at(0))
        c={'scenario_binding':b,'started_at':at(0),'ended_at':at(10)}
        self.assertEqual(bound_assumptions(c,PROVIDER).entry_policy,'strict-zone')
        self.assertEqual(fingerprint(legacy),original)
        plan['parameters'].update(entry_policy='market-on-availability',max_entry_deviation_price_units='2')
        c['scenario_binding']=bind(plan,values,at(0));plan['parameters']['max_entry_deviation_price_units']='9'
        self.assertEqual(bound_assumptions(c,PROVIDER).max_entry_deviation_price_units,'2')
        c['scenario_binding']['plan']['parameters']['max_entry_deviation_price_units']='9'
        with self.assertRaisesRegex(ValueError,'BINDING_INVALID'):bound_assumptions(c,PROVIDER)

    def test_missing_or_invalid_cap_cannot_be_used(self):
        for cap in (None,'NaN','-1'):
            with self.assertRaises(ValueError):assumptions(entry_policy='market-on-availability',max_entry_deviation_price_units=cap)
        with self.assertRaisesRegex(ValueError,'NOT_APPLICABLE'):assumptions(max_entry_deviation_price_units='2')
        plan=draft(PROVIDER,assumptions().to_dict());plan['parameters']['entry_policy']='market-on-availability'
        self.assertIn('max_entry_deviation_price_units',validate(plan,complete=False))
