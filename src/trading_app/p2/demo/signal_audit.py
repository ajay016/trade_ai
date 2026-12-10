"""Private, read-only signal decision timeline; never infer fills from intent."""
from decimal import Decimal
import re

from trading_app.p2.shadow.inputs import fingerprint, timestamp

EXPLANATIONS = {
    'P2_DEMO_REPLACEMENT_SAME_DIRECTION': 'The existing pair has the same direction; no replacement was made.',
    'P2_DEMO_REPLACEMENT_NOT_LOSING': 'The remaining open allocations were not losing; the existing pair was retained.',
    'P2_DEMO_REPLACEMENT_MARKET_ONLY': 'An incoming LIMIT instruction cannot reverse an active pair.',
    'P2_DEMO_REPLACEMENT_CHECK_REJECTED': 'The replacement failed its risk/margin/broker preview. Check the ledger for whether any earlier close already occurred.',
    'P2_DEMO_REPLACEMENT_SHADOW_QUALIFIED': 'A losing-only replacement qualified in shadow mode; no position was closed or replaced.',
    'P2_DEMO_REPLACEMENT_CLOSE_UNCONFIRMED': 'Closing an old allocation could not be confirmed. No replacement entry was sent; inspect broker evidence.',
    'P2_DEMO_ENTRY_DISTANCE': 'The checked entry price exceeded the approved distance from the signal entry.',
    'P2_DEMO_STALE_QUOTE': 'The broker quote was too old at the decision; the controller did not submit this signal.',
    'REHEARSAL_PASSED_REQUEST_CHECKS': 'The saved rehearsal passed checks; this record is not an order confirmation.',
    'P2_DEMO_FILL_UNCONFIRMED': 'Submission could not be confirmed then. Check the recorded broker result below; a fill may have occurred.',
    'OPEN_PAIR': 'The controller recorded a market-pair decision. Broker evidence below determines actual execution.',
    'PENDING_PAIR': 'The controller recorded a pending-pair decision. Pending acceptance does not prove a fill.',
    'HISTORY_ONLY': 'Recovered history or revision: this is not proof the original signal was received live.',
    'DECISION_IN_FLIGHT': 'The live receipt is under 30 seconds old; its decision may still be recorded.',
    'MISSING_DECISION': 'No saved decision was found after the grace period. Investigate; eligibility is not established.',
}


def safe_code(value):
    return value if isinstance(value,str) and re.fullmatch(r'[A-Z][A-Z0-9_]{0,99}',value) else 'UNRECOGNIZED_CODE'


def realized(attempt, key):
    evidence = attempt.get('evidence', {})
    if (attempt.get('status') != 'CLOSED' or evidence.get('status') != 'CLOSED'
            or evidence.get('client_key') != key or evidence.get('history_verified') is not True):
        return None
    try:
        values = evidence['broker_amounts_signed']
        amounts = {k: Decimal(str(values[k])) for k in ('profit','commission','swap','fee')}
        net = Decimal(str(evidence['net_realized_usd']))
        if not all(v.is_finite() for v in [net,*amounts.values()]) or sum(amounts.values()) != net:
            return None
        return {k:str(v) for k,v in amounts.items()} | {'net':str(net)}
    except (KeyError, ValueError, ArithmeticError):
        return None


def signal_detail(row, parsed, engine, native, now):
    obs=row['observation'];decision=row.get('demo_decision') or {}
    live=obs['capture_mode']=='LIVE_CAPTURE' and obs['kind']=='NEW'
    age=(now-timestamp(obs['observed_at'])).total_seconds()
    outcome=safe_code(decision.get('outcome')) if decision else (
        'HISTORY_ONLY' if not live else 'DECISION_IN_FLIGHT' if age<=30 else 'MISSING_DECISION')
    signal_key=fingerprint(row['key']);record=engine.get('signals',{}).get(signal_key,{})
    intended={leg['request']['client_key']:leg['request'] for leg in record.get('legs',[])}
    matched={k:a for k,a in native.get('attempts',{}).items() if a.get('request',{}).get('signal_key')==signal_key}
    # Show missing intended legs explicitly, while including native-only evidence.
    # This exposes partial execution rather than turning OPEN_PAIR into two fills.
    legs=[]
    for key in sorted(set(intended)|set(matched)):
        attempt=matched.get(key);request=(attempt or {}).get('request',intended.get(key,{}))
        mapping=(request.get('client_key')==key and (key not in intended or request==intended[key]))
        amounts=realized(attempt,key) if attempt and mapping else None
        allocation=request.get('allocation')
        legs.append({'allocation':allocation if allocation in (1,2,3) else None,
                     'state':safe_code(attempt.get('status')) if attempt else 'NOT_SUBMITTED',
                     'attempted_at':attempt.get('attempted_at') if attempt else None,
                     'history_verified':bool(attempt and mapping and attempt.get('evidence',{}).get('history_verified') is True),
                     'realized_signed_usd':amounts})
    net=(str(sum(Decimal(leg['realized_signed_usd']['net']) for leg in legs))
         if legs and all(leg['realized_signed_usd'] is not None for leg in legs) else None)
    delay=round((timestamp(obs['observed_at'])-timestamp(obs['published_at'])).total_seconds(),3) if live else None
    return {'provider':row['provider_id'], 'published_at':obs['published_at'],
            'observed_at':obs['observed_at'], 'capture_mode':obs['capture_mode'],
            'receipt_delay_seconds':delay, 'receipt_clock_warning':bool(delay is not None and delay<0),
            'side':parsed.side, 'outcome':outcome, 'decided_at':decision.get('decided_at'),
            'explanation':EXPLANATIONS.get(outcome,'Saved decision code; no more specific explanation is available in this report.'),
            'legs':sorted(legs,key=lambda x:x['allocation'] or 0), 'verified_closed_net_usd':net,
            'replacement':{k:v for k,v in engine.get('replacements',{}).get(signal_key,{}).items()
                           if k in ('policy','state','started_at','flat_at','completed_at','qualified','loss_used_after_close_usd')},
            'replacement_diagnostics':{k:v for k,v in decision.get('diagnostics',{}).items()
                if k in ('policy','floating_open_usd','open_allocations','checked_at','close_buffer_usd','projected_loss_used_usd')}}
