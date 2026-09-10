from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from test_p2_capture import settings
from test_p2_history import FakeHistory
from trading_app.p2.shadow.historical_replay import Scenario, reconstruct
from trading_app.p2.shadow.synthetic import NOW, message, quote
from trading_app.p2.signals.lifecycle import build_lifecycle
from trading_app.p2.signals.pipeline import parse_journal
from trading_app.p2.signals.synthetic import CHAT, PROVIDER, envelope
from trading_app.p2.storage.journal import Journal
from trading_app.services.p2_history import choose, directory_for, run, validate_bounds
from trading_app.services.p2_historical_replay import run as replay


class ExtendedHistoryTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory(); self.addCleanup(temp.cleanup)
        self.root = Path(temp.name); (self.root/'pyproject.toml').touch()
        self.path = self.root/'data/p2/raw/journal.jsonl'
        self.j = Journal(self.path,{CHAT:PROVIDER})
        self.j.commit([message(),message(2,60)])
        parse_journal(self.j,PROVIDER)
        for target,value in [('trading_app.services.p2_history.load_retention_days',10),
                             ('trading_app.services.p2_history.load_settings',settings()),
                             ('trading_app.p2.storage.journal.utcnow',NOW)]:
            p = patch(target,return_value=value); p.start(); self.addCleanup(p.stop)

    def parent(self,before=30,after=30):
        return run(self.root,PROVIDER,command='collect',signals=1,skip_signals=1,
                   before_seconds=before,after_seconds=after,source_factory=FakeHistory)

    def test_extension_preserves_parent_reuses_whole_pages_and_resumes_budget(self):
        parent = self.parent(); folder = directory_for(self.root,parent['run_id'])
        originals = {p.name:p.read_bytes() for p in folder.glob('*.json')}
        partial = run(self.root,PROVIDER,command='collect',extend_from=parent['run_id'],after_seconds=150,
                      max_new_pages=1,source_factory=FakeHistory)
        self.assertEqual(partial['status'],'P2_HISTORY_PARTIAL')
        self.assertEqual(partial['pages_inherited'],1)
        self.assertEqual(partial['pages_downloaded'],1)
        self.assertFalse(partial['saved_review_verified'])
        child = directory_for(self.root,partial['run_id'])
        self.assertEqual((folder/'w00-p000.json').read_bytes(),(child/'w00-p000.json').read_bytes())
        # No partial outcomes replace the last completed review.
        self.assertEqual(Journal(self.path,{},maintenance=True).lifecycle['history_review']['run_id'],parent['run_id'])
        with self.assertRaisesRegex(ValueError,'INCOMPLETE_RESUME_REQUIRED'):
            run(self.root,PROVIDER,command='inspect',run_id=partial['run_id'])
        done = run(self.root,PROVIDER,command='collect',run_id=partial['run_id'],max_new_pages=1,source_factory=FakeHistory)
        self.assertEqual(done['pages_downloaded'],1)
        self.assertEqual(done['skip_signals'],1)
        self.assertTrue(done['saved_review_verified'])
        self.assertEqual(originals,{p.name:p.read_bytes() for p in folder.glob('*.json')})
        again = run(self.root,PROVIDER,command='inspect',run_id=done['run_id'])
        self.assertFalse(again['snapshot_written'])

    def test_partial_last_parent_page_is_refetched_without_rewriting_parent(self):
        parent = self.parent(before=2,after=30)
        done = run(self.root,PROVIDER,command='collect',extend_from=parent['run_id'],after_seconds=90,source_factory=FakeHistory)
        self.assertEqual(done['pages_inherited'],0)
        self.assertEqual(done['pages_downloaded'],2)

    def test_extension_fixes_original_selection_and_rejects_changed_sources(self):
        parent = self.parent()
        self.j = Journal(self.path,{},maintenance=True)
        self.j.redact([next(iter(self.j.rows.values()))['key']])
        with self.assertRaisesRegex(ValueError,'SOURCE_CHANGED'):
            run(self.root,PROVIDER,command='collect',extend_from=parent['run_id'],after_seconds=90)

    def test_bounds_budget_and_shrinking_extension(self):
        validate_bounds(5,300,18000,True)
        with self.assertRaisesRegex(ValueError,'BOUNDS_INVALID'): validate_bounds(5,300,18000)
        with self.assertRaisesRegex(ValueError,'BOUNDS_INVALID'): validate_bounds(5,300,21600,True)
        with self.assertRaisesRegex(ValueError,'PAGE_BUDGET_INVALID'):
            run(self.root,PROVIDER,command='collect',max_new_pages=361)
        parent = self.parent()
        with self.assertRaisesRegex(ValueError,'MUST_GROW'):
            run(self.root,PROVIDER,command='collect',extend_from=parent['run_id'],after_seconds=30)

    def test_long_manifest_offline_resume_validation_and_hash(self):
        parent = self.parent()
        partial = run(self.root,PROVIDER,command='collect',extend_from=parent['run_id'],after_seconds=18000,
                      max_new_pages=1,source_factory=FakeHistory)
        # Saved long-window bounds survive default short CLI arguments on resume.
        with self.assertRaisesRegex(ValueError,'INCOMPLETE_RESUME_REQUIRED'):
            run(self.root,PROVIDER,command='inspect',run_id=partial['run_id'])
        p = directory_for(self.root,parent['run_id'])/'manifest.json'
        wrapper = json.loads(p.read_text()); wrapper['manifest']['skip_signals']=0
        p.write_text(json.dumps(wrapper))
        with self.assertRaisesRegex(ValueError,'HASH_MISMATCH'):
            run(self.root,PROVIDER,command='collect',run_id=partial['run_id'])

    def outcome(self,body,quotes,mode):
        self.j.commit([message(len(self.j.rows)+1,120,body=envelope(body))]); parse_journal(self.j,PROVIDER)
        lifecycle = build_lifecycle(self.j,PROVIDER); row = choose(self.j,lifecycle,1)[0][0]
        return reconstruct(row,lifecycle['events'],self.j,quotes,Scenario('ARCHIVE_DIAGNOSTIC','0','0','0.1',entry_policy=mode))

    def test_buy_touch_market_accepts_declared_slippage_but_strict_does_not(self):
        body='BUY GOLD 3001\nSL 2990\nTP1 3010\nTP2 3020'
        quotes=[quote(121,3000,3001),quote(122,3020,3021)]
        strict=self.outcome(body,quotes,'strict-zone'); market=self.outcome(body,quotes,'touch-market')
        self.assertEqual(strict['status'],'NOT_EVALUATED')
        self.assertEqual(market['entry'],'3001.1')
        self.assertEqual(market['status'],'CLOSED')
        self.assertIsNone(market['net_pnl_usd'])

    def test_sell_touch_market_uses_bid_and_adverse_direction(self):
        result=self.outcome('SELL GOLD 3001\nSL 3010\nTP1 2990\nTP2 2980',
                            [quote(121,3001,3002),quote(122,2979,2980)],'touch-market')
        self.assertEqual(result['entry'],'3000.9')
        self.assertEqual(result['status'],'CLOSED')

    def test_market_mode_still_requires_touch_and_valid_geometry(self):
        result=self.outcome('BUY GOLD 3001\nSL 2990\nTP1 3010\nTP2 3020',
                            [quote(121,3002,3003)],'touch-market')
        self.assertEqual(result['status'],'NOT_EVALUATED')
        result=self.outcome('BUY GOLD 3001\nSL 3000.5\nTP1 3010\nTP2 3020',
                            [quote(121,3000,3001)],'touch-market')
        self.assertEqual(result['reason'],'INVALID_ENTRY_PROTECTION_GEOMETRY')

    def test_policy_grid_counts_both_modes_before_mutation(self):
        with self.assertRaisesRegex(ValueError,'GRID_LIMIT'):
            replay(self.root,PROVIDER,'latest','both','1','0',grid=[('1','0',None)]*7,entry_policy='both')
        with self.assertRaisesRegex(ValueError,'ENTRY_POLICY_INVALID'):
            Scenario('ARCHIVE_DIAGNOSTIC','0','0','0',entry_policy='guess')

    def test_saved_comparison_includes_both_entry_modes(self):
        parent=self.parent()
        result=replay(self.root,PROVIDER,parent['run_id'],'archive','0','0.1',grid=[('0','0.1',None)],entry_policy='both')
        self.assertEqual({s['scenario']['entry_policy'] for s in result['scenarios']},{'strict-zone','touch-market'})
        self.assertTrue(result['saved_replay_verified'])
