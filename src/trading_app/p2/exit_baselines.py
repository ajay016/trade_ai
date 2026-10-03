"""Finite, offline close/hold experiment. No broker or controller dependencies."""
from collections import Counter, defaultdict
from datetime import UTC, datetime
import hashlib
from html import escape
import json
from pathlib import Path

import numpy as np
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeRegressor

from trading_app.p2.config import local_path
from trading_app.p2.market_features import NAMES
from trading_app.p2.storage.journal import WriterLock, atomic_json, replace_with_retry

SOURCE = 'data/p2/reports/dynamic_exit_dataset'
OUTPUT = 'data/p2/reports/exit_baselines'
PROTOCOL = 'docs/p2_exit_baseline_protocol.json'
PHASES = ('PRE_TP1', 'POST_TP1')
FEATURES = tuple(NAMES) + ('side', 'age_seconds', 'unrealized_atr', 'entry_stop_active',
    'spread_atr', 'maximum_favorable_atr', 'maximum_adverse_atr', 'stop_distance_atr',
    'target_distance_atr', 'since_tp1_seconds')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def weights(rows):
    """Long-lived episodes must not outweigh short-lived ones through row count."""
    counts = Counter(r['episode'] for r in rows)
    return np.array([1 / counts[r['episode']] for r in rows])


def validate(features, labels, partitions):
    if not features or len(features) != len(labels):
        raise ValueError('P2_EXIT_BASELINES_ROW_COUNT')
    seen = set(); episodes = {}; previous = {}; ends = defaultdict(list); starts = defaultdict(list)
    for row, label in zip(features, labels):
        key = row['decision_id']; group = row['episode']; split = row['split']
        if key in seen or any(row[k] != label[k] for k in ('decision_id', 'episode', 'split')):
            raise ValueError('P2_EXIT_BASELINES_ID_MISMATCH')
        seen.add(key)
        if split not in partitions or row['phase'] not in PHASES:
            raise ValueError('P2_EXIT_BASELINES_PARTITION')
        if group in episodes and episodes[group] != split:
            raise ValueError('P2_EXIT_BASELINES_GROUP_LEAKAGE')
        episodes[group] = split
        at = row['decision_at_msc']; begin, end = partitions[split]
        if not (begin * 1000 <= at < end * 1000 and previous.get(group, -1) < at
                and 0 <= at - row['last_quote_at_msc'] <= 2000
                and 0 <= at - row['feature_bar_closed_epoch'] * 1000 < 60000):
            raise ValueError('P2_EXIT_BASELINES_CHRONOLOGY')
        previous[group] = at; starts[split].append(at)
        if (set(row['features']) != set(FEATURES) or
                not all(np.isfinite(v) for v in row['features'].values()) or
                row['provenance'] != 'HISTORICAL_RECONSTRUCTION' or
                row['open_allocations'] != (2 if row['phase'] == 'PRE_TP1' else 1)):
            raise ValueError('P2_EXIT_BASELINES_FEATURE_SCHEMA')
        y = label['close_minus_hold_atr']; last = label['outcome_end_msc']
        if label['net_label'] is not None:
            raise ValueError('P2_EXIT_BASELINES_UNEXPECTED_NET_LABEL')
        if y is None:
            if label['status'] != 'CENSORED_BRANCH' or label['choice'] is not None or last is not None:
                raise ValueError('P2_EXIT_BASELINES_LABEL_SCHEMA')
        else:
            choice = 'CLOSE' if y > 1e-12 else 'HOLD' if y < -1e-12 else 'TIE'
            if (not np.isfinite(y) or label['status'] != 'GROSS_PROXY_RESOLVED' or
                    label['choice'] != choice or last is None or not at <= last < end * 1000):
                raise ValueError('P2_EXIT_BASELINES_LABEL_SCHEMA')
            ends[split].append(last)
    for left, right in (('train', 'validation'), ('validation', 'evaluation')):
        if ends[left] and starts[right] and max(ends[left]) >= min(starts[right]):
            raise ValueError('P2_EXIT_BASELINES_OUTCOME_LEAKAGE')


def metrics(rows, targets, predictions):
    if not rows:
        return dict(rows=0, episodes=0, mae=None, direction_accuracy=None)
    w = weights(rows); y = np.array(targets); pred = np.array(predictions)
    return dict(rows=len(rows), episodes=len(set(r['episode'] for r in rows)),
        mae=float(np.average(abs(y - pred), weights=w)),
        direction_accuracy=float(np.average((y > 0) == (pred > 0), weights=w)))


def fit_candidates(rows, labels):
    predictions = {name: {} for name in ('RIDGE', 'TREE')}; stages = {}; selected = {}; fits = 0
    for phase in PHASES:
        indices = {split: [i for i, r in enumerate(rows) if r['phase'] == phase and
            r['split'] == split and labels[i]['close_minus_hold_atr'] is not None]
            for split in ('train', 'validation', 'evaluation')}
        for split, minimum in (('train', 10), ('validation', 5)):
            if len({rows[i]['episode'] for i in indices[split]}) < minimum:
                raise ValueError('P2_EXIT_BASELINES_INSUFFICIENT_GROUPS')
        train = indices['train']; tr = [rows[i] for i in train]; w = weights(tr)
        # Both scaler and models see training values only, including sample weights.
        x = np.array([[r['features'][k] for k in FEATURES] for r in tr])
        y = np.array([labels[i]['close_minus_hold_atr'] for i in train])
        scaler = StandardScaler().fit(x, sample_weight=w)
        models = {'RIDGE': Ridge(alpha=10), 'TREE': DecisionTreeRegressor(
            max_depth=2, min_samples_leaf=8, random_state=0)}
        stage = stages[phase] = {}
        all_indices = [i for i, r in enumerate(rows) if r['phase'] == phase]
        all_x = np.array([[rows[i]['features'][k] for k in FEATURES] for i in all_indices])
        for name, model in models.items():
            model.fit(scaler.transform(x) if name == 'RIDGE' else x, y, sample_weight=w); fits += 1
            pred = model.predict(scaler.transform(all_x) if name == 'RIDGE' else all_x)
            predictions[name].update(zip(all_indices, map(float, pred)))
            stage[name] = {split: metrics([rows[i] for i in ix],
                [labels[i]['close_minus_hold_atr'] for i in ix],
                [predictions[name][i] for i in ix]) for split, ix in indices.items()}
        selected[phase] = min(models, key=lambda n: stage[n]['validation']['mae'])
    predictions['SELECTED'] = {i: predictions[selected[r['phase']]][i] for i, r in enumerate(rows)}
    return predictions, stages, selected, fits


def replay(rows, labels, predictions):
    """First close terminates the episode; never sum correlated row advantages."""
    groups = defaultdict(list)
    for i, r in enumerate(rows):
        groups[(r['split'], r['episode'])].append(i)
    policies = ('HOLD', 'CLOSE_FIRST', 'CLOSE_AFTER_TP1', 'RIDGE', 'TREE', 'SELECTED')
    records = []
    for (split, group), ix in groups.items():
        ix.sort(key=lambda i: rows[i]['decision_at_msc'])
        reference_known = labels[ix[0]]['close_minus_hold_atr'] is not None
        for policy in policies:
            chosen = next((i for i in ix if (policy == 'CLOSE_FIRST' or
                policy == 'CLOSE_AFTER_TP1' and rows[i]['phase'] == 'POST_TP1' or
                policy in predictions and predictions[policy][i] > 0)), None)
            y = labels[chosen]['close_minus_hold_atr'] if chosen is not None else 0.
            # Compare in original-pair units: a runner close affects half the pair.
            advantage = y * rows[chosen]['open_allocations'] / 2 if chosen is not None and y is not None else y
            if not reference_known:
                advantage = None
            records.append(dict(split=split, episode=group, policy=policy,
                decision_id=rows[chosen]['decision_id'] if chosen is not None else None,
                action='CLOSE' if chosen is not None else 'HOLD', advantage_atr=advantage))
    summaries = {}
    for split in ('train', 'validation', 'evaluation'):
        cohort = [r for r in records if r['split'] == split]
        by_group = defaultdict(list)
        for r in cohort: by_group[r['episode']].append(r)
        common = {g for g, rs in by_group.items() if all(r['advantage_atr'] is not None for r in rs)}
        summaries[split] = dict(episodes=len(by_group), common_resolved=len(common),
            excluded=len(by_group) - len(common), policies={})
        for policy in policies:
            own = [r for r in cohort if r['policy'] == policy]
            values = [r['advantage_atr'] for r in own if r['episode'] in common]
            summaries[split]['policies'][policy] = dict(
                selected_closes=sum(r['action'] == 'CLOSE' for r in own),
                resolved=sum(r['advantage_atr'] is not None for r in own),
                mean_advantage_atr=float(np.mean(values)) if values else None,
                better=sum(v > 1e-12 for v in values), worse=sum(v < -1e-12 for v in values),
                tied=sum(abs(v) <= 1e-12 for v in values))
    return records, summaries


def render(report):
    html = '<!doctype html><meta charset="utf-8"><title>P2 exit baselines</title><style>body{font:17px system-ui;max-width:1100px;margin:32px auto}td,th{padding:10px;border-bottom:1px solid #ccc}pre{white-space:pre-wrap}</style><h1>Bounded close / hold ML experiment</h1>'
    html += '<p>Broker-only exploratory history. Four fits; no orders or model promotion. Values below are gross ATR advantage per original allocation relative to HOLD, not dollars or account profit.</p>'
    for split, summary in report['replay'].items():
        html += f'<h2>{escape(split)}</h2><p>{summary["common_resolved"]} shared resolved episodes of {summary["episodes"]}; {summary["excluded"]} excluded as unknown.</p><table><tr><th>Policy</th><th>Mean advantage (ATR)</th><th>Better / worse / tied</th></tr>'
        for name, result in summary['policies'].items():
            mean = result['mean_advantage_atr']
            html += '<tr><td>' + escape(name) + '</td><td>' + ('unknown' if mean is None else f'{mean:+.4f}') + f'</td><td>{result["better"]} / {result["worse"]} / {result["tied"]}</td></tr>'
        html += '</table>'
    html += '<h2>Conclusion</h2><p>No deployable ML edge established. This small, censored, previously inspected dataset cannot establish VIP or net trading performance. Explicit applicable provider instructions remain authoritative.</p><pre>' + escape(json.dumps(report, indent=2)) + '</pre>'
    return html


def build(root):
    root = Path(root); source = local_path(root, SOURCE); output = local_path(root, OUTPUT)
    protocol_raw = local_path(root, PROTOCOL).read_bytes(); protocol = json.loads(protocol_raw)
    metadata_raw = (source / 'report.json').read_bytes(); metadata = json.loads(metadata_raw)
    binding_raw = (source / 'binding.json').read_bytes(); binding = json.loads(binding_raw)
    dataset_protocol = json.loads(local_path(root, 'docs/p2_dynamic_exit_protocol.json').read_bytes())
    from trading_app.p2.ml_preparation import digest
    if (metadata['status'] != 'DYNAMIC_EXIT_PROXY_DATASET_BUILT' or
            metadata['protocol'] != protocol['dataset'] or binding['protocol'] != digest(dataset_protocol) or
            dataset_protocol['orders_enabled'] or dataset_protocol['training_enabled'] or
            protocol['execution_eligible'] or protocol['fit_budget'] != 4):
        raise ValueError('P2_EXIT_BASELINES_SOURCE_CONTRACT')
    raw = {name: (source / (name + '.jsonl')).read_bytes() for name in ('decisions', 'outcomes', 'episodes')}
    if any(sha(raw[n]) != metadata['outputs'][n] for n in raw):
        raise ValueError('P2_EXIT_BASELINES_SOURCE_HASH')
    rows = [json.loads(line) for line in raw['decisions'].splitlines()]
    labels = [json.loads(line) for line in raw['outcomes'].splitlines()]
    validate(rows, labels, metadata['partitions'])
    import sklearn
    identity = dict(protocol=sha(protocol_raw), source_report=sha(metadata_raw),
        source_binding=sha(binding_raw), code=sha(Path(__file__).read_bytes()),
        numpy=np.__version__, sklearn=sklearn.__version__)
    with WriterLock(local_path(root, '.secrets/p2/exit_baselines.lock')):
        # Repeat commands return verified artifacts rather than fitting indefinitely.
        if (output / 'binding.json').exists():
            if json.loads((output / 'binding.json').read_bytes()) != identity:
                raise ValueError('P2_EXIT_BASELINES_BINDING_CHANGED')
            if (output / 'report.json').exists():
                report = json.loads((output / 'report.json').read_bytes())
                if report.get('status') != 'EXPLORATORY_EXIT_BASELINES_COMPLETE':
                    raise ValueError('P2_EXIT_BASELINES_INCOMPLETE_RUN')
                if any(sha((output / name).read_bytes()) != h for name, h in report['outputs'].items()):
                    raise ValueError('P2_EXIT_BASELINES_OUTPUT_HASH')
                return report, True
        atomic_json(output / 'binding.json', identity)
        atomic_json(output / 'report.json', dict(status='RUNNING', execution_eligible=False))
        predictions, stages, selected, fits = fit_candidates(rows, labels)
        records, summary = replay(rows, labels, predictions)
        files = {'predictions.jsonl': [dict(decision_id=r['decision_id'], episode=r['episode'],
            split=r['split'], phase=r['phase'], predictions={k: v[i] for k, v in predictions.items()})
            for i, r in enumerate(rows)], 'episode_comparisons.jsonl': records}
        hashes = {}
        for name, content in files.items():
            payload = ''.join(json.dumps(r, allow_nan=False) + '\n' for r in content).encode()
            temp = output / (name + '.tmp'); temp.write_bytes(payload)
            replace_with_retry(temp, output / name); hashes[name] = sha(payload)
        report = dict(status='EXPLORATORY_EXIT_BASELINES_COMPLETE', generated_at=datetime.now(UTC).isoformat(),
            protocol=protocol['version'], training_fits=fits, source_decisions=len(rows),
            source_episodes=len(set(r['episode'] for r in rows)), selected=selected, stage_metrics=stages,
            replay=summary, limits=protocol['limits'], outputs=hashes, orders_sent=0,
            execution_eligible=False, model_promoted=False, conclusion='NO_DEPLOYABLE_EDGE_ESTABLISHED')
        temp = output / 'index.html.tmp'; temp.write_text(render(report), encoding='utf-8')
        replace_with_retry(temp, output / 'index.html')
        report['outputs']['index.html'] = sha((output / 'index.html').read_bytes())
        atomic_json(output / 'report.json', report)
        return report, False
