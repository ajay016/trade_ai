"""Confirm preceding explicit full-close instructions before a subsequent entry."""
from trading_app.p2.demo.management_execution import read
from trading_app.p2.demo.workflow_execution import context
from trading_app.p2.shadow.inputs import timestamp


def check(controller, row):
    """No close is inferred from an opposite entry; never retry an old close here.

    Only this provider/channel's recognized full closes are prerequisites. A TP1
    partial exit alone does not forbid independent concurrent entries. Bind the
    next complete entry after a close, within the existing source-age bound; an
    old rejected replacement must not poison every later independent idea.
    """
    workflow, record = context(controller, row)
    saved = read(controller.broker)['events']
    native = controller.broker.read()['attempts']
    events=workflow.state['events']
    events=events[:events.index(record)+1]
    current_id=row['observation']['message_id']
    previous=[i for i,e in enumerate(events) if e['message_id']!=current_id
              and any(o['action']=='ENTRY' for o in e['intent']['operations'])]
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
        if len(operations) != len(closes) or any(not op['targets'] and op['reason']!='NO_OWNED_OPEN_ALLOCATION' for op in operations):
            raise ValueError('P2_ENTRY_PRIOR_CLOSE_NOT_CONFIRMED')
        for op in operations:
            for target in op['targets']:
                attempt = native.get(target['client_key'])
                evidence = controller.broker.evidence(attempt['request']) if attempt else {}
                if evidence.get('status') != 'CLOSED' or evidence.get('history_verified') is not True:
                    raise ValueError('P2_ENTRY_PRIOR_CLOSE_NOT_CONFIRMED')
