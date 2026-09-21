"""Read-only native demo boundary. Deliberately has no submission method."""
from decimal import Decimal
import time

from trading_app.p2.shadow.inputs import number, timestamp


class NativeChecks:
    def __init__(self, source):
        self.source = source
        self.initial_equity = None

    def snapshot(self, *, require_fresh_quote=True):
        source = self.source
        source.check_identity()
        spec, quote = source.specification(), source.poll()
        module = source.module
        account, terminal = module.account_info(), module.terminal_info()
        positions, orders = module.positions_get(), module.orders_get()
        if positions is None or orders is None:
            raise ValueError('P2_DEMO_EXPOSURE_UNKNOWN')
        settled = False
        if quote['quality'] == 'SOURCE_TIME_FUTURE':
            ahead = (timestamp(quote['event_at']) - source.clock()).total_seconds()
            # Small clock skew is observed locally. Wait in REAL time until the
            # captured tick is no longer future-dated; never shift its timestamps
            # or accept a negative quote age. Larger skew still blocks immediately.
            if 0 < ahead <= 1:
                time.sleep(ahead + 0.01)
            age = (source.clock() - timestamp(quote['event_at'])).total_seconds()
            settled = ahead <= 1 and 0 <= age <= source.settings.mt5_max_tick_age_seconds
        # A closed market can have an old quote while account/deal reconciliation
        # remains valid. Entry checks always keep the default fresh-quote rule.
        monitoring_stale = not require_fresh_quote and quote['quality'] == 'STALE_QUOTE'
        if quote['quality'] != 'OK' and not settled and not monitoring_stale:
            raise ValueError('P2_DEMO_' + quote['quality'])
        equity = number(getattr(account, 'equity', None), positive=True)
        if self.initial_equity is None:
            self.initial_equity = equity
        source.check_identity()
        return {
            'broker': source.settings.broker_name, 'server': source.settings.broker_server,
            'symbol': source.settings.broker_symbol, 'currency': getattr(account, 'currency', None),
            'demo': getattr(account, 'trade_mode', None) == 0,
            'hedging': getattr(account, 'margin_mode', None) == 2,
            'connected': getattr(terminal, 'connected', None) is True,
            'trade_allowed': all((getattr(account, 'trade_allowed', False),
                                  getattr(account, 'trade_expert', False),
                                  getattr(terminal, 'trade_allowed', False),
                                  getattr(terminal, 'tradeapi_disabled', True) is False,
                                  spec['trade_enabled'])),
            # This rehearsal has no fills. Equity decline is a conservative run-local
            # guard, NOT a substitute for persistent execution/deal loss accounting.
            'loss_used_usd': str(max(Decimal(0), self.initial_equity - equity)),
            'loss_basis': 'SHADOW_SESSION_EQUITY_DECLINE_ONLY',
            'margin_free': str(number(getattr(account, 'margin_free', None))),
            'quote_at': quote['event_at'], 'quote_received_at': quote['received_at'],
            'quote_quality_at_receipt': quote['quality'],
            'quote_quality': 'OK' if settled else quote['quality'],
            'bid': quote['bid'], 'ask': quote['ask'],
            **{k: spec[k] for k in ('volume_min', 'volume_max', 'volume_step',
                                   'stops_distance', 'tick_size', 'contract_size', 'point')},
            # Any existing account exposure blocks this first-pair rehearsal. Never
            # infer ownership from comments or silently ignore other symbols.
            'positions': [{'signal_key': 'EXISTING_EXPOSURE'} for _ in positions],
            'pending_orders': [True for _ in orders],
        }

    def check_pair(self, requests, snapshot, settings):
        if requests[0].get('entry_kind')=='LIMIT':
            from trading_app.p2.demo.pending import check_limit_pair
            return check_limit_pair(self,requests,snapshot,settings)
        module = self.source.module
        raw = module.symbol_info(settings.broker_symbol)
        if not getattr(raw, 'filling_mode', 0) & 1:
            raise ValueError('P2_DEMO_FOK_NOT_SUPPORTED')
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
                      'type_filling': module.ORDER_FILLING_FOK, 'type_time': module.ORDER_TIME_GTC}
            result = module.order_check(native)
            checks.append({'allocation': request['allocation'],
                           'retcode': getattr(result, 'retcode', None),
                           'check_passed': getattr(result, 'retcode', None) == 0})
        self.source.check_identity()
        risk = sum(losses) + number(settings.cost_buffer_usd)
        blockers = []
        if sum(margins) + risk > number(snapshot['margin_free']):
            blockers.append('P2_DEMO_COMBINED_MARGIN_LIMIT')
        if risk > number(settings.max_combined_risk_usd) or risk + number(snapshot['loss_used_usd']) > number(settings.loss_limit_usd):
            blockers.append('P2_DEMO_BROKER_RISK_LIMIT')
        if not all(c['check_passed'] for c in checks):
            blockers.append('P2_DEMO_BROKER_CHECK_REJECTED')
        return {'checks': checks, 'combined_margin_usd': str(sum(margins)),
                'broker_stop_risk_with_buffer_usd': str(risk), 'blockers': blockers}
