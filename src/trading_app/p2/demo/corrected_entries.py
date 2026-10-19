"""Exact-reply corrections through ordinary entry gates, never rewritten receipts."""
from copy import deepcopy
from dataclasses import asdict

from trading_app.p2.demo.delivery import delivery_blocker
from trading_app.p2.shadow.inputs import fingerprint, timestamp
from trading_app.p2.signals.corrections import propose_stop_correction
from trading_app.p2.signals.management import conflicting_management_revision
from trading_app.p2.signals.parser import parse_observation
from trading_app.p2.signals.pipeline import observation_from_row
from trading_app.p2.signals.workflow import understand, digest

VERSION = 'SL_CORRECTION_ENTRY_1'


def derive(journal, correction):
    """Return a derived envelope only for an exact reply to a rejected SL contract."""
    event = observation_from_row(correction)
    if event.reply_to_message_id is None or event.reply_to_chat_id not in (None, event.chat_id):
        return None
    originals = [r for r in journal.rows.values() if r['provider_id'] == correction['provider_id']
                 and r['observation']['chat_id'] == event.chat_id
                 and r['observation']['message_id'] == event.reply_to_message_id]
    if not originals:
        return None
    original = min(originals, key=lambda r: r['observation']['observed_at'])
    before = parse_observation(observation_from_row(original), original['provider_id'], original['revision'])
    if before.reason != 'INVALID_PRICE_GEOMETRY':
        return None  # A valid initial entry still uses the ordinary management path.
    intent = understand(event, correction['provider_id'])
    if (len(intent.operations) != 1 or intent.operations[0].action not in ('CORRECTION', 'AMEND_SL')
            or intent.operations[0].price is None):
        return None
    if any(conflicting_management_revision(journal, r) for r in (original, correction)):
        raise ValueError('P2_CORRECTION_SOURCE_CHANGED')
    proposal = propose_stop_correction(observation_from_row(original), event,
                                       correction['provider_id'], intent.operations[0].price)
    if proposal['status'] != 'CORRECTED_CONTRACT_REVIEW_ONLY':
        raise ValueError('P2_CORRECTION_CONTRACT_INVALID')
    parsed = deepcopy(proposal['corrected_contract'])
    provenance = dict(version=VERSION, source_key=original['key'], original_revision=original['revision'],
                      correction_key=correction['key'], correction_revision=correction['revision'],
                      contract_digest=fingerprint(parsed), available_at=proposal['available_at'])
    revision = fingerprint(provenance)
    parsed['source_revision'] = revision
    # This is an in-memory execution envelope, not an observation. Keep the raw
    # original text AND both original timestamps; a correction resets neither age.
    derived = dict(key=original['key'], provider_id=original['provider_id'], revision=revision,
                   observation=deepcopy(original['observation']), signal_parse=parsed,
                   entry_correction=provenance)
    return original, derived


def prepare(controller, row):
    pair = derive(controller.journal, row)
    if pair is None:
        return None
    original, derived = pair
    if fingerprint(original['key']) in controller.engine.read()['signals']:
        return None  # Later amendments manage this identity; never re-enter it.
    for source in (original, row):
        obs = source['observation']
        if (delivery_blocker(controller.journal, source, controller.started_at)
                or obs['kind'] != 'NEW' or obs.get('edited_at')
                or timestamp(obs['observed_at']) < controller.started_at):
            raise ValueError('P2_CORRECTION_FRESH_SOURCES_REQUIRED')
        for field, limit in (('published_at', controller.settings.max_signal_age_seconds),
                             ('observed_at', controller.settings.max_processing_age_seconds)):
            if not 0 <= (controller.clock()-timestamp(obs[field])).total_seconds() <= float(limit):
                raise ValueError('P2_CORRECTION_STALE_SOURCE')
    decision = original.get('demo_decision', {})
    if (decision.get('session_started_at') != controller.started_at.isoformat()
            or decision.get('outcome') != 'NOT_PARSED_INITIAL_SIGNAL'
            or decision.get('parse_reason') != 'INVALID_PRICE_GEOMETRY'):
        # Never resurrect a rehearsal, halted, outage or previously unprocessed
        # original merely because its later correction arrived in a healthy run.
        raise ValueError('P2_CORRECTION_ORIGINAL_NOT_REJECTED_THIS_SESSION')
    from trading_app.p2.demo.workflow_execution import context
    from trading_app.p2.signals.workflow import entry_mode
    w, record = context(controller, original)
    events = [e for e in w.state['events'] if e is not record]
    if entry_mode(events, timestamp(record['context_at'])) != 'INDEPENDENT_IDEA':
        raise ValueError('P2_WORKFLOW_HEDGE_NOT_ENABLED')
    return derived


def verify_saved(controller, record):
    """Rebuild accepted provenance from retained sources before ownership binding."""
    saved = record.get('entry_correction')
    if not saved or saved.get('version') != VERSION:
        raise ValueError('P2_CORRECTION_SOURCE_UNAVAILABLE')
    correction = controller.journal.rows.get(saved['correction_revision'])
    if not correction or saved['original_revision'] not in controller.journal.rows:
        raise ValueError('P2_CORRECTION_SOURCE_UNAVAILABLE')
    pair = derive(controller.journal, correction)
    if pair is None or pair[1]['entry_correction'] != saved:
        raise ValueError('P2_CORRECTION_SOURCE_CHANGED')
    return pair[1]


def restore_idea(controller, workflow, event_record):
    """Build causal channel context; native evidence alone establishes ownership."""
    proposal = event_record.get('correction_proposal') if event_record else None
    if not proposal or proposal.get('status') != 'CORRECTED_CONTRACT_REVIEW_ONLY':
        return
    record = controller.engine.read()['signals'].get(fingerprint(proposal['source_key']), {})
    rows=[r for r in controller.journal.rows.values() if r['provider_id']==workflow.provider
          and r['observation']['chat_id']==workflow.chat_id
          and r['observation']['message_id']==event_record['message_id']
          and digest(asdict(observation_from_row(r)))==proposal['correction_revision']]
    if len(rows)!=1:
        return
    pair=derive(controller.journal,rows[0])
    if pair is None:return
    derived=pair[1]
    if record.get('entry_correction'):
        # A later alternative correction must not rewrite the accepted contract.
        derived=verify_saved(controller,record)
        if record['entry_correction']['correction_revision']!=rows[0]['revision']:return
    parsed = derived['signal_parse']; key = str(derived['observation']['message_id'])
    if key in workflow.state['ideas']:return
    workflow.state['ideas'][key] = dict(side=parsed['side'], at=event_record['context_at'],
        source_key=derived['key'], sl=parsed['stop_loss'], entry_low=parsed['entry_low'],
        entry_high=parsed['entry_high'], targets=dict(parsed['targets']), mode='INDEPENDENT_IDEA',
        invalidated=False, broker_status='REQUIRES_NATIVE_EVIDENCE',
        correction_message_id=event_record['message_id'])
    workflow.state['nodes'][str(event_record['message_id'])]['targets'] = [key]
