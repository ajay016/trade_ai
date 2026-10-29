"""Immutable C2 feature sidecar; existing inputs, targets and folds stay untouched."""

import shutil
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
from trading_app.decision_episodes.context_audit import (
    OUTPUT as AUDIT_ROOT, FrameAudit, _feature_records, inspect_audit,
)
from trading_app.decision_episodes.forecast_dataset import (
    CONTRACT as BASE_CONTRACT, OUTPUT as BASE_ROOT, STATUS as BASE_STATUS, checked_rows,
)
from trading_app.decision_episodes.observed_context import ContextStream, FIELDS, FRAMES, METADATA, SCHEMA
from trading_app.decision_episodes.protocol import content_hash, validate_id

OUTPUT = Path('data/features/xauusd/observed_context')
STATUS = 'OBSERVED_CONTEXT_SIDECAR_READY_NOT_PREDICTIVE_EVIDENCE'
CONTRACT = dict(version='observed_complete_context_v1', features=SCHEMA,
                historical_role='PREVIOUSLY_INSPECTED_DEVELOPMENT_ONLY', cadence_minutes=5,
                time_basis='HISTORICAL_RECONSTRUCTED_BAR_CLOSE_NOT_LIVE_ARRIVAL',
                cutoff_exclusive='2026-07-03T00:00:00+00:00',
                clock='OBSERVED_COMPLETE_BUCKET_SEQUENCE_WITH_REAL_UTC_TIMESTAMPS',
                policy='Keep all observed complete M30/H1 buckets; no calendar-based classification or gap-duration tuning',
                unavailable='All frame columns NaN when expected current bucket is missing; state retained internally',
                recursive='EMA/RSI advance per observed bucket; cumulative gap count includes full state history',
                scale='Same ATR20/median-spread/tick-size scale as strict input, computed over observed buckets',
                join='Exact parent timestamp/order; append features only; parent targets/admission/folds unchanged',
                window_metadata='Trailing up to 61 completed buckets; span includes candle durations plus missing intervals')
FLAGS = dict(chart_price_values_parsed=True, target_payloads_opened=False,
             admission_payloads_opened=False, raw_market_payloads_opened=False,
             synthetic_candles_created=False, original_features_modified=False,
             test_opened=False, holdout_opened=False, prospective_outcomes_opened=False,
             ml_training_performed=False, pnl_calculated=False, mt5_connected=False,
             orders_enabled=False, p2_runtime_accessed=False)


def bind_inputs(workspace, dataset, audit):
    """Bind only audited DEVELOPMENT features and chart metadata, never labels."""
    root = _contained(workspace/BASE_ROOT, workspace/dataset)
    audit_root = _contained(workspace/AUDIT_ROOT, workspace/audit)
    audit_manifest = _contained(audit_root, audit_root/'manifest.json')
    audit_hash = file_hash(audit_manifest)
    evidence = inspect_audit(audit_root)
    request = read_metadata(_contained(audit_root, audit_root/'request.json'))[0]
    manifest_path = _contained(root, root/'manifest.json')
    manifest, digest, _ = read_metadata(manifest_path)
    if manifest.get('status') != BASE_STATUS or manifest.get('contract') != BASE_CONTRACT or manifest.get('contract_sha256') != content_hash(BASE_CONTRACT):
        raise ValueError('unsupported development forecast contract')
    for key in ('test_opened', 'holdout_opened', 'prospective_outcomes_opened', 'orders_enabled', 'p2_runtime_accessed'):
        if manifest.get(key) is not False:
            raise ValueError('unsafe parent flags')
    if request['dataset_manifest_sha256'] != digest or request['dataset'] != root.relative_to(workspace).as_posix():
        raise ValueError('C1 audit belongs to a different dataset manifest')
    binding = manifest['source_manifests']['chart']
    if binding != request['chart_binding']:
        raise ValueError('C1 chart binding mismatch')
    chart_file = _contained(workspace/CHART_ROOT, workspace/binding['path'])
    chart, chart_hash, _ = read_metadata(chart_file)
    if chart_hash != binding['sha256']:
        raise ValueError('chart manifest changed')
    for name, source in (('chart_features.py', chart), ('forecast_features.py', manifest)):
        if file_hash(Path(__file__).with_name(name)) != source['code_sha256'][name]:
            raise ValueError('frozen feature implementation changed')
    inspect_chart_dataset(chart_file)
    records = _feature_records(manifest)
    chart_records = sorted((r for r in chart['files'] if r['path'].endswith('.features.jsonl.gz')), key=lambda r: r['path'])
    if [(r['path'][:7], r['rows']) for r in records] != [(r['path'][:7], r['rows']) for r in chart_records]:
        raise ValueError('parent/chart monthly inventory mismatch')
    bound = dict(parent={'path': manifest_path.relative_to(workspace).as_posix(), 'sha256': digest},
                 audit={'path': audit_manifest.relative_to(workspace).as_posix(), 'sha256': audit_hash},
                 chart=binding)
    return root, manifest, chart_file, chart, evidence, bound, records


def build_context_dataset(*, workspace, dataset, audit, dataset_id, progress=None):
    workspace = workspace.resolve()
    validate_id(dataset_id)
    output = _contained(workspace/OUTPUT, workspace/OUTPUT/dataset_id)
    if output.exists():
        raise FileExistsError('dataset ID exists; use inspect instead of rebuilding it')
    if shutil.disk_usage(workspace).free < 256*1024**2:
        raise OSError('less than 256 MiB free')
    root, parent, chart_file, chart, evidence, binding, records = bind_inputs(workspace, dataset, audit)
    stream = ContextStream(float(chart['source_units']['tick_size']))
    strict = {f: FrameAudit(n) for f, n in FRAMES.items()}
    counts = np.zeros(len(SCHEMA), dtype=np.int64)
    total = 0
    first = last = None
    files, months = [], {}
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix='.partial-observed-context-', dir=output.parent) as name:
        temporary = Path(name)
        # Persist the fixed transformation specification before computing any
        # new features. Interrupted output never becomes a completed dataset.
        _write_json(temporary/'request.json', dict(dataset_id=dataset_id, binding=binding,
                    contract=CONTRACT, contract_sha256=content_hash(CONTRACT)))
        with closing(checked_rows(chart_file.parent, chart, '.features.jsonl.gz')) as rows:
            for rec in records:
                source = _contained(root, root/rec['path'])
                if source.stat().st_size != rec['bytes'] or file_hash(source) != rec['sha256']:
                    raise ValueError('parent feature hash/size mismatch')
                with np.load(source, allow_pickle=False) as arrays:
                    if set(arrays.files) != {'X', 'time_utc_s'}:
                        raise ValueError('unexpected parent feature arrays')
                    # X is deliberately not decoded or copied: the sidecar
                    # binds its hash and joins by the exact existing row order.
                    times = arrays['time_utc_s']
                if times.shape != (rec['rows'],) or times.dtype.kind not in 'iu':
                    raise ValueError('invalid parent timestamps')
                matrix = np.full((len(times), len(SCHEMA)), np.nan, dtype=np.float64)
                for i, stamp in enumerate(times):
                    row = next(rows, None)
                    if row is None or utc(row['checkpoint_utc']).timestamp() != stamp:
                        raise ValueError('parent/chart checkpoint mismatch')
                    matrix[i] = stream.push(row)
                    for frame in FRAMES:
                        strict[frame].push(row['values'][frame], row['checkpoint_utc'])
                    first = first or row['checkpoint_utc']
                    last = row['checkpoint_utc']
                if np.isinf(matrix).any() or file_hash(source) != rec['sha256']:
                    raise ValueError('nonfinite context or parent changed while reading')
                finite = np.isfinite(matrix).sum(axis=0)
                counts += finite
                total += len(times)
                month = rec['path'][:7]
                path = temporary/(month+'.context.npz')
                np.savez_compressed(path, X_context=matrix, time_utc_s=times)
                files.append(dict(path=path.name, rows=len(times), bytes=path.stat().st_size, sha256=file_hash(path)))
                months[month] = dict(rows=len(times), available=finite.tolist())
                if progress:
                    progress(f'built month={month} rows={len(times)} context_columns={len(SCHEMA)}')
                if shutil.disk_usage(workspace).free < 128*1024**2:
                    raise OSError('free space below 128 MiB; incomplete dataset not published')
            if next(rows, None) is not None or total != evidence['checkpoints'] or total == 0:
                raise ValueError('C1/parent checkpoint totals differ')
        frame_results = {}
        for fi, frame in enumerate(FRAMES):
            s = stream.states[frame]
            strict_report = strict[frame].report()
            if strict_report != evidence['frames'][frame] or s.total != strict_report['unique_complete_buckets'] or s.gaps != strict_report['gap_resets']:
                raise ValueError('complete bucket/reset counts differ from C1')
            fields = {}
            for j, field in enumerate(FIELDS):
                n = int(counts[fi*(len(FIELDS)+len(METADATA))+j])
                fields[field] = dict(strict_available=strict_report['fields'][field]['available'],
                                     observed_available=n, observed_fraction=n/total)
            frame_results[frame] = dict(complete_buckets=s.total, gaps_retained=s.gaps, fields=fields)
        for item in binding.values():
            if file_hash(workspace/item['path']) != item['sha256']:
                raise ValueError('source metadata changed during build')
        report = dict(status=STATUS, dataset_id=dataset_id, checkpoints=total,
                      columns=len(SCHEMA), first=first, last=last, frames=frame_results, monthly=months,
                      feature_availability={c['name']: int(n) for c, n in zip(SCHEMA, counts)},
                      conclusion='OBSERVED_CONTEXT_BUILT_PREDICTIVE_BENEFIT_NOT_TESTED', **FLAGS)
        _write_json(temporary/'report.json', report)
        for filename in ('request.json', 'report.json'):
            path = temporary/filename
            files.append(dict(path=filename, bytes=path.stat().st_size, sha256=file_hash(path)))
        code = [Path(__file__).with_name(f) for f in ('context_dataset.py', 'observed_context.py',
                 'context_audit.py', 'forecast_dataset.py', 'chart_features.py', 'chart_dataset.py')]
        _write_json(temporary/'manifest.json', dict(status=STATUS, dataset_id=dataset_id,
                    created_at=datetime.now(UTC).isoformat(), binding=binding,
                    contract=CONTRACT, contract_sha256=content_hash(CONTRACT), files=files,
                    code_sha256={p.name: file_hash(p) for p in code}, **FLAGS))
        temporary.rename(output)
    return output


def inspect_context_dataset(path, *, verify_shards=False):
    """Inspect this sidecar only. Never reopen parent features or outcome files."""
    manifest = read_metadata(_contained(path, path/'manifest.json'))[0]
    if manifest.get('status') != STATUS or manifest.get('contract') != CONTRACT or manifest.get('contract_sha256') != content_hash(CONTRACT):
        raise ValueError('unsupported context sidecar contract/status')
    names = [r['path'] for r in manifest['files']]
    if len(names) != len(set(names)) or not {'report.json', 'request.json'}.issubset(names):
        raise ValueError('invalid sidecar inventory')
    report = request = None
    count = 0
    available = np.zeros(len(SCHEMA), dtype=np.int64)
    previous = None
    for record in manifest['files']:
        name = record['path']
        if Path(name).name != name or (name not in ('report.json', 'request.json') and not name.endswith('.context.npz')):
            raise ValueError('unsafe sidecar filename')
        file = _contained(path, path/name)
        if file.stat().st_size != record['bytes'] or (verify_shards or file.suffix == '.json') and file_hash(file) != record['sha256']:
            raise ValueError('sidecar file hash/size mismatch')
        if name == 'report.json':
            report = read_metadata(file)[0]
        elif name == 'request.json':
            request = read_metadata(file)[0]
        else:
            count += record['rows']
            if verify_shards:
                with np.load(file, allow_pickle=False) as data:
                    if set(data.files) != {'X_context', 'time_utc_s'}:
                        raise ValueError('invalid sidecar arrays')
                    X, t = data['X_context'], data['time_utc_s']
                if X.shape != (record['rows'], len(SCHEMA)) or t.shape != (record['rows'],) or t.dtype.kind not in 'iu' or np.isinf(X).any():
                    raise ValueError('invalid sidecar values/shapes')
                if not len(t) or (np.diff(t) <= 0).any() or (t % 300).any() or (previous is not None and t[0] <= previous) or t[-1] > utc(CONTRACT['cutoff_exclusive']).timestamp():
                    raise ValueError('invalid sidecar chronology')
                previous = t[-1]
                available += np.isfinite(X).sum(axis=0)
    if report is None or request is None or count != report['checkpoints'] or count <= 0:
        raise ValueError('sidecar counts/report missing')
    if any(r.get('dataset_id') != manifest['dataset_id'] for r in (report, request)) or request['binding'] != manifest['binding'] or request['contract'] != CONTRACT or request['contract_sha256'] != content_hash(CONTRACT):
        raise ValueError('sidecar identity/binding mismatch')
    if report.get('status') != STATUS or any(r.get(k) is not v for r in (report, manifest) for k, v in FLAGS.items()):
        raise ValueError('unsafe sidecar flags')
    if verify_shards and any(report['feature_availability'][c['name']] != int(n) for c, n in zip(SCHEMA, available)):
        raise ValueError('sidecar availability counts differ')
    return report
