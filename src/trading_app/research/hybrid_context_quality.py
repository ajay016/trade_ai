"""Pure quality calculations for collected hybrid MT5 context bars."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date
from typing import Any, Iterable, Mapping

from trading_app.research.bar_resampling import ResampleResult, resample_complete_m1_bars
from trading_app.schemas import MarketBar

DERIVED_TIMEFRAMES = ("M5", "M15", "H1")
REQUIRED_SYMBOLS = ("XAGUSD", "US500")
AUXILIARY_SYMBOLS = ("US30",)


@dataclass(frozen=True, slots=True)
class HybridChunkAnalysis:
    broker_symbol: str
    chunk_id: str
    source_manifest_path: str
    source_manifest_sha256: str
    source_bars_sha256: str
    requested_start: str
    requested_end: str
    quality_state: str
    m1_bar_count: int
    bars: tuple[MarketBar, ...]
    derived: tuple[ResampleResult, ...]
    trading_days: frozenset[date]
    maximum_gap_seconds: float
    gap_counts: Mapping[str, int]
    session_bar_counts: Mapping[str, int]


def analyze_hybrid_chunk(
    *,
    broker_symbol: str,
    chunk_id: str,
    source_manifest_path: str,
    source_manifest_sha256: str,
    source_bars_sha256: str,
    requested_start: str,
    requested_end: str,
    quality_state: str,
    bars: Iterable[MarketBar],
) -> HybridChunkAnalysis:
    """Validate chronology and derive complete M5/M15/H1 bars for one chunk."""

    rows = tuple(bars)
    if not rows:
        raise ValueError("hybrid quality analysis requires non-empty M1 bars")
    if any(row.broker_symbol != broker_symbol for row in rows):
        raise ValueError("hybrid chunk contains mixed broker symbols")
    if any(row.timeframe.upper() != "M1" for row in rows):
        raise ValueError("hybrid quality analysis accepts M1 bars only")
    if any(
        current.start_time <= previous.start_time
        for previous, current in zip(rows, rows[1:])
    ):
        raise ValueError("hybrid M1 timestamps must be unique and increasing")
    if any(row.start_time.second or row.start_time.microsecond for row in rows):
        raise ValueError("hybrid M1 bars must be minute aligned")
    gaps = [
        (current.start_time - previous.start_time).total_seconds()
        for previous, current in zip(rows, rows[1:])
    ]
    return HybridChunkAnalysis(
        broker_symbol=broker_symbol,
        chunk_id=chunk_id,
        source_manifest_path=source_manifest_path,
        source_manifest_sha256=source_manifest_sha256,
        source_bars_sha256=source_bars_sha256,
        requested_start=requested_start,
        requested_end=requested_end,
        quality_state=quality_state,
        m1_bar_count=len(rows),
        bars=rows,
        derived=tuple(
            resample_complete_m1_bars(rows, timeframe)
            for timeframe in DERIVED_TIMEFRAMES
        ),
        trading_days=frozenset(row.start_time.astimezone(UTC).date() for row in rows),
        maximum_gap_seconds=max(gaps, default=0.0),
        gap_counts={
            "over_5_minutes": sum(value > 300 for value in gaps),
            "over_60_minutes": sum(value > 3600 for value in gaps),
            "over_300_minutes": sum(value > 18000 for value in gaps),
        },
        session_bar_counts=_counts(_session(row) for row in rows),
    )


def build_hybrid_quality_report(
    *,
    protocol: Mapping[str, Any],
    collection_request: Mapping[str, Any],
    analyses: Iterable[HybridChunkAnalysis],
    xauusd_trading_days: Iterable[date],
    xauusd_source_sha256: str,
) -> dict[str, Any]:
    """Evaluate only the frozen development-data quality gates."""

    rows = tuple(analyses)
    expected_symbols = REQUIRED_SYMBOLS + AUXILIARY_SYMBOLS
    if tuple(collection_request.get("broker_symbols", ())) != expected_symbols:
        raise ValueError("hybrid collection symbols do not match the frozen protocol")
    if collection_request.get("protocol_sha256") != protocol.get("protocol_sha256"):
        raise ValueError("hybrid collection protocol hash mismatch")
    expected_total = _expected_chunk_count(collection_request)
    expected_per_symbol = expected_total // len(expected_symbols)
    by_symbol: dict[str, list[HybridChunkAnalysis]] = {
        symbol: [] for symbol in expected_symbols
    }
    for row in rows:
        if row.broker_symbol not in by_symbol:
            raise ValueError(f"unexpected hybrid symbol: {row.broker_symbol}")
        by_symbol[row.broker_symbol].append(row)
    symbol_reports = {}
    day_sets = {symbol: set() for symbol in expected_symbols}
    for symbol, values in by_symbol.items():
        for value in values:
            day_sets[symbol].update(value.trading_days)
        symbol_reports[symbol] = {
            "requirement": "REQUIRED" if symbol in REQUIRED_SYMBOLS else "AUXILIARY",
            "saved_chunk_count": len(values),
            "expected_chunk_count": expected_per_symbol,
            "chunk_coverage": len(values) / expected_per_symbol if expected_per_symbol else 0.0,
            "m1_bar_count": sum(value.m1_bar_count for value in values),
            "trading_day_count": len(day_sets[symbol]),
            "raw_quality_states": _counts(value.quality_state for value in values),
            "maximum_observed_gap_seconds": max(
                (value.maximum_gap_seconds for value in values), default=0.0
            ),
            "gap_counts": _sum_mappings(value.gap_counts for value in values),
            "session_bar_counts": _sum_mappings(
                value.session_bar_counts for value in values
            ),
            "derived": {
                timeframe: {
                    "complete_bar_count": sum(
                        result.complete_bucket_count
                        for value in values
                        for result in value.derived
                        if result.timeframe == timeframe
                    ),
                    "incomplete_bucket_count": sum(
                        result.incomplete_bucket_count
                        for value in values
                        for result in value.derived
                        if result.timeframe == timeframe
                    ),
                }
                for timeframe in DERIVED_TIMEFRAMES
            },
        }
    common_days = set(xauusd_trading_days)
    for symbol in REQUIRED_SYMBOLS:
        common_days &= day_sets[symbol]
    minimum_coverage = float(protocol["quality_gate"]["minimum_mt5_required_coverage"])
    minimum_days = int(protocol["quality_gate"]["minimum_common_trading_days"])
    complete = sum(len(value) for value in by_symbol.values()) == expected_total
    required_coverage_passed = all(
        symbol_reports[symbol]["chunk_coverage"] >= minimum_coverage
        for symbol in REQUIRED_SYMBOLS
    )
    common_days_passed = len(common_days) >= minimum_days
    raw_quality_passed = all(
        set(symbol_reports[symbol]["raw_quality_states"]) <= {"OK"}
        and symbol_reports[symbol]["saved_chunk_count"] > 0
        for symbol in REQUIRED_SYMBOLS
    )
    if not complete:
        status = "PARTIAL_COLLECTION_QUALITY_NOT_DECIDABLE"
    elif required_coverage_passed and common_days_passed and raw_quality_passed:
        status = "MT5_QUALITY_GATE_PASSED_FRED_ASOF_AUDIT_REQUIRED"
    else:
        status = "MT5_QUALITY_GATE_FAILED_STOP_BEFORE_FEATURE_JOIN"
    return {
        "schema_version": 1,
        "source": "xauusd_hybrid_mt5_context_quality_audit",
        "status": status,
        "protocol_id": protocol["protocol_id"],
        "protocol_sha256": protocol["protocol_sha256"],
        "collection_id": collection_request["collection_id"],
        "collection_complete": complete,
        "expected_chunk_count": expected_total,
        "verified_chunk_count": len(rows),
        "remaining_chunk_count": max(0, expected_total - len(rows)),
        "symbol_reports": symbol_reports,
        "xauusd_source_sha256": xauusd_source_sha256,
        "xauusd_trading_day_count": len(set(xauusd_trading_days)),
        "required_common_trading_day_count": len(common_days),
        "quality_gates": {
            "minimum_common_trading_days": minimum_days,
            "minimum_required_symbol_chunk_coverage": minimum_coverage,
            "required_symbol_coverage_passed": required_coverage_passed,
            "common_trading_days_passed": common_days_passed,
            "raw_chunk_quality_passed": raw_quality_passed,
            "fred_asof_audit_performed": False,
        },
        "interpretation": {
            "partial_results_can_approve_quality": False,
            "passing_mt5_quality_can_approve_training": False,
            "next_action": (
                "CONTINUE_RESUMABLE_COLLECTION"
                if not complete
                else "RUN_FRED_ASOF_COVERAGE_AUDIT"
            ),
        },
        "raw_market_prices_opened": bool(rows),
        "derived_context_bars_built": bool(rows),
        "source_target_values_opened": False,
        "source_outcome_tables_opened": False,
        "test_opened": False,
        "holdout_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": False,
        "model_selected": False,
        "pnl_calculated": False,
        "shadow_mode_activated": False,
        "orders_enabled": False,
    }


def _expected_chunk_count(request: Mapping[str, Any]) -> int:
    from datetime import datetime

    start = datetime.fromisoformat(str(request["requested_start"]))
    end = datetime.fromisoformat(str(request["requested_end"]))
    days = (end - start).total_seconds() / 86400
    chunk_days = int(request["chunk_days"])
    periods = int((days + chunk_days - 1) // chunk_days)
    return periods * len(request["broker_symbols"])


def _session(row: MarketBar) -> str:
    hour = row.start_time.astimezone(UTC).hour
    if hour < 7:
        return "ASIA"
    if hour < 12:
        return "LONDON"
    if hour < 16:
        return "LONDON_NEW_YORK_OVERLAP"
    if hour < 21:
        return "NEW_YORK"
    return "OFF_HOURS"


def _counts(values: Iterable[str]) -> dict[str, int]:
    result: dict[str, int] = {}
    for value in values:
        result[value] = result.get(value, 0) + 1
    return dict(sorted(result.items()))


def _sum_mappings(values: Iterable[Mapping[str, int]]) -> dict[str, int]:
    result: dict[str, int] = {}
    for value in values:
        for key, count in value.items():
            result[key] = result.get(key, 0) + int(count)
    return dict(sorted(result.items()))
