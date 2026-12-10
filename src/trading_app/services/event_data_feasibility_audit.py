"""Audit zero-paid XAUUSD event-data feasibility without downloading events."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, Sequence

from trading_app.data_storage.event_data_feasibility import (
    write_event_data_feasibility,
)
from trading_app.data_storage.macro_snapshots import load_macro_snapshot
from trading_app.event_data.schemas import (
    xauusd_event_field_contract,
    xauusd_official_event_sources,
)
from trading_app.research.event_data_feasibility import (
    build_event_data_feasibility_report,
)

_FALSE_FLAGS = {
    "network_requests_performed": False,
    "source_payloads_downloaded": False,
    "holdout_opened": False,
    "prospective_outcomes_opened": False,
    "ml_training_performed": False,
    "pnl_calculated": False,
    "orders_enabled": False,
}


def run_event_data_feasibility_audit(
    *,
    audit_id: str,
    reviewed_on: date,
    macro_snapshot: Path | None,
    output_root: Path = Path("data/research/xauusd/event_data_feasibility"),
) -> Path:
    """Verify existing macro evidence and freeze the source/field contract."""

    sources = xauusd_official_event_sources(reviewed_on)
    fields = xauusd_event_field_contract()
    macro_evidence = _macro_evidence(macro_snapshot)
    report = build_event_data_feasibility_report(
        audit_id=audit_id,
        sources=sources,
        fields=fields,
        existing_macro_evidence=macro_evidence,
    )
    request = {
        "schema_version": 1,
        "source": "xauusd_event_data_feasibility_request",
        "audit_id": audit_id,
        "reviewed_on": reviewed_on.isoformat(),
        "created_at": datetime.now(UTC).isoformat(),
        "canonical_symbol": "XAUUSD",
        "blueprint_reference": (
            "docs/trading_system_blueprint.tex:"
            "free-first-data-plan-and-macroeconomic-releases"
        ),
        "source_definition_count": len(sources),
        "field_requirement_count": len(fields),
        "macro_snapshot": str(macro_snapshot) if macro_snapshot else None,
        "macro_manifest_sha256": macro_evidence.get("manifest_sha256"),
        "paid_data_used": False,
        "consensus_provider_configured": False,
        **_FALSE_FLAGS,
    }
    return write_event_data_feasibility(
        output_root=output_root,
        audit_id=audit_id,
        request=request,
        report=report,
    )


def _macro_evidence(snapshot: Path | None) -> dict[str, Any]:
    if snapshot is None:
        return {
            "present": False,
            "purpose": "NO_LOCAL_VINTAGE_MACRO_EVIDENCE_SUPPLIED",
            "event_schedule_capability": False,
            "consensus_capability": False,
        }
    observations, manifest = load_macro_snapshot(snapshot)
    request = json.loads(
        (
            snapshot / str(manifest["files"]["request"]["path"])
        ).read_text(encoding="utf-8")
    )
    if manifest.get("ml_training_performed") is not False:
        raise ValueError("macro evidence has unsafe training state")
    if manifest.get("holdout_file_opened") is not False:
        raise ValueError("macro evidence opened holdout")
    return {
        "present": True,
        "path": str(snapshot),
        "manifest_sha256": _sha256(snapshot / "manifest.json"),
        "collection_id": manifest["collection_id"],
        "observation_count": len(observations),
        "series_ids": sorted({item.series_id for item in observations}),
        "availability_bases": sorted(
            {item.availability_basis.value for item in observations}
        ),
        "vintage_aware": request.get("source") == "official_fred_alfred_api_v1",
        "safe_for_asof_level_features": True,
        "event_schedule_capability": False,
        "exact_release_arrival_capability": False,
        "consensus_capability": False,
        "interpretation": (
            "SAFE_FOR_SLOW_ASOF_LEVELS_NOT_A_LOW_LATENCY_EVENT_CALENDAR"
        ),
    }


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit-id", required=True)
    parser.add_argument("--reviewed-on", type=date.fromisoformat, required=True)
    parser.add_argument(
        "--macro-snapshot",
        type=Path,
        default=Path(
            "data/raw/macro/fred_vintages/"
            "fred-xauusd-vintages-20260703-01"
        ),
    )
    parser.add_argument(
        "--without-macro-snapshot",
        action="store_true",
        help="Audit source feasibility without existing local FRED evidence",
    )
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("data/research/xauusd/event_data_feasibility"),
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    snapshot = None if args.without_macro_snapshot else args.macro_snapshot
    try:
        manifest_path = run_event_data_feasibility_audit(
            audit_id=args.audit_id,
            reviewed_on=args.reviewed_on,
            macro_snapshot=snapshot,
            output_root=args.output_root,
        )
        report = json.loads(
            (manifest_path.parent / "report.json").read_text(encoding="utf-8")
        )
    except (OSError, ValueError, FileExistsError, KeyError) as error:
        print(f"event-data feasibility audit failed safely: {error}", file=sys.stderr)
        return 1
    print(f"status={report['interpretation']['status']}")
    print(
        "historical_lockout="
        f"{report['feasibility']['historical_event_lockout']} "
        "historical_actuals="
        f"{report['feasibility']['historical_actual_and_prior']}"
    )
    print(
        "historical_arrival="
        f"{report['feasibility']['historical_exact_system_arrival']} "
        "consensus="
        f"{report['feasibility']['historical_consensus_surprise']} "
        "prospective="
        f"{report['feasibility']['prospective_official_collection']}"
    )
    print(
        "network=False holdout=False prospective_outcomes=False "
        "training=False pnl=False orders=False"
    )
    print(f"wrote event-data feasibility audit {manifest_path.parent}")
    return 0


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


if __name__ == "__main__":
    raise SystemExit(main())
