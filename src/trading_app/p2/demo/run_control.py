"""Cooperative shutdown and conservative, read-only broker recovery of a halt."""
import asyncio

from trading_app.p2.demo.controller import bind_consent
from trading_app.p2.demo.engine import Engine
from trading_app.p2.storage.journal import atomic_json


async def supervise(controller, seconds):
    task = asyncio.create_task(controller.run(history_pages=0, live_seconds=seconds,
                                               max_reconnects=None if seconds is None else 5))
    try:
        while not task.done():
            if controller.stopping() or controller.execution_error:
                # No native call is interrupted here: synchronous order processing
                # finishes before the event loop can perform this cancellation.
                # A hung native call is handled by the parent's separate watchdog.
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
                return
            await asyncio.sleep(0.25)
        await task
    finally:
        if not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)


def recover_halt(broker, settings, approval_path, secret, audit_path, clock):
    """Never resend, close, erase loss history, or infer away an uncertain order."""
    broker.permit = None
    bind_consent(approval_path, settings, secret, broker)
    native = broker.reconcile()
    broker.review_account_movements = True
    try:
        facts = broker.snapshot(require_fresh_quote=False)
    finally:
        broker.review_account_movements = False
    if not all(facts[k] for k in ('demo', 'hedging', 'connected', 'trade_allowed')):
        raise ValueError('P2_DEMO_ACCOUNT_OR_TERMINAL_INVALID')
    if facts['positions'] or facts['pending_orders']:
        raise ValueError('P2_DEMO_RESUME_REQUIRES_FLAT_ACCOUNT')
    engine = Engine(broker.engine_path, settings, clock)
    state = engine.reconcile(broker, monitoring=True) if engine.path.exists() else None
    if any(a['status'] not in {'CLOSED','CANCELED','EXPIRED','REJECTED'} for a in native['attempts'].values()):
        raise ValueError('P2_DEMO_RECONCILIATION_REQUIRED')
    if native['attempts'] and state is None:
        raise ValueError('P2_DEMO_EXECUTION_STATE_MISSING')
    recovered_partial_pairs = 0
    if state:
        covered = set()
        seen = set()
        for signal_key, record in state['signals'].items():
            legs = record.get('legs', [])
            if (not legs and record.get('completion')=='UNSENT_QUOTE_MOVED'
                    and record['state']=='SETTLED' and
                    not any(a['request']['signal_key']==signal_key for a in native['attempts'].values())):
                continue
            if not legs and any(q.get('allocation') == 1 and
                    q.get('native_send_attempted') is False for q in record.get('quote_rejections', [])):
                # A crash between a proven-unsent recheck and its next engine
                # intent may leave zero legs. Require both account-bound unused
                # reservations and the intact native journal; never replay entry.
                from trading_app.p2.demo.native_groups import NativeGroups
                group = NativeGroups(broker).store().read()['groups'].get(signal_key, {})
                reservations = group.get('legs', {})
                if (len(reservations) == 2
                        and {r['allocation'] for r in reservations.values()} == {1,2}
                        and all(r['state'] == 'RESERVED' and not r['seen_open']
                                and k not in native['attempts'] for k,r in reservations.items())
                        and not any(a['request']['signal_key'] == signal_key
                                    for a in native['attempts'].values())):
                    record.update(state='SETTLED',completion='UNSENT_QUOTE_MOVED',
                                  unsent_allocations=[1,2],recovered_at=clock().isoformat())
                    continue
            if not 1 <= len(legs) <= 2:
                raise ValueError('P2_DEMO_RECONCILIATION_REQUIRED')
            for leg in legs:
                request = leg['request']; key = request['client_key']
                if key in seen:raise ValueError('P2_DEMO_RECONCILIATION_REQUIRED')
                seen.add(key)
                attempt = native['attempts'].get(key)
                if attempt is None:
                    # Only the account-bound group reservation plus the intact
                    # native journal can prove this failed BEFORE any send intent.
                    # Missing broker history after a persisted attempt is not this case.
                    from trading_app.p2.demo.native_groups import NativeGroups,contract
                    groups=NativeGroups(broker).store().read()['groups']
                    reserved=groups.get(request['signal_key'],{}).get('legs',{}).get(key)
                    if key in covered or not reserved or reserved['request_digest']!=contract(request):
                        raise ValueError('P2_DEMO_RECONCILIATION_REQUIRED')
                    leg['status']='NOT_SENT'
                    record['completion']='PAIR_WITH_UNSENT_ALLOCATIONS'
                    continue
                if (key in covered or not attempt or attempt['request'] != request or
                        attempt['status'] not in {'CLOSED','CANCELED','EXPIRED','REJECTED'}):
                    raise ValueError('P2_DEMO_RECONCILIATION_REQUIRED')
                covered.add(key)
                leg['status'] = attempt['status']
            # A one-leg pair is NOT a successful two-leg execution. It can be
            # retired only after exact native history proves every sent leg
            # closed and the account is flat. Never submit its missing leg.
            if len(legs) == 1 and record.get('completion')!='PAIR_WITH_UNSENT_ALLOCATIONS':
                record['completion'] = ('PARTIAL_PENDING_RETIRED' if legs[0]['request'].get('entry_kind')=='LIMIT'
                                        else 'PARTIAL_PAIR_CLOSED')
                recovered_partial_pairs += 1
            record['state'] = 'SETTLED'
        if covered != set(native['attempts']):
            raise ValueError('P2_DEMO_RECONCILIATION_REQUIRED')
        for transaction in state.get('replacements',{}).values():
            if transaction['state'] in {'CLOSING','REQUIRES_REVIEW','ENTRY_ATTEMPTED'}:
                transaction.update(state='RECOVERED_NO_REENTRY',recovered_at=clock().isoformat())
    # Publish settled/NOT_SENT proof while the halt still holds, then reconcile
    # reservations before claiming restart success. A crash here cannot arm entry.
    if state:atomic_json(engine.path,state | {'halted':True})
    from trading_app.p2.demo.native_groups import NativeGroups
    group_status=NativeGroups(broker).sync()
    if group_status['status']=='BLOCKED':raise ValueError('P2_GROUP_RECONCILIATION_REQUIRED')
    report = {'status': 'P2_DEMO_RESTART_CHECK_PASSED', 'checked_at': clock().isoformat(),
              'group_reservations': group_status,
              'orders_enabled': False, 'orders_sent_this_command': 0,
              'recovered_partial_pairs': recovered_partial_pairs,
              'balance_usd': facts['balance_usd'], 'equity_usd': facts['equity_usd'],
              'realized_net_usd': facts['realized_net_usd'],
              'external_cashflow_usd': facts.get('external_cashflow_usd', '0'),
              'external_realized_net_usd': facts.get('external_realized_net_usd', '0'),
              'tracked_attempts': len(native['attempts']), 'loss_used_usd': facts['loss_used_usd'],
              'open_position_count': 0, 'pending_order_count': 0,
              'interpretation': 'HALT_CLEARED_AFTER_FLAT_RECONCILIATION_START_SEPARATELY'}
    atomic_json(audit_path, report)
    # The durable stop remains until the reconciled engine is saved. A crash
    # before the final unlink still blocks trading; immutable attempts remain.
    if state:
        atomic_json(engine.path, state | {'halted': False})
    engine.path.with_suffix('.stop').unlink(missing_ok=True)
    return report
