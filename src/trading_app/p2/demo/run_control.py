"""Cooperative shutdown and conservative, read-only broker recovery of a halt."""
import asyncio

from trading_app.p2.demo.controller import bind_consent
from trading_app.p2.demo.engine import Engine
from trading_app.p2.shadow.inputs import number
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
    """Never resend, close, reset loss budgets, or infer away an uncertain order."""
    broker.permit = None
    bind_consent(approval_path, settings, secret, broker)
    native = broker.reconcile()
    facts = broker.snapshot(require_fresh_quote=False)
    if not all(facts[k] for k in ('demo', 'hedging', 'connected', 'trade_allowed')):
        raise ValueError('P2_DEMO_ACCOUNT_OR_TERMINAL_INVALID')
    if facts['positions'] or facts['pending_orders']:
        raise ValueError('P2_DEMO_RESUME_REQUIRES_FLAT_ACCOUNT')
    if number(facts['loss_used_usd']) >= number(settings.loss_limit_usd):
        raise ValueError('P2_DEMO_LOSS_LIMIT')
    engine = Engine(broker.engine_path, settings, clock)
    state = engine.reconcile(broker, monitoring=True) if engine.path.exists() else None
    if any(a['status'] != 'CLOSED' for a in native['attempts'].values()):
        raise ValueError('P2_DEMO_RECONCILIATION_REQUIRED')
    if native['attempts'] and state is None:
        raise ValueError('P2_DEMO_EXECUTION_STATE_MISSING')
    if state and any(r['state'] != 'SETTLED' for r in state['signals'].values()):
        raise ValueError('P2_DEMO_RECONCILIATION_REQUIRED')
    report = {'status': 'P2_DEMO_RESTART_CHECK_PASSED', 'checked_at': clock().isoformat(),
              'orders_enabled': False, 'orders_sent_this_command': 0,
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
