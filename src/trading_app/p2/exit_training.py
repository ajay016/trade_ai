"""Bounded offline fits and first-close comparisons; never imports an order adapter."""
from collections import Counter, defaultdict
from datetime import UTC, datetime
from html import escape
import json
from pathlib import Path

import numpy as np
import sklearn
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeRegressor

from trading_app.p2 import exit_experiment as experiment
from trading_app.p2.config import local_path
from trading_app.p2.storage.journal import WriterLock, atomic_json, replace_with_retry

OUTPUT = 'data/p2/research/exit_training_v2'
REPORT = 'data/p2/reports/exit_training'
FEATURES = experiment.FEATURES
PHASES = ('PRE_TP1', 'POST_TP1')
BASELINES = ('HOLD_REFERENCE', 'CLOSE_FIRST_DECISION', 'CLOSE_FIRST_POST_TP1')


def weights(rows):
    counts = Counter(r['episode'] for r in rows)
    return np.array([1 / counts[r['episode']] for r in rows])


def matrix(rows):
    return np.array([[r['features'][k] for k in FEATURES] for r in rows], dtype=float)


def metrics(rows, labels, predictions):
    if not rows:
        return dict(rows=0, episodes=0, mae=None, direction_accuracy=None)
    w = weights(rows); y = np.asarray(labels); p = np.asarray(predictions)
    if not np.isfinite(p).all():
        raise ValueError('P2_EXIT_TRAINING_NONFINITE_PREDICTION')
    return dict(rows=len(rows), episodes=len({r['episode'] for r in rows}),
        mae=float(np.average(abs(y-p), weights=w)),
        direction_accuracy=float(np.average((y > 1e-12) == (p > 1e-12), weights=w)))


def fit_one(config, rows, targets):
    x = matrix(rows); y = np.asarray(targets); w = weights(rows)
    # The scaler sees neither validation nor evaluation values. Persist plain
    # numeric state, never executable pickle objects from a report directory.
    if config['family'] == 'RIDGE':
        scaler = StandardScaler().fit(x, sample_weight=w)
        model = Ridge(alpha=config['alpha']).fit(scaler.transform(x), y, sample_weight=w)
        result = dict(family='RIDGE', mean=scaler.mean_.tolist(), scale=scaler.scale_.tolist(),
            coef=model.coef_.tolist(), intercept=float(model.intercept_))
    else:
        model = DecisionTreeRegressor(max_depth=config['max_depth'],
            min_samples_leaf=config['min_samples_leaf'], random_state=config['random_state'])
        model.fit(x, y, sample_weight=w)
        t = model.tree_
        result = dict(family='TREE', left=t.children_left.tolist(), right=t.children_right.tolist(),
            feature=t.feature.tolist(), threshold=t.threshold.tolist(), value=t.value[:,0,0].tolist())
    return result


def predict(model, rows):
    if not rows:
        return []
    x = matrix(rows)
    if model['family'] == 'RIDGE':
        out = ((x-np.asarray(model['mean'])) / np.asarray(model['scale'])) @ np.asarray(model['coef']) + model['intercept']
    else:
        # sklearn trees compare float32 input against float64 split thresholds.
        # Matching that conversion avoids disagreement on split boundaries.
        x = x.astype(np.float32); out = []
        for row in x:
            node = 0
            while model['left'][node] != -1:
                node = (model['left'][node] if row[model['feature'][node]] <= model['threshold'][node]
                        else model['right'][node])
            out.append(model['value'][node])
    if not np.isfinite(out).all():
        raise ValueError('P2_EXIT_TRAINING_NONFINITE_PREDICTION')
    return list(map(float, out))


def choose(candidates, phase):
    # Listed order already prefers Ridge; epsilon ties cannot create a new search.
    best = None
    for item in candidates:
        if item['phase'] != phase:
            continue
        if best is None or item['validation']['mae'] < best['validation']['mae'] - 1e-12:
            best = item
    if best is None:
        raise ValueError('P2_EXIT_TRAINING_NO_CANDIDATE')
    return best['fit_id']


def read_inputs(root):
    manifest = experiment.verify(root)
    source = local_path(root, experiment.OUTPUT)
    raw = {name:(source/name).read_bytes() for name in manifest['outputs']}
    if any(experiment.sha(v) != manifest['outputs'][name] for name,v in raw.items()):
        raise ValueError('P2_EXIT_TRAINING_SOURCE_CHANGED')
    binding = dict(registration=experiment.sha((source/'manifest.json').read_bytes()),
        code=experiment.sha(Path(__file__).read_bytes()), numpy=np.__version__, sklearn=sklearn.__version__)
    data = {name:[json.loads(line) for line in raw[name].splitlines()]
            for name in ('decisions.jsonl', 'outcomes.jsonl')}
    rows = data['decisions.jsonl']; labels = data['outcomes.jsonl']
    if len(rows) != len(labels) or any(any(r[k] != y[k] for k in ('decision_id','episode','split')) for r,y in zip(rows,labels)):
        raise ValueError('P2_EXIT_TRAINING_ROW_ALIGNMENT')
    protocol = json.loads(raw['protocol.json']); plan = json.loads(raw['fit_plan.json'])
    expected = [dict(fit_id=f'{phase}:{i}',phase=phase,model=config)
                for phase in PHASES for i,config in enumerate(protocol['models'])]
    if plan != expected or len(plan) != 12:
        raise ValueError('P2_EXIT_TRAINING_FIT_PLAN')
    return manifest, binding, rows, labels, plan, protocol


def paired_summary(values, dates):
    """Descriptive date-cluster uncertainty, not an untouched-test pass."""
    if len(values) == 0:
        return dict(mean=None, lower95=None, upper95=None, p10=None, negative_fraction=None, worst=None, dates=0)
    values = np.asarray(values); dates = np.asarray(dates); groups = sorted(set(dates))
    intervals = [None, None]
    if len(groups) >= 2:
        sums = np.array([values[dates==d].sum() for d in groups])
        counts = np.array([(dates==d).sum() for d in groups])
        draws = np.random.default_rng(0).integers(0,len(groups),size=(2000,len(groups)))
        # Reuse identical seeded cluster draws for each policy comparison.
        boot = sums[draws].sum(axis=1) / counts[draws].sum(axis=1)
        intervals = list(map(float,np.quantile(boot,[.025,.975])))
    return dict(mean=float(values.mean()), lower95=intervals[0], upper95=intervals[1],
        p10=float(np.quantile(values,.1)), negative_fraction=float(np.mean(values < -1e-12)),
        worst=float(values.min()), dates=len(groups))


def compare(rows, labels, predictions, penalties):
    records = []; summaries = []
    for split in ('train','validation','development_evaluation'):
        for scope in (*PHASES,'COMBINED'):
            groups = defaultdict(list)
            for i,r in enumerate(rows):
                if r['split']==split and (scope=='COMBINED' or r['phase']==scope):
                    groups[r['episode']].append(i)
            cohort = {}
            for group, ix in groups.items():
                ix.sort(key=lambda i:rows[i]['decision_at_msc'])
                ref_known = labels[ix[0]]['close_minus_hold_atr'] is not None
                choices = {}
                for policy in (*BASELINES,'SELECTED_ML'):
                    chosen = next((i for i in ix if policy=='CLOSE_FIRST_DECISION' or
                        policy=='CLOSE_FIRST_POST_TP1' and rows[i]['phase']=='POST_TP1' or
                        policy=='SELECTED_ML' and predictions[i] > 1e-12),None)
                    y = labels[chosen]['close_minus_hold_atr'] if chosen is not None else 0.
                    factor = rows[chosen]['open_allocations']/2 if chosen is not None else 0.
                    value = y*factor if ref_known and y is not None else None
                    choices[policy] = (value, factor)
                    records.append(dict(split=split,scope=scope,episode=group,policy=policy,
                        decision_id=rows[chosen]['decision_id'] if chosen is not None else None,
                        action='CLOSE' if chosen is not None else 'HOLD',advantage_atr=value,
                        close_penalty_multiplier=factor))
                date = datetime.fromtimestamp(rows[ix[0]]['decision_at_msc']/1000,UTC).date().isoformat()
                cohort[group] = (date, choices)
            # A censored chosen close is excluded across ALL policies, not silently
            # replaced with a later profitable row or included only for HOLD.
            shared = [c for c in cohort.values() if all(v[0] is not None for v in c[1].values())]
            for penalty in penalties:
                values = {p:[c[1][p][0]-penalty*c[1][p][1] for c in shared] for p in (*BASELINES,'SELECTED_ML')}
                dates = [c[0] for c in shared]
                summaries.append(dict(split=split,scope=scope,close_penalty_atr=penalty,
                    episodes=len(groups),shared_resolved=len(shared),excluded=len(groups)-len(shared),
                    shared_fraction=len(shared)/len(groups) if groups else 0.,
                    policies={p:paired_summary(v,dates) for p,v in values.items()},
                    ml_minus_baseline={p:paired_summary(np.asarray(values['SELECTED_ML'])-np.asarray(values[p]),dates)
                                       for p in BASELINES}))
    return records,summaries


def save_artifact(folder, name, value, ledger):
    atomic_json(folder/name,value)
    ledger['outputs'][name] = experiment.sha((folder/name).read_bytes())
    atomic_json(folder/'ledger.json',ledger)


def validate_ledger(folder, ledger, binding, plan):
    if ledger['binding'] != binding or ledger['plan'] != plan:
        raise ValueError('P2_EXIT_TRAINING_BINDING_CHANGED')
    attempts = ledger['attempts']; ids = [p['fit_id'] for p in plan]
    if len(attempts)>12 or set(attempts) != set(ids[:len(attempts)]):
        # JSON key ordering is irrelevant; consumed slots must be a plan prefix.
        raise ValueError('P2_EXIT_TRAINING_ATTEMPT_LEDGER')
    if any(experiment.sha((folder/n).read_bytes()) != h for n,h in ledger['outputs'].items()):
        raise ValueError('P2_EXIT_TRAINING_OUTPUT_CHANGED')


def build(root, *, status_only=False):
    root=Path(root); folder=local_path(root,OUTPUT)
    with WriterLock(folder/'training.lock'):
        manifest,binding,rows,labels,plan,protocol = read_inputs(root)
        path=folder/'ledger.json'
        if path.exists():
            ledger=json.loads(path.read_bytes()); validate_ledger(folder,ledger,binding,plan)
        else:
            if status_only:
                raise ValueError('P2_EXIT_TRAINING_NOT_STARTED')
            ledger=dict(binding=binding,plan=plan,attempts={},outputs={})
            atomic_json(path,ledger)
        if 'report.json' in ledger['outputs']:
            report=json.loads((folder/'report.json').read_bytes());publish(root,report)
            return report,True
        if status_only:
            return dict(status='TRAINING_INCOMPLETE',training_attempts=len(ledger['attempts']),
                        attempts=ledger['attempts'],orders_sent=0,execution_eligible=False),True
        candidates=[]
        for slot in plan:
            key=slot['fit_id']; name=key.replace(':','_')+'.json'
            if key in ledger['attempts']:
                if ledger['attempts'][key]=='COMPLETE':
                    candidates.append(json.loads((folder/name).read_bytes()))
                else:
                    # An interrupted fit is consumed even when no result file exists.
                    ledger['attempts'][key]='FAILED_OR_INTERRUPTED';atomic_json(path,ledger)
                continue
            selected_indices={s:[i for i,r in enumerate(rows) if r['phase']==slot['phase'] and
                r['split']==s and labels[i]['close_minus_hold_atr'] is not None] for s in ('train','validation')}
            for split,minimum in (('train',10),('validation',5)):
                if len({rows[i]['episode'] for i in selected_indices[split]})<minimum:
                    raise ValueError('P2_EXIT_TRAINING_INSUFFICIENT_GROUPS')
            ledger['attempts'][key]='STARTED';atomic_json(path,ledger)
            try:
                ix=selected_indices['train']; train=[rows[i] for i in ix]
                model=fit_one(slot['model'],train,[labels[i]['close_minus_hold_atr'] for i in ix])
                result=dict(slot,model_state=model)
                for split,ix in selected_indices.items():
                    part=[rows[i] for i in ix]
                    result[split]=metrics(part,[labels[i]['close_minus_hold_atr'] for i in ix],predict(model,part))
                # Persist result/hash before marking COMPLETE. Crash between writes
                # consumes the slot rather than risking a thirteenth fit.
                save_artifact(folder,name,result,ledger)
                ledger['attempts'][key]='COMPLETE';atomic_json(path,ledger)
                candidates.append(result)
            except Exception:
                ledger['attempts'][key]='FAILED_OR_INTERRUPTED';atomic_json(path,ledger)
                raise
        if any(v!='COMPLETE' for v in ledger['attempts'].values()):
            report=dict(status='FAILED_FITS_NO_SELECTION',training_attempts=len(ledger['attempts']),
                completed_fits=len(candidates),orders_sent=0,execution_eligible=False,model_promoted=False)
        else:
            if 'selection.json' in ledger['outputs']:
                seal=json.loads((folder/'selection.json').read_bytes())
            else:
                chosen={phase:choose(candidates,phase) for phase in PHASES}
                seal=dict(selected=chosen,sealed_at=datetime.now(UTC).isoformat(),
                    models={phase:ledger['outputs'][key.replace(':','_')+'.json'] for phase,key in chosen.items()},
                    baseline_protocol=manifest['outputs']['protocol.json'],holdout=manifest['holdout'])
                save_artifact(folder,'selection.json',seal,ledger)
            # Selection is durable BEFORE opening development outcomes for scoring.
            selected={p:next(c for c in candidates if c['fit_id']==key) for p,key in seal['selected'].items()}
            predictions={}
            for phase,c in selected.items():
                ix=[i for i,r in enumerate(rows) if r['phase']==phase]
                predictions.update(zip(ix,predict(c['model_state'],[rows[i] for i in ix])))
            records,summaries=compare(rows,labels,predictions,protocol['costs']['additional_close_penalty_atr'])
            save_artifact(folder,'predictions.json',[dict(decision_id=r['decision_id'],prediction=predictions[i]) for i,r in enumerate(rows)],ledger)
            save_artifact(folder,'policy_decisions.json',records,ledger)
            report=dict(status='BOUNDED_TRAINING_COMPLETE',training_attempts=len(ledger['attempts']),completed_fits=len(candidates),
                selected=seal['selected'],selection_sealed_at=seal['sealed_at'],
                candidates=[{k:v for k,v in c.items() if k!='model_state'} for c in candidates],
                comparisons=summaries,holdout=manifest['holdout'],source_decisions=len(rows),
                conclusion='DEVELOPMENT_ONLY_NO_PROMOTION',orders_sent=0,execution_eligible=False,model_promoted=False,
                limitations=['Broker-only setups, not VIP signals or actual fills','Inspected development is not untouched evaluation',
                    'Gross ATR proxies, not net dollars; fees/margin/rejects unverified','Historical reconstruction, not original live receipts',
                    'First-close policy only; no simulation of arbitrary SL/TP changes','Reserved future data not collected or evaluated'])
        # Check source integrity again before publishing research output; no runtime
        # ledger or controller file is modified by this workflow.
        if read_inputs(root)[1] != binding:
            raise ValueError('P2_EXIT_TRAINING_SOURCE_CHANGED')
        save_artifact(folder,'report.json',report,ledger);publish(root,report)
        return report,False


def publish(root,report):
    folder=local_path(root,REPORT);atomic_json(folder/'report.json',report)
    body=''
    for r in report.get('comparisons',[]):
        if r['split']=='development_evaluation':
            cells=[r['scope'],r['close_penalty_atr'],r['shared_resolved']]
            cells += [r['policies'][p]['mean'] for p in (*BASELINES,'SELECTED_ML')]
            body+='<tr>'+''.join('<td>'+escape(str(round(v,5) if isinstance(v,float) else v))+'</td>' for v in cells)+'</tr>'
    html='''<!doctype html><meta charset="utf-8"><title>P2 bounded ML training</title>
<style>body{font:17px system-ui;max-width:1150px;margin:32px auto;padding:0 20px;line-height:1.5}td,th{padding:9px;border:1px solid #ccc}table{border-collapse:collapse}pre{white-space:pre-wrap;overflow-wrap:anywhere}</style>
<h1>Phase 4.1: bounded ML training</h1><p><strong>Offline research only. No model enabled in demo trading.</strong></p>
<p>Status: '''+escape(report['status'])+'''</p><p>Two model families; twelve fit slots maximum.
Selections use validation only. The following is previously inspected development data,
not an untouched test, VIP trade results or account profit.</p>
<h2>Mean advantage versus holding (gross ATR per original allocation)</h2>
<p>Positive means improved on the fixed HOLD reference; negative means worse.
Only shared resolved episodes are compared. A runner affects half the original pair.
Close penalties are assumed cost stresses; they do not establish net execution performance.</p>
<table><tr><th>Stage</th><th>Close penalty</th><th>Shared setups</th><th>Hold</th><th>Close first</th><th>Close after TP1</th><th>Selected ML</th></tr>'''+body+'''</table>
<p>Next: acquire the reserved future interval, verify net execution assumptions, and
evaluate the sealed choices once. No automatic retraining or promotion.</p>
<details><summary>All candidates, metrics and limitations</summary><pre>'''+escape(json.dumps(report,indent=2))+'''</pre></details>'''
    temp=folder/'index.tmp';temp.write_text(html,encoding='utf-8');replace_with_retry(temp,folder/'index.html')
