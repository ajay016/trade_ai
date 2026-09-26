import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from trading_app.p2.tp_exit_preparation import (
    PROTOCOL, OUTPUT, calendar_splits, episode_split, prepare, render,
)

SOURCE = Path(__file__).resolve().parents[1] / PROTOCOL


class ExitPreparationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.protocol = json.loads(SOURCE.read_text(encoding='utf-8'))
        self.write(PROTOCOL, self.protocol)
        self.splits = calendar_splits('2026-01-01T00:00:00Z', '2026-04-01T00:00:00Z', self.protocol)

    def write(self, path, value):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(value), encoding='utf-8')
        return target

    def episode(self, **changes):
        row = dict(warmup_at='2026-01-10T00:00:00Z', entry_at='2026-01-10T00:15:00Z',
                   actionable_at='2026-01-10T01:00:00Z',
                   last_feature_available_at='2026-01-10T01:00:00Z',
                   outcome_end_at='2026-01-10T02:00:00Z', embargo_minutes=60)
        row.update(changes)
        return episode_split(self.splits, **row)

    def test_calendar_boundaries_use_days_not_winning_rows(self):
        self.assertEqual(self.splits['train']['end'], '2026-02-24T00:00:00+00:00')
        self.assertEqual(self.splits['validation']['end'], '2026-03-14T00:00:00+00:00')
        self.assertEqual(self.episode(), ('train', 'CHRONOLOGY_ONLY_PASSED'))

    def test_invalid_calendar_windows(self):
        for start, end in [('2026-01-01', '2026-04-01'),
                           ('2026-01-01T00:01:00Z', '2026-04-01T00:00:00Z'),
                           ('2026-01-01T00:00:00Z', '2026-01-02T00:00:00Z'),
                           ('2026-01-01T00:00:00Z', '2027-01-02T00:00:00Z'),
                           ('2026-04-01T00:00:00Z', '2026-01-01T00:00:00Z')]:
            with self.subTest(start=start, end=end), self.assertRaises(ValueError):
                calendar_splits(start, end, self.protocol)

    def test_future_feature_receipt_rejected_even_when_event_is_old(self):
        self.assertEqual(self.episode(last_feature_available_at='2026-01-10T01:00:01Z')[1],
                         'INVALID_OR_FUTURE_INFORMATION')

    def test_boundary_touch_and_crossing_are_purged(self):
        for end in ['2026-02-24T00:00:00Z', '2026-02-25T00:00:00Z']:
            self.assertEqual(self.episode(outcome_end_at=end)[1], 'BOUNDARY_OR_EMBARGO_PURGED')

    def test_unresolved_and_invalid_outcome_not_counted(self):
        self.assertEqual(self.episode(outcome_end_at=None)[1], 'UNRESOLVED')
        self.assertEqual(self.episode(outcome_end_at='2026-01-10T00:59:00Z')[1], 'OUTCOME_PRECEDES_DECISION')

    def test_embargo_applies_to_full_warmup(self):
        row = dict(entry_at='2026-02-24T01:15:00Z', actionable_at='2026-02-24T02:00:00Z',
                   last_feature_available_at='2026-02-24T02:00:00Z', outcome_end_at='2026-02-24T03:00:00Z')
        self.assertEqual(self.episode(warmup_at='2026-02-24T00:59:59Z', **row)[0], None)
        self.assertEqual(self.episode(warmup_at='2026-02-24T01:00:00Z', **row)[0], 'validation')

    def test_empty_input_is_not_ready_not_a_profit_result(self):
        report = prepare(self.root)
        self.assertEqual(report['status'], 'NOT_READY')
        self.assertIsNone(report['dataset_binding'])
        self.assertEqual(report['training_fits'], 0)
        self.assertEqual(report['orders_sent'], 0)
        self.assertTrue((self.root / OUTPUT / 'index.html').exists())

    def test_registration_idempotent_and_inputs_unchanged(self):
        source = self.write('data/p2/market/a/summary.json', {'training_eligible': True})
        before = source.read_bytes()
        first = prepare(self.root)
        frozen = (self.root / OUTPUT / 'protocol.json').read_bytes()
        second = prepare(self.root)
        self.assertEqual(first['protocol_digest'], second['protocol_digest'])
        self.assertEqual(frozen, (self.root / OUTPUT / 'protocol.json').read_bytes())
        self.assertEqual(before, source.read_bytes())
        self.assertEqual(second['status'], 'NOT_READY')
        self.assertFalse(second['inventory']['items'][0]['training_eligible'])

    def test_changed_protocol_cannot_silently_replace_frozen_design(self):
        prepare(self.root)
        self.protocol['models']['absolute_max_fits'] = 99
        self.write(PROTOCOL, self.protocol)
        with self.assertRaisesRegex(ValueError, 'REQUIRES_NEW_EXPERIMENT'):
            prepare(self.root)

    def test_corrupt_frozen_protocol_rejected(self):
        self.write(OUTPUT + '/protocol.json', {'digest': 'bad', 'protocol': {}})
        with self.assertRaisesRegex(ValueError, 'FROZEN_PROTOCOL_CORRUPT'):
            prepare(self.root)

    def test_no_message_tick_or_outcome_reads(self):
        forbidden = [self.write(name, {'body': 'PRIVATE'}) for name in (
            'data/p2/raw/journal.jsonl', 'data/p2/market/day_audit/a/ticks.npz',
            'data/features/sealed/outcomes.json')]
        original = Path.open
        def guarded(path, *args, **kwargs):
            self.assertNotIn(path, forbidden)
            return original(path, *args, **kwargs)
        with patch.object(Path, 'open', guarded):
            report = prepare(self.root)
        self.assertNotIn('PRIVATE', json.dumps(report))

    def test_report_escapes_metadata_and_reports_incomplete_inventory(self):
        with patch('trading_app.p2.tp_exit_preparation.inventory', return_value={
                'bounded_scan_complete': False, 'files_inspected': 0}):
            report = prepare(self.root)
        self.assertIn('inventory is incomplete', report['missing_evidence'][-1])
        report['conclusion'] = '<script>unsafe</script>'
        self.assertNotIn('<script>', render(report, self.protocol))


if __name__ == '__main__':
    unittest.main()
