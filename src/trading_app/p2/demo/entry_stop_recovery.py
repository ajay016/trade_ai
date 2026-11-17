"""Owner-approved crossed-entry exit, scoped to a fresh, durable stop instruction."""
from datetime import timedelta

from trading_app.p2.shadow.inputs import number, timestamp

POLICY = 'CLOSE_CROSSED_ENTRY_V1'


def enabled(operation):
    return (operation.get('action') == 'MOVE_SL_TO_ENTRY'
            and operation.get('entry_stop_policy') == POLICY)


def crossed(request, position, snapshot):
    direction = 1 if request['side'] == 'BUY' else -1
    quote = number(snapshot['bid' if direction == 1 else 'ask'], positive=True)
    return direction * (quote - number(position.price_open, positive=True)) <= 0


def defer_check(broker, state, key, action, reason, *, retry, details=None, record=False):
    """Return unsent proof for the locked sender to save; previews remain read-only."""
    if not record:
        from .management_execution import ManagementPreflightRejected
        raise ManagementPreflightRejected(reason)
    checks = action.setdefault('unsent_checks', [])
    checks.append(dict(reason=reason, at=broker.clock().isoformat(),
                       native_send_attempted=False, **(details or {})))
    action['status'] = 'RETRY_PENDING' if retry else reason
    if retry:
        delay = min(30, 2 ** min(len(checks) - 1, 5))
        action['next_retry_at'] = (broker.clock() + timedelta(seconds=delay)).isoformat()
    state['actions'][key] = action
    return state, None, action


def final_quote(broker, request, action, native):
    """Revalidate direction after preflight/durable write; no stale close conversion."""
    if not enabled(action['operation']):
        return
    from .management_execution import ManagementPreflightRejected, ManagementPositionClosed, owned_position, check_send_time
    from .management_retry import contract
    try:
        snapshot = broker.snapshot()
    except ValueError as error:
        if str(error) == 'P2_DEMO_STALE_QUOTE':
            raise ManagementPreflightRejected('P2_MANAGEMENT_QUOTE_STALE') from error
        raise
    check_send_time(broker, action['deadline'], snapshot['quote_at'])
    def closed(evidence):
        return (evidence.get('status')=='CLOSED' and evidence.get('history_verified') is True
                and evidence.get('client_key')==request['client_key']
                and evidence.get('position_id')==action['position_id'])
    evidence=broker.evidence(request)
    if closed(evidence):
        raise ManagementPositionClosed('P2_MANAGEMENT_TARGET_CLOSED_BEFORE_SEND')
    try:
        p = owned_position(broker, request, evidence)
    except ValueError as error:
        # TP/SL may execute between the history read and positions_get. A missing
        # ticket is not proof: re-read this allocation's broker closing history.
        if str(error)=='P2_MANAGEMENT_POSITION_NOT_OPEN' and closed(broker.evidence(request)):
            raise ManagementPositionClosed('P2_MANAGEMENT_TARGET_CLOSED_BEFORE_SEND') from error
        raise
    if contract(p) != action['before_position']:
        raise ValueError('P2_MANAGEMENT_POSITION_CHANGED')
    is_close = action['kind'] == 'CLOSE'
    if crossed(request, p, snapshot) != is_close:
        # Existing known-unsent cancellation rebuilds the decision under the same key.
        raise ManagementPreflightRejected('P2_MANAGEMENT_QUOTE_STALE')
    quote = number(snapshot['bid' if request['side'] == 'BUY' else 'ask'], positive=True)
    if not is_close:
        raw = broker.source.module.symbol_info(request['symbol'])
        distance = max(number(getattr(raw, 'trade_freeze_level', 0)),
                       number(getattr(raw, 'trade_stops_level', 0))) * number(snapshot['point'])
        direction = 1 if request['side'] == 'BUY' else -1
        if (direction * (quote-number(action['protection']['sl'])) <= distance
                or direction * (number(action['protection']['tp'])-quote) <= distance):
            raise ManagementPreflightRejected('P2_MANAGEMENT_QUOTE_STALE')
    else:
        native['price'] = float(quote)
    action['quote_at'] = snapshot['quote_at']
    action['entry_stop_decision'] = dict(policy=POLICY, entry=str(p.price_open),
        quote=str(quote), quote_side='BID' if request['side']=='BUY' else 'ASK',
        crossed=is_close, decision='CLOSE' if is_close else 'MOVE_SL')
