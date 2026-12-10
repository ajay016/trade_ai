"""Tests for the historical scheduled-event reconstruction protocol gate."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.historical_event_schedule_protocols import (
    load_historical_event_schedule_protocol,
    write_historical_event_schedule_protocol,
)
from trading_app.data_storage.regime_adaptive_datasets import (
    write_regime_adaptive_dataset,
)
from trading_app.data_storage.regime_adaptive_protocols import (
    write_regime_adaptive_protocol,
)
from trading_app.research.historical_event_schedule_protocol import (
    build_historical_event_schedule_protocol,
    validate_historical_event_schedule_protocol,
)
from trading_app.research.regime_adaptive_protocol import (
    build_regime_adaptive_protocol,
)
from trading_app.services.lock_historical_event_schedule_protocol import (
    lock_historical_event_schedule_protocol,
)

FLAGS = {
    "development_outcomes_opened": False,
    "test_opened": False,
    "holdout_opened": False,
    "prospective_outcomes_opened": False,
    "ml_training_performed": False,
    "model_selected": False,
    "pnl_calculated": False,
    "shadow_mode_activated": False,
    "mt5_connected": False,
    "orders_enabled": False,
}


class HistoricalEventScheduleProtocolTests(TestCase):
    def test_protocol_separates_strict_evidence_from_diagnostic_mask(self) -> None:
        protocol = _historical_protocol()
        self.assertTrue(
            protocol["research_modes"]["STRICT_ASOF"]["may_authorize_model_rows"]
        )
        self.assertFalse(
            protocol["research_modes"]["RETROSPECTIVE_SAFETY_MASK"][
                "may_authorize_model_rows"
            ]
        )
        self.assertEqual(
            protocol["coverage_rules"]["unknown_action"],
            "NO_TRADE_EVENT_CONTEXT_UNKNOWN",
        )
        self.assertIn(
            "monetary20240809a.htm",
            protocol["source_evidence_rules"]["FEDERAL_RESERVE_OFFICIAL"][
                "schedule_announcement_url"
            ],
        )

    def test_frozen_rules_cannot_be_weakened_by_rehashing(self) -> None:
        changed = json.loads(json.dumps(_historical_protocol()))
        changed["coverage_rules"]["unknown_action"] = "ALLOW_TRADE"
        changed["protocol_sha256"] = _content_hash(changed)
        with self.assertRaisesRegex(ValueError, "changed frozen coverage_rules"):
            validate_historical_event_schedule_protocol(changed)

    def test_builder_requires_the_reviewed_all_unknown_adapter_state(self) -> None:
        kwargs = _historical_kwargs()
        kwargs["event_context_unknown_annotations"] = 99
        with self.assertRaisesRegex(ValueError, "all-unknown adapter"):
            build_historical_event_schedule_protocol(**kwargs)

    def test_storage_is_immutable_and_hash_verified(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            manifest = write_historical_event_schedule_protocol(
                output_root=root,
                protocol=_historical_protocol(),
            )
            loaded = load_historical_event_schedule_protocol(manifest)
            self.assertFalse(loaded["ml_training_performed"])
            with self.assertRaises(FileExistsError):
                write_historical_event_schedule_protocol(
                    output_root=root,
                    protocol=_historical_protocol(),
                )
            (manifest.parent / "protocol.json").write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                load_historical_event_schedule_protocol(manifest)

    def test_service_binds_blocked_adapter_and_writes_protocol(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            regime = _write_regime_protocol(root)
            adapter = _write_blocked_adapter(root, regime)
            manifest = lock_historical_event_schedule_protocol(
                regime_protocol_path=regime,
                blocked_adapter_path=adapter,
                protocol_id="historical-01",
                reviewed_at=datetime(2026, 8, 1, tzinfo=UTC),
                output_root=root / "historical",
            )
            loaded = load_historical_event_schedule_protocol(manifest)
            self.assertEqual(
                loaded["blocked_counts"]["event_context_unknown_annotations"],
                100,
            )
            self.assertEqual(
                loaded["required_next_artifact"],
                "HISTORICAL_EVENT_SCHEDULE_EVIDENCE_COLLECTOR_AND_COVERAGE_AUDIT",
            )


def _historical_protocol() -> dict[str, object]:
    return build_historical_event_schedule_protocol(**_historical_kwargs())


def _historical_kwargs() -> dict[str, object]:
    return {
        "protocol_id": "historical-protocol",
        "reviewed_on": "2026-08-01T00:00:00+00:00",
        "regime_protocol": "data/regime",
        "regime_protocol_manifest_sha256": "a" * 64,
        "regime_protocol_sha256": "b" * 64,
        "blocked_adapter": "data/adapter",
        "blocked_adapter_manifest_sha256": "c" * 64,
        "blocked_adapter_quality_sha256": "d" * 64,
        "source_first_time": "2026-04-06T02:00:00+00:00",
        "source_last_time": "2026-07-02T20:55:00+00:00",
        "usable_chronology_annotations": 100,
        "event_context_unknown_annotations": 100,
    }


def _write_regime_protocol(root: Path) -> Path:
    protocol = build_regime_adaptive_protocol(
        protocol_id="regime-01",
        evidence_inventory="data/evidence",
        evidence_manifest_sha256="a" * 64,
        evidence_report_sha256="b" * 64,
        model_dataset="data/dataset",
        dataset_manifest_sha256="c" * 64,
        dataset_request_sha256="d" * 64,
        dataset_quality_report_sha256="e" * 64,
        source_contract_manifest_sha256="f" * 64,
        source_contract_sha256="1" * 64,
        context_feature_names=[
            "session_asia",
            "session_london",
            "session_new_york",
            "h1_range_ticks",
            "h1_efficiency_ratio",
            "h1_avg_spread_points",
        ],
        microstructure_feature_names=[
            "tick_intensity_per_minute_15m",
            "mid_realized_volatility_15m",
        ],
        source_row_counts={
            "feature_snapshots": 10,
            "entry_examples": 20,
            "continuation_examples": 30,
        },
        source_first_time="2026-04-06T02:00:00+00:00",
        source_last_time="2026-07-02T20:55:00+00:00",
    )
    manifest = write_regime_adaptive_protocol(
        output_root=root / "regime",
        protocol=protocol,
    )
    return manifest.parent


def _write_blocked_adapter(root: Path, regime_root: Path) -> Path:
    regime = json.loads((regime_root / "protocol.json").read_text(encoding="utf-8"))
    manifest = write_regime_adaptive_dataset(
        output_root=root / "adapter",
        dataset_id="adapter-01",
        request={
            "protocol_sha256": regime["protocol_sha256"],
            **FLAGS,
        },
        annotations=[
            {
                "record_type": "REGIME_ADAPTIVE_CHECKPOINT_ANNOTATION",
                "feature_checkpoint_time": "2026-04-06T02:00:00+00:00",
            }
        ],
        support_reference={"fit_only": True},
        quality_report={
            "usable_chronology_annotations": 100,
            "event_context_unknown_annotations": 100,
            "interpretation": {
                "status": "BLOCKED_EVENT_CONTEXT_UNKNOWN_FOR_ALL_DEVELOPMENT_ROWS"
            },
            **FLAGS,
        },
    )
    return manifest.parent


def _content_hash(protocol: dict[str, object]) -> str:
    content = dict(protocol)
    content.pop("protocol_sha256", None)
    return hashlib.sha256(
        json.dumps(content, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
