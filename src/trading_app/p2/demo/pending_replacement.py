"""Exact pending-pair replacement; no fallback to market or unrelated positions."""
from trading_app.p2.shadow.inputs import fingerprint, timestamp
from trading_app.p2.signals.parser import parse_observation
from trading_app.p2.signals.pipeline import observation_from_row
from trading_app.p2.signals.management import conflicting_management_revision


def cancel_target(controller, row, parsed):
    """A singular limit instruction can select exactly one owned, causal group."""
    obs = row['observation']
    matches = set()
    signals = controller.engine.read()['signals']
    for source in controller.journal.rows.values():
        if source['provider_id'] != row['provider_id'] or source['observation']['chat_id'] != obs['chat_id']:
            continue
        if parsed.get('reply_target_key') and source['key'] != parsed['reply_target_key']:
            continue
        record = signals.get(fingerprint(source['key']))
        if not record or record['state'] not in ('PENDING_PAIR', 'OPEN_PARTIAL', 'OPEN_PAIR'):
            continue
        legs = record['legs']
        if not legs or not all(leg['request'].get('entry_kind') == 'LIMIT'
                               and leg['request']['side'] == parsed['side'] for leg in legs):
            continue
        previous = source['observation']
        if (not previous.get('published_at') or previous['message_id'] >= obs['message_id']
                or timestamp(previous['published_at']) > timestamp(obs['published_at'])
                or timestamp(previous['observed_at']) > timestamp(obs['observed_at'])):
            continue
        if source['key'] in controller.journal.redactions or conflicting_management_revision(controller.journal, source):
            raise ValueError('P2_PENDING_CANCEL_SOURCE_CHANGED')
        if any(leg.get('status') == 'PENDING' for leg in legs):
            matches.add(source['key'])
    if len(matches) != 1:
        raise ValueError('P2_PENDING_CANCEL_TARGET_AMBIGUOUS' if matches else 'P2_DEMO_NO_UNFILLED_LINKED_PAIR')
    return matches.pop()


def target(controller, row):
    parsed = row['signal_parse']
    state = controller.engine.read()
    previous = state.get('pending_replacements', {}).get(fingerprint(row['key']))
    if previous:
        if previous['revision'] != row['revision']:
            raise ValueError('P2_PENDING_REPLACEMENT_REVISED')
        return previous['target']
    candidates = []
    reply = parsed.get('reply_target_key')
    for key, record in state['signals'].items():
        legs = record.get('legs', [])
        if record['state'] != 'PENDING_PAIR' or len(legs) != len(record.get('allocations', [1, 2])):
            continue
        if reply and fingerprint(reply) != key:
            continue
        if not reply and any(l['request']['side'] != parsed['side'] for l in legs):
            continue
        sources = [r for r in controller.journal.rows.values() if fingerprint(r['key']) == key]
        # Edited/deleted source rows remain a barrier, not a reason to select an
        # older surviving order. Cross-chat/provider replies cannot own targets.
        if len(sources) != 1:
            raise ValueError('P2_PENDING_REPLACEMENT_SOURCE_CHANGED')
        source = sources[0]
        if (source['provider_id'] != row['provider_id']
                or source['observation']['chat_id'] != row['observation']['chat_id']):
            continue
        if (timestamp(source['observation']['published_at']), source['observation']['message_id']) >= (
                timestamp(row['observation']['published_at']), row['observation']['message_id']):
            continue
        if any(l['request']['side'] != parsed['side'] for l in legs):
            raise ValueError('P2_PENDING_REPLACEMENT_SIDE_CONFLICT')
        candidates.append(key)
    if len(candidates) != 1:
        raise ValueError('P2_PENDING_REPLACEMENT_TARGET_AMBIGUOUS_OR_MISSING')
    return candidates[0]


def handle(controller, row):
    parsed = parse_observation(observation_from_row(row), row['provider_id'], row['revision']).to_dict()
    if parsed['status'] != 'PARSED' or parsed['action'] != 'REPLACE_PENDING':
        return False
    controller.journal.save_signal_parses({row['revision']: parsed})
    row = dict(row, signal_parse=parsed)
    try:
        if (timestamp(row['observation']['observed_at']) < controller.started_at
                or conflicting_management_revision(controller.journal, row)):
            raise ValueError('P2_PENDING_REPLACEMENT_REVISED_OR_PRE_SESSION')
        controller.guard()
        controller.reconcile()
        selected = target(controller, row)
        controller.arm()
        result = controller.engine.execute(row, controller.broker, controller.settings.digest,
                                           pending_target=selected)
        controller.record_decision(row, 'PENDING_REPLACEMENT_' + result['state'])
    except Exception as error:
        from trading_app.services.p2_demo_shadow import safe_code
        from trading_app.p2.shadow.quote_capture import AccountInfoUnavailable
        controller.record_decision(row, safe_code(error), error=error)
        if controller.engine.read()['halted']:
            controller.fail(error)
        elif isinstance(error, AccountInfoUnavailable):
            controller.pause_broker(error)
    finally:
        controller.broker.permit = None
    return True
