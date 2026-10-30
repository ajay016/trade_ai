"""S1 immutable feature-only sequence dataset; no training or label access."""

import importlib.metadata
import os
import platform
import shutil
import struct
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from trading_app.decision_episodes.artifacts import _contained, read_metadata
from trading_app.decision_episodes.chart_dataset import _write_json, file_hash
from trading_app.decision_episodes.chart_features import utc
from trading_app.decision_episodes.context_dataset import bind_inputs, FLAGS as CONTEXT_FLAGS
from trading_app.decision_episodes.forecast_dataset import checked_rows
from trading_app.decision_episodes.protocol import content_hash, validate_id
from trading_app.decision_episodes.sequence_windows import CandleIndex, CONTRACT, EXPERIMENT, FRAMES

OUTPUT = Path('data/features/xauusd/candle_sequences')
STATUS = 'SEQUENCE_INPUTS_BUILT_NOT_TRAINED'
FLAGS = {**CONTEXT_FLAGS, 'neural_dependency_imported': False, 'environment_modified': False}
KEYS = {'time_utc_s', 'reference_bid', 'past_atr20', 'last_index', 'frame_present'} | {
    f'{f}_{suffix}' for f in FRAMES for suffix in ('end_utc_s', 'ohlc')}


def environment_preflight(workspace):
    """Metadata-only: do not import/install torch or touch a broker process."""
    versions = {}
    for package in ('numpy', 'scikit-learn', 'torch'):
        try:
            versions[package] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            versions[package] = None
    return dict(python=platform.python_version(), system=platform.system(), bits=struct.calcsize('P')*8,
                logical_cpus=os.cpu_count(), free_disk_bytes=shutil.disk_usage(workspace).free,
                versions=versions, torch_import_tested=False, neural_training_tested=False,
                status='TORCH_NOT_INSTALLED' if versions['torch'] is None else 'TORCH_PRESENT_RUNTIME_NOT_VERIFIED',
                instruction='S2 must verify pinned dependency additions, runtime smoke and compute budget before training; never upgrade shared packages silently')


def _code_hashes():
    names = ('sequence_windows.py', 'sequence_dataset.py', 'context_dataset.py',
             'forecast_dataset.py', 'chart_features.py', 'chart_dataset.py')
    return {name: file_hash(Path(__file__).with_name(name)) for name in names}


def build_sequence_dataset(*, workspace, dataset, audit, dataset_id, progress=None):
    workspace = Path(workspace).resolve()
    validate_id(dataset_id)
    output = _contained(workspace/OUTPUT, workspace/OUTPUT/dataset_id)
    if output.exists():
        raise FileExistsError('sequence dataset exists; inspect instead of overwriting')
    if shutil.disk_usage(workspace).free < 512*1024**2:
        raise OSError('less than 512 MiB free before sequence build')
    root, parent, chart_file, chart, audit_report, binding, records = bind_inputs(workspace, Path(dataset), Path(audit))
    codes = _code_hashes()
    stream, files, monthly = CandleIndex(), [], {}
    total, first, last = 0, None, None
    counts = {f: dict(current_present=0, full_window=0, partial_window=0, unavailable=0) for f in FRAMES}
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix='.partial-sequences-', dir=output.parent) as temp:
        temporary = Path(temp)
        # Contract is persisted BEFORE processing candles, without reading any
        # target/admission payload. A complete manifest is published atomically.
        request = dict(dataset_id=dataset_id, binding=binding, contract=CONTRACT,
                       contract_sha256=content_hash(CONTRACT), experiment=EXPERIMENT,
                       experiment_sha256=content_hash(EXPERIMENT), code_sha256=codes)
        _write_json(temporary/'request.json', request)
        with closing(checked_rows(chart_file.parent, chart, '.features.jsonl.gz')) as rows:
            for record in records:
                source = _contained(root, root/record['path'])
                if source.stat().st_size != record['bytes'] or file_hash(source) != record['sha256']:
                    raise ValueError('parent feature hash/size mismatch')
                with np.load(source, allow_pickle=False) as a:
                    if set(a.files) != {'X', 'time_utc_s'}:
                        raise ValueError('unexpected parent feature inventory')
                    times = a['time_utc_s']
                if times.shape != (record['rows'],) or times.dtype.kind not in 'iu':
                    raise ValueError('parent timestamp shape/type mismatch')
                start = {f: len(stream.banks[f]) for f in FRAMES}
                values = []
                for stamp in times:
                    row = next(rows, None)
                    if row is None or utc(row['checkpoint_utc']).timestamp() != stamp:
                        raise ValueError('parent/chart sequence timestamps differ')
                    values.append(stream.push(row))
                    first = first or row['checkpoint_utc']
                    last = row['checkpoint_utc']
                arrays = dict(time_utc_s=times, reference_bid=np.array([v[1] for v in values]),
                              past_atr20=np.array([v[2] for v in values]),
                              last_index=np.array([v[3] for v in values], dtype=np.int64),
                              frame_present=np.array([v[4] for v in values], dtype=bool))
                month_counts = {}
                for fi, (f, (_, length)) in enumerate(FRAMES.items()):
                    new = stream.banks[f][start[f]:]
                    arrays[f+'_end_utc_s'] = np.array([int(b.end.timestamp()) for b in new], dtype=np.int64)
                    arrays[f+'_ohlc'] = np.array([[b.open, b.high, b.low, b.close] for b in new], dtype=np.float64).reshape(-1, 4)
                    p, ix = arrays['frame_present'][:, fi], arrays['last_index'][:, fi]
                    c = dict(current_present=int(p.sum()), full_window=int((p & (ix >= length-1)).sum()),
                             partial_window=int((p & (ix < length-1)).sum()), unavailable=int((~p).sum()))
                    month_counts[f] = c
                    for key, n in c.items():
                        counts[f][key] += n
                if file_hash(source) != record['sha256']:
                    raise ValueError('parent changed during sequence build')
                path = temporary/(record['path'][:7]+'.sequences.npz')
                np.savez_compressed(path, **arrays)
                files.append(dict(path=path.name, rows=len(times), bytes=path.stat().st_size, sha256=file_hash(path)))
                monthly[record['path'][:7]] = dict(rows=len(times), frames=month_counts)
                total += len(times)
                if progress:
                    progress(f'built month={record["path"][:7]} checkpoints={len(times)} M5_candles={len(arrays["M5_end_utc_s"])} H1_candles={len(arrays["H1_end_utc_s"])}')
                if shutil.disk_usage(workspace).free < 256*1024**2:
                    raise OSError('less than 256 MiB free; incomplete sequence output not published')
            if next(rows, None) is not None or total != audit_report['checkpoints'] or not total:
                raise ValueError('parent/chart total mismatch')
        if len(stream.banks['H1']) != audit_report['frames']['H1']['unique_complete_buckets']:
            raise ValueError('H1 unique candle count differs from C1')
        if any(file_hash(workspace/b['path']) != b['sha256'] for b in binding.values()) or _code_hashes() != codes:
            raise ValueError('source/code changed during sequence build')
        report = dict(status=STATUS, dataset_id=dataset_id, checkpoints=total, first=first, last=last,
                      unique_candles={f: len(b) for f, b in stream.banks.items()},
                      frame_coverage=counts, monthly=monthly, rows_dropped=0,
                      source_parent_columns=len(parent['contract']['features']),
                      environment=environment_preflight(workspace),
                      conclusion='ORDERED_CANDLE_INPUTS_READY_FOR_S2_PREFLIGHT_AND_MATCHED_FORECAST_EXPERIMENT', **FLAGS)
        _write_json(temporary/'report.json', report)
        for name in ('request.json', 'report.json'):
            p = temporary/name
            files.append(dict(path=name, bytes=p.stat().st_size, sha256=file_hash(p)))
        _write_json(temporary/'manifest.json', dict(status=STATUS, dataset_id=dataset_id, binding=binding,
                    created_at=datetime.now(UTC).isoformat(), contract=CONTRACT, contract_sha256=content_hash(CONTRACT),
                    experiment=EXPERIMENT, experiment_sha256=content_hash(EXPERIMENT), code_sha256=codes, files=files, **FLAGS))
        # Decode and structurally verify our own output before publication, not
        # just a hash check of bytes written by this process.
        inspect_sequence_dataset(temporary, verify_shards=True)
        temporary.rename(output)
    return output


def inspect_sequence_dataset(path, *, verify_shards=False):
    path = Path(path)
    m = read_metadata(_contained(path, path/'manifest.json'))[0]
    if (m.get('status') != STATUS or m.get('contract') != CONTRACT or m.get('contract_sha256') != content_hash(CONTRACT)
            or m.get('experiment') != EXPERIMENT or m.get('experiment_sha256') != content_hash(EXPERIMENT)
            or any(m.get(k) is not v for k, v in FLAGS.items())):
        raise ValueError('unsupported/unsafe sequence contract')
    names = [r['path'] for r in m['files']]
    if len(set(names)) != len(names) or set(names[-2:]) != {'report.json', 'request.json'}:
        raise ValueError('invalid sequence inventory')
    count, report, request = 0, None, None
    for r in m['files']:
        name = r['path']
        if Path(name).name != name or (name not in ('report.json', 'request.json') and not name.endswith('.sequences.npz')):
            raise ValueError('unsafe sequence file name')
        p = _contained(path, path/name)
        if p.stat().st_size != r['bytes'] or (verify_shards or name.endswith('.json')) and file_hash(p) != r['sha256']:
            raise ValueError('sequence file hash/size mismatch')
        if name == 'report.json':
            report = read_metadata(p)[0]
        elif name == 'request.json':
            request = read_metadata(p)[0]
        else:
            count += r['rows']
    if report is None or request is None or count <= 0 or report['checkpoints'] != count:
        raise ValueError('missing sequence report/count')
    if report.get('status') != STATUS or report.get('rows_dropped') != 0 or any(report.get(k) is not v for k, v in FLAGS.items()):
        raise ValueError('unsafe sequence report')
    for key in ('dataset_id', 'binding', 'contract', 'contract_sha256', 'experiment', 'experiment_sha256', 'code_sha256'):
        if request[key] != m[key]:
            raise ValueError('sequence request/manifest mismatch')
    if report['dataset_id'] != m['dataset_id']:
        raise ValueError('sequence report identity mismatch')
    if verify_shards:
        _decode(path, m, report)
    return report


def _decode(path, manifest, report):
    parts, banks = [], {f: [] for f in FRAMES}
    records = [r for r in manifest['files'] if r['path'].endswith('.sequences.npz')]
    if [r['path'] for r in records] != sorted(r['path'] for r in records):
        raise ValueError('unordered sequence partitions')
    for r in records:
        with np.load(_contained(path, path/r['path']), allow_pickle=False) as a:
            if set(a.files) != KEYS or len(a['time_utc_s']) != r['rows']:
                raise ValueError('invalid sequence array inventory/count')
            parts.append({k: a[k] for k in ('time_utc_s', 'reference_bid', 'past_atr20', 'last_index', 'frame_present')})
            for f in FRAMES:
                banks[f].append({'end_utc_s': a[f+'_end_utc_s'], 'ohlc': a[f+'_ohlc']})
    data = {k: np.concatenate([p[k] for p in parts]) for k in parts[0]}
    data['banks'] = {f: {k: np.concatenate([p[k] for p in b]) for k in b[0]} for f, b in banks.items()}
    t, ref, atr, ix, present = [data[k] for k in ('time_utc_s', 'reference_bid', 'past_atr20', 'last_index', 'frame_present')]
    n = report['checkpoints']
    if (t.shape != (n,) or t.dtype.kind not in 'iu' or (np.diff(t) <= 0).any() or (t % 300).any()
            or t[-1] > utc(CONTRACT['cutoff_inclusive']).timestamp() or ref.shape != (n,)
            or not np.isfinite(ref).all() or (ref <= 0).any() or atr.shape != (n,) or np.isinf(atr).any()
            or (atr[np.isfinite(atr)] < 0).any() or ix.shape != (n, 2) or ix.dtype.kind not in 'iu'
            or present.shape != (n, 2) or present.dtype.kind != 'b'):
        raise ValueError('invalid sequence checkpoint arrays')
    if (int(utc(report['first']).timestamp()), int(utc(report['last']).timestamp())) != (int(t[0]), int(t[-1])):
        raise ValueError('sequence boundary mismatch')
    for fi, (f, (minutes, length)) in enumerate(FRAMES.items()):
        b = data['banks'][f]
        ends, prices = b['end_utc_s'], b['ohlc']
        if (ends.ndim != 1 or ends.dtype.kind not in 'iu' or len(ends) != report['unique_candles'][f]
                or (np.diff(ends) < minutes*60).any() or (ends % (minutes*60)).any()
                or prices.shape != (len(ends), 4) or not np.isfinite(prices).all() or (prices <= 0).any()
                or (prices[:, 1] < prices.max(axis=1)).any() or (prices[:, 2] > prices.min(axis=1)).any()):
            raise ValueError('invalid candle bank')
        # Exact as-of indexing forbids both future candles and silently skipping
        # known candles. Availability is determined only from input timestamps.
        expected = np.searchsorted(ends, t, side='right')-1
        if not np.array_equal(ix[:, fi], expected):
            raise ValueError('sequence indices are not exact past-only indices')
        expected_present = np.zeros(n, dtype=bool)
        has = expected >= 0
        expected_present[has] = ends[expected[has]] == t[has]//(minutes*60)*(minutes*60)
        if not np.array_equal(present[:, fi], expected_present):
            raise ValueError('sequence current-frame mask mismatch')
        actual = dict(current_present=int(expected_present.sum()),
                      full_window=int((expected_present & (expected >= length-1)).sum()),
                      partial_window=int((expected_present & (expected < length-1)).sum()), unavailable=int((~expected_present).sum()))
        if actual != report['frame_coverage'][f]:
            raise ValueError('sequence coverage mismatch')
    return data


def load_sequence_dataset(path):
    """Load compact banks once; assemble rolling windows only in bounded batches."""
    path = Path(path)
    report = inspect_sequence_dataset(path, verify_shards=True)
    return _decode(path, read_metadata(path/'manifest.json')[0], report)
