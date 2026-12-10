"""Tick replay and frozen-gate metrics for the multi-timeframe LONG candidate."""

from __future__ import annotations

import random
from collections import defaultdict
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR
from typing import Any, Iterable, Mapping, Sequence

from trading_app.mt5_gateway.real import icmarkets_us_dst_history_offset
from trading_app.schemas import HistoricalMarketTick


@dataclass(frozen=True, slots=True)
class CandidatePositionResult:
    signal_time: datetime
    subtype: str
    status: str
    exit_reason: str
    entry_time: datetime | None = None
    exit_time: datetime | None = None
    entry_price: Decimal | None = None
    exit_price: Decimal | None = None
    stop_price: Decimal | None = None
    base_net_ticks: Decimal | None = None
    stressed_net_ticks: Decimal | None = None

    def json(self) -> dict[str, object]:
        return {
            key: (value.isoformat() if isinstance(value, datetime) else str(value) if isinstance(value, Decimal) else value)
            for key, value in asdict(self).items()
        }


def evaluate_candidate_ticks(
    *,
    protocol: Mapping[str, Any],
    contexts: Iterable[Mapping[str, Any]],
    ticks: Sequence[HistoricalMarketTick],
    point: Decimal,
    tick_size: Decimal,
    tick_value_per_lot: Decimal,
    max_quote_gap_seconds: Decimal | None = None,
) -> tuple[list[CandidatePositionResult], dict[str, int]]:
    """Replay eligible signals sequentially; overlapping signals are ignored."""

    if point <= 0 or tick_size <= 0 or tick_value_per_lot <= 0:
        raise ValueError("point, tick size, and tick value must be positive")
    if any(ticks[index].event_time <= ticks[index - 1].event_time for index in range(1, len(ticks))):
        raise ValueError("ticks must be strictly chronological")
    candidate = protocol["candidate"]
    entry_rule = candidate["entry_rule"]
    execution = protocol["execution_assumptions"]
    gap_policy = execution.get("gap_policy")
    if isinstance(gap_policy, Mapping):
        entry_quote_freshness_seconds = Decimal(
            str(gap_policy["entry_quote_freshness_seconds"])
        )
        frozen_gap = Decimal(str(gap_policy["in_position_max_unobserved_seconds"]))
        execution_aware_gap_policy = True
    else:
        frozen_gap = Decimal(str(execution["max_quote_gap_seconds"]))
        entry_quote_freshness_seconds = frozen_gap
        execution_aware_gap_policy = False
    if max_quote_gap_seconds is not None and max_quote_gap_seconds != frozen_gap:
        raise ValueError("quote-gap threshold differs from the locked protocol")
    max_quote_gap_seconds = frozen_gap
    slippage = Decimal(str(execution["slippage_points_per_side"])) * point
    stress = Decimal(str(execution["stressed_cost_multiplier"]))
    commission_ticks = (
        Decimal("2") * Decimal(str(execution["commission_per_lot_per_side"]))
        / tick_value_per_lot
    )
    maximum_hold = timedelta(
        minutes=int(candidate["exit_rule_for_first_evaluation"]["maximum_holding_minutes"])
    )
    latency = timedelta(milliseconds=int(entry_rule["latency_milliseconds"]))
    counts: dict[str, int] = defaultdict(int)
    results: list[CandidatePositionResult] = []
    blocked_until: datetime | None = None
    tick_cursor = 0

    for context in sorted(contexts, key=lambda row: str(row["checkpoint_time"])):
        signal_time = datetime.fromisoformat(str(context["checkpoint_time"]))
        counts["context_rows"] += 1
        if blocked_until is not None and signal_time <= blocked_until:
            counts["overlap_signals_ignored"] += 1
            continue
        if not _eligible_context(context, protocol):
            counts["ineligible_context_rows"] += 1
            continue
        counts["eligible_signals"] += 1
        while tick_cursor < len(ticks) and ticks[tick_cursor].event_time < signal_time:
            tick_cursor += 1
        result, tick_cursor = _replay_one(
            signal_time=signal_time,
            subtype=_subtype(context["features"]),
            features=context["features"],
            ticks=ticks,
            start_index=tick_cursor,
            eligible_time=signal_time + latency,
            maximum_hold=maximum_hold,
            point=point,
            tick_size=tick_size,
            slippage=slippage,
            stress=stress,
            commission_ticks=commission_ticks,
            stop_noise_multiplier=Decimal(str(candidate["protective_stop"]["stop_noise_multiplier"])),
            stop_cost_buffer_multiplier=Decimal(str(candidate["protective_stop"]["stop_cost_buffer_multiplier"])),
            maximum_spread_points=Decimal(str(entry_rule["maximum_spread_points"])),
            max_quote_gap_seconds=max_quote_gap_seconds,
            entry_quote_freshness_seconds=entry_quote_freshness_seconds,
            execution_aware_gap_policy=execution_aware_gap_policy,
        )
        results.append(result)
        counts[result.status.lower()] += 1
        blocked_until = result.exit_time or signal_time
    return results, dict(sorted(counts.items()))


def build_evaluation_report(
    results: Sequence[CandidatePositionResult],
    *,
    protocol: Mapping[str, Any],
    bootstrap_samples: int = 2000,
    bootstrap_seed: int = 20260711,
) -> dict[str, object]:
    """Calculate all frozen acceptance checks without changing their thresholds."""

    completed = [row for row in results if row.status == "COMPLETED"]
    base = [row.base_net_ticks for row in completed if row.base_net_ticks is not None]
    stressed = [row.stressed_net_ticks for row in completed if row.stressed_net_ticks is not None]
    gate = protocol["one_time_acceptance_gate"]
    base_metrics = _metrics(base)
    stressed_metrics = _metrics(stressed)
    lower = _bootstrap_lower(base, samples=bootstrap_samples, seed=bootstrap_seed)
    months = _group_means(completed, key=lambda row: row.exit_time.strftime("%Y-%m"), field="base_net_ticks")
    subtypes = _group_means(completed, key=lambda row: row.subtype, field="base_net_ticks")
    positive_months = sum(value > 0 for value in months.values())
    month_totals = _group_totals(
        completed, key=lambda row: row.exit_time.strftime("%Y-%m"), field="base_net_ticks"
    )
    positive_total = sum(max(Decimal("0"), value) for value in month_totals.values())
    concentration = (
        max((max(Decimal("0"), value) for value in month_totals.values()), default=Decimal("0")) / positive_total
        if positive_total > 0 else None
    )
    checks = {
        "minimum_independent_positions": len(completed) >= int(gate["minimum_independent_positions"]),
        "base_expectancy_positive": base_metrics["expectancy_ticks"] is not None and base_metrics["expectancy_ticks"] > 0,
        "stressed_expectancy_positive": stressed_metrics["expectancy_ticks"] is not None and stressed_metrics["expectancy_ticks"] > 0,
        "base_profit_factor": _pf_pass(base_metrics["profit_factor"], Decimal(str(gate["base_cost_profit_factor_minimum"]))),
        "stressed_profit_factor": _pf_pass(stressed_metrics["profit_factor"], Decimal(str(gate["stressed_cost_profit_factor_minimum"]))),
        "bootstrap_lower_bound_positive": lower is not None and lower > 0,
        "minimum_positive_months": positive_months >= int(gate["minimum_positive_calendar_months"]),
        "month_concentration": concentration is not None and concentration <= Decimal(str(gate["maximum_single_month_profit_contribution_fraction"])),
        "alignment_subtypes_non_negative": all(value >= 0 for value in subtypes.values()) and {"ALL_ALIGNED_LONG", "HIGHER_ALIGNED_LONG"}.issubset(subtypes),
    }
    passed = all(checks.values())
    return {
        "position_count": len(results),
        "completed_positions": len(completed),
        "status_counts": _counts(row.status for row in results),
        "exit_reason_counts": _counts(row.exit_reason for row in results),
        "base_cost": _json_metrics(base_metrics),
        "stressed_cost": _json_metrics(stressed_metrics),
        "bootstrap_95_percent_expectancy_lower_ticks": _optional_text(lower),
        "monthly_expectancy_ticks": {key: str(value) for key, value in months.items()},
        "subtype_expectancy_ticks": {key: str(value) for key, value in subtypes.items()},
        "positive_month_count": positive_months,
        "maximum_positive_month_contribution_fraction": _optional_text(concentration),
        "gate_checks": checks,
        "gate_passed": passed,
        "decision": "ALLOW_SHADOW_ENGINEERING_ONLY" if passed else "REJECT_CANDIDATE",
        "holdout_file_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": False,
        "orders_enabled": False,
    }


def _eligible_context(context: Mapping[str, Any], protocol: Mapping[str, Any]) -> bool:
    if context.get("quality_state") != "OK":
        return False
    features = context["features"]
    required = protocol["candidate"]["entry_rule"]["required_trend_directions"]
    if any(int(features[name]) != int(value) for name, value in required.items()):
        return False
    return Decimal(str(features["spread_points"])) <= Decimal(
        str(protocol["candidate"]["entry_rule"]["maximum_spread_points"])
    )


def _replay_one(
    *, signal_time: datetime, subtype: str, features: Mapping[str, Any],
    ticks: Sequence[HistoricalMarketTick], start_index: int, eligible_time: datetime,
    maximum_hold: timedelta, point: Decimal, tick_size: Decimal, slippage: Decimal,
    stress: Decimal, commission_ticks: Decimal, stop_noise_multiplier: Decimal,
    stop_cost_buffer_multiplier: Decimal, maximum_spread_points: Decimal,
    max_quote_gap_seconds: Decimal, entry_quote_freshness_seconds: Decimal,
    execution_aware_gap_policy: bool,
) -> tuple[CandidatePositionResult, int]:
    previous = None
    entry_index = None
    for index in range(start_index, len(ticks)):
        tick = ticks[index]
        if previous is not None and _gap(previous, tick) > entry_quote_freshness_seconds and previous.event_time < eligible_time <= tick.event_time:
            return CandidatePositionResult(signal_time, subtype, "CENSORED", "ENTRY_QUOTE_GAP", exit_time=tick.event_time), index
        if tick.event_time >= eligible_time:
            entry_index = index
            break
        previous = tick
    if entry_index is None:
        return CandidatePositionResult(signal_time, subtype, "NO_FILL", "NO_QUOTE_AFTER_LATENCY"), len(ticks)
    entry_tick = ticks[entry_index]
    # A first quote can be stale even when the supplied slice has no preceding
    # tick. Compare it directly with the latency-adjusted eligibility instant.
    if Decimal(str((entry_tick.event_time - eligible_time).total_seconds())) > entry_quote_freshness_seconds:
        return CandidatePositionResult(
            signal_time, subtype, "CENSORED", "STALE_ENTRY_QUOTE",
            exit_time=entry_tick.event_time,
        ), entry_index
    spread_ticks = entry_tick.spread / tick_size
    if entry_tick.spread / point > maximum_spread_points:
        return CandidatePositionResult(
            signal_time, subtype, "NO_FILL", "ENTRY_SPREAD_LIMIT",
            exit_time=entry_tick.event_time,
        ), entry_index
    entry_price = _ceil(entry_tick.ask + slippage, tick_size)
    structure = Decimal(str(features["h1_distance_from_low_ticks"])) + stop_cost_buffer_multiplier * (spread_ticks + slippage / tick_size)
    noise = stop_noise_multiplier * Decimal(str(features["h1_avg_m1_range_ticks"]))
    stop_price = _floor(entry_price - max(structure, noise) * tick_size, tick_size)
    deadline = entry_tick.event_time + maximum_hold
    previous = entry_tick
    for index in range(entry_index, len(ticks)):
        tick = ticks[index]
        gap = _gap(previous, tick) if index > entry_index else Decimal("0")
        reason = None
        if tick.bid <= stop_price:
            # A recorded breach is not ambiguous: model the broker stop at the
            # first executable bid, including adverse gap-through execution.
            reason = "PROTECTIVE_STOP_GAP" if gap > max_quote_gap_seconds else "PROTECTIVE_STOP"
        elif gap > max_quote_gap_seconds:
            if execution_aware_gap_policy and is_scheduled_closure_gap(previous.event_time, tick.event_time):
                return CandidatePositionResult(signal_time, subtype, "CENSORED", "SCHEDULED_MARKET_CLOSURE", entry_tick.event_time, tick.event_time, entry_price, None, stop_price), index
            exit_reason = "UNTRUSTED_IN_POSITION_GAP" if execution_aware_gap_policy else "UNTRUSTED_QUOTE_GAP"
            return CandidatePositionResult(signal_time, subtype, "CENSORED", exit_reason, entry_tick.event_time, tick.event_time, entry_price, None, stop_price), index
        elif tick.event_time >= deadline:
            reason = "MAXIMUM_HOLD"
        if reason:
            exit_price = _floor(tick.bid - slippage, tick_size)
            base_ticks = (exit_price - entry_price) / tick_size - commission_ticks
            # Stress actual spread plus explicit costs without changing the price path.
            extra = (stress - 1) * (spread_ticks + Decimal("2") * slippage / tick_size + commission_ticks)
            stressed_ticks = base_ticks - extra
            return CandidatePositionResult(signal_time, subtype, "COMPLETED", reason, entry_tick.event_time, tick.event_time, entry_price, exit_price, stop_price, base_ticks, stressed_ticks), index
        previous = tick
    return CandidatePositionResult(signal_time, subtype, "CENSORED", "END_OF_DATA", entry_tick.event_time, ticks[-1].event_time if ticks else None, entry_price, None, stop_price), len(ticks)


def _subtype(features: Mapping[str, Any]) -> str:
    return "ALL_ALIGNED_LONG" if int(features["m15_trend_direction"]) == 1 and int(features["m30_trend_direction"]) == 1 else "HIGHER_ALIGNED_LONG"


def _metrics(values: Sequence[Decimal]) -> dict[str, Decimal | int | None]:
    if not values:
        return {"count": 0, "expectancy_ticks": None, "positive_rate": None, "profit_factor": None, "max_drawdown_ticks": Decimal("0")}
    gross_profit = sum((max(value, Decimal("0")) for value in values), Decimal("0"))
    gross_loss = -sum((min(value, Decimal("0")) for value in values), Decimal("0"))
    equity = peak = drawdown = Decimal("0")
    for value in values:
        equity += value
        peak = max(peak, equity)
        drawdown = max(drawdown, peak - equity)
    return {"count": len(values), "expectancy_ticks": sum(values) / len(values), "positive_rate": Decimal(sum(value > 0 for value in values)) / len(values), "profit_factor": gross_profit / gross_loss if gross_loss else None, "max_drawdown_ticks": drawdown}


def _bootstrap_lower(values: Sequence[Decimal], *, samples: int, seed: int) -> Decimal | None:
    if not values or samples <= 0:
        return None
    generator = random.Random(seed)
    means = sorted(sum(generator.choices(values, k=len(values))) / len(values) for _ in range(samples))
    return means[int(Decimal("0.025") * (len(means) - 1))]


def _group_means(results: Sequence[CandidatePositionResult], *, key, field: str) -> dict[str, Decimal]:
    groups: dict[str, list[Decimal]] = defaultdict(list)
    for row in results:
        value = getattr(row, field)
        if value is not None and row.exit_time is not None:
            groups[key(row)].append(value)
    return {name: sum(values) / len(values) for name, values in sorted(groups.items())}


def _group_totals(results: Sequence[CandidatePositionResult], *, key, field: str) -> dict[str, Decimal]:
    groups: dict[str, Decimal] = defaultdict(Decimal)
    for row in results:
        value = getattr(row, field)
        if value is not None and row.exit_time is not None:
            groups[key(row)] += value
    return dict(sorted(groups.items()))


def _pf_pass(value: Decimal | None, threshold: Decimal) -> bool:
    return value is None or value >= threshold  # no losses means infinite PF


def _json_metrics(metrics: Mapping[str, Any]) -> dict[str, object]:
    return {key: _optional_text(value) if isinstance(value, Decimal) or value is None else value for key, value in metrics.items()}


def _counts(values: Iterable[str]) -> dict[str, int]:
    counts: dict[str, int] = defaultdict(int)
    for value in values:
        counts[value] += 1
    return dict(sorted(counts.items()))


def _optional_text(value: Decimal | None) -> str | None:
    return str(value) if value is not None else None


def _gap(first: HistoricalMarketTick, second: HistoricalMarketTick) -> Decimal:
    return Decimal(str((second.event_time - first.event_time).total_seconds()))


def is_scheduled_closure_gap(previous: datetime, current: datetime) -> bool:
    """Recognize deterministic rollover/weekend gaps without inspecting price."""

    gap = Decimal(str((current - previous).total_seconds()))
    if gap >= Decimal("21600") and previous.weekday() == 4 and current.weekday() in (6, 0):
        return True
    previous_local = previous + icmarkets_us_dst_history_offset(previous)
    current_local = current + icmarkets_us_dst_history_offset(current)
    crosses_local_midnight = previous_local.date() != current_local.date()
    near_rollover = previous_local.hour >= 23 and current_local.hour <= 1
    return crosses_local_midnight and near_rollover and gap <= Decimal("5400")


def _ceil(value: Decimal, step: Decimal) -> Decimal:
    return (value / step).to_integral_value(rounding=ROUND_CEILING) * step


def _floor(value: Decimal, step: Decimal) -> Decimal:
    return (value / step).to_integral_value(rounding=ROUND_FLOOR) * step
