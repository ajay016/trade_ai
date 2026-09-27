"""Bounded, immutable tick outcome build for the existing P1 development protocol."""

import gzip
import json
import shutil
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from trading_app.decision_episodes.artifacts import _contained, load_protocol, read_metadata
from trading_app.decision_episodes.chart_dataset import _identity, _write_json, file_hash, iter_bars, source_chunks
from trading_app.decision_episodes.chart_features import utc
from trading_app.decision_episodes.outcome_dataset import iter_checkpoints
from trading_app.decision_episodes.protocol import content_hash, validate_id
from trading_app.decision_episodes.tick_outcomes import RULES, VERSION, label_tick_checkpoint, ms
from trading_app.decision_episodes.tick_source import TickCache, tick_chunks

OUTPUT = Path('data/normalized/mt5/xauusd/decision_episode_tick_outcomes')
SOURCE = 'p1_decision_episode_tick_outcomes'
STATUS = 'TICK_OUTCOME_COMPONENT_COMPLETE_EPISODE_DATASET_INCOMPLETE'
TABLES = ('paths', 'geometry', 'wait', 'supervision')
FLAGS = {'targets_generated': True, 'source_m1_prices_opened': True, 'tick_payloads_opened': True,
         'test_opened': False, 'holdout_opened': False, 'prospective_outcomes_opened': False,
         'ml_training_performed': False, 'orders_enabled': False, 'mt5_connected': False,
         'p2_runtime_accessed': False, 'model_ready': False, 'account_currency_pnl_calculated': False,
         'historical_broker_fill_rules_verified': False}


def build_tick_outcome_dataset(*, workspace, protocol_path, dataset_id, max_checkpoints=None, progress=None):
    workspace = workspace.resolve()
    validate_id(dataset_id)
    if max_checkpoints is not None and (type(max_checkpoints) is not int or max_checkpoints <= 0):
        raise ValueError('max_checkpoints must be positive')
    p = load_protocol(_contained(workspace/'data/research_protocols/xauusd/decision_episode_build', workspace/protocol_path))
    root = _contained(workspace/'data/normalized', workspace/OUTPUT)
    target = root/dataset_id
    if target.exists():
        raise FileExistsError('dataset ID exists; use inspect, not rebuild')
    if shutil.disk_usage(workspace).free < 2*1024**3:
        raise OSError('less than 2 GiB free; no build started')
    chunks = source_chunks(workspace, p)
    ticks = tick_chunks(workspace, p)
    cache = TickCache(ticks, progress)
    units = chunks[0][1]['symbol_specification']
    counts, reasons, events = Counter(), Counter(), Counter()
    examples, files = [], []
    root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix='.partial-tick-outcomes-', dir=root) as name:
        tmp = Path(name)
        handles, rows = {}, Counter()
        month = None

        def close_month():
            for table, handle in handles.items():
                handle.close()
                file = tmp/f'{month}.{table}.jsonl.gz'
                files.append({'path': file.name, 'table': table, 'rows': rows[table],
                              'bytes': file.stat().st_size, 'sha256': file_hash(file)})
            handles.clear()
            rows.clear()
            if progress and month:
                progress(f'wrote month={month} tick_checkpoints={counts["labeled_checkpoints"]}')
            if shutil.disk_usage(workspace).free < 512*1024**2:
                raise OSError('less than 512 MiB free; incomplete output not published')

        def write(table, row):
            if table not in handles:
                handles[table] = gzip.GzipFile(str(tmp/f'{month}.{table}.jsonl.gz'), 'wb', compresslevel=1, mtime=0)
            handles[table].write((json.dumps(row, separators=(',', ':'), allow_nan=False)+'\n').encode())
            rows[table] += 1
            counts[f'rows:{table}'] += 1

        try:
            bars = iter_bars(chunks, utc(p['specification']['cutoff_exclusive']), progress)
            for past, _ in iter_checkpoints(bars, counts):
                q = cache.at(ms(past[-1].end))
                if q is None:
                    counts['outside_bound_tick_chunk_ranges'] += 1
                    continue
                counts['checkpoints_in_tick_chunk_ranges'] += 1
                if max_checkpoints is not None and counts['labeled_checkpoints'] >= max_checkpoints:
                    continue
                result = label_tick_checkpoint(past, q, point=float(units['point']), tick_size=float(units['tick_size']))
                at = result['checkpoint_utc']
                if at[:7] != month:
                    close_month()
                    month = at[:7]
                common = {'checkpoint_id': _identity(at), 'checkpoint_utc': at, 'label_version': VERSION,
                          'fidelity': 'TICK_VERIFIED', 'role': 'DEVELOPMENT_LABEL_ONLY',
                          'reference_quote_at': result['reference_quote_at']}
                for side, labels in result['sides'].items():
                    base = {**common, 'side': side, 'entry_time': labels['entry_time']}
                    for table in ('paths', 'geometry', 'wait'):
                        write(table, {**base, 'outcomes': labels[table]})
                    sup = labels['supervision']
                    if sup['status'] != 'NOT_HOURLY_SEED':
                        write('supervision', {**base, 'episode_id': content_hash([common['checkpoint_id'], side, 'TICK_CANONICAL_STOP']), 'outcomes': sup})
                        counts['supervision_snapshots'] += len(sup['rows'])
                    if labels['entry_time'] is not None:
                        counts[f'{side}:entry_available'] += 1
                    for row in labels['paths']:
                        reasons[f'{side}:{row["horizon_minutes"]}:{row["censor_reason"] or "COMPLETE"}'] += 1
                    for row in labels['geometry']['rows']:
                        for zone in row['zones']:
                            e = zone['first_event']
                            events[f'{side}:{e.get("event") or e.get("censor_reason") or "NEITHER_WITHIN_WINDOW"}'] += 1
                    for row in labels['wait']['rows']:
                        events[f'wait:{side}:{row["probe_id"]}:{row["fill_or_expiry"]}'] += 1
                # First chronological example with a complete 2m path. Never
                # choose examples by profit, direction or winning geometry.
                if len(examples) < 2 and result['sides']['LONG']['paths'][0]['censor_reason'] is None:
                    examples.append({**common, 'long': result['sides']['LONG']['paths'][0],
                                     'short': result['sides']['SHORT']['paths'][0],
                                     'entry_time': result['sides']['LONG']['entry_time']})
                counts['labeled_checkpoints'] += 1
            cache.finish()
            close_month()
        finally:
            for handle in handles.values():
                handle.close()
        old = p['binding']['capacity_counts']
        if (counts['m1_bars'], counts['capacity_checkpoints'], counts['capacity_hourly']) != (old['m1_timestamps'], old['m5_checkpoints'], old['hourly_seeds']):
            raise ValueError('M1 capacity reconciliation failed')
        expected_ticks = sum(x[1]['quality']['tick_count'] for x in ticks)
        if cache.tick_count != expected_ticks or len(cache.loaded) != len(ticks):
            raise ValueError('tick counts/chunks do not reconcile')
        counts.update(tick_records=cache.tick_count, tick_chunks=len(cache.loaded))
        report = {'source': SOURCE, 'status': STATUS, 'dataset_id': dataset_id, 'counts': dict(counts),
                  'coverage': 'FULL_BOUND_TICK_SUBSET' if max_checkpoints is None else 'LIMITED_SMOKE_NOT_FULL_SUBSET',
                  'censor_counts': dict(reasons), 'event_counts': dict(events), 'first_complete_2m_examples': examples,
                  'invariant_failures': [], 'conclusion': 'QUOTE_SUPPORTED_LABELS_NOT_MODEL_OR_PROFITABILITY_EVIDENCE',
                  'next': 'PHASE_1_4_ASSEMBLY_CONTEXT_AND_WHOLE_EPISODE_ADMISSION', **FLAGS}
        _write_json(tmp/'quality_report.json', report)
        f = tmp/'quality_report.json'
        files.append({'path': f.name, 'bytes': f.stat().st_size, 'sha256': file_hash(f)})
        code = ('tick_outcome_dataset.py', 'tick_outcomes.py', 'tick_source.py', 'outcomes.py', 'outcome_dataset.py', 'chart_dataset.py', 'chart_features.py')
        manifest = {'source': SOURCE, 'status': STATUS, 'dataset_id': dataset_id,
                    'created_at': datetime.now(UTC).isoformat(), 'label_version': VERSION,
                    'rules': RULES, 'rules_sha256': content_hash(RULES), 'protocol_id': p['protocol_id'],
                    'protocol_sha256': p['protocol_sha256'], 'source_bindings': p['binding']['sources'],
                    'source_units': {k: float(units[k]) for k in ('point', 'tick_size')},
                    'code_sha256': {f: file_hash(Path(__file__).with_name(f)) for f in code},
                    'coverage': report['coverage'], 'files': files, **FLAGS}
        _write_json(tmp/'manifest.json', manifest)
        tmp.rename(target)
    return target


def inspect_tick_outcome_dataset(path, *, verify_shards=False):
    root = path.parent if path.name == 'manifest.json' else path
    m = read_metadata(_contained(root, root/'manifest.json'))[0]
    if (m.get('source'), m.get('status'), m.get('label_version')) != (SOURCE, STATUS, VERSION):
        raise ValueError('unsupported tick outcome artifact')
    if m.get('rules') != RULES or m.get('rules_sha256') != content_hash(RULES) or any(m.get(k) is not v for k, v in FLAGS.items()):
        raise ValueError('unsafe tick outcome rules/flags')
    names = [x['path'] for x in m['files']]
    if len(names) != len(set(names)) or 'quality_report.json' not in names:
        raise ValueError('invalid tick outcome inventory')
    report, counts = None, Counter()
    for record in m['files']:
        name = record['path']
        if Path(name).name != name or (name != 'quality_report.json' and not any(name.endswith(f'.{t}.jsonl.gz') for t in TABLES)):
            raise ValueError('unsafe tick outcome path')
        file = _contained(root, root/name)
        if file.stat().st_size != record['bytes'] or ((verify_shards or name == 'quality_report.json') and file_hash(file) != record['sha256']):
            raise ValueError('tick outcome file hash/size mismatch')
        if name == 'quality_report.json':
            report = read_metadata(file)[0]
        else:
            table = record.get('table')
            if table not in TABLES or not name.endswith(f'.{table}.jsonl.gz'):
                raise ValueError('tick outcome table mismatch')
            counts[f'rows:{table}'] += record['rows']
    if report is None or report.get('status') != STATUS or report.get('dataset_id') != m['dataset_id'] or report.get('coverage') != m['coverage']:
        raise ValueError('tick outcome report mismatch')
    if any(report.get(k) is not v for k, v in FLAGS.items()) or report['invariant_failures']:
        raise ValueError('unsafe tick outcome report')
    n = report['counts']['labeled_checkpoints']
    if any(counts[f'rows:{t}'] != 2*n for t in ('paths', 'geometry', 'wait')) or any(report['counts'].get(k, 0) != v for k, v in counts.items()):
        raise ValueError('tick outcome counts mismatch')
    return {'manifest': m, 'report': report, 'shard_hashes_verified': verify_shards}
