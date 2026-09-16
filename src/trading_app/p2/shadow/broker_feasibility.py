"""Two-allocation calculator using broker facts, never order acceptance or sizing approval."""

from decimal import Decimal, InvalidOperation

from trading_app.p2.shadow.quote_capture import LocalMT5Source

VERSION = "p2-broker-feasibility-1.0.0"
TARIFF_REVIEWED_ON = "2026-09-11"
RAW_SOURCE = "https://cdn.icmarkets.com/uploads/FSA/Commodity-Specification-Sheet.pdf"
STANDARD_SOURCE = "https://www.icmarkets-global.com/en/trading-accounts/overview"


def number(value, *, positive=False):
    try:
        result = Decimal(str(value))
        if not result.is_finite() or (positive and result <= 0):
            raise ValueError
        return result
    except (InvalidOperation, ValueError):
        raise ValueError("P2_FEASIBILITY_NUMBER_INVALID") from None


def request(side, entry, sl, tp1, tp2, lots, budget=None):
    if side not in {"BUY", "SELL"}:
        raise ValueError("P2_FEASIBILITY_SIDE_INVALID")
    values = dict(zip(("entry", "sl", "tp1", "tp2", "lots_per_allocation"),
                      (str(number(v, positive=True)) for v in (entry, sl, tp1, tp2, lots))))
    values.update(side=side, risk_budget_usd=str(number(budget, positive=True)) if budget is not None else None,
                  input_basis="MANUAL_HYPOTHETICAL_FILL_PRICES_NOT_SIGNAL_REPLAY")
    e, s, t1, t2 = (number(values[k]) for k in ("entry", "sl", "tp1", "tp2"))
    if not (s < e < t1 < t2 if side == "BUY" else s > e > t1 > t2):
        raise ValueError("P2_FEASIBILITY_GEOMETRY_INVALID")
    return values


def structural_issues(spec, values):
    lots = number(values["lots_per_allocation"], positive=True)
    minimum, maximum, step, tick = (number(spec[k], positive=True) for k in
                                   ("volume_min", "volume_max", "volume_step", "tick_size"))
    if maximum < minimum:
        raise ValueError("P2_FEASIBILITY_SPEC_INVALID")
    issues = []
    # Never round a requested lot size up or split a below-minimum allocation.
    if not minimum <= lots <= maximum:
        issues.append("ALLOCATION_VOLUME_OUTSIDE_LIMITS")
    if lots % step:
        issues.append("ALLOCATION_VOLUME_OFF_STEP")
    if any(number(values[k]) % tick for k in ("entry", "sl", "tp1", "tp2")):
        issues.append("PRICE_OFF_TICK_GRID")
    distance = number(spec["stops_distance"])
    if distance < 0:
        raise ValueError("P2_FEASIBILITY_SPEC_INVALID")
    if any(abs(number(values[k])-number(values["entry"])) < distance for k in ("sl", "tp1", "tp2")):
        issues.append("DISTANCE_BELOW_SNAPSHOT_MINIMUM")
    if not spec["trade_enabled"]:
        issues.append("SYMBOL_NOT_FULLY_TRADE_ENABLED")
    return issues


def assess(values, spec, measurements, account_mode, configured_pricing):
    issues = structural_issues(spec, values)
    scenarios = []
    for tier, rate, url in (("STANDARD", Decimal(0), STANDARD_SOURCE),
                            ("RAW_SPREAD", Decimal(7), RAW_SOURCE)):
        # Rates are versioned published scenarios. Neither an example .env nor an
        # uncertain owner recollection proves the terminal's pricing subscription.
        fee = 2 * number(values["lots_per_allocation"]) * rate
        loss = (-2 * number(measurements["sl_profit_usd"]) + fee) if measurements else None
        gross = (number(measurements["tp1_profit_usd"]) + number(measurements["tp2_profit_usd"])) if measurements else None
        budget = values["risk_budget_usd"]
        scenarios.append({"pricing_type": tier, "basis": "PUBLISHED_CONDITIONAL_NOT_MEASURED",
                          "source_url": url, "reviewed_on": TARIFF_REVIEWED_ON,
                          "round_turn_usd_per_lot": str(rate),
                          "commission_rounding": "LINEAR_PRORATION_BROKER_ROUNDING_NOT_APPLIED",
                          "two_allocations_round_turn_commission_usd": str(fee),
                          "combined_sl_loss_plus_commission_usd": str(loss) if loss is not None else None,
                          "both_targets_gross_usd": str(gross) if gross is not None else None,
                          "both_targets_after_commission_only_usd": str(gross-fee) if gross is not None else None,
                          "remaining_leg_entry_stop_after_commission_only_usd": str(-fee/2) if measurements else None,
                          "risk_budget_comparison": ("NOT_ASSESSED" if budget is None or loss is None else
                              "EXCEEDS_DECLARED_BUDGET" if loss > number(budget) else "WITHIN_DECLARED_BUDGET_EXCLUDING_OTHER_COSTS")})
    return {"structural_issues": issues,
            "volume_and_tick_grid": "INVALID" if issues else "VALID_FOR_SPEC_SNAPSHOT_ONLY",
            "account_mode": account_mode,
            "two_separate_positions": "HEDGING_MODE_OBSERVED" if account_mode == "HEDGING" else "NOT_ESTABLISHED",
            "configured_pricing_type": configured_pricing, "confirmed_pricing_type": None,
            "pricing_confirmation": "REQUIRES_ACCOUNT_LABEL_NOT_MT5_MARGIN_MODE",
            "minimum_combined_lots": str(2*number(spec["volume_min"])),
            "tariff_scenarios": scenarios,
            "overall": "DIAGNOSTIC_ONLY_NOT_EXECUTION_APPROVAL",
            "unknowns": ["ACTUAL_COMMISSION_ACCOUNT_TARIFF_MATCH_AND_ROUNDING", "SLIPPAGE_GAPS_SWAP_OTHER_FEES",
                         "ACTUAL_BID_ASK_FILLS_AND_STOP_ACCEPTANCE", "MARGIN_WITH_EXISTING_EXPOSURE_AND_RESERVE",
                         "OWNER_APPROVED_RISK_POLICY", "NETTING_PARTIAL_EXIT_IMPLEMENTATION"],
            "orders_enabled": False, "execution_eligible": False, "ml_training_performed": False}


class FeasibilitySource(LocalMT5Source):
    allowed_brokers = {'ICMarkets'}  # Existing calculations use the ICMarkets contract.
    def connected(self):
        self.check_identity()
        if not getattr(self.module.terminal_info(), "connected", False):
            raise RuntimeError("P2_MT5_DISCONNECTED")

    def calculate(self, values):
        self.connected()
        action = self.module.ORDER_TYPE_BUY if values["side"] == "BUY" else self.module.ORDER_TYPE_SELL
        volume, entry = float(values["lots_per_allocation"]), float(values["entry"])
        output = {}
        for name in ("sl", "tp1", "tp2"):
            raw = self.module.order_calc_profit(action, "XAUUSD", volume, entry, float(values[name]))
            if raw is None:
                raise RuntimeError("P2_FEASIBILITY_CALCULATION_UNAVAILABLE")
            value = number(raw)
            if (name == "sl" and value >= 0) or (name != "sl" and value <= 0):
                raise RuntimeError("P2_FEASIBILITY_CALCULATION_INCONSISTENT")
            output[name+"_profit_usd"] = str(value)
        margin = self.module.order_calc_margin(action, "XAUUSD", volume, entry)
        if margin is None:
            raise RuntimeError("P2_FEASIBILITY_CALCULATION_UNAVAILABLE")
        margin = number(margin)
        if margin < 0:
            raise RuntimeError("P2_FEASIBILITY_CALCULATION_INCONSISTENT")
        output.update(margin_per_allocation_usd=str(margin),
                      standalone_margin_sum_usd=str(2*margin),
                      margin_basis="TWO_STANDALONE_ESTIMATES_EXCLUDES_EXISTING_POSITIONS_ORDERS",
                      received_at=self.clock().isoformat())
        self.connected()
        return output


def probe(source, values):
    try:
        source.initialize()
        source.connected()
        spec = source.specification()
        account = source.module.account_info()
        mode = {0: "NETTING", 1: "EXCHANGE", 2: "HEDGING"}.get(getattr(account, "margin_mode", None), "UNKNOWN")
        measurements = None if structural_issues(spec, values) else source.calculate(values)
        source.connected()
        return {"version": VERSION, "observed_at": source.clock().isoformat(),
                "request": values, "specification": spec, "measurements": measurements,
                "assessment": assess(values, spec, measurements, mode, source.settings.broker_pricing_type.value)}
    finally:
        source.close()
