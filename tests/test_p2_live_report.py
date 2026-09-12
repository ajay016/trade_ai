from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest import TestCase
from unittest.mock import patch
import json

from trading_app.p2.schemas import CaptureMode
from trading_app.p2.shadow.live_report import evaluate,render
from trading_app.p2.shadow.synthetic import NOW,at,message,two_target_quotes,assumptions
from trading_app.p2.signals.synthetic import CHAT,PROVIDER
from trading_app.p2.signals.pipeline import parse_journal
from trading_app.p2.signals.lifecycle import build_lifecycle
from trading_app.p2.storage.journal import Journal
from trading_app.p2.shadow.quote_capture import capture
from trading_app.services.p2_capture_selftest import FakeClock,FakeQuoteSource
from trading_app.services.p2_live_report import run


class LiveReportTests(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name);(self.root/'pyproject.toml').touch()
        self.path=self.root/'data/p2/raw/journal.jsonl'
        self.j=Journal(self.path,{CHAT:PROVIDER})
        p=patch('trading_app.p2.storage.journal.utcnow',return_value=NOW);p.start();self.addCleanup(p.stop)
        p=patch('trading_app.services.p2_live_report.load_retention_days',return_value=10);p.start();self.addCleanup(p.stop)
        self.policy=assumptions(evidence='UNVERIFIED_SCENARIO')
        self.cap={'started_at':at(0),'ended_at':at(5),'quote_provenance':'LIVE_CAPTURE','quotes_exported':True,
                  'measured_symbol_facts':{k:getattr(self.policy,k) for k in
                     ('contract_size','volume_min','volume_max','volume_step','stops_distance','freeze_distance')}}

    def evaluate(self,events=None,cap=None,policy=True):
        self.j.commit(events or [message()]);parse_journal(self.j,PROVIDER)
        return evaluate(self.j,build_lifecycle(self.j,PROVIDER),cap or self.cap,
                        [replace(q,provenance='LIVE_CAPTURE') for q in two_target_quotes()],
                        self.policy if policy else None)

    def test_two_live_targets_and_lot_labels(self):
        r=self.evaluate()
        self.assertEqual(r['summary']['completed_simulations'],1)
        from decimal import Decimal
        self.assertEqual(Decimal(r['summary']['all_selected_after_commission_only_usd']),Decimal('27.46'))
        self.assertEqual((r['lots_tp1'],r['lots_tp2'],r['lots_total_per_signal']),('0.01','0.01','0.02'))
        self.assertFalse(r['scenario_precommitted']);self.assertFalse(r['orders_enabled'])
        self.assertIn('lots TOTAL per signal',render(r))

    def test_backfill_and_receipts_outside_window_not_selected(self):
        r=self.evaluate([message(capture_mode=CaptureMode.BACKFILL),message(2,seconds=-1),message(3,seconds=6)])
        self.assertEqual(r['summary']['selected_live_signals'],0)
        self.assertEqual(r['selection_counts']['BACKFILL_NOT_LIVE'],1)
        self.assertEqual(r['selection_counts']['FIRST_RECEIPT_OUTSIDE_CAPTURE'],2)
        self.assertIsNone(r['summary']['all_selected_after_commission_only_usd'])

    def test_no_scenario_never_invents_risk_or_money(self):
        r=self.evaluate(policy=False)
        self.assertEqual(r['readiness'],'SCENARIO_REQUIRED')
        self.assertIsNone(r['lots_total_per_signal'])
        self.assertIsNone(r['summary']['all_selected_gross_usd'])

    def test_post_window_provider_update_cannot_change_path(self):
        r=self.evaluate([message(),message(2,seconds=20,body='CLOSE NOW',reply=1)])
        self.assertEqual(r['summary']['completed_simulations'],1)

    def test_bad_capture_blocks_outcomes(self):
        r=self.evaluate(cap=self.cap | {'quotes_exported':False})
        self.assertEqual(r['readiness'],'CAPTURE_NOT_REPLAY_READY')
        self.assertIsNone(r['summary']['all_selected_gross_usd'])

    def test_spec_mismatch_and_synthetic_capture_rejected(self):
        for cap in (self.cap | {'quote_provenance':'SYNTHETIC'},
                    self.cap | {'measured_symbol_facts':self.cap['measured_symbol_facts'] | {'contract_size':'10'}}):
            with self.assertRaises(ValueError):self.evaluate(cap=cap)

    def prepare(self):
        self.j.commit([message()]);parse_journal(self.j,PROVIDER)
        clock=FakeClock();source=FakeQuoteSource(clock);source.synthetic=False
        self.capture=capture(source,self.root/'data/p2/market',seconds=4,interval=1,stop=Event(),
                             clock=clock.now,monotonic=lambda:clock.seconds,sleep=clock.sleep)
        self.run_id=self.capture['run_id'];self.folder=self.root/'data/p2/reports/live_shadow'
        run(self.root,PROVIDER,run_id=self.run_id)

    def test_real_file_build_check_redaction_and_unknown_files_preserved(self):
        self.prepare()
        self.assertTrue(run(self.root,PROVIDER,command='check',run_id=self.run_id)['saved_report_verified'])
        (self.folder/'owner.txt').write_text('keep')
        Journal(self.path,{},maintenance=True).redact([next(iter(self.j.rows.values()))['key']])
        self.assertFalse((self.folder/'report.json').exists())
        self.assertTrue((self.folder/'owner.txt').exists())

    def test_money_recompute_and_assumptions_tamper_invalidates(self):
        self.prepare()
        file=self.root/'data/p2/market/scenario.json';file.write_text(json.dumps(self.policy.to_dict()))
        run(self.root,PROVIDER,run_id=self.run_id,assumptions_file='data/p2/market/scenario.json')
        self.assertTrue(run(self.root,PROVIDER,command='check',run_id=self.run_id)['saved_report_verified'])
        file.write_text('{}')
        with self.assertRaisesRegex(ValueError,'INVALID_REBUILD'):
            run(self.root,PROVIDER,command='check',run_id=self.run_id)
        self.assertFalse((self.folder/'report.json').exists())

    def test_tampered_html_and_incomplete_binding_scrubbed(self):
        self.prepare();(self.folder/'index.html').write_text('tampered')
        with self.assertRaisesRegex(ValueError,'INVALID_REBUILD'):
            run(self.root,PROVIDER,command='check',run_id=self.run_id)
        run(self.root,PROVIDER,run_id=self.run_id)
        (self.folder/'binding.json').unlink()
        Journal(self.path,{},maintenance=True)
        self.assertFalse((self.folder/'index.html').exists())

    def test_expiry_scrubs_report_and_escapes_html(self):
        self.prepare()
        j=Journal(self.path,{},maintenance=True)
        from datetime import timedelta
        j.expire(1,now=NOW+timedelta(days=2))
        self.assertFalse((self.folder/'index.html').exists())
        r=self.evaluate();r['readiness']='<script>bad()</script>'
        self.assertNotIn('<script>',render(r))
