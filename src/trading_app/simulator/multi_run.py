"""Chronological baseline evaluation across immutable normalized history runs."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Iterable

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
from trading_app.simulator.loader import ReplayDataset, load_replay_dataset
from trading_app.simulator.models import SimulationCosts, TradePlan


@dataclass(frozen=True, slots=True)
class RunBaselineEvaluation:
    source_run_id: str
    requested_start: datetime
    requested_end: datetime
    generated_plan_count: int
    scenarios: tuple[BatchScenarioSummary, ...]


@dataclass(frozen=True, slots=True)
class MultiRunBaselineEvaluation:
    baseline: BaselineName
    generated_plan_count: int
    runs: tuple[RunBaselineEvaluation, ...]
    aggregate_scenarios: tuple[BatchScenarioSummary, ...]


@dataclass(frozen=True, slots=True)
class MultiRunBaselineReport:
    research_id: str
    broker_name: str
    broker_server: str
    broker_symbol: str
    source_run_ids: tuple[str, ...]
    evaluations: tuple[MultiRunBaselineEvaluation, ...]


def discover_replay_datasets(
    history_root: Path,
    *,
    run_prefix: str,
    require_complete_bars: bool = True,
) -> list[ReplayDataset]:
    """Discover compatible normalized runs and order them chronologically."""

    if not history_root.is_dir():
        raise ValueError(f"history root does not exist: {history_root}")
    if not run_prefix.strip():
        raise ValueError("run_prefix must not be empty")
    manifest_paths = []
    for path in sorted(history_root.rglob("manifest.json")):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError(f"invalid history manifest {path}: {exc}") from exc
        if str(payload.get("run_id", "")).startswith(run_prefix):
            manifest_paths.append(path)
    if not manifest_paths:
        raise ValueError(f"no normalized history runs match prefix: {run_prefix}")

    datasets = [load_replay_dataset(path) for path in manifest_paths]
    if require_complete_bars:
        incomplete = [
            dataset.source_run_id
            for dataset in datasets
            if dataset.missing_bar_estimate not in (0, None)
        ]
        if incomplete:
            raise ValueError(f"history runs contain missing bars: {', '.join(incomplete)}")
    _validate_compatible(datasets)
    ordered = sorted(datasets, key=_dataset_start)
    _validate_non_overlapping(ordered)
    return ordered


def evaluate_multi_run_baselines(
    datasets: Iterable[ReplayDataset],
    *,
    research_id: str,
    config: BaselineConfig,
    base_costs: SimulationCosts,
    cost_multipliers: Iterable[Decimal],
) -> MultiRunBaselineReport:
    """Evaluate fixed baselines per run and aggregate in chronological order."""

    ordered = sorted(tuple(datasets), key=_dataset_start)
    if not ordered:
        raise ValueError("multi-run evaluation requires at least one dataset")
    _validate_compatible(list(ordered))
    _validate_non_overlapping(list(ordered))
    multipliers = tuple(cost_multipliers)
    if not multipliers or any(multiplier <= 0 for multiplier in multipliers):
        raise ValueError("cost multipliers must contain positive values")
    if len(set(multipliers)) != len(multipliers):
        raise ValueError("cost multipliers must be unique")

    evaluations = []
    for baseline in BaselineName:
        run_evaluations = []
        aggregate_results = [[] for _ in multipliers]
        total_plans = 0
        for dataset in ordered:
            plans = generate_baseline_plans(dataset, baseline, config)
            scenarios = _evaluate_run(
                dataset,
                plans,
                baseline=baseline,
                base_costs=base_costs,
                multipliers=multipliers,
            )
            for index, scenario in enumerate(scenarios):
                aggregate_results[index].extend(scenario.results)
            total_plans += len(plans)
            run_evaluations.append(
                RunBaselineEvaluation(
                    source_run_id=dataset.source_run_id,
                    requested_start=_dataset_start(dataset),
                    requested_end=_dataset_end(dataset),
                    generated_plan_count=len(plans),
                    scenarios=scenarios,
                )
            )
        aggregate_scenarios = tuple(
            summarize_batch_results(results, cost_multiplier=multiplier)
            for results, multiplier in zip(aggregate_results, multipliers)
        )
        evaluations.append(
            MultiRunBaselineEvaluation(
                baseline=baseline,
                generated_plan_count=total_plans,
                runs=tuple(run_evaluations),
                aggregate_scenarios=aggregate_scenarios,
            )
        )

    first = ordered[0]
    return MultiRunBaselineReport(
        research_id=research_id,
        broker_name=first.broker_name,
        broker_server=first.broker_server,
        broker_symbol=first.specification.broker_symbol,
        source_run_ids=tuple(dataset.source_run_id for dataset in ordered),
        evaluations=tuple(evaluations),
    )


def _evaluate_run(
    dataset: ReplayDataset,
    plans: list[TradePlan],
    *,
    baseline: BaselineName,
    base_costs: SimulationCosts,
    multipliers: tuple[Decimal, ...],
) -> tuple[BatchScenarioSummary, ...]:
    if not plans:
        return tuple(
            summarize_batch_results((), cost_multiplier=multiplier)
            for multiplier in multipliers
        )
    return simulate_batch(
        dataset,
        plans,
        batch_id=f"{dataset.source_run_id}-{baseline.value.lower()}",
        base_costs=base_costs,
        cost_multipliers=multipliers,
    ).scenarios


def _validate_compatible(datasets: list[ReplayDataset]) -> None:
    if not datasets:
        return
    first = datasets[0]
    first_specification = _specification_key(first)
    for dataset in datasets[1:]:
        if (
            dataset.broker_name != first.broker_name
            or dataset.broker_server != first.broker_server
            or _specification_key(dataset) != first_specification
        ):
            raise ValueError("multi-run datasets have incompatible broker symbol specifications")


def _specification_key(dataset: ReplayDataset) -> tuple[object, ...]:
    specification = dataset.specification
    return (
        specification.broker_symbol,
        specification.point,
        specification.tick_size,
        specification.tick_value,
        specification.contract_size,
        specification.volume_min,
        specification.volume_max,
        specification.volume_step,
    )


def _validate_non_overlapping(datasets: list[ReplayDataset]) -> None:
    for previous, current in zip(datasets, datasets[1:]):
        if _dataset_end(previous) > _dataset_start(current):
            raise ValueError("multi-run history windows overlap")


def _dataset_start(dataset: ReplayDataset) -> datetime:
    if dataset.requested_start is not None:
        return dataset.requested_start
    if dataset.bars:
        return dataset.bars[0].start_time
    raise ValueError(f"dataset has no start timestamp: {dataset.source_run_id}")


def _dataset_end(dataset: ReplayDataset) -> datetime:
    if dataset.requested_end is not None:
        return dataset.requested_end
    if dataset.bars:
        return dataset.bars[-1].start_time + timedelta(minutes=1)
    raise ValueError(f"dataset has no end timestamp: {dataset.source_run_id}")
