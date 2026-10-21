"""Disposable pending-order API for complete controller sequence tests."""
from types import SimpleNamespace as Bag


class PendingAPI:
    def __init__(self, fixture):
        self.f = fixture
        self.pending, self.history, self.events = [], [], []
        m = fixture.m
        constants = dict(TRADE_ACTION_PENDING=5, TRADE_ACTION_REMOVE=8,
            ORDER_TYPE_BUY_LIMIT=2, ORDER_TYPE_SELL_LIMIT=3, ORDER_FILLING_RETURN=2,
            ORDER_TIME_SPECIFIED=2, ORDER_STATE_PLACED=1, ORDER_STATE_PARTIAL=3,
            ORDER_STATE_FILLED=4, ORDER_STATE_CANCELED=2, ORDER_STATE_REJECTED=5,
            ORDER_STATE_EXPIRED=6)
        for k, v in constants.items():
            setattr(m, k, v)
        m.spec.order_mode = 127
        m.spec.expiration_mode = 15
        m.spec.trade_freeze_level = 0
        m.orders_get = lambda: tuple(self.pending)
        m.history_orders_get = lambda *a, **kw: tuple(o for o in self.history
            if 'ticket' not in kw or o.ticket == kw['ticket'])
        self.original = m.order_send
        m.order_send = self.send
        fixture.b.pending_enabled = True

    def send(self, request):
        if request['action'] == 8:
            order = next(o for o in self.pending if o.ticket == request['order'])
            self.finish(order, 2, 'CANCELED')
            return Bag(retcode=10009, order=order.ticket)
        if request['action'] != 5:
            return self.original(request)
        ticket = 100000 + len(self.history) + len(self.pending) + 1
        order = Bag(ticket=ticket, symbol=request['symbol'], type=request['type'],
            magic=request['magic'], type_time=request['type_time'],
            time_expiration=request['expiration'], volume_initial=request['volume'],
            volume_current=request['volume'], price_open=request['price'],
            sl=request['sl'], tp=request['tp'], position_id=0, state=1)
        self.pending.append(order)
        self.f.n.sends.append(dict(request))
        self.events.append(dict(order=ticket, event='PLACED'))
        return Bag(retcode=10008, order=ticket)

    def finish(self, order, state, event):
        self.pending.remove(order)
        order.state = state
        self.history.append(order)
        self.events.append(dict(order=order.ticket, event=event))

    def tick(self):
        f = self.f
        changed = False
        for o in list(self.pending):
            # Expiry wins at its exact timestamp. No fill after expiration.
            if f.n.clock.now().timestamp() >= o.time_expiration:
                self.finish(o, 6, 'EXPIRED'); changed = True
            elif (o.type == 2 and f.m.raw.ask <= o.price_open or
                  o.type == 3 and f.m.raw.bid >= o.price_open):
                self.finish(o, 4, 'FILLED'); changed = True
                o.position_id, o.volume_current = o.ticket, 0
                f.n.positions.append(Bag(identifier=o.ticket, ticket=o.ticket+1000,
                    type=o.type-2, symbol=o.symbol, volume=o.volume_initial,
                    price_open=o.price_open, sl=o.sl, tp=o.tp, profit=0, swap=0))
                f.n.deals.append(Bag(ticket=o.ticket+2000, order=o.ticket,
                    position_id=o.ticket, entry=0, type=o.type-2, symbol=o.symbol,
                    magic=o.magic, volume=o.volume_initial, price=o.price_open,
                    profit=0, commission=0, swap=0, fee=0,
                    time_msc=f.m.raw.time_msc))
        return changed
