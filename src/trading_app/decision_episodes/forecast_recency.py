"""One bounded recency revision of P1 forecasting; no broker or order access."""

import calendar
import copy
import shutil
import time
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import sklearn
from threadpoolctl import threadpool_limits

from trading_app.decision_episodes import forecast_research as original
from trading_app.decision_episodes.artifacts import _contained, read_metadata
from trading_app.decision_episodes.chart_dataset import _write_json, file_hash
from trading_app.decision_episodes.chart_features import utc
from trading_app.decision_episodes.forecast_dataset import FLAGS, HORIZONS, OUTPUT as DATA_ROOT
from trading_app.decision_episodes.forecast_metrics import development_gate, score, weekly_difference_ci
from trading_app.decision_episodes.forecast_models import baseline_forecasts, fit_checked, fit_model
from trading_app.decision_episodes.protocol import content_hash, validate_id

OUTPUT = Path('data/research/xauusd/market_prediction_recency')
WINDOWS = (6, 12)
REFERENCES = ('EMPIRICAL', 'ZERO', 'MOMENTUM', 'FAIR', 'CAL_PRIOR')
CONFIGURATIONS = [f'M{m:02}_TREE_{g}' for m in WINDOWS for g in ('BASIC', 'GRAPH')]
BASELINES = [f'M{m:02}_{b}' for m in WINDOWS for b in REFERENCES]
SPEC = {
    **copy.deepcopy(original.SPEC), 'version': 'price_forecast_recency_v1',
    'revision_number': 1, 'further_automatic_revisions': 0,
    'configurations': CONFIGURATIONS, 'baselines': BASELINES,
    'windows_months': list(WINDOWS),
    'window_rule': 'subtract calendar months from original FIT end in UTC; clamp day; intersect original FIT',
    'baseline_rule': 'window-matched FIT distributions; FAIR p=.5 and CAL_PRIOR smoothed CAL up frequency use ZERO quantiles',
    'gate_reference': 'best metric across all window-matched and original simple baselines',
    'comparison': 'identical original validation timestamps and answers; original models never refitted',
    'revisions': 'this is the sole permitted revision; unsupported => bounded family closed',
}


def subtract_months(end, months):
    """Calendar subtraction, not an approximation of a month as thirty days."""
    if months not in WINDOWS:
        raise ValueError('only six/twelve-month windows are frozen')
    end = end.astimezone(UTC)
    year, month = divmod(end.year * 12 + end.month - 1 - months, 12)
    month += 1
    return end.replace(year=year, month=month, day=min(end.day, calendar.monthrange(year, month)[1]))


def window_bounds(manifest):
    bounds = {}
    for fi in SPEC['fold_ids']:
        fold = next(f for f in manifest['folds'] if f['fold_id'] == fi)
        start, end = map(utc, fold['FIT'])
        for months in WINDOWS:
            lower = max(start, subtract_months(end, months))
            if lower >= end:
                raise ValueError('empty recency interval')
            bounds[f'f{fi:02}-M{months:02}'] = [lower.isoformat(), end.isoformat()]
    return bounds


def recent_inputs(data, fold_id, horizon, months):
    """Restrict FIT only; inherited purging and all CAL/VAL observations survive."""
    bounds = window_bounds(data['manifest'])[f'f{fold_id:02}-M{months:02}']
    lower = int(utc(bounds[0]).timestamp())
    fi = next(i for i, f in enumerate(data['manifest']['folds']) if f['fold_id'] == fold_id)
    # Copy the small admission matrix, not the price/features. Never mutate the
    # original data or admit excluded rows just because they are recent.
    roles = data['roles'].copy()
    roles[(roles[:, fi] == 1) & (data['times'] < lower), fi] = 0
    parts = original.cell_inputs({**data, 'roles': roles}, fold_id, horizon)
    return (*parts, bounds)


def recent_baselines(fit, cal, val, momentum):
    result = baseline_forecasts(fit['y'], fit['scale'], val['scale'], momentum)
    nonflat = np.abs(cal['y'][:, 0]) > SPEC['flat_epsilon_price']
    labels = cal['y'][nonflat, 0] > 0
    prior = float((labels.sum() + 1) / (len(labels) + 2))
    # These probability references do not learn chart relationships. They expose
    # apparent gains caused solely by changing the unconditional UP frequency.
    q = result['ZERO'][0]
    result['FAIR'] = (q.copy(), np.full(len(val['y']), .5))
    result['CAL_PRIOR'] = (q.copy(), np.full(len(val['y']), prior))
    return result


def code_hashes():
    return {**original.code_hashes(), Path(__file__).name: file_hash(Path(__file__))}


def lock_revision(workspace, dataset, previous, research_id):
    validate_id(research_id)
    dataset = _contained(workspace / DATA_ROOT, workspace / dataset)
    previous = _contained(workspace / original.OUTPUT, workspace / previous)
    old = original.inspect_research(previous)
    old_request = read_metadata(previous / 'request.json')[0]
    metadata = original.inspect_forecast_dataset(dataset)
    digest = file_hash(dataset / 'manifest.json')
    if old_request['dataset_manifest_sha256'] != digest or old_request['dataset'] != dataset.relative_to(workspace).as_posix():
        raise ValueError('original experiment used a different dataset')
    if old['nominee'] is not None:
        raise ValueError('recency revision requires an unsupported original comparison')
    if old_request['code_sha256'] != original.code_hashes():
        raise ValueError('original forecasting implementation changed; revision is not comparable')
    request = {
        'specification': SPEC, 'research_id': research_id,
        'dataset': dataset.relative_to(workspace).as_posix(), 'dataset_manifest_sha256': digest,
        'previous': previous.relative_to(workspace).as_posix(),
        'previous_manifest_sha256': file_hash(previous / 'manifest.json'),
        'windows_utc': window_bounds(metadata['manifest']), 'code_sha256': code_hashes(),
        'versions': {'numpy': np.__version__, 'sklearn': sklearn.__version__},
    }
    request['request_sha256'] = content_hash(request)
    parent = _contained(workspace / 'data/research', workspace / OUTPUT)
    parent.mkdir(parents=True, exist_ok=True)
    root = _contained(parent, parent / research_id)
    if root.exists():
        if read_metadata(root / 'request.json')[0] != request:
            raise ValueError('frozen revision differs; do not overwrite this ID')
    else:
        with TemporaryDirectory(prefix='.partial-lock-', dir=parent) as temp:
            tmp = Path(temp)
            _write_json(tmp / 'request.json', request)
            tmp.rename(root)
    return root, dataset, previous, request


def assert_paired(candidate, reference):
    if not np.array_equal(candidate['time'], reference['time']) or not np.array_equal(candidate['y'], reference['y']):
        raise ValueError('revision and original validation samples differ')


def summarize_revision(root, previous, state):
    old = original.inspect_research(previous)
    report = {
        'status': 'COMPARISON_COMPLETE', 'source': 'P1_MARKET_MOVEMENT_RECENCY_REVISION',
        'scores': {}, 'original_scores': old['scores'], 'decisions': {}, 'comparison_to_original': {},
        'fit_accounting': state, 'revision_number': 1, 'further_automatic_revisions': 0,
        'sealed_final_test_evaluated': False, **{**FLAGS, 'ml_training_performed': True},
    }
    for h in HORIZONS:
        reference = original.load_predictions(previous, 'ZERO', h)
        report['scores'][str(h)] = {}
        for name in BASELINES + CONFIGURATIONS:
            a = original.load_predictions(root, name, h)
            assert_paired(a, reference)
            report['scores'][str(h)][name] = score(a['y'], a['q'], a['p'])
    primary = report['scores']['60']
    baseline_scores = {n: primary[n] for n in BASELINES}
    baseline_scores.update({f'ORIGINAL_{n}': old['scores']['60'][n] for n in original.BASELINES})
    best = min(baseline_scores, key=lambda n: baseline_scores[n]['mae'][0])
    reference = original.load_predictions(previous if best.startswith('ORIGINAL_') else root,
                                          best.removeprefix('ORIGINAL_'), 60)
    report['primary_baseline_scores'] = baseline_scores
    report['endpoint_comparison_baseline'] = best
    for name in CONFIGURATIONS:
        a = original.load_predictions(root, name, 60)
        assert_paired(a, reference)
        delta = np.abs(a['y'][:, 0] - reference['q'][:, 0, 1]) - np.abs(a['y'][:, 0] - a['q'][:, 0, 1])
        ci = weekly_difference_ci(a['time'], delta)
        folds = []
        for fi in SPEC['fold_ids']:
            baseline = {n: original.read_cell(root / 'cells' / f'f{fi:02}-h60-{n}')['overall'] for n in BASELINES}
            baseline.update({f'ORIGINAL_{n}': original.read_cell(previous / 'cells' / f'f{fi:02}-h60-{n}')['overall'] for n in original.BASELINES})
            folds.append({'candidate': original.read_cell(root / 'cells' / f'f{fi:02}-h60-{name}')['overall'], 'baselines': baseline})
        report['decisions'][name] = {
            **development_gate(primary[name], baseline_scores, folds, ci),
            'weekly_endpoint_error_improvement': ci,
        }
        old_name = name.split('_', 1)[1]
        # Describe paired improvements against the old matching model as well as
        # baselines. Beating a previously weak model alone is not promotion.
        report['comparison_to_original'][name] = {
            str(h): {
                'original_configuration': old_name,
                'endpoint_mae_improvement_fraction': 1 - report['scores'][str(h)][name]['mae'][0] / old['scores'][str(h)][old_name]['mae'][0],
                'brier_improvement_fraction': 1 - report['scores'][str(h)][name]['brier'] / old['scores'][str(h)][old_name]['brier'],
            } for h in HORIZONS
        }
    passed = [n for n in CONFIGURATIONS if report['decisions'][n]['supported_for_separate_final_test_planning']]
    report['nominee'] = min(passed, key=lambda n: (-report['decisions'][n]['endpoint_mae_improvement_fraction'], n)) if passed else None
    report['conclusion'] = 'DEVELOPMENT_SUPPORT_REQUIRES_UNTOUCHED_FINAL_TEST' if passed else 'BOUNDED_FORECAST_FAMILY_CLOSED_NO_SUPPORTED_MODEL'
    report['next_action'] = 'PHASE_3_1_FINAL_TEST_PROVENANCE_ONLY' if passed else 'STOP_THIS_FAMILY_NO_MORE_AUTOMATIC_TUNING_OR_FINAL_TEST'
    report['limitations'] = old['limitations'] + [
        'sole revision motivated by already inspected validation; not independent confirmation',
        'recency also changes the chronological sample under the unchanged 20k cap',
        'subgroup volatility cutoffs use each window FIT and are not identical across windows',
        'new probability references strengthen the comparison; original artifacts remain unchanged',
    ]
    return report


def run_revision(*, workspace, dataset, previous, research_id, progress=print):
    workspace = Path(workspace).resolve()
    root, dataset, previous, request = lock_revision(workspace, Path(dataset), Path(previous), research_id)
    if (root / 'manifest.json').exists():
        return inspect_revision(root)
    if shutil.disk_usage(workspace).free < 2 * 1024**3:
        raise OSError('need 2 GiB free before fitting')
    lock = root / 'running.lock'
    with lock.open('x') as handle:
        handle.write(datetime.now(UTC).isoformat())
    start = time.monotonic()
    try:
        state = read_metadata(root / 'state.json')[0] if (root / 'state.json').exists() else {'fit_attempts': 0, 'completed_fits': 0, 'elapsed_seconds': 0.0}
        elapsed = state['elapsed_seconds']
        cells = root / 'cells'
        cells.mkdir(exist_ok=True)

        def checkpoint(status):
            state.update(status=status, elapsed_seconds=elapsed + time.monotonic() - start)
            original.atomic_json(root / 'state.json', state)

        def budget():
            if elapsed + time.monotonic() - start >= SPEC['max_elapsed_seconds']:
                raise TimeoutError('frozen compute budget exhausted; incomplete, not rejection')

        def fit_call(estimator, X, y):
            budget()
            state['fit_attempts'] += 1
            checkpoint('FITTING')
            fit_checked(estimator, X, y)
            state['completed_fits'] += 1
            checkpoint('FITTING')

        checkpoint('LOADING_BOUND_DEVELOPMENT_DATA')
        data = original.load_data(dataset)
        if window_bounds(data['manifest']) != request['windows_utc'] or file_hash(dataset / 'manifest.json') != request['dataset_manifest_sha256']:
            raise ValueError('dataset changed after revision lock')
        with threadpool_limits(limits=SPEC['threads']):
            for fi in SPEC['fold_ids']:
                for h in HORIZONS:
                    for months in WINDOWS:
                        budget()
                        parts, available, schema, momentum, efficiency, scale_rule, bounds = recent_inputs(data, fi, h, months)
                        fit, cal, val = parts
                        base = recent_baselines(fit, cal, val, momentum)
                        for suffix in [*REFERENCES, 'TREE_BASIC', 'TREE_GRAPH']:
                            budget()
                            name = f'M{months:02}_{suffix}'
                            cell = f'f{fi:02}-h{h}-{name}'
                            if (cells / cell).exists():
                                verify_cell(cells / cell, request['request_sha256'])
                                progress(f'verified existing {cell}')
                                continue
                            progress(f'fitting {cell} FIT={len(fit["y"])} CAL={len(cal["y"])} VAL={len(val["y"])}')
                            before = state['completed_fits']
                            model = None
                            if suffix in base:
                                q, p = base[suffix]
                            else:
                                model = fit_model('TREE', suffix.split('_')[1], schema, fit['X'], fit['y'], fit['scale'], cal['X'], cal['y'], cal['scale'], fit_call)
                                q, p = model.predict(val['X'], val['scale'])
                            meta = dict(configuration=name, fold_id=fi, horizon=h, months=months, window_utc=bounds,
                                        available_rows=available, fit_rows_used=len(fit['y']), calibration_rows=len(cal['y']), validation_rows=len(val['y']),
                                        first_fit_utc_s=int(fit['time'][0]), last_fit_utc_s=int(fit['time'][-1]), scale_rule=scale_rule,
                                        completed_fits=state['completed_fits']-before, encoded_columns=len(model.encoder.rules) if model else 0)
                            original.save_cell(cells, cell, request['request_sha256'], val['y'], q, p, val['time'], val['scale'], efficiency, fit['scale'], meta,
                                               model={'model': model, 'scale_rule': scale_rule, 'schema': schema} if model else None, fit_times=fit['time'])
                            checkpoint('CELL_COMPLETE')
                        del parts, fit, cal, val
        if file_hash(dataset / 'manifest.json') != request['dataset_manifest_sha256'] or code_hashes() != request['code_sha256'] or file_hash(previous / 'manifest.json') != request['previous_manifest_sha256']:
            raise ValueError('bound evidence/code changed during revision')
        report = summarize_revision(root, previous, state.copy())
        checkpoint('COMPARISON_COMPLETE')
        report['fit_accounting'] = state.copy()
        original.atomic_json(root / 'report.json', report)
        original.atomic_json(root / 'manifest.json', {
            'request_sha256': request['request_sha256'], 'request_file_sha256': file_hash(root / 'request.json'),
            'report_sha256': file_hash(root / 'report.json'),
        })
        return report
    except BaseException:
        if 'checkpoint' in locals():
            checkpoint('INCOMPLETE_NO_SELECTION')
        raise
    finally:
        lock.unlink()


def verify_cell(path, request_hash):
    original.read_cell(path)
    if read_metadata(path / 'manifest.json')[0]['request_sha256'] != request_hash:
        raise ValueError('revision cell binding mismatch')


def inspect_revision(root):
    root = Path(root)
    request = read_metadata(root / 'request.json')[0]
    manifest = read_metadata(root / 'manifest.json')[0]
    if request['specification'] != SPEC or request['request_sha256'] != content_hash({k: v for k, v in request.items() if k != 'request_sha256'}):
        raise ValueError('frozen revision specification mismatch')
    if manifest['request_sha256'] != request['request_sha256'] or manifest['request_file_sha256'] != file_hash(root / 'request.json') or manifest['report_sha256'] != file_hash(root / 'report.json'):
        raise ValueError('revision artifact hash mismatch')
    report = read_metadata(root / 'report.json')[0]
    if report['status'] != 'COMPARISON_COMPLETE' or report['sealed_final_test_evaluated'] is not False or any(report.get(k) is not v for k, v in FLAGS.items() if k != 'ml_training_performed'):
        raise ValueError('unsafe/incomplete revision report')
    for fi in SPEC['fold_ids']:
        for h in HORIZONS:
            for name in BASELINES + CONFIGURATIONS:
                verify_cell(root / 'cells' / f'f{fi:02}-h{h}-{name}', request['request_sha256'])
    return report
