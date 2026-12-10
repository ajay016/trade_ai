"""Immutable raw evidence and coverage storage for historical schedules."""

from __future__ import annotations

import gzip
import hashlib
import io
import json
import re
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Iterable, Iterator, Mapping, Sequence

from trading_app.event_data.historical_schedules import HistoricalSchedulePage

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_FLAGS = {
    "network_called": True,
    "historical_payloads_downloaded": True,
    "checkpoint_annotations_opened": True,
    "price_values_used": False,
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


def write_historical_event_schedule_evidence(
    *,
    output_root: Path,
    audit_id: str,
    request: Mapping[str, Any],
    pages: Sequence[tuple[str, HistoricalSchedulePage]],
    normalized_events: Iterable[Mapping[str, Any]],
    coverage_rows: Iterable[Mapping[str, Any]],
    report: Mapping[str, Any],
) -> Path:
    """Atomically retain official bytes, normalized metadata, and coverage."""

    if not _SAFE_ID.fullmatch(audit_id):
        raise ValueError("historical schedule evidence audit ID is invalid")
    _require_flags(request)
    _require_flags(report)
    if not pages:
        raise ValueError("historical schedule evidence has no official pages")
    names = [name for name, _ in pages]
    if len(names) != len(set(names)) or any(
        not re.fullmatch(r"[a-z0-9][a-z0-9_-]*\.html", name) for name in names
    ):
        raise ValueError("historical schedule raw page names are invalid")
    target = output_root / audit_id
    if target.exists():
        raise FileExistsError(f"historical schedule evidence already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as name:
        temporary = Path(name)
        request_path = temporary / "request.json"
        request_path.write_text(
            json.dumps(dict(request), indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        raw_root = temporary / "raw_pages"
        raw_root.mkdir()
        raw_records: dict[str, Any] = {}
        for filename, page in pages:
            path = raw_root / filename
            path.write_bytes(page.payload)
            raw_records[filename] = {
                **_record(path),
                "path": str(Path("raw_pages") / filename),
                "source_id": page.source_id,
                "source_url": page.source_url,
                "locally_retrieved_at": page.retrieved_at.isoformat(),
            }
        events_path = temporary / "normalized_events.jsonl.gz"
        event_record = _write_rows(
            events_path,
            normalized_events,
            expected_source="xauusd_historical_schedule_event",
        )
        coverage_path = temporary / "checkpoint_coverage.jsonl.gz"
        coverage_record = _write_rows(
            coverage_path,
            coverage_rows,
            expected_source="xauusd_historical_event_schedule_checkpoint_coverage",
        )
        report_path = temporary / "report.json"
        report_path.write_text(
            json.dumps(dict(report), indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        manifest = {
            "schema_version": 1,
            "source": "xauusd_historical_event_schedule_evidence_audit",
            "audit_id": audit_id,
            "files": {
                "request": _record(request_path),
                "raw_pages": raw_records,
                "normalized_events": event_record,
                "checkpoint_coverage": coverage_record,
                "report": _record(report_path),
            },
            **_FLAGS,
        }
        (temporary / "manifest.json").write_text(
            json.dumps(manifest, indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        temporary.replace(target)
    return target / "manifest.json"


def load_historical_event_schedule_evidence(root: Path) -> dict[str, Any]:
    """Verify all retained provider bytes and derived audit files."""

    folder = root if root.is_dir() else root.parent
    manifest = _load(folder / "manifest.json")
    if manifest.get("source") != "xauusd_historical_event_schedule_evidence_audit":
        raise ValueError("unsupported historical schedule evidence artifact")
    _require_flags(manifest)
    for name, record in manifest["files"].items():
        records = record.values() if name == "raw_pages" else (record,)
        for item in records:
            path = folder / str(item["path"])
            if _sha256(path) != item["sha256"]:
                raise ValueError(f"historical schedule evidence {name} hash mismatch")
    return manifest


def _write_rows(
    path: Path,
    rows: Iterable[Mapping[str, Any]],
    *,
    expected_source: str,
) -> dict[str, Any]:
    count = 0
    with _gzip_text(path) as handle:
        for row in rows:
            value = dict(row)
            if value.get("source") != expected_source:
                raise ValueError(f"unexpected historical schedule row source: {expected_source}")
            handle.write(json.dumps(value, separators=(",", ":"), allow_nan=False) + "\n")
            count += 1
    if count == 0:
        raise ValueError(f"historical schedule output has no {expected_source} rows")
    return {**_record(path), "row_count": count}


def _require_flags(payload: Mapping[str, Any]) -> None:
    for key, expected in _FLAGS.items():
        if payload.get(key) is not expected:
            raise ValueError(f"unsafe historical schedule evidence flag: {key}")


@contextmanager
def _gzip_text(path: Path) -> Iterator[io.TextIOWrapper]:
    with path.open("wb") as raw:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as compressed:
            with io.TextIOWrapper(compressed, encoding="utf-8", newline="\n") as text:
                yield text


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
