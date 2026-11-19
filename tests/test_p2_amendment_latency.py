import json
import tempfile
from datetime import date
from pathlib import Path
from unittest import TestCase

from trading_app.services.p2_amendment_latency import measure, summary


class AmendmentLatencyTests(TestCase):
    day = date(2026, 11, 19)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def workspace(self, name):
        path = self.root / name
        path.mkdir()
        row = dict(revision='r1', key='msg', provider_id='channel',
                   observation=dict(capture_mode='LIVE_CAPTURE', observed_at='2026-11-20T00:00:00+06:00'))
        (path / 'messages.jsonl').write_text(json.dumps({'rows': [row]}) + '\n')
        operations = [dict(operation=dict(action='AMEND_PROTECTION', allocation=i), key=str(i),
                           client_key='client' + str(i)) for i in (1, 2)]
        detail = dict(revision='r1', operations=operations, at='2026-11-19T18:00:01Z',
                      deadline='2026-11-19T18:00:05Z', outcomes={'1': 'CONFIRMED', '2': 'P2_MANAGEMENT_EXPIRED'})
        (path / 'native.provisional.json').write_text(json.dumps({'details': {'msg': detail}}))
        action = dict(operations[0], status='CONFIRMED', created_at='2026-11-19T18:00:02Z',
                      confirmed_at='2026-11-19T18:00:06Z')
        (path / 'native.management.json').write_text(json.dumps({'actions': {'1': action}}))
        return path

    def test_deduplicates_traffic_but_measures_each_account_and_each_leg(self):
        a, b = self.workspace('a'), self.workspace('b')
        (b / 'native.management.json').unlink()
        report = measure([a, b, a], self.day, self.day)
        self.assertEqual(report['account_batches'], 2)
        self.assertEqual(report['busiest_observed_quarter_hour']['distinct_messages'], 1)
        metrics = report['milliseconds']
        self.assertEqual(metrics['receipt_to_prepared']['n'], 2)
        self.assertEqual(metrics['tp1_intent_to_confirmation'], dict(n=1, p50=4000, p95=4000, max=4000, unavailable=1))
        self.assertEqual(metrics['tp1_confirmation_to_deadline']['p50'], -1000)
        self.assertEqual(metrics['tp2_prepared_to_intent'], dict(n=0, unavailable=2))
        self.assertEqual(metrics['guard_and_reconcile'], dict(n=0, unavailable=2))
        self.assertEqual(report['allocation_outcomes']['tp2_P2_MANAGEMENT_EXPIRED'], 2)

    def test_mismatched_detail_does_not_contribute_and_empty_dates_have_no_peak(self):
        a = self.workspace('a')
        file = a / 'native.provisional.json'
        detail = json.loads(file.read_text())['details']['msg']
        file.write_text(json.dumps({'details': {'another': detail}}))
        report = measure([a], self.day, self.day)
        self.assertEqual(report['coverage']['unlinked_details_all_dates'], 1)
        self.assertIsNone(report['busiest_quarter_with_amendments'])
        self.assertEqual(report['account_batches'], 0)
        day = date(2026, 11, 20)
        self.assertIsNone(measure([a], day, day)['busiest_observed_quarter_hour'])
        with self.assertRaises(ValueError):
            measure([a], day, self.day)

    def test_ranks_exclude_invalid_durations_but_keep_zero(self):
        self.assertEqual(summary({'stage': [0, 10, 20, None, -1, float('nan')]})['stage'],
                         dict(n=3, p50=10, p95=20, max=20, unavailable=3))

    def test_new_worker_stage_data_and_peak_with_amendments(self):
        a = self.workspace('a')
        ledger = a / 'native.provisional.json'
        data = json.loads(ledger.read_text())
        detail = data['details']['msg']
        detail.update(preparation_started_at='2026-11-19T18:00:00.250Z',
                      preparation_ms={'checked_snapshot': 45.5})
        detail['preview_ms'] = {'1': 71.25}
        ledger.write_text(json.dumps(data))
        journal = a / 'messages.jsonl'
        row = json.loads(journal.read_text())['rows'][0]
        row['observation']['observed_at'] = '2026-11-19T19:00:02Z'
        with journal.open('a') as stream:
            stream.write(json.dumps({'rows': [dict(row, key=k, revision=k) for k in ('x', 'y')]}) + '\n')
        report = measure([a], self.day, self.day)
        self.assertEqual(report['busiest_observed_quarter_hour']['account_batches'], 0)
        peak = report['busiest_quarter_with_amendments']
        self.assertEqual(peak['account_batches'], 1)
        self.assertEqual(peak['milliseconds']['receipt_to_handler']['p50'], 250)
        self.assertEqual(peak['milliseconds']['checked_snapshot']['p95'], 45.5)
        self.assertEqual(peak['milliseconds']['tp1_preview']['max'], 71.25)
