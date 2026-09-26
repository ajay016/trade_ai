"""Daily totals/coverage are reporting evidence, never strategy approval."""
from copy import deepcopy
from datetime import timedelta
from unittest import TestCase

from trading_app.p2.demo.exit_review import cohort, review, controller_health, render_review
from trading_app.p2.shadow.inputs import timestamp


def row(gross='10', net='9', shadow='12', **kw):
    return dict(observed_at='2026-09-28T12:00:00+00:00',matched=shadow is not None,
        actual=dict(profit=gross,net=net),shadow_gross_usd=shadow,native_states=['CLOSED','CLOSED'],
        decision='OPEN_PAIR',legs=[],**kw)


class DailyReviewTests(TestCase):
    def test_no_data_is_unavailable_not_a_zero_profit_or_winner(self):
        result=review([])['total']
        self.assertIsNone(result['all_closed_actual_net_usd'])
        self.assertIsNone(result['gross_difference_usd'])
        self.assertIsNone(result['comparison_coverage_pct'])
        self.assertEqual(result['observed_gross_leader'],'NO_MATCHED_RESULTS')

    def test_unmatched_loss_stays_in_actual_total_not_shadow_comparison(self):
        result=review([row(),row('-30','-31',None)])['total']
        self.assertEqual(result['all_closed_actual_net_usd'],'-22')
        self.assertEqual(result['unmatched_closed_actual_net_usd'],'-31')
        self.assertEqual(result['gross_difference_usd'],'2')
        self.assertEqual(result['comparison_coverage_pct'],50)
        self.assertEqual(result['all_closed_actual_net_outcomes'],dict(wins=1,losses=1,flat=0))

    def test_actual_net_outcomes_differ_from_gross_exit_comparison(self):
        result=review([row('1','-1','0')])['total']
        self.assertEqual(result['observed_gross_leader'],'ACTUAL_TP1_TP2')
        self.assertEqual(result['all_closed_actual_net_outcomes']['losses'],1)

    def test_all_pair_differences_and_ties_are_counted(self):
        result=review([row(),row('20','19','10'),row('0','0','0')])['total']
        self.assertEqual(result['gross_difference_usd'],'-8')
        self.assertEqual((result['tp1_improved_pairs'],result['tp1_worse_pairs'],result['tied_pairs']),(1,1,1))
        self.assertEqual(review([row(shadow='10')])['total']['observed_gross_leader'],'TIED')

    def test_bangladesh_receipt_day_crosses_utc_boundary(self):
        a=row();b=row();a['observed_at']='2026-09-28T17:59:59+00:00';b['observed_at']='2026-09-28T18:00:00+00:00'
        result=review([b,a])
        self.assertEqual([d['day'] for d in result['days']],['2026-09-28','2026-09-29'])
        self.assertEqual(sum(d['signals'] for d in result['days']),result['total']['signals'])

    def test_every_signal_has_one_bucket_and_unknown_reasons_count_once(self):
        rows=[row(),row(shadow=None)]
        for states in [[],['PENDING','PENDING'],['FILLED','CLOSED'],['CLOSED']]:
            r=row();r.update(matched=False,actual=None,native_states=states);rows.append(r)
        rows[1]['legs']=[dict(outcome='UNKNOWN',reason='QUOTE_GAP')]*2
        total=review(rows)['total']
        self.assertEqual(len(total['cohorts']),6)
        self.assertEqual(sum(total['cohorts'].values()),6)
        self.assertEqual(total['unknown_reasons'],{'QUOTE_GAP':1})

    def test_open_or_partial_does_not_count_as_closed_zero_pnl(self):
        r=row();r.update(matched=False,actual=None,native_states=['FILLED'])
        total=review([r])['total'];self.assertEqual(total['actual_closed_pairs'],0)
        self.assertIsNone(total['all_closed_actual_net_usd'])

    def test_health_requires_fresh_state_and_monitor_flag(self):
        now=timestamp('2026-09-28T12:00:00+00:00')
        state=dict(state='CONNECTED_IDLE',heartbeat_at=now.isoformat(),exit_comparison_state='MONITORING')
        self.assertTrue(controller_health(state,now)['monitor_verified'])
        self.assertEqual(controller_health(state,now+timedelta(seconds=61))['state'],'STALE_STATUS')
        self.assertFalse(controller_health(state|{'exit_comparison_state':'DEGRADED'},now)['monitor_verified'])
        self.assertEqual(controller_health(state,now-timedelta(seconds=10))['state'],'CLOCK_REGRESSION')
        self.assertEqual(controller_health({},now)['state'],'NOT_RECORDED')
        self.assertEqual(controller_health({'heartbeat_at':'invalid'},now)['state'],'INVALID_HEARTBEAT')

    def test_review_never_mutates_input_or_promotes_strategy(self):
        rows=[row()];before=deepcopy(rows);result=review(rows)
        self.assertEqual(rows,before);self.assertFalse(result['settings_changed'])
        self.assertFalse(result['additional_acceptance_gate'])
        self.assertIn('NOT_A_STRATEGY_PROMOTION',result['interpretation'])

    def test_renderer_escapes_untrusted_saved_codes(self):
        r=row();r['decision']='<script>alert(1)</script>'
        html=render_review(dict(rows=[r]))
        self.assertNotIn('<script>',html);self.assertIn('&lt;script&gt;',html)
        self.assertIn('Automatic daily review',html)
