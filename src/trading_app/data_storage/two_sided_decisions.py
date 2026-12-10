"""Immutable writer for synthetic two-sided decision self-tests."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Iterable, Mapping

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def write_two_sided_decision_selftest(
    *,
    output_root: Path,
    run_id: str,
    request: Mapping[str, Any],
    report: Mapping[str, Any],
    decisions: Iterable[Mapping[str, Any]],
) -> Path:
    if not _SAFE_ID.fullmatch(run_id):
        raise ValueError("two-sided decision run ID contains unsupported characters")
    if request.get("input_role") != "SYNTHETIC_SIDE_FORECASTS_ONLY":
        raise ValueError("two-sided self-test accepts synthetic side forecasts only")
    flags = (
        "development_outcomes_opened", "prospective_outcomes_opened",
        "ml_training_performed", "real_shadow_activated", "pnl_calculated",
        "orders_enabled",
    )
    for payload in (request, report):
        for key in flags:
            if payload.get(key) is not False:
                raise ValueError(f"unsafe two-sided self-test flag: {key}")
    target = output_root / run_id
    if target.exists():
        raise FileExistsError(f"two-sided decision self-test already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as name:
        temporary = Path(name)
        files: dict[str, dict[str, object]] = {}
        for filename, value in (("request.json", request), ("report.json", report)):
            path = temporary / filename
            path.write_text(json.dumps(dict(value), indent=2) + "\n", encoding="utf-8")
            files[filename] = _record(path)
        decision_path = temporary / "decisions.jsonl"
        with decision_path.open("w", encoding="utf-8", newline="\n") as handle:
            for value in decisions:
                handle.write(json.dumps(dict(value), separators=(",", ":")) + "\n")
        files["decisions.jsonl"] = _record(decision_path)
        manifest = {
            "schema_version": 1,
            "source": "xauusd_synthetic_two_sided_decision_selftest",
            "run_id": run_id,
            "files": files,
            **{key: False for key in flags},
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
