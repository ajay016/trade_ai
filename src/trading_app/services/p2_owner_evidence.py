"""Bounded source evidence for the local owner. Never instantiate a journal writer."""
from datetime import UTC, datetime, timedelta

from trading_app.p2.config import load_retention_days
from trading_app.p2.demo.signal_audit import signal_detail
from trading_app.p2.demo.management_audit import summarize as management_summary
from trading_app.p2.shadow.inputs import timestamp
from trading_app.p2.signals.parser import parse_observation
from trading_app.p2.signals.pipeline import observation_from_row
from trading_app.services.p2_day_audit import snapshot
from trading_app.services.p2_demo_acceptance import read_json
from trading_app.services.p2_demo_run import paths


def version(path):
    if not path.exists():
        return None
    stat = path.stat()
    if stat.st_size > 32_000_000:
        raise ValueError('EVIDENCE_SIZE_LIMIT')
    return stat.st_size, stat.st_mtime_ns


def evidence(root, search, page, *, coverage=False):
    if len(search)>32 or page<1 or page>100000:
        raise ValueError('INVALID_EVIDENCE_QUERY')
    journal=root/'data/p2/raw/journal.jsonl'
    files=paths(root)
    management=files['ledger'].with_name('native.management.json')
    sources=[journal,files['engine'],files['ledger'],management]
    before=[version(p) for p in sources]
    days=load_retention_days(root)
    rows=snapshot(journal)[0] if before[0] else {}
    instant=datetime.now(UTC)
    cutoff=instant-timedelta(days=days)
    selected=[]
    dates={}
    for row in rows.values():
        obs=row['observation']
        if not cutoff<=timestamp(obs['observed_at'])<=instant:
            continue
        day=timestamp(obs['observed_at']).astimezone(UTC).date().isoformat()
        dates[day]=dates.get(day,0)+1
        if search and search not in (str(obs['message_id']),day):
            continue
        selected.append(row)
    selected.sort(key=lambda r:(r['observation']['observed_at'],r['revision']),reverse=True)
    engine,native,managed=(read_json(p) for p in sources[1:])
    if coverage:
        summary=daily_coverage(selected,engine,native,managed,instant)
        if before!=[version(p) for p in sources]:
            raise ValueError('EVIDENCE_CHANGED_REFRESH')
        archive=read_json(root/'data/p2/reports/eight_day_audit/summary.json')
        previous=[{k:r.get(k) for k in ('date','messages','actionable','live_actionable','no_live_actionable')}
                  for r in archive.get('days',[])]
        return dict(days=summary,previous_days=previous,retention_days=days)
    audit=management_summary(rows,native,engine,managed,{},now=instant,retention_days=days) if managed else {}
    instructions={r['revision']:r for r in audit.get('instructions',[])}
    actions={a['action_id']:a for a in audit.get('actions',[])}
    items=[]
    for row in selected[(page-1)*10:page*10]:
        obs=row['observation']
        parsed=parse_observation(observation_from_row(row),row['provider_id'],row['revision'])
        detail=signal_detail(row,parsed,engine,native,instant)
        instruction=instructions.get(row['revision'],{})
        items.append(dict(id=obs['message_id'], published=obs.get('published_at'), capture=obs['capture_mode'],
            kind=obs['kind'], text=(obs.get('text') or obs.get('caption') or '')[:4096],
            action=parsed.action, outcome=detail['outcome'], reason=(row.get('demo_decision') or {}).get('parse_reason'),
            explanation=detail['explanation'], legs=detail['legs'], management=instruction.get('link_status'),
            targets=instruction.get('workflow_outcomes',[]),
            checked_actions=[actions[key] for key in instruction.get('action_ids',[]) if key in actions]))
    if before!=[version(p) for p in sources]:
        raise ValueError('EVIDENCE_CHANGED_REFRESH')
    return dict(items=items, total=len(selected), page=page, pages=max(1,(len(selected)+9)//10),
                retention_days=days, retained_dates=sorted(dates.items(),reverse=True))


def daily_coverage(rows, engine, native, managed, instant):
    # One original receipt per message; edits never turn a history-only entry into a live one.
    originals={}
    for row in rows:
        obs=row['observation']
        priority=(not (obs['kind']=='NEW' and obs['capture_mode']=='LIVE_CAPTURE'), obs['observed_at'])
        if row['key'] not in originals or priority < originals[row['key']][0]:
            originals[row['key']]=(priority,row)
    groups={}
    events={e['revision'] for e in managed.get('events',{}).values() if e.get('revision')}
    for priority,row in originals.values():
        obs=row['observation']
        day=timestamp(obs.get('published_at') or obs['observed_at']).astimezone(UTC).date().isoformat()
        group=groups.setdefault(day,dict(day=day,messages=0,live=0,decisions=0,management=0,entry_evidence=0,delays=[]))
        group['messages']+=1
        group['live']+=int(not priority[0])
        group['decisions']+=int(bool(row.get('demo_decision')))
        group['management']+=int(row['revision'] in events)
        parsed=parse_observation(observation_from_row(row),row['provider_id'],row['revision'])
        detail=signal_detail(row,parsed,engine,native,instant)
        attempts=[timestamp(leg['attempted_at']) for leg in detail['legs'] if leg.get('attempted_at')]
        if attempts:
            group['entry_evidence']+=1
            delay=(min(attempts)-timestamp(obs['observed_at'])).total_seconds()
            if not priority[0] and delay>=0 and row.get('demo_decision'):
                group['delays'].append(delay)
    for group in groups.values():
        delays=sorted(group.pop('delays'))
        group['timed_entries']=len(delays)
        group['max_receipt_to_attempt_s']=round(max(delays),2) if delays else None
    return sorted(groups.values(),key=lambda row:row['day'],reverse=True)
