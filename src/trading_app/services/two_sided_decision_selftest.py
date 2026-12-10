"""Run fake LONG/SHORT utility forecasts through the deterministic arbiter."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path

from trading_app.data_storage.two_sided_decisions import (
    write_two_sided_decision_selftest,
)
from trading_app.research.two_sided_decision import (
    ArbitrationConfig,
    SideForecast,
    arbitrate_two_sided,
)


def run_two_sided_selftest(*, output_root: Path, run_id: str) -> Path:
    config = ArbitrationConfig(
        minimum_net_utility_ticks=Decimal("2"),
        minimum_probability_positive_after_cost=Decimal("0.55"),
        minimum_direction_margin_ticks=Decimal("3"),
        minimum_evidence_rows=50,
    )
    rows = []
    for scenario_id, long, short in _scenarios():
        decision = arbitrate_two_sided(long, short, config=config)
        rows.append({"scenario_id": scenario_id, **decision.json()})
    action_counts = Counter(str(value["action"]) for value in rows)
    code_counts = Counter(str(value["decision_code"]) for value in rows)
    flags = {
        "development_outcomes_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": False,
        "real_shadow_activated": False,
        "pnl_calculated": False,
        "orders_enabled": False,
    }
    request = {
        "schema_version": 1,
        "source": "xauusd_synthetic_two_sided_decision_selftest",
        "input_role": "SYNTHETIC_SIDE_FORECASTS_ONLY",
        "synthetic_configuration": {
            "minimum_net_utility_ticks": str(config.minimum_net_utility_ticks),
            "minimum_probability_positive_after_cost": str(
                config.minimum_probability_positive_after_cost
            ),
            "minimum_direction_margin_ticks": str(
                config.minimum_direction_margin_ticks
            ),
            "minimum_evidence_rows": config.minimum_evidence_rows,
        },
        "thresholds_are_research_defaults": False,
        "thresholds_are_synthetic_examples_only": True,
        **flags,
    }
    report = {
        "schema_version": 1,
        "run_id": run_id,
        "scenario_count": len(rows),
        "action_counts": dict(sorted(action_counts.items())),
        "decision_code_counts": dict(sorted(code_counts.items())),
        "independent_long_short_scoring": True,
        "timeframe_alignment_mandatory": False,
        "real_model_forecasts_used": False,
        **flags,
    }
    return write_two_sided_decision_selftest(
        output_root=output_root,
        run_id=run_id,
        request=request,
        report=report,
        decisions=rows,
    )


def _scenarios():
    return [
        ("clear_long", _forecast("LONG", 14, 4, 2, ".70"), _forecast("SHORT", 1, 4, 2, ".30")),
        ("clear_short", _forecast("LONG", 0, 4, 2, ".25"), _forecast("SHORT", 15, 4, 2, ".72")),
        ("cost_blocks_both", _forecast("LONG", 4, 3, 2, ".52"), _forecast("SHORT", 3, 3, 2, ".49")),
        ("conflicting_positive_sides", _forecast("LONG", 14, 4, 2, ".68"), _forecast("SHORT", 13, 4, 2, ".66")),
        ("quality_blocks_trade", _forecast("LONG", 16, 4, 2, ".75", quality="DEGRADED"), _forecast("SHORT", 0, 4, 2, ".25")),
        ("no_directional_edge", _forecast("LONG", -2, 3, 1, ".20"), _forecast("SHORT", -1, 3, 1, ".22")),
        ("insufficient_evidence", _forecast("LONG", 18, 4, 2, ".80", evidence=12), _forecast("SHORT", 0, 4, 2, ".25")),
    ]


def _forecast(
    side: str,
    gross: int,
    cost: int,
    uncertainty: int,
    probability: str,
    *,
    evidence: int = 100,
    quality: str = "OK",
) -> SideForecast:
    return SideForecast(
        side=side,
        expected_gross_ticks=Decimal(gross),
        estimated_round_trip_cost_ticks=Decimal(cost),
        uncertainty_penalty_ticks=Decimal(uncertainty),
        probability_positive_after_cost=Decimal(probability),
        evidence_rows=evidence,
        quality_state=quality,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    parser.add_argument(
        "--output-root", type=Path,
        default=Path("data/simulations/xauusd/two_sided_decision_selftests"),
    )
    args = parser.parse_args(argv)
    try:
        manifest = run_two_sided_selftest(
            output_root=args.output_root, run_id=args.run_id
        )
        report = json.loads((manifest.parent / "report.json").read_text(encoding="utf-8"))
    except (FileExistsError, KeyError, OSError, TypeError, ValueError, json.JSONDecodeError) as exc:
        print(f"two-sided decision self-test failed safely: {exc}", file=sys.stderr)
        return 2
    print(
        f"synthetic_scenarios={report['scenario_count']} "
        f"actions={report['action_counts']} codes={report['decision_code_counts']}"
    )
    print(
        "independent_sides=True mandatory_timeframe_alignment=False "
        "real_forecasts=False training=False outcomes=False orders=False"
    )
    print(f"wrote synthetic two-sided decision self-test {manifest.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
