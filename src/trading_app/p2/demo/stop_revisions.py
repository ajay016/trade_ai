"""Price-only Telegram edits of already confirmed stop instructions."""
from dataclasses import asdict
from decimal import Decimal

from trading_app.p2.shadow.inputs import fingerprint, timestamp
from trading_app.p2.signals.management import management_event_id
from trading_app.p2.signals.pipeline import observation_from_row
from trading_app.p2.signals.workflow import understand
from .delivery import live_snapshot
from .management_execution import broker_price
from .workflow_binding import bind


def stop_operation(row):
    event = observation_from_row(row)
    intent = understand(event, row['provider_id'])
    if (intent.status != 'INTERPRETED' or len(intent.operations) != 1
            or len(intent.evidence) != 1 or event.media_kind or event.grouped_id):
        return None
    op = intent.operations[0]
    if op.action == 'AMEND_SL' and op.price and not op.condition:
        return asdict(op)
    return None


def prior_stop(controller, row, state, version, op):
    """Require an uninterrupted sequence of confirmed instructions or identical repeats."""
    obs = row['observation']
    observed = timestamp(obs['observed_at'])
    edited = timestamp(obs['edited_at'])
    if not 0 <= (observed - edited).total_seconds() < float(controller.settings.max_processing_age_seconds):
        raise ValueError('P2_STOP_EDIT_STALE')
    rows = [r for r in controller.journal.rows.values() if r['key'] == row['key']
            and r['revision'] != row['revision']]
    latest = None
    last_price = None
    last_time = None
    for old in sorted(rows, key=lambda r: timestamp(r['observation']['observed_at'])):
        prev = old['observation']
        if (old['provider_id'] != row['provider_id'] or not live_snapshot(prev)
                or any(prev.get(k) != obs.get(k) for k in ('published_at', 'reply_to_message_id',
                                                           'reply_to_chat_id', 'chat_id', 'message_id'))):
            raise ValueError('P2_STOP_EDIT_CONTEXT_CHANGED')
        at = timestamp(prev.get('edited_at') or prev['published_at'])
        before = stop_operation(old)
        if not before or dict(before, price=op['price']) != op:
            raise ValueError('P2_STOP_EDIT_SCOPE_CHANGED')
        price = Decimal(before['price'])
        if (timestamp(prev['observed_at']) > observed or at > edited
                or (last_time and (at < last_time or (at == last_time and price != last_price)))):
            raise ValueError('P2_STOP_EDIT_OUT_OF_ORDER')
        last_time = at
        if last_price == price:
            continue
        key = management_event_id(observation_from_row(old))
        saved = state['events'].get(key, {})
        plan = saved.get('plan', {})
        items = plan.get('operations', [])
        if (saved.get('status') != 'PROCESSED' or saved.get('workflow_version') != version
                or saved.get('source') != row['key'] or saved.get('revision') != old['revision']
                or saved.get('session_started_at') != controller.started_at.isoformat()
                or plan.get('account_key') != state['account_key'] or plan.get('settings_digest') != state['settings_digest']
                or plan.get('corrects_event') != latest or len(items) != 1 or items[0]['operation'] != before):
            raise ValueError('P2_STOP_EDIT_NO_CONFIRMED_SOURCE')
        latest, last_price = key, price
    if not latest or last_price == Decimal(op['price']):
        raise ValueError('P2_STOP_EDIT_DUPLICATE')
    if edited <= last_time:
        raise ValueError('P2_STOP_EDIT_OUT_OF_ORDER')
    return latest, sorted(r['revision'] for r in rows)


def correction_plan(controller, row, workflow, record, snapshot, state, event_key, version):
    """Recheck live allocations against the previous immutable plan; never resolve a new parent."""
    op = stop_operation(row)
    if not op or not live_snapshot(row['observation']) or not row['observation'].get('edited_at'):
        raise ValueError('P2_STOP_EDIT_INVALID')
    prior_key, verified = prior_stop(controller, row, state, version, op)
    saved = state['events'][prior_key]
    old = saved['plan']['operations'][0]
    link = dict(operation=op, reason='CONFIRMED_STOP_CORRECTION',
                targets=sorted({t['idea_id'] for t in old['targets']}))
    plan = bind(workflow, record, snapshot, controller.settings, controller.clock(), stop_correction=link)
    if plan['status'] != 'REVIEWED':
        raise ValueError('P2_STOP_EDIT_EXPIRED')
    item, = plan['operations']
    previous = {t['client_key']: (t, k) for t, k in zip(old['targets'], old['action_keys'], strict=True)}
    if not previous or set(previous) != {t['client_key'] for t in item['targets']}:
        raise ValueError('P2_STOP_EDIT_TARGET_CHANGED')
    keys = []
    for target in item['targets']:
        client = target['client_key']
        frozen, key = previous[client]
        action = state['actions'].get(key, {})
        if (any(target.get(k) != frozen.get(k) for k in (
                'source_key', 'request_digest', 'position_id', 'ticket', 'entry', 'volume', 'allocation',
                'side', 'symbol', 'opened_at', 'provider_target', 'deleted_source'))
                or target['deleted_source'] or action.get('client_key') != client
                or saved['target_outcomes'].get(key) not in ('CONFIRMED', 'ALREADY_PROTECTED')
                or action.get('status') != saved['target_outcomes'][key]
                or any(a['client_key'] == client and a['sequence'] > action['sequence']
                       for a in state['actions'].values())):
            raise ValueError('P2_STOP_EDIT_TARGET_CHANGED')
        # Verify the entire group before sending the first leg. Native
        # preflight checks again if protection changes while we dispatch.
        spec = controller.broker.source.module.symbol_info(target['symbol'])
        step = getattr(spec, 'trade_tick_size', 0) or getattr(spec, 'point', 0)
        if any(broker_price(target[k], step) != Decimal(action['protection'][k]) for k in ('sl', 'tp')):
            raise ValueError('P2_STOP_EDIT_TARGET_CHANGED')
        target['prior_protection'] = action['protection']
        keys.append(fingerprint([key, event_key, 'STOP_CORRECTION']))
    item['action_keys'] = keys
    plan['corrects_event'] = prior_key
    # A pending, provably unsent leg can retry despite the earlier price.
    # A new change, tombstone, or loss of the original proof cancels it.
    plan['verified_stop_history'] = verified
    return plan
