"""Price-range evidence explains missed exact touches without manufacturing fills."""
from unittest import TestCase

from trading_app.p2.shadow.path_report import entry_quote_summary
from trading_app.p2.shadow.synthetic import at,quote


class EntryQuoteSummaryTests(TestCase):
    def row(self,side='BUY',edited=None):
        return {'observation':{'published_at':at(0),'edited_at':edited},
                'signal_parse':{'side':side,'entry_low':'3000','entry_high':'3000'}}

    def policy(self,latency='1',widen='0'):
        return {'latency_seconds':latency,'widen_per_side':widen}

    def test_bracketing_quotes_do_not_become_a_touch_or_execution(self):
        r=entry_quote_summary(self.row(),[quote(1,2998,2999),quote(2,3000,3001)],self.policy())
        self.assertTrue(r['prices_on_both_sides']);self.assertTrue(r['exact_price_required'])
        self.assertEqual(r['zone_quote_count'],0);self.assertFalse(r['execution_inferred'])
        self.assertEqual((r['minimum'],r['maximum']),('2999','3001'))

    def test_edited_snapshot_plus_latency_excludes_earlier_quotes(self):
        r=entry_quote_summary(self.row(edited=at(5)),[quote(1,2999,3000),quote(5,2999,3000),quote(6,3000,3001)],self.policy())
        self.assertEqual(r['active_at'],at(6));self.assertEqual(r['quote_count'],1)
        self.assertEqual(r['zone_quote_count'],0);self.assertEqual(r['first_quote']['at'],at(6))

    def test_sell_uses_bid_and_widening_not_ask_or_slipped_fill(self):
        r=entry_quote_summary(self.row('SELL'),[quote(1,3001,3002)],self.policy(widen='1'))
        self.assertEqual(r['quote_side'],'bid');self.assertEqual(r['zone_quote_count'],1)
        self.assertEqual(r['minimum'],'3000')

    def test_buy_widening_and_inclusive_zone_bounds(self):
        row=self.row();row['signal_parse']['entry_high']='3001'
        r=entry_quote_summary(row,[quote(1,2998,2999),quote(2,2999,3000)],self.policy(widen='1'))
        self.assertEqual(r['zone_quote_count'],2);self.assertFalse(r['exact_price_required'])

    def test_empty_window_and_missing_scenario_remain_unknown(self):
        r=entry_quote_summary(self.row(),[],self.policy())
        self.assertEqual(r['quote_count'],0);self.assertIsNone(r['minimum']);self.assertIsNone(r['first_quote'])
        self.assertFalse(r['prices_on_both_sides'])
        self.assertIsNone(entry_quote_summary(self.row(),[],None))
