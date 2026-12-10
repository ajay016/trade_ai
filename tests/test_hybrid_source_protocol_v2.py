from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from trading_app.data_storage.hybrid_source_protocols_v2 import (
    load_hybrid_source_protocol_v2,
    write_hybrid_source_protocol_v2,
)
from trading_app.research.hybrid_source_protocol_v2 import (
    build_hybrid_source_protocol_v2,
    validate_hybrid_source_protocol_v2,
)
from trading_app.services.lock_hybrid_source_protocol_v2 import (
    lock_hybrid_source_protocol_v2,
)

NOW = datetime(2026, 8, 7, 12, 0, tzinfo=UTC)


class HybridSourceProtocolV2Tests(TestCase):
    def test_builds_v2_without_relaxing_dtw_freshness(self) -> None:
        protocol = _build()
        required = {
            (row["provider"], row["series_or_symbol"])
            for row in protocol["sources"]["required"]
        }

        self.assertEqual(
            required,
            {
                ("ICMARKETS_MT5", "XAGUSD"),
                ("ICMARKETS_MT5", "US500"),
                ("FRED_ALFRED", "DGS10"),
            },
        )
        self.assertEqual(protocol["dtwexbgs_contract"]["maximum_eligible_age_days"], 8)
        self.assertEqual(
            protocol["dtwexbgs_contract"]["when_older_than_limit"],
            "SET_VALUE_MISSING_AND_STALE_FLAG_TRUE",
        )
        self.assertFalse(
            protocol["v1_result_preserved"]["freshness_threshold_relaxed"]
        )
        self.assertFalse(protocol["ml_training_performed"])

    def test_rejects_changed_protocol_and_evidence_without_dgs10_pass(self) -> None:
        protocol = _build()
        protocol["dtwexbgs_contract"]["maximum_eligible_age_days"] = 11
        with self.assertRaisesRegex(ValueError, "content hash mismatch"):
            validate_hybrid_source_protocol_v2(protocol)
        fred = _fred()
        fred["result"]["per_series"]["DGS10"]["fresh_coverage_fraction"] = 0.9
        with self.assertRaisesRegex(ValueError, "DGS10 must pass"):
            build_hybrid_source_protocol_v2(
                protocol_id="hybrid-v2-bad",
                created_at=NOW,
                v1_protocol=_v1(),
                mt5_quality=_mt5(),
                fred_asof_audit=fred,
                evidence_hashes=_hashes(),
            )

    def test_service_binds_artifacts_and_storage_detects_tampering(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            v1 = root / "v1"
            mt5 = root / "mt5"
            fred = root / "fred"
            for path in (v1, mt5, fred):
                path.mkdir()
                (path / "manifest.json").write_text("{}\n", encoding="utf-8")
            with (
                patch(
                    "trading_app.services.lock_hybrid_source_protocol_v2."
                    "load_hybrid_context_protocol",
                    return_value=_v1(),
                ),
                patch(
                    "trading_app.services.lock_hybrid_source_protocol_v2."
                    "load_hybrid_quality_artifact",
                    return_value=_mt5(),
                ),
                patch(
                    "trading_app.services.lock_hybrid_source_protocol_v2."
                    "load_hybrid_fred_asof_audit",
                    return_value=_fred(),
                ),
            ):
                manifest = lock_hybrid_source_protocol_v2(
                    protocol_id="hybrid-v2-service",
                    v1_protocol_path=v1,
                    mt5_quality_path=mt5,
                    fred_audit_path=fred,
                    output_root=root / "output",
                    clock=lambda: NOW,
                )
            loaded = load_hybrid_source_protocol_v2(manifest)
            (manifest.parent / "protocol.json").write_text("{}\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "file hash mismatch"):
                load_hybrid_source_protocol_v2(manifest)

        self.assertEqual(
            loaded["status"], "LOCKED_V2_SOURCE_QUALITY_PASSED_FEATURE_BUILD_ONLY"
        )
        self.assertFalse(loaded["orders_enabled"])


def _build():
    return build_hybrid_source_protocol_v2(
        protocol_id="hybrid-v2-01",
        created_at=NOW,
        v1_protocol=_v1(),
        mt5_quality=_mt5(),
        fred_asof_audit=_fred(),
        evidence_hashes=_hashes(),
    )


def _v1():
    return {
        "protocol_id": "hybrid-v1-01",
        "protocol_sha256": "1" * 64,
        "status": "LOCKED_HYBRID_COLLECTION_ONLY_QUALITY_AUDIT_REQUIRED",
        "chronology": {
            "development_start": "2024-09-10T00:00:00+00:00",
            "development_end_exclusive": "2026-06-30T00:00:00+00:00",
        },
    }


def _mt5():
    return {
        "status": "MT5_QUALITY_GATE_PASSED_FRED_ASOF_AUDIT_REQUIRED",
        "required_common_trading_day_count": 562,
    }


def _fred():
    return {
        "audit_id": "fred-v1-01",
        "status": "FRED_ASOF_QUALITY_GATE_FAILED_STOP_BEFORE_FEATURE_JOIN",
        "result": {
            "checkpoint_count": 562,
            "all_required_strict_coverage_fraction": 1.0,
            "per_series": {
                "DGS10": {
                    "strict_coverage_fraction": 1.0,
                    "fresh_coverage_fraction": 1.0,
                },
                "DTWEXBGS": {
                    "strict_coverage_fraction": 1.0,
                    "fresh_coverage_fraction": 0.6476868327402135,
                    "selected_unique_observation_date_count": 94,
                },
            },
        },
    }


def _hashes():
    return {
        "v1_protocol_manifest_sha256": "a" * 64,
        "mt5_quality_manifest_sha256": "b" * 64,
        "fred_v1_audit_manifest_sha256": "c" * 64,
    }
