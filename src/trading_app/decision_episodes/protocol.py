"""Pure P1 protocol construction and chronological development-fold rules."""

import hashlib
import json
import re
from datetime import UTC, datetime, timedelta

from trading_app.decision_episodes.specification import builder_specification

SOURCE = "xauusd_decision_episode_development_build_protocol"
STATUS = "DEVELOPMENT_BUILD_PROTOCOL_LOCKED"
FLAGS = {
    "source_metadata_opened": True,
    "source_payloads_opened": False,
    "source_timestamp_records_opened": False,
    "source_price_values_parsed": False,
    "target_values_opened": False,
    "test_opened": False,
    "holdout_opened": False,
    "prospective_outcomes_opened": False,
    "ml_training_performed": False,
    "pnl_calculated": False,
    "mt5_connected": False,
    "orders_enabled": False,
    "p2_runtime_accessed": False,
}


def content_hash(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    ).hexdigest()


def validate_id(value: str) -> None:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,119}", value):
        raise ValueError("protocol ID must be 1-120 letters/digits/underscores/hyphens")
    if value.upper() in {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)),
                          *(f"LPT{i}" for i in range(1, 10))}:
        raise ValueError("protocol ID is a reserved Windows name")


def _month(value: str) -> datetime:
    if not re.fullmatch(r"\d{4}-\d{2}", value):
        raise ValueError("completed months must be YYYY-MM")
    return datetime.fromisoformat(value + "-01T00:00:00+00:00")


def _next_month(value: datetime) -> datetime:
    return value.replace(year=value.year + (value.month == 12), month=value.month % 12 + 1)


def development_folds(months: list[str]) -> list[dict]:
    """Build 12+ expanding FIT, one calibration month, one validation month.

    Keep the parent's conservative one-day purge/embargo even though v1 labels
    stop at 240 minutes. Waited entry and supervision can extend label dependency.
    Final row admission must ALSO check label_end and whole-episode membership.
    """
    starts = [_month(item) for item in months]
    if len(starts) < 14:
        raise ValueError("at least 14 complete months required")
    if any(_next_month(left) != right for left, right in zip(starts, starts[1:])):
        raise ValueError("completed months must be unique, ordered and contiguous")
    if _next_month(starts[-1]) > datetime(2026, 7, 3, tzinfo=UTC):
        raise ValueError("completed months cross sealed source cutoff")
    gap = timedelta(days=1)
    folds = []
    for validation_index in range(13, len(starts)):
        calibration = starts[validation_index - 1]
        validation = starts[validation_index]
        folds.append({
            "fold_id": len(folds) + 1,
            "FIT": [starts[0].isoformat(), (calibration - gap).isoformat()],
            "CALIBRATION": [(calibration + gap).isoformat(), (validation - gap).isoformat()],
            "VALIDATION": [(validation + gap).isoformat(), _next_month(validation).isoformat()],
        })
    return folds


def validate_binding(binding: dict) -> None:
    """Enforce metadata bindings without importing older uncommitted P1 code."""
    required = {"audit_id", "contract_id", "contract_sha256", "evidence_files",
                "sources", "completed_months", "capacity_counts"}
    if not isinstance(binding, dict) or set(binding) != required:
        raise ValueError("invalid input binding fields")
    validate_id(binding["audit_id"])
    validate_id(binding["contract_id"])
    require_digest(binding["contract_sha256"])
    if set(binding["evidence_files"]) != {
        "capacity_manifest", "capacity_request", "capacity_report", "contract_manifest", "contract"
    }:
        raise ValueError("missing evidence files")
    for record in binding["evidence_files"].values():
        require_digest(record["sha256"])
        if not isinstance(record["path"], str) or not record["path"]:
            raise ValueError("missing evidence path")
    if set(binding["sources"]) != {"m1", "ticks"}:
        raise ValueError("M1 and tick bindings required")
    for source in binding["sources"].values():
        require_digest(source["request_sha256"])
        require_digest(source["manifest_set_sha256"])
        inventory = source["manifests"]
        paths = [item["path"] for item in inventory]
        if not inventory or paths != sorted(set(paths)):
            raise ValueError("manifest inventory must be nonempty, ordered and unique")
        for item in inventory:
            require_digest(item["sha256"])
            parts = item["path"].split("/")
            if len(parts) != 3 or parts[0] != "chunks" or parts[2] != "manifest.json" or parts[1] in {".", "..", ""}:
                raise ValueError("invalid source manifest path")
        if content_hash([item["sha256"] for item in inventory]) != source["manifest_set_sha256"]:
            raise ValueError("manifest inventory digest mismatch")
    counts = binding["capacity_counts"]
    if set(counts) != {"m1_timestamps", "m5_checkpoints", "hourly_seeds", "tick_checkpoints"}:
        raise ValueError("invalid capacity count fields")
    if any(type(value) is not int or value <= 0 for value in counts.values()):
        raise ValueError("capacity counts must be positive integers")
    if counts["tick_checkpoints"] > counts["m5_checkpoints"]:
        raise ValueError("tick coverage exceeds checkpoint count")
    development_folds(binding["completed_months"])


def require_digest(value: str) -> None:
    if not isinstance(value, str) or not re.fullmatch(r"[a-f0-9]{64}", value):
        raise ValueError("invalid SHA256 digest")


def build_protocol(*, protocol_id: str, binding: dict, created_at: datetime) -> dict:
    validate_id(protocol_id)
    validate_binding(binding)
    if created_at.utcoffset() is None:
        raise ValueError("created_at must be timezone-aware")
    protocol = {
        "schema_version": 1, "source": SOURCE, "status": STATUS,
        "protocol_id": protocol_id, "created_at": created_at.astimezone(UTC).isoformat(),
        "binding": binding, "specification": builder_specification(),
        "folds": development_folds(binding["completed_months"]),
        "amendments_to_parent": {
            "entry_horizons": "1440 removed after closure-capacity evidence; 2-240 retained",
            "purge_embargo": "1440 minutes retained, not loosened",
            "event_checkpoints": "deferred because event sources were not capacity-bound",
            "features": "explicit graph/setup registry added per owner August refinement",
        },
        "authorization": {
            "next_action": "BUILD_DECISION_EPISODE_DEVELOPMENT_DATASET",
            "future_bound_development_builder": True,
            "training": False, "sealed_outcomes": False,
            "pnl_or_execution": False, "p2_changes": False,
        },
        **FLAGS,
    }
    protocol["protocol_sha256"] = content_hash(protocol)
    validate_protocol(protocol)
    return protocol


def validate_protocol(protocol: dict) -> None:
    if protocol.get("source") != SOURCE or protocol.get("schema_version") != 1:
        raise ValueError("unsupported build protocol")
    if protocol.get("status") != STATUS:
        raise ValueError("build protocol not locked")
    validate_id(protocol["protocol_id"])
    if datetime.fromisoformat(protocol["created_at"]).utcoffset() is None:
        raise ValueError("protocol creation timestamp must be aware")
    validate_binding(protocol["binding"])
    # A recomputed hash alone does not authorize a weaker algorithm or boundary.
    if content_hash(protocol["specification"]) != content_hash(builder_specification()):
        raise ValueError("frozen builder specification changed")
    if protocol["folds"] != development_folds(protocol["binding"]["completed_months"]):
        raise ValueError("chronological folds changed")
    if protocol["authorization"] != {
        "next_action": "BUILD_DECISION_EPISODE_DEVELOPMENT_DATASET",
        "future_bound_development_builder": True, "training": False,
        "sealed_outcomes": False, "pnl_or_execution": False, "p2_changes": False,
    }:
        raise ValueError("protocol authorization changed")
    for key, expected in FLAGS.items():
        if protocol.get(key) is not expected:
            raise ValueError(f"unsafe protocol flag: {key}")
    content = dict(protocol)
    declared = content.pop("protocol_sha256", None)
    if declared != content_hash(content):
        raise ValueError("protocol content hash mismatch")
