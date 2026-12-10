"""Reconcile immutable broker history without treating cashflow as trading P&L."""
from decimal import Decimal
import json

from trading_app.p2.shadow.inputs import timestamp
from trading_app.p2.storage.journal import WriterLock, atomic_json


def reconcile(broker, state, balance, closed_net, known_tickets, *, deals=None):
    from trading_app.p2.demo.native_broker import signed
    path = broker.path.with_suffix('.movements.json')
    difference = signed(balance) - signed(state['starting_balance']) - closed_net
    if (getattr(broker,'product_binding',None) is None and not path.exists()
            and abs(difference) <= Decimal('0.02')):
        return Decimal(0), Decimal(0), Decimal(0)
    with WriterLock(path.with_suffix('.lock')):
        old = json.loads(path.read_text()) if path.exists() else None
        binding = broker.account_key()
        if old and old['account_key'] != binding:
            raise ValueError('P2_DEMO_MOVEMENT_BINDING_CHANGED')
        start = timestamp(state['started_at'])
        from .account_history import history_window
        if deals is None:
            deals = history_window(broker.source,'history_deals_get',start, broker.clock())
        if deals is None or len(deals) > 10000:
            raise ValueError('P2_DEMO_ACCOUNT_HISTORY_UNAVAILABLE')
        events = {}; manual_events = set(); cash_events = set(); seen = set(); external = cash = losses = Decimal(0)
        own_positions = {a.get('position_id') for a in state['attempts'].values()} - {None, 0}
        own_orders = {a.get('order_ticket') for a in state['attempts'].values()} - {None, 0}
        from .test_deal_proof import checked_deals
        approved_external=checked_deals(broker)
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
            if getattr(broker.source,'source_clock','utc')=='icmarkets-server':
                from datetime import UTC,datetime
                from .account_history import utc_fill_time
                at=round(1000*utc_fill_time(broker.source,datetime.fromtimestamp(at/1000,UTC)).timestamp())
            # The initial balance already includes pre-ledger history.
            if at < int(start.timestamp() * 1000):
                continue
            amounts = {k: str(signed(getattr(deal, k))) for k in ('profit', 'commission', 'swap', 'fee')}
            net = sum((signed(v) for v in amounts.values()), Decimal(0))
            kind = int(deal.type)
            proof=approved_external.get(str(ticket))
            external_test=bool(proof and proof['position']==getattr(deal,'position_id',0)
                and proof['symbol']==getattr(deal,'symbol',None) and
                (getattr(deal,'entry',None)==1 or proof['entry_order']==getattr(deal,'order',0)))
            if (getattr(deal, 'magic', 0) == 26091801 and not external_test or
                    getattr(deal, 'position_id', 0) in own_positions or
                    getattr(deal, 'order', 0) in own_orders):
                raise ValueError('P2_DEMO_UNMAPPED_CONTROLLER_DEAL')
            if kind == 2:  # MT5 balance deposit/withdrawal; not trading profit.
                cash += net
                # Only an explicit, unowned balance operation may be admitted
                # automatically. Missing identity fields are not proof of zero.
                if (getattr(deal,'magic',None)==0 and getattr(deal,'order',None)==0
                        and getattr(deal,'position_id',None)==0
                        and not str(getattr(deal,'comment','')).startswith('p2')):
                    cash_events.add(str(ticket))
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
            # Product accounts can receive deposits/withdrawals while running.
            # Exact full-history balance matching above is mandatory; original
            # anchors and accumulated trading losses are never reset here.
            new_events=set(events)-set((old or {}).get('events',{}))
            admissible=manual_events | (cash_events if getattr(broker,'product_binding',None) is not None else set())
            # An empty first audit is harmless only after the same complete
            # broker-history and identity checks. Net-zero manual activity must
            # not conceal realized losses simply because balance is unchanged.
            verified_movement=enabled(broker) and (bool(new_events) or not events and old is None) and new_events<=admissible
            if not verified_movement and (broker.permit is not None or not getattr(broker, 'review_account_movements', False)):
                raise ValueError('P2_DEMO_ACCOUNT_MOVEMENTS_REQUIRE_RESUME')
            atomic_json(path, audit)
        return cash, external, losses
