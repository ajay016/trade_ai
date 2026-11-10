"""Validate a history-proven remainder without rewriting the original order."""
from trading_app.p2.shadow.inputs import fingerprint, number


def volume_confirmed(request, evidence):
    if evidence.get('volume') == request['volume']:
        return True
    proof = evidence.get('partial_reduction')
    if not isinstance(proof, dict) or evidence.get('history_verified') is not True:
        return False
    try:
        original = number(request['volume'], positive=True)
        remaining = number(evidence['volume'], positive=True)
        closed = number(proof['closed_volume'], positive=True)
        return (proof.get('request_digest') == fingerprint(request)
                and proof.get('position_id') == evidence.get('position_id')
                and type(proof.get('position_id')) is int and proof['position_id'] > 0
                and number(proof['original_volume']) == original
                and number(proof['remaining_volume']) == remaining
                and remaining < original and remaining + closed == original)
    except (KeyError, TypeError, ValueError):
        return False


def reduced_since(request, evidence, previous_volume):
    """Only a broker-proven reduction may refresh an older management target."""
    try:
        return (bool(evidence.get('partial_reduction')) and volume_confirmed(request,evidence)
                and number(evidence['volume'],positive=True) < number(previous_volume,positive=True)
                <= number(request['volume'],positive=True))
    except (KeyError,TypeError,ValueError):
        return False


def final_exit_by_tp(closing, tp_reason):
    """Partial manual exits do not erase a subsequent broker TP completion.

Only called after native position/direction/volume-history verification. A
multi-deal close needs an unambiguous final broker timestamp; tied final deals
must all be TP executions. Missing timing never guesses a TP trigger.
"""
    if len(closing)==1:return getattr(closing[0],'reason',None)==tp_reason
    if not closing:return False
    times=[getattr(d,'time_msc',0) for d in closing]
    if any(type(t) is not int or t<=0 for t in times):return False
    last=max(times)
    return all(getattr(d,'reason',None)==tp_reason for d,t in zip(closing,times) if t==last)
