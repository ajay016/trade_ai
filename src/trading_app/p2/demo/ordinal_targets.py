"""Resolve 'first' from causal channel entries and verified overlap history.

Never renumber surviving positions. A closed/skipped first idea remains first
until the preceding same-side trading episode is proven finished.
"""
from trading_app.p2.shadow.inputs import fingerprint, timestamp
from trading_app.p2.signals.pipeline import observation_from_row


def first_target(controller, workflow, snapshot, row, side):
    opened={a['idea_id'] for a in snapshot['allocations'] if a['side']==side and a['state']=='OPEN'}
    if not opened:return None,'ORDINAL_NO_OPEN_GROUP'
    source={fingerprint(r['key']):r for r in controller.journal.rows.values()
            if r['provider_id']==workflow.provider and r['observation']['chat_id']==workflow.chat_id}
    intervals={}
    for attempt in controller.broker.read()['attempts'].values():
        request=attempt['request']
        if request['side']!=side:continue
        evidence=attempt.get('evidence',{})
        if evidence.get('status') in ('CANCELED','EXPIRED','REJECTED'):continue
        original=source.get(request['signal_key'])
        # Missing/deleted history cannot supply a trustworthy ordinal boundary.
        if not original:return None,'ORDINAL_SOURCE_HISTORY_UNAVAILABLE'
        mid=str(original['observation']['message_id'])
        fill=(evidence.get('fill') or {}).get('at')
        close=(evidence.get('close') or {}).get('at')
        if evidence.get('status') not in ('FILLED','CLOSED') or not fill:
            return None,'ORDINAL_CHRONOLOGY_UNVERIFIED'
        if evidence['status']=='CLOSED' and (not evidence.get('history_verified') or not close):
            return None,'ORDINAL_CHRONOLOGY_UNVERIFIED'
        # A resting LIMIT belongs to its source sequence before it fills.
        # Using fill time alone could falsely declare an intervening flat gap.
        start=min(timestamp(fill),timestamp(original['observation']['published_at']))
        end=timestamp(close) if evidence['status']=='CLOSED' else None
        if end is not None and end<start:return None,'ORDINAL_CHRONOLOGY_UNVERIFIED'
        old=intervals.get(mid)
        intervals[mid]=(min(start,old[0]),None if end is None or old[1] is None else max(end,old[1])) if old else (start,end)
    if not opened<=intervals.keys():return None,'ORDINAL_CHRONOLOGY_UNVERIFIED'
    start=min(intervals[mid][0] for mid in opened)
    # Include already closed groups that overlapped a surviving group, including
    # transitive overlaps. Closing the original must never promote the next one.
    while True:
        earlier=[s for s,e in intervals.values() if s<start and (e is None or e>=start)]
        if not earlier:break
        start=min(earlier)
    preceding=[e for s,e in intervals.values() if e is not None and e<start]
    boundary=max(preceding) if preceding else None
    boundary_mid=max((int(mid) for mid,(_,end) in intervals.items()
                      if boundary is not None and end is not None and end<=boundary),default=0)
    prefix=f'telegram-mtproto:{workflow.chat_id}:'
    if any(key.startswith(prefix) and key[len(prefix):].isdigit()
           and boundary_mid<int(key[len(prefix):])<row['observation']['message_id']
           and proof.get('reason')=='TELEGRAM_DELETE_NOTICE'
           for key,proof in controller.journal.redactions.items()):
        return None,'ORDINAL_REMOVED_SOURCE_BARRIER'
    candidates=[]
    for event in workflow.state['events']:
        if event['message_id']==row['observation']['message_id']:continue
        at=timestamp(event['source_at'])
        if boundary is not None and at<=boundary:continue
        ops=event['intent']['operations']
        if not any(o['action'] in ('ENTRY','PRECURSOR','ADD','HEDGE') and o.get('side')==side for o in ops):continue
        mid=str(event['message_id']);node=workflow.state['nodes'].get(mid,{})
        if node.get('invalidated'):return None,'ORDINAL_SOURCE_REVISED'
        targets=node.get('targets',[])
        if len(targets)==1 and targets[0]!=mid:continue  # Later details alias the original call.
        candidates.append((at,event['message_id'],mid))
    if not candidates:return None,'ORDINAL_SOURCE_HISTORY_UNAVAILABLE'
    for original in source.values():
        obs=original['observation'];parsed=original.get('signal_parse') or {}
        if (parsed.get('reason')=='INVALID_PRICE_GEOMETRY'
                and (boundary is None or timestamp(obs['published_at'])>boundary)
                and obs['message_id']<row['observation']['message_id']):
            return None,'ORDINAL_REJECTED_CONTRACT_BARRIER'
    target=min(candidates)[2]
    # An unsent/skipped first source blocks rather than falling through to a fill.
    if target not in workflow.state['ideas']:return None,'ORDINAL_FIRST_NOT_OWNED'
    event=observation_from_row(row)
    if event.reply_to_message_id is not None:
        targets,_=workflow._reply(event,timestamp(record_time(row)))
        if targets!=[target]:return None,'ORDINAL_REPLY_CONFLICT'
    return target,'FIRST_CAUSAL_COHORT_ENTRY'


def record_time(row):
    obs=row['observation']
    return obs.get('edited_at') or obs['published_at']


def qualify(controller, workflow, record, snapshot, row):
    for link in record['links']:
        if link['operation'].get('condition')!='FIRST_ENTRY_AT_OR_BETTER':continue
        target,reason=first_target(controller,workflow,snapshot,row,link['operation']['side'])
        link.update(targets=[target] if target else [],reason=reason,ordinal_reference='FIRST')
        # Preserve the existing fill-price-or-better condition and deadline.
        link['operation']['condition']='ENTRY_AT_OR_BETTER'
