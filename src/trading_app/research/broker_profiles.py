"""Explicit broker-specific research assumptions for XAUUSD data pipelines."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Callable

from trading_app.config import BrokerPricingType, HistoryOffsetMode, Settings
from trading_app.mt5_gateway.real import icmarkets_us_dst_history_offset

OffsetResolver = Callable[[datetime], timedelta]
GapClassifier = Callable[[datetime | None, datetime], str]


@dataclass(frozen=True, slots=True)
class BrokerResearchProfile:
    profile_id: str
    broker_name: str
    broker_symbol: str
    history_offset_mode: HistoryOffsetMode
    history_offset_hours: int
    local_offset_resolver: OffsetResolver
    gap_classifier: GapClassifier
    scheduled_rollover_policy: str
    account_pricing_type: str
    expected_commission_per_lot_per_side: Decimal | None


def research_profile_for(settings: Settings) -> BrokerResearchProfile:
    """Return a reviewed profile or fail closed for an unknown broker setup."""

    normalized = "".join(
        character.lower() for character in (settings.broker_name or "") if character.isalnum()
    )
    if (
        normalized == "icmarkets"
        and settings.broker_symbol == "XAUUSD"
        and settings.mt5_history_offset_mode == HistoryOffsetMode.ICMARKETS_US_DST
    ):
        if settings.broker_pricing_type == BrokerPricingType.STANDARD:
            pricing_type = "ICMARKETS_STANDARD"
            expected_commission = Decimal("0")
        elif settings.broker_pricing_type == BrokerPricingType.RAW_SPREAD:
            pricing_type = "ICMARKETS_RAW_SPREAD"
            expected_commission = Decimal("3.50")
        else:
            pricing_type = "ICMARKETS_PRICING_UNSPECIFIED"
            expected_commission = None
        return BrokerResearchProfile(
            profile_id="ICMARKETS_XAUUSD_US_DST_V1",
            broker_name=settings.broker_name or "ICMarkets",
            broker_symbol=settings.broker_symbol,
            history_offset_mode=settings.mt5_history_offset_mode,
            history_offset_hours=settings.mt5_history_time_offset_hours,
            local_offset_resolver=icmarkets_us_dst_history_offset,
            gap_classifier=icmarkets_gap_classifier,
            scheduled_rollover_policy="BROKER_LOCAL_00:00-01:00_MAX_70_MINUTES",
            account_pricing_type=pricing_type,
            expected_commission_per_lot_per_side=expected_commission,
        )
    if (
        normalized == "exness"
        and settings.broker_symbol == "XAUUSDm"
        and settings.mt5_history_offset_mode == HistoryOffsetMode.FIXED
        and settings.mt5_history_time_offset_hours == 0
        and settings.broker_pricing_type
        in {BrokerPricingType.UNSPECIFIED, BrokerPricingType.STANDARD}
    ):
        return BrokerResearchProfile(
            profile_id="EXNESS_XAUUSDM_UTC_V1",
            broker_name=settings.broker_name or "Exness",
            broker_symbol=settings.broker_symbol,
            history_offset_mode=settings.mt5_history_offset_mode,
            history_offset_hours=0,
            local_offset_resolver=utc_history_offset,
            gap_classifier=exness_gap_classifier,
            scheduled_rollover_policy=(
                "UTC_20_OR_21_TO_22_OR_23_MAX_70_MINUTES_US_DST_DEPENDENT"
            ),
            # Exness documents the -m suffix (XAUUSDm) as Standard pricing.
            # Standard embeds cost in spread and charges no separate commission.
            account_pricing_type="EXNESS_STANDARD_SUFFIX_M",
            expected_commission_per_lot_per_side=Decimal("0"),
        )
    raise ValueError(
        "no reviewed XAUUSD research profile matches broker, symbol, and history offset"
    )


def validate_declared_commission(
    profile: BrokerResearchProfile,
    commission_per_lot_per_side: Decimal,
) -> None:
    """Reject a declared commission that conflicts with reviewed broker pricing."""

    expected = profile.expected_commission_per_lot_per_side
    if expected is None:
        raise ValueError(
            "broker pricing type must be explicit before generating cost-aware labels"
        )
    if commission_per_lot_per_side != expected:
        raise ValueError(
            f"{profile.account_pricing_type} requires commission per lot per side "
            f"{expected}, received {commission_per_lot_per_side}"
        )


def icmarkets_gap_classifier(previous: datetime | None, current: datetime) -> str:
    if previous is None or current - previous == timedelta(minutes=1):
        return "NONE"
    difference = current - previous
    previous_local = previous + icmarkets_us_dst_history_offset(previous)
    current_local = current + icmarkets_us_dst_history_offset(current)
    scheduled = (
        current_local.date() == previous_local.date() + timedelta(days=1)
        and previous_local.hour == 23
        and previous_local.minute >= 55
        and current_local.hour == 1
        and current_local.minute <= 5
        and difference <= timedelta(minutes=70)
    )
    if scheduled:
        return "SCHEDULED_ROLLOVER"
    if difference >= timedelta(hours=12):
        return "MARKET_CLOSED"
    return "DATA_GAP"


def exness_gap_classifier(previous: datetime | None, current: datetime) -> str:
    if previous is None or current - previous == timedelta(minutes=1):
        return "NONE"
    difference = current - previous
    # The native June audit measured UTC H4/D1 boundaries while M1 history
    # showed the daily maintenance gap shifting by one hour with US DST.
    scheduled = (
        previous.date() == current.date()
        and previous.hour in {20, 21}
        and current.hour == previous.hour + 2
        and previous.minute >= 55
        and current.minute <= 5
        and difference <= timedelta(minutes=70)
    )
    if scheduled:
        return "SCHEDULED_ROLLOVER"
    if difference >= timedelta(hours=12):
        return "MARKET_CLOSED"
    return "DATA_GAP"


def utc_history_offset(value: datetime) -> timedelta:
    """Return Exness' measured zero history normalization offset."""

    return timedelta(0)
