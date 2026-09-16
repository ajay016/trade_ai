"""Strict, bounded local inputs. All cost/risk assumptions must be supplied."""

from dataclasses import asdict, dataclass, fields
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
import hashlib
import json

from trading_app.p2.storage.journal import encode


def number(value, *, positive=False):
    try:
        if isinstance(value, bool) or len(str(value)) > 40:
            raise ValueError()
        result = Decimal(str(value))
        if not result.is_finite() or result < 0 or (positive and result == 0):
            raise ValueError()
        return result
    except (InvalidOperation, ValueError):
        raise ValueError("P2_REPLAY_NUMBER_INVALID") from None


def timestamp(value):
    try:
        result = datetime.fromisoformat(value)
        if result.utcoffset() is None:
            raise ValueError()
        return result.astimezone(UTC)
    except (TypeError, ValueError):
        raise ValueError("P2_REPLAY_TIMESTAMP_INVALID") from None


@dataclass(frozen=True)
class Assumptions:
    # These are scenario assumptions, never inferred from .env or an account name.
    broker: str
    symbol: str
    evidence: str
    valid_from: str
    valid_until: str
    contract_size: str
    lots_per_allocation: str
    volume_min: str
    volume_max: str
    volume_step: str
    commission_per_lot_per_side: str
    adverse_slippage: str
    stops_distance: str
    freeze_distance: str
    max_spread: str
    max_combined_risk_usd: str
    max_signal_age_seconds: str
    max_quote_age_seconds: str
    max_quote_gap_seconds: str
    latency_seconds: str
    entry_policy: str = 'strict-zone'
    max_entry_deviation_price_units: str | None = None

    def __post_init__(self):
        if self.broker not in {"ICMarkets", "Exness"} or self.symbol != "XAUUSD" or self.evidence not in {
                "SYNTHETIC", "UNVERIFIED_SCENARIO", "MEASURED_LOCAL"}:
            raise ValueError("P2_REPLAY_ASSUMPTIONS_INVALID")
        start, end = timestamp(self.valid_from), timestamp(self.valid_until)
        if end <= start:
            raise ValueError("P2_REPLAY_ASSUMPTIONS_INVALID")
        if self.entry_policy not in {'strict-zone','market-on-availability'}:
            raise ValueError('P2_REPLAY_ENTRY_POLICY_INVALID')
        if self.entry_policy == 'market-on-availability':
            if self.max_entry_deviation_price_units is None:
                raise ValueError('P2_ENTRY_DEVIATION_REQUIRED')
            number(self.max_entry_deviation_price_units)
        elif self.max_entry_deviation_price_units is not None:
            raise ValueError('P2_ENTRY_DEVIATION_NOT_APPLICABLE')
        positive = {"contract_size", "lots_per_allocation", "volume_min", "volume_max",
                    "volume_step", "max_combined_risk_usd", "max_signal_age_seconds",
                    "max_quote_age_seconds", "max_quote_gap_seconds", "max_spread"}
        for item in fields(self):
            if item.name not in {"broker", "symbol", "evidence", "valid_from", "valid_until",'entry_policy','max_entry_deviation_price_units'}:
                number(getattr(self, item.name), positive=item.name in positive)
        lot, minimum, maximum, step = (number(getattr(self, name)) for name in
                                      ("lots_per_allocation", "volume_min", "volume_max", "volume_step"))
        if not minimum <= lot <= maximum or lot % step:
            raise ValueError("P2_REPLAY_VOLUME_INVALID")

    def d(self, name):
        return number(getattr(self, name))

    def to_dict(self):
        return asdict(self)


@dataclass(frozen=True)
class Quote:
    event_at: str
    received_at: str
    bid: str
    ask: str
    broker: str
    symbol: str
    provenance: str
    tradable: bool
    reject_entry: bool
    reject_exit: bool
    reject_modify: bool

    def __post_init__(self):
        if timestamp(self.event_at) > timestamp(self.received_at):
            raise ValueError("P2_REPLAY_QUOTE_CHRONOLOGY")
        if number(self.bid, positive=True) > number(self.ask, positive=True):
            raise ValueError("P2_REPLAY_CROSSED_QUOTE")
        if self.broker not in {"ICMarkets", "Exness"} or self.symbol != "XAUUSD" or self.provenance not in {
                "SYNTHETIC", "LIVE_CAPTURE", "HISTORICAL_BACKFILL"}:
            raise ValueError("P2_REPLAY_QUOTE_SOURCE_INVALID")
        if any(type(getattr(self, name)) is not bool for name in
               ("tradable", "reject_entry", "reject_exit", "reject_modify")):
            raise ValueError("P2_REPLAY_QUOTE_FLAGS_INVALID")

    def to_dict(self):
        return asdict(self)


def validate_quotes(quotes):
    previous = None
    if len(quotes) > 100_000:
        raise ValueError("P2_REPLAY_INPUT_LIMIT")
    for quote in quotes:
        pair = (timestamp(quote.received_at), timestamp(quote.event_at))
        # No sorting or silent dedup: doing so can hide missing/ambiguous tick order.
        if previous and (pair[0] <= previous[0] or pair[1] <= previous[1]):
            raise ValueError("P2_REPLAY_QUOTE_ORDER")
        previous = pair


def load_inputs(quotes_path, assumptions_path):
    if quotes_path.stat().st_size > 32_000_000 or assumptions_path.stat().st_size > 16_000:
        raise ValueError("P2_REPLAY_INPUT_LIMIT")
    try:
        assumptions = Assumptions(**json.loads(assumptions_path.read_text(encoding="utf-8-sig")))
        with quotes_path.open(encoding="utf-8-sig") as stream:
            quotes = []
            for line in stream:
                if len(quotes) >= 100_000:
                    raise ValueError("P2_REPLAY_INPUT_LIMIT")
                quotes.append(Quote(**json.loads(line)))
        validate_quotes(quotes)
    except (TypeError, json.JSONDecodeError):
        raise ValueError("P2_REPLAY_INPUT_SCHEMA") from None
    return quotes, assumptions


def fingerprint(value):
    return hashlib.sha256(encode(value)).hexdigest()
