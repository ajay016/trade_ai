"""Batch replay and aggregate metrics for independent offline trade plans."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Iterable

from trading_app.simulator.engine import simulate_trade
from trading_app.simulator.loader import ReplayDataset
from trading_app.simulator.models import (
    ExitReason,
    SimulationCosts,
    SimulationResult,
    SimulationStatus,
    TradePlan,
)


@dataclass(frozen=True, slots=True)
class BatchScenarioSummary:
    cost_multiplier: Decimal
    total_plans: int
    completed: int
    censored: int
    no_fill: int
    wins: int
    losses: int
    breakeven: int
    target_exits: int
    stop_exits: int
    end_of_data_exits: int
    total_net_pnl: Decimal
    expectancy: Decimal | None
    profit_factor: Decimal | None
    max_drawdown: Decimal
    average_mfe_price: Decimal | None
    average_mae_price: Decimal | None
    results: tuple[SimulationResult, ...]


@dataclass(frozen=True, slots=True)
class BatchSimulationReport:
    batch_id: str
    source_run_id: str
    scenarios: tuple[BatchScenarioSummary, ...]


def simulate_batch(
    dataset: ReplayDataset,
    plans: Iterable[TradePlan],
    *,
    batch_id: str,
    base_costs: SimulationCosts,
    cost_multipliers: Iterable[Decimal],
) -> BatchSimulationReport:
    """Replay plans independently under each declared cost multiplier."""

    if not batch_id.strip():
        raise ValueError("batch_id must not be empty")
    ordered_plans = sorted(plans, key=lambda plan: (plan.signal_time, plan.simulation_id))
    if not ordered_plans:
        raise ValueError("batch simulation requires at least one trade plan")
    if len({plan.simulation_id for plan in ordered_plans}) != len(ordered_plans):
        raise ValueError("batch trade plan simulation_id values must be unique")

    multipliers = tuple(cost_multipliers)
    if not multipliers:
        raise ValueError("at least one cost multiplier is required")
    if any(multiplier <= 0 for multiplier in multipliers):
        raise ValueError("cost multipliers must be positive")
    if len(set(multipliers)) != len(multipliers):
        raise ValueError("cost multipliers must be unique")

    scenarios = []
    for multiplier in multipliers:
        costs = SimulationCosts(
            slippage_points=base_costs.slippage_points * multiplier,
            commission_per_lot_per_side=(
                base_costs.commission_per_lot_per_side * multiplier
            ),
            max_quote_gap_seconds=base_costs.max_quote_gap_seconds,
        )
        results = tuple(simulate_trade(dataset, plan, costs) for plan in ordered_plans)
        scenarios.append(summarize_batch_results(results, cost_multiplier=multiplier))

    return BatchSimulationReport(
        batch_id=batch_id,
        source_run_id=dataset.source_run_id,
        scenarios=tuple(scenarios),
    )


def summarize_batch_results(
    results: Iterable[SimulationResult],
    *,
    cost_multiplier: Decimal,
) -> BatchScenarioSummary:
    """Calculate deterministic metrics in signal/result order."""

    rows = tuple(results)
    completed = tuple(row for row in rows if row.status == SimulationStatus.COMPLETED)
    net_values = tuple(row.net_pnl for row in completed if row.net_pnl is not None)
    wins = tuple(value for value in net_values if value > 0)
    losses = tuple(value for value in net_values if value < 0)
    breakeven = tuple(value for value in net_values if value == 0)
    total_net = sum(net_values, Decimal("0"))
    gross_profit = sum(wins, Decimal("0"))
    gross_loss = abs(sum(losses, Decimal("0")))
    mfe_values = tuple(row.mfe_price for row in completed if row.mfe_price is not None)
    mae_values = tuple(row.mae_price for row in completed if row.mae_price is not None)

    return BatchScenarioSummary(
        cost_multiplier=cost_multiplier,
        total_plans=len(rows),
        completed=len(completed),
        censored=sum(row.status == SimulationStatus.CENSORED for row in rows),
        no_fill=sum(row.status == SimulationStatus.NO_FILL for row in rows),
        wins=len(wins),
        losses=len(losses),
        breakeven=len(breakeven),
        target_exits=sum(row.exit_reason == ExitReason.TARGET for row in completed),
        stop_exits=sum(row.exit_reason == ExitReason.STOP for row in completed),
        end_of_data_exits=sum(
            row.exit_reason == ExitReason.END_OF_DATA for row in completed
        ),
        total_net_pnl=total_net,
        expectancy=(total_net / Decimal(len(net_values)) if net_values else None),
        profit_factor=(gross_profit / gross_loss if gross_loss > 0 else None),
        max_drawdown=_max_drawdown(net_values),
        average_mfe_price=_average(mfe_values),
        average_mae_price=_average(mae_values),
        results=rows,
    )


def _max_drawdown(net_values: Iterable[Decimal]) -> Decimal:
    equity = Decimal("0")
    peak = Decimal("0")
    maximum = Decimal("0")
    for value in net_values:
        equity += value
        peak = max(peak, equity)
        maximum = max(maximum, peak - equity)
    return maximum


def _average(values: tuple[Decimal, ...]) -> Decimal | None:
    if not values:
        return None
    return sum(values, Decimal("0")) / Decimal(len(values))
