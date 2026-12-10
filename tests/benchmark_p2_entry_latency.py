"""Repeatable fresh-entry benchmark with an in-process MT5 bridge and no network."""
from copy import deepcopy
from statistics import median
from math import ceil
from time import perf_counter

from test_p2_account_messages import AccountMessageTests
from trading_app.p2.shadow.inputs import fingerprint
from trading_app.p2.storage.journal import atomic_json


def seed(account, count, *, complete=False):
    if not count:
        return
    first = ('NEW TRADE IDEA\nXAUUSD BUY 3000\nTP1: 3005\nTP2: 3006\nSL: 2998\n'
             'Trade accordingly and only trade with money you can afford to LOSE.' if complete else 'OPEN GOLD BUYS')
    account.send(first, 1)
    account.send('CLOSE HERE', 2, 1)
    controller = account.session.controller
    controller.reconcile()
    broker = controller.broker
    ledger = broker.read()
    engine = controller.engine.read()
    sample = next(iter(ledger['attempts'].values()))
    assert sample['status'] == 'CLOSED'
    template = [d for d in account.f.n.deals if d.position_id == sample['position_id']]
    assert {d.entry for d in template} == {0, 1}
    net = float(sample['evidence']['net_realized_usd'])
    # Recreate ticket-addressable closed allocations. For an odd count, the
    # final group carries a proven unsent runner, as in a rejected second leg.
    for i in range(count - 2):
        ordinal = i // 2
        key = fingerprint(['archive', ordinal])
        alloc = i % 2 + 1
        client = fingerprint([key, alloc])
        ticket = 100000 + i
        attempt = deepcopy(sample)
        req = dict(attempt['request'], client_key=client, signal_key=key, allocation=alloc)
        attempt.update(request=req, position_id=ticket, order_ticket=ticket)
        ticket_ids = []
        for j, original in enumerate(template):
            deal = deepcopy(original)
            deal.position_id = ticket
            deal.order = ticket if deal.entry == 0 else 200000 + i
            deal.ticket = 300000 + 2*i + j
            ticket_ids.append(deal.ticket)
            account.f.n.deals.append(deal)
        attempt['deal_ticket'] = ticket_ids[0]
        attempt['evidence'] = dict(sample['evidence'], client_key=client, position_id=ticket, deal_tickets=ticket_ids)
        ledger['attempts'][client] = attempt
        record = engine['signals'].setdefault(key, dict(state='SETTLED', revision=key, allocations=[1,2], legs=[]))
        record['legs'].append(dict(request=req, status='CLOSED'))
        if alloc == 1 and i == count-3:
            record.update(completion='PAIR_WITH_UNSENT_ALLOCATIONS', unsent_allocations=[2])
            record['legs'].append(dict(status='NOT_SENT', request=dict(req, allocation=2, client_key=fingerprint([key,2]))))
    account.f.m.account.balance += (count - 2) * net
    account.f.m.account.equity = account.f.m.account.balance
    atomic_json(broker.path, ledger)
    atomic_json(controller.engine.path, engine)
    controller.reconcile()
    assert not controller.engine.read()['halted']


def sample(count, legs=2, open_group=False):
    from test_p2_trade_group_mode import GroupExecutionTests
    fixture = GroupExecutionTests() if legs == 3 else AccountMessageTests()
    try:
        if legs == 3:
            fixture.setup_account('0.05')
            a = fixture.a
            a.f.b.trades_per_group = 2
        else:
            a = fixture
            a.setUp()
        seed(a, count, complete=open_group)
        a.f.b.trades_per_group = legs
        if open_group:
            a.send('NEW TRADE IDEA\nXAUUSD SELL 3000\nTP1: 2995\nTP2: 2994\nTP3: 2980\nSL: 3003\nTrade accordingly and only trade with money you can afford to LOSE.', 8)
            assert len(a.f.n.positions) == legs, a.session.controller.last_message_decision
        calls = []
        send = a.f.m.order_send
        def timed(req):
            calls.append(perf_counter())
            return send(req)
        a.f.m.order_send = timed
        started = perf_counter()
        text = ('NEW TRADE IDEA\nXAUUSD BUY 3000\nTP1: 3005\nTP2: 3006\nTP3: 3020\nSL: 2998\nTrade accordingly and only trade with money you can afford to LOSE.'
                if open_group else 'OPEN EXTRA GOLD BUYS')
        a.send(text, 10)
        assert len(calls) == legs, a.session.controller.last_message_decision
        return max(calls)-started
    finally:
        fixture.doCleanups()


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--legs', choices=(2, 3), type=int, default=2)
    parser.add_argument('--open-group', action='store_true', help='Keep another group open during a full entry')
    args = parser.parse_args()
    legs = args.legs
    for count in (0, 89, 500):
        times = sorted(sample(count, legs, args.open_group) for _ in range(5))
        print(f'{legs} legs, {count} historical closures, 5 groups: median={median(times):.3f}s '
              f'p95={times[ceil(.95*len(times))-1]:.3f}s worst={max(times):.3f}s '
              f'over_3s={sum(t >= 3 for t in times)}', flush=True)
