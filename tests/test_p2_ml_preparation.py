import hashlib
import json
import math
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from trading_app.p2.ml_preparation import digest, inventory, prepare, read_metadata

PROTOCOL = Path(__file__).resolve().parents[1] / 'docs/p2_ml_protocol.json'


class PreparationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.write('docs/p2_ml_protocol.json', json.loads(PROTOCOL.read_text()))

    def write(self, path, value):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(value), encoding='utf-8')
        return target

    def test_empty_inventory_is_not_ready_not_zero_decisions(self):
        report = prepare(self.root)
        self.assertEqual(report['status'], 'NOT_READY')
        self.assertIsNone(report['independent_decision_frequency'])
        self.assertEqual(report['training_fits'], 0)
        self.assertEqual(report['inventory']['files_inspected'], 0)

    def test_price_only_signal_selected_windows_remain_excluded(self):
        self.write('data/p2/market/history/a/manifest.json', {'manifest': {'signals': 99}})
        self.write('data/p2/market/day_audit/a/metadata.json', {
            'start': '2026-09-21T12:00:00+06:00', 'end': '2026-09-21T18:00:00+06:00',
            'tick_count': 100, 'signal_revision_order': ['PRIVATE'], 'spec': {'account': 'SECRET'}})
        result = inventory(self.root)
        self.assertEqual(result['files_inspected'], 2)
        self.assertTrue(all(not i['training_eligible'] for i in result['items']))
        self.assertNotIn('PRIVATE', json.dumps(result))
        self.assertNotIn('SECRET', json.dumps(result))
        self.assertEqual(result['items'][0]['start_utc'], '2026-09-21T06:00:00+00:00')

    def test_capture_claim_cannot_self_certify_training_eligibility(self):
        self.write('data/p2/market/a/summary.json', {'training_eligible': True})
        result = inventory(self.root)
        self.assertFalse(result['items'][0]['training_eligible'])
        self.assertEqual(result['items'][0]['category'], 'CAPTURE_SELECTION_UNVERIFIED')

    def test_calendar_acquisition_is_discovered_but_not_auto_approved(self):
        self.write('data/p2/market/independent_v1/manifest.json', {
            'selection': 'CONTIGUOUS_CALENDAR_BROKER_ONLY', 'state': 'QUERY_COMPLETE', 'rows': 100})
        result = inventory(self.root)
        self.assertEqual(result['items'][0]['category'], 'BROKER_CALENDAR_ACQUISITION')
        self.assertEqual(result['items'][0]['declared_ticks_not_verified'], 100)
        self.assertFalse(result['items'][0]['training_eligible'])

    def test_empty_frozen_training_split_reported_without_moving_dates(self):
        self.write('data/p2/market/independent_v1/manifest.json', {
            'selection': 'CONTIGUOUS_CALENDAR_BROKER_ONLY', 'state': 'QUERY_COMPLETE',
            'rows': 100, 'split_rows': {'train': 0, 'validation': 40, 'test': 60}})
        result = prepare(self.root)
        self.assertIn('FROZEN_TRAIN_SPLIT_HAS_NO_RETURNED_TICKS', result['missing_evidence'])
        self.assertNotIn('NO_VERIFIED_INDEPENDENT_CALENDAR_DATASET', result['missing_evidence'])
        self.assertEqual(result['status'], 'NOT_READY')

    def test_does_not_open_message_bodies_ticks_or_p1_outcomes(self):
        for name in ('data/p2/raw/journal.jsonl', 'data/p2/market/day_audit/a/ticks.npz',
                     'data/features/sealed/outcomes.json'):
            self.write(name, {'secret': 'do not read'})
        result = inventory(self.root)
        self.assertEqual(result['files_inspected'], 0)

    def test_inputs_unchanged_and_protocol_registration_idempotent(self):
        source = self.write('data/p2/market/a/summary.json', {'samples': 4})
        before = source.read_bytes()
        first = prepare(self.root)
        frozen = self.root / 'data/p2/reports/ml_preparation/protocol.json'
        original = frozen.read_bytes()
        second = prepare(self.root)
        self.assertEqual(first['protocol_digest'], second['protocol_digest'])
        self.assertEqual(original, frozen.read_bytes())
        self.assertEqual(source.read_bytes(), before)
        self.assertEqual(first['inventory']['items'][0]['metadata_sha256'], hashlib.sha256(before).hexdigest())

    def test_protocol_change_requires_new_experiment(self):
        prepare(self.root)
        self.write('docs/p2_ml_protocol.json', {'version': 'changed'})
        with self.assertRaisesRegex(ValueError, 'REQUIRES_NEW_EXPERIMENT'):
            prepare(self.root)

    def test_corrupt_frozen_digest_rejected(self):
        prepare(self.root)
        self.write('data/p2/reports/ml_preparation/protocol.json', {'digest': 'bad', 'protocol': {}})
        with self.assertRaisesRegex(ValueError, 'FROZEN_PROTOCOL_CORRUPT'):
            prepare(self.root)

    def test_corrupt_metadata_does_not_leak_error_text(self):
        path = self.write('data/p2/market/a/summary.json', {})
        path.write_text('PRIVATE NOT JSON')
        result = inventory(self.root)
        self.assertFalse(result['items'][0]['metadata_valid'])
        self.assertNotIn('PRIVATE', json.dumps(result))
        self.assertGreater(result['metadata_byte_budget_used'], 0)

    def test_invalid_timezone_or_interval_not_claimed_as_coverage(self):
        for start, end in [('2026-09-23', '2026-09-24'),
                           ('2026-09-24T00:00:00Z', '2026-09-23T00:00:00Z')]:
            self.write('data/p2/market/day_audit/a/metadata.json', {'start': start, 'end': end})
            self.assertFalse(inventory(self.root)['items'][0]['metadata_valid'])

    def test_file_and_total_bounds_explicitly_report_incomplete(self):
        for n in range(3):
            self.write(f'data/p2/market/{n}/summary.json', {})
        with patch('trading_app.p2.ml_preparation.MAX_FILES', 2):
            result = inventory(self.root)
            self.assertEqual(result['files_inspected'], 2)
            self.assertFalse(result['bounded_scan_complete'])
        with patch('trading_app.p2.ml_preparation.MAX_TOTAL_BYTES', 1):
            self.assertFalse(inventory(self.root)['bounded_scan_complete'])

    def test_oversize_input_rejected(self):
        path = self.write('large.json', {'value': 'oversize'})
        with patch('trading_app.p2.ml_preparation.MAX_FILE_BYTES', 4):
            with self.assertRaisesRegex(ValueError, 'TOO_LARGE'):
                read_metadata(path)

    def test_frozen_protocol_has_finite_budget_and_chronological_splits(self):
        protocol = json.loads(PROTOCOL.read_text())
        budget = protocol['models']['fit_budget']
        self.assertEqual(sum(budget[k] for k in budget if k != 'absolute_max'), budget['absolute_max'])
        self.assertEqual(budget['absolute_max'], 12)
        splits = [protocol['split'][k] for k in ('train', 'validation', 'test')]
        self.assertTrue(all(a < b for a, b in splits))
        self.assertEqual(splits[0][1], splits[1][0])
        self.assertEqual(splits[1][1], splits[2][0])
        self.assertEqual(protocol['readiness']['min_test_resolved_nonoverlapping_decisions'], math.ceil(math.log(40)/.02))
        self.assertFalse(protocol['training_enabled'])
        self.assertFalse(protocol['orders_enabled'])


if __name__ == '__main__':
    unittest.main()
