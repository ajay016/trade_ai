"""Immutable storage for synthetic two-sided/event-gate integration audits."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Iterable, Mapping

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_FALSE_FLAGS = (
    "real_schedule_opened",
    "price_data_opened",
    "development_outcomes_opened",
    "prospective_outcomes_opened",
    "ml_training_performed",
    "real_shadow_activated",
    "pnl_calculated",
    "mt5_connected",
    "orders_enabled",
)


def write_two_sided_event_gate_audit(
    *,
    output_root: Path,
    run_id: str,
    request: Mapping[str, Any],
    report: Mapping[str, Any],
    decisions: Iterable[Mapping[str, Any]],
) -> Path:
    """Write one all-or-nothing synthetic audit and refuse ID reuse."""

    if not _SAFE_ID.fullmatch(run_id):
        raise ValueError("event-gate audit run ID contains unsupported characters")
    if (
        request.get("input_role")
        != "SYNTHETIC_TWO_SIDED_DECISIONS_AND_EVENT_CONTEXTS_ONLY"
    ):
        raise ValueError("event-gate audit accepts synthetic inputs only")
    for payload in (request, report):
        for key in _FALSE_FLAGS:
            if payload.get(key) is not False:
                raise ValueError(f"unsafe event-gate audit flag: {key}")

    rows = [dict(value) for value in decisions]
    target = output_root / run_id
    if target.exists():
        raise FileExistsError(f"two-sided event-gate audit already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as name:
        temporary = Path(name)
        files: dict[str, dict[str, object]] = {}
        for filename, value in (("request.json", request), ("report.json", report)):
            path = temporary / filename
            path.write_text(
                json.dumps(dict(value), indent=2) + "\n",
                encoding="utf-8",
            )
            files[filename] = _record(path)
        decision_path = temporary / "decisions.jsonl"
        with decision_path.open("w", encoding="utf-8", newline="\n") as handle:
            for value in rows:
                handle.write(json.dumps(value, separators=(",", ":")) + "\n")
        files["decisions.jsonl"] = _record(decision_path)
        manifest = {
            "schema_version": 1,
            "source": "xauusd_synthetic_two_sided_event_gate_audit",
            "run_id": run_id,
            "decision_count": len(rows),
            "files": files,
            **{key: False for key in _FALSE_FLAGS},
        }
        (temporary / "manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n",
            encoding="utf-8",
        )
        temporary.replace(target)
    return target / "manifest.json"


def load_two_sided_event_gate_audit(path: Path) -> dict[str, Any]:
    """Hash-verify an audit before returning its manifest/report/decisions."""

    root = path.parent if path.name == "manifest.json" else path
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("source") != "xauusd_synthetic_two_sided_event_gate_audit":
        raise ValueError("unexpected event-gate audit source")
    for key in _FALSE_FLAGS:
        if manifest.get(key) is not False:
            raise ValueError(f"unsafe event-gate audit manifest flag: {key}")
    files = manifest.get("files")
    if not isinstance(files, dict):
        raise ValueError("event-gate audit file index is missing")
    for filename in ("request.json", "report.json", "decisions.jsonl"):
        record = files.get(filename)
        if not isinstance(record, dict):
            raise ValueError(f"event-gate audit is missing {filename}")
        value = root / filename
        if hashlib.sha256(value.read_bytes()).hexdigest() != record.get("sha256"):
            raise ValueError(f"event-gate audit hash mismatch: {filename}")
    decisions = [
        json.loads(line)
        for line in (root / "decisions.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if len(decisions) != manifest.get("decision_count"):
        raise ValueError("event-gate audit decision count mismatch")
    return {
        "manifest": manifest,
        "request": json.loads((root / "request.json").read_text(encoding="utf-8")),
        "report": json.loads((root / "report.json").read_text(encoding="utf-8")),
        "decisions": decisions,
    }


def _record(path: Path) -> dict[str, object]:
    return {
        "path": path.name,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "bytes": path.stat().st_size,
    }
