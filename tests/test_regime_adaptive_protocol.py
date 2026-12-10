"""Tests for the frozen regime-adaptive two-sided protocol."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.normal_market_evidence_inventories import (
    write_normal_market_evidence_inventory,
)
from trading_app.data_storage.regime_adaptive_protocols import (
    load_regime_adaptive_protocol,
)
from trading_app.research.regime_adaptive_protocol import (
    build_regime_adaptive_protocol,
    validate_regime_adaptive_protocol,
)
from trading_app.services.lock_regime_adaptive_protocol import (
    lock_regime_adaptive_protocol,
)


class RegimeAdaptiveProtocolTests(TestCase):
    def test_protocol_freezes_rolling_chronology_and_no_trade_support(self) -> None:
        protocol = _protocol()
        folds = protocol["chronology"]["folds"]
        self.assertEqual(folds[0]["fit"][1], folds[1]["fit"][0])
        self.assertEqual(
            protocol["regime_support"]["unsupported_regime_action"],
            "NO_TRADE_OUTSIDE_TRAINING_SUPPORT",
        )
        self.assertEqual(
            protocol["event_context"]["non_normal_action"],
            "NO_TRADE_EVENT_LOCKOUT",
        )
        self.assertEqual(
            protocol["chronology"]["partial_july_role"],
            "EXCLUDED_NOT_USED_FOR_FIT_CALIBRATION_SELECTION_OR_VALIDATION",
        )

    def test_changed_chronology_support_or_safety_fails_even_if_rehashed(self) -> None:
        for key, mutate in (
            ("chronology", lambda p: p["chronology"].update({"method": "RANDOM"})),
            (
                "support",
                lambda p: p["regime_support"].update(
                    {"drift_block_threshold": 1.0}
                ),
            ),
            ("safety", lambda p: p.update({"ml_training_performed": True})),
        ):
            with self.subTest(key=key):
                changed = json.loads(json.dumps(_protocol()))
                mutate(changed)
                changed["protocol_sha256"] = _hash_content_without_hash(changed)
                with self.assertRaises(ValueError):
                    validate_regime_adaptive_protocol(changed)

    def test_builder_rejects_missing_support_feature_or_short_coverage(self) -> None:
        kwargs = _protocol_kwargs()
        kwargs["microstructure_feature_names"] = []
        with self.assertRaisesRegex(ValueError, "both feature families"):
            build_regime_adaptive_protocol(**kwargs)
        kwargs = _protocol_kwargs()
        kwargs["source_last_time"] = "2026-06-20T00:00:00+00:00"
        with self.assertRaisesRegex(ValueError, "does not cover"):
            build_regime_adaptive_protocol(**kwargs)

    def test_lock_service_verifies_inputs_and_writes_immutable_protocol(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            evidence = _evidence(root)
            dataset = _dataset(root)
            manifest = lock_regime_adaptive_protocol(
                evidence_inventory=evidence,
                model_dataset=dataset,
                protocol_id="regime-01",
                output_root=root / "protocols",
            )
            loaded = load_regime_adaptive_protocol(manifest)
            self.assertFalse(loaded["ml_training_performed"])
            self.assertFalse(loaded["orders_enabled"])
            self.assertEqual(
                loaded["required_next_artifact"],
                "REGIME_ADAPTIVE_DATASET_ADAPTER_WITH_EVENT_CONTEXT_AND_SUPPORT_FIELDS",
            )
            with self.assertRaises(FileExistsError):
                lock_regime_adaptive_protocol(
                    evidence_inventory=evidence,
                    model_dataset=dataset,
                    protocol_id="regime-01",
                    output_root=root / "protocols",
                )

    def test_tampered_dataset_and_wrong_recommendation_fail_closed(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            evidence = _evidence(root)
            dataset = _dataset(root)
            (dataset / "entry.jsonl.gz").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                lock_regime_adaptive_protocol(
                    evidence_inventory=evidence,
                    model_dataset=dataset,
                    protocol_id="tampered",
                    output_root=root / "protocols",
                )

        with TemporaryDirectory() as name:
            root = Path(name)
            evidence = _evidence(root, family="SOMETHING_ELSE")
            with self.assertRaisesRegex(ValueError, "another protocol"):
                lock_regime_adaptive_protocol(
                    evidence_inventory=evidence,
                    model_dataset=_dataset(root),
                    protocol_id="wrong-evidence",
                    output_root=root / "protocols",
                )


def _protocol():
    return build_regime_adaptive_protocol(**_protocol_kwargs())


def _protocol_kwargs() -> dict[str, object]:
    return {
        "protocol_id": "regime-protocol",
        "evidence_inventory": "data/evidence",
        "evidence_manifest_sha256": "a" * 64,
        "evidence_report_sha256": "b" * 64,
        "model_dataset": "data/dataset",
        "dataset_manifest_sha256": "c" * 64,
        "dataset_request_sha256": "d" * 64,
        "dataset_quality_report_sha256": "e" * 64,
        "source_contract_manifest_sha256": "f" * 64,
        "source_contract_sha256": "1" * 64,
        "context_feature_names": [
            "session_asia",
            "session_london",
            "session_new_york",
            "h1_range_ticks",
            "h1_efficiency_ratio",
            "h1_avg_spread_points",
        ],
        "microstructure_feature_names": [
            "tick_intensity_per_minute_15m",
            "mid_realized_volatility_15m",
        ],
        "source_row_counts": {
            "feature_snapshots": 1000,
            "entry_examples": 2000,
            "continuation_examples": 3000,
        },
        "source_first_time": "2026-04-06T02:00:00+00:00",
        "source_last_time": "2026-07-02T20:55:00+00:00",
    }


def _evidence(root: Path, *, family: str = "REGIME_ADAPTIVE_TWO_SIDED_FORECAST") -> Path:
    output = root / "evidence"
    flags = {
        "development_outcomes_opened_by_inventory": False,
        "test_opened": False,
        "holdout_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed_by_inventory": False,
        "model_selected_by_inventory": False,
        "pnl_calculated": False,
        "shadow_mode_activated": False,
        "mt5_connected": False,
        "orders_enabled": False,
    }
    manifest = write_normal_market_evidence_inventory(
        output_root=output,
        inventory_id="evidence-01",
        request={
            "input_role": "HASH_VERIFIED_NORMAL_MARKET_DEVELOPMENT_ARTIFACTS_ONLY",
            **flags,
        },
        report={
            "current_trading_model_status": "NO_MODEL_APPROVED_FOR_TRADING",
            "cross_artifact_conclusion": {
                "status": "CURRENT_NORMAL_MARKET_MODEL_BRANCH_REJECTED"
            },
            "next_experiment": {"protocol_family": family},
            **flags,
        },
    )
    return manifest.parent


def _dataset(root: Path) -> Path:
    dataset = root / "dataset"
    dataset.mkdir()
    flags = {
        "holdout_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": False,
        "risk_variant_selection_performed": False,
        "target_approved_for_trading": False,
        "pnl_calculated": False,
        "shadow_mode_activated": False,
        "orders_enabled": False,
    }
    request = {
        "source": "xauusd_dynamic_model_ready_dataset",
        "contract_manifest_sha256": "a" * 64,
        "contract_sha256": "b" * 64,
        **flags,
    }
    quality = {
        "source": "xauusd_dynamic_model_ready_dataset_quality",
        "interpretation": {
            "status": "DYNAMIC_MODEL_DATASET_READY_FOR_BASELINE_PROTOCOL"
        },
        **flags,
    }
    (dataset / "request.json").write_text(json.dumps(request), encoding="utf-8")
    (dataset / "quality_report.json").write_text(
        json.dumps(quality),
        encoding="utf-8",
    )
    table_names = {
        "feature_snapshots": "features.jsonl.gz",
        "entry_examples": "entry.jsonl.gz",
        "continuation_examples": "continuation.jsonl.gz",
    }
    records = {}
    for role, filename in table_names.items():
        path = dataset / filename
        path.write_bytes(role.encode())
        records[role] = {
            "path": filename,
            "sha256": _sha(path),
            "row_count": 1000,
            "first_time": "2026-04-06T02:00:00+00:00",
            "last_time": "2026-07-02T20:55:00+00:00",
        }
    manifest = {
        "source": "xauusd_dynamic_model_ready_dataset",
        "request_sha256": _sha(dataset / "request.json"),
        "quality_report_sha256": _sha(dataset / "quality_report.json"),
        "context_feature_names": _protocol_kwargs()["context_feature_names"],
        "microstructure_feature_names": _protocol_kwargs()[
            "microstructure_feature_names"
        ],
        "files": records,
        **flags,
    }
    (dataset / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return dataset


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _hash_content_without_hash(protocol: dict[str, object]) -> str:
    content = dict(protocol)
    content.pop("protocol_sha256", None)
    return hashlib.sha256(
        json.dumps(content, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
