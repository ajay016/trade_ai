"""Read-only preflight for isolated demo acceptance; never imports an order sender."""
from datetime import datetime, timezone
import hmac
import json
import math
from pathlib import Path
import sys
from types import SimpleNamespace


def probe(mt5, manifest, identity, *, now=None, running=None, inspect_exposure=False):
    from trading_app.p2.demo.account_adapter import identity_fingerprint
    from trading_app.p2.demo.account_history import utc_fill_time
    binding = manifest['binding']
    policy = SimpleNamespace(**manifest['settings'])
    result = dict(status='TERMINAL_UNAVAILABLE', orders_sent=0)
    if running is None:
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
        from reporting.mt5_source import running_terminal
        running=running_terminal
    # initialize() can launch a missing terminal without its protected login
    # configuration. A read-only diagnostic must never create that broken session.
    if not running(Path(binding['terminal_path']).resolve()):
        return result
    if not mt5.initialize(binding['terminal_path'], timeout=5000):
        return result
    try:
        account, terminal = mt5.account_info(), mt5.terminal_info()
        if (not account or not terminal or account.trade_mode != mt5.ACCOUNT_TRADE_MODE_DEMO
                or account.server != policy.expected_server
                or Path(terminal.path).resolve() != Path(binding['terminal_path']).resolve().parent
                or not hmac.compare_digest(identity_fingerprint(policy, account.login, identity.encode()),
                                           binding['identity_fingerprint'])):
            return dict(result, status='DEMO_IDENTITY_MISMATCH')
        positions, pending = mt5.positions_get(), mt5.orders_get()
        if positions is None or pending is None:
            return dict(result, status='EXPOSURE_UNAVAILABLE')
        result.update(positions=len(positions), pending=len(pending))
        if (positions or pending) and not inspect_exposure:
            return dict(result, status='ACCOUNT_NOT_FLAT')
        if inspect_exposure:
            result['position_details']=[{k:getattr(p,k) for k in
                ('identifier','ticket','type','symbol','volume','price_open','sl','tp')} for p in positions]
            result['pending_tickets']=[o.ticket for o in pending]
            spec=mt5.symbol_info(policy.broker_symbol)
            if not spec:return dict(result,status='SYMBOL_UNAVAILABLE')
            result.update(tick_size=spec.trade_tick_size,
                          stops_distance=spec.trade_stops_level*spec.point,
                          freeze_distance=spec.trade_freeze_level*spec.point)
        if not terminal.connected or not terminal.trade_allowed or not account.trade_allowed or not account.trade_expert:
            return dict(result, status='TRADING_PERMISSION_UNAVAILABLE')
        if not mt5.symbol_select(policy.broker_symbol, True):
            return dict(result, status='SYMBOL_UNAVAILABLE')
        quote = mt5.symbol_info_tick(policy.broker_symbol)
        if (not quote or not all(math.isfinite(v) for v in (quote.bid,quote.ask,quote.time_msc))
                or quote.time_msc<=0 or quote.bid <= 0 or quote.ask < quote.bid):
            return dict(result, status='QUOTE_UNAVAILABLE')
        stamp = utc_fill_time(SimpleNamespace(source_clock=manifest['source_clock']),
                              datetime.fromtimestamp(quote.time_msc / 1000, timezone.utc))
        # Sample after IPC returns. A tick arriving during initialize/read must
        # not be compared with the earlier start-of-probe timestamp.
        age = ((now or datetime.now(timezone.utc)) - stamp).total_seconds()
        result.update(quote_age_seconds=round(age, 3), bid=quote.bid, ask=quote.ask)
        if not 0 <= age <= float(policy.max_quote_age_seconds):
            return dict(result, status='STALE_QUOTE')
        # This proves a fresh quote, not that a later order will be accepted.
        return dict(result, status='ACCOUNT_NOT_FLAT' if positions or pending else 'FRESH_DEMO_QUOTE',
                    quote_status='FRESH_DEMO_QUOTE')
    finally:
        mt5.shutdown()


if __name__ == '__main__':
    import MetaTrader5
    data = json.load(sys.stdin)
    print(json.dumps(probe(MetaTrader5, data['manifest'], data['identity'],
                          inspect_exposure=data.get('inspect_exposure') is True)))
