"""Tests for dynamic-target quality and microstructure coverage auditing."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.dynamic_target_quality_artifacts import (
    write_dynamic_target_quality_artifact,
)
from trading_app.research.dynamic_target_quality import (
    DynamicTargetQualityConfig,
    audit_dynamic_target_quality,
)


class DynamicTargetQualityResearchTests(TestCase):
    def test_detects_too_narrow_probe_and_measures_missing_coverage(self) -> None:
        features = _features(3)
        entries = _entries(features[:2], stopped=True)
        continuations = _continuations(entries)
        quality = {row["feature_checkpoint_time"]: "OK" for row in features}
        report = audit_dynamic_target_quality(
            feature_rows=features,
            entry_rows=entries,
            continuation_rows=continuations,
            microstructure_quality=quality,
            config=DynamicTargetQualityConfig(
                ("probe-1.5", "probe-2"),
                maximum_acceptable_missing_path_rate=0.5,
            ),
        )
        self.assertEqual(
            report["interpretation"]["status"],
            "CURRENT_RISK_PROBES_TOO_NARROW_FOR_240M_PATH",
        )
        self.assertAlmostEqual(
            report["missing_path_bias"]["overall"]["missing_path_fraction"],
            1 / 3,
            places=6,
        )
        self.assertEqual(
            report["microstructure_coverage"]["entry_feature_checkpoints"]["ok_fraction"],
            1.0,
        )

    def test_rejects_hindsight_continuation_action(self) -> None:
        features = _features(2)
        entries = _entries(features[:1], stopped=False)
        continuations = _continuations(entries)
        continuations[0]["target"]["recommended_action"] = "HOLD"
        with self.assertRaisesRegex(ValueError, "hindsight recommended action"):
            audit_dynamic_target_quality(
                feature_rows=features,
                entry_rows=entries,
                continuation_rows=continuations,
                microstructure_quality={
                    row["feature_checkpoint_time"]: "OK" for row in features
                },
                config=DynamicTargetQualityConfig(("probe-1.5", "probe-2")),
            )

    def test_rejects_incomplete_side_probe_grid(self) -> None:
        features = _features(2)
        entries = _entries(features[:1], stopped=False)[:-1]
        with self.assertRaisesRegex(ValueError, "missing a declared"):
            audit_dynamic_target_quality(
                feature_rows=features,
                entry_rows=entries,
                continuation_rows=_continuations(entries),
                microstructure_quality={
                    row["feature_checkpoint_time"]: "OK" for row in features
                },
                config=DynamicTargetQualityConfig(("probe-1.5", "probe-2")),
            )


class DynamicTargetQualityStorageTests(TestCase):
    def test_writes_immutable_diagnostic_with_strict_flags(self) -> None:
        flags = _flags()
        with TemporaryDirectory() as name:
            root = Path(name)
            manifest_path = write_dynamic_target_quality_artifact(
                output_root=root,
                audit_id="quality-01",
                request={"source": "test", **flags},
                report={"source": "test", **flags},
            )
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertFalse(manifest["orders_enabled"])
            self.assertFalse(manifest["risk_variant_selection_performed"])
            with self.assertRaises(FileExistsError):
                write_dynamic_target_quality_artifact(
                    output_root=root,
                    audit_id="quality-01",
                    request={"source": "test", **flags},
                    report={"source": "test", **flags},
                )


def _features(count: int) -> list[dict]:
    start = datetime(2026, 4, 10, 9, tzinfo=UTC)
    return [
        {
            "record_type": "FEATURE_SNAPSHOT",
            "feature_checkpoint_time": (start + timedelta(minutes=5 * index)).isoformat(),
            "quality_state": "OK",
            "features": {
                "session_asia": 0,
                "session_london": 1,
                "session_new_york": 0,
            },
        }
        for index in range(count)
    ]


def _entries(features: list[dict], *, stopped: bool) -> list[dict]:
    rows = []
    for feature in features:
        checkpoint = feature["feature_checkpoint_time"]
        for probe in ("probe-1.5", "probe-2"):
            for side in ("LONG", "SHORT"):
                entry_id = f"{checkpoint}|{side}|{probe}"
                rows.append(
                    {
                        "record_type": "ENTRY_TARGET",
                        "entry_id": entry_id,
                        "entry_time": checkpoint,
                        "feature_checkpoint_time": checkpoint,
                        "side": side,
                        "risk_boundary_probe_id": probe,
                        "fold_roles": {"fold_1": "TRAIN"},
                        "target": {
                            "hard_stop_touched": stopped,
                            "fixed_horizon_close_net_ticks": None if stopped else 2,
                            "probe_order": "ADVERSE_ONLY" if stopped else "FAVORABLE_ONLY",
                            "path_end_minutes": 10 if stopped else 240,
                            "normalized_mfe": 0.5,
                            "normalized_mae": 2.0 if stopped else 0.5,
                        },
                    }
                )
    return rows


def _continuations(entries: list[dict]) -> list[dict]:
    rows = []
    for entry in entries:
        checkpoint = (
            datetime.fromisoformat(entry["entry_time"]) + timedelta(minutes=5)
        ).isoformat()
        rows.append(
            {
                "record_type": "CONTINUATION_TARGET",
                "entry_id": entry["entry_id"],
                "entry_time": entry["entry_time"],
                "checkpoint_time": checkpoint,
                "feature_checkpoint_time": checkpoint,
                "side": entry["side"],
                "risk_boundary_probe_id": entry["risk_boundary_probe_id"],
                "fold_roles": entry["fold_roles"],
                "target": {
                    "path_censor_reason": "HARD_STOP",
                    "immediate_executable_close_net_ticks": 1,
                    "normalized_remaining_favorable": 2,
                    "normalized_remaining_adverse": 1,
                    "recommended_action": None,
                    "best_exit_minute_label": None,
                },
            }
        )
    return rows


def _flags() -> dict[str, bool]:
    return {
        "development_outcomes_opened": True,
        "microstructure_features_opened": True,
        "holdout_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": False,
        "risk_variant_selection_performed": False,
        "target_approved_for_trading": False,
        "pnl_calculated": False,
        "shadow_mode_activated": False,
        "orders_enabled": False,
    }
