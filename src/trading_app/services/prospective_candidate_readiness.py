"""Combine baseline and prospective XAUUSD readiness without opening outcomes."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any, Mapping

from trading_app.data_storage.multitimeframe_candidate_protocols import (
    load_multitimeframe_candidate_protocol,
)
from trading_app.data_storage.prospective_candidate_readiness import (
    write_prospective_candidate_readiness,
)
from trading_app.services.multitimeframe_candidate_readiness import (
    _candidate_windows,
    _read_json,
    _scan_tick_coverage,
    _sha256,
)


def run_prospective_candidate_readiness(
    *, baseline_readiness: Path, candidate_protocol: Path,
    prospective_context: Path, prospective_ticks: Path,
    output_root: Path, audit_id: str,
) -> Path:
    """Count new safe windows using frozen features and tick timestamps only."""

    candidate = load_multitimeframe_candidate_protocol(candidate_protocol)
    baseline = _verified_artifact_report(
        baseline_readiness, "xauusd_multitimeframe_candidate_readiness"
    )
    if baseline.get("protocol_id") != candidate.get("protocol_id"):
        raise ValueError("baseline readiness belongs to a different candidate")
    context_manifest = _read_json(prospective_context / "manifest.json")
    context_request = _read_json(prospective_context / "request.json")
    if context_manifest.get("source") != "xauusd_prospective_multitimeframe_context":
        raise ValueError("unsupported prospective context source")
    if context_request.get("candidate_protocol_id") != candidate.get("protocol_id"):
        raise ValueError("prospective context belongs to a different candidate")
    context_record = context_manifest["files"]["features"]
    context_path = prospective_context / str(context_record["path"])
    if _sha256(context_path) != str(context_record["sha256"]):
        raise ValueError("prospective context feature hash mismatch")
    tick_request = _verified_content_json(prospective_ticks / "request.json")
    _validate_identity(candidate, context_request, tick_request)

    start = datetime.fromisoformat(str(context_request["holdout_start"]))
    last = datetime.fromisoformat(str(context_manifest["last_checkpoint_time"]))
    windows, counts = _candidate_windows(
        context_path, protocol=candidate, start=start,
        end=last + timedelta(microseconds=1),
    )
    policy = candidate["execution_assumptions"]["gap_policy"]
    scan = _scan_tick_coverage(
        prospective_ticks,
        windows=windows,
        entry_freshness=Decimal(str(policy["entry_quote_freshness_seconds"])),
        in_position_gap=Decimal(str(policy["in_position_max_unobserved_seconds"])),
        execution_aware=True,
    )
    baseline_safe = int(baseline["tick_scan"]["safe_full_hold_windows"])
    prospective_safe = int(scan["safe_full_hold_windows"])
    minimum = int(candidate["one_time_acceptance_gate"]["minimum_independent_positions"])
    combined_safe = baseline_safe + prospective_safe
    report = {
        "schema_version": 1,
        "audit_id": audit_id,
        "candidate_protocol_id": candidate["protocol_id"],
        "baseline_safe_windows": baseline_safe,
        "prospective_context_counts": counts,
        "prospective_tick_scan": scan,
        "prospective_safe_windows": prospective_safe,
        "combined_safe_windows": combined_safe,
        "minimum_required_windows": minimum,
        "remaining_safe_windows": max(0, minimum - combined_safe),
        "readiness_passed": combined_safe >= minimum,
        "decision": (
            "READY_FOR_EXPLICIT_ONE_TIME_EVALUATION"
            if combined_safe >= minimum else "NOT_READY_CONTINUE_COLLECTION"
        ),
        "interpretation": {
            "price_features_were_required_to_identify_signals": True,
            "future_paths_or_outcomes_used": False,
            "prospective_safe_count_is_conservative_full_hold": True,
        },
        "future_outcomes_opened": False,
        "pnl_calculated": False,
        "ml_training_performed": False,
        "orders_enabled": False,
    }
    request = {
        "schema_version": 1,
        "source": "xauusd_combined_prospective_candidate_readiness",
        "audit_id": audit_id,
        "baseline_readiness": str(baseline_readiness),
        "baseline_manifest_sha256": _sha256(baseline_readiness / "manifest.json"),
        "candidate_protocol": str(candidate_protocol),
        "candidate_manifest_sha256": _sha256(candidate_protocol / "manifest.json"),
        "prospective_context": str(prospective_context),
        "prospective_context_manifest_sha256": _sha256(
            prospective_context / "manifest.json"
        ),
        "prospective_ticks": str(prospective_ticks),
        "prospective_tick_request_sha256": _sha256(prospective_ticks / "request.json"),
        "past_only_price_features_used": True,
        "tick_price_values_used_by_readiness_scan": False,
        "future_outcomes_opened": False,
        "pnl_calculated": False,
        "ml_training_performed": False,
        "orders_enabled": False,
    }
    return write_prospective_candidate_readiness(
        output_root=output_root, audit_id=audit_id, request=request, report=report
    )


def _verified_artifact_report(root: Path, expected_source: str) -> dict[str, Any]:
    manifest = _read_json(root / "manifest.json")
    if manifest.get("source") != expected_source:
        raise ValueError("baseline readiness source is invalid")
    record = manifest.get("files", {}).get("report.json") or manifest.get("files", {}).get("report")
    if not isinstance(record, Mapping):
        raise ValueError("baseline readiness manifest has no report")
    path = root / str(record["path"])
    if _sha256(path) != str(record["sha256"]):
        raise ValueError("baseline readiness report hash mismatch")
    return _read_json(path)


def _verified_content_json(path: Path) -> dict[str, Any]:
    payload = _read_json(path)
    expected = payload.pop("content_sha256", None)
    actual = hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    if expected != actual:
        raise ValueError("prospective tick request content hash mismatch")
    payload["content_sha256"] = expected
    return payload


def _validate_identity(
    candidate: Mapping[str, Any], context: Mapping[str, Any], ticks: Mapping[str, Any],
) -> None:
    for field in ("broker_name", "broker_server", "broker_symbol"):
        if candidate.get(field) != context.get(field) or candidate.get(field) != ticks.get(field):
            raise ValueError(f"prospective readiness identity differs: {field}")
    pricing = str(candidate.get("account_pricing_type", "")).replace("ICMARKETS_", "")
    if pricing != str(context.get("account_pricing_type")) or pricing != str(ticks.get("broker_pricing_type")):
        raise ValueError("prospective readiness pricing type differs")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline-readiness", type=Path, required=True)
    parser.add_argument("--candidate-protocol", type=Path, required=True)
    parser.add_argument("--prospective-context", type=Path, required=True)
    parser.add_argument("--prospective-ticks", type=Path, required=True)
    parser.add_argument("--audit-id", required=True)
    parser.add_argument(
        "--output-root", type=Path,
        default=Path("data/research/xauusd/prospective_candidate_readiness"),
    )
    args = parser.parse_args(argv)
    try:
        manifest = run_prospective_candidate_readiness(
            baseline_readiness=args.baseline_readiness,
            candidate_protocol=args.candidate_protocol,
            prospective_context=args.prospective_context,
            prospective_ticks=args.prospective_ticks,
            output_root=args.output_root,
            audit_id=args.audit_id,
        )
        report = _read_json(manifest.parent / "report.json")
    except (FileExistsError, KeyError, OSError, TypeError, ValueError, json.JSONDecodeError) as exc:
        print(f"prospective candidate readiness failed safely: {exc}", file=sys.stderr)
        return 2
    print(
        f"baseline_safe={report['baseline_safe_windows']} "
        f"prospective_safe={report['prospective_safe_windows']} "
        f"combined_safe={report['combined_safe_windows']}/"
        f"{report['minimum_required_windows']} "
        f"remaining={report['remaining_safe_windows']}"
    )
    print(
        f"decision={report['decision']} future_outcomes=False pnl=False "
        "training=False orders=False"
    )
    print(f"wrote prospective candidate readiness {manifest.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
