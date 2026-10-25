"""Immutable prediction-only development matrices. No broker or model imports.

Only price_paths payloads are opened. Execution/lifecycle labels and all reserved
test outcomes are outside this reader's scope. Inputs and targets remain separate.
"""

import gzip
import json
import shutil
from collections import Counter
from contextlib import closing
from datetime import UTC, datetime, timedelta
from itertools import zip_longest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from trading_app.decision_episodes.artifacts import (
    _contained, _reject_constant, _unique_pairs, load_protocol, read_metadata,
)
from trading_app.decision_episodes.chart_dataset import (
    _identity, _write_json, file_hash, inspect_chart_dataset, OUTPUT as CHART_ROOT,
)
from trading_app.decision_episodes.chart_features import utc
from trading_app.decision_episodes.forecast_features import SCHEMA, chart_inputs, setup_inputs
from trading_app.decision_episodes.outcome_dataset import inspect_outcome_dataset, OUTPUT as LABEL_ROOT
from trading_app.decision_episodes.outcomes import HORIZONS as SOURCE_HORIZONS
from trading_app.decision_episodes.protocol import content_hash, validate_id
from trading_app.decision_episodes.setup_dataset import inspect_setup_dataset, OUTPUT as SETUP_ROOT

OUTPUT = Path('data/features/xauusd/market_prediction')
VERSION = 'price_forecast_dataset_v1'
STATUS = 'PREDICTION_DEVELOPMENT_DATASET_READY'
HORIZONS = (15, 60, 240)
FLAGS = dict(ml_training_performed=False, test_opened=False, holdout_opened=False,
             prospective_outcomes_opened=False, orders_enabled=False, mt5_connected=False,
             p2_runtime_accessed=False, pnl_calculated=False)
CONTRACT = {
    'version': VERSION, 'horizons_minutes': list(HORIZONS), 'primary_horizon_minutes': 60,
    'basis': 'BID_PRICE_ONLY', 'cadence_minutes': 5,
    'targets': ['endpoint_price_change', 'maximum_up_price_change', 'maximum_down_price_change'],
    'target_units': 'quote price units, NOT lot/account P&L',
    'direction_codes': {'DOWN': -1, 'FLAT': 0, 'UP': 1, 'UNAVAILABLE': 9},
    'role_codes': {'EXCLUDED': 0, 'FIT': 1, 'CALIBRATION': 2, 'VALIDATION': 3},
    'admission': 'same role for all horizons; decision>=start and decision+240m<end',
    'missing_features': 'NaN; imputation/encoding/scaling must be FIT-only',
    'historical_role': 'PREVIOUSLY_INSPECTED_DEVELOPMENT_ONLY',
    'final_test': 'UNASSIGNED; verify provenance separately; never borrow P2 reserved outcomes',
    'features': SCHEMA,
}


def checked_rows(root, manifest, suffix):
    """Verify each allowlisted shard before and after parsing; reconcile counts."""
    previous = None
    seen_frames = set()
    records = sorted((r for r in manifest['files'] if r['path'].endswith(suffix)), key=lambda r: r['path'])
    if not records:
        raise ValueError('no declared input shards')
    for record in records:
        path = _contained(root, root / record['path'])
        if file_hash(path) != record['sha256']:
            raise ValueError('input shard hash mismatch')
        count = 0
        with gzip.open(path, 'rt', encoding='utf-8') as handle:
            for line in handle:
                row = json.loads(line, parse_constant=_reject_constant, object_pairs_hook=_unique_pairs)
                time = utc(row['checkpoint_utc'])
                # The last pre-cutoff candle completes exactly at the cutoff.
                # Keep its past-only checkpoint; targets() forbids any complete
                # future answer extending beyond that historical source boundary.
                if time > utc('2026-07-03T00:00:00+00:00') or time.second or time.microsecond or time.minute % 5:
                    raise ValueError('input outside development checkpoint boundaries')
                if row['checkpoint_id'] != _identity(row['checkpoint_utc']):
                    raise ValueError('checkpoint identity mismatch')
                if previous is not None and time < previous:
                    raise ValueError('unordered input checkpoints')
                if suffix == '.setups.jsonl.gz':
                    if time != previous:
                        seen_frames.clear()
                    frame = row['timeframe']
                    if frame not in ('M5', 'M15', 'M30', 'H1') or frame in seen_frames:
                        raise ValueError('duplicate or unknown setup frame')
                    if utc(row['available_at']) != time or utc(row['input_end']) != time:
                        raise ValueError('setup timestamp mismatch')
                    seen_frames.add(frame)
                elif time == previous:
                    raise ValueError('duplicate checkpoint')
                previous = time
                count += 1
                yield row
        if count != record['rows'] or file_hash(path) != record['sha256']:
            raise ValueError('input shard count changed or hash mismatch')


def compile_folds(folds):
    return [[(int(utc(f[role][0]).timestamp()), int(utc(f[role][1]).timestamp()))
             for role in ('FIT', 'CALIBRATION', 'VALIDATION')] for f in folds]


def admit(timestamp, folds):
    """A shared maximum-horizon embargo prevents cross-target role leakage."""
    start, end = int(timestamp.timestamp()), int((timestamp + timedelta(minutes=240)).timestamp())
    return [next((i + 1 for i, (a, b) in enumerate(fold) if a <= start and end < b), 0) for fold in folds]


def targets(row, chart, tick):
    if row['role'] != 'DEVELOPMENT_LABEL_ONLY':
        raise ValueError('non-development labels forbidden')
    raw = row['outcomes']
    by_h = {r['horizon_minutes']: r for r in raw}
    if len(raw) != len(SOURCE_HORIZONS) or set(by_h) != set(SOURCE_HORIZONS):
        raise ValueError('label horizon inventory mismatch')
    time = utc(row['checkpoint_utc'])
    reference = chart['values']['M1']['values']['close']
    result, valid, direction, reasons = [], [], [], []
    for horizon in HORIZONS:
        r = by_h[horizon]
        if r['basis'] != 'BID_PRICE_ONLY' or not np.isfinite(r['reference_price']) or abs(r['reference_price'] - reference) > tick * 1e-5:
            raise ValueError('label basis/reference mismatch')
        end = utc(r['label_end'])
        boundary = time + timedelta(minutes=horizon)
        if not time <= end <= boundary:
            raise ValueError('label end outside horizon')
        reason = r['censor_reason']
        if reason is not None:
            if reason not in ('MISSING_EXECUTABLE_MINUTE', 'SOURCE_END') or r['values'] is not None:
                raise ValueError('invalid censored label')
            result.append([np.nan] * 3)
            valid.append(False)
            direction.append(9)
            reasons.append(reason)
            continue
        if end != boundary:
            raise ValueError('complete label ends early')
        if boundary > utc('2026-07-03T00:00:00+00:00'):
            raise ValueError('complete label crosses development cutoff')
        v = r['values']
        numbers = np.array([v[k] for k in ('endpoint_price_ticks', 'up_ticks', 'down_ticks')], dtype=float)
        if not np.isfinite(numbers).all():
            raise ValueError('nonfinite movement label')
        # Remove near-zero float dust, without rounding legitimate fractional
        # historical ticks to today's symbol grid.
        numbers[np.abs(numbers) < 1e-7] = 0
        endpoint, up, down = numbers
        if up < max(0, endpoint) or down < max(0, -endpoint):
            raise ValueError('endpoint outside observed range')
        result.append((numbers * tick).tolist())
        valid.append(True)
        direction.append(int(np.sign(endpoint)))
        reasons.append('COMPLETE')
    return result, valid, direction, reasons, reference


def build_forecast_dataset(*, workspace, protocol_path, chart_path, setup_path, label_path, dataset_id, progress=None):
    workspace = Path(workspace).resolve()
    validate_id(dataset_id)
    protocol_root = _contained(workspace / 'data/research_protocols/xauusd/decision_episode_build', workspace / protocol_path)
    protocol = load_protocol(protocol_root)
    if protocol['specification']['historical_role'] != CONTRACT['historical_role']:
        raise ValueError('only bound previously inspected development history is allowed')
    root = _contained(workspace / 'data/features', workspace / OUTPUT)
    target = root / dataset_id
    if target.exists():
        raise FileExistsError('dataset ID exists; run inspect, not build')
    if shutil.disk_usage(workspace).free < 2 * 1024**3:
        raise OSError('need at least 2 GiB free; build not started')
    sources = {}
    for key, path, prefix, inspect in (
        ('chart', chart_path, CHART_ROOT, inspect_chart_dataset),
        ('setup', setup_path, SETUP_ROOT, inspect_setup_dataset),
        ('labels', label_path, LABEL_ROOT, inspect_outcome_dataset),
    ):
        directory = _contained(workspace / prefix, workspace / path)
        manifest_hash = file_hash(directory / 'manifest.json')
        evidence = inspect(directory)
        m = evidence['manifest']
        if (m['protocol_sha256'] != protocol['protocol_sha256'] or
                m['source_m1_binding'] != protocol['binding']['sources']['m1']):
            raise ValueError('component source/protocol binding mismatch')
        if key == 'labels' and m['coverage'] != 'FULL_BOUND_M1_SOURCE':
            raise ValueError('limited label source is not a full prediction dataset')
        sources[key] = (directory, m, manifest_hash)
    chart_root, cm, _ = sources['chart']
    setup_root, sm, _ = sources['setup']
    label_root, lm, _ = sources['labels']
    tick = lm['source_units']['tick_size']
    if not np.isfinite(tick) or tick <= 0 or cm['source_units']['tick_size'] != tick:
        raise ValueError('invalid or inconsistent price units')
    chart_rows = checked_rows(chart_root, cm, '.features.jsonl.gz')
    label_rows = checked_rows(label_root, lm, '.price_paths.jsonl.gz')
    setup_rows = iter(checked_rows(setup_root, sm, '.setups.jsonl.gz'))
    next_setup = next(setup_rows, None)
    cache, counts, missing, files, examples = {}, Counter(), Counter(), [], []
    folds = compile_folds(protocol['folds'])
    fold_counts = np.zeros((len(folds), 4, len(HORIZONS)), dtype=np.int64)
    missing_columns = np.zeros(len(SCHEMA), dtype=np.int64)
    root.mkdir(parents=True, exist_ok=True)
    # Explicit generator closure also releases Windows file handles on failure.
    with closing(chart_rows), closing(label_rows), closing(setup_rows), TemporaryDirectory(prefix='.partial-forecast-', dir=root) as temporary:
        tmp = Path(temporary)
        month, batch = None, []

        def flush():
            if not batch:
                return
            x = np.asarray([r[1] for r in batch], dtype=np.float64)
            arrays = {
                'features': {'time_utc_s': np.array([r[0] for r in batch], dtype=np.int64), 'X': x},
                'targets': {'y': np.asarray([r[2] for r in batch], dtype=np.float64),
                            'valid': np.array([r[3] for r in batch], dtype=bool),
                            'direction': np.array([r[4] for r in batch], dtype=np.int8),
                            'reason': np.array([r[5] for r in batch], dtype='U32'),
                            'reference_bid': np.array([r[6] for r in batch], dtype=np.float64)},
                'admission': {'roles': np.array([r[7] for r in batch], dtype=np.int8)},
            }
            missing_columns[:] += np.isnan(x).sum(axis=0)
            for kind, data in arrays.items():
                path = tmp / f'{month}.{kind}.npz'
                np.savez_compressed(path, **data)
                files.append(dict(path=path.name, table=kind, rows=len(batch), bytes=path.stat().st_size, sha256=file_hash(path)))
            if progress:
                progress(f'assembled month={month} checkpoints={len(batch)}')
            batch.clear()
            if shutil.disk_usage(workspace).free < 512 * 1024**2:
                raise OSError('free space below 512 MiB; partial output not published')

        for chart, label in zip_longest(chart_rows, label_rows):
            if chart is None or label is None or chart['checkpoint_id'] != label['checkpoint_id'] or chart['checkpoint_utc'] != label['checkpoint_utc']:
                raise ValueError('chart/label one-to-one join mismatch')
            time = utc(chart['checkpoint_utc'])
            while next_setup is not None and utc(next_setup['checkpoint_utc']) <= time:
                cache[next_setup['timeframe']] = next_setup
                counts['setup_snapshots_read'] += 1
                next_setup = next(setup_rows, None)
            x, cmissing = chart_inputs(chart)
            sx, smissing = setup_inputs(cache, time)
            x.extend(sx)
            if len(x) != len(SCHEMA):
                raise ValueError('feature schema width mismatch')
            missing.update(f'chart:{f}:{r}' for f, r in cmissing.items())
            missing.update(f'setup:{f}:{r}' for f, r in smissing.items())
            y, valid, direction, reasons, ref = targets(label, chart, tick)
            roles = admit(time, folds)
            for fi, role in enumerate(roles):
                fold_counts[fi, role] += valid
            if month != chart['checkpoint_utc'][:7]:
                flush()
                month = chart['checkpoint_utc'][:7]
            batch.append((int(time.timestamp()), x, y, valid, direction, reasons, ref, roles))
            counts['checkpoints'] += 1
            counts[f'month:{month}'] += 1
            for h, d, reason in zip(HORIZONS, direction, reasons):
                counts[f'h{h}:{reason}'] += 1
                if reason == 'COMPLETE':
                    counts[f'h{h}:direction:{d}'] += 1
            if len(examples) < 2 and valid[1]:
                examples.append({'checkpoint_utc': chart['checkpoint_utc'], 'reference_bid': ref,
                                 'h60_price_changes': y[1], 'h60_direction': direction[1]})
        flush()
        if next_setup is not None or next(setup_rows, None) is not None:
            raise ValueError('unmatched trailing setup snapshots')
        if counts['checkpoints'] != sum(r.get('rows', 0) for r in cm['files']):
            raise ValueError('chart counts do not reconcile')
        for directory, manifest, digest in sources.values():
            if file_hash(directory / 'manifest.json') != digest:
                raise ValueError('input manifest changed during build')
        report = {'status': STATUS, 'dataset_id': dataset_id, 'counts': dict(counts),
                  'frame_missing': dict(missing), 'feature_missing_counts': missing_columns.tolist(),
                  'fold_usable_counts': fold_counts.tolist(), 'first_chronological_examples': examples,
                  'conclusion': 'DEVELOPMENT_ROWS_READY_NOT_FORECAST_SKILL_EVIDENCE',
                  'final_test_assigned': False, 'invariant_failures': [], **FLAGS}
        _write_json(tmp / 'report.json', report)
        files.append(dict(path='report.json', bytes=(tmp/'report.json').stat().st_size, sha256=file_hash(tmp/'report.json')))
        manifest = {'version': VERSION, 'status': STATUS, 'dataset_id': dataset_id,
                    'created_at': datetime.now(UTC).isoformat(), 'contract': CONTRACT,
                    'contract_sha256': content_hash(CONTRACT), 'protocol_sha256': protocol['protocol_sha256'],
                    'folds': protocol['folds'], 'files': files,
                    'source_manifests': {k: {'path': (p/'manifest.json').relative_to(workspace).as_posix(), 'sha256': d}
                                         for k, (p, m, d) in sources.items()},
                    'code_sha256': {p.name: file_hash(p) for p in (Path(__file__), Path(__file__).with_name('forecast_features.py'))},
                    **FLAGS}
        _write_json(tmp/'manifest.json', manifest)
        tmp.rename(target)
    return target


def inspect_forecast_dataset(root, *, verify_shards=False):
    root = Path(root)
    m = read_metadata(_contained(root, root/'manifest.json'))[0]
    if m['version'] != VERSION or m['status'] != STATUS or m['contract'] != CONTRACT or m['contract_sha256'] != content_hash(CONTRACT):
        raise ValueError('unsupported forecast dataset contract')
    if any(m.get(k) is not v for k, v in FLAGS.items()):
        raise ValueError('unsafe forecast flags')
    seen, totals, report = set(), Counter(), None
    for r in m['files']:
        name = r['path']
        if name in seen or Path(name).name != name or (name != 'report.json' and not any(name.endswith(f'.{t}.npz') for t in ('features', 'targets', 'admission'))):
            raise ValueError('unsafe forecast file inventory')
        seen.add(name)
        p = _contained(root, root/name)
        if p.stat().st_size != r['bytes'] or ((verify_shards or name == 'report.json') and file_hash(p) != r['sha256']):
            raise ValueError('forecast file hash/size mismatch')
        if name == 'report.json':
            report = read_metadata(p)[0]
        else:
            if not name.endswith('.' + r['table'] + '.npz'):
                raise ValueError('forecast table mismatch')
            totals[r['table']] += r['rows']
    if report is None or report['dataset_id'] != m['dataset_id'] or report['status'] != STATUS or report['invariant_failures']:
        raise ValueError('forecast report mismatch')
    if any(report.get(k) is not v for k, v in FLAGS.items()) or report['final_test_assigned'] is not False:
        raise ValueError('unsafe forecast report flags')
    if set(totals) != {'features', 'targets', 'admission'} or any(n != report['counts']['checkpoints'] for n in totals.values()):
        raise ValueError('forecast counts mismatch')
    return {'manifest': m, 'report': report, 'shard_hashes_verified': verify_shards}
