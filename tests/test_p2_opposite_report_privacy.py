"""The opposite-signal diagnostic cannot outlive its retained-source binding."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from trading_app.p2.storage.live_report_cache import invalidate, reconcile


class OppositeReportPrivacyTests(TestCase):
    def setUp(self):
        temporary = TemporaryDirectory(); self.addCleanup(temporary.cleanup)
        self.journal = Path(temporary.name)/'data/p2/raw/journal.jsonl'
        self.report = self.journal.parent.parent/'reports/opposite_signals'
        self.report.mkdir(parents=True)
        for name in ('report.json', 'index.html'):
            (self.report/name).write_text('derived diagnostic')
        (self.report/'binding.json').write_text(json.dumps({'source_fingerprint': 'original'}))

    def test_source_change_invalidates_but_unchanged_source_preserves(self):
        reconcile(self.journal, 'original')
        self.assertTrue((self.report/'report.json').exists())
        reconcile(self.journal, 'changed')
        self.assertFalse(any(self.report.iterdir()))

    def test_privacy_invalidation_removes_derived_report(self):
        invalidate(self.journal)
        self.assertFalse(any(self.report.iterdir()))
