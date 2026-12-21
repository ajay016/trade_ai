"""Exness Zero XAUUSD pilot. Prices and P/L remain decimal until the MT5 boundary."""
from dataclasses import dataclass
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal

from trading_app.p2.demo.native_broker import NativeBroker, signed
from trading_app.p2.demo.native_checks import NativeChecks
from trading_app.p2.shadow.inputs import number

from .terminal import Blocked, require

D = Decimal
START = D("100")
VOLUME = D("0.10")
SIZES = ("0.10", "0.05", "0.20")
STOP = D("10")
TARGET = D("0.25")
# Published Exness Zero XAUUSD fee in USD per lot, per side. Confirm with actual deals.
FEE = D("5.50")
MAGIC = 33091101


@dataclass(frozen=True)
class Policy:
    broker_symbol: str
    max_quote_age_seconds: int = 2
    slippage_buffer: str = "0.02"
    cost_buffer_usd: str = str(FEE * VOLUME * 4)
    max_combined_risk_usd: str = "23"


def pair(snapshot, symbol, key, volume=VOLUME):
    """Plan independent broker SL/TPs. Spread is already in executable entry/exit prices."""
    bid = number(snapshot["bid"], positive=True)
    ask = number(snapshot["ask"], positive=True)
    tick = number(snapshot["tick_size"], positive=True)
    step = number(snapshot["volume_step"], positive=True)
    size = number(snapshot["contract_size"], positive=True)
    require(size == 100 and ask >= bid and not ask % tick and not bid % tick,
            "Invalid gold contract or off-grid quote.")
    require(str(volume) in SIZES and
            number(snapshot["volume_min"]) <= volume <= number(snapshot["volume_max"])
            and not volume % step, "Unsupported pilot volume.")
    minimum = max(number(snapshot[k]) for k in ("stops_distance", "freeze_distance"))
    tick_usd = volume * size * tick
    # Round the planned loss down, then round the required gross win up to a broker tick.
    stop_ticks = (STOP / tick_usd).to_integral_value(rounding=ROUND_FLOOR)
    gain = stop_ticks * tick_usd + FEE * volume * 4 + TARGET
    win_ticks = (gain / tick_usd).to_integral_value(rounding=ROUND_CEILING)
    require(stop_ticks * tick - (ask - bid) > minimum, "Spread or stop distance too large.")
    return [
        dict(side=side, symbol=symbol, allocation=i, client_key=key + side,
             volume=str(volume), price=str(price), sl=str(price - direction * stop_ticks * tick),
             tp=str(price + direction * win_ticks * tick))
        for i, (side, price, direction) in enumerate([("BUY", ask, 1), ("SELL", bid, -1)], 1)
    ]


class Checks(NativeChecks):
    def __init__(self, source, lots=SIZES[0]):
        super().__init__(source)
        require(lots in SIZES, "Select 0.05, 0.10 or 0.20 lots per side.")
        self.volume = D(lots)
        self.fees = FEE * self.volume * 4
        # At 0.20 the same two $10 stops imply $4.40 fees plus $0.80
        # deviation allowance. Keep the original cap for both smaller sizes.
        self.settings = Policy(source.settings.broker_symbol, cost_buffer_usd=str(self.fees),
                               max_combined_risk_usd="25.20" if lots == "0.20" else "23")

    def native(self, request, snapshot):
        # Reuse P2's market request builder only. Never inherit its signal/ledger ownership.
        native = NativeBroker.native_request(self, request, snapshot)
        native.update(magic=MAGIC, comment="p3:" + request["client_key"])
        return native

    def preview(self, key, *, broker_check=False):
        snap = self.snapshot()
        snap["freeze_distance"] = self.source.specification()["freeze_distance"]
        account = self.source.check_identity()
        symbol = self.settings.broker_symbol
        requests = pair(snap, symbol, key, self.volume)
        spread = number(snap["ask"]) - number(snap["bid"])
        m = self.source.module
        margins = []
        for kind, req in enumerate(requests):
            price = float(req["price"])
            margin = m.order_calc_margin(kind, symbol, float(self.volume), price)
            require(margin is not None, "MT5 could not calculate demo margin.")
            margins.append(number(margin))
            for field, threshold in [("sl", -STOP), ("tp", STOP + TARGET + self.fees)]:
                result = m.order_calc_profit(kind, symbol, float(self.volume), price, float(req[field]))
                require(result is not None and signed(result) >= threshold
                        and (field != "sl" or signed(result) < 0),
                        "Broker P/L calculation differs from the proposed stops or target.")
        self.source.check_identity()
        blockers = []
        if snap["positions"] or snap["pending_orders"]:
            blockers.append("Existing positions or orders")
        term = m.terminal_info()
        if not account.trade_allowed or not account.trade_expert:
            blockers.append("Broker account trading disabled")
        if not term.trade_allowed:
            blockers.append("P3 terminal Algo Trading disabled")
        if term.tradeapi_disabled:
            blockers.append("P3 terminal Python trading disabled")
        if not snap["trade_allowed"] and not blockers:
            blockers.append("Symbol or trading permissions unavailable")
        if sum(margins) + STOP * 2 + self.fees > number(snap["margin_free"]):
            blockers.append("Insufficient margin for both legs and estimated loss")
        facts = dict(
            symbol=symbol, balance=str(signed(account.balance)), leverage=account.leverage,
            bid=snap["bid"], ask=snap["ask"], quote_at=snap["quote_at"],
            spread=str(spread), pair_spread_usd=str(spread * 100 * self.volume * 2),
            estimated_pair_fees_usd=str(self.fees), combined_margin_usd=str(sum(margins)),
            risk_limit_usd=self.settings.max_combined_risk_usd,
            free_margin_usd=snap["margin_free"], demo_blockers=blockers,
            plan=[{k: r[k] for k in ("side", "volume", "price", "sl", "tp")} for r in requests],
        )
        if not snap["positions"] and not snap["pending_orders"]:
            # Native order_check only calculates viability. Never infer consent from success.
            try:
                result = self.check_pair(requests, snap, self.settings)
            except ValueError as exc:
                if str(exc) != "P2_DEMO_FOK_NOT_SUPPORTED":
                    raise
                blockers.append("Fill or kill unavailable")
            else:
                facts["broker_checks"] = result["checks"]
                facts["estimated_risk_usd"] = result["broker_stop_risk_with_buffer_usd"]
                blockers.extend(result["blockers"])
        if broker_check and blockers:
            raise Blocked(", ".join(blockers))
        return facts, requests, snap
