"""Pure metadata audit for dated MT5 cross-asset futures contracts."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Iterable, Mapping

from trading_app.schemas import BrokerSymbolMetadata

FUTURES_ROOTS = ("DXY", "UST10Y", "UST30Y")
LOCKED_SYMBOLS = ("DXY_U6", "UST10Y_U6", "XAGUSD", "US500", "UST30Y_U6", "US30")


def build_contract_inventory(
    catalog: Iterable[BrokerSymbolMetadata],
    *,
    requested_start: datetime,
    requested_end: datetime,
    minimum_overlap_days: int,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Measure whether catalog metadata could form each required futures chain.

    This audit deliberately does not inspect bars. Contract date coverage is a
    prerequisite for historical probing, never proof that price history exists.
    """

    _require_aware_range(requested_start, requested_end)
    if minimum_overlap_days <= 0:
        raise ValueError("minimum_overlap_days must be positive")
    values = list(catalog)
    names = {row.broker_symbol for row in values}
    rows = [
        _contract_record(
            row,
            root=root,
            requested_start=requested_start,
            requested_end=requested_end,
        )
        for row in values
        if (root := contract_root(row.broker_symbol)) is not None
    ]
    rows.sort(
        key=lambda row: (
            str(row["contract_root"]),
            str(row.get("start_time") or "9999"),
            str(row.get("expiration_time") or "9999"),
            str(row["broker_symbol"]),
        )
    )
    families = [
        _family_summary(
            root,
            [row for row in rows if row["contract_root"] == root],
            requested_start=requested_start,
            requested_end=requested_end,
            minimum_overlap_days=minimum_overlap_days,
        )
        for root in FUTURES_ROOTS
    ]
    exact_presence = {symbol: symbol in names for symbol in LOCKED_SYMBOLS}
    complete = all(
        family["status"] == "METADATA_CHAIN_COVERS_WINDOW_HISTORY_STILL_UNPROVEN"
        for family in families
    )
    missing_locked = sorted(symbol for symbol, present in exact_presence.items() if not present)
    if missing_locked:
        status = "LOCKED_CONTEXT_SYMBOLS_MISSING"
        next_action = "STOP_AND_REVIEW_BROKER_SYMBOL_CATALOG"
    elif complete:
        status = "CONTRACT_CHAIN_METADATA_READY_FOR_HISTORY_PROBE"
        next_action = "PROBE_EACH_CONTRACT_HISTORY_WITHOUT_SPLICING"
    else:
        status = "HISTORICAL_CONTRACT_CHAIN_NOT_DISCOVERED"
        next_action = "REVIEW_FREE_CONTINUOUS_OR_HISTORICAL_CONTRACT_SOURCES"
    report = {
        "status": status,
        "catalog_symbol_count": len(values),
        "locked_symbol_presence": exact_presence,
        "missing_locked_symbols": missing_locked,
        "futures_contract_candidate_count": len(rows),
        "families": families,
        "metadata_chain_ready_for_history_probe": complete and not missing_locked,
        "actual_bar_history_verified": False,
        "continuous_price_series_built": False,
        "next_action": next_action,
        "current_trading_model_status": "NO_MODEL_APPROVED_FOR_TRADING",
    }
    return rows, report


def contract_root(broker_symbol: str) -> str | None:
    """Return an exact supported root without accepting prefix lookalikes."""

    name = broker_symbol.upper().strip()
    for root in FUTURES_ROOTS:
        if name == root:
            return root
        if name.startswith(root) and len(name) > len(root) and name[len(root)] in "._-#":
            return root
    return None


def _contract_record(
    value: BrokerSymbolMetadata,
    *,
    root: str,
    requested_start: datetime,
    requested_end: datetime,
) -> dict[str, Any]:
    complete = value.start_time is not None and value.expiration_time is not None
    overlaps = bool(
        complete
        and value.start_time < requested_end
        and value.expiration_time > requested_start
    )
    return {
        "contract_root": root,
        "broker_symbol": value.broker_symbol,
        "description": value.description,
        "path": value.path,
        "observed_at": value.observed_at.isoformat(),
        "start_time": value.start_time.isoformat() if value.start_time else None,
        "expiration_time": (
            value.expiration_time.isoformat() if value.expiration_time else None
        ),
        "metadata_complete": complete,
        "overlaps_requested_window": overlaps,
        "is_initial_locked_symbol": value.broker_symbol in LOCKED_SYMBOLS,
        "visible": value.visible,
        "selected": value.selected,
        "custom": value.custom,
    }


def _family_summary(
    root: str,
    rows: list[Mapping[str, Any]],
    *,
    requested_start: datetime,
    requested_end: datetime,
    minimum_overlap_days: int,
) -> dict[str, Any]:
    complete = [
        row
        for row in rows
        if row.get("metadata_complete") is True
        and row.get("overlaps_requested_window") is True
    ]
    intervals = sorted(
        (
            max(datetime.fromisoformat(str(row["start_time"])), requested_start),
            min(datetime.fromisoformat(str(row["expiration_time"])), requested_end),
            str(row["broker_symbol"]),
        )
        for row in complete
    )
    merged: list[list[datetime]] = []
    for start, end, _symbol in intervals:
        if not merged or start > merged[-1][1]:
            merged.append([start, end])
        else:
            merged[-1][1] = max(merged[-1][1], end)
    coverage_complete = bool(
        merged
        and merged[0][0] <= requested_start
        and merged[-1][1] >= requested_end
        and all(left[1] >= right[0] for left, right in zip(merged, merged[1:]))
    )
    overlaps = []
    for previous, current in zip(intervals, intervals[1:]):
        overlap_seconds = (min(previous[1], current[1]) - max(previous[0], current[0])).total_seconds()
        overlap_days = max(0.0, overlap_seconds / 86_400)
        overlaps.append(
            {
                "outgoing_symbol": previous[2],
                "incoming_symbol": current[2],
                "calendar_overlap_days": round(overlap_days, 6),
                # Trading-day overlap still requires actual bar history.
                "minimum_calendar_overlap_met": overlap_days >= minimum_overlap_days,
            }
        )
    if not rows:
        status = "NO_CONTRACT_ALIASES"
    elif not complete:
        status = "NO_COMPLETE_OVERLAPPING_CONTRACT_METADATA"
    elif coverage_complete:
        status = "METADATA_CHAIN_COVERS_WINDOW_HISTORY_STILL_UNPROVEN"
    else:
        status = "METADATA_CHAIN_DOES_NOT_COVER_WINDOW"
    return {
        "contract_root": root,
        "status": status,
        "catalog_alias_count": len(rows),
        "complete_overlapping_contract_count": len(complete),
        "metadata_covers_requested_window": coverage_complete,
        "coverage_intervals": [
            {"start": start.isoformat(), "end": end.isoformat()} for start, end in merged
        ],
        "adjacent_contract_overlaps": overlaps,
        "actual_trading_day_overlap_verified": False,
    }


def _require_aware_range(start: datetime, end: datetime) -> None:
    if start.tzinfo is None or start.utcoffset() is None:
        raise ValueError("requested_start must be timezone-aware")
    if end.tzinfo is None or end.utcoffset() is None:
        raise ValueError("requested_end must be timezone-aware")
    if end <= start:
        raise ValueError("requested_end must follow requested_start")
