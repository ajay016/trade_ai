"""Short-call entries and durable detail aliases; all sends use the native guards."""
from datetime import timedelta
from dataclasses import replace
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR
import json
from time import perf_counter_ns

from trading_app.p2.demo.delivery import delivery_blocker
from trading_app.p2.demo.engine import allocation_targets, candidate, plans
from trading_app.p2.shadow.inputs import fingerprint, number, timestamp
from trading_app.p2.signals.management import conflicting_management_revision
from trading_app.p2.signals.parser import PARSER_VERSION, parse_observation
from trading_app.p2.signals.pipeline import observation_from_row
from trading_app.p2.signals.workflow import understand
from trading_app.p2.storage.journal import atomic_json
from trading_app.p2.demo.equity_sizing import PRICE_POLICIES
from trading_app.p2.demo.stop_distance import POLICY as DISTANCE_RISK, select as select_stop
from trading_app.p2.demo.equity_stop import POLICY as EQUITY_STOP, management_stop

VERSION = 'PROVISIONAL_ENTRY_1'
# Protection details for an executed short call can legitimately arrive later
# than an add-on. Never implicitly tie a fresh full contract to it indefinitely.
EXECUTED_DETAILS_WINDOW = timedelta(minutes=30)


def preceding_stop(row, intent=None):
    """Only the reviewed immediate SL + new directional entry combination."""
    if intent is None:
        intent = understand(observation_from_row(row), row['provider_id'])
    if intent.reason == 'STOP_THEN_ADD':
        return True
    ops = [o for o in intent.operations if o.action != 'SIZE']
    return (intent.status == 'INTERPRETED' and len(ops) == 2
            and ops[0].action == 'AMEND_SL' and ops[0].condition is None
            and ops[1].action == 'PRECURSOR' and ops[1].price is not None
            and ops[1].side in ('BUY', 'SELL'))


def short_call(row, intent=None):
    if intent is None:
        intent = understand(observation_from_row(row), row['provider_id'])
    ops = [o for o in intent.operations if o.action != 'SIZE']
    if intent.status != 'INTERPRETED':
        return None
    if preceding_stop(row, intent):
        return ops[1]
    if intent.reason == 'CLOSE_THEN_SHORT_CALL':
        return ops[1]
    # A hedge is an explicit new direction plus retained opposite exposure.
    # Do not strip closes, conditions or arbitrary management clauses to enter.
    entries = [o for o in ops if o.action in ('PRECURSOR','ADD') and o.side in ('BUY', 'SELL')]
    if len(entries) == 1:
        entry = entries[0]
        markers = [o for o in ops if o.action == 'HEDGE']
        holds = [o for o in ops if o.action == 'HOLD']
        explicit = len(markers) == 1 or entry.condition == 'HEDGE_MISSING_COMPLETE_CONTRACT'
        if (explicit and len(markers) <= 1 and len(holds) <= 1
                and len(ops) == 1 + len(markers) + len(holds)
                and all(o.scope == 'SIDE' and o.side in ('BUY', 'SELL')
                        and o.side != entry.side and o.condition is None for o in holds)):
            return replace(entry, action='HEDGE')
    if (len(ops) == 1
            and ops[0].action in ('PRECURSOR', 'ADD') and ops[0].side in ('BUY', 'SELL')
            and ops[0].condition not in ('HEDGE_MISSING_COMPLETE_CONTRACT', 'UNSPECIFIED_RISK_REDUCTION')):
        return ops[0]
    return None


def fresh(controller, row):
    blocker = delivery_blocker(controller.journal, row, controller.started_at)
    if blocker:
        raise ValueError('P2_PROVISIONAL_' + blocker)
    if conflicting_management_revision(controller.journal, row):
        raise ValueError('P2_PROVISIONAL_SOURCE_CHANGED')
    obs = row['observation']
    if timestamp(obs['observed_at']) < controller.started_at:
        raise ValueError('P2_PROVISIONAL_PRE_SESSION')
    for field, limit in (('published_at', controller.settings.max_signal_age_seconds),
                         ('observed_at', controller.settings.max_processing_age_seconds)):
        if not 0 <= (controller.clock()-timestamp(obs[field])).total_seconds() <= float(limit):
            raise ValueError('P2_PROVISIONAL_STALE_MESSAGE')


def envelope(row, snapshot, settings, max_groups):
    """Freeze protection once. Never recompute a wider stop between allocations."""
    intent = understand(observation_from_row(row), row['provider_id'])
    op = short_call(row, intent)
    if not op:
        raise ValueError('P2_PROVISIONAL_CALL_REQUIRED')
    tick = number(snapshot['tick_size'], positive=True)
    sign = Decimal(1) if op.side == 'BUY' else Decimal(-1)
    entry = number(snapshot['ask' if sign == 1 else 'bid'], positive=True)
    if settings.max_combined_risk_usd in PRICE_POLICIES:
        # Owner explicitly selected these temporary PRICE distances. They are
        # not a monetary loss cap or a rule overriding subsequent provider levels.
        budget = None
        distance = Decimal('20')
        target_distances = (Decimal('5'), Decimal('10'))
    else:
        budget = number(settings.max_combined_risk_usd) / max_groups
        units = number(snapshot['contract_size'], positive=True)*number(settings.lots_per_allocation)*2
        distance = (budget-number(settings.cost_buffer_usd))/units-number(settings.slippage_buffer)
        target_distances = None
    if distance <= 0:
        raise ValueError('P2_PROVISIONAL_BUDGET_TOO_SMALL')
    def rounded(value, up):
        return (value/tick).to_integral_value(rounding=ROUND_CEILING if up else ROUND_FLOOR)*tick
    sl = rounded(entry-sign*distance, sign == 1)  # Round towards entry, never enlarge risk.
    if op.condition == 'EXPLICIT_SHARED_STOP':
        shared = number(intent.operations[0].price, positive=True)
        if shared % tick or not 0 < sign * (entry - shared) <= sign * (entry - sl):
            raise ValueError('P2_PROVISIONAL_SHARED_STOP_INVALID')
        sl = shared
    distance = sign*(entry-sl)
    triple = snapshot.get('trades_per_group') == 3
    if triple:
        target_distances = tuple(map(Decimal, ('2.5', '3.5', '20')))
    targets = [[i, str(rounded(entry+sign*(target_distances[i-1] if target_distances else distance*i), sign == 1))] for i in range(1, 4 if triple else 3)]
    parsed = dict(parser_version=PARSER_VERSION, provider_id=row['provider_id'],
        source_key=row['key'], source_revision=row['revision'], status='PARSED',
        action='NEW_SIGNAL', symbol='XAUUSD', side=op.side, entry_kind='PROVIDER_PRICE',
        entry_low=op.price or str(entry), entry_high=op.price or str(entry), stop_loss=str(sl), targets=targets,
        expires_at=None, reason=VERSION)
    provenance = dict(version=VERSION, source_revision=row['revision'], role=op.action,
                      budget=None if budget is None else str(budget), parsed=parsed)
    if triple:
        provenance['trades_per_group'] = 3
    if settings.max_combined_risk_usd in PRICE_POLICIES:
        from .equity_sizing import freeze_entry
        from .channel_sizing import requested
        provenance['equity_sizing'] = freeze_entry(snapshot, requested(row))
    return dict(row, signal_parse=parsed, provisional_entry=provenance)


def verify(controller, record):
    saved = record.get('provisional_entry', {})
    row = controller.journal.rows.get(saved.get('source_revision'))
    op = short_call(row) if row else None
    if (saved.get('version') != VERSION or not op
            or conflicting_management_revision(controller.journal, row)
            or op.side != saved['parsed']['side'] or op.action != saved['role']
            or saved['parsed']['source_key'] != row['key']):
        raise ValueError('P2_PROVISIONAL_SOURCE_CHANGED')
    return dict(row, signal_parse=saved['parsed'], provisional_entry=saved)


def path(controller):
    return controller.broker.path.with_suffix('.provisional.json')


def read(controller):
    state = json.loads(path(controller).read_text()) if path(controller).exists() else dict(
        account_key=controller.broker.account_key(), settings_digest=controller.settings.digest, details={})
    if (state['account_key'] != controller.broker.account_key()
            or state['settings_digest'] != controller.settings.digest):
        raise ValueError('P2_PROVISIONAL_BINDING_CHANGED')
    return state


def restore_context(controller, workflow, event_record, *, records=None, details=None, source_revision=None):
    """Expose owned short-call groups and detail reply aliases to normal management."""
    if not event_record:
        return
    mid = str(event_record['message_id'])
    source_key = f'telegram-mtproto:{workflow.chat_id}:{mid}'
    if records is None:
        records = controller.engine.read()['signals']
    if details is None:
        details = read(controller)['details']
    record = records.get(fingerprint(source_key), {})
    if not record.get('provisional_entry') and any(
            o['action'] in ('PRECURSOR', 'ADD', 'HEDGE') and o.get('side') in ('BUY', 'SELL')
            for o in event_record['intent']['operations']):
        # An unsent EXTRA is a new entry boundary, not an alias for its parent.
        # Otherwise replies to its details can silently amend/close the older pair.
        node = workflow.state['nodes'].get(mid)
        if node:
            node.update(targets=[], reply=None)
    if record.get('provisional_entry') or record.get('context_entry'):
        if record.get('context_entry'):
            from trading_app.p2.demo.context_entry import missing_historical_contract, verify as verify_reentry
            if missing_historical_contract(controller, record, source_key):
                # Preserve the boundary. A reply or implicit instruction must
                # never inherit an older surviving idea through this message.
                workflow.state['ideas'].pop(mid, None)
                node = workflow.state['nodes'].get(mid)
                if node:
                    node.update(targets=[], reply=None, invalidated=True)
                return
            derived = verify_reentry(controller,record)
        else:
            derived = verify(controller, record)
        parsed = derived['signal_parse']
        if workflow.state['nodes'].get(mid, {}).get('invalidated'):
            return
        workflow.state['ideas'][mid] = dict(side=parsed['side'], at=event_record['context_at'],
            source_key=source_key, sl=parsed['stop_loss'], entry_low=parsed['entry_low'],
            entry_high=parsed['entry_high'], targets=dict(parsed['targets']),
            mode='INDEPENDENT_IDEA', invalidated=False, broker_status='REQUIRES_NATIVE_EVIDENCE')
        workflow.state['nodes'][mid]['targets'] = [mid]
    detail = details.get(source_key)
    if detail:
        # The details are another name for the existing idea, never a second group.
        target = str(detail['target_message_id'])
        workflow.state['ideas'].pop(mid, None)
        node = workflow.state['nodes'].get(mid)
        if node and not node.get('invalidated'):
            node['targets'] = []
            node.pop('confirmed_detail_target', None)
            if not source_revision:
                return
            if source_revision != detail.get('revision'):
                from trading_app.p2.signals.management import conflicting_management_revision
                original = controller.journal.rows.get(detail.get('revision'))
                current = controller.journal.rows.get(source_revision)
                if (not original or not current or original['key'] != source_key or current['key'] != source_key
                        or conflicting_management_revision(controller.journal, original)):
                    return
            if detail.get('target_key') != fingerprint(f'telegram-mtproto:{workflow.chat_id}:{target}'):
                return
            node['targets'] = [target]
            if detail.get('status') == 'UPDATED':
                node['confirmed_detail_target'] = target


def require_linked_entry(controller, role):
    broker = controller.broker
    if not getattr(broker, 'linked_entries_enabled', False) or getattr(broker, 'max_active_groups', 1) < 2:
        raise ValueError('P2_WORKFLOW_HEDGE_NOT_ENABLED' if role == 'HEDGE' else 'P2_WORKFLOW_ADDON_NOT_ENABLED')
    broker.concurrency_guard()


def parent(controller, row, side, role='ADDON', *, protection_first=False, account_snapshot=None, workflow_context=None):
    from trading_app.p2.demo.workflow_execution import context
    from trading_app.p2.demo.workflow_binding import capture
    if not protection_first:
        require_linked_entry(controller, role)
    signals = controller.engine.read()['signals']
    # A freshly observed flat account and only settled groups cannot have an
    # open parent. The ordinary standalone/explicit-reply rules still apply.
    if not signals or (account_snapshot and account_snapshot.get('positions') == []
                       and account_snapshot.get('pending_orders') == []
                       and all(r.get('state') == 'SETTLED' for r in signals.values())):
        raise ValueError('P2_LINKED_ENTRY_PARENT_AMBIGUOUS_OR_MISSING')
    workflow, record = workflow_context if workflow_context is not None else context(controller, row)
    owned = capture(controller, workflow)['allocations']
    candidates = {a['idea_id'] for a in owned if a['state'] == 'OPEN' and not a.get('deleted_source')
                  and (a['side'] != side if role == 'HEDGE' else a['side'] == side)}
    event = observation_from_row(row)
    if event.reply_to_message_id is not None:
        targets, _ = workflow._reply(event, timestamp(record['context_at']))
        candidates &= set(targets)
    elif role == 'ADDON':
        from trading_app.p2.demo.entry_context import latest, CONTEXT_SECONDS
        anchor = latest(controller, row)
        if anchor:
            age = (timestamp(row['observation']['published_at'])
                   - timestamp(anchor['observation']['published_at'])).total_seconds()
            if len(candidates) > 1 and not 0 <= age <= CONTEXT_SECONDS:
                raise ValueError('P2_LINKED_ENTRY_CONTEXT_NOT_FRESH')
            # Detail aliases resolve to the original idea. A rejected/newer
            # entry remains a barrier: never fall back to an older open trade.
            node = workflow.state['nodes'].get(str(anchor['observation']['message_id']), {})
            candidates &= set(node.get('targets', []))
    engine = controller.engine.read()['signals']
    candidates = {i for i in candidates if not engine[fingerprint(workflow.state['ideas'][i]['source_key'])].get('entry_lineage')}
    if len(candidates) != 1:
        raise ValueError('P2_LINKED_ENTRY_PARENT_AMBIGUOUS_OR_MISSING')
    target = next(iter(candidates))
    return dict(role=role, parent=fingerprint(workflow.state['ideas'][target]['source_key']),
                marker_revision=row['revision'], marker_message_id=event.message_id)


def entry_lineage(controller, row, op, derived, snapshot):
    """A standalone EXTRA is an entry request, not permission to retarget management."""
    if op.action not in ('ADD', 'HEDGE'):
        return None
    try:
        return parent(controller, row, op.side, 'HEDGE' if op.action == 'HEDGE' else 'ADDON', account_snapshot=snapshot)
    except ValueError as error:
        # Preserve explicit reply, hedge, ownership and approval failures. Only
        # a self-contained unscoped OPEN may proceed without an existing parent;
        # the normal independent-group admission still checks all exposure limits.
        intent = understand(observation_from_row(row), row['provider_id'])
        line = intent.evidence[op.evidence_line].upper().strip() if intent.evidence else ''
        standalone = (op.action == 'ADD' and row['observation'].get('reply_to_message_id') is None
                      and line.startswith(('OPEN ', 'OPENING ', 'NOW OPEN ', 'I AM OPEN')))
        if not standalone or str(error) not in (
                'P2_LINKED_ENTRY_PARENT_AMBIGUOUS_OR_MISSING',
                'P2_LINKED_ENTRY_CONTEXT_REMOVED',
                'P2_LINKED_ENTRY_CONTEXT_NOT_FRESH'):
            raise
        derived['provisional_entry']['entry_link'] = dict(
            mode='INDEPENDENT_EXTRA', reason=str(error))
        return None


# Only produced by the same-row, broker-ledger no-send check below. Keep the
# decision local to this delivery, including through the ordinary entry gates.
FRESH_AFTER_STANDALONE_EXTRA = object()


def detail_target(controller, row, parsed):
    """Explicit replies win; otherwise details belong to the latest short call."""
    # A resting LIMIT is a new pending contract. It cannot be the protective
    # details of a market OPEN, or silently turn that position into a limit.
    if parsed.get('entry_kind') == 'LIMIT':
        return None
    state = read(controller)
    if row['key'] in state['details']:
        return state['details'][row['key']]['target_key']
    obs = row['observation']; candidates = []
    records = controller.engine.read()['signals']
    selected = None
    if obs.get('reply_to_message_id') is not None:
        if obs.get('reply_to_chat_id') not in (None, obs['chat_id']):
            raise ValueError('P2_PROVISIONAL_DETAILS_CROSS_CHANNEL')
        from trading_app.p2.demo.workflow_execution import context
        workflow, event_record = context(controller, row)
        targets, _ = workflow._reply(observation_from_row(row), timestamp(event_record['context_at']))
        owned = [fingerprint(workflow.state['ideas'][i]['source_key']) for i in targets
                 if i in workflow.state['ideas']]
        provisional = [key for key in owned if records.get(key, {}).get('provisional_entry')]
        if len(provisional) == 1:
            selected = provisional[0]
        elif provisional or any(
                r.get('provisional_entry', {}).get('parsed', {}).get('source_key', '').startswith(
                    row['key'].rsplit(':', 1)[0] + ':') for r in records.values()):
            raise ValueError('P2_PROVISIONAL_DETAILS_REFERENCE_UNRESOLVED')
    else:
        from trading_app.p2.demo.entry_context import latest, CONTEXT_SECONDS
        anchor = latest(controller, row)
        if anchor:
            call = short_call(anchor)
            if not call:
                # A complete independent envelope consumes the preceding context.
                return None
            age = (timestamp(obs['published_at']) -
                   timestamp(anchor['observation']['published_at'])).total_seconds()
            anchor_key = fingerprint(anchor['key'])
            prior_record = records.get(anchor_key,{})
            max_age = EXECUTED_DETAILS_WINDOW.total_seconds() if prior_record.get('provisional_entry') else CONTEXT_SECONDS
            if age > max_age:
                return None
            if call.side != parsed['side']:
                raise ValueError('P2_PROVISIONAL_DETAILS_AMBIGUOUS')
            selected = anchor_key
            # Only an independently complete signal can enter this branch.
            # Require a recorded timeout AND absence of any engine/native intent.
            expired_without_intent = (selected not in records and
                (anchor.get('demo_decision') or {}).get('outcome') in
                ('P2_PROVISIONAL_STALE_MESSAGE','P2_DEMO_STALE_SIGNAL','PROVISIONAL_P2_DEMO_STALE_SIGNAL'))
            expired_before_send = (expired_without_intent or (
                prior_record.get('state') == 'SETTLED' and not prior_record.get('legs')
                and prior_record.get('allocations', [1, 2]) in ([1, 2], [1, 3], [1, 2, 3])
                and prior_record.get('unsent_allocations') == prior_record.get('allocations', [1, 2])
                and prior_record.get('retry_rejection') in (
                    'P2_DEMO_STALE_SIGNAL', 'PAIR_AUTHORIZATION_OR_ENTRY_WINDOW_EXPIRED')))
            # A standalone EXTRA can have its own group. A linked add-on or
            # hedge must retain its parent even when none of its orders fired.
            link = prior_record.get('provisional_entry', {}).get('entry_link', {})
            independent_extra = (call.action == 'ADD' and link.get('mode') == 'INDEPENDENT_EXTRA'
                                 and not prior_record.get('entry_lineage'))
            if ((call.action == 'PRECURSOR' or independent_extra) and expired_before_send and
                    not any(a['request']['signal_key'] == selected
                                for a in controller.broker.read()['attempts'].values())):
                return FRESH_AFTER_STANDALONE_EXTRA if independent_extra else None
            if not records.get(selected, {}).get('provisional_entry'):
                raise ValueError('P2_PROVISIONAL_DETAILS_CALL_NOT_EXECUTED')
    consumed = {d['target_key'] for d in state['details'].values()}
    for key, record in records.items():
        if selected is not None and key != selected:
            continue
        saved = record.get('provisional_entry')
        if not saved or not saved['parsed']['source_key'].startswith(row['key'].rsplit(':', 1)[0] + ':'):
            continue
        if obs.get('reply_to_message_id') is None and selected is None and (key in consumed or record.get('state') == 'SETTLED'):
            continue
        if obs.get('reply_to_message_id') is not None:
            if saved['parsed']['side'] != parsed['side']:
                raise ValueError('P2_PROVISIONAL_DETAILS_SIDE_MISMATCH')
        original = verify(controller, record)
        o = original['observation']
        if (obs.get('reply_to_message_id') is None and
                timestamp(obs['published_at']) - timestamp(o['published_at']) > EXECUTED_DETAILS_WINDOW):
            continue
        if (original['provider_id'] != row['provider_id'] or o['chat_id'] != obs['chat_id']
                or timestamp(o['observed_at']) > timestamp(obs['observed_at'])
                or timestamp(o['published_at']) > timestamp(obs['published_at'])
                or original['signal_parse']['side'] != parsed['side']):
            continue
        candidates.append((key, original))
    if not candidates:
        return None
    if len(candidates) != 1:
        raise ValueError('P2_PROVISIONAL_DETAILS_AMBIGUOUS')
    key, original = candidates[0]
    if obs.get('reply_to_message_id') is None and selected is None:
        # A newer independent call/envelope breaks implicit adjacency, including
        # rejected calls. Never attach new details to an older surviving position.
        start = timestamp(original['observation']['observed_at'])
        for r in controller.journal.rows.values():
            o = r['observation']
            if (r['provider_id'] != row['provider_id'] or o['chat_id'] != obs['chat_id']
                    or r['key'] in (row['key'], original['key'])):
                continue
            if start < timestamp(o['observed_at']) <= timestamp(obs['observed_at']):
                intent = understand(observation_from_row(r), r['provider_id'])
                if any(op.action in ('ENTRY', 'PRECURSOR', 'ADD', 'HEDGE') for op in intent.operations):
                    raise ValueError('P2_PROVISIONAL_DETAILS_AMBIGUOUS')
    return key


def amend_details(controller, row, parsed, target):
    from trading_app.p2.demo.workflow_execution import context, SUCCESS
    from trading_app.p2.demo.workflow_binding import capture
    started_at = controller.clock().isoformat()
    started = perf_counter_ns()
    state = read(controller)
    if row['key'] in state['details']:
        controller.record_decision(row, 'PROVISIONAL_DETAILS_ALREADY_PROCESSED')
        return
    if parsed['entry_kind'] != 'PROVIDER_PRICE':
        raise ValueError('P2_PROVISIONAL_DETAILS_MARKET_REQUIRED')
    controller.guard(require_entry_proof=False)
    controller.reconcile()
    reconciled = perf_counter_ns()
    record = controller.engine.read()['signals'][target]
    original = verify(controller, record)
    workflow, _ = context(controller, row)
    deadline = min(timestamp(row['observation']['observed_at']) + timedelta(
        seconds=float(controller.settings.max_processing_age_seconds)),
        timestamp(row['observation']['published_at']) + timedelta(
        seconds=float(controller.settings.max_signal_age_seconds))).isoformat()
    from trading_app.p2.demo.management_execution import check_send_time
    from trading_app.p2.demo.quote_guard import retry_unsent_check
    quote_rejections = []

    def validate_preview():
        check_send_time(controller.broker, deadline)
        fresh(controller, row)
        controller.guard(require_entry_proof=False)

    def checked_preview(check, stage):
        # Only read-only preparation enters this loop. Never wrap manage/send:
        # those paths own their durable intent and uncertain-result recovery.
        return retry_unsent_check(check, validate_preview, controller.engine.retry_sleep,
                                  controller.clock, quote_rejections, stage)

    # A broker TP can fill while the two position snapshots are being read.
    # Retry only the reads, with the original message deadline and identity checks.
    for attempt in range(3):
        validate_preview()
        try:
            owned = [a for a in capture(controller, workflow, signal_key=target)['allocations']
                     if a['idea_id'] == str(original['observation']['message_id'])]
            if any(a['state'] not in ('OPEN', 'CLOSED') for a in owned):
                raise ValueError('P2_PROVISIONAL_POSITION_UNRESOLVED')
            break
        except ValueError as exc:
            if str(exc) not in ('P2_BINDING_SNAPSHOT_CHANGED', 'P2_PROVISIONAL_POSITION_UNRESOLVED') or attempt == 2:
                raise
            controller.engine.retry_sleep(0.1)

    requests = {leg['request']['client_key']: leg['request'] for leg in record['legs']}
    operations = []
    before_snapshot = perf_counter_ns()
    snapshot = checked_preview(controller.broker.snapshot, 'DETAILS_SNAPSHOT')
    after_snapshot = perf_counter_ns()
    def reject_targets():
        # Ownership was verified above. A rejected price batch must not detach a
        # later reply from this group or imply that any protection was changed.
        reason = 'P2_PROVISIONAL_DETAILS_TARGETS_INVALID'
        state['details'][row['key']] = dict(target_key=target, target_message_id=original['observation']['message_id'],
            revision=row['revision'], status='REJECTED', reason=reason, at=started_at,
            deadline=deadline, operations=[], outcomes={})
        atomic_json(path(controller), state)
        raise ValueError(reason)

    targets = allocation_targets(parsed['targets'])
    if record.get('trades_per_group') == 3:
        raw = dict(parsed['targets'])
        if sorted(raw) not in ([1, 2], [1, 2, 3]) or len(raw) != len(parsed['targets']):
            reject_targets()
        prices = [number(raw[i], positive=True) for i in sorted(raw)]
        direction = 1 if parsed['side'] == 'BUY' else -1
        tick = number(snapshot['tick_size'], positive=True)
        if any(v % tick for v in prices) or any(direction*(b-a) <= 0 for a,b in zip(prices,prices[1:])):
            reject_targets()
        targets = raw if len(raw) == 3 else {1: raw[1], 2: raw[1], 3: raw[2]}
    owned = [a for a in owned if a['state'] == 'OPEN']
    for a in owned:
        sl, audit = parsed['stop_loss'], None
        if controller.settings.max_combined_risk_usd == EQUITY_STOP:
            sl, audit = management_stop(controller.broker, requests[a['client_key']], sl, snapshot)
        elif controller.settings.max_combined_risk_usd == DISTANCE_RISK:
            sl, audit = select_stop(sl, a['entry'], parsed['side'], snapshot['tick_size'],
                                    management=True)
        direction = 1 if parsed['side'] == 'BUY' else -1
        current_sl = number(a['sl'])
        if record.get('trades_per_group') == 3 and current_sl > 0 and direction * (current_sl - number(a['entry'])) >= 0:
            if direction * (number(sl) - current_sl) < 0:
                sl = a['sl']
                if controller.settings.max_combined_risk_usd == EQUITY_STOP:
                    sl, audit = management_stop(controller.broker, requests[a['client_key']], sl, snapshot)
        op = dict(action='AMEND_PROTECTION', allocation=a['allocation'], sl=str(sl),
                  tp=targets[a['allocation']],
                  expected_position={k:a[k] for k in ('position_id', 'ticket', 'volume', 'entry')})
        if audit:
            op['stop_distance_audit'] = audit
        if record.get('trades_per_group') == 3:
            if direction * (number(op['tp']) - number(a['entry'])) <= 0:
                reject_targets()
            op['provider_target'] = (a['allocation'] if len(raw) == 3 else
                                     2 if a['allocation'] == 3 else 1)
            quote = number(snapshot['bid' if direction == 1 else 'ask'])
            distance = number(snapshot['stops_distance'])
            current = (number(a['sl']), number(a['tp']))
            proposed = (number(op['sl']), number(op['tp']))
            if proposed != current and (direction * (quote-proposed[0]) <= distance
                                        or direction * (proposed[1]-quote) <= distance):
                reject_targets()
        key = fingerprint([VERSION, row['key'], row['revision'], a['client_key']])
        operations.append(dict(key=key, client_key=a['client_key'], operation=op))
    # Use the same bounded execution window as other multi-ticket amendments.
    # Admission must finish on time. Persist this deadline once for all legs.
    if len(operations) > 1:
        check_send_time(controller.broker, deadline)
        deadline = min(controller.clock() + timedelta(seconds=float(controller.settings.max_processing_age_seconds)),
                       timestamp(row['observation']['published_at']) + timedelta(
                           seconds=float(controller.settings.max_signal_age_seconds))).isoformat()
    saved = dict(target_key=target, target_message_id=original['observation']['message_id'],
                 revision=row['revision'], status='PREPARED', operations=operations, outcomes={},
                 deadline=deadline, at=controller.clock().isoformat(), quote_rejections=quote_rejections,
                 preview_ms={}, preparation_started_at=started_at, preparation_ms={
                     'guard_and_reconcile': round((reconciled - started) / 1e6, 3),
                     'resolve_allocations': round((before_snapshot - reconciled) / 1e6, 3),
                     'checked_snapshot': round((after_snapshot - before_snapshot) / 1e6, 3),
                     'build_operations': round((perf_counter_ns() - after_snapshot) / 1e6, 3),
                 })
    # Freeze ownership before any send. A crash or duplicate never runs the
    # remaining operations again; native reconciliation resolves uncertain sends.
    state['details'][row['key']] = saved
    atomic_json(path(controller), state)
    controller.arm(require_entry_proof=False)
    try:
        from trading_app.p2.demo.management_execution import ManagementPreflightRejected, ManagementPositionClosed
        # An unsent timing failure belongs to its allocation, not the whole
        # account. Keep the alias and per-target result so later instructions
        # still address the right pair; never replay an expired detail batch.
        # The product broker runs the complete preflight inside manage, with
        # fresh authorization. A separate preview of both legs consumes their
        # shared signal deadline before either amendment reaches the terminal.
        previews = () if getattr(controller.broker, 'protection_preflight_at_send', False) else operations
        for item in previews:
            preview_started = perf_counter_ns()
            try:
                checked_preview(lambda: controller.preview_management(
                    requests[item['client_key']], item['operation'], item['key'], deadline),
                    'DETAILS_PREVIEW_' + str(item['operation']['allocation']))
            except ManagementPositionClosed:
                saved['outcomes'][item['key']] = 'ALREADY_CLOSED'
                atomic_json(path(controller),state)
            except ManagementPreflightRejected as error:
                if str(error) not in ('P2_MANAGEMENT_EXPIRED','P2_MANAGEMENT_QUOTE_STALE'):raise
                # A stale dry-run snapshot is rebuilt by manage's bounded retry.
                if str(error)=='P2_MANAGEMENT_EXPIRED':saved['outcomes'][item['key']]=str(error)
            finally:
                # Recovery compares each complete frozen item with its original intent.
                saved['preview_ms'][item['key']] = round((perf_counter_ns() - preview_started) / 1e6, 3)
        for item in operations:
            if item['key'] in saved['outcomes']:continue
            controller.guard(require_entry_proof=False)
            try:
                outcome = controller.broker.manage(requests[item['client_key']], item['operation'], item['key'], deadline)
            except ManagementPreflightRejected as error:
                if (str(error) not in ('P2_MANAGEMENT_EXPIRED','P2_MANAGEMENT_QUOTE_STALE')
                        or controller.broker.engine_path.with_suffix('.stop').exists()):raise
                saved['outcomes'][item['key']]=str(error)
                atomic_json(path(controller),state)
                continue
            saved['outcomes'][item['key']] = outcome
            atomic_json(path(controller), state)
            if outcome not in SUCCESS:
                break
        saved['status'] = ('UPDATED' if operations and len(saved['outcomes']) == len(operations)
                           and all(v in SUCCESS for v in saved['outcomes'].values())
                           else 'NO_OPEN_ALLOCATIONS' if not operations else 'PARTIAL_OR_BLOCKED')
    except Exception as error:
        from trading_app.services.p2_demo_shadow import safe_code
        saved.update(status='PARTIAL_OR_BLOCKED', reason=safe_code(error))
        raise
    finally:
        atomic_json(path(controller), state)
    controller.record_decision(row, 'PROVISIONAL_DETAILS_' + saved['status'])


def handle(controller, row):
    """Route before the complete-envelope rehearsal gate; never loosen its guards."""
    intent = understand(observation_from_row(row), row['provider_id'])
    op = short_call(row, intent)
    parsed = parse_observation(observation_from_row(row), row['provider_id'], row['revision']).to_dict()
    target = None
    try:
        if not op and parsed['status'] == 'PARSED' and parsed['action'] == 'NEW_SIGNAL':
            target = detail_target(controller, row, parsed)
        if target is FRESH_AFTER_STANDALONE_EXTRA:
            return target
        if not op and target is None:
            return False
        fresh(controller, row)
        if not getattr(controller.broker, 'management_enabled', False):
            raise ValueError('P2_MANAGEMENT_NOT_APPROVED')
        if target is not None:
            amend_details(controller, row, parsed, target)
            return True
        if fingerprint(row['key']) in controller.engine.read()['signals']:
            controller.record_decision(row, 'PROVISIONAL_DUPLICATE')
            return True
        broker = controller.broker
        lineage = None
        if intent.reason == 'CLOSE_THEN_SHORT_CALL':
            from .workflow_execution import process
            from .management_execution import read as read_management
            from trading_app.p2.signals.management import management_event_id
            controller.guard(require_entry_proof=False)
            controller.reconcile()
            controller.arm(require_entry_proof=False)
            process(controller, row)
            saved = read_management(broker)['events'][management_event_id(observation_from_row(row))]
            closes = [item for item in saved['plan']['operations'] if item['operation']['action'] == 'CLOSE']
            if len(closes) != 1 or (not closes[0]['targets'] and closes[0]['reason'] != 'ALREADY_CLOSED'):
                raise ValueError('P2_ENTRY_PRIOR_CLOSE_NOT_CONFIRMED')
            attempts = broker.read()['attempts']
            for target, key in zip(closes[0]['targets'], closes[0]['action_keys'], strict=True):
                request = attempts[target['client_key']]['request']
                evidence = broker.evidence(request)
                if (saved['target_outcomes'].get(key) not in ('CONFIRMED', 'ALREADY_CLOSED')
                        or evidence.get('status') != 'CLOSED' or not evidence.get('history_verified')
                        or evidence.get('position_id') != target['position_id']):
                    raise ValueError('P2_ENTRY_PRIOR_CLOSE_NOT_CONFIRMED')
            fresh(controller, row)
        if preceding_stop(row, intent):
            from trading_app.p2.demo.workflow_execution import process, SUCCESS
            from trading_app.p2.demo.management_execution import read as read_management
            controller.guard(require_entry_proof=False); controller.reconcile(); controller.arm(require_entry_proof=False)
            # Reconstruct the historical message ledger once. Each native capture
            # and each send still verifies current ownership and protection.
            from trading_app.p2.demo.workflow_execution import context
            workflow_context = context(controller, row)
            basket = op.action == 'ADD' and intent.operations[0].scope == 'BASKET'
            if op.action == 'ADD' and not basket:
                lineage = parent(controller, row, op.side, protection_first=True, workflow_context=workflow_context)
            process(controller, row, stop_parent=lineage['parent'] if lineage else None, workflow_context=workflow_context)
            events = [e for e in read_management(broker)['events'].values() if e['revision'] == row['revision']]
            amendments = [key for e in events for item in e['plan']['operations']
                          if item['operation']['action'] == 'AMEND_SL' for key in item['action_keys']]
            accepted = {'CONFIRMED', 'ALREADY_PROTECTED'} if lineage or basket else SUCCESS
            if (len(events) != 1 or not amendments
                    or lineage and fingerprint(events[0].get('linked_source')) != lineage['parent']
                    or any(events[0]['target_outcomes'].get(key) not in accepted for key in amendments)):
                raise ValueError('P2_PROVISIONAL_PRECEDING_SL_NOT_CONFIRMED')
            if basket:
                # A basket remains a basket even when no unique add-on parent exists.
                # After protection, require positive proof for the selected parent.
                lineage = parent(controller, row, op.side, protection_first=True, workflow_context=workflow_context)
                protected = {fingerprint(t['source_key']) for item in events[0]['plan']['operations']
                             if item['operation']['action'] == 'AMEND_SL' for t in item['targets']}
                if lineage['parent'] not in protected:
                    raise ValueError('P2_PROVISIONAL_PRECEDING_SL_NOT_CONFIRMED')
            if lineage:
                require_linked_entry(controller, 'ADDON')
        from trading_app.p2.demo.quote_guard import retry_unsent_check, require_fresh_snapshot
        rejections = broker.last_preflight_quote_rejections = []
        def validate():
            # This preview creates the first inline-validation proof, so it
            # cannot require that proof already exists. Sending still uses guard().
            controller.bind_approval()
            if controller.engine.read()['halted']:
                raise ValueError('P2_DEMO_HALTED')
            if controller.stopping():
                raise ValueError('P2_DEMO_STOP_REQUESTED')
            if controller.expired():
                raise ValueError('P2_DEMO_SESSION_EXPIRED')
            fresh(controller, row)
        def checked(operation, stage):
            return retry_unsent_check(operation, validate, controller.engine.retry_sleep,
                                      controller.clock, rejections, stage)
        snapshot = checked(broker.snapshot, 'PROVISIONAL_SNAPSHOT')
        derived = envelope(row, snapshot, controller.settings, getattr(broker, 'max_active_groups', 1))
        if lineage is None:
            lineage = entry_lineage(controller, row, op, derived, snapshot)
        if op.action == 'HEDGE' and any(
                o.action == 'HOLD' for o in understand(observation_from_row(row), row['provider_id']).operations):
            # Retain is a real workflow instruction: cancel older unsent exits
            # through the existing durable HOLD path before admitting the hedge.
            from trading_app.p2.demo.workflow_execution import process
            from trading_app.p2.demo.management_execution import read as read_management
            process(controller, row)
            events = [e for e in read_management(broker)['events'].values() if e['revision'] == row['revision']]
            holds = [key for e in events for item in e['plan']['operations']
                     if item['operation']['action'] == 'HOLD' for key in item['action_keys']]
            if (len(events) != 1 or not holds
                    or any(events[0]['target_outcomes'].get(key) != 'HOLD_RECORDED' for key in holds)):
                raise ValueError('P2_PROVISIONAL_HEDGE_HOLD_NOT_CONFIRMED')
            snapshot = checked(broker.snapshot, 'PROVISIONAL_AFTER_HOLD')
            derived = envelope(row, snapshot, controller.settings, getattr(broker, 'max_active_groups', 1))
        # Use the same geometry, broker preview and aggregate reservations before
        # certifying startup; the engine repeats them immediately before sending.
        from trading_app.p2.demo.native_groups import NativeGroups
        def preview():
            # Re-read after parent/context work; it may have aged the envelope's
            # quote. Freeze that envelope's SL/TP/entry bounds across retries.
            snapshot = broker.snapshot()
            signal = candidate(derived, controller.clock(), controller.settings)
            if getattr(broker, 'max_active_groups', 1) > 1:
                snapshot = NativeGroups(broker).project(snapshot, signal['key'])
            requests = plans(signal, snapshot, controller.settings, controller.clock())
            if lineage:
                for r in requests:
                    r['entry_lineage'] = lineage
            check = broker.check_pair(requests, snapshot, controller.settings)
            if check['blockers']:
                raise ValueError(check['blockers'][0])
            # Detect freshness consumed by native preview as well as projection.
            require_fresh_snapshot(snapshot, controller.settings, controller.clock())
        checked(preview, 'PROVISIONAL_PREVIEW')
        candidate(derived, controller.clock(), controller.settings)
        checked_at = controller.clock().isoformat()
        controller.journal.save_demo_check(row['revision'], dict(status='PASSED_REQUEST_CHECKS',
            settings_digest=controller.settings.digest, checked_at=checked_at, orders_sent=0,
            execution_eligible=False, provisional_entry=derived['provisional_entry'], blockers=[],
            quote_rejections=list(rejections)))
        from trading_app.p2.demo.controller import seal
        atomic_json(controller.proof_path, seal(dict(account_key=broker.account_key(),
            settings_digest=controller.settings.digest, revision=row['revision'], source_key=row['key'], checked_at=checked_at), controller.secret))
        controller.execute_entry(row, derived, provisional_lineage=lineage)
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
