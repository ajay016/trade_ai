"""Account-local evidence for opt-in channel sizing; never submits an order."""
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from .account_history import history_window, utc_fill_time
from trading_app.p2.shadow.inputs import number


def signed(value):
    value = Decimal(str(value))
    if not value.is_finite():
        raise ValueError('INVALID_LOSS_EVIDENCE')
    return value


def requested(row):
    """Only reviewed, interpreted instructions; never scan arbitrary commentary."""
    # Re-entry may reuse a saved contract. Do not inherit its old size suffix or
    # rewrite the historic contract digest; read the NEW instruction instead.
    marker = None if row.get('context_entry') else row.get('signal_parse', {}).get('provider_size_instruction')
    if marker == 'DOUBLE_LOTSIZE_OWNER_SIZE_UNCHANGED':
        return 2
    if marker == 'TRIPLE_LOTSIZE_OWNER_SIZE_UNCHANGED':
        return 3
    from trading_app.p2.signals.pipeline import observation_from_row
    from trading_app.p2.signals.workflow import understand
    intent = understand(observation_from_row(row), row['provider_id'])
    if intent.status != 'INTERPRETED':
        return 1
    sizes = [op.condition for op in intent.operations if op.action == 'SIZE']
    if sizes == ['DOUBLE_REQUEST_ONLY']:
        return 2
    if sizes == ['TRIPLE_REQUEST_ONLY']:
        return 3
    return 1


def decision(request, equity, evidence):
    """Price distances are explicit units, independent of broker pip conventions."""
    if type(request) is not int or request not in (1, 2, 3):
        raise ValueError('P2_CHANNEL_SIZE_REQUEST_INVALID')
    reason = 'NORMAL_LOTS'
    if request > 1 and evidence:
        if any(number(p['adverse_units']) >= 5 for p in evidence.get('open_positions', [])):
            reason = 'OPEN_POSITION_LOSS'
        elif any(p['sl_loss'] is True for p in evidence.get('closed_positions', [])[:3]):
            reason = 'RECENT_STOP_LOSS'
    multiplier = (3 if request == 3 and number(equity) > 2200 else 2) if reason != 'NORMAL_LOTS' else 1
    return multiplier, reason


def closed_positions(module, deals, open_ids):
    """Last three closed positions, not last three deals or partial reductions."""
    if deals is None:
        raise ValueError('HISTORY_UNAVAILABLE')
    exits = {}
    for deal in deals:
        if deal.type in (0, 1) and deal.entry in (1, 3) and deal.position_id not in open_ids:
            exits[deal.position_id] = max(exits.get(deal.position_id, (0, 0)),
                                         (deal.time_msc, deal.ticket))
    result = []
    for position_id in sorted(exits, key=exits.get, reverse=True)[:3]:
        rows = module.history_deals_get(position=position_id)
        if not rows:
            raise ValueError('POSITION_HISTORY_UNAVAILABLE')
        rows = sorted((d for d in rows if d.type in (0, 1)), key=lambda d: (d.time_msc, d.ticket))
        if (not rows or any(d.position_id != position_id or d.entry not in (0, 1, 3) for d in rows)
                or not any(d.entry == 0 for d in rows)
                or sum((number(d.volume) * (1 if d.entry == 0 else -1) for d in rows), Decimal(0)) != 0):
            raise ValueError('POSITION_HISTORY_INCOMPLETE')
        last = rows[-1]
        net = sum((sum((signed(getattr(d, field)) for field in ('profit', 'commission', 'swap', 'fee')), Decimal(0))
                   for d in rows), Decimal(0))
        result.append(dict(position_id=str(position_id), closed_at_msc=last.time_msc,
                           net_usd=str(net), sl_loss=last.reason == 4 and net < 0))
    return result


def observe(broker):
    """Read all account exposure, including manual trades. Uncertain facts never boost."""
    module = broker.source.module
    now = broker.clock()
    positions = module.positions_get()
    if positions is None:
        return dict(open_positions=[], closed_positions=[], status='EXPOSURE_UNAVAILABLE')
    open_evidence = []
    for p in positions:
        if p.type not in (0, 1):
            continue
        tick = module.symbol_info_tick(p.symbol)
        if tick is None:
            continue
        quote_time = utc_fill_time(broker.source, datetime.fromtimestamp(tick.time_msc / 1000, UTC))
        if not 0 <= (now - quote_time).total_seconds() <= float(broker.settings.max_quote_age_seconds):
            continue
        entry = number(p.price_open, positive=True)
        closing = number(tick.bid if p.type == 0 else tick.ask, positive=True)
        adverse = (entry - closing) * (1 if p.type == 0 else -1)
        open_evidence.append(dict(position_id=str(p.identifier), adverse_units=str(max(Decimal(0), adverse)),
                                  quote_at=quote_time.isoformat()))
    # Cache only closed history; a balance/exposure change invalidates it immediately.
    account = module.account_info()
    if account is None:
        return dict(open_positions=[], closed_positions=[], status='ACCOUNT_UNAVAILABLE')
    key = (str(account.balance), broker._exposure_version(positions))
    cached = getattr(broker, '_channel_history_cache', None)
    try:
        if cached and cached[0] == key and 0 <= (now - cached[1]).total_seconds() < 30:
            history = cached[2]
        else:
            # "Last three" has no age cutoff. Read available account history,
            # then fetch full position histories only for the three newest closes.
            deals = history_window(broker.source, 'history_deals_get', datetime(1970,1,1,tzinfo=UTC), now + timedelta(seconds=1))
            history = closed_positions(module, deals, {p.identifier for p in positions})
            broker._channel_history_cache = (key, now, history)
        status = 'OBSERVED'
    except (ValueError, TypeError, AttributeError, ArithmeticError):
        history, status = [], 'HISTORY_UNAVAILABLE'
    after = module.positions_get()
    account_after = module.account_info()
    if (after is None or account_after is None or str(account_after.balance) != key[0]
            or broker._exposure_version(after) != broker._exposure_version(positions)):
        return dict(open_positions=[], closed_positions=[], status='EXPOSURE_CHANGED')
    open_evidence = [p for p in open_evidence if 0 <= (broker.clock() - datetime.fromisoformat(p['quote_at'])).total_seconds()
                     <= float(broker.settings.max_quote_age_seconds)]
    return dict(open_positions=open_evidence, closed_positions=history, status=status)
