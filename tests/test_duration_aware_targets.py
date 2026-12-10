"""Tests for the frozen duration-aware geometry and closure eligibility."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.duration_aware_target_protocols import (
    load_duration_aware_target_protocol,
    write_duration_aware_target_protocol,
)
from trading_app.research.dynamic_target_labels import (
    DevelopmentTargetConfig,
    RiskBoundaryProbe,
    build_dynamic_target_records,
    icmarkets_same_trading_date_eligible,
)
from trading_app.research.dynamic_target_quality import (
    DynamicTargetQualityConfig,
    audit_dynamic_target_quality,
)
from trading_app.research.two_sided_forecast_labels import WalkForwardFold
from tests.test_dynamic_target_development_dataset import _quotes


class DurationAwareLabelTests(TestCase):
    def test_uses_probe_specific_scale_and_horizon(self) -> None:
        checkpoint = datetime(2026, 4, 10, 9, tzinfo=UTC)
        features = {}
        for minute in (0, 5, 10):
            timestamp = (checkpoint + timedelta(minutes=minute)).isoformat()
            features[timestamp] = {
                "checkpoint_time": timestamp,
                "quality_state": "OK",
                "features": {"h1_range_ticks": 10.0, "h4_range_ticks": 40.0},
            }
        config = DevelopmentTargetConfig(
            tick_size=0.01,
            slippage_ticks_per_side=1,
            commission_ticks_per_side=0,
            maximum_horizon_minutes=10,
            continuation_interval_minutes=5,
            risk_boundary_probes=(
                RiskBoundaryProbe("short", 1.0, "h1_range_ticks", 5),
                RiskBoundaryProbe("long", 1.5, "h4_range_ticks", 10),
            ),
        )
        bundle, reason = build_dynamic_target_records(
            features[checkpoint.isoformat()],
            features_by_checkpoint=features,
            quotes=_quotes(checkpoint, [100.0] * 11),
            config=config,
            folds=(
                WalkForwardFold(
                    "fold_1",
                    datetime(2026, 5, 1, tzinfo=UTC),
                    datetime(2026, 5, 1, tzinfo=UTC),
                    datetime(2026, 6, 1, tzinfo=UTC),
                ),
            ),
        )
        self.assertIsNone(reason)
        assert bundle is not None
        short = next(row for row in bundle.entry_rows if row["risk_boundary_probe_id"] == "short")
        long = next(row for row in bundle.entry_rows if row["risk_boundary_probe_id"] == "long")
        self.assertEqual(short["maximum_horizon_minutes"], 5)
        self.assertEqual(short["target"]["hard_stop_distance_ticks"], 10.0)
        self.assertEqual(long["maximum_horizon_minutes"], 10)
        self.assertEqual(long["target"]["hard_stop_distance_ticks"], 60.0)

    def test_known_rollover_crossing_is_rejected_without_prices(self) -> None:
        # During July ICMarkets broker time is UTC+3. A 16:55 UTC checkpoint
        # ends before local midnight; 17:00 UTC ends exactly at midnight.
        self.assertTrue(
            icmarkets_same_trading_date_eligible(
                datetime(2026, 7, 15, 16, 55, tzinfo=UTC), 240
            )
        )
        self.assertFalse(
            icmarkets_same_trading_date_eligible(
                datetime(2026, 7, 15, 17, 0, tzinfo=UTC), 240
            )
        )


class DurationAwareQualityTests(TestCase):
    def test_scheduled_closure_ineligible_feature_is_not_missing_path(self) -> None:
        start = datetime(2026, 4, 10, 9, tzinfo=UTC)
        features = [
            {
                "record_type": "FEATURE_SNAPSHOT",
                "feature_checkpoint_time": (start + timedelta(minutes=5 * index)).isoformat(),
                "quality_state": "OK",
                "entry_eligible": index == 0,
                "features": {"session_london": 1},
            }
            for index in range(2)
        ]
        entries = []
        continuations = []
        for side in ("LONG", "SHORT"):
            entry_id = f"{start.isoformat()}|{side}|probe"
            entries.append(
                {
                    "record_type": "ENTRY_TARGET",
                    "entry_id": entry_id,
                    "entry_time": start.isoformat(),
                    "feature_checkpoint_time": start.isoformat(),
                    "side": side,
                    "risk_boundary_probe_id": "probe",
                    "maximum_horizon_minutes": 60,
                    "fold_roles": {"fold_1": "TRAIN"},
                    "target": {
                        "hard_stop_touched": False,
                        "fixed_horizon_close_net_ticks": 1,
                        "probe_order": "FAVORABLE_ONLY",
                        "path_end_minutes": 60,
                        "normalized_mfe": 1,
                        "normalized_mae": 0.5,
                    },
                }
            )
            continuations.append(
                {
                    "record_type": "CONTINUATION_TARGET",
                    "entry_id": entry_id,
                    "entry_time": start.isoformat(),
                    "checkpoint_time": (start + timedelta(minutes=5)).isoformat(),
                    "feature_checkpoint_time": (start + timedelta(minutes=5)).isoformat(),
                    "side": side,
                    "risk_boundary_probe_id": "probe",
                    "fold_roles": {"fold_1": "TRAIN"},
                    "target": {
                        "path_censor_reason": "MAXIMUM_HORIZON",
                        "immediate_executable_close_net_ticks": 1,
                        "normalized_remaining_favorable": 1,
                        "normalized_remaining_adverse": 1,
                        "recommended_action": None,
                        "best_exit_minute_label": None,
                    },
                }
            )
        report = audit_dynamic_target_quality(
            feature_rows=features,
            entry_rows=entries,
            continuation_rows=continuations,
            microstructure_quality={
                row["feature_checkpoint_time"]: "OK" for row in features
            },
            config=DynamicTargetQualityConfig(("probe",)),
        )
        overall = report["missing_path_bias"]["overall"]
        self.assertEqual(overall["entry_eligible_feature_checkpoints"], 1)
        self.assertEqual(overall["scheduled_closure_ineligible_checkpoints"], 1)
        self.assertEqual(overall["missing_path_fraction"], 0.0)


class DurationAwareProtocolStorageTests(TestCase):
    def test_round_trips_frozen_nontrading_protocol(self) -> None:
        protocol = _protocol()
        with TemporaryDirectory() as name:
            root = Path(name)
            manifest = write_duration_aware_target_protocol(
                output_root=root, protocol=protocol
            )
            loaded = load_duration_aware_target_protocol(manifest.parent)
            self.assertEqual(loaded["protocol_id"], "duration-v3-01")
            self.assertFalse(loaded["orders_enabled"])
            with self.assertRaises(FileExistsError):
                write_duration_aware_target_protocol(
                    output_root=root, protocol=protocol
                )


def _protocol() -> dict:
    flags = {
        "development_outcomes_opened": True,
        "holdout_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": False,
        "risk_variant_selection_performed": False,
        "target_approved_for_trading": False,
        "pnl_calculated": False,
        "shadow_mode_activated": False,
        "orders_enabled": False,
    }
    value = {
        "source": "xauusd_duration_aware_target_protocol",
        "protocol_id": "duration-v3-01",
        "risk_boundary_probes": [
            {"probe_id": "h1_range_60m_x1", "risk_scale_field": "h1_range_ticks", "maximum_horizon_minutes": 60, "risk_scale_multiple": 1.0},
            {"probe_id": "h1_range_60m_x1.5", "risk_scale_field": "h1_range_ticks", "maximum_horizon_minutes": 60, "risk_scale_multiple": 1.5},
            {"probe_id": "h4_range_240m_x1", "risk_scale_field": "h4_range_ticks", "maximum_horizon_minutes": 240, "risk_scale_multiple": 1.0},
            {"probe_id": "h4_range_240m_x1.5", "risk_scale_field": "h4_range_ticks", "maximum_horizon_minutes": 240, "risk_scale_multiple": 1.5},
        ],
        "entry_eligibility": {
            "rule": "ICMARKETS_SAME_BROKER_LOCAL_TRADING_DATE",
            "comparison_horizon_minutes": 240,
        },
        **flags,
    }
    value["protocol_sha256"] = hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return value
