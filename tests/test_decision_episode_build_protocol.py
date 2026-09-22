"""Offline protocol tests; fixtures never require MT5, P2 or actual market rows."""

import hashlib
import io
import json
from contextlib import redirect_stderr, redirect_stdout
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from trading_app.decision_episodes.artifacts import (
    CAPACITY_FLAGS, bind_capacity_evidence, load_protocol, read_metadata, write_protocol,
)
from trading_app.decision_episodes.protocol import (
    build_protocol, content_hash, development_folds, validate_protocol,
)
from trading_app.services.lock_decision_episode_build_protocol import lock_build_protocol, main


def write_json(path: Path, payload: dict) -> dict:
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = (json.dumps(payload, sort_keys=True) + "\n").encode()
    path.write_bytes(raw)
    return {"path": path.name, "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}


def months() -> list[str]:
    return [f"{2023 + i // 12:04d}-{i % 12 + 1:02d}" for i in range(9, 42)]


def fixture(root: Path) -> Path:
    """Construct a real hash chain with inert metadata and poison payload files."""
    audit = root / "data/research/xauusd/decision_episode_capacity/synthetic-capacity"
    contract_root = root / "data/research_protocols/xauusd/decision_episode_contract/synthetic-parent"
    parent_flags = {key: False for key, value in CAPACITY_FLAGS.items() if value is False}
    parent_flags["source_market_rows_opened"] = False
    parent = {
        "contract_id": "synthetic-parent",
        "status": "DECISION_EPISODE_CONTRACT_LOCKED_NO_ROWS_OPENED",
        "broker_contract": {"broker": "ICMarkets", "account_type": "demo",
                            "pricing_type": "STANDARD", "broker_symbol": "XAUUSD",
                            "commission_per_lot_per_side": 0},
        "chronology": {"all_market_information_through_exclusive": "2026-07-03T00:00:00+00:00"},
        **parent_flags,
    }
    parent["contract_sha256"] = content_hash(parent)
    parent_file = write_json(contract_root / "contract.json", parent)
    parent_manifest = write_json(contract_root / "manifest.json", {
        "source": "xauusd_decision_episode_dataset_contract",
        "contract_id": "synthetic-parent", "contract_sha256": parent["contract_sha256"],
        "files": {"contract": parent_file}, **parent_flags,
    })
    common = {"source": "xauusd_decision_episode_capacity_audit", "audit_id": "synthetic-capacity",
              **CAPACITY_FLAGS}
    request = {
        **common, "contract": str(contract_root.relative_to(root)),
        "contract_manifest_sha256": parent_manifest["sha256"],
        "contract_file_sha256": parent_file["sha256"],
        "contract_sha256": parent["contract_sha256"],
    }
    report = {
        **common, "status": "CAPACITY_PASSED_SOURCE_READY_FOR_DEVELOPMENT_BUILD_PROTOCOL",
        "interpretation": {"next_if_pass": "LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL"},
        "capacity": {
            "all_capacity_gates_passed": True, "gate_checks": {"fixture_pass": True},
            "completed_months_for_fold_capacity": months(), "m1_timestamp_count": 999527,
            "eligible_m5_checkpoint_count": 197006, "hourly_episode_seed_count": 15946,
            "tick_covered_m5_checkpoint_count": 16959,
        },
    }
    for tier, folder in (("m1", "bar_history"), ("tick", "tick_history")):
        dataset = root / "data/raw/mt5/xauusd" / folder / "synthetic"
        source_request = {
            "broker_name": "ICMarkets", "account_type": "demo",
            "broker_pricing_type": "STANDARD", "broker_symbol": "XAUUSD",
            "timeframe": "M1", "history_time_offset_mode": "ICMARKETS_US_DST",
            "tick_time_rule": "BROKER_SEASONAL_OFFSET", "orders_enabled": False,
        }
        if tier == "tick":
            source_request["content_sha256"] = content_hash(source_request)
        record = write_json(dataset / "request.json", source_request)
        request[tier + "_dataset"] = str(dataset.relative_to(root))
        request[tier + "_request_sha256"] = record["sha256"]
        chunk = write_json(dataset / "chunks/001/manifest.json", {"payload": "DO_NOT_READ.jsonl"})
        (dataset / "chunks/001/DO_NOT_READ.jsonl").write_text("SEALED POISON", encoding="utf-8")
        report[tier + "_source"] = {
            "verified_chunk_count": 1, "chunk_manifest_set_sha256": content_hash([chunk["sha256"]]),
        }
    request_file = write_json(audit / "request.json", request)
    report_file = write_json(audit / "report.json", report)
    write_json(audit / "manifest.json", {
        **common, "files": {"request.json": request_file, "report.json": report_file},
    })
    return audit


def rewrite_capacity(audit: Path, name: str, mutate) -> None:
    path = audit / name
    value = json.loads(path.read_text())
    mutate(value)
    record = write_json(path, value)
    manifest = json.loads((audit / "manifest.json").read_text())
    manifest["files"][name] = record
    write_json(audit / "manifest.json", manifest)


class DevelopmentBuildProtocolTests(TestCase):
    def setUp(self) -> None:
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.audit = fixture(self.root)

    def protocol(self) -> dict:
        return build_protocol(
            protocol_id="test-build", created_at=datetime(2026, 9, 22, tzinfo=UTC),
            binding=bind_capacity_evidence(audit=self.audit, workspace=self.root),
        )

    def test_twenty_folds_and_explicit_purge_embargo(self) -> None:
        folds = development_folds(months())
        self.assertEqual(len(folds), 20)
        self.assertEqual(folds[0]["FIT"], ["2023-10-01T00:00:00+00:00", "2024-09-30T00:00:00+00:00"])
        self.assertEqual(folds[0]["CALIBRATION"], ["2024-10-02T00:00:00+00:00", "2024-10-31T00:00:00+00:00"])
        self.assertEqual(folds[0]["VALIDATION"][0], "2024-11-02T00:00:00+00:00")
        self.assertEqual(folds[-1]["VALIDATION"][1], "2026-07-01T00:00:00+00:00")

    def test_invalid_month_sequences_rejected(self) -> None:
        for values in (months()[:13], months()[::-1], months() + ["2026-07"],
                       months()[:3] + months()[4:], months() + [months()[-1]]):
            with self.subTest(values=values), self.assertRaises(ValueError):
                development_folds(values)

    def test_metadata_only_lock_and_inspection_are_repeatable(self) -> None:
        original_open = Path.open
        opened = []

        def guarded(path, mode="r", *args, **kwargs):
            if "r" in mode:
                self.assertEqual(path.suffix, ".json")
                self.assertNotIn("p2", path.parts)
                opened.append(path.name)
            return original_open(path, mode, *args, **kwargs)

        with patch.object(Path, "open", guarded):
            manifest = lock_build_protocol(workspace=self.root, capacity_audit=self.audit,
                                           protocol_id="test-build")
            protocol = load_protocol(manifest)
        self.assertNotIn("DO_NOT_READ.jsonl", opened)
        self.assertEqual(protocol["specification"]["sides"], ["LONG", "SHORT"])
        self.assertNotIn(1440, protocol["specification"]["entry_horizons_minutes"])
        self.assertFalse(protocol["source_payloads_opened"])
        self.assertFalse(protocol["p2_runtime_accessed"])
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(["inspect", "--protocol", str(manifest)]), 0)
        self.assertIn("folds=20", out.getvalue())

    def test_failed_capacity_even_with_recomputed_file_hash_is_rejected(self) -> None:
        rewrite_capacity(self.audit, "report.json", lambda r: r["capacity"]["gate_checks"].update(fixture_pass=False))
        with self.assertRaisesRegex(ValueError, "failure"):
            self.protocol()

    def test_unsafe_upstream_flag_is_rejected(self) -> None:
        rewrite_capacity(self.audit, "request.json", lambda r: r.update(holdout_opened=True))
        with self.assertRaisesRegex(ValueError, "unsafe capacity"):
            self.protocol()

    def test_changed_capacity_bytes_detected(self) -> None:
        with (self.audit / "report.json").open("a") as handle:
            handle.write(" ")
        with self.assertRaisesRegex(ValueError, "hash/size"):
            self.protocol()

    def test_changed_source_manifest_detected_without_reading_payload(self) -> None:
        chunk = self.root / "data/raw/mt5/xauusd/bar_history/synthetic/chunks/001/manifest.json"
        write_json(chunk, {"changed": True})
        with self.assertRaisesRegex(ValueError, "manifest set changed"):
            self.protocol()

    def test_changed_source_request_and_parent_are_rejected(self) -> None:
        for filename in (
            "data/raw/mt5/xauusd/tick_history/synthetic/request.json",
            "data/research_protocols/xauusd/decision_episode_contract/synthetic-parent/contract.json",
        ):
            with self.subTest(filename=filename):
                fixture(self.root)
                write_json(self.root / filename, {})
                with self.assertRaises(ValueError):
                    self.protocol()

    def test_source_escape_is_rejected_before_access(self) -> None:
        rewrite_capacity(self.audit, "request.json", lambda r: r.update(m1_dataset="../p2"))
        with self.assertRaisesRegex(ValueError, "repository-relative"):
            self.protocol()

    def test_semantic_changes_cannot_be_hidden_by_rehashing(self) -> None:
        for mutate in (
            lambda p: p["specification"]["sides"].remove("SHORT"),
            lambda p: p["specification"]["features"].update(pivots="future pivots"),
            lambda p: p["authorization"].update(training=True),
            lambda p: p.update(holdout_opened=True),
            lambda p: p["folds"][0]["FIT"].__setitem__(1, "2026-06-01T00:00:00+00:00"),
        ):
            with self.subTest(mutate=mutate):
                protocol = self.protocol()
                mutate(protocol)
                protocol.pop("protocol_sha256")
                protocol["protocol_sha256"] = content_hash(protocol)
                with self.assertRaises(ValueError):
                    validate_protocol(protocol)

    def test_immutable_publication_and_hash_verified_reload(self) -> None:
        protocol = self.protocol()
        manifest = write_protocol(output_root=self.root / "out", protocol=protocol)
        self.assertEqual(load_protocol(manifest), protocol)
        with self.assertRaises(FileExistsError):
            write_protocol(output_root=self.root / "out", protocol=protocol)
        write_json(manifest.parent / "protocol.json", {})
        with self.assertRaisesRegex(ValueError, "hash/size"):
            load_protocol(manifest)

    def test_manifest_path_and_flags_are_checked(self) -> None:
        protocol = self.protocol()
        for mutate in (
            lambda m: m["files"]["protocol"].update(path="../secret.json"),
            lambda m: m.update(orders_enabled=True),
        ):
            path = write_protocol(output_root=self.root / str(id(mutate)), protocol=protocol)
            manifest = json.loads(path.read_text())
            mutate(manifest)
            write_json(path, manifest)
            with self.assertRaises(ValueError):
                load_protocol(path)

    def test_atomic_failure_leaves_no_consumable_output(self) -> None:
        with patch.object(Path, "rename", side_effect=OSError("synthetic failure")):
            with self.assertRaises(OSError):
                write_protocol(output_root=self.root / "out", protocol=self.protocol())
        self.assertEqual(list((self.root / "out").iterdir()), [])

    def test_unsafe_ids_and_naive_creation_time_rejected(self) -> None:
        binding = self.protocol()["binding"]
        for value in ("../escape", "CON", "a/b", ""):
            with self.subTest(value=value), self.assertRaises(ValueError):
                build_protocol(protocol_id=value, binding=binding, created_at=datetime.now(UTC))
        with self.assertRaises(ValueError):
            build_protocol(protocol_id="ok", binding=binding, created_at=datetime(2026, 9, 22))

    def test_strict_json_rejects_duplicate_keys_and_nonfinite_numbers(self) -> None:
        path = self.root / "bad.json"
        for raw in ('{"x":1,"x":2}', '{"x":NaN}', '{"x":Infinity}'):
            path.write_text(raw)
            with self.assertRaises(ValueError):
                read_metadata(path)

    def test_missing_input_cli_fails_without_creating_output(self) -> None:
        with patch("pathlib.Path.cwd", return_value=self.root), redirect_stderr(io.StringIO()):
            result = main(["lock", "--capacity-audit", str(self.audit / "missing"), "--protocol-id", "new"])
        self.assertEqual(result, 1)
        self.assertFalse((self.root / "data/research_protocols/xauusd/decision_episode_build").exists())
