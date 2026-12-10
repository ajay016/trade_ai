"""Build XAUUSD multi-timeframe context features from verified M1 history."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any, Iterable

from trading_app.config import Settings, load_settings
from trading_app.data_storage.derived_bars import (
    discover_m1_chunk_manifests,
    load_verified_m1_chunk,
)
from trading_app.data_storage.features import write_feature_dataset
from trading_app.research.broker_profiles import BrokerResearchProfile, research_profile_for
from trading_app.research.multitimeframe_context import (
    DEFAULT_CONTEXT_FEATURE_VERSION,
    DEFAULT_CONTEXT_TIMEFRAMES,
    MultiTimeframeSeries,
    context_feature_names,
    generate_multitimeframe_context_rows,
)
from trading_app.schemas import MarketBar


def build_multitimeframe_context_dataset(
    settings: Settings,
    *,
    source_dataset: Path,
    dataset_id: str,
    timeframes: tuple[str, ...] = DEFAULT_CONTEXT_TIMEFRAMES,
) -> Path:
    """Build immutable context rows without labels, model training, or trading."""

    profile = _validate_settings(settings)
    source_request_path = source_dataset / "request.json"
    if not source_request_path.is_file():
        raise ValueError(f"source request does not exist: {source_request_path}")
    source_request = json.loads(source_request_path.read_text(encoding="utf-8"))
    _validate_source(settings, source_request)
    manifests = discover_m1_chunk_manifests(source_dataset)
    specification = _consistent_specification(manifests)
    point = Decimal(str(specification["point"]))
    tick_size = Decimal(str(specification["tick_size"]))
    series = MultiTimeframeSeries.from_bars(
        _iter_verified_m1(manifests),
        tick_size=tick_size,
        point=point,
    )
    selected_timeframes = tuple(value.strip().upper() for value in timeframes)
    selected_names = context_feature_names(selected_timeframes)
    request = {
        "source": "xauusd_multitimeframe_context",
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
        "checkpoint_rule": "AFTER_COMPLETED_M1_BAR",
        "feature_version": DEFAULT_CONTEXT_FEATURE_VERSION,
        "context_timeframes": list(selected_timeframes),
        "feature_names": list(selected_names),
        "point": str(point),
        "tick_size": str(tick_size),
        "feature_limitations": [
            "BROKER_M1_HISTORY_DERIVED_CONTEXT",
            "NO_SIGNAL_LABELS",
            "NO_MODEL_TRAINING",
            "NO_ORDER_EXECUTION",
            "NO_NEWS_CONTEXT_IN_THIS_DATASET",
        ],
        "holdout_opened": False,
        "ml_training_performed": False,
        "orders_enabled": False,
    }
    output_root = settings.data_dir / "features" / "xauusd" / "multitimeframe_context"
    return write_feature_dataset(
        output_root=output_root,
        dataset_id=dataset_id,
        request=request,
        rows=generate_multitimeframe_context_rows(
            series,
            timeframes=selected_timeframes,
            local_offset_resolver=profile.local_offset_resolver,
        ),
        feature_names=selected_names,
        source="xauusd_multitimeframe_context",
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build XAUUSD M1/M5/M15/M30/H1/H4/D1 context features."
    )
    parser.add_argument("--env-file", default=".env")
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--dataset-id", required=True)
    parser.add_argument(
        "--timeframes",
        default=",".join(DEFAULT_CONTEXT_TIMEFRAMES),
        help="comma-separated M5,M15,M30,H1,H4,D1",
    )
    args = parser.parse_args(argv)
    try:
        path = build_multitimeframe_context_dataset(
            load_settings(args.env_file),
            source_dataset=args.source,
            dataset_id=args.dataset_id,
            timeframes=tuple(
                value.strip()
                for value in args.timeframes.split(",")
                if value.strip()
            ),
        )
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (FileExistsError, OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"multi-timeframe context build failed safely: {exc}", file=sys.stderr)
        return 2
    print(_format_results(manifest))
    print(f"wrote multi-timeframe context dataset {path.parent}")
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
            for key in ("point", "tick_size")
        }
        if expected is None:
            expected = selected
        elif selected != expected:
            raise ValueError("source symbol point/tick size changed")
    if expected is None:
        raise ValueError("source dataset has no symbol specification")
    return expected


def _validate_settings(settings: Settings) -> BrokerResearchProfile:
    if settings.account_type != "demo" or settings.canonical_symbol != "XAUUSD":
        raise ValueError("multi-timeframe context build requires demo XAUUSD settings")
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


def _format_results(manifest: dict[str, Any]) -> str:
    files = manifest["files"]["features"]
    counts = manifest["quality_counts"]
    return "\n".join(
        [
            "rows  ok  degraded  features  first  last  compressed_bytes",
            "----  --  --------  --------  -----  ----  ----------------",
            (
                f"{manifest['row_count']:<4}  {counts.get('OK', 0):<2}  "
                f"{counts.get('DEGRADED', 0):<8}  "
                f"{len(manifest['feature_names']):<8}  "
                f"{manifest['first_checkpoint_time']}  "
                f"{manifest['last_checkpoint_time']}  "
                f"{files['compressed_bytes']}"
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
