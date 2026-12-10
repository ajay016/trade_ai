"""Build and audit locked paired XAUUSD M1 path-screening targets."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Iterable, Sequence

from trading_app.data_storage.derived_bars import (
    discover_m1_chunk_manifests,
    load_verified_m1_chunk,
)
from trading_app.data_storage.hybrid_ablation_protocols import (
    load_hybrid_ablation_protocol,
)
from trading_app.data_storage.hybrid_ablation_targets import (
    write_hybrid_ablation_target_dataset,
)
from trading_app.data_storage.hybrid_features import (
    iter_verified_paired_hybrid_rows,
    load_paired_hybrid_feature_dataset,
)
from trading_app.research.hybrid_ablation_targets import (
    HybridTargetStats,
    generate_hybrid_ablation_target_rows,
)
from trading_app.schemas import MarketBar


def build_hybrid_ablation_target_dataset(
    *,
    protocol_path: Path,
    feature_dataset: Path,
    m1_source: Path,
    dataset_id: str,
    output_root: Path,
) -> Path:
    """Verify locked inputs, build shared targets, and stop before training."""

    protocol = load_hybrid_ablation_protocol(protocol_path)
    feature_manifest = load_paired_hybrid_feature_dataset(feature_dataset)
    feature_root = _root(feature_dataset)
    protocol_root = _root(protocol_path)
    m1_request = _load(m1_source / "request.json")
    manifests = discover_m1_chunk_manifests(m1_source)
    point, tick_size, manifest_hashes = _validate_sources(
        protocol=protocol,
        feature_manifest=feature_manifest,
        feature_root=feature_root,
        m1_request=m1_request,
        m1_source=m1_source,
        manifests=manifests,
    )
    stats = HybridTargetStats()
    rows = generate_hybrid_ablation_target_rows(
        feature_rows=iter_verified_paired_hybrid_rows(feature_root),
        bars=_iter_verified_m1(manifests),
        protocol=protocol,
        tick_size=tick_size,
        point=point,
        stats=stats,
    )
    request = {
        "source": "xauusd_paired_m1_path_screening_target_dataset",
        "dataset_id": dataset_id,
        "protocol": str(protocol_root),
        "protocol_sha256": protocol["protocol_sha256"],
        "protocol_manifest_sha256": _sha256(protocol_root / "manifest.json"),
        "feature_dataset": str(feature_root),
        "feature_manifest_sha256": _sha256(feature_root / "manifest.json"),
        "m1_source": str(m1_source),
        "m1_request_sha256": _sha256(m1_source / "request.json"),
        "m1_chunk_manifest_sha256": manifest_hashes,
        "point": point,
        "tick_size": tick_size,
        "checkpoint_selection": "UTC_MINUTE_DIVISIBLE_BY_5_AND_BASE_QUALITY_OK",
        "target_rows_shared_by_both_arms": True,
        "missing_path_policy": "CENSOR_WITHOUT_FILL_OR_INTERPOLATION",
        "scheduled_closure_policy": (
            "CHECKPOINT_AND_HORIZON_END_SHARE_ICMARKETS_BROKER_LOCAL_DATE"
        ),
        "development_targets_opened": True,
        "development_outcomes_opened": True,
        "test_opened": False,
        "holdout_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": False,
        "model_selected": False,
        "pnl_calculated": False,
        "trade_plan_created": False,
        "shadow_mode_activated": False,
        "orders_enabled": False,
    }
    return write_hybrid_ablation_target_dataset(
        output_root=output_root,
        dataset_id=dataset_id,
        request=request,
        rows=rows,
        protocol=protocol,
        stats=stats,
    )


def _validate_sources(
    *,
    protocol: dict[str, Any],
    feature_manifest: dict[str, Any],
    feature_root: Path,
    m1_request: dict[str, Any],
    m1_source: Path,
    manifests: Sequence[Path],
) -> tuple[float, float, dict[str, str]]:
    expected = protocol["feature_source"]
    if feature_root.resolve() != Path(str(expected["dataset"])).resolve():
        raise ValueError("feature dataset differs from the locked protocol")
    if _sha256(feature_root / "manifest.json") != expected["manifest_sha256"]:
        raise ValueError("locked hybrid feature manifest hash mismatch")
    if int(feature_manifest["row_count"]) != int(expected["row_count"]):
        raise ValueError("locked hybrid feature row count changed")
    chronology = protocol["chronology"]
    source_start = _datetime(m1_request["requested_start"])
    source_end = _datetime(m1_request["requested_end"])
    if source_start > _datetime(chronology["development_start"]):
        raise ValueError("M1 source starts after the locked development period")
    if source_end != _datetime(chronology["development_end_exclusive"]):
        raise ValueError("M1 source end differs from the locked development cutoff")
    for field, value in (
        ("broker_name", "ICMarkets"),
        ("broker_server", "ICMarkets-Demo"),
        ("account_type", "demo"),
        ("canonical_symbol", "XAUUSD"),
        ("broker_symbol", "XAUUSD"),
        ("timeframe", "M1"),
        ("history_time_offset_mode", "ICMARKETS_US_DST"),
    ):
        if m1_request.get(field) != value:
            raise ValueError(f"M1 target source {field} is not the locked IC Markets source")

    point: float | None = None
    tick_size: float | None = None
    hashes: dict[str, str] = {}
    for path in manifests:
        payload = _load(path)
        if payload.get("dataset_id") != m1_request.get("dataset_id"):
            raise ValueError("M1 chunk dataset ID differs from its request")
        for field in (
            "broker_name",
            "broker_server",
            "account_type",
            "canonical_symbol",
            "broker_symbol",
            "timeframe",
            "history_time_offset_mode",
        ):
            if payload.get(field) != m1_request.get(field):
                raise ValueError(f"M1 chunk {field} differs from its request")
        if payload.get("quality", {}).get("quality_state") != "OK":
            raise ValueError("M1 target source contains a non-OK chunk")
        specification = payload["symbol_specification"]
        current_point = float(specification["point"])
        current_tick = float(specification["tick_size"])
        point = current_point if point is None else point
        tick_size = current_tick if tick_size is None else tick_size
        if current_point != point or current_tick != tick_size:
            raise ValueError("M1 point or tick size changes between chunks")
        hashes[str(path.relative_to(m1_source))] = _sha256(path)
    if point is None or tick_size is None:
        raise ValueError("M1 target source contains no symbol specification")
    if point != 0.01 or tick_size != 0.01:
        raise ValueError("IC Markets XAUUSD point/tick size differs from 0.01")
    return point, tick_size, hashes


def _iter_verified_m1(manifests: Sequence[Path]) -> Iterable[MarketBar]:
    for manifest_path in manifests:
        _, rows = load_verified_m1_chunk(manifest_path)
        yield from rows


def _root(path: Path) -> Path:
    return path.parent if path.name == "manifest.json" else path


def _datetime(value: object):
    from datetime import UTC, datetime

    parsed = datetime.fromisoformat(str(value))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("M1 source boundary must be timezone-aware")
    return parsed.astimezone(UTC)


def _load(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"JSON object required: {path}")
    return value


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--features", type=Path, required=True)
    parser.add_argument("--m1-source", type=Path, required=True)
    parser.add_argument("--dataset-id", required=True)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("data/features/xauusd/hybrid_ablation_targets"),
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        manifest_path = build_hybrid_ablation_target_dataset(
            protocol_path=args.protocol,
            feature_dataset=args.features,
            m1_source=args.m1_source,
            dataset_id=args.dataset_id,
            output_root=args.output_root,
        )
        manifest = _load(manifest_path)
        quality = _load(manifest_path.parent / "quality_report.json")
    except (FileExistsError, KeyError, OSError, TypeError, ValueError) as error:
        print(f"hybrid ablation target dataset failed safely: {error}", file=sys.stderr)
        return 1
    print(
        f"wrote paired M1 targets {manifest_path.parent} rows={manifest['row_count']} "
        f"dates={manifest['trading_date_count']} status={manifest['status']}"
    )
    for horizon, row in quality["horizon_quality"].items():
        print(
            f"horizon={horizon}m complete={row['complete_paths']} "
            f"censored={row['censored_paths']} ratio={row['completeness_ratio']}"
        )
    print(
        "development_targets_opened=True test_opened=False holdout_opened=False "
        "prospective_outcomes_opened=False training=False pnl=False orders=False"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
