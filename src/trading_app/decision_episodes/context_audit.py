"""Feature-only diagnosis of missing longer-frame context; never trains a model.

The counterfactual is a bucket-count upper bound, NOT a repaired feature dataset.
It does not declare any gap safe, fill candles, or change the original experiment.
"""

import shutil
from collections import Counter
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from trading_app.decision_episodes.artifacts import _contained, read_metadata
from trading_app.decision_episodes.chart_dataset import (
    OUTPUT as CHART_ROOT, _write_json, file_hash, inspect_chart_dataset,
)
from trading_app.decision_episodes.chart_features import utc
from trading_app.decision_episodes.forecast_dataset import (
    CONTRACT, OUTPUT as DATA_ROOT, STATUS as DATA_STATUS, checked_rows,
)
from trading_app.decision_episodes.forecast_features import SCHEMA, chart_inputs
from trading_app.decision_episodes.protocol import content_hash, validate_id

OUTPUT = Path('data/research/xauusd/chart_context_audit')
STATUS = 'CONTEXT_AVAILABILITY_AUDIT_COMPLETE_NOT_PREDICTIVE_EVIDENCE'
FRAMES = {'M30': 30, 'H1': 60}
# Required COMPLETE bars in ChartState.snapshot(), not elapsed clock hours.
# Scale-normalized EMA20 needs ATR20, hence 21 rather than 20 bars.
REQUIRED = {'rsi14': 15, 'atr20': 21, 'return_20': 21, 'ema20_distance_V': 21,
            'ema60_distance_V': 60, 'sma60_distance_V': 60,
            'ema60_slope_V': 61, 'return_60': 61, 'efficiency_60': 61,
            'compression20_60': 61}
FLAGS = dict(feature_payloads_opened=True, chart_price_values_parsed=True,
             target_payloads_opened=False, admission_payloads_opened=False,
             raw_market_payloads_opened=False, prices_used_to_forecast=False,
             test_opened=False, holdout_opened=False, prospective_outcomes_opened=False,
             ml_training_performed=False, pnl_calculated=False, mt5_connected=False,
             orders_enabled=False, p2_runtime_accessed=False, feature_policy_changed=False)


class FrameAudit:
    """Count actual warmup and a deliberately optimistic no-reset upper bound."""

    def __init__(self, minutes):
        self.minutes = minutes
        self.previous = None
        self.streak = self.total = self.resets = self.maximum_streak = 0
        self.rows = self.present = 0
        self.missing_snapshots = Counter()
        self.gaps_seconds = Counter()
        self.gap_start_utc_hours = Counter()
        self.run_lengths = Counter()
        self.fields = {key: Counter() for key in REQUIRED}
        self.months = {}

    def push(self, snapshot, checkpoint):
        self.rows += 1
        month = self.months.setdefault(checkpoint[:7], Counter())
        month['checkpoints'] += 1
        values = snapshot['values']
        if values is None:
            reason = snapshot.get('missing_reason')
            if not reason:
                raise ValueError('missing snapshot without reason')
            self.missing_snapshots[reason] += 1
            for counts in self.fields.values():
                counts['missing_snapshot'] += 1
            return
        self.present += 1
        month['present_snapshots'] += 1
        end = int(utc(snapshot['input_end']).timestamp())
        expected = int(utc(checkpoint).timestamp()) // (60*self.minutes) * (60*self.minutes)
        if end != expected or utc(snapshot['available_at']) != utc(snapshot['input_end']):
            raise ValueError('future or stale higher-frame snapshot')
        if self.previous is not None and end < self.previous:
            raise ValueError('frame timestamp moved backwards')
        if end != self.previous:
            gap = end - self.minutes*60 - self.previous if self.previous is not None else 0
            if gap < 0:
                raise ValueError('overlapping frame buckets')
            if gap:
                self.run_lengths[str(self.streak)] += 1
                self.streak = 0
                self.resets += 1
                self.gaps_seconds[str(gap)] += 1
                self.gap_start_utc_hours[str(datetime.fromtimestamp(self.previous, UTC).hour)] += 1
            self.streak += 1
            self.total += 1
            self.maximum_streak = max(self.maximum_streak, self.streak)
            self.previous = end
        # Every complete M30/H1 bucket ends on a complete M5 checkpoint. Thus
        # deduplication of snapshots reconstructs ALL such completed buckets.
        if snapshot['contiguous_bars_retained'] != min(61, self.streak) or snapshot['gap_resets'] != self.resets:
            raise ValueError('snapshot streak/reset reconciliation failed')
        for key, required in REQUIRED.items():
            counts = self.fields[key]
            present = values[key] is not None
            if present:
                counts['available'] += 1
                month[key + ':available'] += 1
            else:
                reason = snapshot['missing_fields'].get(key)
                if not reason:
                    raise ValueError('missing field without reason')
                counts['reason:' + reason] += 1
            if self.streak >= required:
                counts['strict_warmup_ready'] += 1
            if present and self.streak < required:
                raise ValueError('feature available before declared warmup')
            if self.total >= required:
                counts['all_gaps_bridged_bucket_count_upper_bound'] += 1
                # Isolate unavailable fields explicitly marked WARMUP. Do not
                # confuse flat-price denominators or absent setups with resets.
                if not present and self.streak < required and snapshot['missing_fields'][key] == 'WARMUP':
                    counts['warmup_blocked_after_sufficient_total_buckets'] += 1

    def report(self):
        runs = self.run_lengths.copy()
        if self.streak:
            runs[str(self.streak)] += 1
        fields = {}
        for key, counts in self.fields.items():
            fields[key] = {**dict(counts), 'available': counts['available'],
                           'required_complete_bars': REQUIRED[key],
                           'minimum_contiguous_minutes': self.minutes*REQUIRED[key],
                           'availability_fraction_all_checkpoints': counts['available']/self.rows if self.rows else None}
        return dict(checkpoints=self.rows, present_snapshots=self.present,
                    unique_complete_buckets=self.total, gap_resets=self.resets,
                    maximum_contiguous_buckets=self.maximum_streak,
                    run_length_buckets=dict(runs), missing_snapshots=dict(self.missing_snapshots),
                    gaps_seconds=dict(self.gaps_seconds), gap_start_utc_hours=dict(self.gap_start_utc_hours),
                    fields=fields, monthly={k: dict(v) for k, v in self.months.items()})


def _feature_records(manifest):
    records = [r for r in manifest['files'] if r.get('table') == 'features']
    names = [r['path'] for r in records]
    if not records or len(names) != len(set(names)):
        raise ValueError('missing or duplicate feature inventory')
    for name in names:
        if Path(name).name != name or not name.endswith('.features.npz'):
            raise ValueError('unsafe feature filename')
    return sorted(records, key=lambda r: r['path'])


def audit_context(*, workspace: Path, dataset: Path, audit_id: str, progress=None):
    """Compare feature availability with bound chart snapshots, never load labels."""
    workspace = workspace.resolve()
    validate_id(audit_id)
    root = _contained(workspace/DATA_ROOT, workspace/dataset)
    output = _contained(workspace/OUTPUT, workspace/OUTPUT/audit_id)
    if output.exists():
        raise FileExistsError('audit ID exists; use inspect instead of running it again')
    if shutil.disk_usage(workspace).free < 256*1024**2:
        raise OSError('less than 256 MiB free')
    manifest_path = _contained(root, root/'manifest.json')
    manifest, manifest_hash, _ = read_metadata(manifest_path)
    if manifest.get('status') != DATA_STATUS or manifest.get('contract') != CONTRACT or manifest.get('contract_sha256') != content_hash(CONTRACT):
        raise ValueError('not the bound development forecast contract')
    for key in ('test_opened', 'holdout_opened', 'prospective_outcomes_opened', 'orders_enabled', 'p2_runtime_accessed'):
        if manifest.get(key) is not False:
            raise ValueError('unsafe source flags')
    # Follow only the chart link. The labels/setup links and their payloads
    # are deliberately not opened, even to check their hashes.
    binding = manifest['source_manifests']['chart']
    chart_file = _contained(workspace/CHART_ROOT, workspace/binding['path'])
    chart, chart_hash, _ = read_metadata(chart_file)
    if chart_hash != binding['sha256']:
        raise ValueError('bound chart manifest changed')
    for filename, source in (('chart_features.py', chart), ('forecast_features.py', manifest)):
        if file_hash(Path(__file__).with_name(filename)) != source['code_sha256'][filename]:
            raise ValueError('feature implementation changed; audit requires the frozen version')
    inspect_chart_dataset(chart_file)
    records = _feature_records(manifest)
    chart_records = [r for r in chart['files'] if r['path'].endswith('.features.jsonl.gz')]
    if [(r['path'][:7], r['rows']) for r in records] != [(r['path'][:7], r['rows']) for r in sorted(chart_records, key=lambda r: r['path'])]:
        raise ValueError('feature/chart monthly inventory mismatch')
    audits = {frame: FrameAudit(minutes) for frame, minutes in FRAMES.items()}
    finite = np.zeros(len(SCHEMA), dtype=np.int64)
    chart_columns = [i for i, column in enumerate(SCHEMA) if column['group'] != 'SETUP']
    total = 0
    first = last = None
    monthly = {}
    # This source iterator verifies chart payload hashes, identity, time and
    # exclusive development boundaries. No source market replay is needed.
    with closing(checked_rows(chart_file.parent, chart, '.features.jsonl.gz')) as rows:
        for record in records:
            path = _contained(root, root/record['path'])
            if path.stat().st_size != record['bytes'] or file_hash(path) != record['sha256']:
                raise ValueError('feature payload hash/size mismatch')
            with np.load(path, allow_pickle=False) as arrays:
                if set(arrays.files) != {'X', 'time_utc_s'}:
                    raise ValueError('unexpected feature payload arrays')
                X, times = arrays['X'], arrays['time_utc_s']
            if X.shape != (record['rows'], len(SCHEMA)) or times.shape != (record['rows'],) or np.isinf(X).any():
                raise ValueError('invalid feature array shape or infinity')
            mask = np.isfinite(X)
            finite += mask.sum(axis=0)
            monthly[record['path'][:7]] = {'rows': len(X), 'entirely_missing_columns': int((~mask.any(axis=0)).sum())}
            for i, timestamp in enumerate(times):
                row = next(rows, None)
                if row is None or timestamp != utc(row['checkpoint_utc']).timestamp():
                    raise ValueError('feature/chart checkpoint mismatch')
                derived, _ = chart_inputs(row)
                if not np.array_equal(np.isfinite(derived), mask[i, chart_columns]):
                    raise ValueError('chart/forecast missingness mismatch')
                checkpoint = row['checkpoint_utc']
                first = first or checkpoint
                last = checkpoint
                for frame, audit in audits.items():
                    audit.push(row['values'][frame], checkpoint)
                total += 1
            if file_hash(path) != record['sha256']:
                raise ValueError('feature payload changed while reading')
            if progress:
                progress(f"audited month={record['path'][:7]} rows={len(X)}")
        if next(rows, None) is not None:
            raise ValueError('extra chart checkpoints')
    if not total:
        raise ValueError('empty feature dataset')
    if file_hash(manifest_path) != manifest_hash or file_hash(chart_file) != chart_hash:
        raise ValueError('source manifest changed during audit')
    report = dict(status=STATUS, audit_id=audit_id, checkpoints=total, first=first, last=last,
                  columns=len(SCHEMA), entirely_missing_columns=int((finite == 0).sum()),
                  feature_availability={c['name']: {'group': c['group'], 'available': int(n), 'fraction': float(n/total)} for c, n in zip(SCHEMA, finite)},
                  monthly=monthly, frames={f: a.report() for f, a in audits.items()},
                  conclusion='INPUT_CONTEXT_LIMITATION_MEASURED_NOT_CAUSE_OF_MODEL_FAILURE_PROVEN',
                  limitations=['All checkpoints, not target-valid validation subset.',
                               'No gaps classified as scheduled closures; no calendar bound.',
                               'All-gaps-bridged counts are optimistic bucket availability, not valid feature values.',
                               'Structural absence in SETUP columns is not automatically a defect.',
                               'H4/D1 remain unavailable; prediction accuracy has not been reevaluated.'],
                  **FLAGS)
    request = dict(audit_id=audit_id, dataset_manifest_sha256=manifest_hash,
                   dataset= root.relative_to(workspace).as_posix(), chart_binding=binding,
                   frames=FRAMES, required_complete_bars=REQUIRED,
                   counterfactual='COUNT_ONLY_ALL_OBSERVED_COMPLETE_BUCKETS_WITHOUT_RESETS_UPPER_BOUND')
    output.parent.mkdir(parents=True, exist_ok=True)
    # Publish only a completed audit; interruption cannot leave a valid-looking
    # report or overwrite either frozen experiment's inputs or evidence.
    with TemporaryDirectory(prefix='.partial-context-', dir=output.parent) as name:
        temp = Path(name)
        _write_json(temp/'request.json', request)
        _write_json(temp/'report.json', report)
        code = (Path(__file__), Path(__file__).with_name('chart_features.py'),
                Path(__file__).with_name('forecast_features.py'), Path(__file__).with_name('forecast_dataset.py'))
        _write_json(temp/'manifest.json', dict(status=STATUS, audit_id=audit_id,
                    created_at=datetime.now(UTC).isoformat(),
                    files={f: file_hash(temp/f) for f in ('request.json', 'report.json')},
                    code_sha256={p.name: file_hash(p) for p in code}, **FLAGS))
        temp.rename(output)
    return report


def inspect_audit(path):
    """Read the audit's two small files, never reread any input datasets."""
    manifest = read_metadata(_contained(path, path/'manifest.json'))[0]
    if manifest.get('status') != STATUS or set(manifest.get('files', {})) != {'request.json', 'report.json'}:
        raise ValueError('not a completed context audit')
    payloads = {}
    for filename, digest in manifest['files'].items():
        value, actual, _ = read_metadata(_contained(path, path/filename))
        if digest != actual or value.get('audit_id') != manifest['audit_id']:
            raise ValueError('audit payload hash/identity mismatch')
        payloads[filename] = value
    report = payloads['report.json']
    if report.get('status') != STATUS or any(value.get(k) is not v for value in (report, manifest) for k, v in FLAGS.items()):
        raise ValueError('unsafe audit flags/status')
    return report
