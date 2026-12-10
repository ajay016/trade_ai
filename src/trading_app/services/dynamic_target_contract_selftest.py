"""Lock and exercise the synthetic version-two dynamic target contract."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any, Callable

from trading_app.data_storage.dynamic_target_contracts import (
    write_dynamic_target_contract_artifact,
)
from trading_app.research.two_sided_dynamic_targets import (
    DynamicTargetConfig,
    ExecutableQuote,
    Side,
    build_dynamic_target_contract,
)


def run_dynamic_target_contract_selftest(
    *,
    output_root: Path,
    contract_id: str,
) -> Path:
    """Run built-in synthetic paths and persist the immutable label contract."""

    config = DynamicTargetConfig(
        maximum_horizon_minutes=30,
        continuation_interval_minutes=5,
    )
    scenario_specs: list[tuple[str, Side, Callable[[int], float]]] = [
        ("LONG_RISE_THEN_REVERSE", Side.LONG, _rise_then_reverse),
        ("SHORT_FALL_CONTINUES", Side.SHORT, _fall_continues),
        ("LONG_HARD_STOP_THEN_RECOVERY_IGNORED", Side.LONG, _stop_then_recover),
        ("LONG_FLAT_NO_PROBE", Side.LONG, _flat),
    ]
    scenarios: list[dict[str, Any]] = []
    for name, side, path in scenario_specs:
        quotes = _quotes(path, horizon=config.maximum_horizon_minutes)
        labels = build_dynamic_target_contract(
            side,
            quotes,
            pre_entry_volatility_ticks=10.0,
            config=config,
        )
        scenarios.append({"scenario": name, "labels": labels})
    hard_stops = sum(
        bool(value["labels"]["entry_opportunity"]["hard_stop_touched"])
        for value in scenarios
    )
    fixed_negative_after_mfe = sum(
        float(value["labels"]["entry_opportunity"]["mfe_ticks"]) > 0
        and value["labels"]["entry_opportunity"]["fixed_horizon_close_net_ticks"]
        is not None
        and float(
            value["labels"]["entry_opportunity"]["fixed_horizon_close_net_ticks"]
        )
        <= 0
        for value in scenarios
    )
    flags = {
        "synthetic_paths_only": True,
        "real_market_data_opened": False,
        "development_outcomes_opened": False,
        "holdout_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": False,
        "target_selection_performed": False,
        "target_approved_for_trading": False,
        "pnl_calculated": False,
        "orders_enabled": False,
    }
    contract = {
        "schema_version": 2,
        "source": "xauusd_dynamic_target_contract_selftest",
        "contract_id": contract_id,
        "purpose": "SEPARATE_ENTRY_OPPORTUNITY_FROM_POSITION_CONTINUATION",
        "config_is_synthetic_probe_not_trading_threshold": True,
        "synthetic_probe_config": asdict(config),
        "entry_outputs": [
            "MFE_MAE_AND_NORMALIZED_VALUES",
            "TIME_TO_MFE_AND_MAE",
            "FAVORABLE_ADVERSE_PROBE_ORDER",
            "HARD_STOP_CENSOR_STATE",
            "FIXED_HORIZON_CLOSE_DIAGNOSTIC_ONLY",
        ],
        "continuation_outputs": [
            "IMMEDIATE_EXECUTABLE_CLOSE_NET",
            "REMAINING_FAVORABLE_AND_ADVERSE_PATH",
            "REMAINING_TIME_TO_EVENT",
            "HARD_STOP_HEADROOM_AND_CENSOR_STATE",
        ],
        "forbidden_outputs": [
            "BEST_EXIT_MINUTE_ACTION_LABEL",
            "MANDATORY_FIXED_HORIZON_EXIT",
            "MODEL_CHOSEN_HARD_STOP",
            "ORDER_REQUEST",
        ],
        "contract_guards": {
            "long_and_short_targets_are_independent": True,
            "entry_and_continuation_are_separate": True,
            "hard_stop_is_deterministic_and_censors_recovery": True,
            "continuation_action_is_not_preselected": True,
            "fixed_horizon_is_a_probe_not_expiry": True,
        },
        **flags,
    }
    report = {
        "schema_version": 2,
        "source": "xauusd_dynamic_target_contract_selftest",
        "contract_id": contract_id,
        "scenario_count": len(scenarios),
        "hard_stop_scenario_count": hard_stops,
        "fixed_negative_after_positive_mfe_count": fixed_negative_after_mfe,
        "all_scenarios_have_entry_and_continuation": all(
            bool(value["labels"]["entry_opportunity"])
            and bool(value["labels"]["continuation_checkpoints"])
            for value in scenarios
        ),
        "all_recommended_actions_are_unset": all(
            checkpoint["recommended_action"] is None
            for value in scenarios
            for checkpoint in value["labels"]["continuation_checkpoints"]
        ),
        "hard_stop_recovery_ignored": _hard_stop_recovery_ignored(scenarios),
        "interpretation": {
            "status": "SYNTHETIC_DYNAMIC_TARGET_CONTRACT_LOCKED",
            "what_is_proven": "LABEL_CONTRACT_SEPARATES_ENTRY_CONTINUATION_AND_SAFETY_CENSORING",
            "what_is_not_proven": "NO_REAL_DATASET_MODEL_PREDICTABILITY_OR_PROFITABILITY",
            "next_action": "BUILD_VERSION_TWO_DEVELOPMENT_DATASET_FROM_VERIFIED_TICK_PATHS",
        },
        **flags,
    }
    return write_dynamic_target_contract_artifact(
        output_root=output_root,
        contract_id=contract_id,
        contract=contract,
        scenarios=scenarios,
        report=report,
    )


def _quotes(path: Callable[[int], float], *, horizon: int) -> list[ExecutableQuote]:
    return [
        ExecutableQuote(minute=minute, bid=path(minute), ask=path(minute) + 0.02)
        for minute in range(horizon + 1)
    ]


def _rise_then_reverse(minute: int) -> float:
    if minute <= 10:
        return 100.0 + 0.03 * minute
    return 100.30 - 0.0175 * (minute - 10)


def _fall_continues(minute: int) -> float:
    return 100.0 - 0.01 * minute


def _stop_then_recover(minute: int) -> float:
    if minute <= 8:
        return 100.0 - 0.025 * minute
    return 99.80 + 0.04 * (minute - 8)


def _flat(minute: int) -> float:
    del minute
    return 100.0


def _hard_stop_recovery_ignored(scenarios: list[dict[str, Any]]) -> bool:
    scenario = next(
        value
        for value in scenarios
        if value["scenario"] == "LONG_HARD_STOP_THEN_RECOVERY_IGNORED"
    )
    entry = scenario["labels"]["entry_opportunity"]
    checkpoints = scenario["labels"]["continuation_checkpoints"]
    return (
        entry["path_end_reason"] == "HARD_STOP"
        and entry["fixed_horizon_close_net_ticks"] is None
        and max(value["checkpoint_minutes"] for value in checkpoints)
        <= entry["path_end_minutes"]
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--contract-id", required=True)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("data/research_protocols/xauusd/dynamic_targets"),
    )
    args = parser.parse_args(argv)
    try:
        manifest_path = run_dynamic_target_contract_selftest(
            output_root=args.output_root,
            contract_id=args.contract_id,
        )
        report = json.loads(
            (manifest_path.parent / "report.json").read_text(encoding="utf-8")
        )
    except (FileExistsError, KeyError, OSError, TypeError, ValueError) as exc:
        print(f"dynamic target contract self-test failed safely: {exc}", file=sys.stderr)
        return 2
    print(
        f"scenarios={report['scenario_count']} hard_stops={report['hard_stop_scenario_count']} "
        f"fixed_negative_after_mfe={report['fixed_negative_after_positive_mfe_count']}"
    )
    print(
        f"entry_continuation={report['all_scenarios_have_entry_and_continuation']} "
        f"actions_unset={report['all_recommended_actions_are_unset']} "
        f"hard_stop_recovery_ignored={report['hard_stop_recovery_ignored']}"
    )
    print(f"status={report['interpretation']['status']}")
    print("real_data=False training=False target_approved=False pnl=False orders=False")
    print(f"wrote dynamic target contract {manifest_path.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
