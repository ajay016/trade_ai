"""Reporting checks for the existing native ledger contract; never order authority."""
from decimal import Decimal, InvalidOperation


def verified_history(attempt, *, allow_legacy_status=False):
    proof = attempt.get('evidence') or {}
    status = attempt.get('status')
    if proof.get('status') != status and not (allow_legacy_status and 'status' not in proof and proof.get('history_verified') is True):
        return False
    if proof.get('history_verified') is True:
        return True
    # Native FILLED evidence already reads the exact opening deal and current
    # position. Its history_verified flag is reserved for terminal outcomes.
    # Require the native identity/shape here; capture rows, ownership, costs and
    # current position are independently corroborated by attribution/projection.
    req = attempt.get('request') or {}
    ids = proof.get('deal_tickets')
    try:
        volume = Decimal(str(proof.get('volume')))
        same_volume = volume.is_finite() and volume > 0 and volume == Decimal(str(req.get('volume')))
    except (InvalidOperation, ValueError, TypeError):
        same_volume = False
    return (status == 'FILLED' and 'history_verified' not in proof
            and isinstance(req.get('client_key'), str) and bool(req['client_key'])
            and proof.get('client_key') == req['client_key']
            and proof.get('symbol') == req.get('symbol') and proof.get('side') == req.get('side')
            and proof.get('history_lookup') in ('POSITION', 'ORDER_TICKET', 'ORDER_TIME_WINDOW')
            and isinstance(ids, list) and len(ids) == 1 and type(ids[0]) is int and ids[0] > 0
            and type(proof.get('position_id')) is int and proof['position_id'] > 0 and same_volume)
