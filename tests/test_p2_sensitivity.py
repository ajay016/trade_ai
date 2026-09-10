import contextlib
from decimal import Decimal
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from test_p2_capture import settings
from test_p2_history import FakeHistory
from trading_app.p2.shadow.synthetic import NOW, message
from trading_app.p2.signals.lifecycle import build_lifecycle
from trading_app.p2.signals.pipeline import parse_journal
from trading_app.p2.signals.synthetic import CHAT, PROVIDER
from trading_app.p2.storage.journal import Journal
from trading_app.services.p2_history import choose, run as history_run
from trading_app.services.p2_historical_replay import run
from trading_app.services.p2_sensitivity import grid_choices, main


class SensitivityTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory(); self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root/'pyproject.toml').touch()
        self.path = self.root/'data/p2/raw/journal.jsonl'
        self.j = Journal(self.path,{CHAT:PROVIDER})
        self.j.commit([message(),message(2,60)])
        parse_journal(self.j,PROVIDER)

    def fixture(self):
        stack = contextlib.ExitStack()
        stack.enter_context(patch('trading_app.services.p2_history.load_retention_days',return_value=10))
        stack.enter_context(patch('trading_app.services.p2_history.load_settings',return_value=settings()))
        stack.enter_context(patch('trading_app.p2.storage.journal.utcnow',return_value=NOW))
        return stack

    def test_grid_deduplicates_numeric_values_preserves_unknown(self):
        choices = grid_choices('1,1.0,5','0,0.1','unknown,0,0.00','both')
        self.assertEqual(len(choices),8)
        self.assertEqual({c[2] for c in choices},{None,'0'})

    def test_grid_bounds_invalid_values_and_no_mutation(self):
        for args in [('1,2,3','0,1,2','0,1','both'),('NaN','0','unknown','archive'),
                     ('1','-1','unknown','archive'),('1','0','','archive')]:
            with self.assertRaises(ValueError): grid_choices(*args)
        with patch('trading_app.services.p2_historical_replay.inspect_history') as inspect:
            with self.assertRaisesRegex(ValueError,'GRID_LIMIT'):
                run(self.root,PROVIDER,'latest','both','1','0',grid=[('1','0',None)]*13)
            inspect.assert_not_called()

    def test_selection_batches_are_disjoint_and_out_of_range_empty(self):
        lifecycle = build_lifecycle(self.j,PROVIDER)
        first,total = choose(self.j,lifecycle,1)
        second,_ = choose(self.j,lifecycle,1,1)
        self.assertEqual(total,2)
        self.assertNotEqual(first[0]['key'],second[0]['key'])
        self.assertGreater(first[0]['observation']['published_at'],second[0]['observation']['published_at'])
        self.assertEqual(choose(self.j,lifecycle,1,2)[0],[])
        with self.assertRaisesRegex(ValueError,'OFFSET_INVALID'): choose(self.j,lifecycle,1,-1)

    def test_offset_resume_and_replay_keep_saved_older_signal(self):
        with self.fixture():
            report = history_run(self.root,PROVIDER,command='collect',signals=1,skip_signals=1,
                                 before_seconds=2,after_seconds=30,source_factory=FakeHistory)
            again = history_run(self.root,PROVIDER,command='collect',run_id=report['run_id'],skip_signals=0,
                                source_factory=lambda *a,**k:self.fail('must reuse pages'))
            self.assertEqual(again['skip_signals'],1)
            self.assertEqual(again['pages_downloaded'],0)
            choices = grid_choices('0,1','0','unknown,0.1','archive')
            output = run(self.root,PROVIDER,'latest','archive',*choices[0],grid=choices)
            self.assertEqual(output['sensitivity']['skip_signals'],1)
            self.assertEqual(len(output['scenarios']),4)
            self.assertTrue(all(s['states']=={'CLOSED':1} for s in output['scenarios']))
            saved = Journal(self.path,{},maintenance=True)
            groups = saved.lifecycle['historical_replay']['scenarios']
            expected = choose(saved,build_lifecycle(saved,PROVIDER),1,1)[0][0]['key']
            self.assertTrue(all(set(s['records'])=={expected} for s in groups))

    def test_saved_grid_cost_arithmetic_unknowns_repeat_and_privacy(self):
        with self.fixture():
            history_run(self.root,PROVIDER,command='collect',signals=1,skip_signals=1,
                        before_seconds=2,after_seconds=30,source_factory=FakeHistory)
            choices = grid_choices('0','0','unknown,0.1','archive')
            result = run(self.root,PROVIDER,'latest','archive',*choices[0],grid=choices)
            unknown,declared = result['scenarios']
            self.assertIsNone(unknown['sum_equal_weight_net_price_units'])
            self.assertEqual(Decimal(declared['sum_equal_weight_gross_price_units'])-
                             Decimal(declared['sum_equal_weight_net_price_units']),Decimal('0.1'))
            report = json.loads((self.root/'data/p2/reports/sensitivity_summary.json').read_text())
            self.assertEqual(result,report)
            repeat = run(self.root,PROVIDER,'latest','archive',*choices[0],grid=choices)
            self.assertFalse(repeat['snapshot_written'])
            saved = Journal(self.path,{},maintenance=True)
            saved.redact([next(iter(saved.rows.values()))['key']])
            self.assertIsNone(Journal(self.path,{},maintenance=True).lifecycle)

    def test_same_quotes_read_once_per_signal_each_verification_pass(self):
        from trading_app.services.p2_historical_replay import load_window
        with self.fixture():
            history_run(self.root,PROVIDER,command='collect',signals=1,skip_signals=1,
                        before_seconds=2,after_seconds=30,source_factory=FakeHistory)
            with patch('trading_app.services.p2_historical_replay.load_window',wraps=load_window) as reads:
                choices = grid_choices('0,1','0,0.1','unknown','archive')
                run(self.root,PROVIDER,'latest','archive',*choices[0],grid=choices)
                self.assertEqual(reads.call_count,2)

    def test_cli_private_error_is_suppressed(self):
        stream = io.StringIO()
        with patch('trading_app.services.p2_sensitivity.run',side_effect=RuntimeError('SECRET')),contextlib.redirect_stdout(stream):
            self.assertEqual(main(['--provider',PROVIDER,'--spread-scenario','archive',
                                   '--latencies','1','--slippages','0','--costs','unknown']),2)
        self.assertNotIn('SECRET',stream.getvalue())

    def test_single_price_slippage_rejection_is_explained_not_a_loss(self):
        from trading_app.p2.shadow.historical_replay import Scenario, reconstruct
        from trading_app.p2.shadow.synthetic import quote
        from trading_app.p2.signals.synthetic import envelope
        self.j.commit([message(3,120,body=envelope('BUY GOLD 3001\nSL 2990\nTP1 3010\nTP2 3020'))])
        parse_journal(self.j,PROVIDER)
        lifecycle = build_lifecycle(self.j,PROVIDER)
        row = choose(self.j,lifecycle,1)[0][0]
        result = reconstruct(row,lifecycle['events'],self.j,[quote(121,3000,3001)],
                             Scenario('ARCHIVE_DIAGNOSTIC','0','0','0.1'))
        self.assertEqual(result['status'],'NOT_EVALUATED')
        self.assertEqual(Decimal(result['provider_entry_width']),0)
        self.assertTrue(result['entry_diagnostics']['slippage_rejected_candidate'])
        self.assertIsNone(result['equal_weight_net_price_units'])
