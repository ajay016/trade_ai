"""Pure classification and summary logic for MT5 cross-asset availability."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import asdict
from decimal import Decimal
from typing import Any, Iterable, Mapping

from trading_app.schemas import BarHistoryAvailability, BrokerSymbolMetadata

CATEGORIES = (
    "USD_DXY_PROXY",
    "YIELD_PROXY",
    "SILVER",
    "EQUITY_RISK",
)


def classify_cross_asset_symbols(
    symbols: Iterable[BrokerSymbolMetadata], *, maximum_aliases_per_category: int = 3
) -> list[dict[str, Any]]:
    """Rank likely broker aliases without treating arbitrary USD FX pairs as DXY."""

    if not 1 <= maximum_aliases_per_category <= 10:
        raise ValueError("maximum_aliases_per_category must be between 1 and 10")
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for symbol in symbols:
        match = _classify(symbol)
        if match is None:
            continue
        category, reason, semantics, base_score = match
        # Visible, broker-selected, non-custom instruments are more likely to be
        # executable broker feeds rather than synthetic/user-created aliases.
        score = base_score + (4 if symbol.visible else 0) + (2 if symbol.selected else 0)
        score += 1 if not symbol.custom else -10
        row = _symbol_record(symbol)
        row.update(
            category=category,
            match_reason=reason,
            proxy_semantics=semantics,
            match_score=score,
        )
        grouped[category].append(row)

    result: list[dict[str, Any]] = []
    for category in CATEGORIES:
        ranked = sorted(
            grouped.get(category, []),
            key=lambda row: (-int(row["match_score"]), str(row["broker_symbol"])),
        )[:maximum_aliases_per_category]
        for rank, row in enumerate(ranked, 1):
            row["category_rank"] = rank
            # Probe at most two aliases per family. This catches an unavailable
            # primary alias without reading every vaguely related catalog row.
            row["selected_for_history_probe"] = rank <= 2
            row["history_availability"] = []
            result.append(row)
    return result


def summarize_cross_asset_availability(
    *, catalog_count: int, candidates: Iterable[Mapping[str, Any]]
) -> dict[str, Any]:
    """Summarize availability while making no prediction or profitability claim."""

    rows = [dict(row) for row in candidates]
    selected = [row for row in rows if row.get("selected_for_history_probe") is True]
    category_counts = Counter(str(row["category"]) for row in rows)
    available_categories: set[str] = set()
    timeframe_counts: dict[str, Counter[str]] = defaultdict(Counter)
    caps_reached = 0
    failures: list[dict[str, str]] = []
    for row in selected:
        symbol_available = False
        for item in row.get("history_availability", []):
            state = str(item.get("state", "FAILED"))
            timeframe_counts[str(item.get("timeframe", "UNKNOWN"))][state] += 1
            if state == "AVAILABLE":
                symbol_available = True
            if item.get("cap_reached") is True:
                caps_reached += 1
            if state == "FAILED":
                failures.append(
                    {
                        "broker_symbol": str(row["broker_symbol"]),
                        "timeframe": str(item.get("timeframe", "UNKNOWN")),
                        "error": str(item.get("error", "unknown failure")),
                    }
                )
        if symbol_available:
            available_categories.add(str(row["category"]))

    if available_categories:
        status = "CROSS_ASSET_AVAILABILITY_MEASURED_REVIEW_REQUIRED"
        next_action = "REVIEW_CROSS_ASSET_COVERAGE_AND_LOCK_COLLECTION_PROTOCOL"
    else:
        status = "CROSS_ASSET_CONTEXT_NOT_AVAILABLE_FROM_THIS_BROKER"
        next_action = "REASSESS_FREE_PUBLIC_CROSS_ASSET_SOURCES"
    return {
        "status": status,
        "catalog_symbol_count": catalog_count,
        "candidate_alias_count": len(rows),
        "history_probed_symbol_count": len(selected),
        "candidate_alias_counts_by_category": {
            category: category_counts.get(category, 0) for category in CATEGORIES
        },
        "available_categories": sorted(available_categories),
        "missing_categories": sorted(set(CATEGORIES) - available_categories),
        "history_states_by_timeframe": {
            timeframe: dict(sorted(counts.items()))
            for timeframe, counts in sorted(timeframe_counts.items())
        },
        "history_cap_reached_count": caps_reached,
        "probe_failures": failures,
        "decision": {
            "new_model_branch_ready": False,
            "collection_protocol_locked": False,
            "next_action": next_action,
            "current_trading_model_status": "NO_MODEL_APPROVED_FOR_TRADING",
        },
        "interpretation": {
            "what_is_proven": "ONLY_BROKER_SYMBOL_AND_NATIVE_HISTORY_AVAILABILITY",
            "what_is_not_proven": (
                "NO_POINT_IN_TIME_ALIGNMENT_PREDICTABILITY_ACCURACY_UTILITY_"
                "PROFITABILITY_OR_TRADING_APPROVAL"
            ),
            "availability_is_not_model_training": True,
        },
    }


def availability_record(value: BarHistoryAvailability) -> dict[str, Any]:
    """Convert a typed availability result to JSON-safe metadata."""

    return {
        "observed_at": value.observed_at.isoformat(),
        "broker_symbol": value.broker_symbol,
        "timeframe": value.timeframe,
        "state": value.state.value,
        "bar_count": value.bar_count,
        "first_bar_time": (
            value.first_bar_time.isoformat() if value.first_bar_time else None
        ),
        "last_bar_time": (
            value.last_bar_time.isoformat() if value.last_bar_time else None
        ),
        "requested_max_bars": value.requested_max_bars,
        "cap_reached": value.cap_reached,
    }


def _classify(symbol: BrokerSymbolMetadata) -> tuple[str, str, str, int] | None:
    name = symbol.broker_symbol.upper().strip()

    if _has_alias_root(name, ("XAGUSD", "SILVER")):
        return "SILVER", "XAGUSD_OR_SILVER_SYMBOL", "DIRECT_SILVER_PRICE", 120
    if _has_alias_root(name, ("DXY", "USDX", "USDINDEX", "DOLLARINDEX")):
        return (
            "USD_DXY_PROXY",
            "DOLLAR_INDEX_SYMBOL",
            "DIRECT_DOLLAR_INDEX_FUTURE_OR_CFD",
            120,
        )
    if _has_alias_root(
        name,
        (
            "US10Y", "UST10Y", "UST10", "US02Y", "US2Y", "UST2Y",
            "UST2", "US30Y", "UST30Y", "UST30",
        ),
    ):
        return (
            "YIELD_PROXY",
            "US_TREASURY_SYMBOL",
            "TREASURY_PRICE_PROXY_MOVES_INVERSELY_TO_YIELD",
            120,
        )
    if _has_alias_root(
        name,
        (
            "US500", "SPX500", "SP500", "NAS100", "US100", "USTEC",
            "NASDAQ", "US30", "DJ30", "VIX",
        ),
    ):
        return (
            "EQUITY_RISK",
            "US_EQUITY_OR_VOLATILITY_SYMBOL",
            "DIRECT_EQUITY_INDEX_OR_VOLATILITY_PRICE",
            120,
        )
    return None


def _symbol_record(value: BrokerSymbolMetadata) -> dict[str, Any]:
    row = asdict(value)
    row["observed_at"] = value.observed_at.isoformat()
    row["point"] = _json_decimal(value.point)
    row["start_time"] = value.start_time.isoformat() if value.start_time else None
    row["expiration_time"] = (
        value.expiration_time.isoformat() if value.expiration_time else None
    )
    return row


def _has_alias_root(name: str, aliases: tuple[str, ...]) -> bool:
    """Match exact roots/suffixed contracts, never ticker-prefix coincidences."""

    return any(
        name == alias or (
            name.startswith(alias)
            and len(name) > len(alias)
            and name[len(alias)] in "._-#"
        )
        for alias in aliases
    )


def _json_decimal(value: Decimal) -> str:
    return format(value, "f")
