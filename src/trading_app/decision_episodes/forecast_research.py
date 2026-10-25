"""Frozen, resumable price-forecast comparison using development data only."""

import json
import shutil
import time
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

import joblib
import numpy as np
import sklearn
from threadpoolctl import threadpool_limits

from trading_app.decision_episodes.artifacts import _contained, read_metadata
from trading_app.decision_episodes.chart_dataset import _write_json, file_hash
from trading_app.decision_episodes.chart_features import utc
from trading_app.decision_episodes.forecast_dataset import (
    FLAGS, HORIZONS, OUTPUT as DATA_ROOT, inspect_forecast_dataset,
)
from trading_app.decision_episodes.forecast_metrics import conditions, development_gate, score, weekly_difference_ci
from trading_app.decision_episodes.forecast_models import MODEL_SETTINGS, baseline_forecasts, fit_checked, fit_model
from trading_app.decision_episodes.protocol import content_hash, validate_id

OUTPUT = Path('data/research/xauusd/market_prediction')
CONFIGURATIONS = [f'{family}_{group}' for family in ('LINEAR', 'TREE') for group in ('BASIC', 'GRAPH', 'SETUP')]
BASELINES = ['EMPIRICAL', 'ZERO', 'MOMENTUM']
SPEC = {
    'version': 'price_forecast_research_v1', 'primary_horizon': 60,
    'horizons': list(HORIZONS), 'fold_ids': [1, 10, 20],
    'fold_selection': 'first/middle/last fixed before fitting, not score selected',
    'configurations': CONFIGURATIONS, 'baselines': BASELINES,
    'max_fit_rows': 20000, 'sampling': 'evenly spaced chronological eligible FIT indices; no random split',
    'minimum_rows': {'FIT': 1000, 'CALIBRATION': 200, 'VALIDATION': 200},
    'model_settings': MODEL_SETTINGS, 'threads': 2, 'max_elapsed_seconds': 2700,
    'uncertainty': 'CAL normalized residual quantiles .1/.5/.9 around FIT point model, scaled by past ATR',
    'scale': 'M1 ATR20; missing filled FIT median; floor max(FIT ATR 5th percentile,0.01)',
    'probability': 'UP conditional on nonflat endpoint; CAL logistic logit mapping; no class weights',
    'flat_epsilon_price': 1e-9, 'early_stopping': False,
    'gate': {'endpoint_mae_min_improvement': .02, 'all_target_pinball_min_improvement': .02,
             'brier_min_improvement': .01, 'endpoint_coverage80_each_fold': [.75, .85],
             'positive_mae_and_balanced_direction_folds': 2, 'bootstrap_weeks_min': 12,
             'bootstrap_iterations': 1000, 'bootstrap_lower95_positive': True},
    'final_test': 'UNASSIGNED_UNOPENED; inherited data is development only',
    'budget_exhaustion': 'INCOMPLETE_NO_SELECTION; never claim a finished comparison',
    'nomination': 'all primary gates; largest primary endpoint MAE improvement, name tie-break',
    'revisions': 'at most one separately justified revision, <=4 extra configurations; no automatic search',
}


def load_data(root):
    """Only declared development matrices; no raw data, broker or reserved tree."""
    evidence = inspect_forecast_dataset(root, verify_shards=True)
    m, report = evidence['manifest'], evidence['report']
    n, width = report['counts']['checkpoints'], len(m['contract']['features'])
    data = {'X': np.empty((n, width), dtype=np.float32), 'y': np.empty((n, 3, 3)),
            'valid': np.empty((n, 3), dtype=bool), 'roles': np.empty((n, len(m['folds'])), dtype=np.int8),
            'times': np.empty(n, dtype=np.int64), 'reference': np.empty(n)}
    records = {r['path']: r for r in m['files']}
    offset = 0
    for record in m['files']:
        if record.get('table') != 'features':
            continue
        month = record['path'].split('.')[0]
        names = [month+'.'+t+'.npz' for t in ('features', 'targets', 'admission')]
        if any(name not in records or records[name]['rows'] != record['rows'] for name in names):
            raise ValueError('unpaired dataset matrices')
        paths = [_contained(root, root/name) for name in names]
        count = record['rows']
        with np.load(paths[0], allow_pickle=False) as x, np.load(paths[1], allow_pickle=False) as y, np.load(paths[2], allow_pickle=False) as a:
            if x['X'].shape != (count, width) or y['y'].shape != (count, 3, 3) or y['valid'].shape != (count, 3) or a['roles'].shape != (count, len(m['folds'])):
                raise ValueError('dataset matrix shape mismatch')
            sl = slice(offset, offset+count)
            for key, value in (('X', x['X']), ('times', x['time_utc_s']), ('y', y['y']),
                               ('valid', y['valid']), ('roles', a['roles']), ('reference', y['reference_bid'])):
                data[key][sl] = value
        for name, path in zip(names, paths):
            if file_hash(path) != records[name]['sha256']:
                raise ValueError('dataset changed while loading')
        offset += count
    if offset != n or np.any(np.diff(data['times']) <= 0) or np.isinf(data['X']).any():
        raise ValueError('invalid matrix count/order/features')
    if not np.isfinite(data['y'][data['valid']]).all() or not np.isnan(data['y'][~data['valid']]).all():
        raise ValueError('invalid target masks')
    if not np.isfinite(data['reference']).all() or (data['reference'] <= 0).any():
        raise ValueError('invalid past reference price')
    times = data['times']
    if times[-1] > int(utc('2026-07-03T00:00:00+00:00').timestamp()):
        raise ValueError('development source cutoff crossed')
    for fi, fold in enumerate(m['folds']):
        roles = np.zeros(n, dtype=np.int8)
        for code, role in enumerate(('FIT', 'CALIBRATION', 'VALIDATION'), 1):
            a, b = (int(utc(s).timestamp()) for s in fold[role])
            roles[(times >= a) & (times+240*60 < b)] = code
        if not np.array_equal(roles, data['roles'][:, fi]):
            raise ValueError('chronological admission mismatch')
    data['manifest'] = m
    return data


def cell_inputs(data, fold_id, horizon):
    fi = next(i for i, f in enumerate(data['manifest']['folds']) if f['fold_id'] == fold_id)
    hi = HORIZONS.index(horizon)
    indices = [np.flatnonzero((data['roles'][:, fi] == role) & data['valid'][:, hi]) for role in (1, 2, 3)]
    available = dict(zip(('FIT', 'CALIBRATION', 'VALIDATION'), map(len, indices)))
    for role, minimum in SPEC['minimum_rows'].items():
        if available[role] < minimum:
            raise ValueError(f'insufficient {role} rows in fold {fold_id}, horizon {horizon}')
    # Deterministic thinning reduces compute, never mixes chronological roles.
    fit = indices[0]
    if len(fit) > SPEC['max_fit_rows']:
        fit = fit[np.linspace(0, len(fit)-1, SPEC['max_fit_rows'], dtype=int)]
    indices[0] = fit
    schema = data['manifest']['contract']['features']
    names = [c['name'] for c in schema]
    atr = data['X'][:, names.index('M1.atr20')]
    known = atr[fit][np.isfinite(atr[fit]) & (atr[fit] > 0)]
    if not len(known):
        raise ValueError('no past FIT volatility')
    median, floor = float(np.median(known)), max(float(np.quantile(known, .05)), .01)
    scales = np.maximum(np.where(np.isfinite(atr) & (atr > 0), atr, median), floor)
    values = [{'X': data['X'][idx], 'y': data['y'][idx, hi], 'scale': scales[idx],
               'time': data['times'][idx], 'reference': data['reference'][idx]} for idx in indices]
    val = indices[2]
    ret = data['X'][val, names.index('M1.return_5')]
    momentum = np.where(np.isfinite(ret), ret/(1+ret)*data['reference'][val]*(horizon/5), 0)
    efficiency = data['X'][val, names.index('M5.efficiency_20')]
    return values, available, schema, momentum, efficiency, {'median': median, 'floor': floor}


def atomic_json(path, value):
    temp = path.with_suffix('.tmp')
    _write_json(temp, value)
    temp.replace(path)


def code_hashes():
    here = Path(__file__)
    return {p.name: file_hash(p) for p in (here, here.with_name('forecast_models.py'), here.with_name('forecast_metrics.py'))}


def lock_request(workspace, dataset, research_id):
    validate_id(research_id)
    dataset = _contained(workspace/DATA_ROOT, workspace/dataset)
    # Metadata inspection only: specification is written before any model fit.
    inspect_forecast_dataset(dataset)
    request = {'specification': SPEC, 'dataset': dataset.relative_to(workspace).as_posix(),
               'dataset_manifest_sha256': file_hash(dataset/'manifest.json'), 'code_sha256': code_hashes(),
               'versions': {'numpy': np.__version__, 'sklearn': sklearn.__version__}, 'research_id': research_id}
    request['request_sha256'] = content_hash(request)
    parent = _contained(workspace/'data/research', workspace/OUTPUT)
    parent.mkdir(parents=True, exist_ok=True)
    root = parent/research_id
    if root.exists():
        if read_metadata(root/'request.json')[0] != request:
            raise ValueError('frozen request/code/dataset differs; do not overwrite or retune this ID')
    else:
        with TemporaryDirectory(prefix='.partial-lock-', dir=parent) as name:
            tmp = Path(name)
            _write_json(tmp/'request.json', request)
            tmp.rename(root)
    return root, dataset, request


def read_cell(root):
    m = read_metadata(root/'manifest.json')[0]
    if set(m['files']) not in ({'metrics.json', 'predictions.npz'},
                               {'metrics.json', 'predictions.npz', 'model.joblib', 'fit_times.npy'}):
        raise ValueError('cell artifact inventory mismatch')
    for name, digest in m['files'].items():
        if Path(name).name != name or file_hash(_contained(root, root/name)) != digest:
            raise ValueError('cell artifact hash mismatch')
    return read_metadata(root/'metrics.json')[0]


def save_cell(parent, name, request_hash, y, q, p, times, scale, efficiency, fit_scale,
              metadata, model=None, fit_times=None):
    target = parent/name
    with TemporaryDirectory(prefix='.partial-cell-', dir=parent) as name:
        tmp = Path(name)
        np.savez_compressed(tmp/'predictions.npz', y=y, q=q, p=p, time=times)
        metrics = {'overall': score(y, q, p), 'conditions': {}, **metadata}
        for condition, mask in conditions(times, scale, efficiency, fit_scale).items():
            n = int(mask.sum())
            metrics['conditions'][condition] = score(y[mask], q[mask], p[mask]) if n >= 100 else {'rows': n, 'status': 'SPARSE_NOT_SCORED'}
        if model is not None:
            # Only our own fitted object is saved. Inspect never unpickles it.
            joblib.dump(model, tmp/'model.joblib', compress=3)
            np.save(tmp/'fit_times.npy', fit_times, allow_pickle=False)
        _write_json(tmp/'metrics.json', metrics)
        manifest = {'request_sha256': request_hash, 'files': {p.name: file_hash(p) for p in tmp.iterdir()}}
        _write_json(tmp/'manifest.json', manifest)
        tmp.rename(target)


def load_predictions(root, name, horizon):
    arrays = []
    for fi in SPEC['fold_ids']:
        path = root/'cells'/f'f{fi:02}-h{horizon}-{name}'
        read_cell(path)
        with np.load(path/'predictions.npz', allow_pickle=False) as data:
            arrays.append({k: data[k] for k in ('time', 'y', 'q', 'p')})
    return {k: np.concatenate([a[k] for a in arrays]) for k in arrays[0]}


def summarize(root, state):
    summary = {'source': 'P1_MARKET_MOVEMENT_FORECASTS', 'status': 'COMPARISON_COMPLETE',
               'scores': {}, 'decisions': {}, 'fit_accounting': state, 'sealed_final_test_evaluated': False,
               **{**FLAGS, 'ml_training_performed': True}}
    for horizon in HORIZONS:
        scores = {}
        for name in BASELINES+CONFIGURATIONS:
            a = load_predictions(root, name, horizon)
            scores[name] = score(a['y'], a['q'], a['p'])
        summary['scores'][str(horizon)] = scores
    primary = summary['scores']['60']
    base_scores = {k: primary[k] for k in BASELINES}
    best_name = min(BASELINES, key=lambda n: primary[n]['mae'][0])
    base = load_predictions(root, best_name, 60)
    for name in CONFIGURATIONS:
        a = load_predictions(root, name, 60)
        if not np.array_equal(a['time'], base['time']) or not np.array_equal(a['y'], base['y']):
            raise ValueError('unpaired comparison samples')
        diff = np.abs(a['y'][:, 0]-base['q'][:, 0, 1])-np.abs(a['y'][:, 0]-a['q'][:, 0, 1])
        ci = weekly_difference_ci(a['time'], diff)
        folds = [{'candidate': read_cell(root/'cells'/f'f{fi:02}-h60-{name}')['overall'],
                  'baselines': {b: read_cell(root/'cells'/f'f{fi:02}-h60-{b}')['overall'] for b in BASELINES}}
                 for fi in SPEC['fold_ids']]
        summary['decisions'][name] = {**development_gate(primary[name], base_scores, folds, ci),
                                      'weekly_endpoint_error_improvement': ci}
    supported = [n for n, d in summary['decisions'].items() if d['supported_for_separate_final_test_planning']]
    summary['nominee'] = min(supported, key=lambda n: (-summary['decisions'][n]['endpoint_mae_improvement_fraction'], n)) if supported else None
    summary['conclusion'] = 'DEVELOPMENT_SUPPORT_REQUIRES_UNTOUCHED_FINAL_TEST' if supported else 'NO_CONFIGURATION_PASSES_DECLARED_PRIMARY_FORECAST_CRITERIA'
    summary['limitations'] = ['three fixed development validation months, not final test',
        '20,000 chronological FIT examples maximum per cell, not every historical row',
        'direction probability conditional on nonflat endpoint; FLAT counts reported separately',
        'residual uncertainty is marginal and volatility-scaled, not full conditional distribution or joint path',
        'no news, H4/D1 calendar, costs, order execution or continuous live forecasts',
        'validation comparisons select among six candidates; block intervals are descriptive, not selection-adjusted proof']
    return summary


def run_research(*, workspace, dataset, research_id, progress=print):
    workspace = Path(workspace).resolve()
    root, dataset, request = lock_request(workspace, Path(dataset), research_id)
    # The manifest is the completion marker. A crash after report writing but
    # before this marker can resume from immutable completed cells.
    if (root/'manifest.json').exists():
        return inspect_research(root)
    if shutil.disk_usage(workspace).free < 2*1024**3:
        raise OSError('need 2 GiB free before fitting')
    lock = root/'running.lock'
    # Exclusive creation rejects concurrent runs; a crash lock requires review,
    # never automatic takeover of a possibly active research process.
    with lock.open('x') as handle:
        handle.write(datetime.now(UTC).isoformat())
    start = time.monotonic()
    state = read_metadata(root/'state.json')[0] if (root/'state.json').exists() else {'fit_attempts': 0, 'completed_fits': 0, 'elapsed_seconds': 0.0}
    previous_elapsed = state['elapsed_seconds']
    cells = root/'cells'
    cells.mkdir(exist_ok=True)
    def checkpoint(status):
        state.update(status=status, elapsed_seconds=previous_elapsed+time.monotonic()-start)
        atomic_json(root/'state.json', state)
    def budget():
        if previous_elapsed+time.monotonic()-start >= SPEC['max_elapsed_seconds']:
            raise TimeoutError('frozen compute budget exhausted; comparison incomplete, no selection')
    def fit_call(model, X, y):
        budget()
        state['fit_attempts'] += 1
        checkpoint('FITTING')
        fit_checked(model, X, y)
        state['completed_fits'] += 1
        checkpoint('FITTING')
    try:
        checkpoint('LOADING_BOUND_DEVELOPMENT_DATA')
        data = load_data(dataset)
        if file_hash(dataset/'manifest.json') != request['dataset_manifest_sha256']:
            raise ValueError('dataset manifest changed after lock')
        with threadpool_limits(limits=SPEC['threads']):
            for fi in SPEC['fold_ids']:
                for horizon in HORIZONS:
                    budget()
                    parts, available, schema, momentum, efficiency, scale_rule = cell_inputs(data, fi, horizon)
                    fit, cal, val = parts
                    common = dict(fold_id=fi, horizon=horizon, available_rows=available,
                                  fit_rows_used=len(fit['y']), calibration_rows=len(cal['y']), validation_rows=len(val['y']),
                                  scale_rule=scale_rule, first_fit_utc_s=int(fit['time'][0]), last_fit_utc_s=int(fit['time'][-1]))
                    base = baseline_forecasts(fit['y'], fit['scale'], val['scale'], momentum)
                    for name in BASELINES+CONFIGURATIONS:
                        budget()
                        cell = f'f{fi:02}-h{horizon}-{name}'
                        if (cells/cell).exists():
                            read_cell(cells/cell)
                            if read_metadata(cells/cell/'manifest.json')[0]['request_sha256'] != request['request_sha256']:
                                raise ValueError('cell request mismatch')
                            progress(f'verified existing {cell}')
                            continue
                        progress(f'fitting {cell} FIT={len(fit["y"])} CAL={len(cal["y"])} VAL={len(val["y"])}')
                        model = None
                        before = state['completed_fits']
                        if name in base:
                            q, p = base[name]
                        else:
                            family, group = name.split('_')
                            model = fit_model(family, group, schema, fit['X'], fit['y'], fit['scale'],
                                              cal['X'], cal['y'], cal['scale'], fit_call)
                            q, p = model.predict(val['X'], val['scale'])
                        save_cell(cells, cell, request['request_sha256'], val['y'], q, p, val['time'],
                                  val['scale'], efficiency, fit['scale'],
                                  {**common, 'configuration': name, 'completed_fits': state['completed_fits']-before,
                                   'encoded_columns': len(model.encoder.rules) if model else 0},
                                  model={'model': model, 'scale_rule': scale_rule, 'schema': schema} if model else None,
                                  fit_times=fit['time'])
                        checkpoint('CELL_COMPLETE')
                    del parts, fit, cal, val
        if file_hash(dataset/'manifest.json') != request['dataset_manifest_sha256'] or code_hashes() != request['code_sha256']:
            raise ValueError('source/code changed during run; no final report')
        checkpoint('COMPARISON_COMPLETE')
        report = summarize(root, state.copy())
        atomic_json(root/'report.json', report)
        atomic_json(root/'manifest.json', {'request_sha256': request['request_sha256'], 'report_sha256': file_hash(root/'report.json'),
                                         'request_file_sha256': file_hash(root/'request.json')})
        return report
    except BaseException:
        checkpoint('INCOMPLETE_NO_SELECTION')
        raise
    finally:
        lock.unlink()


def inspect_research(root):
    root = Path(root)
    request = read_metadata(root/'request.json')[0]
    if request['specification'] != SPEC or request['request_sha256'] != content_hash({k: v for k, v in request.items() if k != 'request_sha256'}):
        raise ValueError('frozen research request mismatch')
    m = read_metadata(root/'manifest.json')[0]
    if m['request_sha256'] != request['request_sha256'] or m['report_sha256'] != file_hash(root/'report.json') or m['request_file_sha256'] != file_hash(root/'request.json'):
        raise ValueError('research artifact hash mismatch')
    report = read_metadata(root/'report.json')[0]
    if report['status'] != 'COMPARISON_COMPLETE' or any(report.get(k) is not v for k, v in FLAGS.items() if k != 'ml_training_performed'):
        raise ValueError('unsafe/incomplete research report')
    for fi in SPEC['fold_ids']:
        for h in HORIZONS:
            for name in BASELINES+CONFIGURATIONS:
                cell = root/'cells'/f'f{fi:02}-h{h}-{name}'
                read_cell(cell)
                if read_metadata(cell/'manifest.json')[0]['request_sha256'] != request['request_sha256']:
                    raise ValueError('research cell binding mismatch')
    return report
