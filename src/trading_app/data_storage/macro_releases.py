"""Immutable append-only batches for raw messages and normalized macro releases."""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Iterable, Mapping

from trading_app.event_data.schemas import MacroRelease, RawEventMessage

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_REQUIRED_FALSE_FLAGS = (
    "holdout_opened",
    "prospective_outcomes_opened",
    "ml_training_performed",
    "pnl_calculated",
    "orders_enabled",
)
_CONNECTION_FLAGS = ("real_provider_connected",)


def write_macro_release_batch(
    *,
    output_root: Path,
    collection_id: str,
    request: Mapping[str, Any],
    messages: Iterable[RawEventMessage],
    releases: Iterable[MacroRelease],
    collector_quality: Mapping[str, Any] | None = None,
) -> Path:
    """Write one new immutable batch; prior batches are never edited."""

    if not _SAFE_ID.fullmatch(collection_id):
        raise ValueError("macro release collection ID is invalid")
    for flag in _REQUIRED_FALSE_FLAGS:
        if request.get(flag) is not False:
            raise ValueError(f"unsafe macro release request flag: {flag}")
    for flag in _CONNECTION_FLAGS:
        if not isinstance(request.get(flag), bool):
            raise ValueError(f"macro release request flag must be boolean: {flag}")
    raw = sorted(
        messages,
        key=lambda item: (
            item.system_received_at,
            item.source_id,
            item.source_message_id,
        ),
    )
    normalized = sorted(
        releases,
        key=lambda item: (
            item.system_received_at,
            item.event_id,
            item.revision_id,
        ),
    )
    if not raw or not normalized:
        raise ValueError("macro release batch cannot be empty")
    raw_ids = [(item.source_id, item.source_message_id) for item in raw]
    if len(raw_ids) != len(set(raw_ids)):
        raise ValueError("macro release batch has duplicate raw message IDs")
    release_ids = [(item.event_id, item.revision_id) for item in normalized]
    if len(release_ids) != len(set(release_ids)):
        raise ValueError("macro release batch has duplicate event revisions")
    message_hashes = {item.payload_sha256 for item in raw}
    if any(item.source_payload_sha256 not in message_hashes for item in normalized):
        raise ValueError("normalized release is not bound to a raw message")
    target = output_root / collection_id
    if target.exists():
        raise FileExistsError(f"macro release batch already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as name:
        temporary = Path(name)
        request_path = temporary / "request.json"
        raw_path = temporary / "raw_messages.jsonl"
        releases_path = temporary / "macro_releases.jsonl"
        quality_path = temporary / "quality_report.json"
        request_path.write_text(
            json.dumps(dict(request), indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        _write_jsonl(raw_path, (item.to_storage_dict() for item in raw))
        _write_jsonl(releases_path, (item.to_dict() for item in normalized))
        states = Counter(item.state.value for item in normalized)
        retentions = Counter(item.retention.value for item in raw)
        arrival_lags = [
            (item.system_received_at - item.source_published_at).total_seconds()
            for item in normalized
            if item.source_published_at is not None
        ]
        report = {
            "schema_version": 1,
            "source": "xauusd_macro_release_batch_quality",
            "collection_id": collection_id,
            "raw_message_count": len(raw),
            "normalized_release_count": len(normalized),
            "state_counts": dict(sorted(states.items())),
            "retention_counts": dict(sorted(retentions.items())),
            "actual_value_count": sum(
                item.actual_first_release is not None for item in normalized
            ),
            "consensus_value_count": sum(
                item.consensus_as_known is not None for item in normalized
            ),
            "first_system_received_at": raw[0].system_received_at.isoformat(),
            "last_system_received_at": raw[-1].system_received_at.isoformat(),
            "publication_to_receive_lag_seconds": {
                "count": len(arrival_lags),
                "minimum": min(arrival_lags) if arrival_lags else None,
                "maximum": max(arrival_lags) if arrival_lags else None,
            },
            "append_model": "NEW_IMMUTABLE_BATCH_PER_COLLECTION_CYCLE",
            "collector_quality": dict(collector_quality or {}),
            **{flag: request[flag] for flag in _CONNECTION_FLAGS},
            **{flag: False for flag in _REQUIRED_FALSE_FLAGS},
        }
        quality_path.write_text(
            json.dumps(report, indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        manifest = {
            "schema_version": 1,
            "source": "xauusd_macro_release_batch",
            "collection_id": collection_id,
            "files": {
                "request": _record(request_path),
                "raw_messages": _record(raw_path, len(raw)),
                "macro_releases": _record(releases_path, len(normalized)),
                "quality_report": _record(quality_path),
            },
            **{flag: request[flag] for flag in _CONNECTION_FLAGS},
            **{flag: False for flag in _REQUIRED_FALSE_FLAGS},
        }
        (temporary / "manifest.json").write_text(
            json.dumps(manifest, indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        temporary.replace(target)
    return target / "manifest.json"


def load_macro_release_batch(
    root: Path,
) -> tuple[list[dict[str, Any]], list[MacroRelease], dict[str, Any]]:
    """Hash-verify raw metadata and normalized releases before loading."""

    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("source") != "xauusd_macro_release_batch":
        raise ValueError("unsupported macro release batch")
    for flag in _REQUIRED_FALSE_FLAGS:
        if manifest.get(flag) is not False:
            raise ValueError(f"unsafe macro release manifest flag: {flag}")
    for flag in _CONNECTION_FLAGS:
        if not isinstance(manifest.get(flag), bool):
            raise ValueError(f"invalid macro release manifest flag: {flag}")
    for name, record in manifest["files"].items():
        path = root / str(record["path"])
        if _sha256(path) != record["sha256"]:
            raise ValueError(f"macro release {name} hash mismatch")
    raw = _read_jsonl(root / manifest["files"]["raw_messages"]["path"])
    releases = [
        MacroRelease.from_dict(value)
        for value in _read_jsonl(
            root / manifest["files"]["macro_releases"]["path"]
        )
    ]
    if len(raw) != manifest["files"]["raw_messages"]["row_count"]:
        raise ValueError("raw event message row count mismatch")
    if len(releases) != manifest["files"]["macro_releases"]["row_count"]:
        raise ValueError("macro release row count mismatch")
    return raw, releases, manifest


def _write_jsonl(path: Path, values: Iterable[Mapping[str, Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for value in values:
            handle.write(
                json.dumps(dict(value), separators=(",", ":"), allow_nan=False)
                + "\n"
            )


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _record(path: Path, row_count: int | None = None) -> dict[str, object]:
    value: dict[str, object] = {
        "path": path.name,
        "sha256": _sha256(path),
        "bytes": path.stat().st_size,
    }
    if row_count is not None:
        value["row_count"] = row_count
    return value


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()
