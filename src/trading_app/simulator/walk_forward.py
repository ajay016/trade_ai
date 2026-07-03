"""Leakage-safe expanding-window selection over fixed baseline evaluations."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from trading_app.simulator.baselines import BaselineName
from trading_app.simulator.batch import BatchScenarioSummary, summarize_batch_results
from trading_app.simulator.multi_run import (
    MultiRunBaselineEvaluation,
    MultiRunBaselineReport,
    RunBaselineEvaluation,
)


@dataclass(frozen=True, slots=True)
class WalkForwardConfig:
    minimum_training_runs: int
    validation_runs: int
    test_runs: int
    selection_cost_multiplier: Decimal

    def __post_init__(self) -> None:
        if self.minimum_training_runs <= 0:
            raise ValueError("minimum_training_runs must be positive")
        if self.validation_runs <= 0 or self.test_runs <= 0:
            raise ValueError("validation_runs and test_runs must be positive")
        if self.selection_cost_multiplier <= 0:
            raise ValueError("selection_cost_multiplier must be positive")


@dataclass(frozen=True, slots=True)
class WalkForwardFold:
    fold_number: int
    training_run_ids: tuple[str, ...]
    validation_run_ids: tuple[str, ...]
    test_run_ids: tuple[str, ...]
    selected_baseline: BaselineName
    training_summary: BatchScenarioSummary
    validation_summary: BatchScenarioSummary
    test_summary: BatchScenarioSummary


@dataclass(frozen=True, slots=True)
class WalkForwardReport:
    source_research_id: str
    config: WalkForwardConfig
    folds: tuple[WalkForwardFold, ...]


def build_walk_forward_report(
    report: MultiRunBaselineReport,
    config: WalkForwardConfig,
) -> WalkForwardReport:
    """Select on training runs only, then report validation and test unchanged."""

    run_ids = report.source_run_ids
    required = config.minimum_training_runs + config.validation_runs + config.test_runs
    if len(run_ids) < required:
        raise ValueError(
            f"walk-forward requires at least {required} runs; received {len(run_ids)}"
        )
    _validate_evaluation_run_order(report)

    folds = []
    training_end = config.minimum_training_runs
    fold_number = 1
    while training_end + config.validation_runs + config.test_runs <= len(run_ids):
        validation_end = training_end + config.validation_runs
        test_end = validation_end + config.test_runs
        training_ids = run_ids[:training_end]
        validation_ids = run_ids[training_end:validation_end]
        test_ids = run_ids[validation_end:test_end]
        selected, training_summary = _select_baseline(
            report.evaluations,
            training_ids,
            config.selection_cost_multiplier,
        )
        selected_evaluation = _evaluation_for(report.evaluations, selected)
        folds.append(
            WalkForwardFold(
                fold_number=fold_number,
                training_run_ids=training_ids,
                validation_run_ids=validation_ids,
                test_run_ids=test_ids,
                selected_baseline=selected,
                training_summary=training_summary,
                validation_summary=_summarize_runs(
                    selected_evaluation,
                    validation_ids,
                    config.selection_cost_multiplier,
                ),
                test_summary=_summarize_runs(
                    selected_evaluation,
                    test_ids,
                    config.selection_cost_multiplier,
                ),
            )
        )
        training_end += config.test_runs
        fold_number += 1

    return WalkForwardReport(
        source_research_id=report.research_id,
        config=config,
        folds=tuple(folds),
    )


def _select_baseline(
    evaluations: tuple[MultiRunBaselineEvaluation, ...],
    training_run_ids: tuple[str, ...],
    multiplier: Decimal,
) -> tuple[BaselineName, BatchScenarioSummary]:
    selected_evaluation = evaluations[0]
    selected_summary = _summarize_runs(selected_evaluation, training_run_ids, multiplier)
    selected_score = _selection_score(selected_summary)
    for evaluation in evaluations[1:]:
        summary = _summarize_runs(evaluation, training_run_ids, multiplier)
        score = _selection_score(summary)
        if score > selected_score:
            selected_evaluation = evaluation
            selected_summary = summary
            selected_score = score
    return selected_evaluation.baseline, selected_summary


def _selection_score(summary: BatchScenarioSummary) -> Decimal:
    return summary.expectancy if summary.expectancy is not None else Decimal("0")


def _summarize_runs(
    evaluation: MultiRunBaselineEvaluation,
    run_ids: tuple[str, ...],
    multiplier: Decimal,
) -> BatchScenarioSummary:
    selected = set(run_ids)
    results = []
    for run in evaluation.runs:
        if run.source_run_id in selected:
            results.extend(_scenario_for(run, multiplier).results)
    return summarize_batch_results(results, cost_multiplier=multiplier)


def _scenario_for(
    run: RunBaselineEvaluation,
    multiplier: Decimal,
) -> BatchScenarioSummary:
    for scenario in run.scenarios:
        if scenario.cost_multiplier == multiplier:
            return scenario
    raise ValueError(
        f"run {run.source_run_id} has no scenario for cost multiplier {multiplier}"
    )


def _evaluation_for(
    evaluations: tuple[MultiRunBaselineEvaluation, ...],
    baseline: BaselineName,
) -> MultiRunBaselineEvaluation:
    return next(evaluation for evaluation in evaluations if evaluation.baseline == baseline)


def _validate_evaluation_run_order(report: MultiRunBaselineReport) -> None:
    for evaluation in report.evaluations:
        evaluation_ids = tuple(run.source_run_id for run in evaluation.runs)
        if evaluation_ids != report.source_run_ids:
            raise ValueError("baseline evaluations do not share the report's run order")
