"""Confirm preceding explicit full-close instructions before a subsequent entry."""
from trading_app.p2.demo.management_execution import read
from trading_app.p2.demo.workflow_execution import context
from trading_app.p2.shadow.inputs import timestamp


def later_close_confirmed(controller, workflow, event, operation, saved, causal_sources, native):
    """Release only an unsent pre-fill close superseded by exact later closure."""
    if operation['reason'] != 'POSITION_OPENED_AFTER_INSTRUCTION':
        return False
    links = event['links']
    index = operation['index']
    if index >= len(links) or not links[index]['targets']:
        return False
    sources = {workflow.state['ideas'][idea]['source_key'] for idea in links[index]['targets']}
    from trading_app.p2.shadow.inputs import fingerprint
    expected_groups = {fingerprint(source) for source in sources}
    attempts = [a for a in native.values() if a['request']['signal_key'] in expected_groups]
    # Require every referenced group to be represented. Missing records and
    # missing positions never stand in for verified closure.
    if {a['request']['signal_key'] for a in attempts} != expected_groups:
        return False
    covered = set()
    for later in saved.values():
        if (later.get('source') not in causal_sources or
                timestamp(later['at']) <= timestamp(event['received_at'])):
            continue
        for item in later.get('plan', {}).get('operations', []):
            if item['operation']['action'] == 'CLOSE' and item['operation']['allocation'] == 'OPEN':
                covered.update(t['client_key'] for t in item['targets'])
    for attempt in attempts:
        if attempt['request']['client_key'] not in covered:
            return False
        evidence = controller.broker.evidence(attempt['request'])
        if evidence.get('status') != 'CLOSED' or evidence.get('history_verified') is not True:
            return False
    return True


def check(controller, row):
    """No close is inferred from an opposite entry; never retry an old close here.

    Only this provider/channel's recognized full closes are prerequisites. A TP1
    partial exit alone does not forbid independent concurrent entries. Bind the
    next complete entry after a close, within the existing source-age bound; an
    old rejected replacement must not poison every later independent idea.
    """
    # Only a close inside the existing source-age window can be a dependency.
    # Use the same intent parser as WorkflowLedger.apply. If any close could
    # qualify, retain the full causal replay and all its broker evidence checks.
    from trading_app.p2.signals.pipeline import observation_from_row
    from trading_app.p2.signals.workflow import understand
    current = row['observation']
    published = timestamp(current['published_at'])
    for prior in controller.journal.rows.values():
        obs = prior['observation']
        if (prior['provider_id'] != row['provider_id'] or obs['chat_id'] != current['chat_id']
                or obs['capture_mode'] != 'LIVE_CAPTURE' or not obs.get('published_at')):
            continue
        age = (published - timestamp(obs['published_at'])).total_seconds()
        if 0 <= age <= float(controller.settings.max_signal_age_seconds):
            intent = understand(observation_from_row(prior), prior['provider_id'])
            if any(operation.action == 'CLOSE' for operation in intent.operations):
                break
    else:
        return
    workflow, record = context(controller, row)
    management = read(controller.broker)
    saved = management['events']
    native = controller.broker.read()['attempts']
    flat_verified = None
    def closed_account():
        nonlocal flat_verified
        if flat_verified is None:
            # Missing positions alone are not proof. Every prior attempted order
            # must have verified closed history, and the broker must also be flat.
            flat_verified = bool(native) and all(
                (e := controller.broker.evidence(a['request'])).get('status') == 'CLOSED'
                and e.get('history_verified') is True for a in native.values())
            if flat_verified:
                snapshot = controller.broker.snapshot()
                flat_verified = not snapshot['positions'] and not snapshot['pending_orders']
        return flat_verified
    events=workflow.state['events']
    events=events[:events.index(record)+1]
    causal_sources = {row['key'].rsplit(':',1)[0]+':'+str(e['message_id']) for e in events}
    current_id=row['observation']['message_id']
    previous=[i for i,e in enumerate(events) if e['message_id']!=current_id
              and any(o['action']=='ENTRY' or
                      (o['action'] in ('PRECURSOR','ADD') and o.get('side') in ('BUY','SELL')
                       and not any(p['action']=='CLOSE' for p in e['intent']['operations']))
                      for o in e['intent']['operations'])]
    # A short OPEN/EXTRA is an entry boundary too. After one blocked replacement,
    # an older unresolved close must not poison every independent short call.
    for event in events[max(previous,default=-1)+1:]:
        sequence=any(o['action'] in ('ENTRY','PRECURSOR') for o in event['intent']['operations'])
        closes = [o for o in event['intent']['operations']
                  if o['action'] == 'CLOSE' and (sequence or o['allocation'] == 'OPEN')]
        if (not closes or timestamp(event['received_at']) < controller.started_at
                or event['capture_mode'] != 'LIVE_CAPTURE'):
            continue
        age=(timestamp(row['observation']['published_at'])-timestamp(event['source_at'])).total_seconds()
        if not 0<=age<=float(controller.settings.max_signal_age_seconds):continue
        # An identical delivery/edit is still the same instruction. Changed
        # wording/references cannot inherit a prior successful close verdict.
        from trading_app.p2.signals.management import conflicting_management_revision
        source_rows=[r for r in controller.journal.rows.values() if r['provider_id']==row['provider_id']
                     and r['key']==row['key'].rsplit(':',1)[0]+':'+str(event['message_id'])]
        if any(conflicting_management_revision(controller.journal,r) for r in source_rows):
            raise ValueError('P2_ENTRY_PRIOR_CLOSE_NOT_CONFIRMED')
        matches = [v for v in saved.values()
                   if v.get('source') == row['key'].rsplit(':',1)[0]+':'+str(event['message_id'])]
        if len(matches) != 1:
            raise ValueError('P2_ENTRY_PRIOR_CLOSE_NOT_CONFIRMED')
        operations = [op for op in matches[0].get('plan', {}).get('operations', [])
                      if op['operation']['action'] == 'CLOSE' and (sequence or op['operation']['allocation'] == 'OPEN')]
        if (not sequence and operations and all(not op['targets'] for op in operations)
                and closed_account()):
            # An unresolved, unsent standalone close cannot require closing a
            # position after all account exposure has independently been reconciled.
            # Compound close-then-entry and uncertain sends retain their checks.
            continue
        if len(operations) != len(closes) or any(
                not op['targets'] and op['reason'] not in ('NO_OWNED_OPEN_ALLOCATION','ALREADY_CLOSED')
                and not later_close_confirmed(controller, workflow, event, op, saved, causal_sources, native)
                for op in operations):
            raise ValueError('P2_ENTRY_PRIOR_CLOSE_NOT_CONFIRMED')
        for op in operations:
            for target, action_key in zip(op['targets'], op['action_keys'], strict=True):
                # A confirmed later HOLD can revoke an UNSENT conditional close.
                # It cannot forgive a failed/uncertain send or an unrelated HOLD.
                revoked = (matches[0].get('target_outcomes',{}).get(action_key)=='SUPERSEDED_BY_NEW_INSTRUCTION'
                           and action_key not in management['actions']
                           and any(e.get('source') in causal_sources and timestamp(e['at'])>=timestamp(matches[0]['at'])
                               and any(item['operation']['action']=='HOLD'
                                   and any(t['client_key']==target['client_key']
                                           and e.get('target_outcomes',{}).get(k)=='HOLD_RECORDED'
                                           for t,k in zip(item['targets'],item['action_keys'],strict=True))
                                   for item in e.get('plan',{}).get('operations',[]))
                               for e in saved.values()))
                if revoked:
                    continue
                attempt = native.get(target['client_key'])
                evidence = controller.broker.evidence(attempt['request']) if attempt else {}
                if evidence.get('status') != 'CLOSED' or evidence.get('history_verified') is not True:
                    raise ValueError('P2_ENTRY_PRIOR_CLOSE_NOT_CONFIRMED')
