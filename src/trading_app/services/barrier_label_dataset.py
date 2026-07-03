"""Build XAUUSD first-barrier labels from verified M1 bars offline."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any, Iterable

from trading_app.config import Settings, load_settings
from trading_app.data_storage.barrier_labels import write_barrier_label_dataset
from trading_app.data_storage.derived_bars import (
    discover_m1_chunk_manifests,
    load_verified_m1_chunk,
)
from trading_app.research.barrier_labels import (
    DEFAULT_BARRIER_CANDIDATES,
    BarrierCandidate,
    generate_barrier_label_rows,
)
from trading_app.research.broker_profiles import (
    BrokerResearchProfile,
    research_profile_for,
    validate_declared_commission,
)
from trading_app.research.path_labels import LabelCostAssumptions, M1BarSeries
from trading_app.schemas import MarketBar


def build_barrier_label_dataset(
    settings: Settings,
    *,
    source_dataset: Path,
    dataset_id: str,
    candidates: tuple[BarrierCandidate, ...] = DEFAULT_BARRIER_CANDIDATES,
    slippage_points_per_side: Decimal = Decimal("1"),
    commission_per_lot_per_side: Decimal = Decimal("3.50"),
) -> Path:
    """Build first-barrier labels from immutable, verified native M1 bars."""

    profile = _validate_settings(settings)
    validate_declared_commission(profile, commission_per_lot_per_side)
    source_request_path = source_dataset / "request.json"
    if not source_request_path.is_file():
        raise ValueError(f"source request does not exist: {source_request_path}")
    source_request = json.loads(source_request_path.read_text(encoding="utf-8"))
    _validate_source(settings, source_request)
    manifests = discover_m1_chunk_manifests(source_dataset)
    specification = _consistent_specification(manifests)
    point = Decimal(str(specification["point"]))
    tick_size = Decimal(str(specification["tick_size"]))
    tick_value = Decimal(str(specification["tick_value"]))
    series = M1BarSeries.from_bars(
        _iter_verified_m1(manifests),
        tick_size=tick_size,
        point=point,
        gap_classifier=profile.gap_classifier,
    )
    costs = LabelCostAssumptions(
        point=point,
        tick_size=tick_size,
        tick_value_per_lot=tick_value,
        slippage_points_per_side=slippage_points_per_side,
        commission_per_lot_per_side=commission_per_lot_per_side,
    )
    request = {
        "source": "xauusd_m1_first_barrier_labels",
        "dataset_id": dataset_id,
        "source_dataset": source_dataset,
        "source_request_sha256": _sha256(source_request_path),
        "source_chunk_manifest_sha256": {
            str(path): _sha256(path)
            for path in manifests
        },
        "broker_name": settings.broker_name,
        "broker_server": settings.broker_server,
        "broker_symbol": settings.broker_symbol,
        "broker_research_profile": profile.profile_id,
        "account_pricing_type": profile.account_pricing_type,
        "account_pricing_provenance": (
            "SOURCE_REQUEST"
            if source_request.get("broker_pricing_type")
            else "OPERATOR_CONFIRMED_LEGACY_SOURCE"
        ),
        "scheduled_rollover_policy": profile.scheduled_rollover_policy,
        "checkpoint_rule": "AFTER_COMPLETED_M1_BAR",
        "entry_rule": "NEXT_CONTIGUOUS_M1_OPEN_EXECUTABLE_SIDE_APPROXIMATION",
        "candidates": [_candidate_record(candidate) for candidate in candidates],
        "point": str(point),
        "tick_size": str(tick_size),
        "tick_value_per_lot": str(tick_value),
        "slippage_points_per_side": str(slippage_points_per_side),
        "commission_per_lot_per_side": str(commission_per_lot_per_side),
        "label_limitations": [
            "BAR_BASED_SPREAD_AND_PATH_APPROXIMATION",
            "NO_TICK_ORDERING_INSIDE_M1",
            "AMBIGUOUS_SAME_BAR_WHEN_STOP_AND_TARGET_TOUCH_TOGETHER",
            "REQUIRES_LATER_TICK_LEVEL_CONFIRMATION",
        ],
        "orders_enabled": False,
        "ml_training_performed": False,
    }
    output_root = settings.data_dir / "normalized" / "mt5" / "xauusd" / "barrier_labels"
    return write_barrier_label_dataset(
        output_root=output_root,
        dataset_id=dataset_id,
        request=request,
        rows=generate_barrier_label_rows(
            series,
            costs=costs,
            candidates=candidates,
        ),
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build XAUUSD M1 first-barrier labels without training."
    )
    parser.add_argument("--env-file", default=".env")
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--dataset-id", required=True)
    parser.add_argument("--slippage-points-per-side", type=Decimal, default=Decimal("1"))
    parser.add_argument(
        "--commission-per-lot-per-side",
        type=Decimal,
        default=Decimal("3.50"),
    )
    args = parser.parse_args(argv)
    try:
        path = build_barrier_label_dataset(
            load_settings(args.env_file),
            source_dataset=args.source,
            dataset_id=args.dataset_id,
            slippage_points_per_side=args.slippage_points_per_side,
            commission_per_lot_per_side=args.commission_per_lot_per_side,
        )
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (FileExistsError, OSError, ValueError) as exc:
        print(f"barrier-label build failed safely: {exc}", file=sys.stderr)
        return 2
    print(_format_results(manifest))
    print(f"wrote barrier-label dataset {path.parent}")
    return 0


def _iter_verified_m1(manifests: tuple[Path, ...]) -> Iterable[MarketBar]:
    for manifest in manifests:
        _, rows = load_verified_m1_chunk(manifest)
        yield from rows


def _consistent_specification(manifests: tuple[Path, ...]) -> dict[str, Any]:
    expected = None
    for path in manifests:
        payload = json.loads(path.read_text(encoding="utf-8"))
        specification = payload["symbol_specification"]
        selected = {
            key: specification[key]
            for key in ("point", "tick_size", "tick_value")
        }
        if expected is None:
            expected = selected
        elif selected != expected:
            raise ValueError("source symbol point/tick size/tick value changed")
    if expected is None:
        raise ValueError("source dataset has no symbol specification")
    return expected


def _validate_settings(settings: Settings) -> BrokerResearchProfile:
    if settings.account_type != "demo" or settings.canonical_symbol != "XAUUSD":
        raise ValueError("barrier-label build requires demo XAUUSD settings")
    return research_profile_for(settings)


def _validate_source(settings: Settings, request: dict[str, Any]) -> None:
    for field, expected in (
        ("broker_name", settings.broker_name),
        ("broker_server", settings.broker_server),
        ("broker_symbol", settings.broker_symbol),
        ("account_type", settings.account_type),
        ("canonical_symbol", settings.canonical_symbol),
        ("timeframe", "M1"),
        ("history_time_offset_mode", settings.mt5_history_offset_mode.value),
        ("history_time_offset_hours", settings.mt5_history_time_offset_hours),
    ):
        if request.get(field) != expected:
            raise ValueError(f"source dataset {field} does not match active settings")


def _candidate_record(candidate: BarrierCandidate) -> dict[str, object]:
    return {
        "candidate_id": candidate.candidate_id,
        "lookback_minutes": candidate.lookback_minutes,
        "stop_range_multiplier": str(candidate.stop_range_multiplier),
        "target_range_multiplier": str(candidate.target_range_multiplier),
        "max_horizon_minutes": candidate.max_horizon_minutes,
        "minimum_distance_ticks": candidate.minimum_distance_ticks,
    }


def _format_results(manifest: dict[str, Any]) -> str:
    counts = manifest["censor_counts"]
    return "\n".join(
        [
            "rows  complete  past_missing  entry_missing  future_gap  market_closed  end_data",
            "----  --------  ------------  -------------  ----------  -------------  --------",
            (
                f"{manifest['row_count']:<4}  "
                f"{counts.get('COMPLETE', 0):<8}  "
                f"{counts.get('PAST_WINDOW_MISSING', 0):<12}  "
                f"{counts.get('ENTRY_MISSING', 0):<13}  "
                f"{counts.get('FUTURE_DATA_GAP', 0):<10}  "
                f"{counts.get('MARKET_CLOSED', 0):<13}  "
                f"{counts.get('END_OF_DATA', 0)}"
            ),
        ]
    )


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


if __name__ == "__main__":
    raise SystemExit(main())
