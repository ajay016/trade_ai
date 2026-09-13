"""Date-selected cohorts remain identical through resume, replay and reports."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import json

from test_p2_capture import settings
from test_p2_history import FakeHistory
from test_p2_signal_report import fake_chart
from trading_app.p2.shadow.synthetic import NOW,message
from trading_app.p2.signals.synthetic import CHAT,PROVIDER
from trading_app.p2.signals.pipeline import parse_journal
from trading_app.p2.signals.lifecycle import build_lifecycle
from trading_app.p2.storage.journal import Journal
from trading_app.services.p2_history import choose,run,directory_for,validate_publication_date
from trading_app.services.p2_historical_replay import run as replay
from trading_app.services.p2_signal_report import run as report


class DateCohortTests(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name);(self.root/'pyproject.toml').touch()
        self.j=Journal(self.root/'data/p2/raw/journal.jsonl',{CHAT:PROVIDER})
        self.j.commit([message(1),message(2,seconds=-86400),message(3,seconds=-86401)])
        parse_journal(self.j,PROVIDER)
        for target,value in [('trading_app.services.p2_history.load_retention_days',10),
                             ('trading_app.services.p2_history.load_settings',settings()),
                             ('trading_app.p2.storage.journal.utcnow',NOW)]:
            p=patch(target,return_value=value);p.start();self.addCleanup(p.stop)

    def collect(self,**kwargs):
        return run(self.root,PROVIDER,command='collect',signals=2,before_seconds=2,after_seconds=30,
                   publication_date='2026-09-08',source_factory=FakeHistory,**kwargs)

    def test_filters_publication_date_before_applying_skip(self):
        rows,total=choose(self.j,build_lifecycle(self.j,PROVIDER),1,1,'2026-09-08')
        self.assertEqual(total,2)
        self.assertEqual(rows[0]['observation']['published_at'],message(3,seconds=-86401).published_at.isoformat())
        self.assertEqual(choose(self.j,build_lifecycle(self.j,PROVIDER),5)[1],3)

    def test_invalid_dates_rejected_before_connection(self):
        for value in ('20260908','2026-02-30','2026-9-8','yesterday',123):
            with self.assertRaisesRegex(ValueError,'PUBLICATION_DATE_INVALID'):validate_publication_date(value)

    def test_utc_day_not_offset_calendar_or_local_receipt_day(self):
        from datetime import datetime,timedelta,timezone
        self.j.commit([message(4,published_at=datetime(2026,9,9,1,30,tzinfo=timezone(timedelta(hours=6))),observed_at=NOW)])
        parse_journal(self.j,PROVIDER)
        rows,total=choose(self.j,build_lifecycle(self.j,PROVIDER),5,publication_date='2026-09-08')
        self.assertEqual(total,3)
        self.assertIn(4,[r['observation']['message_id'] for r in rows])

    def test_resume_uses_saved_date_and_does_not_download_again(self):
        result=self.collect()
        wrapper=json.loads((directory_for(self.root,result['run_id'])/'manifest.json').read_text())
        self.assertEqual(wrapper['manifest']['publication_date_utc'],'2026-09-08')
        again=run(self.root,PROVIDER,command='collect',run_id=result['run_id'],source_factory=lambda *a,**k:self.fail())
        self.assertEqual(again['signals_reviewed'],2)
        self.assertEqual(again['publication_date_utc'],'2026-09-08')
        self.assertEqual(again['pages_downloaded'],0)

    def test_resume_and_extension_cannot_override_saved_date(self):
        result=self.collect()
        with self.assertRaisesRegex(ValueError,'OVERRIDE_FORBIDDEN'):
            run(self.root,PROVIDER,command='inspect',run_id=result['run_id'],publication_date='2026-09-09')
        with self.assertRaisesRegex(ValueError,'OVERRIDE_FORBIDDEN'):
            run(self.root,PROVIDER,command='collect',extend_from=result['run_id'],after_seconds=60,
                publication_date='2026-09-09',source_factory=FakeHistory)

    def test_replay_and_report_select_same_older_day_not_newest_messages(self):
        result=self.collect()
        replay(self.root,PROVIDER,result['run_id'],'archive','1','0.1',entry_policy='touch-market')
        report(self.root,PROVIDER,run_id=result['run_id'],renderer=fake_chart)
        saved=json.loads((self.root/'data/p2/reports/signal_paths/report.json').read_text())
        self.assertEqual(saved['publication_date_utc'],'2026-09-08')
        self.assertEqual(len(saved['cases']),2)
        self.assertTrue(all(c['published_at'].startswith('2026-09-08') for c in saved['cases']))
        self.assertTrue(report(self.root,PROVIDER,command='check',run_id=result['run_id'])['saved_report_verified'])

    def test_extension_inherits_date_without_new_choice(self):
        result=self.collect()
        extended=run(self.root,PROVIDER,command='collect',extend_from=result['run_id'],after_seconds=60,
                     source_factory=FakeHistory)
        self.assertEqual(extended['publication_date_utc'],'2026-09-08')
        self.assertEqual(extended['signals_reviewed'],2)

    def test_empty_date_does_not_fall_back_to_other_signals(self):
        result=self.collect()
        pointer=(self.root/'data/p2/market/history/latest.json').read_bytes()
        with self.assertRaisesRegex(ValueError,'NO_PARSED_SIGNALS'):
            run(self.root,PROVIDER,command='collect',publication_date='2026-09-01',source_factory=FakeHistory)
        self.assertEqual((self.root/'data/p2/market/history/latest.json').read_bytes(),pointer)
