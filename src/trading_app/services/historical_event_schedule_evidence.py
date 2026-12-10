"""Collect official historical schedules and audit strict checkpoint coverage."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Callable, Iterator, Mapping, Sequence

from trading_app.data_storage.historical_event_schedule_evidence import (
    write_historical_event_schedule_evidence,
)
from trading_app.data_storage.historical_event_schedule_protocols import (
    load_historical_event_schedule_protocol,
)
from trading_app.data_storage.regime_adaptive_datasets import (
    load_regime_adaptive_dataset,
)
from trading_app.event_data.historical_schedules import (
    BlsHistoricalMonthlyAdapter,
    FomcHistoricalAnnouncementAdapter,
    HistoricalScheduleGateway,
    Transport,
)
from trading_app.research.historical_event_schedule_coverage import (
    audit_historical_schedule_coverage,
)

DEFAULT_PROTOCOL = Path(
    "data/research_protocols/xauusd/historical_event_schedule/"
    "icmarkets-xauusd-historical-event-schedule-v1-20260801-01"
)
DEFAULT_OUTPUT_ROOT = Path("data/research/xauusd/historical_event_schedule_evidence")

Clock = Callable[[], datetime]

_EVIDENCE_FLAGS = {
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


def collect_historical_event_schedule_evidence(
    *,
    protocol_path: Path,
    audit_id: str,
    output_root: Path = DEFAULT_OUTPUT_ROOT,
    timeout_seconds: float = 30.0,
    transport: Transport | None = None,
    clock: Clock | None = None,
) -> Path:
    """Collect only sources frozen by the protocol, then measure usable coverage."""

    protocol_root = protocol_path if protocol_path.is_dir() else protocol_path.parent
    protocol = load_historical_event_schedule_protocol(protocol_root)
    adapter_root = Path(str(protocol["blocked_adapter"]))
    adapter_manifest = load_regime_adaptive_dataset(adapter_root)
    _verify_bound_adapter(protocol, adapter_root, adapter_manifest)
    annotation_record = adapter_manifest["files"]["checkpoint_annotations"]
    annotation_rows = list(
        _read_jsonl_gzip(adapter_root / str(annotation_record["path"]))
    )
    if len(annotation_rows) != int(annotation_record["row_count"]):
        raise ValueError("blocked adapter annotation row count changed")

    gateway = HistoricalScheduleGateway(
        transport=transport,
        clock=clock,
        timeout_seconds=timeout_seconds,
    )
    source_rules = protocol["source_evidence_rules"]
    fed_rule = source_rules["FEDERAL_RESERVE_OFFICIAL"]
    fed_page = gateway.collect(
        source_id="FEDERAL_RESERVE_OFFICIAL",
        source_url=str(fed_rule["schedule_announcement_url"]),
    )
    fomc = FomcHistoricalAnnouncementAdapter().parse(
        fed_page,
        expected_published_at=_aware(str(fed_rule["official_published_at"])),
    )

    first = _aware(str(protocol["source_first_time"]))
    last = _aware(str(protocol["source_last_time"]))
    months = _months_inclusive(first, last)
    bls_rule = source_rules["BLS_OFFICIAL"]
    template = str(bls_rule["historical_page_template"])
    pages: list[tuple[str, Any]] = [("fomc_schedule_2026.html", fed_page)]
    bls_months = []
    for year, month in months:
        url = template.format(year=year, month=month)
        page = gateway.collect(source_id="BLS_OFFICIAL", source_url=url)
        evidence = BlsHistoricalMonthlyAdapter().parse(
            page,
            expected_year=year,
            expected_month=month,
        )
        pages.append((f"bls_{year}_{month:02d}.html", page))
        bls_months.append(evidence)

    events = [event for month in bls_months for event in month.events]
    events.extend(fomc.meetings)
    normalized_events = [
        {
            "schema_version": 1,
            "source": "xauusd_historical_schedule_event",
            "record_type": "HISTORICAL_SCHEDULE_EVENT",
            **event.to_dict(),
        }
        for event in sorted(events, key=lambda item: (item.scheduled_at, item.event_id))
    ]
    coverage_rows, coverage_report = audit_historical_schedule_coverage(
        annotation_rows=annotation_rows,
        bls_months=bls_months,
        fomc=fomc,
    )
    request = {
        "schema_version": 1,
        "source": "xauusd_historical_event_schedule_evidence_request",
        "audit_id": audit_id,
        "created_at": (clock() if clock else datetime.now(UTC)).astimezone(UTC).isoformat(),
        "protocol": str(protocol_root),
        "protocol_manifest_sha256": _sha256(protocol_root / "manifest.json"),
        "protocol_sha256": protocol["protocol_sha256"],
        "blocked_adapter": str(adapter_root),
        "blocked_adapter_manifest_sha256": _sha256(adapter_root / "manifest.json"),
        "source_months": [f"{year:04d}-{month:02d}" for year, month in months],
        "official_page_count": len(pages),
        **_EVIDENCE_FLAGS,
    }
    report = {
        "schema_version": 1,
        "source": "xauusd_historical_event_schedule_evidence_report",
        "audit_id": audit_id,
        "protocol_id": protocol["protocol_id"],
        "blocked_adapter_dataset_id": adapter_manifest["dataset_id"],
        "official_page_count": len(pages),
        "normalized_event_count": len(normalized_events),
        **coverage_report,
        **_EVIDENCE_FLAGS,
    }
    return write_historical_event_schedule_evidence(
        output_root=output_root,
        audit_id=audit_id,
        request=request,
        pages=pages,
        normalized_events=normalized_events,
        coverage_rows=coverage_rows,
        report=report,
    )


def _verify_bound_adapter(
    protocol: Mapping[str, Any],
    adapter_root: Path,
    manifest: Mapping[str, Any],
) -> None:
    if _sha256(adapter_root / "manifest.json") != protocol[
        "blocked_adapter_manifest_sha256"
    ]:
        raise ValueError("blocked adapter manifest does not match locked protocol")
    quality_record = manifest["files"]["quality_report"]
    quality_path = adapter_root / str(quality_record["path"])
    if _sha256(quality_path) != protocol["blocked_adapter_quality_sha256"]:
        raise ValueError("blocked adapter quality does not match locked protocol")
    quality = _load(quality_path)
    blocked = protocol["blocked_counts"]
    if int(quality["usable_chronology_annotations"]) != int(
        blocked["usable_chronology_annotations"]
    ):
        raise ValueError("blocked adapter usable count does not match protocol")
    if int(quality["event_context_unknown_annotations"]) != int(
        blocked["event_context_unknown_annotations"]
    ):
        raise ValueError("blocked adapter unknown count does not match protocol")


def _months_inclusive(first: datetime, last: datetime) -> list[tuple[int, int]]:
    year, month = first.year, first.month
    months: list[tuple[int, int]] = []
    while (year, month) <= (last.year, last.month):
        months.append((year, month))
        month += 1
        if month == 13:
            year += 1
            month = 1
    return months


def _read_jsonl_gzip(path: Path) -> Iterator[dict[str, Any]]:
    with gzip.open(path, mode="rt", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                value = json.loads(line)
                if not isinstance(value, dict):
                    raise ValueError("checkpoint annotation must be a JSON object")
                yield value


def _aware(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("historical schedule timestamp must be timezone-aware")
    return parsed.astimezone(UTC)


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


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit-id", required=True)
    parser.add_argument("--protocol", type=Path, default=DEFAULT_PROTOCOL)
    parser.add_argument("--output-root", type=Path, default=DEFAULT_OUTPUT_ROOT)
    parser.add_argument("--timeout-seconds", type=float, default=30.0)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        manifest = collect_historical_event_schedule_evidence(
            protocol_path=args.protocol,
            audit_id=args.audit_id,
            output_root=args.output_root,
            timeout_seconds=args.timeout_seconds,
        )
        report = _load(manifest.parent / "report.json")
    except (
        FileExistsError,
        KeyError,
        OSError,
        TypeError,
        ValueError,
        json.JSONDecodeError,
    ) as error:
        print(f"historical schedule evidence failed safely: {error}", file=sys.stderr)
        return 2
    print(f"status={report['interpretation']['status']}")
    print(
        f"checkpoints={report['checkpoint_rows']} "
        f"in_fold={report['in_fold_annotation_rows']} "
        f"known={report['strict_known_in_fold_annotations']} "
        f"normal={report['strict_normal_in_fold_annotations']} "
        f"lockout={report['event_lockout_in_fold_annotations']} "
        f"unknown={report['strict_unknown_in_fold_annotations']}"
    )
    print(f"known_fraction={report['strict_known_fraction']}")
    print(
        "network=True payloads=True annotations=True prices=False outcomes=False "
        "test=False holdout=False prospective=False training=False pnl=False "
        "mt5=False orders=False"
    )
    print(f"next_action={report['interpretation']['next_action']}")
    print(f"wrote historical schedule evidence {manifest.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
