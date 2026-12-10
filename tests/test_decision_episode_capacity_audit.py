"""Tests for timestamp-only decision-episode source-capacity auditing."""

from __future__ import annotations

import gzip
import hashlib
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.decision_episode_capacity_artifacts import (
    load_decision_episode_capacity_artifact,
    write_decision_episode_capacity_artifact,
)
from trading_app.data_storage.decision_episode_contracts import (
    write_decision_episode_contract,
)
from trading_app.research.decision_episode_contract import (
    build_decision_episode_contract,
)
from trading_app.research.decision_episode_capacity import (
    analyze_timestamp_capacity,
    extract_bar_start_time,
)
from trading_app.services.decision_episode_capacity_audit import (
    run_decision_episode_capacity_audit,
)


class DecisionEpisodeCapacityTests(TestCase):
    def test_extracts_timestamp_without_decoding_price_fields(self) -> None:
        line = (
            '{"open":"SHOULD_NOT_BE_PARSED","start_time":'
            '"2026-06-01T10:00:00+00:00","close":"ALSO_NOT_PARSED"}'
        )
        self.assertEqual(
            extract_bar_start_time(line),
            datetime(2026, 6, 1, 10, 0, tzinfo=UTC),
        )

    def test_counts_m5_hourly_horizons_and_tick_overlap(self) -> None:
        start = datetime(2026, 6, 1, 0, 0, tzinfo=UTC)
        timestamps = [start + timedelta(minutes=value) for value in range(600)]
        # Insert a closure-like break; short horizons before it survive while
        # longer paths crossing it are counted as censored.
        timestamps += [start + timedelta(minutes=value) for value in range(660, 1260)]
        report = analyze_timestamp_capacity(
            timestamps=timestamps,
            tick_intervals=[(start, start + timedelta(minutes=600))],
            cutoff=start + timedelta(days=2),
        )

        self.assertGreater(report["eligible_m5_checkpoint_count"], 0)
        self.assertGreater(report["hourly_episode_seed_count"], 0)
        self.assertGreater(report["tick_covered_m5_checkpoint_count"], 0)
        self.assertGreater(
            report["horizon_capacity"]["2"]["completion_pct"],
            report["horizon_capacity"]["240"]["completion_pct"],
        )
        self.assertFalse(report["all_capacity_gates_passed"])

    def test_rejects_missing_or_non_aligned_timestamp(self) -> None:
        with self.assertRaisesRegex(ValueError, "missing start_time"):
            extract_bar_start_time('{"close":"1"}')
        with self.assertRaisesRegex(ValueError, "minute-aligned"):
            extract_bar_start_time('{"start_time":"2026-01-01T00:00:01+00:00"}')


class DecisionEpisodeCapacityStorageTests(TestCase):
    def test_writes_immutable_hash_verified_nontraining_report(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            flags = _flags()
            request = {
                "schema_version": 1,
                "source": "xauusd_decision_episode_capacity_audit",
                "audit_id": "capacity-01",
                **flags,
            }
            report = {
                "schema_version": 1,
                "source": "xauusd_decision_episode_capacity_audit",
                "audit_id": "capacity-01",
                "status": "CAPACITY_PASSED_SOURCE_READY_FOR_DEVELOPMENT_BUILD_PROTOCOL",
                **flags,
            }
            manifest_path = write_decision_episode_capacity_artifact(
                output_root=root,
                audit_id="capacity-01",
                request=request,
                report=report,
            )
            manifest, loaded_request, loaded_report = (
                load_decision_episode_capacity_artifact(manifest_path)
            )

            self.assertFalse(manifest["source_price_values_parsed"])
            self.assertFalse(loaded_request["tick_payload_records_opened"])
            self.assertFalse(loaded_report["target_values_opened"])
            with self.assertRaises(FileExistsError):
                write_decision_episode_capacity_artifact(
                    output_root=root,
                    audit_id="capacity-01",
                    request=request,
                    report=report,
                )
            (manifest_path.parent / "report.json").write_text(
                "{}\n", encoding="utf-8"
            )
            with self.assertRaisesRegex(ValueError, "report.json hash mismatch"):
                load_decision_episode_capacity_artifact(manifest_path)


class DecisionEpisodeCapacityServiceTests(TestCase):
    def test_runs_on_timestamp_only_m1_and_tick_metadata(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            contract_path = _write_contract(root)
            m1 = _write_m1_source(root)
            ticks = _write_tick_source(root)
            manifest_path = run_decision_episode_capacity_audit(
                contract_path=contract_path,
                m1_dataset=m1,
                tick_dataset=ticks,
                audit_id="capacity-service-01",
                output_root=root / "audits",
            )
            manifest, _, report = load_decision_episode_capacity_artifact(
                manifest_path
            )

            self.assertEqual(
                report["status"],
                "CAPACITY_FAILED_REVISE_CONTRACT_OR_SOURCE_BEFORE_LABELS",
            )
            self.assertEqual(report["m1_source"]["verified_timestamp_count"], 300)
            self.assertFalse(report["m1_source"]["price_values_parsed"])
            self.assertFalse(report["tick_source"]["payload_records_opened"])
            self.assertFalse(manifest["target_values_opened"])
            self.assertFalse(manifest["ml_training_performed"])


def _flags() -> dict[str, bool]:
    return {
        "source_manifest_metadata_opened": True,
        "source_timestamp_records_opened": True,
        "source_price_values_parsed": False,
        "tick_payload_records_opened": False,
        "target_values_opened": False,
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


def _write_contract(root: Path) -> Path:
    contract = build_decision_episode_contract(
        contract_id="capacity-source-contract-01",
        created_at=datetime(2026, 8, 10, 12, 0, tzinfo=UTC),
        reset_protocol="reset",
        reset_manifest_sha256="a" * 64,
        reset_protocol_file_sha256="b" * 64,
        reset_protocol_sha256="c" * 64,
    )
    return write_decision_episode_contract(
        output_root=root / "contracts",
        contract=contract,
    )


def _write_m1_source(root: Path) -> Path:
    dataset = root / "m1"
    chunk = dataset / "chunks" / "chunk-01"
    chunk.mkdir(parents=True)
    request = {
        "source": "mt5_bar_history",
        "broker_name": "ICMarkets",
        "broker_server": "ICMarkets-Demo",
        "account_type": "demo",
        "broker_pricing_type": "STANDARD",
        "canonical_symbol": "XAUUSD",
        "broker_symbol": "XAUUSD",
        "timeframe": "M1",
        "history_time_offset_mode": "ICMARKETS_US_DST",
    }
    (dataset / "request.json").write_text(json.dumps(request) + "\n", encoding="utf-8")
    start = datetime(2026, 6, 1, 0, 0, tzinfo=UTC)
    bars = chunk / "bars_m1.jsonl"
    with bars.open("w", encoding="utf-8") as handle:
        for minute in range(300):
            handle.write(
                json.dumps(
                    {
                        "start_time": (start + timedelta(minutes=minute)).isoformat(),
                        "open": "PRICE_FIELD_MUST_NOT_BE_PARSED",
                    },
                    separators=(",", ":"),
                )
                + "\n"
            )
    manifest = {
        "source": "mt5_bar_history",
        "broker_name": "ICMarkets",
        "account_type": "demo",
        "canonical_symbol": "XAUUSD",
        "broker_symbol": "XAUUSD",
        "timeframe": "M1",
        "history_time_offset_mode": "ICMARKETS_US_DST",
        "quality": {
            "quality_state": "OK",
            "bar_count": 300,
            "duplicate_start_count": 0,
            "out_of_order_count": 0,
            "outside_requested_range_count": 0,
        },
        "files": {"bars": bars.name, "bars_sha256": _sha256(bars)},
    }
    (chunk / "manifest.json").write_text(json.dumps(manifest) + "\n", encoding="utf-8")
    return dataset


def _write_tick_source(root: Path) -> Path:
    dataset = root / "ticks"
    chunk = dataset / "chunks" / "2026-06-01"
    chunk.mkdir(parents=True)
    request = {
        "source": "mt5_compressed_tick_history",
        "broker_name": "ICMarkets",
        "broker_server": "ICMarkets-Demo",
        "broker_symbol": "XAUUSD",
        "account_type": "demo",
        "broker_pricing_type": "STANDARD",
        "tick_time_rule": "BROKER_SEASONAL_OFFSET",
        "orders_enabled": False,
    }
    request["content_sha256"] = _content_hash(request)
    (dataset / "request.json").write_text(json.dumps(request) + "\n", encoding="utf-8")
    payload = chunk / "ticks.jsonl.gz"
    with gzip.open(payload, "wt", encoding="utf-8") as handle:
        handle.write("tick payload deliberately never decoded by capacity audit\n")
    manifest = {
        "schema_version": 1,
        "source": "mt5_compressed_tick_history_chunk",
        "chunk_id": "2026-06-01",
        "requested_start": "2026-06-01T00:00:00+00:00",
        "requested_end": "2026-06-02T00:00:00+00:00",
        "quality": {
            "tick_count": 1,
            "first_tick_time": "2026-06-01T00:00:00+00:00",
            "last_tick_time": "2026-06-01T04:59:59+00:00",
            "duplicate_tick_count": 0,
            "out_of_order_tick_count": 0,
            "max_gap_seconds": "0",
            "min_spread_price": "0",
            "average_spread_price": "0",
            "p50_spread_price": "0",
            "p90_spread_price": "0",
            "p99_spread_price": "0",
            "max_spread_price": "0",
        },
        "file": {"path": payload.name, "sha256": _sha256(payload), "bytes": payload.stat().st_size},
        "orders_enabled": False,
    }
    manifest["content_sha256"] = _content_hash(manifest)
    (chunk / "manifest.json").write_text(json.dumps(manifest) + "\n", encoding="utf-8")
    return dataset


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _content_hash(value: dict) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
