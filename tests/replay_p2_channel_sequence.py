"""Offline controller sequence replay using private saved messages and broker ticks.

This uses test doubles only. It cannot connect to MT5 or Telegram. Historical
message versions and assumed receipts are not a reconstructed live event stream.
"""
import argparse
from dataclasses import replace
from datetime import datetime, UTC
import json
from pathlib import Path
import tempfile
from html import escape
from unittest.mock import patch

import numpy as np
import test_p2_stop_distance as fixtures


def replay(rows, ticks, *, balance=438.55, receipt_delay=.5, monitor_idle=True, monitor_events=False, pending=False, diagnostics=False, broker_float_residue=False, progress=None):
    # Materialize columns once: archive access otherwise decompresses per tick,
    # and strided structured-array timestamps cause repeated searchsorted copies.
    # This changes storage layout only, never quote values or ordering.
    ticks = {name: np.ascontiguousarray(ticks[name]) for name in ('time_msc','bid','ask')}
    fixture = fixtures.StopLifecycleTests()
    from test_p2_demo import DemoTests
    # Core unit fixtures shorten signal age to ten seconds. Historical replay
    # must use the approved 300-second publication window before ledger setup.
    with patch.object(DemoTests,'signal_age_seconds','300',create=True):fixture.setUp()
    f = fixture.f
    try:
        from trading_app.p2.storage.journal import Journal
        from trading_app.p2.signals.synthetic import CHAT
        providers = {r['provider_id'] for r in rows}
        if len(providers) != 1:
            raise ValueError('Replay one provider at a time')
        f.f.journal = Journal(f.n.root/'replay-vip.jsonl', {CHAT: providers.pop()})
        pending_api = None
        if pending:
            from p2_replay_pending import PendingAPI
            pending_api = PendingAPI(f)
        f.c = f.f.make_controller()
        failure_context=[]
        fail=f.c.fail
        def tracked_fail(error):
            import traceback
            failure_context.append(dict(error=str(error),balance=f.m.account.balance,
                equity=f.m.account.equity,margin_free=f.m.account.margin_free,
                traceback=''.join(traceback.format_exception(error))))
            return fail(error)
        f.c.fail=tracked_fail
        if broker_float_residue:
            from math import nextafter, inf
            native_send=f.m.order_send
            def noisy_send(request):
                before={p.identifier for p in f.n.positions}
                result=native_send(request)
                # Model native double representation on new fills only; never
                # change requests, sizing, or the controller's admission rules.
                for p in f.n.positions:
                    if p.identifier not in before:
                        p.price_open=nextafter(p.price_open,inf)
                        for d in f.n.deals:
                            if d.position_id==p.identifier and d.entry==0:d.price=p.price_open
                return result
            f.m.order_send=noisy_send
        f.c.expires_at = None
        f.m.account.balance = f.m.account.equity = f.m.account.margin_free = balance
        from trading_app.p2.storage.journal import atomic_json
        ledger = f.b.read()
        assert not ledger['attempts']  # Only the newly created disposable fixture.
        ledger.update(baseline_equity=str(balance), starting_balance=str(balance))
        atomic_json(f.b.path, ledger)
        clock = f.n.clock
        start = min(datetime.fromisoformat(r['observation']['published_at']).timestamp() for r in rows)
        initial = clock.seconds
        epoch = clock.now().timestamp()
        cursor = -1
        closes = []
        decisions = []
        heartbeat = initial
        monitor_due = True
        waiting = False
        tick_count = 0
        skipped_consumed_ticks = 0

        def waiting_conditions():
            from trading_app.p2.demo.management_execution import read
            from trading_app.p2.demo.exit_conditions import WAITING_CODES
            return any(v in WAITING_CODES for e in read(f.b).get('events',{}).values()
                       for v in e.get('target_outcomes',{}).values())

        def update_tick(index):
            nonlocal cursor, monitor_due, tick_count
            if index <= cursor:
                raise AssertionError("REPLAY_QUOTE_TIME_REWIND")
            tick_count += 1
            cursor = index
            f.m.raw.bid, f.m.raw.ask = float(ticks['bid'][index]), float(ticks['ask'][index])
            # Shift both messages and quotes by the same offset into the isolated
            # fixture clock. Do not replace old quote timestamps with receipt time.
            seconds = int(ticks['time_msc'][index])/1000 - start
            f.m.raw.time_msc = int((epoch + seconds)*1000)
            if pending_api and pending_api.tick():
                monitor_due = True
            for i in range(len(f.n.positions)-1, -1, -1):
                p = f.n.positions[i]
                price = f.m.raw.bid if p.type == 0 else f.m.raw.ask
                sign = 1 if p.type == 0 else -1
                reason = (4 if sign*(price-p.sl) <= 0 else
                          5 if sign*(price-p.tp) >= 0 else None)
                if reason is not None:
                    monitor_due = True
                    profit = sign*(price-p.price_open)*p.volume*100
                    closes.append(dict(position=p.identifier, reason='SL' if reason==4 else 'TP',
                                       tick_msc=int(ticks['time_msc'][index]), price=price))
                    f.n.close(i, profit)
                    f.n.deals[-1].reason = reason
                    f.n.deals[-1].price = price
                    f.n.deals[-1].time_msc = f.m.raw.time_msc
            floating = sum((1 if p.type==0 else -1) *
                           ((f.m.raw.bid if p.type==0 else f.m.raw.ask)-p.price_open)*p.volume*100
                           for p in f.n.positions)
            f.m.account.equity = f.m.account.balance + floating
            f.m.account.margin_free = f.m.account.equity - 10*len(f.n.positions)

        def advance(target, monitor=True):
            nonlocal heartbeat, monitor_due, waiting, skipped_consumed_ticks
            limit = int((start + target-initial)*1000)
            end = int(np.searchsorted(ticks['time_msc'], limit, side='right'))
            for index in range(cursor+1, end):
                # Status can request another quote and recursively consume ticks.
                # Never replay those ticks against newly changed positions.
                if index <= cursor:
                    skipped_consumed_ticks += 1
                    continue
                clock.seconds = max(clock.seconds, initial+int(ticks['time_msc'][index])/1000-start)
                update_tick(index)
                if monitor and clock.seconds-heartbeat >= 5:
                    # Bulk history tests can omit known-healthy, no-op polls.
                    # Still poll waiting exits every five seconds, and reconcile
                    # quote-triggered exits and all messages. This is NOT a
                    # heartbeat/outage/durability test; those have separate tests.
                    heartbeat = clock.seconds
                    if ((not monitor_events or monitor_due or waiting)
                            and (monitor_idle or f.n.positions or f.m.orders_get() or monitor_due)):
                        monitor_due = False
                        f.c.status('CONNECTED_IDLE')
                        waiting = waiting_conditions()
                        heartbeat = clock.seconds
            clock.seconds = max(clock.seconds, target)

        # Native request checks consume time too: sample actual subsequent ticks
        # rather than holding a single quote fixed across both allocations.
        def quote(symbol):
            clock.sleep(.05)
            advance(clock.seconds, monitor=False)
            return f.m.raw
        f.m.symbol_info_tick = quote
        check_trace = []
        original_check = f.b.check
        def checked(request):
            try:
                result = original_check(request); reason = 'OK'
                return result
            except Exception as error:
                reason = str(error); raise
            finally:
                if diagnostics:
                    check_trace.append(dict(at=clock.now().isoformat(), price=request.get('price'),
                        sl=request.get('sl'), tp=request.get('tp'), allocation=request.get('allocation'),
                        bid=f.m.raw.bid, ask=f.m.raw.ask, reason=reason))
        f.b.check = checked
        for row in sorted(rows, key=lambda r:(r['observation']['published_at'],
                                               r['observation']['message_id'])):
            o = row['observation']
            advance(initial + datetime.fromisoformat(o['published_at']).timestamp()-start+receipt_delay)
            # In accelerated history tests, omit redundant flat-account heartbeats;
            # still run full status at every message; waiting exits also get timed polls.
            if not monitor_idle:
                f.c.status('CONNECTED_IDLE')
            before = len(f.n.sends), len(f.calls)
            trace_start = len(check_trace)
            positions_before = [vars(p).copy() for p in f.n.positions]
            published=datetime.fromtimestamp(epoch + datetime.fromisoformat(o['published_at']).timestamp()-start,UTC)
            event = replace(f.f.event(o['message_id']), published_at=published, text=o.get('text'), caption=o.get('caption'),
                            reply_to_message_id=o.get('reply_to_message_id'))
            f.c.persist([event])
            waiting = waiting_conditions()
            decision = f.decision(o['message_id'])
            from trading_app.p2.demo.management_execution import read as management_state
            from trading_app.p2.signals.management import interpret
            event_key = interpret(event, row['provider_id'])['event_id']
            management = management_state(f.b).get('events', {}).get(event_key, {})
            decisions.append(dict(message_id=o['message_id'], published_at=o['published_at'],
                outcome=decision.get('outcome'), opens=len(f.n.sends)-before[0],
                management_calls=len(f.calls)-before[1], open_positions=len(f.n.positions),
                halted=f.c.engine.read()['halted'], management_outcomes=management.get('outcomes', [])))
            if diagnostics:
                from trading_app.p2.shadow.inputs import fingerprint
                source = next(x for x in f.f.journal.rows.values() if x['observation']['message_id']==o['message_id'])
                entry = f.c.engine.read()['signals'].get(fingerprint(source['key']), {})
                decisions[-1]['diagnostic'] = dict(decision=decision, positions_before=positions_before,
                    quote_checks=check_trace[trace_start:], entry=entry, management=management)
                if management.get('plan') or decision.get('outcome')=='P2_LINKED_ENTRY_PARENT_AMBIGUOUS_OR_MISSING':
                    from trading_app.p2.demo.workflow_execution import context
                    w, rec = context(f.c,source)
                    decisions[-1]['diagnostic']['links'] = rec['links']
                    decisions[-1]['diagnostic']['ideas'] = w.state['ideas']
            if progress:progress(len(decisions),decisions[-1])
        return dict(assumptions={
            'receipt_delay_seconds': receipt_delay, 'idle_heartbeats_omitted': not monitor_idle, 'event_driven_monitoring': monitor_events, 'latest_saved_message_text': True,
            'max_signal_age_seconds': f.c.settings.max_signal_age_seconds,
            'max_processing_age_seconds': f.c.settings.max_processing_age_seconds,
            'original_edits_and_receipts_unknown': True, 'native_calls': 'FAKE_ONLY',
            'margin_per_position': 10, 'fills': 'request quote; stops/targets first crossing tick',
            'historical_quote_order': 'broker array order; not an outcome-invariance study',
            'purpose': 'workflow failure detection, NOT profitability proof'},
            broker_float_residue_injected=broker_float_residue,
            **(dict(management_requests=[dict(x) for x in f.calls],
                    management_state=management_state(f.b),
                    final_positions=[vars(p).copy() for p in f.n.positions]) if diagnostics else {}),
            execution_reasons=dict(f.c.execution_reasons),
            pending_events=pending_api.events if pending_api else [],
            ticks_processed=tick_count, consumed_ticks_skipped=skipped_consumed_ticks,
            decisions=decisions, closes=closes, simulated_allocations=len(f.n.sends),
            actual_orders_sent=0, halted=f.c.engine.read()['halted'],
            halt_reason=f.c.engine.read().get('halt_reason'),
            execution_error=str(getattr(f.c,'execution_error',None)),failure_context=failure_context)
    finally:
        fixture.doCleanups()


def render(result, rows):
    messages = {r['observation']['message_id']:r['observation'] for r in rows}
    table = []
    for d in result['decisions']:
        o = messages[d['message_id']]
        values = [d['message_id'], d['published_at'], o.get('text') or o.get('caption') or '',
                  d['outcome'], d['opens'], d['management_calls'], d['open_positions'],
                  ', '.join(d.get('management_outcomes', []))]
        table.append('<tr>'+''.join('<td>'+escape(str(v))+'</td>' for v in values)+'</tr>')
    return ('<!doctype html><meta charset="utf-8"><title>P2 message-sequence regression</title>'
            '<style>body{font:16px system-ui;margin:30px}table{border-collapse:collapse;width:100%}'
            'th,td{padding:9px;border:1px solid #ccc;text-align:left;white-space:pre-wrap;vertical-align:top}'
            'th{background:#eee}p{max-width:1000px}</style>'
            '<h1>October 20 message-sequence regression</h1>'
            '<p><b>Offline workflow replay, not actual trade profitability.</b> Latest retrieved '
            'message versions, assumed 0.5-second receipts, saved broker ticks and fake broker '
            'fills. Original edits/arrival times after the halt are unknown. '
            'Times below are UTC; add six hours for Dhaka.</p>'
            f'<p>Messages: {len(result["decisions"])}; simulated allocations: '
            f'{result["simulated_allocations"]}; controller halted: {result["halted"]}; '
            'actual orders from this replay: 0.</p>'
            '<p>A parsed instruction may still be blocked by group capacity, SL20/skip30, '
            'broker geometry or ambiguous trade linkage. The table retains those outcomes.</p>'
            '<table><tr><th>Message</th><th>Published UTC</th><th>Saved text</th>'
            '<th>Decision</th><th>New allocations</th><th>Management calls</th>'
            '<th>Open allocations</th><th>Management reasons</th></tr>'
            +''.join(table)+'</table>')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--messages', required=True)
    parser.add_argument('--ticks', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--html')
    args = parser.parse_args()
    scratch = Path('data/reliability_test_temp').resolve()
    scratch.mkdir(parents=True, exist_ok=True)
    tempfile.tempdir = str(scratch)
    rows = json.loads(Path(args.messages).read_text(encoding='utf-8'))
    with np.load(args.ticks, allow_pickle=False) as ticks:
        result = replay(rows, ticks)
    Path(args.output).write_text(json.dumps(result, indent=2), encoding='utf-8')
    if args.html:
        Path(args.html).write_text(render(result, rows), encoding='utf-8')
    print(json.dumps(result, indent=2))
