import json
from decimal import Decimal
from unittest import TestCase

import test_p2_signal_report as fixtures
from test_p2_broker_feasibility import Calculator
from test_p2_capture import settings
from trading_app.p2.shadow.replay_money import MoneySource, attach_money
from trading_app.p2.shadow.synthetic import NOW, quote
from trading_app.p2.shadow.path_report_render import html_report
from trading_app.p2.storage.journal import Journal
from trading_app.services.p2_signal_report import run


def source(module=None):
    return MoneySource(settings(),module=module or Calculator(),clock=lambda:NOW)


class ReplayMoneyTests(TestCase):
    def setUp(self):
        self.fixture=fixtures.SignalReportTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)

    def case(self):
        return self.fixture.case([quote(1,3000,3001),quote(2,3020,3021)])

    def test_complete_path_uses_leg_sum_not_equal_weight_average(self):
        case=self.case()
        result=attach_money([case],source(),'0.01')
        entry=next(e['price'] for e in case['events'] if e['kind']=='SIM_ENTRY')
        expected=sum(Decimal(e['price'])-Decimal(entry) for e in case['events'] if e.get('allocation'))
        self.assertEqual(Decimal(case['money']['gross_usd']),expected)
        self.assertEqual(Decimal(result['summary']['after_commission_only_usd_sums']['RAW_SPREAD']),expected-Decimal('.14'))
        self.assertIsNone(result['confirmed_pricing_type'])
        self.assertIsNone(result['summary']['actual_account_net_usd'])

    def test_stopped_then_later_target_is_a_loss(self):
        case=self.fixture.case([quote(1,3000,3001),quote(2,2980,2981),quote(3,3020,3021)])
        self.assertTrue(case['later_target_touches'])
        attach_money([case],source(),'0.01')
        self.assertLess(Decimal(case['money']['gross_usd']),0)
        self.assertTrue(all(l['exit_reason']=='SIM_STOP' for l in case['money']['legs']))

    def test_partial_no_entry_and_uncertain_withhold_totals(self):
        for case in (self.fixture.case([quote(1,4000,4001)]),
                     self.fixture.case([quote(1,3000,3001)]),
                     self.case() | {'alternatives':[{'outcome':'UNCERTAIN'}]}):
            result=attach_money([case],source(),'0.01')
            self.assertIsNone(result['summary']['gross_usd_sum'])
            self.assertIsNone(case['money']['gross_usd'])

    def test_invalid_lots_not_rounded_and_budget_not_defaulted(self):
        case=self.case()
        attach_money([case],source(),'0.015')
        self.assertEqual(case['money']['status'],'INVALID_ALLOCATION_VOLUME')
        case=self.case()
        attach_money([case],source(),'0.01','1')
        self.assertTrue(all(t['risk_budget_comparison']=='EXCEEDS_DECLARED_BUDGET' for t in case['money']['tariffs']))

    def test_sell_exit_prices_and_break_even_supported(self):
        case=self.case()
        case['side']='SELL';case['initial_sl']='3020'
        for event in case['events']:
            if event['kind']=='SIM_ENTRY':event['price']='3000'
            if event.get('allocation')==1:event['price']='2995'
            if event.get('allocation')==2:event['price']='3000';event['kind']='SIM_STOP'
        attach_money([case],source(),'0.01')
        self.assertEqual(Decimal(case['money']['gross_usd']),5)
        self.assertEqual(Decimal(case['money']['tariffs'][1]['after_commission_only_usd']),Decimal('4.86'))

    def test_missing_native_result_and_identity_change_fail_closed(self):
        module=Calculator();module.order_calc_profit=lambda *args:None
        with self.assertRaisesRegex(RuntimeError,'UNAVAILABLE'):
            attach_money([self.case()],source(module),'0.01')
        self.assertTrue(module.closed)
        module=Calculator()
        def change(*args):
            module.account.login='CHANGED'
            return 1
        module.order_calc_profit=change
        with self.assertRaisesRegex(RuntimeError,'IDENTITY_CHANGED'):
            attach_money([self.case()],source(module),'0.01')

    def test_money_html_is_escaped_and_explicit(self):
        case=self.case();money=attach_money([case],source(),'0.01')
        case['money']['status']='<script>bad()</script>'
        text=html_report({'run_id':'r','generated_at':NOW.isoformat(),'scenario':{},'cases':[case],'money':money})
        self.assertIn('After commission ONLY',text)
        self.assertNotIn('<script>',text)
        self.assertIn('&lt;script&gt;',text)

    def test_managed_report_checks_money_and_scrubs_on_redaction(self):
        self.fixture.prepare()
        result=run(self.fixture.root,fixtures.PROVIDER,lots='0.01',money_source=source(),renderer=fixtures.fake_chart)
        self.assertIsNotNone(result['money'])
        self.assertTrue(run(self.fixture.root,fixtures.PROVIDER,command='check')['saved_report_verified'])
        report=json.loads((self.fixture.folder/'report.json').read_text())
        self.assertIn('money',report['cases'][0])
        j=Journal(self.fixture.path,{},maintenance=True)
        j.redact([next(iter(j.rows.values()))['key']])
        self.assertFalse((self.fixture.folder/'report.json').exists())
        self.assertFalse((self.fixture.folder/'index.html').exists())

    def test_failed_money_build_preserves_prior_valid_report(self):
        self.fixture.prepare()
        before=(self.fixture.folder/'report.json').read_bytes()
        module=Calculator();module.order_calc_profit=lambda *args:None
        with self.assertRaises(RuntimeError):
            run(self.fixture.root,fixtures.PROVIDER,lots='0.01',money_source=source(module),renderer=fixtures.fake_chart)
        self.assertEqual((self.fixture.folder/'report.json').read_bytes(),before)
