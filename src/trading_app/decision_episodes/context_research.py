"""C3: one frozen, paired development comparison, not an execution policy."""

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
from trading_app.decision_episodes.context_dataset import OUTPUT as CONTEXT_ROOT, inspect_context_dataset
from trading_app.decision_episodes.forecast_dataset import FLAGS, HORIZONS, OUTPUT as DATA_ROOT
from trading_app.decision_episodes.forecast_metrics import development_gate, score, weekly_difference_ci
from trading_app.decision_episodes.forecast_models import fit_checked, fit_model
from trading_app.decision_episodes.forecast_recency import assert_paired, recent_baselines, verify_cell
from trading_app.decision_episodes.observed_context import SCHEMA as CONTEXT_SCHEMA
from trading_app.decision_episodes.protocol import content_hash, validate_id

OUTPUT = Path('data/research/xauusd/market_prediction_context')
CONFIGURATIONS = ['TREE_GRAPH', 'TREE_GRAPH_CONTEXT']
BASELINES = ['EMPIRICAL', 'ZERO', 'MOMENTUM', 'FAIR', 'CAL_PRIOR']
SPEC = {**copy.deepcopy(original.SPEC), 'version': 'paired_observed_context_forecasts_v1',
        'configurations': CONFIGURATIONS, 'baselines': BASELINES,
        'context_columns': CONTEXT_SCHEMA,
        'context_encoding': 'Append 34 float32 columns; map OBSERVED_CONTEXT to GRAPH only for WITH model; unchanged FIT-only encoder',
        'comparison': 'Identical FIT/CAL/VAL rows and scales; original full FIT interval/cap, not recency windows',
        'control_reproduction_atol_rtol': 1e-12,
        'nominal_estimator_fits': 90, 'nominal_cells': 63,
        'revisions': 'No parameter/window search or further automatic revision; failure closes this context hypothesis',
        'final_test': 'UNASSIGNED_UNOPENED; reused inspected development periods are not independent confirmation'}


def configuration_schema(schema, name):
    """Expose the new columns only in WITH; no edit to the frozen old encoder."""
    if name not in CONFIGURATIONS or schema[-len(CONTEXT_SCHEMA):] != CONTEXT_SCHEMA:
        raise ValueError('unsupported comparison configuration/context schema')
    return [{**c, 'group': 'GRAPH'} if name == 'TREE_GRAPH_CONTEXT' and c['group'] == 'OBSERVED_CONTEXT' else dict(c)
            for c in schema]


def append_context(data, context):
    """Exact timestamp join; never drop rows based on missing extra features."""
    report = inspect_context_dataset(context, verify_shards=True)
    manifest = read_metadata(context/'manifest.json')[0]
    n, width = data['X'].shape
    if report['checkpoints'] != n:
        raise ValueError('parent/context row count differs')
    rows = sorted((r for r in manifest['files'] if r['path'].endswith('.context.npz')), key=lambda r: r['path'])
    expected = [(r['path'][:7], r['rows']) for r in data['manifest']['files'] if r.get('table') == 'features']
    if [(r['path'][:7], r['rows']) for r in rows] != expected:
        raise ValueError('context/parent partition inventory differs')
    X = np.empty((n, width+len(CONTEXT_SCHEMA)), dtype=np.float32)
    X[:, :width] = data['X']
    start = 0
    for rec in rows:
        path = _contained(context, context/rec['path'])
        end = start+rec['rows']
        with np.load(path, allow_pickle=False) as a:
            if not np.array_equal(a['time_utc_s'], data['times'][start:end]):
                raise ValueError('context timestamps differ from parent; no approximate join allowed')
            X[start:end, width:] = a['X_context']
        if file_hash(path) != rec['sha256']:
            raise ValueError('context changed while loading')
        start = end
    if start != n or np.isinf(X).any():
        raise ValueError('invalid appended context count/values')
    m = copy.deepcopy(data['manifest'])
    m['contract']['features'] += copy.deepcopy(CONTEXT_SCHEMA)
    # Only this in-memory feature matrix/schema changes. Target arrays, role
    # arrays, chronological sampling and the immutable parent remain identical.
    return {**data, 'X': X, 'manifest': m}


def code_hashes():
    names = ('context_research.py', 'context_dataset.py', 'observed_context.py',
             'forecast_recency.py', 'forecast_dataset.py', 'forecast_features.py')
    return {**original.code_hashes(), **{n: file_hash(Path(__file__).with_name(n)) for n in names}}


def lock_comparison(workspace, dataset, context, previous, research_id):
    validate_id(research_id)
    dataset = _contained(workspace/DATA_ROOT, workspace/dataset)
    context = _contained(workspace/CONTEXT_ROOT, workspace/context)
    previous = _contained(workspace/original.OUTPUT, workspace/previous)
    original.inspect_forecast_dataset(dataset)
    inspect_context_dataset(context)
    old = original.inspect_research(previous)
    old_request = read_metadata(previous/'request.json')[0]
    sidecar = read_metadata(context/'manifest.json')[0]
    digest = file_hash(dataset/'manifest.json')
    if sidecar['binding']['parent'] != {'path': (dataset/'manifest.json').relative_to(workspace).as_posix(), 'sha256': digest}:
        raise ValueError('context belongs to a different parent dataset')
    if old_request['dataset_manifest_sha256'] != digest or old_request['dataset'] != dataset.relative_to(workspace).as_posix():
        raise ValueError('original comparison used a different dataset')
    versions = {'numpy': np.__version__, 'sklearn': sklearn.__version__}
    if old_request['code_sha256'] != original.code_hashes() or old_request['versions'] != versions:
        raise ValueError('original implementation/dependency versions changed')
    if old['nominee'] is not None:
        raise ValueError('expected the closed unsupported original experiment')
    request = dict(specification=SPEC, research_id=research_id,
                   dataset=dataset.relative_to(workspace).as_posix(), dataset_manifest_sha256=digest,
                   context=context.relative_to(workspace).as_posix(), context_manifest_sha256=file_hash(context/'manifest.json'),
                   previous=previous.relative_to(workspace).as_posix(), previous_manifest_sha256=file_hash(previous/'manifest.json'),
                   versions=versions, code_sha256=code_hashes())
    request['request_sha256'] = content_hash(request)
    parent = _contained(workspace/'data/research', workspace/OUTPUT)
    parent.mkdir(parents=True, exist_ok=True)
    root = parent/research_id
    if root.exists():
        if read_metadata(root/'request.json')[0] != request:
            raise ValueError('frozen C3 request differs; never overwrite or retune this ID')
    else:
        with TemporaryDirectory(prefix='.partial-lock-', dir=parent) as name:
            temp = Path(name)
            _write_json(temp/'request.json', request)
            temp.rename(root)
    return root, dataset, context, previous, request


def paired_delta(with_context, without_context):
    assert_paired(with_context, without_context)
    a, b = [score(x['y'], x['q'], x['p']) for x in (with_context, without_context)]
    diff = np.abs(with_context['y'][:, 0]-without_context['q'][:, 0, 1])-np.abs(with_context['y'][:, 0]-with_context['q'][:, 0, 1])
    # A perfect comparator or absent direction classes do not have a meaningful
    # percentage gain. Preserve missingness rather than inventing zero skill.
    def gain(x, y):
        return 1-x/y if x is not None and y is not None and y > 0 else None
    def points(x, y):
        return 100*(x-y) if x is not None and y is not None else None
    return dict(endpoint_mae_improvement_fraction=gain(a['mae'][0], b['mae'][0]),
                brier_improvement_fraction=gain(a['brier'], b['brier']),
                accuracy_change_percentage_points=points(a['accuracy'], b['accuracy']),
                balanced_accuracy_change_percentage_points=points(a['balanced_accuracy'], b['balanced_accuracy']),
                mean_pinball_improvement_fraction=gain(a['mean_pinball'], b['mean_pinball']),
                weekly_endpoint_error_improvement=weekly_difference_ci(with_context['time'], diff))


def summarize_comparison(root, previous, state):
    report = dict(status='COMPARISON_COMPLETE', source='P1_PAIRED_OBSERVED_CONTEXT_FORECASTS',
                  scores={}, fold_scores={}, conditions_by_fold={}, decisions={}, context_vs_control={},
                  control_reproduction={}, fit_accounting=state, sealed_final_test_evaluated=False,
                  development_target_payloads_opened=True, **{**FLAGS, 'ml_training_performed': True})
    for h in HORIZONS:
        arrays = {name: original.load_predictions(root, name, h) for name in BASELINES+CONFIGURATIONS}
        control = arrays['TREE_GRAPH']
        for a in arrays.values():
            assert_paired(a, control)
        old = original.load_predictions(previous, 'TREE_GRAPH', h)
        assert_paired(control, old)
        tolerance = SPEC['control_reproduction_atol_rtol']
        if any(not np.allclose(control[k], old[k], atol=tolerance, rtol=tolerance) for k in ('q', 'p')):
            raise ValueError('control failed to reproduce original forecasts; no performance conclusion')
        report['control_reproduction'][str(h)] = {k+'_max_abs_difference': float(np.max(np.abs(control[k]-old[k]))) for k in ('q', 'p')}
        report['scores'][str(h)] = {name: score(a['y'], a['q'], a['p']) for name, a in arrays.items()}
        report['context_vs_control'][str(h)] = paired_delta(arrays['TREE_GRAPH_CONTEXT'], control)
        report['fold_scores'][str(h)], report['conditions_by_fold'][str(h)] = {}, {}
        for fi in SPEC['fold_ids']:
            cells = {n: original.read_cell(root/'cells'/f'f{fi:02}-h{h}-{n}') for n in BASELINES+CONFIGURATIONS}
            report['fold_scores'][str(h)][str(fi)] = {n: m['overall'] for n, m in cells.items()}
            report['conditions_by_fold'][str(h)][str(fi)] = {n: cells[n]['conditions'] for n in (*CONFIGURATIONS, 'ZERO', 'FAIR', 'CAL_PRIOR')}
    primary = report['scores']['60']
    baseline_scores = {n: primary[n] for n in BASELINES}
    best = min(BASELINES, key=lambda n: primary[n]['mae'][0])
    report['endpoint_comparison_baseline'] = best
    reference = original.load_predictions(root, best, 60)
    for name in CONFIGURATIONS:
        a = original.load_predictions(root, name, 60)
        diff = np.abs(a['y'][:, 0]-reference['q'][:, 0, 1])-np.abs(a['y'][:, 0]-a['q'][:, 0, 1])
        ci = weekly_difference_ci(a['time'], diff)
        folds = [{'candidate': f[name], 'baselines': {b: f[b] for b in BASELINES}} for f in report['fold_scores']['60'].values()]
        report['decisions'][name] = {**development_gate(primary[name], baseline_scores, folds, ci), 'weekly_endpoint_error_improvement': ci}
    supported = report['decisions']['TREE_GRAPH_CONTEXT']['supported_for_separate_final_test_planning']
    report['nominee'] = 'TREE_GRAPH_CONTEXT' if supported else None
    report['conclusion'] = 'DEVELOPMENT_SUPPORT_REQUIRES_UNTOUCHED_FINAL_TEST' if supported else 'CONTEXT_HYPOTHESIS_CLOSED_NO_SUPPORTED_MODEL'
    report['next_action'] = 'PHASE_3_1_FINAL_TEST_PROVENANCE_ONLY' if supported else 'STOP_CONTEXT_HYPOTHESIS_NO_AUTOMATIC_RETRAINING_OR_FINAL_TEST'
    report['limitations'] = [
        'three previously inspected validation months, not untouched final test or independent confirmation',
        'maximum 20,000 chronological FIT rows per cell, not all source history',
        'UP probability conditional on nonflat endpoint, not trade-win probability',
        'uncertainty bands are marginal residual calibration, not a joint path distribution',
        'week-block intervals are descriptive, not adjustment for all prior research searches',
        'context crosses unknown gaps with explicit metadata; no scheduled-closure or live-arrival parity claim',
        'no P&L, execution costs, orders, live forecasts, extra search or automatic revision']
    return report


def run_comparison(*, workspace, dataset, context, previous, research_id, progress=print):
    workspace = Path(workspace).resolve()
    root, dataset, context, previous, request = lock_comparison(workspace, Path(dataset), Path(context), Path(previous), research_id)
    if (root/'manifest.json').exists():
        return inspect_comparison(root)
    if shutil.disk_usage(workspace).free < 2*1024**3:
        raise OSError('need 2 GiB free before fitting')
    lock = root/'running.lock'
    with lock.open('x') as handle:
        handle.write(datetime.now(UTC).isoformat())
    start = time.monotonic()
    try:
        state = read_metadata(root/'state.json')[0] if (root/'state.json').exists() else {'fit_attempts': 0, 'completed_fits': 0, 'elapsed_seconds': 0.0}
        elapsed = state['elapsed_seconds']
        cells = root/'cells'
        cells.mkdir(exist_ok=True)

        def checkpoint(status):
            state.update(status=status, elapsed_seconds=elapsed+time.monotonic()-start)
            original.atomic_json(root/'state.json', state)

        def budget():
            if elapsed+time.monotonic()-start >= SPEC['max_elapsed_seconds']:
                raise TimeoutError('C3 compute budget exhausted; incomplete, not rejection')

        def fit_call(estimator, X, y):
            budget()
            state['fit_attempts'] += 1
            checkpoint('FITTING')
            fit_checked(estimator, X, y)
            state['completed_fits'] += 1
            checkpoint('FITTING')

        checkpoint('LOADING_BOUND_DEVELOPMENT_DATA')
        budget()
        data = append_context(original.load_data(dataset), context)
        with threadpool_limits(limits=SPEC['threads']):
            for fi in SPEC['fold_ids']:
                for h in HORIZONS:
                    budget()
                    parts, available, schema, momentum, efficiency, scale_rule = original.cell_inputs(data, fi, h)
                    fit, cal, val = parts
                    base = recent_baselines(fit, cal, val, momentum)
                    # Both configurations receive precisely these same arrays;
                    # only the frozen encoder allowlist exposes extra columns.
                    for name in BASELINES+CONFIGURATIONS:
                        budget()
                        cell = f'f{fi:02}-h{h}-{name}'
                        if (cells/cell).exists():
                            verify_cell(cells/cell, request['request_sha256'])
                            progress(f'verified existing {cell}')
                            continue
                        progress(f'fitting {cell} FIT={len(fit["y"])} CAL={len(cal["y"])} VAL={len(val["y"])}')
                        before, model, used_schema = state['completed_fits'], None, schema
                        if name in base:
                            q, p = base[name]
                        else:
                            used_schema = configuration_schema(schema, name)
                            model = fit_model('TREE', 'GRAPH', used_schema, fit['X'], fit['y'], fit['scale'], cal['X'], cal['y'], cal['scale'], fit_call)
                            q, p = model.predict(val['X'], val['scale'])
                        meta = dict(configuration=name, fold_id=fi, horizon=h, available_rows=available,
                                    fit_rows_used=len(fit['y']), calibration_rows=len(cal['y']), validation_rows=len(val['y']),
                                    first_fit_utc_s=int(fit['time'][0]), last_fit_utc_s=int(fit['time'][-1]), scale_rule=scale_rule,
                                    completed_fits=state['completed_fits']-before, encoded_columns=len(model.encoder.rules) if model else 0,
                                    additional_context_columns=34 if name == 'TREE_GRAPH_CONTEXT' else 0)
                        original.save_cell(cells, cell, request['request_sha256'], val['y'], q, p, val['time'], val['scale'], efficiency, fit['scale'], meta,
                                           model={'model': model, 'scale_rule': scale_rule, 'schema': used_schema} if model else None, fit_times=fit['time'])
                        checkpoint('CELL_COMPLETE')
                    del parts, fit, cal, val
        for key, path in (('dataset', dataset), ('context', context), ('previous', previous)):
            if file_hash(path/'manifest.json') != request[key+'_manifest_sha256']:
                raise ValueError('bound evidence changed during C3 run')
        if code_hashes() != request['code_sha256']:
            raise ValueError('code changed during C3 run')
        report = summarize_comparison(root, previous, state.copy())
        checkpoint('COMPARISON_COMPLETE')
        report['fit_accounting'] = state.copy()
        original.atomic_json(root/'report.json', report)
        original.atomic_json(root/'manifest.json', dict(request_sha256=request['request_sha256'],
                             request_file_sha256=file_hash(root/'request.json'), report_sha256=file_hash(root/'report.json')))
        return report
    except BaseException:
        if 'checkpoint' in locals():
            checkpoint('INCOMPLETE_NO_SELECTION')
        raise
    finally:
        lock.unlink()


def inspect_comparison(root):
    """Verify saved comparison, never unpickle models or reopen source data."""
    root = Path(root)
    request = read_metadata(root/'request.json')[0]
    manifest = read_metadata(root/'manifest.json')[0]
    if request['specification'] != SPEC or request['request_sha256'] != content_hash({k: v for k, v in request.items() if k != 'request_sha256'}):
        raise ValueError('frozen C3 specification mismatch')
    if manifest['request_sha256'] != request['request_sha256'] or manifest['request_file_sha256'] != file_hash(root/'request.json') or manifest['report_sha256'] != file_hash(root/'report.json'):
        raise ValueError('C3 artifact hash mismatch')
    report = read_metadata(root/'report.json')[0]
    if report['status'] != 'COMPARISON_COMPLETE' or report['sealed_final_test_evaluated'] is not False or report['ml_training_performed'] is not True or any(report.get(k) is not v for k, v in FLAGS.items() if k != 'ml_training_performed'):
        raise ValueError('unsafe/incomplete C3 report')
    for fi in SPEC['fold_ids']:
        for h in HORIZONS:
            for name in BASELINES+CONFIGURATIONS:
                verify_cell(root/'cells'/f'f{fi:02}-h{h}-{name}', request['request_sha256'])
    return report
