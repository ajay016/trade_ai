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
            if controller.stopping():
                # No native call is interrupted here: synchronous order processing
                # finishes before the event loop can perform this cancellation.
                # Execution faults disarm orders but keep the recorder alive.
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
    return recover_verified_broker(broker,settings,audit_path,clock)


def recover_verified_broker(broker, settings, audit_path, clock):
    """Shared evidence reconciliation after caller-specific binding validation.

    Legacy callers must bind consent; product callers must hold their account
    session locks and verify the immutable account binding. This never grants send.
    """
    broker.permit = None
    native = broker.reconcile()
    broker.review_account_movements = True
    try:
        facts = broker.snapshot(require_fresh_quote=False)
    finally:
        broker.review_account_movements = False
    from .engine import account_mode_allowed
    # Recovery must use the same bound account mode as entry. A live product
    # binding is valid here; legacy demo settings must still reject live facts.
    mode_allowed = account_mode_allowed(facts, settings)
    if mode_allowed and all(facts[k] for k in ('hedging', 'connected')) and facts.get('terminal_algo_trading') is False:
        raise ValueError('P2_DEMO_TERMINAL_ALGO_TRADING_OFF')
    if not mode_allowed or not all(facts[k] for k in ('hedging', 'connected', 'trade_allowed')):
        raise ValueError('P2_DEMO_ACCOUNT_OR_TERMINAL_INVALID')
    if facts['positions'] or facts['pending_orders']:
        return recover_owned_exposure(broker, settings, native, facts, audit_path, clock)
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
            settled_unsent = (record.get('completion') == 'UNSENT_QUOTE_MOVED' or
                              (record.get('completion') == 'PAIR_PREFLIGHT_REJECTED' and
                               record.get('unsent_allocations') == record.get('allocations', [1, 2])))
            if (not legs and settled_unsent
                    and record['state']=='SETTLED' and
                    not any(a['request']['signal_key']==signal_key for a in native['attempts'].values())):
                continue
            if not legs and any((q.get('allocation') == 1 or q.get('allocations') == record.get('allocations', [1, 2])) and
                    q.get('native_send_attempted') is False for q in record.get('quote_rejections', [])):
                # A crash between a proven-unsent recheck and its next engine
                # intent may leave zero legs. Require both account-bound unused
                # reservations and the intact native journal; never replay entry.
                from trading_app.p2.demo.native_groups import NativeGroups
                group = NativeGroups(broker).store().read()['groups'].get(signal_key, {})
                reservations = group.get('legs', {})
                if (sorted(r['allocation'] for r in reservations.values()) == record.get('allocations', [1, 2])
                        and all(r['state'] == 'RESERVED' and not r['seen_open']
                                and k not in native['attempts'] for k,r in reservations.items())
                        and not any(a['request']['signal_key'] == signal_key
                                    for a in native['attempts'].values())):
                    record.update(state='SETTLED',completion='UNSENT_QUOTE_MOVED',
                                  unsent_allocations=record.get('allocations', [1, 2]),recovered_at=clock().isoformat())
                    continue
            expected = record.get('allocations', [1, 2])
            present = [leg['request']['allocation'] for leg in legs]
            if (not present or len(present) != len(set(present)) or not set(present) <= set(expected)
                    or 'allocations' in record and sorted(present) != expected):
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


def recover_owned_exposure(broker, settings, native, facts, audit_path, clock):
    """Clear a halt only after exact owned exposure is reconciled; never send.

    Open positions are not a reason to require liquidation. Unknown sends,
    half-completed replacements and unmatched engine/native records still block.
    """
    engine = Engine(broker.engine_path, settings, clock)
    if not engine.path.exists():
        manual = facts.get('manual_exposure', {})
        # First product activation has no engine history. Only an empty native
        # ledger and positively identified manual exposure permit initialization;
        # missing bot history or foreign EA positions must never be adopted.
        if (getattr(broker, 'product_binding', None) is None or native['attempts']
                or not manual.get('policy') or manual.get('unowned')
                or any(p.get('signal_key') != 'MANUAL_EXPOSURE'
                       for p in facts['positions'] + facts['pending_orders'])):
            raise ValueError('P2_DEMO_EXECUTION_STATE_MISSING')
        state = engine.read() | {'account_key': facts['account_key'], 'halted': True}
    else:
        state = engine.reconcile(broker, monitoring=True)
    allowed = {'FILLED','PENDING','CLOSED','CANCELED','EXPIRED','REJECTED'}
    if (any(r['state'] not in {'OPEN_PAIR','OPEN_PARTIAL','PENDING_PAIR','SETTLED'}
            for r in state['signals'].values())
            or any(t['state'] in {'CLOSING','REQUIRES_REVIEW','ENTRY_ATTEMPTED'}
                   for t in state.get('replacements',{}).values())):
        raise ValueError('P2_DEMO_RECONCILIATION_REQUIRED')
    covered = set(); seen = set()
    for key, record in state['signals'].items():
        for leg in record['legs']:
            request = leg['request']; client = request['client_key']
            if client in seen or request['signal_key'] != key:
                raise ValueError('P2_DEMO_RECONCILIATION_REQUIRED')
            seen.add(client)
            attempt = native['attempts'].get(client)
            if (attempt is None and leg.get('status')=='NOT_SENT'
                    and record.get('completion')=='PAIR_WITH_UNSENT_ALLOCATIONS'):
                from trading_app.p2.demo.native_groups import NativeGroups, contract
                reserved = NativeGroups(broker).store().read()['groups'].get(key,{}).get('legs',{}).get(client)
                if not reserved or reserved['request_digest']!=contract(request):
                    raise ValueError('P2_DEMO_RECONCILIATION_REQUIRED')
                continue  # Preserve prior durable no-send recovery; never fill it.
            if (client in covered or not attempt or request['signal_key'] != key
                    or attempt['request'] != request or attempt['status'] not in allowed
                    or leg['status'] != attempt['status']):
                raise ValueError('P2_DEMO_RECONCILIATION_REQUIRED')
            covered.add(client)
    if covered != set(native['attempts']):
        raise ValueError('P2_DEMO_RECONCILIATION_REQUIRED')
    filled = {k for k,a in native['attempts'].items() if a['status']=='FILLED'}
    pending = [a for a in native['attempts'].values() if a['status']=='PENDING']
    # Manual rows are observed separately, never inserted into engine ownership.
    manual=facts.get('manual_exposure',{})
    positions=[p for p in facts['positions'] if not (manual.get('policy') and p.get('signal_key')=='MANUAL_EXPOSURE')]
    orders=[p for p in facts['pending_orders'] if not (manual.get('policy') and p.get('signal_key')=='MANUAL_EXPOSURE')]
    if (manual.get('unowned') or len(positions)!=len(filled)
            or {p.get('client_key') for p in positions}!=filled
            or len(orders)!=len(pending)
            or any(p['signal_key'] not in state['signals'] for p in orders)):
        raise ValueError('P2_DEMO_RECOVERY_UNOWNED_EXPOSURE')
    atomic_json(engine.path, state | {'halted':True})
    from trading_app.p2.demo.native_groups import NativeGroups
    groups = NativeGroups(broker).sync()
    if groups['status']=='BLOCKED':
        raise ValueError('P2_GROUP_RECONCILIATION_REQUIRED')
    report = dict(status='P2_DEMO_RESTART_CHECK_PASSED', checked_at=clock().isoformat(),
                  orders_enabled=False, orders_sent_this_command=0,
                  recovered_partial_pairs=0, tracked_attempts=len(native['attempts']),
                  open_position_count=len(facts['positions']), pending_order_count=len(facts['pending_orders']),
                  manual_exposure=manual,
                  group_reservations=groups, open_positions_preserved=True,
                  interpretation='HALT_CLEARED_AFTER_OWNED_EXPOSURE_RECONCILIATION_START_SEPARATELY')
    report.update({k:facts[k] for k in ('balance_usd','equity_usd','realized_net_usd','loss_used_usd')})
    report.update({k:facts.get(k,'0') for k in ('external_cashflow_usd','external_realized_net_usd')})
    # Publish evidence before clearing the halt. Neither operation arms the broker.
    atomic_json(audit_path,report)
    atomic_json(engine.path,state | {'halted':False})
    engine.path.with_suffix('.stop').unlink(missing_ok=True)
    return report
