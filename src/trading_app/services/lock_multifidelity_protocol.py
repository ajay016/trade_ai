"""Verify research sources and lock the prospective XAUUSD multi-fidelity protocol."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Callable, Mapping

from trading_app.data_storage.lifecycle_protocols import load_position_lifecycle_protocol
from trading_app.data_storage.multifidelity_protocols import write_multifidelity_protocol
from trading_app.data_storage.tick_history import verify_existing_chunk
from trading_app.research.multifidelity_protocol import build_multifidelity_protocol

Clock = Callable[[], datetime]


def lock_multifidelity_protocol(
    *,
    m1_dataset: Path,
    tick_dataset: Path,
    fidelity_report: Path,
    correction_dataset: Path,
    retired_protocol: Path,
    protocol_id: str,
    prospective_holdout_start: datetime,
    output_root: Path,
    clock: Clock | None = None,
) -> Path:
    """Hash every source and lock a new boundary without reading future labels."""

    m1 = _m1_inventory(m1_dataset)
    ticks = _tick_inventory(tick_dataset)
    fidelity = _fidelity_inventory(fidelity_report, tick_dataset=tick_dataset)
    correction = _correction_inventory(correction_dataset)
    retired = _retired_protocol_inventory(retired_protocol)
    _validate_common_provenance(m1, ticks)
    created_at = (clock or (lambda: datetime.now(UTC)))()
    protocol = build_multifidelity_protocol(
        protocol_id=protocol_id,
        created_at=created_at,
        prospective_holdout_start=prospective_holdout_start,
        m1_inventory=m1,
        tick_inventory=ticks,
        fidelity_inventory=fidelity,
        correction_inventory=correction,
        retired_protocol_inventory=retired,
    )
    return write_multifidelity_protocol(output_root=output_root, protocol=protocol)


def _m1_inventory(root: Path) -> dict[str, Any]:
    request_path = root / "request.json"
    request = _read_json(request_path)
    if request.get("source") != "mt5_bar_history" or request.get("timeframe") != "M1":
        raise ValueError("unsupported M1 source")
    manifests = sorted((root / "chunks").glob("*/manifest.json"))
    if not manifests:
        raise ValueError("M1 source has no chunks")
    bar_count = 0
    manifest_hashes: list[str] = []
    for manifest_path in manifests:
        manifest = _read_json(manifest_path)
        if manifest.get("quality", {}).get("quality_state") != "OK":
            raise ValueError(f"M1 source chunk is not quality=OK: {manifest_path}")
        bars_path = manifest_path.parent / str(manifest["files"]["bars"])
        if _sha256(bars_path) != manifest["files"]["bars_sha256"]:
            raise ValueError(f"M1 source data hash mismatch: {bars_path}")
        bar_count += int(manifest["quality"]["bar_count"])
        manifest_hashes.append(_sha256(manifest_path))
    return {
        "path": str(root),
        "dataset_id": str(request["dataset_id"]),
        "request_sha256": _sha256(request_path),
        "manifest_set_sha256": _set_hash(manifest_hashes),
        "chunk_count": len(manifests),
        "bar_count": bar_count,
        "requested_start": str(request["requested_start"]),
        "requested_end": str(request["requested_end"]),
        "broker_name": str(request["broker_name"]),
        "broker_server": str(request["broker_server"]),
        "broker_symbol": str(request["broker_symbol"]),
        "broker_pricing_type": str(request["broker_pricing_type"]),
        "role": "BID_PRICE_FEATURE_HISTORY",
    }


def _tick_inventory(root: Path) -> dict[str, Any]:
    request_path = root / "request.json"
    request = _verified_content_json(request_path, "tick request")
    manifests = sorted((root / "chunks").glob("*/manifest.json"))
    if not manifests:
        raise ValueError("tick source has no chunks")
    tick_count = 0
    manifest_hashes: list[str] = []
    for manifest_path in manifests:
        quality = verify_existing_chunk(manifest_path)
        tick_count += quality.tick_count
        manifest_hashes.append(_sha256(manifest_path))
    return {
        "path": str(root),
        "dataset_id": str(request["dataset_id"]),
        "request_sha256": _sha256(request_path),
        "content_sha256": str(request["content_sha256"]),
        "manifest_set_sha256": _set_hash(manifest_hashes),
        "chunk_count": len(manifests),
        "tick_count": tick_count,
        "requested_start": str(request["requested_start"]),
        "requested_end": str(request["requested_end"]),
        "broker_name": str(request["broker_name"]),
        "broker_server": str(request["broker_server"]),
        "broker_symbol": str(request["broker_symbol"]),
        "broker_pricing_type": str(request["broker_pricing_type"]),
        "tick_time_rule": str(request["tick_time_rule"]),
        "role": "EXECUTABLE_LABEL_TRUTH",
    }


def _fidelity_inventory(path: Path, *, tick_dataset: Path) -> dict[str, Any]:
    report = _verified_content_json(path, "fidelity report")
    if Path(str(report["tick_dataset"])).resolve() != tick_dataset.resolve():
        raise ValueError("fidelity report used a different tick dataset")
    if report.get("holdout_opened") or report.get("orders_enabled"):
        raise ValueError("fidelity report safety flags are invalid")
    return {
        "path": str(path),
        "sha256": _sha256(path),
        "content_sha256": str(report["content_sha256"]),
        "bid_ohlc_field_match_rate": report["minute_fidelity"][
            "bid_ohlc_field_match_rate"
        ],
        "ask_ohlc_field_match_rate": report["minute_fidelity"][
            "ask_ohlc_field_match_rate"
        ],
        "bar_spread_understatement_rate": report["minute_fidelity"][
            "bar_spread_understatement_rate"
        ],
        "role": "DATA_ROLE_JUSTIFICATION",
    }


def _correction_inventory(root: Path) -> dict[str, Any]:
    request_path, report_path, manifest_path = (
        root / "request.json",
        root / "report.json",
        root / "manifest.json",
    )
    request, report, manifest = (
        _read_json(request_path),
        _read_json(report_path),
        _read_json(manifest_path),
    )
    if _sha256(request_path) != manifest["request_sha256"]:
        raise ValueError("correction request hash mismatch")
    if _sha256(report_path) != manifest["report_sha256"]:
        raise ValueError("correction report hash mismatch")
    for record in manifest["files"].values():
        if _sha256(root / str(record["path"])) != record["sha256"]:
            raise ValueError("correction data hash mismatch")
    for flag in ("holdout_opened", "ml_training_performed", "orders_enabled"):
        if manifest.get(flag) is not False:
            raise ValueError(f"unsafe correction flag: {flag}")
    return {
        "path": str(root),
        "dataset_id": str(manifest["dataset_id"]),
        "manifest_sha256": _sha256(manifest_path),
        "request_sha256": _sha256(request_path),
        "report_sha256": _sha256(report_path),
        "development_start": str(request["development_start"]),
        "development_end_exclusive": str(request["development_end_exclusive"]),
        "barrier_row_count": int(report["barrier_comparison"]["row_count"]),
        "lifecycle_row_count": int(report["lifecycle_comparison"]["row_count"]),
        "role": "LEGACY_LABEL_BIAS_MEASUREMENT",
    }


def _retired_protocol_inventory(path: Path) -> dict[str, Any]:
    protocol = load_position_lifecycle_protocol(path)
    root = path if path.is_dir() else path.parent
    if protocol.get("holdout_file_opened") is not False:
        raise ValueError("retired protocol HOLDOUT was not sealed")
    return {
        "path": str(root),
        "protocol_id": str(protocol["protocol_id"]),
        "protocol_sha256": str(protocol["protocol_sha256"]),
        "manifest_sha256": _sha256(root / "manifest.json"),
        "previous_holdout_start": str(protocol["holdout_start"]),
        "status_under_generation_two": "RETIRED_REJECTED_NOT_PROMOTION_ELIGIBLE",
    }


def _validate_common_provenance(
    m1: Mapping[str, Any], ticks: Mapping[str, Any]
) -> None:
    for field in ("broker_name", "broker_server", "broker_symbol", "broker_pricing_type"):
        if m1[field] != ticks[field]:
            raise ValueError(f"M1/tick {field} provenance differs")
    if m1["broker_name"] != "ICMarkets" or m1["broker_symbol"] != "XAUUSD":
        raise ValueError("protocol is restricted to ICMarkets XAUUSD")
    if m1["broker_pricing_type"] != "STANDARD":
        raise ValueError("protocol requires ICMarkets Standard pricing")
    if ticks["tick_time_rule"] != "BROKER_SEASONAL_OFFSET":
        raise ValueError("tick source lacks the approved timestamp rule")


def _verified_content_json(path: Path, label: str) -> dict[str, Any]:
    payload = _read_json(path)
    expected = payload.pop("content_sha256", None)
    if expected != _content_hash(payload):
        raise ValueError(f"{label} content hash mismatch")
    payload["content_sha256"] = expected
    return payload


def _read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"JSON root must be an object: {path}")
    return value


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _set_hash(values: list[str]) -> str:
    return hashlib.sha256("\n".join(sorted(values)).encode()).hexdigest()


def _content_hash(payload: Mapping[str, Any]) -> str:
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def _parse_time(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise argparse.ArgumentTypeError("timestamp must include a UTC offset")
    return parsed.astimezone(UTC)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--m1", type=Path, required=True)
    parser.add_argument("--ticks", type=Path, required=True)
    parser.add_argument("--fidelity-report", type=Path, required=True)
    parser.add_argument("--correction-dataset", type=Path, required=True)
    parser.add_argument("--retired-protocol", type=Path, required=True)
    parser.add_argument("--protocol-id", required=True)
    parser.add_argument("--prospective-holdout-start", type=_parse_time, required=True)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("data/research_protocols/xauusd/multifidelity"),
    )
    args = parser.parse_args(argv)
    try:
        manifest_path = lock_multifidelity_protocol(
            m1_dataset=args.m1,
            tick_dataset=args.ticks,
            fidelity_report=args.fidelity_report,
            correction_dataset=args.correction_dataset,
            retired_protocol=args.retired_protocol,
            protocol_id=args.protocol_id,
            prospective_holdout_start=args.prospective_holdout_start,
            output_root=args.output_root,
        )
        protocol = _read_json(manifest_path.parent / "protocol.json")
    except (FileExistsError, KeyError, OSError, TypeError, ValueError) as exc:
        print(f"multi-fidelity protocol lock failed safely: {exc}", file=sys.stderr)
        return 2
    print(
        f"locked multi-fidelity protocol id={protocol['protocol_id']} "
        f"development_end={protocol['chronology']['development_end_exclusive']} "
        f"holdout_start={protocol['prospective_holdout']['start']}"
    )
    print("m1_role=features tick_role=labels holdout_opened=False training=False orders=False")
    print(f"wrote multi-fidelity protocol {manifest_path.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
