"""Value verified replay exits using current broker calculations, not actual fills."""

from decimal import Decimal

from trading_app.p2.shadow.broker_feasibility import (
    FeasibilitySource, RAW_SOURCE, STANDARD_SOURCE, TARIFF_REVIEWED_ON, number,
)

VERSION = "p2-replay-money-1.0.0"


class MoneySource(FeasibilitySource):
    def profit(self, side, lots, entry, exit):
        self.connected()
        action = self.module.ORDER_TYPE_BUY if side == "BUY" else self.module.ORDER_TYPE_SELL
        result = self.module.order_calc_profit(action, "XAUUSD", float(lots), float(entry), float(exit))
        if result is None:
            raise RuntimeError("P2_MONEY_BROKER_CALCULATION_UNAVAILABLE")
        value = number(result)
        direction = 1 if side == "BUY" else -1
        movement = direction * (number(exit)-number(entry))
        if (movement > 0 and value < 0) or (movement < 0 and value > 0) or (movement == 0 and value != 0):
            raise RuntimeError("P2_MONEY_BROKER_CALCULATION_INCONSISTENT")
        self.connected()
        return str(value)


def case_money(case, source, spec, lots, budget):
    result = {"status": "NOT_VALUED", "legs": [], "gross_usd": None,
              "original_sl_loss_usd": None, "tariffs": [], "lots_per_allocation": str(lots),
              "risk_basis": "ORIGINAL_PROVIDER_SL_AT_SIMULATED_ENTRY_NOT_EFFECTIVE_STOP_HISTORY"}
    # An ambiguous path is never replaced by one attractive branch. Later raw
    # target touches are not exits and are deliberately absent from this input.
    if case['alternatives'] or case['outcome'] == 'UNCERTAIN_PATH':
        return result | {"status": "UNCERTAIN_PATH_NOT_VALUED"}
    entries = [e for e in case['events'] if e['kind'] == 'SIM_ENTRY']
    if not entries:
        return result | {"status": "NO_SIMULATED_ENTRY"}
    if len(entries) != 1:
        raise ValueError("P2_MONEY_ENTRY_AMBIGUOUS")
    entry = number(entries[0]['price'], positive=True)
    if not number(spec['volume_min']) <= lots <= number(spec['volume_max']) or lots % number(spec['volume_step'], positive=True):
        return result | {"status": "INVALID_ALLOCATION_VOLUME"}
    exits = [e for e in case['events'] if e['kind'] in {'SIM_TP1','SIM_TP2','SIM_STOP','SIM_PROVIDER_CLOSE'}]
    if len({e['allocation'] for e in exits}) != len(exits) or any(e['allocation'] not in (1,2) for e in exits):
        raise ValueError("P2_MONEY_EXIT_AMBIGUOUS")
    if any(number(price) % number(spec['tick_size'], positive=True) for price in
           [entry, case['initial_sl'], *(e['price'] for e in exits)]):
        return result | {"status": "PRICE_OFF_CURRENT_TICK_GRID"}
    for event in exits:
        result['legs'].append({'allocation':event['allocation'], 'exit_reason':event['kind'],
                              'entry':str(entry), 'exit':event['price'], 'exit_at':event['at'],
                              'gross_usd':source.profit(case['side'],lots,entry,event['price']),
                              'calculation_received_at':source.clock().isoformat()})
    stop_profit = number(source.profit(case['side'],lots,entry,case['initial_sl']))
    # A provider stop that no longer lies on the loss side is not invented risk.
    if stop_profit < 0:
        result['original_sl_loss_usd'] = str(-2*stop_profit)
    complete = case['replay_status'] == 'CLOSED' and {e['allocation'] for e in exits} == {1,2}
    if complete:
        result['gross_usd'] = str(sum((number(leg['gross_usd']) for leg in result['legs']), Decimal(0)))
    result['status'] = 'COMPLETE_PATH_VALUED' if complete else 'PARTIAL_PATH_TOTAL_UNKNOWN'
    for tier, rate, url in [('STANDARD', Decimal(0), STANDARD_SOURCE), ('RAW_SPREAD', Decimal(7), RAW_SOURCE)]:
        fee = 2*lots*rate
        loss = number(result['original_sl_loss_usd'])+fee if result['original_sl_loss_usd'] is not None else None
        result['tariffs'].append({'pricing_type':tier, 'round_turn_usd_per_lot':str(rate),
                                 'source_url':url, 'reviewed_on':TARIFF_REVIEWED_ON,
                                 'completed_path_commission_usd':str(fee) if complete else None,
                                 'after_commission_only_usd':str(number(result['gross_usd'])-fee) if complete else None,
                                 'original_sl_loss_plus_commission_usd':str(loss) if loss is not None else None,
                                 'risk_budget_comparison':'NOT_ASSESSED' if budget is None or loss is None else
                                 'EXCEEDS_DECLARED_BUDGET' if loss > budget else 'WITHIN_BUDGET_EXCLUDING_OTHER_COSTS'})
    return result


def summarize(cases):
    valued = [c['money'] for c in cases if c['money']['gross_usd'] is not None]
    complete = len(valued) == len(cases) and bool(cases)
    return {'cases_valued':len(valued), 'cases_total':len(cases),
            'gross_usd_sum':str(sum((number(c['gross_usd']) for c in valued), Decimal(0))) if complete else None,
            'after_commission_only_usd_sums':{tier:str(sum((number(next(t for t in c['tariffs'] if t['pricing_type']==tier)['after_commission_only_usd']) for c in valued), Decimal(0)))
                                               if complete else None for tier in ('STANDARD','RAW_SPREAD')},
            'portfolio_margin_and_simultaneous_risk':'NOT_EVALUATED', 'actual_account_net_usd':None}


def attach_money(cases, source, lots, budget=None):
    lots = number(lots, positive=True)
    budget = number(budget, positive=True) if budget is not None else None
    try:
        source.initialize(); source.connected()
        spec = source.specification()
        account = source.module.account_info()
        mode = {0:'NETTING',1:'EXCHANGE',2:'HEDGING'}.get(getattr(account,'margin_mode',None),'UNKNOWN')
        for case in cases:
            case['money'] = case_money(case,source,spec,lots,budget)
        source.connected()
        return {'version':VERSION, 'lots_per_allocation':str(lots), 'risk_budget_usd':str(budget) if budget is not None else None,
                'specification':spec, 'account_mode':mode, 'observed_at':source.clock().isoformat(),
                'configured_pricing_type':source.settings.broker_pricing_type.value, 'confirmed_pricing_type':None,
                'basis':'CURRENT_BROKER_CALCULATIONS_AT_HISTORICAL_SIMULATED_FILLS',
                'cost_basis':'PUBLISHED_CONDITIONAL_LINEAR_PRORATION_NOT_MEASURED',
                'limitations':['NOT_HISTORICAL_CONTRACT_OR_TARIFF_PROOF','BROKER_COMMISSION_ROUNDING_SWAP_OTHER_FEES_UNKNOWN',
                               'EXISTING_REPLAY_SPREAD_SLIPPAGE_ALREADY_IN_FILL_PRICES',
                               'UPSTREAM_PRICE_UNIT_FEE_NOT_ADDED_AGAIN','NO_PORTFOLIO_RISK_MARGIN_OR_ORDER_ACCEPTANCE',
                               'STANDARD_RAW_USE_SAME_PRICE_PATH_NOT_ACCOUNT_COMPARISON'],
                'summary':summarize(cases)}
    finally:
        source.close()
