"""Broker-evidenced account movements, admitted only by explicit read-only resume."""
from decimal import Decimal
import json

from trading_app.p2.shadow.inputs import timestamp
from trading_app.p2.storage.journal import WriterLock, atomic_json


def reconcile(broker, state, balance, closed_net, known_tickets):
    from trading_app.p2.demo.native_broker import signed
    path = broker.path.with_suffix('.movements.json')
    difference = signed(balance) - signed(state['starting_balance']) - closed_net
    if not path.exists() and abs(difference) <= Decimal('0.02'):
        return Decimal(0), Decimal(0), Decimal(0)
    with WriterLock(path.with_suffix('.lock')):
        old = json.loads(path.read_text()) if path.exists() else None
        binding = broker.account_key()
        if old and old['account_key'] != binding:
            raise ValueError('P2_DEMO_MOVEMENT_BINDING_CHANGED')
        start = timestamp(state['started_at'])
        deals = broker.source.module.history_deals_get(start, broker.clock())
        if deals is None or len(deals) > 10000:
            raise ValueError('P2_DEMO_ACCOUNT_HISTORY_UNAVAILABLE')
        events = {}; manual_events = set(); seen = set(); external = cash = losses = Decimal(0)
        own_positions = {a.get('position_id') for a in state['attempts'].values()} - {None, 0}
        own_orders = {a.get('order_ticket') for a in state['attempts'].values()} - {None, 0}
        for deal in deals:
            ticket = int(deal.ticket)
            if ticket <= 0 or ticket in seen:
                raise ValueError('P2_DEMO_DUPLICATE_ACCOUNT_DEAL')
            seen.add(ticket)
            if ticket in known_tickets:
                continue
            at = getattr(deal, 'time_msc', None)
            if at is None:
                at = int(deal.time) * 1000
            # The initial balance already includes pre-ledger history.
            if at < int(start.timestamp() * 1000):
                continue
            amounts = {k: str(signed(getattr(deal, k))) for k in ('profit', 'commission', 'swap', 'fee')}
            net = sum((signed(v) for v in amounts.values()), Decimal(0))
            kind = int(deal.type)
            if (getattr(deal, 'magic', 0) == 26091801 or
                    getattr(deal, 'position_id', 0) in own_positions or
                    getattr(deal, 'order', 0) in own_orders):
                raise ValueError('P2_DEMO_UNMAPPED_CONTROLLER_DEAL')
            if kind == 2:  # MT5 balance deposit/withdrawal; not trading profit.
                cash += net
            elif kind in (0, 1):
                external += net
                losses += max(Decimal(0), -net)
            elif net != 0:
                raise ValueError('P2_DEMO_UNSUPPORTED_ACCOUNT_MOVEMENT')
            if kind in (0,1) and getattr(deal,'magic',None)==0 and not str(getattr(deal,'comment','')).startswith('p2'):
                manual_events.add(str(ticket))
            events[str(ticket)] = dict(at=at, type=kind, amounts=amounts)
        if not known_tickets <= seen:
            raise ValueError('P2_DEMO_ACCOUNT_HISTORY_INCOMPLETE')
        if old and any(events.get(k) != v for k, v in old['events'].items()):
            raise ValueError('P2_DEMO_ACCOUNT_HISTORY_CHANGED')
        if abs(difference - cash - external) > Decimal('0.02'):
            error = ValueError('P2_DEMO_UNRECONCILED_BALANCE_CHANGE')
            error.diagnostics = dict(balance_usd=str(balance),
                starting_balance_usd=str(state['starting_balance']),
                controller_net_usd=str(closed_net), cashflow_usd=str(cash),
                external_net_usd=str(external), unexplained_usd=str(difference-cash-external))
            raise error
        broker.source.check_identity()
        audit = dict(account_key=binding, events=events, cashflow_usd=str(cash),
                     external_realized_usd=str(external), external_loss_usd=str(losses))
        if audit != old:
            from trading_app.p2.demo.manual_exposure import enabled
            # Only verified new manual trade events may reconcile during a run.
            # Deposits, unknown EA deals and changed history still require review.
            new_events=set(events)-set((old or {}).get('events',{}))
            manual_only=enabled(broker) and bool(new_events) and new_events<=manual_events
            if not manual_only and (broker.permit is not None or not getattr(broker, 'review_account_movements', False)):
                raise ValueError('P2_DEMO_ACCOUNT_MOVEMENTS_REQUIRE_RESUME')
            atomic_json(path, audit)
        return cash, external, losses
