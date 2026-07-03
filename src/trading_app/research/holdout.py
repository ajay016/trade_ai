"""Protocol-enforced collection and evaluation of prospective holdout runs."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, date, datetime, time
from decimal import Decimal
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping

from trading_app.config import Settings
from trading_app.mt5_gateway.interface import MT5MarketDataGateway
from trading_app.services.mt5_history_backfill import BackfillSummary, run_history_backfill
from trading_app.simulator.baselines import (
    BaselineConfig,
    BaselineName,
    generate_baseline_plans,
)
from trading_app.simulator.batch import (
    BatchScenarioSummary,
    simulate_batch,
    summarize_batch_results,
)
from trading_app.simulator.loader import ReplayDataset
from trading_app.simulator.models import SimulationCosts

Clock = Callable[[], datetime]


@dataclass(frozen=True, slots=True)
class ProspectiveRunEvaluation:
    source_run_id: str
    summary: BatchScenarioSummary


@dataclass(frozen=True, slots=True)
class ProspectiveHoldoutReport:
    evaluation_id: str
    protocol_id: str
    protocol_sha256: str
    selected_baseline: BaselineName
    cost_multiplier: Decimal
    source_run_ids: tuple[str, ...]
    run_evaluations: tuple[ProspectiveRunEvaluation, ...]
    aggregate_summary: BatchScenarioSummary


def run_protocol_holdout_collection(
    settings: Settings,
    protocol: Mapping[str, Any],
    *,
    start_date: date,
    end_date: date,
    gateway: MT5MarketDataGateway | None = None,
    clock: Clock | None = None,
) -> BackfillSummary:
    """Collect only completed post-cutoff sessions defined by a locked protocol."""

    _validate_protocol_rules(protocol)
    _validate_settings(settings, protocol)
    session_start, session_end = _source_session(protocol)
    cutoff = _prospective_cutoff(protocol)
    first_start = datetime.combine(start_date, session_start, tzinfo=UTC)
    last_end = datetime.combine(end_date, session_end, tzinfo=UTC)
    if first_start <= cutoff:
        raise ValueError("prospective holdout dates must start after the protocol lock")
    now = (clock or _utc_now)()
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("holdout collection clock must be timezone-aware")
    if last_end > now.astimezone(UTC):
        raise ValueError("prospective holdout session has not completed yet")
    return run_history_backfill(
        settings,
        start_date=start_date,
        end_date=end_date,
        session_start=session_start,
        session_end=session_end,
        run_prefix=str(protocol["holdout_run_prefix"]),
        include_weekends=False,
        gateway=gateway,
    )


def evaluate_prospective_holdout(
    protocol: Mapping[str, Any],
    datasets: Iterable[ReplayDataset],
    *,
    evaluation_id: str,
) -> ProspectiveHoldoutReport:
    """Evaluate only the frozen baseline after the minimum unseen run count exists."""

    _validate_protocol_rules(protocol)
    ordered = sorted(tuple(datasets), key=_dataset_start)
    minimum = int(protocol["minimum_holdout_runs"])
    if len(ordered) < minimum:
        raise ValueError(
            f"prospective holdout requires at least {minimum} runs; received {len(ordered)}"
        )
    prefix = str(protocol["holdout_run_prefix"])
    cutoff = _prospective_cutoff(protocol)
    session_start, session_end = _source_session(protocol)
    for dataset in ordered:
        if not dataset.source_run_id.startswith(prefix):
            raise ValueError("holdout dataset run ID does not match the locked prefix")
        if _dataset_start(dataset) <= cutoff:
            raise ValueError("holdout dataset is not after the protocol lock")
        if dataset.missing_bar_estimate not in (0, None):
            raise ValueError("holdout dataset contains missing M1 bars")
        if (
            _dataset_start(dataset).time() != session_start
            or _dataset_end(dataset).time() != session_end
        ):
            raise ValueError("holdout dataset session does not match the locked UTC session")
        _validate_dataset_broker(dataset, protocol)

    baseline = BaselineName(str(protocol["selected_fixed_baseline"]))
    config = _baseline_config(protocol["baseline_config"])
    base_costs = _simulation_costs(protocol["base_costs"])
    multiplier = Decimal(str(protocol["selection_cost_multiplier"]))
    run_evaluations = []
    aggregate_results = []
    for dataset in ordered:
        plans = generate_baseline_plans(dataset, baseline, config)
        if plans:
            summary = simulate_batch(
                dataset,
                plans,
                batch_id=f"prospective-{dataset.source_run_id}",
                base_costs=base_costs,
                cost_multipliers=(multiplier,),
            ).scenarios[0]
        else:
            summary = summarize_batch_results((), cost_multiplier=multiplier)
        aggregate_results.extend(summary.results)
        run_evaluations.append(
            ProspectiveRunEvaluation(
                source_run_id=dataset.source_run_id,
                summary=summary,
            )
        )
    return ProspectiveHoldoutReport(
        evaluation_id=evaluation_id,
        protocol_id=str(protocol["protocol_id"]),
        protocol_sha256=str(protocol["protocol_sha256"]),
        selected_baseline=baseline,
        cost_multiplier=multiplier,
        source_run_ids=tuple(dataset.source_run_id for dataset in ordered),
        run_evaluations=tuple(run_evaluations),
        aggregate_summary=summarize_batch_results(
            aggregate_results,
            cost_multiplier=multiplier,
        ),
    )


def _validate_settings(settings: Settings, protocol: Mapping[str, Any]) -> None:
    expected = (
        str(protocol["broker_name"]),
        str(protocol["broker_server"]),
        str(protocol["broker_symbol"]),
    )
    actual = (settings.broker_name, settings.broker_server, settings.broker_symbol)
    if actual != expected:
        raise ValueError("local broker settings do not match the locked research protocol")
    if settings.account_type.lower() != "demo":
        raise ValueError("prospective holdout collection is demo-only")
    if settings.canonical_symbol != protocol["canonical_symbol"]:
        raise ValueError("local canonical symbol does not match the locked protocol")


def _validate_protocol_rules(protocol: Mapping[str, Any]) -> None:
    if protocol.get("status") != "LOCKED":
        raise ValueError("prospective research protocol is not locked")
    disabled_flags = (
        "holdout_rule_changes_allowed",
        "ml_training_allowed",
        "demo_execution_allowed",
        "live_trading_allowed",
    )
    if any(protocol.get(flag) is not False for flag in disabled_flags):
        raise ValueError("locked protocol safety flags are not disabled")


def _validate_dataset_broker(
    dataset: ReplayDataset,
    protocol: Mapping[str, Any],
) -> None:
    if (
        dataset.broker_name != protocol["broker_name"]
        or dataset.broker_server != protocol["broker_server"]
        or dataset.specification.broker_symbol != protocol["broker_symbol"]
    ):
        raise ValueError("holdout dataset broker does not match the locked protocol")


def _source_session(protocol: Mapping[str, Any]) -> tuple[time, time]:
    path = Path(str(protocol["source_walk_forward_report"]))
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != protocol["source_walk_forward_sha256"]:
        raise ValueError("locked source walk-forward report hash mismatch")
    source = json.loads(raw)
    runs = source["multi_run_report"]["evaluations"][0]["runs"]
    starts = {datetime.fromisoformat(str(run["requested_start"])).time() for run in runs}
    ends = {datetime.fromisoformat(str(run["requested_end"])).time() for run in runs}
    if len(starts) != 1 or len(ends) != 1:
        raise ValueError("development runs do not share one fixed UTC session")
    return next(iter(starts)), next(iter(ends))


def _prospective_cutoff(protocol: Mapping[str, Any]) -> datetime:
    development_cutoff = datetime.fromisoformat(
        str(protocol["holdout_must_start_after"])
    )
    protocol_lock = datetime.fromisoformat(str(protocol["created_at"]))
    if (
        development_cutoff.tzinfo is None
        or development_cutoff.utcoffset() is None
        or protocol_lock.tzinfo is None
        or protocol_lock.utcoffset() is None
    ):
        raise ValueError("protocol cutoffs must be timezone-aware")
    return max(development_cutoff, protocol_lock)


def _baseline_config(value: Mapping[str, Any]) -> BaselineConfig:
    return BaselineConfig(
        lookback_bars=int(value["lookback_bars"]),
        decision_interval_minutes=int(value["decision_interval_minutes"]),
        volume=Decimal(str(value["volume"])),
        stop_distance=Decimal(str(value["stop_distance"])),
        target_distance=Decimal(str(value["target_distance"])),
        latency_ms=int(value["latency_ms"]),
    )


def _simulation_costs(value: Mapping[str, Any]) -> SimulationCosts:
    return SimulationCosts(
        slippage_points=Decimal(str(value["slippage_points"])),
        commission_per_lot_per_side=Decimal(str(value["commission_per_lot_per_side"])),
        max_quote_gap_seconds=Decimal(str(value["max_quote_gap_seconds"])),
    )


def _dataset_start(dataset: ReplayDataset) -> datetime:
    if dataset.requested_start is None:
        raise ValueError(f"holdout dataset has no requested_start: {dataset.source_run_id}")
    return dataset.requested_start


def _dataset_end(dataset: ReplayDataset) -> datetime:
    if dataset.requested_end is None:
        raise ValueError(f"holdout dataset has no requested_end: {dataset.source_run_id}")
    return dataset.requested_end


def _utc_now() -> datetime:
    return datetime.now(tz=UTC)
