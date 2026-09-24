from unittest import TestCase
from datetime import datetime,UTC
from trading_app.services.p2_vip_complete import summarize_pairs,week_delta,render

class CompleteReportTests(TestCase):
    def test_monthly_and_later_cohorts_are_publication_based(self):
        pairs=[dict(published_at='2026-06-01T00:00:00+00:00',legs=[dict(pnl=10,exit_ms=1,outcome='TP')],coverage_uncertain=False),
               dict(published_at='2026-08-15T00:00:00+00:00',legs=[dict(pnl=-5,exit_ms=2,outcome='SL')],coverage_uncertain=True)]
        r=summarize_pairs(pairs,datetime(2026,6,1,tzinfo=UTC))
        self.assertEqual(r['early_60_days']['net'],10);self.assertEqual(r['later_30_days']['net'],-5)
        self.assertEqual(r['quality_filtered']['net'],10)
    def test_identical_policies_have_zero_paired_week_difference(self):
        pairs=[dict(published_at='2026-06-01T00:00:00+00:00',legs=[dict(pnl=-8)])]
        r=week_delta(pairs,pairs,datetime(2026,6,1,tzinfo=UTC))
        self.assertEqual(r['paired_week_interval_95'],[0,0])
    def test_aggregate_report_explicitly_labels_unfunded_research(self):
        r=dict(signals=0,messages=0,from_utc='<script>',until_utc='end',independent={},comparisons={'10':{}},candidate_checks={},limits=['No actual orders'])
        html=render(r)
        self.assertIn('NOT returns achievable on a $100 account',html)
        self.assertNotIn('<script>',html)
