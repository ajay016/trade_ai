"""Proof and backoff for rejected SLTP changes; never retry an uncertain send."""
from datetime import timedelta

from trading_app.p2.shadow.inputs import timestamp
from trading_app.p2.storage.journal import atomic_json, WriterLock

PENDING = 'RETRY_PENDING'
# Explicit processing/price/stop rejections only. Timeout, connection failure,
# locked, accepted/placed and missing responses are deliberately excluded.
REJECTIONS = frozenset((10004, 10011, 10016, 10020, 10021, 10024, 10029))


def contract(position):
    return {k: str(getattr(position, k)) for k in
            ('identifier', 'ticket', 'type', 'symbol', 'volume', 'price_open', 'sl', 'tp')}


def unchanged(broker, request, action):
    from trading_app.p2.demo.management_execution import owned_position
    evidence = broker.evidence(request)
    if evidence.get('status') != 'FILLED':
        return False
    position = owned_position(broker, request, evidence)
    current=contract(position);before=action.get('before_position') or {}
    if current==before:return True
    from .partial_reduction import reduced_since
    return (current.keys()==before.keys()
            and all(current[k]==before[k] for k in current if k!='volume')
            and reduced_since(request,evidence,before.get('volume')))


def defer_rejection(broker, request, key):
    """Persist retry permission only after explicit rejection AND unchanged ownership."""
    from trading_app.p2.demo.management_execution import path, read
    with WriterLock(path(broker).with_suffix('.lock')):
        state = read(broker)
        action = state['actions'][key]
        from .entry_stop_recovery import enabled
        retryable_kind=(action['kind']=='SLTP' or
                        action['kind']=='CLOSE' and enabled(action['operation']))
        if (action['status'] != 'ATTEMPTED' or not retryable_kind
                or action.get('retcode') not in REJECTIONS
                or not unchanged(broker, request, action)):
            return False
        count = action.get('send_count', 1)
        delay = min(30, 2 ** min(count - 1, 5))
        action.update(status=PENDING,
                      next_retry_at=(broker.clock() + timedelta(seconds=delay)).isoformat())
        action.setdefault('rejections', []).append(dict(
            retcode=action['retcode'], checked_at=broker.clock().isoformat(),
            send_count=count))
        atomic_json(path(broker), state)
        return True


def retry_state(broker, request, previous, state):
    """Revalidate a saved rejection; a later instruction must win over old retries."""
    if any(a['client_key'] == request['client_key'] and a['sequence'] > previous['sequence']
           for a in state['actions'].values()):
        previous['status'] = 'SUPERSEDED_UPDATE'
        return False
    if previous.get('next_retry_at') and broker.clock() < timestamp(previous['next_retry_at']):
        return False
    if not unchanged(broker, request, previous):
        raise ValueError('P2_MANAGEMENT_RETRY_POSITION_CHANGED')
    return True
