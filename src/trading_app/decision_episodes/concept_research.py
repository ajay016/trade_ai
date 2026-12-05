"""One bounded feature-family ablation on previously inspected DEVELOPMENT.

No dependency on MT5, Telegram or execution code. Existing frozen experiments
are inputs for provenance, never modified. An interrupted ID is not overwritten.
"""

import copy
import shutil
import time
from contextlib import closing
from pathlib import Path

import numpy as np
import sklearn
from threadpoolctl import threadpool_limits

from trading_app.decision_episodes import forecast_research as original
from trading_app.decision_episodes.artifacts import _contained, read_metadata
from trading_app.decision_episodes.chart_dataset import file_hash
from trading_app.decision_episodes.chart_features import utc
from trading_app.decision_episodes.concept_features import ConceptStream, FIELDS, SCHEMA
from trading_app.decision_episodes.concept_artifacts import save_cell
from trading_app.decision_episodes.context_dataset import bind_inputs
from trading_app.decision_episodes.context_research import paired_delta
from trading_app.decision_episodes.forecast_dataset import FLAGS, HORIZONS, checked_rows
from trading_app.decision_episodes.forecast_metrics import development_gate, score, weekly_difference_ci
from trading_app.decision_episodes.forecast_models import fit_checked, fit_model
from trading_app.decision_episodes.forecast_recency import assert_paired, recent_baselines, verify_cell
from trading_app.decision_episodes.protocol import content_hash, validate_id

OUTPUT = Path('data/research/xauusd/concept_forecasts')
FAMILIES = ('SWEEP', 'ZONES', 'INDICATORS', 'CANDLES')
CONFIGURATIONS = ('GRAPH', 'GRAPH_METADATA', *FAMILIES, 'ALL')
BASELINES = ('EMPIRICAL', 'ZERO', 'MOMENTUM', 'FAIR', 'CAL_PRIOR')
SPEC = {**copy.deepcopy(original.SPEC), 'version': 'chart_concept_ablation_v1',
        'configurations': list(CONFIGURATIONS), 'baselines': list(BASELINES), 'columns': SCHEMA,
        'comparison_control': 'GRAPH_METADATA; common gap metadata in all augmented models',
        'nominal_estimator_fits': 315, 'nominal_cells': 108,
        'incremental_gate': '>=1% endpoint MAE improvement vs metadata control and positive weekly lower95; PLUS original combined gates',
        'revisions': 'No tuning, threshold search or automatic repeat; all family comparisons descriptive development evidence',
        'zone_policy': 'Latest per side/kind only; expire after 20 observed candles; clear on missing interval',
        'sweep_policy': 'Strict breach and close back inside prior20 extremes; near-extreme bar count within .1 prior ATR20',
        'ob_policy': 'Body >=prior ATR20 AND close beyond prior5 range; last opposing candle in those5; full wick zone',
        'fvg_policy': 'Nonoverlap first/third wick in 3 consecutive candles; expires at far-edge wick fill',
        'indicators': 'Observed-candle MACD12/26/9; Wilder DMI/ADX14; fast stochastic14/3',
        'volume': 'Tick activity proxy ONLY, not exchange volume, CVD, footprint or actual VWAP',
        'final_test': 'UNOPENED; three reused validation months are NOT independent confirmation'}


def code_hashes():
    names = ('concept_features.py', 'concept_research.py', 'concept_artifacts.py', 'context_dataset.py', 'forecast_recency.py',
             'forecast_dataset.py', 'forecast_features.py', 'context_research.py')
    return {**original.code_hashes(), **{n: file_hash(Path(__file__).with_name(n)) for n in names}}


def configuration_schema(schema, name):
    if name not in CONFIGURATIONS or schema[-len(SCHEMA):] != SCHEMA:
        raise ValueError('unsupported concept configuration/schema')
    selected = set() if name == 'GRAPH' else {'METADATA'}
    selected |= set(FAMILIES) if name == 'ALL' else ({name} if name in FAMILIES else set())
    return [{**c, 'group': 'GRAPH'} if c['name'].startswith('CONCEPT.') and c['group'] in selected else dict(c) for c in schema]


def assemble(root, parent, chart_file, chart, records, budget, progress):
    """Build only feature sidecars; match every timestamp, never join approximately."""
    stream, matrices, all_times, files = ConceptStream(), [], [], []
    folder = root/'features'
    folder.mkdir()
    with closing(checked_rows(chart_file.parent, chart, '.features.jsonl.gz')) as rows:
        for rec in records:
            budget()
            path = _contained(parent, parent/rec['path'])
            if file_hash(path) != rec['sha256']:
                raise ValueError('parent feature hash mismatch')
            with np.load(path, allow_pickle=False) as a:
                times = a['time_utc_s']
            matrix = np.full((len(times), len(SCHEMA)), np.nan, dtype=np.float32)
            for i, stamp in enumerate(times):
                if i % 1000 == 0:
                    budget()
                row = next(rows, None)
                if row is None or utc(row['checkpoint_utc']).timestamp() != stamp:
                    raise ValueError('concept/parent timestamp mismatch')
                matrix[i] = stream.push(row)
            if np.isinf(matrix).any() or file_hash(path) != rec['sha256']:
                raise ValueError('invalid concepts or parent changed')
            out = folder/(rec['path'][:7]+'.concepts.npz')
            np.savez_compressed(out, X=matrix, time_utc_s=times)
            files.append(dict(path=out.relative_to(root).as_posix(), sha256=file_hash(out), rows=len(times)))
            matrices.append(matrix)
            all_times.append(times)
            progress(f'concepts month={rec["path"][:7]} rows={len(times)} columns={len(SCHEMA)}')
        if next(rows, None) is not None:
            raise ValueError('extra concept source rows')
    X, times = np.concatenate(matrices), np.concatenate(all_times)
    original.atomic_json(root/'feature_manifest.json', dict(files=files, schema=SCHEMA, rows=len(times),
                         available=np.isfinite(X).sum(axis=0).tolist(), target_payloads_opened=False))
    return X, times


def summarize(root, state):
    report = dict(status='COMPARISON_COMPLETE', scores={}, fold_scores={}, conditions_by_fold={},
                  incremental={}, decisions={}, fit_accounting=state, development_target_payloads_opened=True,
                  sealed_final_test_evaluated=False, **{**FLAGS, 'ml_training_performed': True})
    for h in HORIZONS:
        arrays = {n: original.load_predictions(root, n, h) for n in (*BASELINES, *CONFIGURATIONS)}
        for a in arrays.values():
            assert_paired(a, arrays['GRAPH_METADATA'])
        report['scores'][str(h)] = {n: score(a['y'], a['q'], a['p']) for n, a in arrays.items()}
        report['incremental'][str(h)] = {n: paired_delta(arrays[n], arrays['GRAPH_METADATA']) for n in (*FAMILIES, 'ALL')}
        report['fold_scores'][str(h)], report['conditions_by_fold'][str(h)] = {}, {}
        for fi in SPEC['fold_ids']:
            cells = {n: original.read_cell(root/'cells'/f'f{fi:02}-h{h}-{n}') for n in (*BASELINES, *CONFIGURATIONS)}
            report['fold_scores'][str(h)][str(fi)] = {n: c['overall'] for n, c in cells.items()}
            report['conditions_by_fold'][str(h)][str(fi)] = {n: c['conditions'] for n, c in cells.items()}
    scores = report['scores']['60']
    refs = {n: scores[n] for n in BASELINES}
    best = min(BASELINES, key=lambda n: scores[n]['mae'][0])
    reference = original.load_predictions(root, best, 60)
    for name in CONFIGURATIONS:
        a = original.load_predictions(root, name, 60)
        diff = np.abs(a['y'][:, 0]-reference['q'][:, 0, 1])-np.abs(a['y'][:, 0]-a['q'][:, 0, 1])
        ci = weekly_difference_ci(a['time'], diff)
        folds = [{'candidate': f[name], 'baselines': {b: f[b] for b in BASELINES}} for f in report['fold_scores']['60'].values()]
        if any(v is None or v <= 0 for b in refs.values() for v in (b['mae'][0], b['mean_pinball'], b['brier'])):
            gate = dict(supported_for_separate_final_test_planning=False, checks={'defined_relative_reference_error': False})
        else:
            gate = development_gate(scores[name], refs, folds, ci)
        report['decisions'][name] = {**gate, 'weekly_endpoint_error_improvement': ci}
    report['screen_candidates'] = []
    for name in (*FAMILIES, 'ALL'):
        delta = report['incremental']['60'][name]
        gain = delta['endpoint_mae_improvement_fraction']
        ci = delta['weekly_endpoint_error_improvement']
        incremental = gain is not None and gain >= .01 and ci['weeks'] >= 12 and ci['lower95'] > 0
        report['decisions'][name]['incremental_support_vs_metadata_control'] = incremental
        if incremental and report['decisions'][name]['supported_for_separate_final_test_planning']:
            report['screen_candidates'].append(name)
    # Even a passed screen requires a separately frozen confirmation plan.
    report['conclusion'] = ('DEVELOPMENT_CANDIDATE_REQUIRES_INDEPENDENT_CONFIRMATION' if report['screen_candidates']
                            else 'NO_SUPPORTED_FEATURE_FAMILY_STOP_THIS_SCREEN')
    report['limitations'] = [
        'Previously inspected DEVELOPMENT only; many historical experiments and multiple families; not independent confirmation.',
        'Near-extreme bars are not independent touches or known stop orders; OB/FVG are operational price proxies.',
        'Observed candles retain recursive indicators across gaps; no synthetic candles; zones clear at gaps.',
        'Tick activity is not centralized traded volume; no institutional-intent or stop-hunt identification.',
        'No execution-cost/P&L test, no live forecasting, no models sending orders; no reserved outcomes opened.',
        'This tests four fixed feature families with one tree configuration, not every definition or trading concept.']
    return report


def run(*, workspace, dataset, audit, research_id, progress=print):
    workspace = Path(workspace).resolve()
    validate_id(research_id)
    parent, manifest, chart_file, chart, evidence, binding, records = bind_inputs(workspace, Path(dataset), Path(audit))
    root = _contained(workspace/OUTPUT, workspace/OUTPUT/research_id)
    request = dict(research_id=research_id, specification=SPEC, binding=binding, code_sha256=code_hashes(),
                   versions={'numpy': np.__version__, 'sklearn': sklearn.__version__})
    request['request_sha256'] = content_hash(request)
    if root.exists():
        if read_metadata(root/'request.json')[0] != request:
            raise ValueError('existing ID has different frozen inputs/code; no overwrite')
        return inspect(root)
    if shutil.disk_usage(workspace).free < 2*1024**3:
        raise OSError('need 2 GiB free before this offline experiment')
    root.mkdir(parents=True)
    original.atomic_json(root/'request.json', request)
    started = time.monotonic()
    state = dict(fit_attempts=0, completed_fits=0, status='ASSEMBLING_FEATURES')

    def checkpoint(status):
        state.update(status=status, elapsed_seconds=time.monotonic()-started)
        original.atomic_json(root/'state.json', state)

    def budget():
        if time.monotonic()-started >= SPEC['max_elapsed_seconds']:
            raise TimeoutError('concept experiment time budget exhausted; incomplete, not rejection')

    def fit_call(estimator, X, y):
        budget()
        state['fit_attempts'] += 1
        checkpoint('FITTING')
        fit_checked(estimator, X, y)
        state['completed_fits'] += 1

    try:
        checkpoint('ASSEMBLING_FEATURES')
        concepts, times = assemble(root, parent, chart_file, chart, records, budget, progress)
        budget()
        data = original.load_data(parent)
        if len(times) != evidence['checkpoints'] or not np.array_equal(times, data['times']):
            raise ValueError('concept matrix alignment failed')
        data['X'] = np.concatenate((data['X'], concepts), axis=1)
        del concepts
        data['manifest'] = copy.deepcopy(data['manifest'])
        data['manifest']['contract']['features'] += copy.deepcopy(SCHEMA)
        cells = root/'cells'
        cells.mkdir()
        with threadpool_limits(limits=SPEC['threads']):
            for fi in SPEC['fold_ids']:
                for h in HORIZONS:
                    parts, available, schema, momentum, efficiency, scale_rule = original.cell_inputs(data, fi, h)
                    fit, cal, val = parts
                    bases = recent_baselines(fit, cal, val, momentum)
                    for name in (*BASELINES, *CONFIGURATIONS):
                        budget()
                        cell = f'f{fi:02}-h{h}-{name}'
                        progress(f'fitting {cell} FIT={len(fit["y"])} CAL={len(cal["y"])} VAL={len(val["y"])}')
                        before, model = state['completed_fits'], None
                        used_schema = schema
                        if name in bases:
                            q, p = bases[name]
                        else:
                            used_schema = configuration_schema(schema, name)
                            model = fit_model('TREE', 'GRAPH', used_schema, fit['X'], fit['y'], fit['scale'],
                                              cal['X'], cal['y'], cal['scale'], fit_call)
                            q, p = model.predict(val['X'], val['scale'])
                        meta = dict(configuration=name, fold_id=fi, horizon=h, available_rows=available,
                                    fit_rows_used=len(fit['y']), calibration_rows=len(cal['y']), validation_rows=len(val['y']),
                                    completed_fits=state['completed_fits']-before, scale_rule=scale_rule)
                        save_cell(cells, cell, request['request_sha256'], val['y'], q, p, val['time'], val['scale'], efficiency,
                                           fit['scale'], meta, model={'model': model, 'schema': used_schema, 'scale_rule': scale_rule} if model else None,
                                           fit_times=fit['time'])
                        checkpoint('CELL_COMPLETE')
        for b in binding.values():
            if file_hash(workspace/b['path']) != b['sha256']:
                raise ValueError('bound input changed during run')
        if code_hashes() != request['code_sha256']:
            raise ValueError('experiment code changed during run')
        budget()
        report = summarize(root, state)
        checkpoint('COMPARISON_COMPLETE')
        original.atomic_json(root/'report.json', report)
        original.atomic_json(root/'manifest.json', dict(request_sha256=file_hash(root/'request.json'),
                             feature_manifest_sha256=file_hash(root/'feature_manifest.json'), report_sha256=file_hash(root/'report.json')))
        return report
    except BaseException:
        checkpoint('INCOMPLETE_NO_SELECTION')
        raise


def inspect(root):
    """Check artifact integrity without loading pickle models or source outcomes."""
    root = Path(root)
    if not (root/'manifest.json').exists():
        raise ValueError('incomplete experiment; inspect state.json, do not overwrite/restart this ID')
    m = read_metadata(root/'manifest.json')[0]
    for key, filename in (('request_sha256', 'request.json'), ('feature_manifest_sha256', 'feature_manifest.json'), ('report_sha256', 'report.json')):
        if m[key] != file_hash(root/filename):
            raise ValueError('concept artifact hash mismatch')
    request = read_metadata(root/'request.json')[0]
    if request['specification'] != SPEC or request['request_sha256'] != content_hash({k: v for k, v in request.items() if k != 'request_sha256'}):
        raise ValueError('concept frozen specification mismatch')
    features = read_metadata(root/'feature_manifest.json')[0]
    for record in features['files']:
        if file_hash(_contained(root, root/record['path'])) != record['sha256']:
            raise ValueError('concept feature shard hash mismatch')
    for fi in SPEC['fold_ids']:
        for h in HORIZONS:
            for name in (*BASELINES, *CONFIGURATIONS):
                verify_cell(root/'cells'/f'f{fi:02}-h{h}-{name}', request['request_sha256'])
    report = read_metadata(root/'report.json')[0]
    if report['status'] != 'COMPARISON_COMPLETE' or report.get('sealed_final_test_evaluated') is not False or any(report.get(k) is not v for k, v in FLAGS.items() if k != 'ml_training_performed'):
        raise ValueError('unsafe/incomplete concept report')
    return report
