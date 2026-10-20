"""Frozen availability-based partitions and path-censor diagnosis; no fitting/orders."""
from collections import Counter
from datetime import UTC, datetime
from html import escape
import json
from pathlib import Path

import numpy as np

from trading_app.p2.config import local_path
from trading_app.p2 import exit_capacity, prospective_dataset
from trading_app.p2.prospective_market import digest, OUTPUT as MARKET
from trading_app.p2.storage.journal import WriterLock, atomic_json, replace_with_retry

PROTOCOL = 'docs/p2_exit_activity_protocol.json'
OUTPUT = 'data/p2/reports/exit_activity'


def epoch(value):
    at = datetime.fromisoformat(value)
    if at.tzinfo is None:
        raise ValueError('P2_EXIT_ACTIVITY_TIMEZONE')
    return at.timestamp()


def partition(plan, pages):
    """Boundary selection cannot inspect prices, setups, features or labels."""
    start, end = epoch(plan['start']), epoch(plan['end'])
    cursor = start
    active = []
    for page in pages:
        a, b = epoch(page['start']), epoch(page['end'])
        rows = page['tick_rows']
        if (a != cursor or b != min(a+300, end) or b <= a
                or type(rows) is not int or rows < 0):
            raise ValueError('P2_EXIT_ACTIVITY_PAGE_SEQUENCE')
        if rows:
            active.append(a)
        cursor = b
    if cursor != end:
        raise ValueError('P2_EXIT_ACTIVITY_WINDOW_INCOMPLETE')
    if len(active) < 5:
        raise ValueError('P2_EXIT_ACTIVITY_INSUFFICIENT_ACTIVE_PAGES')
    # Round counts upward. Choose the first page of the next split, never scan
    # neighboring boundaries for a better result after labels become visible.
    cuts = [(len(active)*pct+99)//100 for pct in (60, 80)]
    bounds = [start, active[cuts[0]], active[cuts[1]], end]
    if not all(a < b for a,b in zip(bounds,bounds[1:])):
        raise ValueError('P2_EXIT_ACTIVITY_BOUNDARIES')
    return bounds


def first_defect(ticks, setup_epoch):
    """Mirror the existing exposed-prefix censor, reporting cause without repair."""
    if not len(ticks):
        return dict(reason='NO_TICK_COVERAGE')
    ts = ticks['time_msc']
    if np.any(np.diff(ts) < 0):
        return dict(reason='TIMESTAMP_REGRESSION')
    entry = int(np.searchsorted(ts, setup_epoch*1000+1000))
    if entry >= len(ts) or ts[entry] > setup_epoch*1000+3000:
        return dict(reason='NO_ENTRY_QUOTE')
    valid = np.isfinite(ticks['bid']) & np.isfinite(ticks['ask'])
    valid &= (ticks['bid'] > 0) & (ticks['ask'] >= ticks['bid'])
    candidates = [(int(i),'INVALID_QUOTE') for i in np.flatnonzero(~valid) if i >= entry]
    candidates += [(int(i+1),'GAP_OVER_5S') for i in np.flatnonzero(np.diff(ts)>5000) if i+1 >= entry]
    conflict = (np.diff(ts)==0) & ((np.diff(ticks['bid'])!=0) | (np.diff(ticks['ask'])!=0))
    candidates += [(int(i),'CONFLICTING_SAME_MILLISECOND') for i in np.flatnonzero(conflict) if i >= entry]
    if not candidates:
        return dict(reason='NO_PREFIX_DEFECT')
    index = min(i for i,_ in candidates)
    result = dict(reason='+'.join(sorted({why for i,why in candidates if i == index})),
                  first_unsafe_at_msc=int(ts[index]),
                  seconds_after_entry=(int(ts[index])-int(ts[entry]))/1000)
    if index and int(ts[index])-int(ts[index-1]) > 5000:
        result['gap_seconds'] = (int(ts[index])-int(ts[index-1]))/1000
    return result


def read_source(root):
    source = local_path(root, prospective_dataset.OUTPUT)
    key = json.loads((source/'report.json').read_bytes())['snapshot']
    if len(key)!=64 or any(c not in '0123456789abcdef' for c in key):
        raise ValueError('P2_EXIT_ACTIVITY_SNAPSHOT')
    folder = source/'snapshots'/key
    report = json.loads((folder/'report.json').read_bytes())
    names = {'episodes.jsonl','decisions.jsonl','outcomes.jsonl','source_prefix.json'}
    if set(report['outputs']) != names:
        raise ValueError('P2_EXIT_ACTIVITY_OUTPUTS')
    raw = {n:(folder/n).read_bytes() for n in names}
    if any(digest(raw[n])!=report['outputs'][n] for n in names):
        raise ValueError('P2_EXIT_ACTIVITY_SOURCE_CHANGED')
    prefix = json.loads(raw['source_prefix.json'])
    plan_raw = local_path(root, MARKET+'/plan.json').read_bytes()
    if digest(plan_raw)!=prefix['plan']:
        raise ValueError('P2_EXIT_ACTIVITY_PLAN_CHANGED')
    return key, report, raw, prefix, json.loads(plan_raw)


def render(report):
    rows = ''.join('<tr>'+''.join('<td>'+escape(str(row.get(k,0)))+'</td>' for k in
        ('split','phase','independent_episodes','resolved_episodes','minimum_resolved_episodes','shortfall'))+'</tr>'
        for row in report['stages'])
    return ('<!doctype html><meta charset="utf-8"><title>P2 exit activity and quality</title>'
        '<style>body{font:17px system-ui;max-width:1100px;margin:32px auto}td,th{padding:9px;border:1px solid #ddd}'
        'pre{white-space:pre-wrap}</style><h1>Exit ML: activity splits and missing outcomes</h1><p><b>'
        +escape(report['status'])+'</b></p><p>Broker-only setups, not VIP signals or account profit. '
        'Previously inspected development data. No model fits or orders; original v1 result preserved.</p>'
        '<table><tr><th>Split</th><th>Stage</th><th>Setups</th><th>Resolved</th><th>Floor</th><th>Shortfall</th></tr>'
        +rows+'</table><h2>Why original paths were censored</h2><pre>'
        +escape(json.dumps(report['censor_diagnosis'],indent=2))+'</pre><h2>Full evidence</h2><pre>'
        +escape(json.dumps(report,indent=2))+'</pre>')


def build(root):
    root = Path(root)
    protocol_raw = local_path(root,PROTOCOL).read_bytes()
    protocol = json.loads(protocol_raw)
    if (any(protocol[k] for k in ('training_enabled','orders_enabled','promotion_enabled'))
            or protocol['fractions_percent'] != [60,80] or protocol['page_seconds'] != 300
            or protocol['embargo_seconds'] != 3600 or protocol['reserved_horizon_seconds'] != 7203
            or protocol['partition_method'] != 'NONEMPTY_PAGE_COUNT_60_20_20'):
        raise ValueError('P2_EXIT_ACTIVITY_PROTOCOL')
    key, source_report, raw, prefix, plan = read_source(root)
    bounds = partition(plan,prefix['pages'])
    availability = [{k:p[k] for k in ('start','end','tick_rows')} for p in prefix['pages']]
    binding = dict(protocol=digest(protocol_raw),snapshot=key,plan=prefix['plan'],
                   availability=digest(json.dumps(availability,sort_keys=True).encode()),
                   boundaries=bounds)
    folder = local_path(root,OUTPUT)
    with WriterLock(local_path(root,'.secrets/p2/exit_activity.lock')):
        bound = folder/'binding.json'
        if bound.exists() and json.loads(bound.read_bytes()) != binding:
            raise ValueError('P2_EXIT_ACTIVITY_FROZEN_BINDING_CHANGED')
        # Publish the availability-only decision before reading any label values.
        atomic_json(bound,binding)
        episodes, decisions, outcomes = [[json.loads(line) for line in raw[n].splitlines()]
                                       for n in ('episodes.jsonl','decisions.jsonl','outcomes.jsonl')]
        source_report = dict(source_report,source_window_complete=True)
        result = exit_capacity.audit(plan,source_report,episodes,decisions,outcomes,protocol,boundaries=bounds)
        _, ticks, _, _, _ = prospective_dataset.load_pages(root,dict(
            pages=prefix['pages'],rows=sum(p['tick_rows'] for p in prefix['pages'])))
        diagnosis=[];causes=Counter()
        for row in episodes:
            if not row.get('quality',{}).get('CENSORED_PREFIX'):
                continue
            at=row['decision_epoch']*1000
            window=ticks[(ticks['time_msc']>=at)&(ticks['time_msc']<=at+7203000)]
            detail=dict(episode=row['episode'],**first_defect(window,row['decision_epoch']))
            diagnosis.append(detail);causes[detail['reason']]+=1
        coverage=[]
        for i, split in enumerate(exit_capacity.SPLITS):
            pages=[p for p in prefix['pages'] if bounds[i]<=epoch(p['start'])<bounds[i+1]]
            coverage.append(dict(split=split,queried_pages=len(pages),
                nonempty_pages=sum(p['tick_rows']>0 for p in pages),tick_rows=sum(p['tick_rows'] for p in pages)))
        result.update(protocol=protocol['version'],binding=binding,source_outputs=source_report['outputs'],
                      source_coverage=coverage,censor_diagnosis=dict(episodes=len(diagnosis),first_defect_counts=dict(causes)),
                      episode_diagnostics=diagnosis,untouched_evaluation=False,
                      next_step='REVIEW_CENSOR_CAUSES_AND_FREEZE_NEXT_DATA_BLOCK' if result['status']=='NOT_READY'
                      else 'REGISTER_BOUNDED_EXPLORATORY_EXPERIMENT')
        atomic_json(folder/'report.json',result)
        temp=folder/'index.tmp';temp.write_text(render(result),encoding='utf-8')
        replace_with_retry(temp,folder/'index.html')
    return result
