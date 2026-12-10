"""Immutable artifact writer for synthetic shadow position ledgers."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Iterable, Mapping

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def write_shadow_position_selftest(
    *,
    output_root: Path,
    run_id: str,
    request: Mapping[str, Any],
    report: Mapping[str, Any],
    events: Iterable[Mapping[str, Any]],
) -> Path:
    """Write once and refuse anything resembling real shadow/order input."""

    if not _SAFE_ID.fullmatch(run_id):
        raise ValueError("shadow position self-test ID contains unsupported characters")
    if request.get("input_role") != "SYNTHETIC_TICKS_ONLY":
        raise ValueError("shadow position self-test accepts synthetic ticks only")
    for payload in (request, report):
        for key in (
            "real_context_files_opened",
            "real_ticks_opened",
            "real_shadow_activated",
            "future_outcomes_opened",
            "pnl_calculated",
            "orders_enabled",
        ):
            if payload.get(key) is not False:
                raise ValueError(f"unsafe shadow position flag: {key}")
    target = output_root / run_id
    if target.exists():
        raise FileExistsError(f"shadow position self-test already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as name:
        temporary = Path(name)
        files: dict[str, dict[str, object]] = {}
        for filename, value in (("request.json", request), ("report.json", report)):
            path = temporary / filename
            path.write_text(json.dumps(dict(value), indent=2) + "\n", encoding="utf-8")
            files[filename] = _record(path)
        event_path = temporary / "events.jsonl"
        with event_path.open("w", encoding="utf-8", newline="\n") as handle:
            for value in events:
                handle.write(json.dumps(dict(value), separators=(",", ":")) + "\n")
        files["events.jsonl"] = _record(event_path)
        manifest = {
            "schema_version": 1,
            "source": "xauusd_synthetic_shadow_position_selftest",
            "run_id": run_id,
            "files": files,
            "real_context_files_opened": False,
            "real_ticks_opened": False,
            "real_shadow_activated": False,
            "future_outcomes_opened": False,
            "pnl_calculated": False,
            "orders_enabled": False,
        }
        (temporary / "manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
        )
        temporary.replace(target)
    return target / "manifest.json"


def _record(path: Path) -> dict[str, object]:
    return {
        "path": path.name,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "bytes": path.stat().st_size,
    }
