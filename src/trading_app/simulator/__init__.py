"""Offline event-driven simulation; this package has no broker connection."""

from trading_app.simulator.batch import (
    BatchScenarioSummary,
    BatchSimulationReport,
    simulate_batch,
    summarize_batch_results,
)
from trading_app.simulator.baselines import (
    BaselineConfig,
    BaselineName,
    generate_baseline_plans,
)
from trading_app.simulator.engine import simulate_trade
from trading_app.simulator.loader import ReplayDataset, load_replay_dataset
from trading_app.simulator.models import (
    ExitReason,
    SimulationCosts,
    SimulationResult,
    SimulationStatus,
    TradePlan,
    TradeSide,
)
from trading_app.simulator.multi_run import (
    MultiRunBaselineEvaluation,
    MultiRunBaselineReport,
    RunBaselineEvaluation,
    discover_replay_datasets,
    evaluate_multi_run_baselines,
)
from trading_app.simulator.plans import load_trade_plans
from trading_app.simulator.walk_forward import (
    WalkForwardConfig,
    WalkForwardFold,
    WalkForwardReport,
    build_walk_forward_report,
)

__all__ = [
    "BatchScenarioSummary",
    "BatchSimulationReport",
    "BaselineConfig",
    "BaselineName",
    "MultiRunBaselineEvaluation",
    "MultiRunBaselineReport",
    "ExitReason",
    "ReplayDataset",
    "RunBaselineEvaluation",
    "SimulationCosts",
    "SimulationResult",
    "SimulationStatus",
    "TradePlan",
    "TradeSide",
    "WalkForwardConfig",
    "WalkForwardFold",
    "WalkForwardReport",
    "load_replay_dataset",
    "load_trade_plans",
    "generate_baseline_plans",
    "discover_replay_datasets",
    "evaluate_multi_run_baselines",
    "simulate_batch",
    "simulate_trade",
    "summarize_batch_results",
    "build_walk_forward_report",
]
