"""Immutable storage for read-only MT5 cross-asset availability probes."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Iterable, Mapping

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_FLAGS = {
    "mt5_connected": True,
    "symbol_catalog_opened": True,
    "bar_history_metadata_opened": True,
    "price_values_persisted": False,
    "source_feature_values_opened": False,
    "source_target_values_opened": False,
    "source_outcome_tables_opened": False,
    "development_outcomes_opened": False,
    "test_opened": False,
    "holdout_opened": False,
    "prospective_outcomes_opened": False,
    "ml_training_performed": False,
    "model_selected": False,
    "pnl_calculated": False,
    "shadow_mode_activated": False,
    "orders_enabled": False,
}


def write_cross_asset_availability(
    *, output_root: Path, probe_id: str, request: Mapping[str, Any],
    candidates: Iterable[Mapping[str, Any]], report: Mapping[str, Any],
) -> Path:
    """Atomically write one immutable metadata-only availability artifact."""

    if not _SAFE_ID.fullmatch(probe_id):
        raise ValueError("cross-asset probe ID is invalid")
    _validate_payload(request, probe_id)
    _validate_payload(report, probe_id)
    rows = [dict(row) for row in candidates]
    _reject_price_rows(rows)
    target = output_root / probe_id
    if target.exists():
        raise FileExistsError(f"cross-asset availability probe already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as name:
        temporary = Path(name)
        request_path = temporary / "request.json"
        report_path = temporary / "report.json"
        candidate_path = temporary / "candidates.jsonl"
        _write_json(request_path, request)
        _write_json(report_path, report)
        with candidate_path.open("w", encoding="utf-8") as handle:
            for row in rows:
                handle.write(json.dumps(row, allow_nan=False, sort_keys=True) + "\n")
        files = {
            path.name: _record(path)
            for path in (request_path, candidate_path, report_path)
        }
        manifest = {
            "schema_version": 1,
            "source": "mt5_cross_asset_availability",
            "probe_id": probe_id,
            "files": files,
            **_FLAGS,
        }
        _write_json(temporary / "manifest.json", manifest)
        temporary.replace(target)
    return target / "manifest.json"


def load_cross_asset_availability(path: Path) -> dict[str, Any]:
    """Hash-verify a probe and reassert its no-price/no-training safety flags."""

    root = path if path.is_dir() else path.parent
    manifest = _load(root / "manifest.json")
    if manifest.get("source") != "mt5_cross_asset_availability":
        raise ValueError("unsupported cross-asset availability artifact")
    _require_flags(manifest)
    files = manifest.get("files")
    if not isinstance(files, Mapping) or set(files) != {
        "request.json", "candidates.jsonl", "report.json"
    }:
        raise ValueError("cross-asset availability manifest has unexpected files")
    for filename, record in files.items():
        if not isinstance(record, Mapping):
            raise ValueError(f"invalid cross-asset file record: {filename}")
        relative = Path(str(record.get("path", "")))
        if relative.is_absolute() or ".." in relative.parts or relative.name != filename:
            raise ValueError(f"unsafe cross-asset artifact path: {filename}")
        if _sha256(root / relative) != record.get("sha256"):
            raise ValueError(f"cross-asset artifact hash mismatch: {filename}")
    probe_id = str(manifest.get("probe_id", ""))
    _validate_payload(_load(root / "request.json"), probe_id)
    _validate_payload(_load(root / "report.json"), probe_id)
    return manifest


def _validate_payload(payload: Mapping[str, Any], probe_id: str) -> None:
    if payload.get("source") != "mt5_cross_asset_availability":
        raise ValueError("cross-asset payload has wrong source")
    if payload.get("probe_id") != probe_id:
        raise ValueError("cross-asset payload has wrong probe ID")
    _require_flags(payload)


def _require_flags(payload: Mapping[str, Any]) -> None:
    for key, expected in _FLAGS.items():
        if payload.get(key) is not expected:
            raise ValueError(f"unsafe cross-asset availability flag: {key}")


def _reject_price_rows(rows: Iterable[Mapping[str, Any]]) -> None:
    forbidden = {"open", "high", "low", "close", "bid", "ask", "last"}
    for row in rows:
        if forbidden.intersection(row):
            raise ValueError("cross-asset availability cannot persist market prices")
        for availability in row.get("history_availability", []):
            if isinstance(availability, Mapping) and forbidden.intersection(availability):
                raise ValueError("cross-asset availability cannot persist bar prices")


def _write_json(path: Path, payload: Mapping[str, Any]) -> None:
    path.write_text(
        json.dumps(dict(payload), indent=2, allow_nan=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _record(path: Path) -> dict[str, object]:
    return {"path": path.name, "sha256": _sha256(path), "bytes": path.stat().st_size}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _load(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"JSON object required: {path}")
    return value
