"""Freeze a finite offline exit experiment. No fitting, market clients or orders."""
from collections import Counter, defaultdict
from datetime import datetime, UTC, timedelta
import hashlib
from html import escape
import json
import math
from pathlib import Path

from trading_app.p2 import exit_capacity, market_features
from trading_app.p2.config import local_path
from trading_app.p2.storage.journal import WriterLock, atomic_json, replace_with_retry

PROTOCOL = 'docs/p2_exit_experiment_protocol.json'
OUTPUT = 'data/p2/research/exit_experiment_v2'
REPORT = 'data/p2/reports/exit_experiment'
SOURCES = ('exit_ties', 'exit_extension')
FILES = ('episodes.jsonl', 'decisions.jsonl', 'outcomes.jsonl')
FEATURES = tuple(market_features.NAMES) + ('side', 'age_seconds', 'unrealized_atr',
    'entry_stop_active', 'spread_atr', 'maximum_favorable_atr', 'maximum_adverse_atr',
    'stop_distance_atr', 'target_distance_atr', 'since_tp1_seconds')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return json.dumps(value, sort_keys=True, allow_nan=False, separators=(',', ':')).encode()


def load_protocol(root):
    raw = local_path(root, PROTOCOL).read_bytes()
    p = json.loads(raw)
    if (p['version'] != 'p2-exit-experiment-v2' or p['features'] != list(FEATURES)
            or p['stages'] != ['PRE_TP1', 'POST_TP1'] or p['max_fits'] != 12
            or len(p['models']) != 6 or {m['family'] for m in p['models']} != {'RIDGE', 'TREE'}
            or any(p[k] is not False for k in ('orders_enabled', 'promotion_enabled', 'training_implemented'))
            or p['holdout']['calendar_days'] != 14
            or p['holdout']['start_rule'] != 'NEXT_UTC_MIDNIGHT_AFTER_REGISTRATION'):
        raise ValueError('P2_EXIT_EXPERIMENT_PROTOCOL')
    return p, sha(raw)


def read_sources(root):
    sources = {}; hashes = {}
    for name in SOURCES:
        folder = local_path(root, 'data/p2/reports/'+name)
        raw = {f:(folder/f).read_bytes() for f in ('report.json', 'binding.json', *FILES)}
        report = json.loads(raw['report.json'])
        if any(report['outputs'].get(f) != sha(raw[f]) for f in FILES):
            raise ValueError('P2_EXIT_EXPERIMENT_SOURCE_HASH')
        hashes[name] = {f:sha(v) for f,v in raw.items()}
        sources[name] = (report, {f:[json.loads(line) for line in raw[f].splitlines()] for f in FILES})
    old, _ = sources['exit_ties']; extra, _ = sources['exit_extension']
    # Verify the extension was built against THESE original bytes, not a newer
    # export with the same dates. Existing purges must never be reopened.
    binding = json.loads(local_path(root, 'data/p2/reports/exit_extension/binding.json').read_bytes())
    if (extra['status'] != 'READY_FOR_PROTOCOL' or old['window_end'] != extra['window_start']
            or extra['original_boundaries_unchanged'] != old['partition_boundaries_utc']
            or any(binding['registration']['prior'].get(f) != h for f,h in hashes['exit_ties'].items())):
        raise ValueError('P2_EXIT_EXPERIMENT_SOURCE_BINDING')
    return sources, hashes


def assignment(episode, boundaries):
    at = episode['decision_epoch']
    for i, split in enumerate(('train', 'validation', 'development_evaluation')):
        if boundaries[i]+(3600 if i else 0) <= at and at+7203 < boundaries[i+1]:
            return split
    return 'PURGED'


def assemble(sources):
    old = sources['exit_ties'][0]
    bounds = [datetime.fromisoformat(v).timestamp() for v in old['partition_boundaries_utc']]
    decisions = []; outcomes = []; episodes = []; seen_groups = set(); seen_ids = set()
    excluded = Counter(); coverage = defaultdict(lambda: [set(), set(), 0, 0])
    for name in SOURCES:
        report, data = sources[name]
        block_bounds = list(bounds)
        if name == 'exit_extension':
            block_bounds[-1] = datetime.fromisoformat(report['window_end']).timestamp()
        # Reuse the existing chronology/outcome audit before assigning canonical
        # splits. Availability filters cannot inspect whether a setup won.
        exit_capacity.audit(dict(start=old['window_start'], end=report['window_end']),
            report, data['episodes.jsonl'], data['decisions.jsonl'], data['outcomes.jsonl'],
            dict(minimum_resolved_episodes_per_stage=dict(train=10, validation=5, evaluation=10)),
            boundaries=block_bounds)
        groups = {e['episode']:e for e in data['episodes.jsonl']}
        labels = {y['decision_id']:y for y in data['outcomes.jsonl']}
        split_by_group = {}
        for key, ep in groups.items():
            if key in seen_groups:
                raise ValueError('P2_EXIT_EXPERIMENT_DUPLICATE_GROUP')
            seen_groups.add(key)
            split = assignment(ep, block_bounds)
            if name == 'exit_extension' and split not in ('development_evaluation', 'PURGED'):
                raise ValueError('P2_EXIT_EXPERIMENT_EXTENSION_LEAKAGE')
            split_by_group[key] = split
            episodes.append(dict(ep, split=split, source_block=name))
        previous = {}
        for row in data['decisions.jsonl']:
            key = row['decision_id']; ep = row['episode']; y = labels[key]
            values = row['features']; at = row['decision_at_msc']; phase = row['phase']
            target = y['close_minus_hold_atr']
            if (key in seen_ids or set(values) != set(FEATURES)
                    or any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) for v in values.values())
                    or row['open_allocations'] != (2 if phase == 'PRE_TP1' else 1)
                    or previous.get(ep, -1) >= at or y.get('net_label') is not None
                    or y['split'] != row['split']):
                raise ValueError('P2_EXIT_EXPERIMENT_ROW_SCHEMA')
            seen_ids.add(key); previous[ep] = at
            if target is not None:
                if isinstance(target,bool) or not isinstance(target,(int,float)) or not math.isfinite(target):
                    raise ValueError('P2_EXIT_EXPERIMENT_TARGET')
                choice = 'CLOSE' if target > 1e-12 else 'HOLD' if target < -1e-12 else 'TIE'
                if y['choice'] != choice:
                    raise ValueError('P2_EXIT_EXPERIMENT_TARGET')
            elif y['choice'] is not None:
                raise ValueError('P2_EXIT_EXPERIMENT_TARGET')
            split = split_by_group[ep]
            if split == 'PURGED':
                excluded['purged_decision_rows'] += 1
                continue
            # Export copies only: never rewrite the previous source labels/splits.
            decisions.append(dict(row, split=split, source_split=row['split'], source_block=name))
            outcomes.append(dict(y, split=split, source_split=y['split'], source_block=name))
            c = coverage[split,phase]; c[0].add(ep); c[2] += 1
            if target is not None:
                c[1].add(ep); c[3] += 1
    table = []
    for split, minimum in [('train',10),('validation',5),('development_evaluation',10)]:
        for phase in ('PRE_TP1','POST_TP1'):
            c = coverage[split,phase]
            table.append(dict(split=split, phase=phase, episodes=len(c[0]),
                resolved_episodes=len(c[1]), decision_rows=c[2], resolved_rows=c[3],
                censored_rows=c[2]-c[3], minimum=minimum))
            if len(c[1]) < minimum:
                raise ValueError('P2_EXIT_EXPERIMENT_CAPACITY')
    # Stage counts must match the earlier capacity result, not just its READY label.
    expected = sources['exit_extension'][0]['stages']
    for row in table:
        split = 'evaluation' if row['split']=='development_evaluation' else row['split']
        prior = next(r for r in expected if r['split']==split and r['phase']==row['phase'])
        if any(row[k] != prior.get(k,0) for k in ('resolved_episodes','decision_rows','resolved_rows')):
            raise ValueError('P2_EXIT_EXPERIMENT_CAPACITY_CHANGED')
    return dict(episodes=episodes, decisions=decisions, outcomes=outcomes), table, dict(excluded)


def inputs(root):
    p, p_hash = load_protocol(root)
    sources, hashes = read_sources(root)
    code = {Path(m.__file__).name:sha(Path(m.__file__).read_bytes()) for m in (exit_capacity, market_features)}
    code['exit_experiment.py'] = sha(Path(__file__).read_bytes())
    # Label/selection assumptions are part of the contract, not only the exports.
    references = {n:sha(local_path(root,'docs/'+n).read_bytes()) for n in (
        'p2_dynamic_exit_protocol.json','p2_exit_activity_protocol.json',
        'p2_exit_ties_protocol.json','p2_exit_extension_protocol.json')}
    return p, sources, dict(protocol=p_hash, sources=hashes, code=code, references=references)


def verify(root):
    root = Path(root); folder = local_path(root, OUTPUT)
    raw = (folder/'manifest.json').read_bytes()
    if (folder/'registration.sha256').read_text().strip() != sha(raw):
        raise ValueError('P2_EXIT_EXPERIMENT_MANIFEST_CHANGED')
    manifest = json.loads(raw)
    p, sources, binding = inputs(root)
    if manifest['binding'] != binding:
        raise ValueError('P2_EXIT_EXPERIMENT_BINDING_CHANGED')
    expected = {'protocol.json', 'episodes.jsonl', 'decisions.jsonl', 'outcomes.jsonl', 'fit_plan.json'}
    if set(manifest['outputs']) != expected:
        raise ValueError('P2_EXIT_EXPERIMENT_OUTPUT_SET')
    if any(sha((folder/n).read_bytes()) != h for n,h in manifest['outputs'].items()):
        raise ValueError('P2_EXIT_EXPERIMENT_OUTPUT_CHANGED')
    registered = datetime.fromisoformat(manifest['registered_at'])
    start = registered.astimezone(UTC).replace(hour=0,minute=0,second=0,microsecond=0)+timedelta(days=1)
    expected_holdout = dict(start=start.isoformat(), end=(start+timedelta(days=p['holdout']['calendar_days'])).isoformat(),
                            state='RESERVED_NOT_COLLECTED', untouched_results_available=False)
    if manifest['holdout'] != expected_holdout:
        raise ValueError('P2_EXIT_EXPERIMENT_HOLDOUT_CHANGED')
    if start <= datetime.fromisoformat(sources['exit_extension'][0]['window_end']):
        raise ValueError('P2_EXIT_EXPERIMENT_HOLDOUT_OVERLAP')
    return manifest


def register(root, *, now=None):
    root=Path(root); folder=local_path(root,OUTPUT)
    with WriterLock(folder/'registration.lock'):
        if (folder/'manifest.json').exists():
            result=verify(root)
        else:
            # A partial failed registration is not overwritten silently.
            if any((folder/n).exists() for n in ('protocol.json','episodes.jsonl','decisions.jsonl','outcomes.jsonl','fit_plan.json')):
                raise ValueError('P2_EXIT_EXPERIMENT_PARTIAL_REGISTRATION')
            p,sources,binding=inputs(root)
            rows,stages,excluded=assemble(sources)
            now=now or datetime.now(UTC)
            if now.tzinfo is None:
                raise ValueError('P2_EXIT_EXPERIMENT_UTC_REQUIRED')
            now=now.astimezone(UTC)
            start=now.replace(hour=0,minute=0,second=0,microsecond=0)+timedelta(days=1)
            if start <= datetime.fromisoformat(sources['exit_extension'][0]['window_end']):
                raise ValueError('P2_EXIT_EXPERIMENT_HOLDOUT_OVERLAP')
            fit_plan=[dict(fit_id=f'{phase}:{i}',phase=phase,model=model) for phase in p['stages'] for i,model in enumerate(p['models'])]
            payloads={'protocol.json':encoded(p),'fit_plan.json':encoded(fit_plan)}
            for name,items in rows.items():
                payloads[name+'.jsonl']=b''.join(encoded(r)+b'\n' for r in items)
            # Recheck immutable inputs before publishing the manifest last.
            if inputs(root)[2] != binding:
                raise ValueError('P2_EXIT_EXPERIMENT_SOURCE_CHANGED_DURING_BUILD')
            for name,raw in payloads.items():
                (folder/name).write_bytes(raw)
            result=dict(status='EXPERIMENT_PROTOCOL_FROZEN',version=p['version'],registered_at=now.isoformat(),
                binding=binding,outputs={n:sha(raw) for n,raw in payloads.items()},stages=stages,exclusions=excluded,
                decisions=len(rows['decisions']),selected_episodes=len(rows['episodes']),max_fits=p['max_fits'],
                holdout=dict(start=start.isoformat(),end=(start+timedelta(days=p['holdout']['calendar_days'])).isoformat(),
                    state='RESERVED_NOT_COLLECTED',untouched_results_available=False),
                ready_for_bounded_training=True,training_fits=0,model_promoted=False,orders_sent=0,
                execution_eligible=False,next_step='PHASE_4_BOUNDED_FITTING_AND_SEPARATE_HOLDOUT_ACQUISITION')
            atomic_json(folder/'manifest.json',result)
            (folder/'registration.sha256').write_text(sha((folder/'manifest.json').read_bytes())+'\n')
        publish(root,result)
        return result


def publish(root, result):
    folder=local_path(root,REPORT)
    atomic_json(folder/'report.json',result)
    table=''.join('<tr>'+''.join('<td>'+escape(str(r[k]))+'</td>' for k in
        ('split','phase','decision_rows','resolved_episodes','censored_rows'))+'</tr>' for r in result['stages'])
    html='''<!doctype html><meta charset="utf-8"><title>P2 ML experiment plan</title>
<style>body{font:17px system-ui;max-width:1050px;margin:32px auto;padding:0 20px;line-height:1.5}td,th{padding:9px;border:1px solid #ccc}table{border-collapse:collapse}pre{white-space:pre-wrap;overflow-wrap:anywhere}</style>
<h1>Phase 3.2: ML experiment frozen</h1><p><strong>Ready for bounded training. No model trained or enabled.</strong></p>
<p>Two stages: before TP1 and after TP1. Two model families, twelve fits maximum.
Broker-only market setups, not VIP signals or account profits. Earlier development
data stays development data. Demo execution is unchanged.</p>
<table><tr><th>Split</th><th>Stage</th><th>Decisions</th><th>Resolved setups</th><th>Censored rows</th></tr>'''+table+'''</table>
<h2>Later evaluation reservation</h2><p>UTC dates below are fixed, but data has not
been collected. This command does not start a collector or scheduler.</p><pre>'''+escape(json.dumps(result['holdout'],indent=2))+'''</pre>
<h2>Next: Phase 4</h2><p>Fit the fixed candidates, select using validation only,
compare with simple rules, then evaluate once on the reserved later interval.
Gross execution proxies and assumed cost stresses cannot establish net account
profit or justify deployment. Explicit channel instructions retain priority.</p>
<details><summary>Full manifest</summary><pre>'''+escape(json.dumps(result,indent=2))+'''</pre></details>'''
    temp=folder/'index.tmp';temp.write_text(html,encoding='utf-8');replace_with_retry(temp,folder/'index.html')
