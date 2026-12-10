"""Status and one-command refresh for prospective XAUUSD candidate readiness."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any, Callable

from trading_app.config import Settings, load_settings
from trading_app.data_storage.multifidelity_protocols import load_multifidelity_protocol
from trading_app.data_storage.multitimeframe_candidate_protocols import (
    load_multitimeframe_candidate_protocol,
)
from trading_app.data_storage.tick_history import verify_existing_chunk
from trading_app.services.prospective_candidate_readiness import (
    run_prospective_candidate_readiness,
)
from trading_app.services.prospective_multitimeframe_context import (
    build_prospective_multitimeframe_context,
)

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
Clock = Callable[[], datetime]


def build_readiness_manager_status(
    settings: Settings,
    *,
    multifidelity_protocol_path: Path,
    candidate_protocol_path: Path,
    baseline_readiness: Path,
    clock: Clock | None = None,
) -> dict[str, Any]:
    """Report whether immutable context/progress matches every current chunk."""

    multifidelity = load_multifidelity_protocol(multifidelity_protocol_path)
    candidate = load_multitimeframe_candidate_protocol(candidate_protocol_path)
    if candidate.get("schema_version") != 2:
        raise ValueError("readiness manager requires schema-2 candidate")
    for field in ("broker_name", "broker_server", "broker_symbol"):
        if multifidelity.get(field) != getattr(settings, field):
            raise ValueError(f"readiness manager settings differ: {field}")
    tick_root = (
        settings.data_dir / "raw" / "mt5" / "xauusd"
        / "prospective_holdout_ticks" / str(multifidelity["protocol_id"])
    )
    chunk_hashes: dict[str, str] = {}
    tick_count = 0
    collected_dates: set[date] = set()
    for manifest_path in sorted((tick_root / "chunks").glob("*/manifest.json")):
        quality = verify_existing_chunk(manifest_path)
        chunk_hashes[str(manifest_path)] = _sha256(manifest_path)
        tick_count += quality.tick_count
        collected_dates.add(date.fromisoformat(manifest_path.parent.name))
    if not chunk_hashes:
        raise ValueError("no prospective tick chunks are available")

    context_root = settings.data_dir / "features" / "xauusd" / "prospective_multitimeframe_context"
    current_contexts: list[Path] = []
    for root in sorted((path for path in context_root.iterdir() if path.is_dir()), reverse=True) if context_root.exists() else ():
        request_path = root / "request.json"
        manifest_path = root / "manifest.json"
        if not request_path.is_file() or not manifest_path.is_file():
            continue
        request = _read_json(request_path)
        manifest = _read_json(manifest_path)
        if manifest.get("request_sha256") != _sha256(request_path):
            raise ValueError(f"prospective context request hash mismatch: {root}")
        feature = manifest.get("files", {}).get("features", {})
        feature_path = root / str(feature.get("path", ""))
        if not feature_path.is_file() or _sha256(feature_path) != feature.get("sha256"):
            raise ValueError(f"prospective context feature hash mismatch: {root}")
        if request.get("candidate_protocol_id") != candidate.get("protocol_id"):
            continue
        if request.get("prospective_chunk_manifest_sha256") == chunk_hashes:
            current_contexts.append(root)

    progress_root = settings.data_dir / "research" / "xauusd" / "prospective_candidate_readiness"
    latest_progress = None
    progress_current = False
    combined = remaining = None
    decision = "NO_PROGRESS_REPORT"
    progress_roots = (
        sorted((path for path in progress_root.iterdir() if path.is_dir()), reverse=True)
        if progress_root.exists() else ()
    )
    for root in progress_roots:
        try:
            request, report = _verified_progress(root)
        except ValueError:
            raise
        if report.get("candidate_protocol_id") != candidate.get("protocol_id"):
            continue
        if latest_progress is None:
            latest_progress = root
            combined = int(report["combined_safe_windows"])
            remaining = int(report["remaining_safe_windows"])
            decision = str(report["decision"])
        referenced_context = Path(str(request.get("prospective_context"))).resolve()
        if (
            any(referenced_context == value.resolve() for value in current_contexts)
            and int(report["prospective_tick_scan"]["chunk_count"])
            == len(chunk_hashes)
            and int(report["prospective_tick_scan"]["tick_count"])
            == tick_count
        ):
            # Prefer a report proven current over lexical filename ordering.
            # Multiple immutable refreshes may legitimately cover the same data.
            progress_current = True
            latest_progress = root
            combined = int(report["combined_safe_windows"])
            remaining = int(report["remaining_safe_windows"])
            decision = str(report["decision"])
            break

    now = (clock or (lambda: datetime.now(UTC)))().astimezone(UTC)
    holdout_start = datetime.fromisoformat(
        str(multifidelity["prospective_holdout"]["start"])
    ).date()
    missing = _missing_completed_weekdays(
        holdout_start, now.date() - timedelta(days=1), collected_dates
    )
    return {
        "schema_version": 1,
        "candidate_protocol_id": candidate["protocol_id"],
        "prospective_protocol_id": multifidelity["protocol_id"],
        "collected_chunk_count": len(chunk_hashes),
        "collected_tick_count": tick_count,
        "latest_collected_date": max(collected_dates).isoformat(),
        "missing_completed_weekdays": [value.isoformat() for value in missing],
        "context_current": bool(current_contexts),
        "current_context": (
            str(Path(str(_verified_progress(latest_progress)[0]["prospective_context"])))
            if progress_current and latest_progress else
            str(current_contexts[0]) if current_contexts else None
        ),
        "progress_current": progress_current,
        "latest_progress": str(latest_progress) if latest_progress else None,
        "combined_safe_windows": combined,
        "remaining_safe_windows": remaining,
        "decision": decision,
        "refresh_required": not current_contexts or not progress_current,
        "baseline_readiness": str(baseline_readiness),
        "future_outcomes_opened": False,
        "pnl_calculated": False,
        "ml_training_performed": False,
        "orders_enabled": False,
    }


def refresh_readiness(
    settings: Settings,
    *,
    multifidelity_protocol_path: Path,
    candidate_protocol_path: Path,
    baseline_readiness: Path,
    refresh_id: str,
) -> Path:
    """Build one context/progress pair, resuming safely after partial completion."""

    if not _SAFE_ID.fullmatch(refresh_id):
        raise ValueError("refresh ID contains unsupported characters")
    context_id = f"{refresh_id}-context"
    audit_id = f"{refresh_id}-progress"
    context_root = settings.data_dir / "features" / "xauusd" / "prospective_multitimeframe_context" / context_id
    if not context_root.exists():
        build_prospective_multitimeframe_context(
            settings,
            multifidelity_protocol_path=multifidelity_protocol_path,
            candidate_protocol_path=candidate_protocol_path,
            dataset_id=context_id,
        )
    tick_root = (
        settings.data_dir / "raw" / "mt5" / "xauusd" / "prospective_holdout_ticks"
        / load_multifidelity_protocol(multifidelity_protocol_path)["protocol_id"]
    )
    return run_prospective_candidate_readiness(
        baseline_readiness=baseline_readiness,
        candidate_protocol=candidate_protocol_path,
        prospective_context=context_root,
        prospective_ticks=tick_root,
        output_root=settings.data_dir / "research" / "xauusd" / "prospective_candidate_readiness",
        audit_id=audit_id,
    )


def _missing_completed_weekdays(
    start: date, end: date, collected: set[date],
) -> list[date]:
    if end < start:
        return []
    missing = []
    current = start
    while current <= end:
        if current.weekday() < 5 and current not in collected:
            missing.append(current)
        current += timedelta(days=1)
    return missing


def _verified_progress(root: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    manifest = _read_json(root / "manifest.json")
    if manifest.get("source") != "xauusd_combined_prospective_candidate_readiness":
        raise ValueError(f"unsupported progress artifact: {root}")
    values = []
    for filename in ("request.json", "report.json"):
        record = manifest.get("files", {}).get(filename)
        if not isinstance(record, dict):
            raise ValueError(f"progress manifest lacks {filename}: {root}")
        path = root / str(record["path"])
        if not path.is_file() or _sha256(path) != record["sha256"]:
            raise ValueError(f"progress file hash mismatch: {path}")
        values.append(_read_json(path))
    return values[0], values[1]


def _read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"JSON root must be an object: {path}")
    return value


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    for command in ("status", "refresh"):
        child = subparsers.add_parser(command)
        child.add_argument("--env-file", default=".env")
        child.add_argument("--multifidelity-protocol", type=Path, required=True)
        child.add_argument("--candidate-protocol", type=Path, required=True)
        child.add_argument("--baseline-readiness", type=Path, required=True)
        if command == "refresh":
            child.add_argument("--refresh-id", required=True)
    args = parser.parse_args(argv)
    try:
        settings = load_settings(args.env_file)
        if args.command == "refresh":
            manifest = refresh_readiness(
                settings,
                multifidelity_protocol_path=args.multifidelity_protocol,
                candidate_protocol_path=args.candidate_protocol,
                baseline_readiness=args.baseline_readiness,
                refresh_id=args.refresh_id,
            )
            report = _read_json(manifest.parent / "report.json")
            print(
                f"refreshed combined_safe={report['combined_safe_windows']}/"
                f"{report['minimum_required_windows']} "
                f"remaining={report['remaining_safe_windows']} "
                f"decision={report['decision']}"
            )
        status = build_readiness_manager_status(
            settings,
            multifidelity_protocol_path=args.multifidelity_protocol,
            candidate_protocol_path=args.candidate_protocol,
            baseline_readiness=args.baseline_readiness,
        )
    except (FileExistsError, KeyError, OSError, TypeError, ValueError, json.JSONDecodeError) as exc:
        print(f"prospective readiness manager failed safely: {exc}", file=sys.stderr)
        return 2
    print(
        f"chunks={status['collected_chunk_count']} ticks={status['collected_tick_count']} "
        f"latest={status['latest_collected_date']} "
        f"context_current={status['context_current']} "
        f"progress_current={status['progress_current']}"
    )
    print(
        f"combined_safe={status['combined_safe_windows']} remaining="
        f"{status['remaining_safe_windows']} refresh_required={status['refresh_required']}"
    )
    print(f"missing_completed_weekdays={status['missing_completed_weekdays']}")
    print("future_outcomes=False pnl=False training=False orders=False")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
