"""Explicit re-entry using a recent complete contract and immutable source evidence."""
from trading_app.p2.shadow.inputs import fingerprint, timestamp
from trading_app.p2.signals.management import conflicting_management_revision
from trading_app.p2.signals.pipeline import observation_from_row
from trading_app.p2.signals.workflow import understand

VERSION = 'CONTEXT_REENTRY_1'


def is_reentry(row):
    intent = understand(observation_from_row(row), row['provider_id'])
    ops = [op for op in intent.operations if op.action != 'SIZE']
    return len(ops) == 1 and ops[0].condition == 'REENTER_RECENT_CONTRACT'


def derive(controller, row):
    from trading_app.p2.demo.entry_context import latest, CONTEXT_SECONDS
    obs = row['observation']
    source = latest(controller,row) if obs.get('reply_to_message_id') is None else None
    if obs.get('reply_to_message_id') is not None:
        if obs.get('reply_to_chat_id') not in (None, obs['chat_id']):
            raise ValueError('P2_REENTRY_CROSS_CHANNEL')
        matches = [r for r in controller.journal.rows.values()
                   if r['provider_id'] == row['provider_id'] and r['observation']['chat_id'] == obs['chat_id']
                   and r['observation']['message_id'] == obs['reply_to_message_id']]
        source = min(matches,key=lambda r:r['observation']['observed_at']) if matches else None
    if not source or conflicting_management_revision(controller.journal,source):
        raise ValueError('P2_REENTRY_SOURCE_MISSING_OR_CHANGED')
    prior = source['observation']
    # Both publication AND arrival must precede this instruction. A later batch
    # member must never supply a direction/contract to an earlier empty message.
    if ((timestamp(prior['published_at']),prior['message_id']) >=
            (timestamp(obs['published_at']),obs['message_id'])
            or timestamp(prior['observed_at']) > timestamp(obs['observed_at'])
            or not 0 <= (timestamp(obs['published_at'])-timestamp(prior['published_at'])).total_seconds() <= CONTEXT_SECONDS):
        raise ValueError('P2_REENTRY_CONTEXT_NOT_FRESH')
    from trading_app.p2.signals.parser import parse_observation
    parsed = parse_observation(observation_from_row(source),source['provider_id'],source['revision']).to_dict()
    if (parsed.get('status') != 'PARSED' or parsed.get('action') != 'NEW_SIGNAL'
            or parsed.get('entry_kind') != 'PROVIDER_PRICE' or parsed.get('symbol') != 'XAUUSD'):
        raise ValueError('P2_REENTRY_COMPLETE_CONTRACT_REQUIRED')
    parsed.update(source_key=row['key'],source_revision=row['revision'],reason=VERSION)
    saved = dict(version=VERSION,source_revision=source['revision'],instruction_revision=row['revision'],
                 contract_digest=fingerprint(parsed))
    return dict(row,signal_parse=parsed,context_entry=saved)


def _instruction(controller, record):
    saved = record.get('context_entry',{})
    row = controller.journal.rows.get(saved.get('instruction_revision'))
    if (saved.get('version') != VERSION or not row or not is_reentry(row)
            or conflicting_management_revision(controller.journal,row)):
        raise ValueError('P2_REENTRY_SOURCE_MISSING_OR_CHANGED')
    return row


def missing_historical_contract(controller, record, source_key):
    """Identify an executed re-entry whose parent is no longer retained.

    The engine and the original preflight must agree on the *same* instruction.
    This is only for rebuilding management history, never for authorizing entry.
    """
    saved = record['context_entry']
    if saved.get('source_revision') in controller.journal.rows:
        return False
    row = _instruction(controller, record)
    check = row.get('demo_shadow', {})
    if (not saved.get('source_revision') or row['key'] != source_key
            or record.get('revision') != row['revision']
            or check.get('status') != 'PASSED_REQUEST_CHECKS'
            or check.get('settings_digest') != controller.settings.digest
            or check.get('context_entry') != saved):
        raise ValueError('P2_REENTRY_SOURCE_MISSING_OR_CHANGED')
    return True


def verify(controller, record):
    saved = record.get('context_entry', {})
    row = _instruction(controller, record)
    # Never replace an erased parent with the next earlier Telegram message.
    if saved.get('source_revision') not in controller.journal.rows:
        raise ValueError('P2_REENTRY_SOURCE_MISSING_OR_CHANGED')
    derived = derive(controller,row)
    if derived['context_entry'] != saved:
        raise ValueError('P2_REENTRY_SOURCE_MISSING_OR_CHANGED')
    return derived


def handle(controller,row):
    if not is_reentry(row):
        return False
    try:
        if not getattr(controller.broker,'management_enabled',False):
            raise ValueError('P2_MANAGEMENT_NOT_APPROVED')
        from trading_app.p2.demo.provisional import fresh
        fresh(controller,row)
        derived = derive(controller,row)
        source = controller.journal.rows[derived['context_entry']['source_revision']]
        # Explicit re-entry is a new instruction, not permission to resend an
        # uncertain previous attempt or resurrect an unreceived history entry.
        from trading_app.p2.demo.delivery import delivery_blocker
        if (delivery_blocker(controller.journal,source,controller.started_at)
                or timestamp(source['observation']['observed_at']) < controller.started_at):
            raise ValueError('P2_REENTRY_PRE_SESSION_SOURCE')
        # Re-entry can be the first eligible receipt after an earlier rejected
        # signal. Validate this same envelope inline; never sacrifice it to a
        # separate rehearsal or fabricate a proof from an unrelated message.
        from trading_app.p2.demo.engine import candidate, plans
        from trading_app.p2.demo.native_groups import NativeGroups
        broker=controller.broker
        signal=candidate(derived,controller.clock(),controller.settings)
        snapshot=broker.snapshot()
        if getattr(broker,'max_active_groups',1)>1:
            snapshot=NativeGroups(broker).project(snapshot,signal['key'])
        requests=plans(signal,snapshot,controller.settings,controller.clock())
        check=broker.check_pair(requests,snapshot,controller.settings)
        if check['blockers']:raise ValueError(check['blockers'][0])
        candidate(derived,controller.clock(),controller.settings)
        from trading_app.p2.demo.controller import seal
        from trading_app.p2.storage.journal import atomic_json
        checked_at=controller.clock().isoformat()
        controller.journal.save_demo_check(row['revision'],dict(status='PASSED_REQUEST_CHECKS',
            settings_digest=controller.settings.digest,checked_at=checked_at,orders_sent=0,
            execution_eligible=False,context_entry=derived['context_entry'],blockers=[]))
        atomic_json(controller.proof_path,seal(dict(account_key=broker.account_key(),
            settings_digest=controller.settings.digest,revision=row['revision'],checked_at=checked_at),controller.secret))
        controller.execute_entry(row,derived)
    except Exception as error:
        from trading_app.services.p2_demo_shadow import safe_code
        controller.record_decision(row,safe_code(error),error=error)
        from trading_app.p2.shadow.quote_capture import AccountInfoUnavailable
        if controller.engine.read()['halted']:controller.fail(error)
        elif isinstance(error,AccountInfoUnavailable):controller.pause_broker(error)
    finally:
        controller.broker.permit=None
    return True
