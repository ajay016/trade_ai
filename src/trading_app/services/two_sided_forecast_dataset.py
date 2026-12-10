"""Build development-only multi-timeframe LONG/SHORT forecast targets."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any, Mapping

from trading_app.config import Settings, load_settings
from trading_app.data_storage.multifidelity_protocols import load_multifidelity_protocol
from trading_app.data_storage.two_sided_forecast_datasets import (
    write_two_sided_forecast_dataset,
)
from trading_app.research.two_sided_forecast_labels import (
    ForecastLabelConfig,
    WalkForwardFold,
    build_two_sided_forecast_row,
)
from trading_app.services.tick_correction_dataset import _load_quote_minutes


def build_two_sided_forecast_dataset(
    settings: Settings,
    *,
    protocol_path: Path,
    multitimeframe_context: Path,
    dataset_id: str,
    output_root: Path | None = None,
) -> Path:
    """Create labels from pre-HOLDOUT ticks; train no model and calculate no P&L."""

    protocol = load_multifidelity_protocol(protocol_path)
    _validate_settings(settings, protocol)
    context_request, context_manifest, context_file = _verified_context(
        multitimeframe_context
    )
    _validate_context(protocol, context_request, context_manifest)
    start = datetime.fromisoformat(str(protocol["chronology"]["tick_label_start"]))
    end = datetime.fromisoformat(
        str(protocol["chronology"]["development_end_exclusive"])
    )
    holdout_start = datetime.fromisoformat(
        str(protocol["chronology"]["prospective_holdout_start"])
    )
    if end > holdout_start:
        raise ValueError("development boundary crosses prospective HOLDOUT")

    contexts, context_counts = _load_context_rows(context_file, start=start, end=end)
    tick_source = Path(str(protocol["source_inventory"]["ticks"]["path"]))
    point = float(context_request["point"])
    tick_size = float(context_request["tick_size"])
    quotes, _tick_paths, tick_quality = _load_quote_minutes(
        tick_source, start=start, end=end, point=point
    )
    config = ForecastLabelConfig(
        tick_size=tick_size,
        slippage_ticks_per_side=point / tick_size,
        # The locked source is an ICMarkets Standard account, whose research
        # contract has no separate per-lot commission. Spread remains explicit.
        commission_ticks_per_side=0.0,
    )
    folds = _walk_forward_folds(protocol)
    rows: list[dict[str, Any]] = []
    build_counts: Counter[str] = Counter()
    outcome_counts: Counter[str] = Counter()
    for feature_row in contexts:
        row, reason = build_two_sided_forecast_row(
            feature_row, quotes=quotes, config=config, folds=folds
        )
        if row is None:
            build_counts[f"censored:{reason}"] += 1
            continue
        rows.append(row)
        build_counts["written"] += 1
        for horizon in config.horizons_minutes:
            key = str(horizon)
            long_positive = bool(row["long"]["horizons"][key]["positive_after_cost"])
            short_positive = bool(row["short"]["horizons"][key]["positive_after_cost"])
            state = (
                "BOTH_POSITIVE" if long_positive and short_positive
                else "LONG_ONLY_POSITIVE" if long_positive
                else "SHORT_ONLY_POSITIVE" if short_positive
                else "NEITHER_POSITIVE"
            )
            outcome_counts[f"{horizon}:{state}"] += 1

    if not rows:
        raise ValueError("no complete development paths produced forecast rows")
    protocol_root = protocol_path if protocol_path.is_dir() else protocol_path.parent
    request = {
        "schema_version": 1,
        "source": "xauusd_two_sided_tick_forecast_dataset",
        "dataset_id": dataset_id,
        "protocol": str(protocol_root),
        "protocol_manifest_sha256": _sha256(protocol_root / "manifest.json"),
        "protocol_sha256": protocol["protocol_sha256"],
        "multitimeframe_context": str(multitimeframe_context),
        "multitimeframe_manifest_sha256": _sha256(
            multitimeframe_context / "manifest.json"
        ),
        "tick_source": str(tick_source),
        "tick_request_sha256": _sha256(tick_source / "request.json"),
        "development_start": start.isoformat(),
        "development_end_exclusive": end.isoformat(),
        "prospective_holdout_start": holdout_start.isoformat(),
        "checkpoint_interval_minutes": 5,
        "forecast_horizons_minutes": list(config.horizons_minutes),
        "stop_range_multipliers": list(config.stop_range_multipliers),
        "entry_and_exit_sides": "LONG_ASK_TO_BID_SHORT_BID_TO_ASK",
        "slippage_ticks_per_side": config.slippage_ticks_per_side,
        "commission_ticks_per_side": config.commission_ticks_per_side,
        "direction_contract": "INDEPENDENT_LONG_AND_SHORT_TARGETS_THEN_ARBITRATION",
        "timeframe_alignment_mandatory": False,
        "label_limitations": [
            "DEVELOPMENT_ONLY_NOT_PROSPECTIVE_HOLDOUT",
            "OVERLAPPING_PATH_LABELS_ARE_NOT_PORTFOLIO_PNL",
            "HORIZON_CLOSE_TARGETS_DO_NOT_FORCE_FIXED_PROFIT_TAKING",
            "PROTECTIVE_STOP_PATHS_ARE_TARGETS_NOT_BROKER_ORDER_VALIDATION",
            "NO_MODEL_TRAINING",
            "NO_ORDER_EXECUTION",
        ],
        "holdout_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": False,
        "pnl_calculated": False,
        "orders_enabled": False,
    }
    report = {
        "schema_version": 1,
        "source": "xauusd_two_sided_tick_forecast_quality",
        "dataset_id": dataset_id,
        "context_counts": dict(sorted(context_counts.items())),
        "tick_quality": tick_quality,
        "build_counts": dict(sorted(build_counts.items())),
        "after_cost_outcome_counts": dict(sorted(outcome_counts.items())),
        "interpretation": {
            "status": "DEVELOPMENT_TARGETS_READY",
            "what_is_proven": "LONG_AND_SHORT_LABEL_PIPELINE_USES_EXECUTABLE_BID_ASK_PATHS",
            "what_is_not_proven": "NO_FORECAST_MODEL_OR_PROFITABILITY_RESULT_YET",
            "next_action": "TRAIN_SIMPLE_SIDE_SPECIFIC_WALK_FORWARD_BASELINES",
        },
        "holdout_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": False,
        "pnl_calculated": False,
        "orders_enabled": False,
    }
    root = output_root or settings.data_dir / "features" / "xauusd" / "two_sided_forecasts"
    return write_two_sided_forecast_dataset(
        output_root=root,
        dataset_id=dataset_id,
        request=request,
        quality_report=report,
        rows=rows,
    )


def _verified_context(root: Path) -> tuple[dict[str, Any], dict[str, Any], Path]:
    request = _read_json(root / "request.json")
    manifest = _read_json(root / "manifest.json")
    if _sha256(root / "request.json") != manifest["request_sha256"]:
        raise ValueError("multi-timeframe context request hash mismatch")
    record = manifest["files"]["features"]
    feature_path = root / str(record["path"])
    if _sha256(feature_path) != record["sha256"]:
        raise ValueError("multi-timeframe context feature hash mismatch")
    return request, manifest, feature_path


def _validate_settings(settings: Settings, protocol: Mapping[str, Any]) -> None:
    expected = (
        protocol["broker_name"], protocol["broker_server"], protocol["broker_symbol"]
    )
    actual = (settings.broker_name, settings.broker_server, settings.broker_symbol)
    if actual != expected or settings.account_type != "demo":
        raise ValueError("active settings differ from locked ICMarkets demo protocol")
    if protocol.get("account_pricing_type") != "STANDARD":
        raise ValueError("two-sided development build currently requires STANDARD pricing")


def _validate_context(
    protocol: Mapping[str, Any],
    request: Mapping[str, Any],
    manifest: Mapping[str, Any],
) -> None:
    for field in ("broker_name", "broker_server", "broker_symbol"):
        if request.get(field) != protocol.get(field):
            raise ValueError(f"multi-timeframe context {field} differs from protocol")
    expected_m1 = Path(str(protocol["source_inventory"]["m1"]["path"])).resolve()
    if Path(str(request.get("source_dataset"))).resolve() != expected_m1:
        raise ValueError("multi-timeframe context uses a different M1 source")
    if request.get("holdout_opened") is not False or request.get("orders_enabled") is not False:
        raise ValueError("multi-timeframe context has unsafe provenance flags")
    if manifest.get("source") != "xauusd_multitimeframe_context":
        raise ValueError("unexpected multi-timeframe context source")


def _load_context_rows(
    path: Path, *, start: datetime, end: datetime
) -> tuple[list[dict[str, Any]], Counter[str]]:
    rows: list[dict[str, Any]] = []
    counts: Counter[str] = Counter()
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            checkpoint = datetime.fromisoformat(str(row["checkpoint_time"]))
            if checkpoint < start:
                continue
            if checkpoint >= end:
                break
            if checkpoint.minute % 5:
                continue
            counts[f"quality:{row.get('quality_state')}"] += 1
            rows.append(row)
    if not rows:
        raise ValueError("no five-minute context rows overlap development")
    counts["selected"] = len(rows)
    return rows, counts


def _walk_forward_folds(protocol: Mapping[str, Any]) -> tuple[WalkForwardFold, ...]:
    windows = protocol["development_validation"]["walk_forward_validation_windows"]
    return tuple(
        WalkForwardFold(
            fold_id=f"fold_{index}",
            train_end_exclusive=datetime.fromisoformat(str(value["train_end_exclusive"])),
            validation_start=datetime.fromisoformat(str(value["validation_start"])),
            validation_end_exclusive=datetime.fromisoformat(
                str(value["validation_end_exclusive"])
            ),
        )
        for index, value in enumerate(windows, start=1)
    )


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", default=".env")
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--multitimeframe-context", type=Path, required=True)
    parser.add_argument("--dataset-id", required=True)
    args = parser.parse_args(argv)
    try:
        manifest_path = build_two_sided_forecast_dataset(
            load_settings(args.env_file),
            protocol_path=args.protocol,
            multitimeframe_context=args.multitimeframe_context,
            dataset_id=args.dataset_id,
        )
        manifest = _read_json(manifest_path)
        report = _read_json(manifest_path.parent / "quality_report.json")
    except (FileExistsError, KeyError, OSError, TypeError, ValueError, json.JSONDecodeError) as exc:
        print(f"two-sided forecast dataset failed safely: {exc}", file=sys.stderr)
        return 2
    print(
        "two-sided forecast dataset "
        f"rows={manifest['files']['forecast_rows']['row_count']} "
        f"censored={sum(value for key, value in report['build_counts'].items() if key.startswith('censored:'))}"
    )
    print("holdout_opened=False ml_training=False pnl=False orders=False")
    print(f"wrote two-sided forecast dataset {manifest_path.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
