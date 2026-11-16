"""Read-only native demo boundary. Deliberately has no submission method."""
from decimal import Decimal
from .fill_mode import market_fill
import time

from trading_app.p2.shadow.inputs import number, timestamp


class NativeChecks:
    def __init__(self, source):
        self.source = source
        self.initial_equity = None

    def snapshot(self, *, require_fresh_quote=True):
        source = self.source
        source.check_identity()
        spec = source.specification()
        module = source.module
        # Use the validated response itself; a second unchecked account read can
        # disappear or switch identity between otherwise valid checks.
        account, terminal = source.check_identity(), module.terminal_info()
        positions, orders = module.positions_get(), module.orders_get()
        if positions is None or orders is None:
            raise ValueError('P2_DEMO_EXPOSURE_UNKNOWN')
        from .native_broker import signed
        equity = signed(getattr(account, 'equity', None))
        if self.initial_equity is None:
            self.initial_equity = equity
        source.check_identity()
        return {
            'broker': source.settings.broker_name, 'server': source.settings.broker_server,
            'symbol': source.settings.broker_symbol, 'currency': getattr(account, 'currency', None),
            'demo': getattr(account, 'trade_mode', None) == 0,
            'hedging': getattr(account, 'margin_mode', None) == 2,
            'connected': getattr(terminal, 'connected', None) is True,
            'terminal_algo_trading': getattr(terminal, 'trade_allowed', None),
            'trade_allowed': all((getattr(account, 'trade_allowed', False),
                                  getattr(account, 'trade_expert', False),
                                  getattr(terminal, 'trade_allowed', False),
                                  getattr(terminal, 'tradeapi_disabled', True) is False,
                                  spec['trade_enabled'])),
            # Rehearsal equity decline is reporting only, not an entry gate.
            # Execution retains separate reconciled historical-loss accounting.
            'loss_used_usd': str(max(Decimal(0), self.initial_equity - equity)),
            'loss_basis': 'SHADOW_SESSION_EQUITY_DECLINE_ONLY',
            'margin_free': str(signed(getattr(account, 'margin_free', None))),
            'equity_usd': str(equity),
            **self.quote_snapshot(require_fresh_quote=require_fresh_quote),
            **{k: spec[k] for k in ('volume_min', 'volume_max', 'volume_step',
                                   'stops_distance', 'tick_size', 'contract_size', 'point')},
            # Any existing account exposure blocks this first-pair rehearsal. Never
            # infer ownership from comments or silently ignore other symbols.
            'positions': [{'signal_key': 'EXISTING_EXPOSURE'} for _ in positions],
            'pending_orders': [True for _ in orders],
        }

    def quote_snapshot(self, *, require_fresh_quote=True):
        from trading_app.p2.demo.quote_guard import quote_facts,DecisionRejected
        settings=getattr(self,'settings',None)
        max_age=float(settings.max_quote_age_seconds) if settings else float(
            getattr(self,'quote_age_limit',self.source.settings.mt5_max_tick_age_seconds))
        try:
            facts,self.last_quote_diagnostics=quote_facts(self.source,max_age,require_fresh_quote,time.sleep)
            return facts
        except DecisionRejected as error:
            self.last_quote_diagnostics=error.diagnostics
            raise

    def check_pair(self, requests, snapshot, settings):
        from .account_funds import require_entry_funds
        require_entry_funds(snapshot)
        if requests[0].get('entry_kind')=='LIMIT':
            from trading_app.p2.demo.pending import check_limit_pair
            return check_limit_pair(self,requests,snapshot,settings)
        module = self.source.module
        raw = module.symbol_info(settings.broker_symbol)
        filling=market_fill(raw,product=hasattr(self,'product_binding'))
        margins, losses, checks = [], [], []
        for request in requests:
            self.source.check_identity()
            direction = 1 if request['side'] == 'BUY' else -1
            side = module.ORDER_TYPE_BUY if direction == 1 else module.ORDER_TYPE_SELL
            price = number(request['price'])
            worst = price + direction * number(settings.slippage_buffer)
            volume = float(request['volume'])
            # Margin calculation ignores pending/open positions. The caller rejects
            # all exposure, and we sum both legs instead of checking each in isolation.
            margin = module.order_calc_margin(side, settings.broker_symbol, volume, float(worst))
            profit = module.order_calc_profit(side, settings.broker_symbol, volume,
                                              float(worst), float(request['sl']))
            if margin is None or profit is None:
                raise ValueError('P2_DEMO_BROKER_CALCULATION_UNAVAILABLE')
            margins.append(number(margin))
            # number() validates nonnegative quantities; a stop must produce a loss.
            losses.append(number(-float(profit), positive=True))
            native = {'action': module.TRADE_ACTION_DEAL, 'symbol': settings.broker_symbol,
                      'volume': volume, 'type': side, 'price': float(price),
                      'sl': float(request['sl']), 'tp': float(request['tp']),
                      'deviation': int(number(settings.slippage_buffer) / number(snapshot['point'], positive=True)),
                      'type_filling': filling, 'type_time': module.ORDER_TIME_GTC}
            result = module.order_check(native)
            checks.append({'allocation': request['allocation'],
                           'retcode': getattr(result, 'retcode', None),
                           'check_passed': getattr(result, 'retcode', None) == 0})
        self.source.check_identity()
        risk = sum(losses) + number(settings.cost_buffer_usd)
        blockers = []
        if sum(margins) + risk > number(snapshot['margin_free']):
            blockers.append('P2_DEMO_COMBINED_MARGIN_LIMIT')
        from trading_app.p2.demo.equity_sizing import exceeds_cap
        if exceeds_cap(settings,risk):
            blockers.append('P2_DEMO_BROKER_RISK_LIMIT')
        if not all(c['check_passed'] for c in checks):
            blockers.append('P2_DEMO_BROKER_CHECK_REJECTED')
        return {'checks': checks, 'combined_margin_usd': str(sum(margins)),
                'broker_stop_risk_with_buffer_usd': str(risk), 'blockers': blockers}
