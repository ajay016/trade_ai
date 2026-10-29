"""Synthetic availability, chronology and no-outcome-access regression tests."""

import copy
import io
from contextlib import redirect_stderr, redirect_stdout
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import numpy as np

from trading_app.decision_episodes import context_audit as audit
from trading_app.decision_episodes.artifacts import read_metadata
from trading_app.decision_episodes.chart_dataset import build_chart_dataset, _write_json, file_hash
from trading_app.decision_episodes.chart_features import Bar, ChartState, utc
from trading_app.decision_episodes.forecast_dataset import CONTRACT, STATUS, checked_rows
from trading_app.decision_episodes.forecast_features import SCHEMA, chart_inputs
from trading_app.decision_episodes.protocol import content_hash
from trading_app.services.chart_context_audit import main
from test_decision_episode_chart import build_fixture


def hour_bar(hour):
    start = utc('2024-01-01T00:00:00+00:00') + timedelta(hours=hour)
    price = 2000 + hour*.1
    return Bar(start, start+timedelta(hours=1), price, price+1, price-.5, price+.1, .1, 10)


class FrameTests(TestCase):
    def feed(self, hours):
        state, counter = ChartState(.01), audit.FrameAudit(60)
        for hour in hours:
            bar = hour_bar(hour)
            state.push(bar)
            counter.push(state.snapshot(), bar.end.isoformat())
        return state, counter

    def test_daily_reset_prevents_long_warmup(self):
        _, counter = self.feed([d*24+h for d in range(4) for h in range(23)])
        r = counter.report()
        self.assertEqual(r['unique_complete_buckets'], 92)
        self.assertEqual(r['maximum_contiguous_buckets'], 23)
        self.assertEqual(r['gap_resets'], 3)
        self.assertEqual(r['gaps_seconds'], {'3600': 3})
        self.assertEqual(r['run_length_buckets'], {'23': 4})
        f = r['fields']['return_60']
        self.assertEqual(f['available'], 0)
        self.assertEqual(f['all_gaps_bridged_bucket_count_upper_bound'], 32)
        self.assertEqual(f['warmup_blocked_after_sufficient_total_buckets'], 32)

    def test_continuous_warmup_thresholds(self):
        _, counter = self.feed(range(65))
        r = counter.report()
        self.assertEqual(r['fields']['ema60_distance_V']['available'], 6)
        self.assertEqual(r['fields']['return_60']['available'], 5)
        self.assertEqual(r['fields']['ema60_slope_V']['available'], 5)
        self.assertEqual(r['maximum_contiguous_buckets'], 65)
        self.assertEqual(r['fields']['ema20_distance_V']['available'], 45)

    def test_repeated_snapshots_count_checkpoints_not_extra_buckets(self):
        state, counter = self.feed(range(24))
        t = hour_bar(23).end + timedelta(minutes=5)
        counter.push(state.snapshot(), t.isoformat())
        r = counter.report()
        self.assertEqual(r['unique_complete_buckets'], 24)
        self.assertEqual(r['checkpoints'], 25)
        self.assertEqual(r['fields']['return_20']['available'], 5)

    def test_stale_snapshot_rejected(self):
        state, counter = self.feed([0])
        with self.assertRaisesRegex(ValueError, 'stale'):
            counter.push(state.snapshot(), hour_bar(1).end.isoformat())

    def test_corrupt_streak_rejected(self):
        state, counter = self.feed([0])
        snap = state.snapshot()
        snap['contiguous_bars_retained'] = 20
        with self.assertRaisesRegex(ValueError, 'reconciliation'):
            counter.push(snap, hour_bar(0).end.isoformat())

    def test_future_availability_rejected(self):
        state, counter = self.feed([0])
        snap = state.snapshot()
        snap['available_at'] = hour_bar(1).end.isoformat()
        with self.assertRaisesRegex(ValueError, 'future'):
            counter.push(snap, hour_bar(0).end.isoformat())

    def test_absent_snapshot_not_counted_as_warmup(self):
        c = audit.FrameAudit(60)
        c.push({'values': None, 'missing_reason': 'NO_COMPLETE_EXPECTED_BUCKET'}, hour_bar(0).end.isoformat())
        r = c.report()
        self.assertEqual(r['unique_complete_buckets'], 0)
        self.assertEqual(r['fields']['return_60']['missing_snapshot'], 1)
        self.assertEqual(r['missing_snapshots'], {'NO_COMPLETE_EXPECTED_BUCKET': 1})

    def test_missing_reason_required(self):
        c = audit.FrameAudit(60)
        with self.assertRaisesRegex(ValueError, 'without reason'):
            c.push({'values': None}, hour_bar(0).end.isoformat())

    def test_missing_field_reason_required(self):
        state, counter = self.feed([0])
        snap = state.snapshot()
        snap['missing_fields'].pop('return_60')
        with self.assertRaisesRegex(ValueError, 'without reason'):
            counter.push(snap, hour_bar(0).end.isoformat())

    def test_early_feature_rejected(self):
        state, counter = self.feed([0])
        snap = state.snapshot()
        snap['values']['return_60'] = .1
        with self.assertRaisesRegex(ValueError, 'before declared warmup'):
            counter.push(snap, hour_bar(0).end.isoformat())

    def test_flat_efficiency_is_not_reset_failure(self):
        c, state = audit.FrameAudit(60), ChartState(.01)
        for h in range(65):
            b = hour_bar(h)
            state.push(Bar(b.start, b.end, 2000, 2001, 1999, 2000, .1, 10))
            c.push(state.snapshot(), b.end.isoformat())
        f = c.report()['fields']['efficiency_60']
        self.assertEqual(f['reason:ZERO_DENOMINATOR'], 5)
        self.assertEqual(f.get('warmup_blocked_after_sufficient_total_buckets', 0), 0)

    def test_month_boundary_does_not_reset_state(self):
        _, c = self.feed(range(30*24, 32*24))
        self.assertEqual(c.report()['gap_resets'], 0)
        self.assertEqual(set(c.report()['monthly']), {'2024-01', '2024-02'})


class IntegrationTests(TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        protocol, _ = build_fixture(self.root)
        self.chart = build_chart_dataset(workspace=self.root, protocol_path=protocol, dataset_id='chart')
        cm = read_metadata(self.chart/'manifest.json')[0]
        self.data = self.root/audit.DATA_ROOT/'fixture'
        self.data.mkdir(parents=True)
        rows = list(checked_rows(self.chart, cm, '.features.jsonl.gz'))
        self.X = np.full((len(rows), len(SCHEMA)), np.nan)
        for i, r in enumerate(rows):
            values, _ = chart_inputs(r)
            self.X[i, :len(values)] = values
        self.times = np.array([int(utc(r['checkpoint_utc']).timestamp()) for r in rows])
        self.path = self.data/(rows[0]['checkpoint_utc'][:7]+'.features.npz')
        self.manifest = dict(status=STATUS, contract=CONTRACT, contract_sha256=content_hash(CONTRACT),
            source_manifests={'chart': {'path': (self.chart/'manifest.json').relative_to(self.root).as_posix(), 'sha256': file_hash(self.chart/'manifest.json')},
                              'labels': {'path': 'data/p2/DO_NOT_OPEN'}, 'setup': {'path': 'DO_NOT_OPEN'}},
            code_sha256={'forecast_features.py': file_hash(Path(audit.__file__).with_name('forecast_features.py'))},
            test_opened=False, holdout_opened=False, prospective_outcomes_opened=False, orders_enabled=False, p2_runtime_accessed=False)
        self.save_array()

    def save_array(self):
        np.savez_compressed(self.path, X=self.X, time_utc_s=self.times)
        self.manifest['files'] = [{'path': self.path.name, 'table': 'features', 'rows': len(self.times), 'bytes': self.path.stat().st_size, 'sha256': file_hash(self.path)}]
        self.save_manifest()

    def save_manifest(self):
        _write_json(self.data/'manifest.json', self.manifest)

    def run_audit(self, name='test'):
        return audit.audit_context(workspace=self.root, dataset=self.data, audit_id=name)

    def test_end_to_end_and_inspect_without_source_access(self):
        r = self.run_audit()
        self.assertEqual(r['checkpoints'], 25)
        self.assertFalse(r['target_payloads_opened'])
        self.assertFalse(r['feature_policy_changed'])
        out = self.root/audit.OUTPUT/'test'
        with patch.object(audit, 'checked_rows', side_effect=AssertionError):
            self.assertEqual(audit.inspect_audit(out), r)
        with redirect_stdout(io.StringIO()) as text:
            self.assertEqual(main(['inspect', '--audit', str(out)]), 0)
        self.assertIn('training=False targets_opened=False', text.getvalue())

    def test_audit_never_opens_targets_admission_or_p2(self):
        original = Path.open
        def guard(p, mode='r', *args, **kwargs):
            if 'r' in mode:
                self.assertFalse(any(s in str(p) for s in ('.targets.', '.admission.', 'DO_NOT_OPEN')))
            return original(p, mode, *args, **kwargs)
        with patch.object(Path, 'open', guard):
            self.run_audit()

    def test_refuses_overwrite(self):
        self.run_audit()
        with self.assertRaises(FileExistsError):
            self.run_audit()

    def test_corrupt_input_hash_rejected_no_output(self):
        self.path.write_bytes(self.path.read_bytes()+b'x')
        with self.assertRaisesRegex(ValueError, 'hash/size'):
            self.run_audit()
        self.assertFalse((self.root/audit.OUTPUT/'test').exists())

    def test_changed_source_binding_rejected(self):
        self.manifest['source_manifests']['chart']['sha256'] = 'bad'
        self.save_manifest()
        with self.assertRaisesRegex(ValueError, 'manifest changed'):
            self.run_audit()

    def test_changed_code_binding_rejected(self):
        self.manifest['code_sha256']['forecast_features.py'] = 'bad'
        self.save_manifest()
        with self.assertRaisesRegex(ValueError, 'implementation changed'):
            self.run_audit()

    def test_contract_with_final_test_rejected(self):
        self.manifest['contract'] = copy.deepcopy(CONTRACT)
        self.manifest['contract']['historical_role'] = 'FINAL_TEST'
        self.save_manifest()
        with self.assertRaisesRegex(ValueError, 'contract'):
            self.run_audit()

    def test_missingness_corruption_detected(self):
        self.X[0, 2] = np.nan
        self.save_array()
        with self.assertRaisesRegex(ValueError, 'missingness mismatch'):
            self.run_audit()

    def test_timestamp_mismatch_detected(self):
        self.times[0] += 300
        self.save_array()
        with self.assertRaisesRegex(ValueError, 'checkpoint mismatch'):
            self.run_audit()

    def test_unsafe_feature_inventory_rejected(self):
        self.manifest['files'][0]['path'] = '../bad.features.npz'
        self.save_manifest()
        with self.assertRaisesRegex(ValueError, 'unsafe feature'):
            self.run_audit()

    def test_unsafe_input_and_output_paths(self):
        with self.assertRaises(ValueError):
            self.run_audit('../test')
        with self.assertRaises(ValueError):
            audit.audit_context(workspace=self.root, dataset=self.root/'data/p2', audit_id='test')

    def test_report_corruption_detected(self):
        self.run_audit()
        out = self.root/audit.OUTPUT/'test'
        (out/'report.json').write_text('{}')
        with self.assertRaisesRegex(ValueError, 'hash/identity'):
            audit.inspect_audit(out)

    def test_low_disk_does_not_publish(self):
        with patch.object(audit.shutil, 'disk_usage') as disk:
            disk.return_value.free = 0
            with self.assertRaises(OSError):
                self.run_audit()
        self.assertFalse((self.root/audit.OUTPUT/'test').exists())

    def test_cli_failure(self):
        with redirect_stderr(io.StringIO()) as text:
            self.assertEqual(main(['inspect', '--audit', str(self.data)]), 1)
        self.assertIn('failed safely', text.getvalue())
