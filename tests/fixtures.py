"""Shared deterministic fake broker fixtures."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from trading_app.schemas import CanonicalSymbol, MarketTick, SymbolSpecification

OBSERVED_AT = datetime(2026, 6, 23, 8, 0, tzinfo=timezone.utc)


def xauusd_specification() -> SymbolSpecification:
    return SymbolSpecification(
        canonical_symbol=CanonicalSymbol.XAUUSD,
        broker_symbol="XAUUSD",
        observed_at=OBSERVED_AT,
        digits=2,
        point=Decimal("0.01"),
        tick_size=Decimal("0.01"),
        tick_value=Decimal("1.00"),
        contract_size=Decimal("100"),
        volume_min=Decimal("0.01"),
        volume_max=Decimal("100"),
        volume_step=Decimal("0.01"),
        stops_level_points=20,
        freeze_level_points=10,
        trade_enabled=True,
        filling_modes=("FOK", "IOC"),
        currency_base="XAU",
        currency_profit="USD",
        raw={"source": "fake_mt5"},
    )


def xauusd_tick(
    bid: str = "2330.10",
    ask: str = "2330.25",
    offset_seconds: int = 0,
) -> MarketTick:
    event_time = OBSERVED_AT + timedelta(seconds=offset_seconds)
    return MarketTick(
        canonical_symbol=CanonicalSymbol.XAUUSD,
        broker_symbol="XAUUSD",
        event_time=event_time,
        received_at=event_time + timedelta(milliseconds=125),
        bid=Decimal(bid),
        ask=Decimal(ask),
        last=Decimal(bid),
        volume=Decimal("4"),
        sequence_or_hash=f"fake-{offset_seconds}",
    )
