"""S2 fixed, matched chronological forecast experiment. Never connects to MT5/P2."""

import importlib.metadata
import shutil
import time
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from threadpoolctl import threadpool_limits

from trading_app.decision_episodes import forecast_research as original
from trading_app.decision_episodes.artifacts import _contained, read_metadata
from trading_app.decision_episodes.chart_dataset import file_hash, _write_json
from trading_app.decision_episodes.context_dataset import OUTPUT as CONTEXT_ROOT, inspect_context_dataset
from trading_app.decision_episodes.context_research import append_context, configuration_schema
from trading_app.decision_episodes.forecast_dataset import FLAGS, HORIZONS, OUTPUT as DATA_ROOT
from trading_app.decision_episodes.forecast_metrics import score, development_gate, weekly_difference_ci
from trading_app.decision_episodes.forecast_models import fit_checked, fit_model
from trading_app.decision_episodes.forecast_recency import recent_baselines, verify_cell, assert_paired
from trading_app.decision_episodes.protocol import content_hash, validate_id
from trading_app.decision_episodes.sequence_dataset import OUTPUT as SEQUENCE_ROOT, inspect_sequence_dataset, load_sequence_dataset
from trading_app.decision_episodes.sequence_models import (
    Calibration, LinearSequence, flatten_windows, predict_tcn, runtime_smoke, torch_runtime, train_tcn,
)
from trading_app.decision_episodes.sequence_windows import EXPERIMENT

OUTPUT = Path('data/research/xauusd/sequence_forecasts')
MODELS = ['LINEAR_SEQUENCE', 'TCN_SEQUENCE']
REFERENCES = ['ZERO', 'EMPIRICAL', 'MOMENTUM', 'FAIR', 'CAL_PRIOR', 'MATCHED_TREE_GRAPH_CONTEXT']
ALL = REFERENCES+MODELS


def code_hashes():
    names = ['sequence_models.py', 'sequence_research.py', 'sequence_windows.py', 'sequence_dataset.py',
             'context_research.py', 'context_dataset.py', 'forecast_recency.py', 'forecast_dataset.py']
    return {**original.code_hashes(), **{n: file_hash(Path(__file__).with_name(n)) for n in names}}


def lock_experiment(workspace, dataset, context, sequences, research_id):
    validate_id(research_id)
    paths = {k: _contained(workspace/r, workspace/p) for k, r, p in
             [('dataset', DATA_ROOT, dataset), ('context', CONTEXT_ROOT, context), ('sequences', SEQUENCE_ROOT, sequences)]}
    original.inspect_forecast_dataset(paths['dataset'])
    inspect_context_dataset(paths['context'])
    inspect_sequence_dataset(paths['sequences'])
    parent = dict(path=(paths['dataset']/'manifest.json').relative_to(workspace).as_posix(),
                  sha256=file_hash(paths['dataset']/'manifest.json'))
    for key in ('context', 'sequences'):
        m = read_metadata(paths[key]/'manifest.json')[0]
        if m['binding']['parent'] != parent:
            raise ValueError('sequence/context belongs to different parent')
    request = dict(specification=EXPERIMENT, research_id=research_id, code_sha256=code_hashes(),
        versions={n: importlib.metadata.version(n) for n in ('numpy', 'scikit-learn', 'torch')},
        sources={k: dict(path=p.relative_to(workspace).as_posix(), sha256=file_hash(p/'manifest.json')) for k, p in paths.items()},
        decision_rule='Linear vs all references; TCN vs all references PLUS linear under unchanged numerical gates',
        retry='Completed artifact inspect-only; incomplete run never restarts under same ID or resets budget')
    request['request_sha256'] = content_hash(request)
    root = _contained(workspace/OUTPUT, workspace/OUTPUT/research_id)
    if root.exists():
        if read_metadata(root/'request.json')[0] != request:
            raise ValueError('frozen experiment differs; no overwrite')
        if not (root/'manifest.json').exists():
            raise ValueError('incomplete run preserved; inspect state, do not reset its compute budget')
    else:
        root.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(prefix='.partial-lock-', dir=root.parent) as name:
            temp = Path(name)
            _write_json(temp/'request.json', request)
            temp.rename(root)
    return root, paths, request


def fold_inputs(data, sequence, fold_id):
    fi = next(i for i, f in enumerate(data['manifest']['folds']) if f['fold_id'] == fold_id)
    roles = data['roles'][:, fi]
    ids = [np.flatnonzero((roles == r) & data['valid'].any(axis=1)) for r in (1, 2, 3)]
    if len(ids[0]) > EXPERIMENT['max_fit_rows_per_fold']:
        ids[0] = ids[0][np.linspace(0, len(ids[0])-1, EXPERIMENT['max_fit_rows_per_fold'], dtype=int)]
    for h in range(3):
        for rows, minimum in zip(ids, (1000, 200, 200)):
            if data['valid'][rows, h].sum() < minimum:
                raise ValueError('insufficient fold/horizon examples')
    if not (ids[0][-1] < ids[1][0] <= ids[1][-1] < ids[2][0]):
        raise ValueError('nonchronological split')
    # One FIT-only scale rule is shared by all horizons and model families.
    atr = sequence['past_atr20']
    known = atr[ids[0]]
    known = known[np.isfinite(known) & (known > 0)]
    if not len(known):
        raise ValueError('missing FIT volatility')
    median, floor = float(np.median(known)), max(.01, float(np.quantile(known, .05)))
    scale = np.maximum(np.where(np.isfinite(atr) & (atr > 0), atr, median), floor)
    return ids, scale, dict(median=median, floor=floor)


def checked_gate(candidate, references, folds, ci):
    # Relative improvements are undefined against zero error (and direction
    # scores do not exist in all-flat data). Do not invent percentage gains.
    metrics = [(b['mae'][0], b['mean_pinball'], b['brier']) for b in references.values()]
    if any(v is None or not np.isfinite(v) or v <= 0 for values in metrics for v in values):
        return dict(supported_for_separate_final_test_planning=False,
                    checks={'relative_reference_metrics_defined': False},
                    reason='zero/missing reference error; no relative skill claim')
    return development_gate(candidate, references, folds, ci)


def summarize(root, state):
    r = dict(status='COMPARISON_COMPLETE', scores={}, fold_scores={}, conditions_by_fold={}, decisions={},
             fit_accounting=state, development_target_payloads_opened=True,
             sealed_final_test_evaluated=False, **{**FLAGS, 'ml_training_performed': True})
    for h in HORIZONS:
        arrays = {n: original.load_predictions(root, n, h) for n in ALL}
        for a in arrays.values():
            assert_paired(a, arrays['ZERO'])
        r['scores'][str(h)] = {n: score(a['y'], a['q'], a['p']) for n, a in arrays.items()}
        r['fold_scores'][str(h)], r['conditions_by_fold'][str(h)] = {}, {}
        for fi in EXPERIMENT['fold_ids']:
            cells = {n: original.read_cell(root/'cells'/f'f{fi:02}-h{h}-{n}') for n in ALL}
            r['fold_scores'][str(h)][str(fi)] = {n: c['overall'] for n, c in cells.items()}
            r['conditions_by_fold'][str(h)][str(fi)] = {n: c['conditions'] for n, c in cells.items()}
    primary = r['scores']['60']
    for name in MODELS:
        refs = REFERENCES+(['LINEAR_SEQUENCE'] if name == 'TCN_SEQUENCE' else [])
        best = min(refs, key=lambda n: primary[n]['mae'][0])
        candidate, reference = [original.load_predictions(root, n, 60) for n in (name, best)]
        ci = weekly_difference_ci(candidate['time'], np.abs(candidate['y'][:, 0]-reference['q'][:, 0, 1])-
                                  np.abs(candidate['y'][:, 0]-candidate['q'][:, 0, 1]))
        folds = [dict(candidate=f[name], baselines={n: f[n] for n in refs}) for f in r['fold_scores']['60'].values()]
        r['decisions'][name] = {**checked_gate(primary[name], {n: primary[n] for n in refs}, folds, ci),
                                'weekly_endpoint_error_improvement': ci, 'endpoint_reference': best}
    passing = [n for n in MODELS if r['decisions'][n]['supported_for_separate_final_test_planning']]
    r['nominee'] = min(passing, key=lambda n: primary[n]['mae'][0]) if passing else None
    r['conclusion'] = 'DEVELOPMENT_SUPPORT_REQUIRES_UNTOUCHED_FINAL_TEST' if passing else 'SEQUENCE_HYPOTHESIS_CLOSED_NO_SUPPORTED_MODEL'
    r['next_action'] = 'PHASE_3_1_FINAL_PROVENANCE' if passing else 'CLOSE_S_NO_AUTOMATIC_REVISIONS'
    r['limitations'] = ['previously inspected development months, not final-test evidence',
        'overlapping checkpoints; week-block uncertainty not correction for repeated research searches',
        'UP probability conditional on nonflat endpoint; not a trade-win probability',
        'marginal residual bands, not joint future paths; maxima/minima timing not predicted',
        'no P&L, execution, live forecasts, P2 data or final outcomes']
    return r


def run_experiment(*, workspace, dataset, context, sequences, research_id, progress=print):
    workspace = Path(workspace).resolve()
    root, paths, request = lock_experiment(workspace, Path(dataset), Path(context), Path(sequences), research_id)
    if (root/'manifest.json').exists():
        return inspect_experiment(root)
    if shutil.disk_usage(workspace).free < 2*1024**3:
        raise OSError('need 2 GiB free before experiment')
    lock = root/'running.lock'
    with lock.open('x') as f:
        f.write('offline P1 experiment; never remove while owner process is running')
    start = time.monotonic()
    state = dict(estimator_fits=0, neural_runs_started=0, neural_runs_completed=0, epochs_completed=0,
                 development_target_payloads_opened=False, market_model_training_performed=False)
    def checkpoint(status):
        state.update(status=status, elapsed_seconds=time.monotonic()-start)
        original.atomic_json(root/'state.json', state)
    def budget():
        if time.monotonic()-start >= EXPERIMENT['max_training_elapsed_seconds']:
            raise TimeoutError('S2 budget exhausted; incomplete, not model rejection')
    def fit_call(model, X, y):
        budget()
        fit_checked(model, X, y)
        state['estimator_fits'] += 1
        checkpoint('FITTING')
        budget()
    try:
        checkpoint('RUNTIME_PREFLIGHT')
        smoke = runtime_smoke()
        original.atomic_json(root/'runtime_preflight.json', smoke)
        progress(f'CPU preflight projected_seconds={smoke["projected_total_seconds"]:.1f} feasible={smoke["budget_feasible"]}')
        if not smoke['budget_feasible']:
            raise TimeoutError('frozen nine-run experiment exceeds projected CPU budget; no real labels opened')
        checkpoint('LOADING_DEVELOPMENT')
        sequence = load_sequence_dataset(paths['sequences'])
        state['development_target_payloads_opened'] = True
        checkpoint('LOADING_DEVELOPMENT')
        data = append_context(original.load_data(paths['dataset']), paths['context'])
        if not np.array_equal(data['times'], sequence['time_utc_s']) or not np.array_equal(data['reference'], sequence['reference_bid']):
            raise ValueError('parent/sequence alignment mismatch')
        cells = root/'cells'
        cells.mkdir()
        neural = root/'neural'
        neural.mkdir()
        schema = configuration_schema(data['manifest']['contract']['features'], 'TREE_GRAPH_CONTEXT')
        names = [c['name'] for c in schema]
        with threadpool_limits(limits=EXPERIMENT['threads']):
            for fi in EXPERIMENT['fold_ids']:
                budget()
                ids, scales, scale_rule = fold_inputs(data, sequence, fi)
                np.savez_compressed(neural/f'f{fi:02}-indices.npz', fit=ids[0], cal=ids[1], val=ids[2])
                # A model never receives validation answers; seeds are fixed and
                # equally averaged before the separate CAL probability mapping.
                raw_cal, raw_val = [], []
                for seed in EXPERIMENT['tcn']['seeds']:
                    state['market_model_training_performed'] = True
                    state['neural_runs_started'] += 1
                    checkpoint('NEURAL_FIT')
                    def epoch_done(epoch, loss):
                        state['epochs_completed'] += 1
                        checkpoint('NEURAL_FIT')
                        progress(f'fold={fi} seed={seed} epoch={epoch}/20 FIT_loss={loss:.6f}')
                    model, losses = train_tcn(sequence, ids[0], scales, data['y'], data['valid'], seed,
                                             budget=budget, progress=epoch_done)
                    torch_runtime().save(model.state_dict(), neural/f'f{fi:02}-s{seed}.pt')
                    raw_cal.append(predict_tcn(model, sequence, ids[1], scales, budget))
                    raw_val.append(predict_tcn(model, sequence, ids[2], scales, budget))
                    _write_json(neural/f'f{fi:02}-s{seed}-losses.json', {'fit_loss_by_epoch': losses})
                    state['neural_runs_completed'] += 1
                    checkpoint('NEURAL_COMPLETE')
                    del model
                cal_raw, val_raw = np.mean(raw_cal, axis=0), np.mean(raw_val, axis=0)
                np.savez_compressed(neural/f'f{fi:02}-raw.npz', cal=cal_raw, val=val_raw)
                flat = [flatten_windows(sequence, x, scales) for x in ids]
                for hi, horizon in enumerate(HORIZONS):
                    masks = [data['valid'][x, hi] for x in ids]
                    rows = [x[mask] for x, mask in zip(ids, masks)]
                    parts = [dict(X=data['X'][x], y=data['y'][x, hi], scale=scales[x], time=data['times'][x]) for x in rows]
                    fit, cal, val = parts
                    ret = data['X'][rows[2], names.index('M1.return_5')]
                    momentum = np.where(np.isfinite(ret), ret/(1+ret)*data['reference'][rows[2]]*(horizon/5), 0)
                    efficiency = data['X'][rows[2], names.index('M5.efficiency_20')]
                    base = recent_baselines(fit, cal, val, momentum)
                    for name in ALL:
                        budget()
                        fitted = None
                        if name in base:
                            q, p = base[name]
                        elif name == 'MATCHED_TREE_GRAPH_CONTEXT':
                            fitted = fit_model('TREE', 'GRAPH', schema, fit['X'], fit['y'], fit['scale'], cal['X'], cal['y'], cal['scale'], fit_call)
                            q, p = fitted.predict(val['X'], val['scale'])
                        else:
                            if name == 'LINEAR_SEQUENCE':
                                fitted = LinearSequence().fit(flat[0][masks[0]], fit['y'], fit['scale'], fit_call)
                                cp, cprob = fitted.raw(flat[1][masks[1]])
                                vp, vprob = fitted.raw(flat[2][masks[2]])
                            else:
                                cp, cprob = cal_raw[masks[1], hi, :3], cal_raw[masks[1], hi, 3]
                                vp, vprob = val_raw[masks[2], hi, :3], val_raw[masks[2], hi, 3]
                            calibration = Calibration.fit(cp, cprob, cal['y'], cal['scale'], fit_call)
                            q, p = calibration.predict(vp, vprob, val['scale'])
                            fitted = dict(model=fitted, calibration=calibration, scale_rule=scale_rule)
                        meta = dict(configuration=name, fold_id=fi, horizon=horizon, fit_rows_used=len(rows[0]),
                                    calibration_rows=len(rows[1]), validation_rows=len(rows[2]), scale_rule=scale_rule,
                                    shared_fit_pool_rows=len(ids[0]))
                        original.save_cell(cells, f'f{fi:02}-h{horizon}-{name}', request['request_sha256'],
                                           val['y'], q, p, val['time'], val['scale'], efficiency, fit['scale'], meta,
                                           model=fitted, fit_times=fit['time'])
                    progress(f'completed fold={fi} horizon={horizon} matched comparison')
                del flat
        budget()
        if code_hashes() != request['code_sha256'] or any(file_hash(paths[k]/'manifest.json') != b['sha256'] for k, b in request['sources'].items()):
            raise ValueError('bound inputs/code changed during experiment')
        checkpoint('COMPARISON_COMPLETE')
        report = summarize(root, state.copy())
        original.atomic_json(root/'report.json', report)
        original.atomic_json(root/'manifest.json', dict(request_sha256=request['request_sha256'],
            request_file_sha256=file_hash(root/'request.json'), report_sha256=file_hash(root/'report.json'),
            neural_files={p.name: file_hash(p) for p in neural.iterdir()}, preflight_sha256=file_hash(root/'runtime_preflight.json')))
        return inspect_experiment(root)
    except BaseException as exc:
        state['failure'] = str(exc)
        checkpoint('INCOMPLETE_NO_SELECTION')
        raise
    finally:
        lock.unlink()


def inspect_experiment(root):
    """Read hashes/metrics only; never unpickle weights or open source labels."""
    root = Path(root)
    req = read_metadata(root/'request.json')[0]
    m = read_metadata(root/'manifest.json')[0]
    if req['specification'] != EXPERIMENT or req['request_sha256'] != content_hash({k: v for k, v in req.items() if k != 'request_sha256'}):
        raise ValueError('frozen sequence experiment mismatch')
    if m['request_sha256'] != req['request_sha256'] or m['request_file_sha256'] != file_hash(root/'request.json') or m['report_sha256'] != file_hash(root/'report.json') or m['preflight_sha256'] != file_hash(root/'runtime_preflight.json'):
        raise ValueError('sequence research hash mismatch')
    for name, digest in m['neural_files'].items():
        if Path(name).name != name or file_hash(_contained(root/'neural', root/'neural'/name)) != digest:
            raise ValueError('neural payload hash mismatch')
    expected = {f'f{fi:02}-{suffix}' for fi in EXPERIMENT['fold_ids'] for suffix in
                ['indices.npz', 'raw.npz']+[f's{s}{ending}' for s in EXPERIMENT['tcn']['seeds'] for ending in ('.pt', '-losses.json')]}
    if set(m['neural_files']) != expected:
        raise ValueError('incomplete neural payload inventory')
    report = read_metadata(root/'report.json')[0]
    if report['status'] != 'COMPARISON_COMPLETE' or report['sealed_final_test_evaluated'] is not False or report['ml_training_performed'] is not True or any(report.get(k) is not v for k, v in FLAGS.items() if k != 'ml_training_performed'):
        raise ValueError('unsafe or incomplete sequence result')
    if report['fit_accounting']['neural_runs_completed'] != 9 or report['fit_accounting']['epochs_completed'] != 180:
        raise ValueError('incomplete neural comparison')
    for fi in EXPERIMENT['fold_ids']:
        for h in HORIZONS:
            for name in ALL:
                verify_cell(root/'cells'/f'f{fi:02}-h{h}-{name}', req['request_sha256'])
    return report


def experiment_status(root):
    """Explain a stopped run without presenting partial work as forecast evidence."""
    root = Path(root)
    req = read_metadata(root/'request.json')[0]
    if req['specification'] != EXPERIMENT or req['request_sha256'] != content_hash({k: v for k, v in req.items() if k != 'request_sha256'}):
        raise ValueError('frozen sequence request mismatch')
    if (root/'manifest.json').exists():
        report = inspect_experiment(root)
        return dict(status=report['status'], conclusion=report['conclusion'], nominee=report['nominee'], fit_accounting=report['fit_accounting'])
    return dict(status='INCOMPLETE_NO_SELECTION',
                state=read_metadata(root/'state.json')[0] if (root/'state.json').exists() else {'status': 'LOCKED_NOT_STARTED'},
                runtime_preflight=read_metadata(root/'runtime_preflight.json')[0] if (root/'runtime_preflight.json').exists() else None,
                running_lock_present=(root/'running.lock').exists(),
                interpretation='No completed forecast comparison; no accuracy or rejection conclusion. Inspect failure before any new authorized run.')
