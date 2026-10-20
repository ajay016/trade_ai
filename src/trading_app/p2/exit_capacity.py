"""Outcome-blind capacity counts for the existing registered broker-only exit data."""
from collections import Counter, defaultdict
from datetime import UTC, datetime
from html import escape
import json
from pathlib import Path

from trading_app.p2.config import local_path
from trading_app.p2.prospective_dataset import OUTPUT as SOURCE
from trading_app.p2.prospective_market import digest
from trading_app.p2.storage.journal import WriterLock, atomic_json, replace_with_retry

OUTPUT='data/p2/reports/exit_capacity'
PROTOCOL='docs/p2_exit_capacity_protocol.json'
STAGES=('PRE_TP1','POST_TP1')
SPLITS=('train','validation','evaluation')


def audit(plan,report,episodes,decisions,outcomes,protocol,*,boundaries=None):
    start=datetime.fromisoformat(plan['start']).timestamp()
    end=datetime.fromisoformat(plan['end']).timestamp()
    bounds=boundaries if boundaries is not None else [start,start+(end-start)*.6,start+(end-start)*.8,end]
    if end<=start:raise ValueError('P2_EXIT_CAPACITY_WINDOW')
    if (len(bounds)!=4 or bounds[0]!=start or bounds[-1]!=end
            or not all(a<b for a,b in zip(bounds,bounds[1:]))):
        raise ValueError('P2_EXIT_CAPACITY_BOUNDARIES')
    groups={}; assignment={}; excluded=Counter()
    for episode in episodes:
        key=episode['episode'];at=episode['decision_epoch']
        if key in groups:raise ValueError('P2_EXIT_CAPACITY_DUPLICATE_EPISODE')
        if not start<=at<end:raise ValueError('P2_EXIT_CAPACITY_SETUP_OUTSIDE_WINDOW')
        groups[key]=episode
        split='PURGED'
        for i,name in enumerate(SPLITS):
            if bounds[i]+(3600 if i else 0)<=at and at+7203<bounds[i+1]:
                split=name;break
        assignment[key]=split
        if split=='PURGED':excluded['BOUNDARY_OR_EMBARGO']+=1
    labels={}
    for row in outcomes:
        if row['decision_id'] in labels:raise ValueError('P2_EXIT_CAPACITY_DUPLICATE_LABEL')
        labels[row['decision_id']]=row
    counts={s:{p:Counter() for p in STAGES} for s in SPLITS}
    known=defaultdict(set);all_groups=defaultdict(set);seen=set()
    for row in decisions:
        key=row['decision_id'];ep=row['episode'];phase=row['phase'];at=row['decision_at_msc']
        if key in seen or key not in labels or ep not in groups or phase not in STAGES:
            raise ValueError('P2_EXIT_CAPACITY_DECISION_SCHEMA')
        seen.add(key);label=labels[key];episode=groups[ep]
        if label['episode']!=ep:raise ValueError('P2_EXIT_CAPACITY_LABEL_JOIN')
        if (row.get('provenance')!='REGISTERED_WINDOW_RECONSTRUCTION_NOT_LIVE_DECISIONS'
                or row.get('live_receipt_parity') is not False
                or not episode['decision_epoch']*1000<=at<(episode['decision_epoch']+7203)*1000
                or not 0<=at-row['last_quote_at_msc']<=2000
                or not 0<=at-row['feature_bar_closed_epoch']*1000<60000):
            raise ValueError('P2_EXIT_CAPACITY_CAUSALITY')
        # Availability alone enters this audit. Advantage sign/value never
        # influences split assignment, admission or the capacity conclusion.
        resolved=label['status']=='GROSS_PROXY_RESOLVED'
        if label['status'] not in {'GROSS_PROXY_RESOLVED','CENSORED_BRANCH'}:
            raise ValueError('P2_EXIT_CAPACITY_LABEL_STATUS')
        if (label.get('close_minus_hold_atr') is not None)!=resolved:
            raise ValueError('P2_EXIT_CAPACITY_LABEL_AVAILABILITY')
        last=label.get('outcome_end_msc')
        if resolved and (last is None or not at<=last<=(episode['decision_epoch']+7203)*1000):
            raise ValueError('P2_EXIT_CAPACITY_OUTCOME_HORIZON')
        if not resolved and last is not None:raise ValueError('P2_EXIT_CAPACITY_CENSOR_SCHEMA')
        split=assignment[ep]
        if split=='PURGED':
            excluded['PURGED_DECISION_ROWS']+=1;continue
        counts[split][phase]['decision_rows']+=1
        counts[split][phase]['resolved_rows' if resolved else 'censored_rows']+=1
        all_groups[split,phase].add(ep)
        if resolved:known[split,phase].add(ep)
    if seen!=set(labels):raise ValueError('P2_EXIT_CAPACITY_ORPHAN_LABEL')
    missing=[];table=[]
    for split in SPLITS:
        for phase in STAGES:
            minimum=protocol['minimum_resolved_episodes_per_stage'][split]
            n=len(known[split,phase])
            table.append(dict(split=split,phase=phase,**dict(counts[split][phase]),
                independent_episodes=len(all_groups[split,phase]),resolved_episodes=n,
                minimum_resolved_episodes=minimum,shortfall=max(0,minimum-n)))
            if n<minimum:missing.append(f'{split}:{phase}:{n}/{minimum}')
    reasons=[]
    if not report.get('source_window_complete'):reasons.append('REGISTERED_WINDOW_NOT_FULLY_QUERIED')
    alignment=report.get('alignment',{})
    if alignment.get('status')!='SAMPLED_RELATIVE_ALIGNMENT' or (alignment.get('best') or {}).get('offset_minutes')!=0:
        reasons.append('RELATIVE_ALIGNMENT_UNRESOLVED')
    if missing:reasons.append('INSUFFICIENT_INDEPENDENT_RESOLVED_EPISODES')
    return dict(status='NOT_READY' if reasons else 'EXPLORATORY_CAPACITY_AVAILABLE',
        generated_at=datetime.now(UTC).isoformat(),window_start=plan['start'],window_end=plan['end'],
        partition_boundaries_utc=[datetime.fromtimestamp(x,UTC).isoformat() for x in bounds],
        selected_episodes=len(episodes),episode_statuses=dict(Counter(e['status'] for e in episodes)),
        split_episode_counts=dict(Counter(assignment.values())),decision_rows=len(decisions),
        exclusions=dict(excluded),stages=table,shortfalls=missing,reasons=reasons,
        orders_sent=0,training_fits=0,training_ready=False,execution_eligible=False,
        limits=['Capacity only, not model performance or trading profit.',
                'Gross proxy, unverified net costs/broker acceptance; absolute UTC not established.',
                'Unknown outcomes excluded explicitly; resolved subset may be selected.',
                'Previously inspected prefixes are not untouched test evidence.',
                'A completed page query can contain empty pages and censored episodes.',
                'No repeat tuning of the closed four-fit experiment or automatic model promotion.'])


def render(report):
    rows=''.join('<tr>'+''.join('<td>'+escape(str(row.get(k,0)))+'</td>' for k in
        ('split','phase','decision_rows','independent_episodes','resolved_episodes',
         'minimum_resolved_episodes','shortfall'))+'</tr>' for row in report['stages'])
    return ('<!doctype html><meta charset="utf-8"><title>P2 exit ML data capacity</title>'
        '<style>body{font:17px system-ui;max-width:1100px;margin:32px auto}td,th{padding:9px;border:1px solid #ddd}pre{white-space:pre-wrap}</style>'
        '<h1>Exit ML data capacity</h1><p><strong>'+escape(report['status'])+'</strong></p>'
        '<p>Independent broker-only setups. Rows from the same setup are not independent trades. '
        'Zero training fits and orders. This page measures available evidence, not profit.</p>'
        '<table><tr><th>Split</th><th>Stage</th><th>Rows</th><th>Setups</th><th>Resolved setups</th>'
        '<th>Exploratory floor</th><th>Shortfall</th></tr>'+rows+'</table>'
        '<h2>Source coverage by calendar split</h2><p>Empty pages may include closures; '
        'calendar splits need not contain equal amounts of trading activity. '
        'Boundaries are not moved after viewing outcomes to manufacture a pass.</p>'
        '<pre>'+escape(json.dumps(report,indent=2))+'</pre>')


def build(root):
    root=Path(root);source=local_path(root,SOURCE);protocol_raw=local_path(root,PROTOCOL).read_bytes()
    protocol=json.loads(protocol_raw)
    if any(protocol[k] for k in ('training_enabled','orders_enabled','promotion_enabled')):
        raise ValueError('P2_EXIT_CAPACITY_RESEARCH_ONLY')
    latest=json.loads((source/'report.json').read_bytes())
    key=latest['snapshot']
    if len(key)!=64 or any(c not in '0123456789abcdef' for c in key):
        raise ValueError('P2_EXIT_CAPACITY_SNAPSHOT')
    snapshot=source/'snapshots'/key
    report=json.loads((snapshot/'report.json').read_bytes())
    if set(report['outputs'])!={'decisions.jsonl','outcomes.jsonl','episodes.jsonl','source_prefix.json'}:
        raise ValueError('P2_EXIT_CAPACITY_OUTPUTS')
    raw={name:(snapshot/name).read_bytes() for name in report['outputs']}
    if any(digest(value)!=report['outputs'][name] for name,value in raw.items()):
        raise ValueError('P2_EXIT_CAPACITY_SOURCE_CHANGED')
    prefix=json.loads(raw['source_prefix.json'])
    plan_raw=local_path(root,'data/p2/market/prospective_exit_v1/plan.json').read_bytes()
    if digest(plan_raw)!=prefix['plan']:raise ValueError('P2_EXIT_CAPACITY_PLAN_CHANGED')
    plan=json.loads(plan_raw)
    report['source_window_complete']=bool(prefix['pages'] and prefix['pages'][-1]['end']==plan['end'])
    result=audit(plan,report,*[[json.loads(line) for line in raw[name].splitlines()] for name in
        ('episodes.jsonl','decisions.jsonl','outcomes.jsonl')],protocol)
    bounds=[datetime.fromisoformat(v) for v in result['partition_boundaries_utc']]
    coverage=[]
    for i,split in enumerate(SPLITS):
        pages=[p for p in prefix['pages'] if bounds[i]<=datetime.fromisoformat(p['start'])<bounds[i+1]]
        coverage.append(dict(split=split,start=bounds[i].isoformat(),end=bounds[i+1].isoformat(),
            queried_pages=len(pages),nonempty_pages=sum(p['tick_rows']>0 for p in pages),
            tick_rows=sum(p['tick_rows'] for p in pages)))
    quality=Counter()
    for line in raw['episodes.jsonl'].splitlines():quality.update(json.loads(line).get('quality',{}))
    result.update(source_coverage=coverage,episode_quality_counts=dict(quality))
    result.update(snapshot=key,protocol_digest=digest(protocol_raw),source_outputs=report['outputs'])
    folder=local_path(root,OUTPUT)
    with WriterLock(local_path(root,'.secrets/p2/exit_capacity.lock')):
        atomic_json(folder/'report.json',result)
        temp=folder/'index.tmp';temp.write_text(render(result),encoding='utf-8')
        replace_with_retry(temp,folder/'index.html')
    return result
