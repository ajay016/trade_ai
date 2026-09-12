"""Invented settings/prices only; tests never connect to Telegram or MT5."""

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest import TestCase
from unittest.mock import patch
import json

from trading_app.p2.shadow.scenario import draft, validate, bind, bound_assumptions, load
from trading_app.p2.shadow.quote_capture import capture, materialize, read_log
from trading_app.p2.shadow.synthetic import NOW, assumptions, message
from trading_app.p2.signals.synthetic import CHAT, PROVIDER
from trading_app.p2.storage.journal import Journal
from trading_app.services.p2_capture import run as collect
from trading_app.services.p2_capture_selftest import FakeClock, FakeQuoteSource
from trading_app.services.p2_live_report import run as report
from trading_app.services.p2_scenario import run


class ScenarioTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name); (self.root / 'pyproject.toml').touch()
        self.clock = FakeClock(); self.source = FakeQuoteSource(self.clock)
        self.source.synthetic = False  # Fake adapter exercises production provenance branch.
        self.plan = draft(PROVIDER, self.source.specification())
        self.plan['parameters'].update({k: v for k, v in assumptions(evidence='UNVERIFIED_SCENARIO').to_dict().items()
                                        if k not in {'valid_from', 'valid_until'}})
        self.file = 'data/p2/market/shadow_scenario.json'
        self.path = self.root / self.file
        self.path.parent.mkdir(parents=True)
        self.path.write_text(json.dumps(self.plan))
        for target, value in [('trading_app.p2.storage.journal.utcnow', NOW),
                              ('trading_app.services.p2_live_report.load_retention_days', 10)]:
            p = patch(target, return_value=value); p.start(); self.addCleanup(p.stop)
        self.journal = Journal(self.root / 'data/p2/raw/journal.jsonl', {CHAT: PROVIDER})
        self.journal.commit([message()])

    def capture(self, plan=True):
        result = capture(self.source, self.path.parent, seconds=4, interval=1, stop=Event(),
                         clock=self.clock.now, monotonic=lambda: self.clock.seconds, sleep=self.clock.sleep,
                         scenario=self.plan if plan else None)
        self.run_id = result['run_id']; self.directory = self.path.parent / self.run_id
        return result

    def test_draft_has_nine_missing_choices_and_preserves_existing_file(self):
        self.capture(False)
        with self.assertRaisesRegex(ValueError, 'NO_OVERWRITE'):
            run(self.root, 'draft', self.file, PROVIDER)
        new = 'data/p2/market/new_scenario.json'
        r = run(self.root, 'draft', new, PROVIDER)
        self.assertEqual(len(r['missing_fields']), 9)
        self.assertIn('max_combined_risk_usd', r['missing_fields'])
        self.assertIsNone(r['lots_total_per_signal'])
        self.assertEqual(run(self.root, 'check', new), r)

    def test_ready_check_explains_two_allocations(self):
        r = run(self.root, 'check', self.file)
        self.assertEqual(r['status'], 'P2_SCENARIO_READY')
        self.assertEqual(r['lots_total_per_signal'], '0.02')
        self.assertFalse(r['scenario_precommitted'])

    def test_invalid_numbers_keys_and_evidence_rejected(self):
        for key, value in [('max_combined_risk_usd', 'NaN'), ('lots_per_allocation', '0.015'),
                           ('latency_seconds', -1), ('evidence', 'MEASURED_LOCAL')]:
            plan = deepcopy(self.plan); plan['parameters'][key] = value
            with self.assertRaises(ValueError): validate(plan)
        plan = deepcopy(self.plan); plan['parameters']['invented_setting'] = 1
        with self.assertRaises(ValueError): validate(plan)

    def test_incomplete_rejected_before_any_client_is_constructed(self):
        self.plan['parameters']['max_combined_risk_usd'] = None
        self.path.write_text(json.dumps(self.plan))
        with patch('trading_app.services.p2_capture.LocalMT5Source') as adapter:
            with self.assertRaisesRegex(ValueError, 'INCOMPLETE'):
                collect(self.root, seconds=4, interval=1, scenario_file=self.file)
            adapter.assert_not_called()

    def test_snapshot_written_before_first_poll_and_independent_of_draft(self):
        original = self.source.poll
        def poll():
            directories = list(self.path.parent.glob('20*-*'))
            rows, _, _ = read_log(directories[0])
            self.assertEqual(rows[0]['payload']['scenario_binding']['plan'], self.plan)
            return original()
        self.source.poll = poll
        result = self.capture()
        self.assertTrue(result['replay_assumptions_complete'])
        self.plan['parameters']['max_combined_risk_usd'] = '999'
        self.assertEqual(materialize(self.directory), result)
        self.assertNotEqual(result['scenario_binding']['plan'], self.plan)

    def test_changed_broker_facts_prevent_sampling(self):
        self.plan['parameters']['contract_size'] = '10'
        with self.assertRaisesRegex(ValueError, 'SYMBOL_FACTS_MISMATCH'): self.capture()
        self.assertEqual(self.source.calls, 0)
        self.assertTrue(self.source.closed)

    def test_report_round_trip_ignores_later_draft_edits_forbids_override(self):
        self.capture()
        r = report(self.root, PROVIDER, run_id=self.run_id)
        self.assertTrue(r['scenario_precommitted'])
        self.path.write_text('{}')
        self.assertTrue(report(self.root, PROVIDER, command='check', run_id=self.run_id)['saved_report_verified'])
        with self.assertRaisesRegex(ValueError, 'OVERRIDE_FORBIDDEN'):
            report(self.root, PROVIDER, run_id=self.run_id, assumptions_file=self.file)

    def test_bound_stale_capture_reports_no_money(self):
        original = self.source.poll
        self.source.poll = lambda: original() | {'quality': 'STALE_QUOTE'}
        self.capture()
        r = report(self.root, PROVIDER, run_id=self.run_id)
        self.assertTrue(r['scenario_precommitted'])
        self.assertEqual(r['readiness'], 'CAPTURE_NOT_REPLAY_READY')
        self.assertIsNone(r['summary']['all_selected_gross_usd'])

    def test_wrong_provider_late_timestamp_and_digest_rejected(self):
        result = self.capture()
        with self.assertRaises(ValueError): bound_assumptions(result, 'other_provider')
        for key, value in [('recorded_at', '2026-09-09T12:01:00+00:00'), ('digest', '0' * 64)]:
            changed = deepcopy(result); changed['scenario_binding'][key] = value
            with self.assertRaises(ValueError): bound_assumptions(changed, PROVIDER)

    def test_raw_snapshot_modification_invalidates_report(self):
        self.capture(); report(self.root, PROVIDER, run_id=self.run_id)
        file = self.directory / 'capture.jsonl'
        text = file.read_text(); file.write_text(text.replace('UNVERIFIED_SCENARIO', 'MEASURED_LOCAL', 1))
        with self.assertRaisesRegex(ValueError, 'INVALID_REBUILD'):
            report(self.root, PROVIDER, command='check', run_id=self.run_id)
        self.assertFalse((self.root / 'data/p2/reports/live_shadow/report.json').exists())

    def test_invented_two_targets_replay_with_frozen_settings(self):
        bids = iter(('3000', '3010', '3011', '3020'))
        def poll():
            from decimal import Decimal
            self.clock.sleep(.01)
            bid = next(bids)
            return {'received_at': self.clock.now().isoformat(), 'event_at': self.clock.now().isoformat(),
                    'bid': bid, 'ask': str(Decimal(bid) + 1), 'quality': 'OK'}
        self.source.poll = poll
        self.capture()
        r = report(self.root, PROVIDER, run_id=self.run_id)
        self.assertEqual(r['summary']['completed_simulations'], 1)
        self.assertTrue(r['scenario_precommitted'])
        self.assertTrue(report(self.root, PROVIDER, command='check', run_id=self.run_id)['saved_report_verified'])

    def test_oversized_file_and_outside_directory_rejected(self):
        self.path.write_text(' ' * 16001)
        with self.assertRaisesRegex(ValueError, 'FILE_LIMIT'): load(self.path)
        with self.assertRaises(ValueError): run(self.root, 'check', 'outside.json')

    def test_scenario_cannot_be_used_for_quotes_only(self):
        with patch('trading_app.services.p2_capture.LocalMT5Source') as adapter:
            with self.assertRaisesRegex(ValueError, 'PAIRED_CAPTURE_REQUIRED'):
                collect(self.root, seconds=4, interval=1, quotes_only=True, scenario_file=self.file)
            adapter.assert_not_called()

    def test_provider_must_already_be_allowlisted(self):
        from types import SimpleNamespace
        with patch('trading_app.services.p2_capture.load_settings'), \
                patch('trading_app.services.p2_capture.LocalMT5Source') as adapter, \
                patch('trading_app.services.p2_capture.load_recorder_settings',
                      return_value=SimpleNamespace(providers={CHAT: 'different_provider'})):
            with self.assertRaisesRegex(ValueError, 'NOT_ALLOWLISTED'):
                collect(self.root, seconds=4, interval=1, scenario_file=self.file)
            adapter.return_value.initialize.assert_not_called()
