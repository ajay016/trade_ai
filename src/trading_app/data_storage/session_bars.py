"""Immutable storage for broker-session H4/D1 bar datasets."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Iterable, Mapping

from trading_app.research.session_resampling import SessionResampleResult

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def write_session_bar_dataset(
    *,
    output_root: Path,
    derivation_id: str,
    request: Mapping[str, Any],
    results: Iterable[SessionResampleResult],
) -> Path:
    """Atomically write one immutable session-bar dataset and its hashes."""

    if not _SAFE_ID.fullmatch(derivation_id):
        raise ValueError("derivation ID contains unsupported characters")
    target = output_root / derivation_id
    if target.exists():
        raise FileExistsError(f"session-bar derivation already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    rows = tuple(results)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as temporary_name:
        temporary = Path(temporary_name)
        files: dict[str, dict[str, Any]] = {}
        summaries = []
        for result in rows:
            filename = f"bars_{result.timeframe.lower()}.jsonl"
            path = temporary / filename
            _write_jsonl(path, (_record(row) for row in result.bars))
            files[result.timeframe] = {"path": filename, "sha256": _sha256(path)}
            summaries.append(
                {
                    "timeframe": result.timeframe,
                    "complete_bar_count": result.complete_bar_count,
                    "rejected_bar_count": result.rejected_bar_count,
                    "rejected_missing_minutes": result.rejected_missing_minutes,
                    "rejected_edge_coverage": result.rejected_edge_coverage,
                }
            )
        request_payload = {"schema_version": 1, **_json_safe(dict(request))}
        (temporary / "request.json").write_text(
            json.dumps(request_payload, indent=2) + "\n",
            encoding="utf-8",
        )
        manifest = {
            "schema_version": 1,
            "source": "icmarkets_session_bars_from_native_m1",
            "derivation_id": derivation_id,
            "request_sha256": _sha256(temporary / "request.json"),
            "results": summaries,
            "files": files,
        }
        (temporary / "manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n",
            encoding="utf-8",
        )
        temporary.replace(target)
    return target / "manifest.json"


def _record(value: Any) -> dict[str, Any]:
    bar = value.bar
    return {
        "schema_version": 1,
        "source": "icmarkets_session_bar_from_native_m1",
        "canonical_symbol": bar.canonical_symbol.value,
        "broker_symbol": bar.broker_symbol,
        "timeframe": bar.timeframe,
        "start_time": bar.start_time.isoformat(),
        "retrieved_at": bar.retrieved_at.isoformat(),
        "open": format(bar.open, "f"),
        "high": format(bar.high, "f"),
        "low": format(bar.low, "f"),
        "close": format(bar.close, "f"),
        "tick_volume": bar.tick_volume,
        "spread_points": bar.spread_points,
        "real_volume": format(bar.real_volume, "f"),
        "source_m1_count": value.source_m1_count,
        "expected_trading_minute_count": value.expected_trading_minute_count,
        "missing_trading_minute_count": value.missing_trading_minute_count,
        "maximum_observed_gap_minutes": value.maximum_observed_gap_minutes,
        "complete": True,
    }


def _write_jsonl(path: Path, rows: Iterable[Mapping[str, Any]]) -> None:
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row) + "\n")


def sha256_file(path: Path) -> str:
    return _sha256(path)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _json_safe(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    return value
