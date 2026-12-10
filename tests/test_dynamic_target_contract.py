"""Tests for the synthetic version-two entry and continuation target contract."""

from __future__ import annotations

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Callable
from unittest import TestCase

from trading_app.research.two_sided_dynamic_targets import (
    DynamicTargetConfig,
    ExecutableQuote,
    Side,
    build_dynamic_target_contract,
)
from trading_app.services.dynamic_target_contract_selftest import (
    run_dynamic_target_contract_selftest,
)


class DynamicTargetLabelTests(TestCase):
    def setUp(self) -> None:
        self.config = DynamicTargetConfig(
            maximum_horizon_minutes=30,
            continuation_interval_minutes=5,
        )

    def test_long_entry_keeps_favorable_path_separate_from_negative_fixed_close(self) -> None:
        labels = build_dynamic_target_contract(
            Side.LONG,
            _quotes(_rise_then_reverse),
            pre_entry_volatility_ticks=10.0,
            config=self.config,
        )
        entry = labels["entry_opportunity"]
        self.assertGreater(entry["mfe_ticks"], 0)
        self.assertLess(entry["fixed_horizon_close_net_ticks"], 0)
        self.assertFalse(entry["fixed_horizon_forces_exit"])
        self.assertTrue(
            all(
                value["recommended_action"] is None
                for value in labels["continuation_checkpoints"]
            )
        )
        self.assertFalse(labels["contract_guards"]["best_exit_action_label_present"])

    def test_short_target_is_independent_and_detects_favorable_fall(self) -> None:
        labels = build_dynamic_target_contract(
            Side.SHORT,
            _quotes(lambda minute: 100.0 - 0.01 * minute),
            pre_entry_volatility_ticks=10.0,
            config=self.config,
        )
        entry = labels["entry_opportunity"]
        self.assertGreater(entry["mfe_ticks"], 0)
        self.assertEqual(entry["probe_order"], "FAVORABLE_ONLY")
        self.assertEqual(entry["path_end_reason"], "MAXIMUM_HORIZON")

    def test_hard_stop_censors_later_recovery_and_future_changes(self) -> None:
        first = build_dynamic_target_contract(
            Side.LONG,
            _quotes(_stop_then_recover),
            pre_entry_volatility_ticks=10.0,
            config=self.config,
        )
        second = build_dynamic_target_contract(
            Side.LONG,
            _quotes(_stop_then_crash_after_same_stop),
            pre_entry_volatility_ticks=10.0,
            config=self.config,
        )
        self.assertEqual(first, second)
        entry = first["entry_opportunity"]
        self.assertTrue(entry["hard_stop_touched"])
        self.assertIsNone(entry["fixed_horizon_close_net_ticks"])
        self.assertLess(entry["path_end_minutes"], 30)

    def test_missing_minute_and_crossed_quote_fail_closed(self) -> None:
        with self.assertRaisesRegex(ValueError, "every horizon minute"):
            build_dynamic_target_contract(
                Side.LONG,
                _quotes(_rise_then_reverse)[:-1],
                pre_entry_volatility_ticks=10.0,
                config=self.config,
            )
        with self.assertRaisesRegex(ValueError, "crossed"):
            ExecutableQuote(minute=0, bid=100.02, ask=100.01)


class DynamicTargetContractServiceTests(TestCase):
    def test_writes_immutable_synthetic_nontrading_contract(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            manifest_path = run_dynamic_target_contract_selftest(
                output_root=root,
                contract_id="dynamic-target-v2-01",
            )
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            report = json.loads(
                (manifest_path.parent / "report.json").read_text(encoding="utf-8")
            )
            self.assertEqual(report["scenario_count"], 4)
            self.assertTrue(report["all_scenarios_have_entry_and_continuation"])
            self.assertTrue(report["all_recommended_actions_are_unset"])
            self.assertTrue(report["hard_stop_recovery_ignored"])
            self.assertTrue(manifest["synthetic_paths_only"])
            self.assertFalse(manifest["real_market_data_opened"])
            self.assertFalse(manifest["ml_training_performed"])
            self.assertFalse(manifest["target_approved_for_trading"])
            self.assertFalse(manifest["orders_enabled"])
            with self.assertRaises(FileExistsError):
                run_dynamic_target_contract_selftest(
                    output_root=root,
                    contract_id="dynamic-target-v2-01",
                )


def _quotes(path: Callable[[int], float]) -> list[ExecutableQuote]:
    return [
        ExecutableQuote(
            minute=minute,
            bid=path(minute),
            ask=path(minute) + 0.02,
        )
        for minute in range(31)
    ]


def _rise_then_reverse(minute: int) -> float:
    if minute <= 10:
        return 100.0 + 0.03 * minute
    return 100.30 - 0.0175 * (minute - 10)


def _stop_prefix(minute: int) -> float:
    return 100.0 - 0.025 * minute


def _stop_then_recover(minute: int) -> float:
    if minute <= 8:
        return _stop_prefix(minute)
    return 99.80 + 0.04 * (minute - 8)


def _stop_then_crash_after_same_stop(minute: int) -> float:
    if minute <= 8:
        return _stop_prefix(minute)
    return 99.80 - 0.04 * (minute - 8)
