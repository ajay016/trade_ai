"""Resolve explicit entry context against verified owned groups, never guess a size."""
from trading_app.p2.demo.delivery import live_snapshot
from trading_app.p2.demo.workflow_binding import capture
from trading_app.p2.demo.workflow_execution import context
from trading_app.p2.shadow.inputs import fingerprint, timestamp
from trading_app.p2.signals.pipeline import observation_from_row
from trading_app.p2.signals.workflow import ENTRY_MARKER_SECONDS, entry_marker, entry_mode, is_entry_marker, understand


def direction_conflict(operations, side, role):
    """An opposite HOLD describes the retained parent, not the new hedge side."""
    for op in operations:
        if op['action'] in ('ENTRY', 'PRECURSOR', 'ADD') and op.get('side') not in (None, side):
            return True
        if role == 'HEDGE' and op['action'] == 'HOLD' and op.get('side') == side:
            return True
    return False


def possible_marker(journal, row):
    """Only an earlier causal marker inside the linkage window can require ownership resolution."""
    current = row['observation']
    source_at = max(timestamp(current['published_at']), timestamp(current.get('edited_at') or current['published_at']))
    observed_at = timestamp(current['observed_at'])
    for prior in journal.rows.values():
        obs = prior['observation']
        if (prior['provider_id'] != row['provider_id'] or obs['chat_id'] != current['chat_id']
                or not obs['published_at'] or timestamp(obs['observed_at']) > observed_at):
            continue
        at = max(timestamp(obs['published_at']), timestamp(obs.get('edited_at') or obs['published_at']))
        if 0 < (source_at - at).total_seconds() <= ENTRY_MARKER_SECONDS:
            intent = understand(observation_from_row(prior), prior['provider_id'])
            if any(is_entry_marker(op.action, op.condition) for op in intent.operations):
                return True
    return False


def resolve(controller, row):
    if not possible_marker(controller.journal, row):
        return None
    w,record=context(controller,row)
    events=[e for e in w.state['events'] if e is not record]
    at=timestamp(record['context_at']);mode=entry_mode(events,at)
    if mode=='INDEPENDENT_IDEA':return None
    b=controller.broker
    if getattr(b,'max_active_groups',1)<2 or not getattr(b,'linked_entries_enabled',False):
        raise ValueError('P2_WORKFLOW_HEDGE_NOT_ENABLED' if mode=='HEDGE_CANDIDATE' else 'P2_WORKFLOW_ADDON_NOT_ENABLED')
    b.concurrency_guard()
    marker=entry_marker(events,at)
    rows=[r for r in controller.journal.rows.values() if r['provider_id']==row['provider_id']
          and r['observation']['chat_id']==w.chat_id and r['observation']['message_id']==marker['message_id']]
    if len(rows)!=1:raise ValueError('P2_LINKED_ENTRY_CONTEXT_REVISED')
    source=rows[0];obs=source['observation']
    if (not live_snapshot(obs) or timestamp(obs['observed_at'])<controller.started_at
            or not 0<=(controller.clock()-timestamp(obs['published_at'])).total_seconds()<=300):
        raise ValueError('P2_LINKED_ENTRY_CONTEXT_NOT_FRESH')
    role='HEDGE' if mode=='HEDGE_CANDIDATE' else 'ADDON'
    side=row['signal_parse']['side']
    if direction_conflict(marker['intent']['operations'], side, role):
        raise ValueError('P2_LINKED_ENTRY_CONTEXT_DIRECTION')
    snapshot=capture(controller,w)
    candidates={a['idea_id'] for a in snapshot['allocations'] if a['state']=='OPEN' and not a.get('deleted_source')
                and (a['side']!=side if role=='HEDGE' else a['side']==side)}
    # An explicit reply overrides inference, even if its target is not owned/open.
    # Without a reply there must be precisely one eligible owned original group.
    for event in (observation_from_row(row),observation_from_row(source)):
        if event.reply_to_message_id is not None:
            targets,_=w._reply(event,at)
            candidates &= set(targets)
    engine=controller.engine.read()
    candidates={i for i in candidates if not engine['signals'].get(fingerprint(w.state['ideas'][i]['source_key']),{}).get('entry_lineage')}
    if len(candidates)!=1:raise ValueError('P2_LINKED_ENTRY_PARENT_AMBIGUOUS_OR_MISSING')
    idea=next(iter(candidates))
    return dict(role=role,parent=fingerprint(w.state['ideas'][idea]['source_key']),
                marker_revision=source['revision'],marker_message_id=marker['message_id'])
