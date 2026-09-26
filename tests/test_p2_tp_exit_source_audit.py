import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from trading_app.p2.tp_exit_preparation import prepare, PROTOCOL, OUTPUT
from trading_app.p2.tp_exit_source_audit import coverage, verify_archive, audit_sources

SOURCE = Path(__file__).resolve().parents[1] / PROTOCOL


class SourceAuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.protocol = json.loads(SOURCE.read_text(encoding='utf-8'))
        self.write(PROTOCOL, self.protocol)

    def write(self, name, value):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value), encoding='utf-8')
        return path

    def archive(self):
        path = self.root / 'data/p2/market/independent_v1/p0000.npz'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b'opaque fixture: do not decode ticks')
        raw = path.read_bytes()
        manifest = dict(selection='CONTIGUOUS_CALENDAR_BROKER_ONLY', state='QUERY_COMPLETE',
                        first_event_at='2026-06-19T00:00:00.138Z',
                        last_event_at='2026-09-22T23:59:58.238Z', rows=3, payload_bytes=len(raw),
                        pages=[dict(file='p0000.npz', rows=3, bytes=len(raw),
                                    sha256=hashlib.sha256(raw).hexdigest())])
        self.write('data/p2/market/independent_v1/manifest.json', manifest)
        return path, manifest

    def test_actual_example_calendar_cannot_supply_thirty_market_dates(self):
        _, manifest = self.archive()
        result = coverage(manifest['first_event_at'], manifest['last_event_at'], self.protocol)
        self.assertEqual(result['enclosing_calendar_days'], 96)
        self.assertEqual(result['optimistic_test_calendar_days'], 20)
        self.assertFalse(result['calendar_capacity_passes_necessary_bound'])

    def test_partial_and_weekend_days_are_optimistic_not_market_counts(self):
        result = coverage('2026-06-26T14:23:56Z', '2026-09-24T14:23:56Z', self.protocol)
        self.assertEqual(result['enclosing_calendar_days'], 91)
        self.assertEqual(result['optimistic_test_calendar_days'], 19)
        self.assertIn('partial days', result['interpretation'])

    def test_hashes_and_totals_verified_without_loading_ticks(self):
        path, manifest = self.archive()
        before = path.read_bytes()
        result = verify_archive(self.root, manifest)
        self.assertEqual(result['status'], 'HASHES_MATCH')
        self.assertEqual(result['files_verified'], 1)
        self.assertFalse(result['tick_values_revalidated'])
        self.assertEqual(before, path.read_bytes())

    def test_modified_same_size_payload_fails_hash(self):
        path, manifest = self.archive()
        path.write_bytes(b'x' * path.stat().st_size)
        with self.assertRaisesRegex(ValueError, 'HASH_MISMATCH'):
            verify_archive(self.root, manifest)

    def test_missing_or_truncated_file_not_accepted(self):
        path, manifest = self.archive()
        path.write_bytes(b'x')
        with self.assertRaisesRegex(ValueError, 'SIZE_MISMATCH'):
            verify_archive(self.root, manifest)
        path.unlink()
        with self.assertRaises(OSError):
            verify_archive(self.root, manifest)

    def test_duplicate_and_path_escape_rejected(self):
        _, manifest = self.archive()
        manifest['pages'] *= 2
        with self.assertRaisesRegex(ValueError, 'FILE_INVALID'):
            verify_archive(self.root, manifest)
        manifest['pages'] = [dict(manifest['pages'][0], file='../private.npz')]
        with self.assertRaisesRegex(ValueError, 'FILE_INVALID'):
            verify_archive(self.root, manifest)

    def test_bounds_and_total_mismatch(self):
        _, manifest = self.archive()
        with patch('trading_app.p2.tp_exit_source_audit.MAX_BYTES', 1):
            with self.assertRaisesRegex(ValueError, 'BYTE_BOUND'):
                verify_archive(self.root, manifest)
        manifest['rows'] = 4
        with self.assertRaisesRegex(ValueError, 'TOTAL_MISMATCH'):
            verify_archive(self.root, manifest)
        manifest['pages'] = []
        with self.assertRaisesRegex(ValueError, 'PAGE_BOUND'):
            verify_archive(self.root, manifest)

    def test_requested_year_does_not_impersonate_returned_history(self):
        _, manifest = self.archive()
        manifest['requested_from_utc'] = '2025-09-23T00:00:00Z'
        self.write('data/p2/market/independent_v1/manifest.json', manifest)
        result = audit_sources(self.root, self.protocol)
        self.assertEqual(result['sources'][0]['coverage']['enclosing_calendar_days'], 96)
        self.assertEqual(result['status'], 'CLOSED_NOT_READY')
        self.assertEqual(result['sources'][1]['status'], 'UNAVAILABLE_OR_INVALID')

    def test_longer_calendar_alone_never_certifies_ready(self):
        _, manifest = self.archive()
        manifest['first_event_at'] = '2026-01-01T00:00:00Z'
        self.write('data/p2/market/independent_v1/manifest.json', manifest)
        result = audit_sources(self.root, self.protocol)['sources'][0]
        self.assertTrue(result['coverage']['calendar_capacity_passes_necessary_bound'])
        self.assertEqual(result['status'], 'NOT_READY')
        self.assertIn('NO_REGISTERED_RUNNER_SETUP_OR_EPISODES', result['remaining'])

    def test_report_integration_unchanged_registration_no_private_values(self):
        _, manifest = self.archive()
        manifest['current_specification_only'] = {'account': 'SECRET'}
        self.write('data/p2/market/independent_v1/manifest.json', manifest)
        prepare(self.root)
        frozen = self.root / OUTPUT / 'protocol.json'
        before = frozen.read_bytes()
        result = prepare(self.root, audit_data=True)
        self.assertEqual(result['preparation_status'], 'SOURCE_ATTEMPT_CLOSED_NOT_READY')
        self.assertEqual(before, frozen.read_bytes())
        self.assertNotIn('SECRET', json.dumps(result))
        html = (self.root / OUTPUT / 'index.html').read_text(encoding='utf-8')
        self.assertIn('CLOSED_NOT_READY', html)
        self.assertIn('30 actual test market dates', html)

    def test_only_known_sources_opened_errors_redacted(self):
        self.write('data/p2/reports/vip_history.json', {'from_utc': 'SECRET', 'until_utc': 'SECRET'})
        forbidden = self.write('data/p2/raw/journal.jsonl', {'body': 'PRIVATE'})
        original = Path.open
        def guarded(path, *args, **kwargs):
            self.assertNotEqual(path, forbidden)
            return original(path, *args, **kwargs)
        with patch.object(Path, 'open', guarded):
            result = audit_sources(self.root, self.protocol)
        self.assertNotIn('SECRET', json.dumps(result))
        self.assertNotIn('PRIVATE', json.dumps(result))


if __name__ == '__main__':
    unittest.main()
