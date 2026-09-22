"""Metadata-only evidence binding and immutable P1 build-protocol persistence."""

import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from trading_app.decision_episodes.protocol import (
    FLAGS, SOURCE, content_hash, validate_binding, validate_protocol,
)

CAPACITY_SOURCE = "xauusd_decision_episode_capacity_audit"
CAPACITY_FLAGS = {
    "source_manifest_metadata_opened": True, "source_timestamp_records_opened": True,
    "source_price_values_parsed": False, "tick_payload_records_opened": False,
    "target_values_opened": False, "development_outcomes_opened": False,
    "test_opened": False, "holdout_opened": False, "prospective_outcomes_opened": False,
    "ml_training_performed": False, "model_selected": False, "pnl_calculated": False,
    "shadow_mode_activated": False, "mt5_connected": False, "orders_enabled": False,
}


def _reject_constant(value: str) -> None:
    raise ValueError(f"nonfinite JSON constant: {value}")


def _unique_pairs(pairs: list) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def read_metadata(path: Path) -> tuple[dict, str, int]:
    """Read one bounded JSON document; never a raw bar/tick/label payload."""
    if path.suffix != ".json":
        raise ValueError("metadata reader accepts JSON only")
    with path.open("rb") as handle:
        raw = handle.read(4 * 1024 * 1024 + 1)
    if len(raw) > 4 * 1024 * 1024:
        raise ValueError("metadata file exceeds size bound")
    value = json.loads(raw.decode("utf-8"), parse_constant=_reject_constant,
                       object_pairs_hook=_unique_pairs)
    if not isinstance(value, dict):
        raise ValueError("metadata must be a JSON object")
    return value, hashlib.sha256(raw).hexdigest(), len(raw)


def _contained(root: Path, path: Path) -> Path:
    resolved = path.resolve()
    if not resolved.is_relative_to(root.resolve()):
        raise ValueError("metadata path escapes allowed root")
    return resolved


def _dataset_root(workspace: Path, value: str, prefix: str) -> Path:
    relative = Path(value.replace("\\", "/"))
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("source must be a repository-relative bound dataset")
    return _contained(workspace / prefix, workspace / relative)


def bind_capacity_evidence(*, audit: Path, workspace: Path) -> dict:
    """Verify the passed audit, parent contract, source requests and manifest sets.

    The earlier audit verified payload bytes. This lock only rechecks metadata;
    a future builder must verify payload hashes again before decoding prices.
    It deliberately does not import MT5, P2, .env or older untracked P1 modules.
    """
    root = audit.parent if audit.name == "manifest.json" else audit
    root = _contained(workspace / "data/research/xauusd/decision_episode_capacity", root)
    evidence = {}

    def read(path: Path, name: str | None = None) -> tuple[dict, str, int]:
        parent = path.parent.resolve()
        path = _contained(parent, path)  # Reject symlinked files pointing elsewhere.
        value, digest, size = read_metadata(path)
        if name:
            evidence[name] = {"path": path.relative_to(workspace.resolve()).as_posix(),
                              "sha256": digest}
        return value, digest, size

    manifest, _, _ = read(root / "manifest.json", "capacity_manifest")
    audit_id = manifest.get("audit_id")
    if set(manifest.get("files", {})) != {"request.json", "report.json"}:
        raise ValueError("capacity files inventory changed")
    payloads = {}
    for filename in ("request.json", "report.json"):
        record = manifest["files"][filename]
        if record.get("path") != filename:
            raise ValueError("unsafe capacity evidence path")
        value, digest, size = read(root / filename, "capacity_" + filename[:-5])
        if record.get("sha256") != digest or record.get("bytes") != size:
            raise ValueError("capacity evidence hash/size mismatch")
        payloads[filename] = value
    for value in (manifest, *payloads.values()):
        if value.get("source") != CAPACITY_SOURCE or value.get("audit_id") != audit_id:
            raise ValueError("capacity evidence identity mismatch")
        for key, expected in CAPACITY_FLAGS.items():
            if value.get(key) is not expected:
                raise ValueError(f"unsafe capacity flag: {key}")
    request, report = payloads["request.json"], payloads["report.json"]
    capacity = report["capacity"]
    if report.get("status") != "CAPACITY_PASSED_SOURCE_READY_FOR_DEVELOPMENT_BUILD_PROTOCOL":
        raise ValueError("capacity audit did not pass")
    if capacity.get("all_capacity_gates_passed") is not True or not capacity.get("gate_checks"):
        raise ValueError("capacity gates missing or failed")
    if any(value is not True for value in capacity["gate_checks"].values()):
        raise ValueError("capacity gates contain a failure")
    if report["interpretation"].get("next_if_pass") != "LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL":
        raise ValueError("capacity audit authorizes a different next step")

    contract_root = _dataset_root(workspace, request["contract"],
                                  "data/research_protocols/xauusd/decision_episode_contract")
    cm, cm_hash, _ = read(contract_root / "manifest.json", "contract_manifest")
    contract, c_hash, c_size = read(contract_root / "contract.json", "contract")
    if cm_hash != request["contract_manifest_sha256"] or c_hash != request["contract_file_sha256"]:
        raise ValueError("parent contract no longer matches capacity audit")
    if cm.get("source") != "xauusd_decision_episode_dataset_contract":
        raise ValueError("unexpected parent contract manifest")
    record = cm["files"]["contract"]
    if record.get("path") != "contract.json" or record.get("sha256") != c_hash or record.get("bytes") != c_size:
        raise ValueError("parent contract file binding mismatch")
    content = dict(contract)
    digest = content.pop("contract_sha256", None)
    if digest != content_hash(content) or digest != request["contract_sha256"] or digest != cm["contract_sha256"]:
        raise ValueError("parent contract content digest mismatch")
    if contract.get("contract_id") != cm.get("contract_id"):
        raise ValueError("parent contract identity mismatch")
    if contract.get("status") != "DECISION_EPISODE_CONTRACT_LOCKED_NO_ROWS_OPENED":
        raise ValueError("unexpected parent status")
    broker = contract["broker_contract"]
    if (broker.get("broker"), broker.get("account_type"), broker.get("pricing_type"),
        broker.get("broker_symbol"), broker.get("commission_per_lot_per_side")) != (
            "ICMarkets", "demo", "STANDARD", "XAUUSD", 0):
        raise ValueError("parent broker profile changed")
    if contract["chronology"].get("all_market_information_through_exclusive") != "2026-07-03T00:00:00+00:00":
        raise ValueError("parent source cutoff changed")
    for key in ("test_opened", "holdout_opened", "prospective_outcomes_opened",
                "source_market_rows_opened", "target_values_opened", "ml_training_performed",
                "pnl_calculated", "mt5_connected", "orders_enabled"):
        if contract.get(key) is not False or cm.get(key) is not False:
            raise ValueError(f"unsafe parent flag: {key}")

    sources = {}
    for tier, request_key, summary_key, prefix in (
        ("m1", "m1", "m1_source", "data/raw/mt5/xauusd/bar_history"),
        ("ticks", "tick", "tick_source", "data/raw/mt5/xauusd/tick_history"),
    ):
        dataset = _dataset_root(workspace, request[request_key + "_dataset"], prefix)
        source_request, digest, _ = read(dataset / "request.json")
        if digest != request[request_key + "_request_sha256"]:
            raise ValueError("source request changed since capacity audit")
        for key, expected in {"broker_name": "ICMarkets", "account_type": "demo",
                              "broker_pricing_type": "STANDARD", "broker_symbol": "XAUUSD"}.items():
            if source_request.get(key) != expected:
                raise ValueError(f"source broker mismatch: {key}")
        if tier == "m1" and (source_request.get("timeframe") != "M1" or
                              source_request.get("history_time_offset_mode") != "ICMARKETS_US_DST"):
            raise ValueError("M1 normalization mismatch")
        if tier == "ticks":
            tick_content = dict(source_request)
            if tick_content.pop("content_sha256", None) != content_hash(tick_content):
                raise ValueError("tick request content digest mismatch")
            if source_request.get("tick_time_rule") != "BROKER_SEASONAL_OFFSET" or source_request.get("orders_enabled") is not False:
                raise ValueError("tick source normalization/safety mismatch")
        inventory = []
        for path in sorted((dataset / "chunks").glob("*/manifest.json")):
            _contained(dataset, path)
            _, manifest_hash, _ = read(path)
            inventory.append({"path": path.relative_to(dataset).as_posix(), "sha256": manifest_hash})
        summary = report[summary_key]
        if len(inventory) != summary["verified_chunk_count"]:
            raise ValueError("source manifest count changed")
        set_hash = content_hash([item["sha256"] for item in inventory])
        if set_hash != summary["chunk_manifest_set_sha256"]:
            raise ValueError("source manifest set changed since capacity audit")
        sources[tier] = {
            "root": dataset.relative_to(workspace.resolve()).as_posix(),
            "request_sha256": digest, "manifest_set_sha256": set_hash, "manifests": inventory,
        }
    binding = {
        "audit_id": audit_id, "contract_id": contract["contract_id"],
        "contract_sha256": contract["contract_sha256"], "evidence_files": evidence,
        "sources": sources, "completed_months": capacity["completed_months_for_fold_capacity"],
        "capacity_counts": {
            "m1_timestamps": capacity["m1_timestamp_count"],
            "m5_checkpoints": capacity["eligible_m5_checkpoint_count"],
            "hourly_seeds": capacity["hourly_episode_seed_count"],
            "tick_checkpoints": capacity["tick_covered_m5_checkpoint_count"],
        },
    }
    validate_binding(binding)
    return binding


def write_protocol(*, output_root: Path, protocol: dict) -> Path:
    """Publish protocol+manifest atomically, refusing an existing ID."""
    validate_protocol(protocol)
    target = output_root / protocol["protocol_id"]
    if target.exists():
        raise FileExistsError(f"protocol already exists; inspect it instead of rerunning: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as name:
        temporary = Path(name)
        raw = (json.dumps(protocol, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
        (temporary / "protocol.json").write_bytes(raw)
        manifest = {
            "schema_version": 1, "source": SOURCE, "protocol_id": protocol["protocol_id"],
            "protocol_sha256": protocol["protocol_sha256"],
            "files": {"protocol": {"path": "protocol.json", "bytes": len(raw),
                                     "sha256": hashlib.sha256(raw).hexdigest()}},
            **FLAGS,
        }
        (temporary / "manifest.json").write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        # rename (not replace) refuses an existing target on Windows. Nonempty
        # protocol directories also cannot be overwritten by rename on POSIX.
        temporary.rename(target)
    return target / "manifest.json"


def load_protocol(path: Path) -> dict:
    """Inspect only this protocol's two JSON files; never follow source paths."""
    root = path.parent if path.name == "manifest.json" else path
    manifest, _, _ = read_metadata(_contained(root, root / "manifest.json"))
    if manifest.get("source") != SOURCE or manifest.get("schema_version") != 1:
        raise ValueError("unsupported protocol manifest")
    if set(manifest.get("files", {})) != {"protocol"}:
        raise ValueError("protocol manifest file inventory mismatch")
    record = manifest["files"]["protocol"]
    if record.get("path") != "protocol.json":
        raise ValueError("unsafe protocol path")
    protocol, digest, size = read_metadata(_contained(root, root / "protocol.json"))
    if record.get("sha256") != digest or record.get("bytes") != size:
        raise ValueError("protocol file hash/size mismatch")
    validate_protocol(protocol)
    if any(manifest.get(key) != protocol[key] for key in ("protocol_id", "protocol_sha256")):
        raise ValueError("protocol manifest identity mismatch")
    for key, expected in FLAGS.items():
        if manifest.get(key) is not expected:
            raise ValueError(f"unsafe manifest flag: {key}")
    return protocol
