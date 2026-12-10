"""Build the real ICMarkets version-two dynamic target development dataset."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable, Mapping

from trading_app.config import Settings, load_settings
from trading_app.data_storage.dynamic_target_datasets import (
    write_dynamic_target_dataset,
)
from trading_app.data_storage.duration_aware_target_protocols import (
    load_duration_aware_target_protocol,
)
from trading_app.data_storage.multifidelity_protocols import load_multifidelity_protocol
from trading_app.research.dynamic_target_labels import (
    DevelopmentTargetConfig,
    RiskBoundaryProbe,
    build_dynamic_target_records,
    icmarkets_same_trading_date_eligible,
)
from trading_app.research.two_sided_forecast_labels import WalkForwardFold
from trading_app.services.tick_correction_dataset import _load_quote_minutes


def build_dynamic_target_development_dataset(
    settings: Settings,
    *,
    protocol_path: Path,
    multitimeframe_context: Path,
    target_contract: Path,
    dataset_id: str,
    duration_aware_protocol: Path | None = None,
    output_root: Path | None = None,
) -> Path:
    """Build real development labels while keeping all future outcomes sealed."""

    protocol = load_multifidelity_protocol(protocol_path)
    _validate_settings(settings, protocol)
    contract_root, contract_manifest, contract = _verified_contract(target_contract)
    context_request, context_manifest, context_file = _verified_context(
        multitimeframe_context
    )
    _validate_context(protocol, context_request, context_manifest)
    geometry = (
        load_duration_aware_target_protocol(duration_aware_protocol)
        if duration_aware_protocol is not None
        else None
    )
    if geometry is not None:
        _validate_duration_protocol(geometry, protocol)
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
    contexts_by_time = {str(row["checkpoint_time"]): row for row in contexts}
    tick_source = Path(str(protocol["source_inventory"]["ticks"]["path"]))
    point = float(context_request["point"])
    tick_size = float(context_request["tick_size"])
    quotes, _tick_paths, tick_quality = _load_quote_minutes(
        tick_source, start=start, end=end, point=point
    )
    config = _target_config(
        tick_size=tick_size,
        slippage_ticks_per_side=point / tick_size,
        geometry=geometry,
    )
    folds = _walk_forward_folds(protocol)
    build_counts: Counter[str] = Counter()
    probe_counts: Counter[str] = Counter()
    entry_fold_counts: dict[str, Counter[str]] = {
        fold.fold_id: Counter() for fold in folds
    }
    continuation_fold_counts: dict[str, Counter[str]] = {
        fold.fold_id: Counter() for fold in folds
    }

    def entry_eligible(feature_row: Mapping[str, Any]) -> bool:
        if geometry is None:
            return True
        checkpoint = datetime.fromisoformat(str(feature_row["checkpoint_time"]))
        comparison_horizon = int(
            geometry["entry_eligibility"]["comparison_horizon_minutes"]
        )
        return icmarkets_same_trading_date_eligible(
            checkpoint, comparison_horizon
        )

    def entry_rows() -> Iterable[Mapping[str, Any]]:
        for feature_row in contexts:
            if feature_row.get("quality_state") != "OK":
                build_counts["skipped_entry_feature_quality_not_ok"] += 1
                continue
            if not entry_eligible(feature_row):
                build_counts["skipped_entry_known_scheduled_closure_crossing"] += 1
                continue
            bundle, reason = build_dynamic_target_records(
                feature_row,
                features_by_checkpoint=contexts_by_time,
                quotes=quotes,
                config=config,
                folds=folds,
            )
            if bundle is None:
                build_counts[f"censored:{reason}"] += 1
                continue
            build_counts["entry_checkpoints_complete"] += 1
            for row in bundle.entry_rows:
                target = row["target"]
                probe_counts[
                    f"{row['side']}:{row['risk_boundary_probe_id']}:{target['path_end_reason']}"
                ] += 1
                for fold_id, role in row["fold_roles"].items():
                    entry_fold_counts[fold_id][role] += 1
                build_counts["entry_rows_written"] += 1
                yield row

    def continuation_rows() -> Iterable[Mapping[str, Any]]:
        for feature_row in contexts:
            if feature_row.get("quality_state") != "OK":
                continue
            if not entry_eligible(feature_row):
                continue
            bundle, _reason = build_dynamic_target_records(
                feature_row,
                features_by_checkpoint=contexts_by_time,
                quotes=quotes,
                config=config,
                folds=folds,
            )
            if bundle is None:
                continue
            build_counts[
                "continuation_rows_skipped_feature_quality_not_ok"
            ] += bundle.skipped_continuation_features
            for row in bundle.continuation_rows:
                for fold_id, role in row["fold_roles"].items():
                    continuation_fold_counts[fold_id][role] += 1
                build_counts["continuation_rows_written"] += 1
                yield row

    flags = {
        "real_market_data_opened": True,
        "development_outcomes_opened": True,
        "holdout_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": False,
        "risk_variant_selection_performed": False,
        "target_approved_for_trading": False,
        "pnl_calculated": False,
        "shadow_mode_activated": False,
        "orders_enabled": False,
    }
    protocol_root = protocol_path if protocol_path.is_dir() else protocol_path.parent
    dataset_version = 3 if geometry is not None else 2
    dataset_source = f"xauusd_dynamic_target_development_dataset_v{dataset_version}"
    request = {
        "schema_version": dataset_version,
        "source": dataset_source,
        "dataset_id": dataset_id,
        "protocol": str(protocol_root),
        "protocol_manifest_sha256": _sha256(protocol_root / "manifest.json"),
        "protocol_sha256": protocol["protocol_sha256"],
        "target_contract": str(contract_root),
        "target_contract_manifest_sha256": _sha256(contract_root / "manifest.json"),
        "target_contract_content_sha256": contract_manifest["files"]["contract"]["sha256"],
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
        "maximum_horizon_minutes": config.maximum_horizon_minutes,
        "continuation_interval_minutes": config.continuation_interval_minutes,
        "risk_boundary_probes": [
            {
                "probe_id": probe.probe_id,
                "pre_entry_volatility_field": probe.risk_scale_field,
                "volatility_multiple": probe.volatility_multiple,
                "maximum_horizon_minutes": (
                    probe.maximum_horizon_minutes
                    or config.maximum_horizon_minutes
                ),
            }
            for probe in config.risk_boundary_probes
        ],
        "risk_probe_rule": "EMIT_ALL_DECLARED_VARIANTS_DO_NOT_SELECT_FROM_OUTCOMES",
        "entry_and_exit_sides": "LONG_ASK_TO_BID_SHORT_BID_TO_ASK",
        "slippage_ticks_per_side": config.slippage_ticks_per_side,
        "commission_ticks_per_side": config.commission_ticks_per_side,
        "fixed_horizon_forces_exit": False,
        "continuation_action_preselected": False,
        "stop_minute_policy": "EXCLUDE_FAVORABLE_EXTREME_WHEN_INTRAMINUTE_ORDER_IS_UNKNOWN",
        "fold_purge_rule": "EACH_DECLARED_LABEL_WINDOW_MUST_STAY_INSIDE_ROLE_BOUNDARY",
        "duration_aware_protocol": (
            str(duration_aware_protocol) if duration_aware_protocol else None
        ),
        "duration_aware_protocol_sha256": (
            geometry["protocol_sha256"] if geometry else None
        ),
        "entry_eligibility_rule": (
            geometry["entry_eligibility"] if geometry else None
        ),
        "contract_is_synthetic_numeric_probe_only": contract[
            "config_is_synthetic_probe_not_trading_threshold"
        ],
        **flags,
    }
    report = {
        "schema_version": dataset_version,
        "source": f"xauusd_dynamic_target_development_quality_v{dataset_version}",
        "dataset_id": dataset_id,
        "context_counts": dict(sorted(context_counts.items())),
        "tick_quality": tick_quality,
        "build_counts": build_counts,
        "entry_path_counts": probe_counts,
        "entry_fold_counts": entry_fold_counts,
        "continuation_fold_counts": continuation_fold_counts,
        "interpretation": {
            "status": "DYNAMIC_DEVELOPMENT_TARGETS_READY_FOR_QUALITY_AUDIT",
            "what_is_proven": "REAL_EXECUTABLE_PATH_TARGET_PIPELINE_IS_AUDITABLE",
            "what_is_not_proven": "NO_MODEL_PREDICTABILITY_PROFITABILITY_OR_APPROVAL",
            "next_action": "AUDIT_ROW_LABEL_AND_POINT_IN_TIME_MICROSTRUCTURE_COVERAGE",
        },
        **flags,
    }
    features = (
        {
            "schema_version": 2,
            "source": f"xauusd_dynamic_target_feature_snapshot_v{dataset_version}",
            "record_type": "FEATURE_SNAPSHOT",
            "feature_checkpoint_time": row["checkpoint_time"],
            "quality_state": row["quality_state"],
            "entry_eligible": entry_eligible(row),
            "entry_ineligibility_reason": (
                None
                if entry_eligible(row)
                else "KNOWN_SCHEDULED_CLOSURE_CROSSING"
            ),
            "features": row["features"],
        }
        for row in contexts
        if row.get("quality_state") == "OK"
    )
    root = output_root or settings.data_dir / "features" / "xauusd" / (
        f"dynamic_targets_v{dataset_version}"
    )
    return write_dynamic_target_dataset(
        output_root=root,
        dataset_id=dataset_id,
        request=request,
        quality_report=report,
        feature_rows=features,
        entry_rows=entry_rows(),
        continuation_rows=continuation_rows(),
        dataset_source=dataset_source,
        schema_version=dataset_version,
    )


def _target_config(
    *,
    tick_size: float,
    slippage_ticks_per_side: float,
    geometry: Mapping[str, Any] | None,
) -> DevelopmentTargetConfig:
    if geometry is None:
        return DevelopmentTargetConfig(
            tick_size=tick_size,
            slippage_ticks_per_side=slippage_ticks_per_side,
            commission_ticks_per_side=0.0,
        )
    probes = tuple(
        RiskBoundaryProbe(
            probe_id=str(value["probe_id"]),
            volatility_multiple=float(value["risk_scale_multiple"]),
            risk_scale_field=str(value["risk_scale_field"]),
            maximum_horizon_minutes=int(value["maximum_horizon_minutes"]),
        )
        for value in geometry["risk_boundary_probes"]
    )
    maximum_horizon = max(
        int(value["maximum_horizon_minutes"])
        for value in geometry["risk_boundary_probes"]
    )
    return DevelopmentTargetConfig(
        tick_size=tick_size,
        slippage_ticks_per_side=slippage_ticks_per_side,
        commission_ticks_per_side=0.0,
        maximum_horizon_minutes=maximum_horizon,
        risk_boundary_probes=probes,
    )


def _validate_duration_protocol(
    geometry: Mapping[str, Any], base: Mapping[str, Any]
) -> None:
    for field in ("broker_name", "broker_server", "broker_symbol"):
        if geometry.get(field) != base.get(field):
            raise ValueError(f"duration-aware protocol {field} differs from base protocol")
    if geometry.get("base_multifidelity_protocol_sha256") != base.get(
        "protocol_sha256"
    ):
        raise ValueError("duration-aware protocol is bound to a different base protocol")


def _verified_contract(path: Path) -> tuple[Path, dict[str, Any], dict[str, Any]]:
    root = path if path.is_dir() else path.parent
    manifest = _read_json(root / "manifest.json")
    if manifest.get("source") != "xauusd_dynamic_target_contract_selftest":
        raise ValueError("unexpected dynamic target contract source")
    for key in (
        "holdout_opened",
        "prospective_outcomes_opened",
        "ml_training_performed",
        "target_selection_performed",
        "target_approved_for_trading",
        "pnl_calculated",
        "orders_enabled",
    ):
        if manifest.get(key) is not False:
            raise ValueError(f"dynamic target contract has unsafe flag: {key}")
    record = manifest["files"]["contract"]
    contract_path = root / str(record["path"])
    if _sha256(contract_path) != record["sha256"]:
        raise ValueError("dynamic target contract hash mismatch")
    contract = _read_json(contract_path)
    guards = contract.get("contract_guards", {})
    required = (
        "long_and_short_targets_are_independent",
        "entry_and_continuation_are_separate",
        "hard_stop_is_deterministic_and_censors_recovery",
        "continuation_action_is_not_preselected",
        "fixed_horizon_is_a_probe_not_expiry",
    )
    if any(guards.get(key) is not True for key in required):
        raise ValueError("dynamic target contract guards are incomplete")
    return root, manifest, contract


def _verified_context(root: Path) -> tuple[dict[str, Any], dict[str, Any], Path]:
    request = _read_json(root / "request.json")
    manifest = _read_json(root / "manifest.json")
    if manifest.get("source") != "xauusd_multitimeframe_context":
        raise ValueError("unexpected multi-timeframe context source")
    if _sha256(root / "request.json") != manifest["request_sha256"]:
        raise ValueError("multi-timeframe context request hash mismatch")
    record = manifest["files"]["features"]
    feature_path = root / str(record["path"])
    if _sha256(feature_path) != record["sha256"]:
        raise ValueError("multi-timeframe context feature hash mismatch")
    return request, manifest, feature_path


def _validate_settings(settings: Settings, protocol: Mapping[str, Any]) -> None:
    expected = (
        protocol["broker_name"],
        protocol["broker_server"],
        protocol["broker_symbol"],
    )
    actual = (settings.broker_name, settings.broker_server, settings.broker_symbol)
    if actual != expected or settings.account_type != "demo":
        raise ValueError("active settings differ from locked ICMarkets demo protocol")
    if protocol.get("account_pricing_type") != "STANDARD":
        raise ValueError("dynamic target development build requires STANDARD pricing")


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
    # Version-one context manifests predate duplicated safety flags. Their
    # hash-bound request is authoritative; a manifest may omit a flag but may
    # never contradict the request by setting it true.
    if request.get("holdout_opened") is not False:
        raise ValueError("multi-timeframe context opened holdout data")
    if request.get("orders_enabled") is not False:
        raise ValueError("multi-timeframe context enabled orders")
    if manifest.get("holdout_opened") not in (None, False):
        raise ValueError("multi-timeframe context manifest opened holdout data")
    if manifest.get("orders_enabled") not in (None, False):
        raise ValueError("multi-timeframe context manifest enabled orders")


def _load_context_rows(
    path: Path, *, start: datetime, end: datetime
) -> tuple[list[dict[str, Any]], Counter[str]]:
    rows: list[dict[str, Any]] = []
    counts: Counter[str] = Counter()
    previous: datetime | None = None
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            checkpoint = datetime.fromisoformat(str(row["checkpoint_time"]))
            if previous is not None and checkpoint <= previous:
                raise ValueError("multi-timeframe context is not uniquely chronological")
            previous = checkpoint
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
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"JSON document is not an object: {path}")
    return value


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
    parser.add_argument("--target-contract", type=Path, required=True)
    parser.add_argument("--duration-aware-protocol", type=Path)
    parser.add_argument("--dataset-id", required=True)
    args = parser.parse_args(argv)
    try:
        manifest_path = build_dynamic_target_development_dataset(
            load_settings(args.env_file),
            protocol_path=args.protocol,
            multitimeframe_context=args.multitimeframe_context,
            target_contract=args.target_contract,
            duration_aware_protocol=args.duration_aware_protocol,
            dataset_id=args.dataset_id,
        )
        manifest = _read_json(manifest_path)
        report = _read_json(manifest_path.parent / "quality_report.json")
    except (FileExistsError, KeyError, OSError, TypeError, ValueError, json.JSONDecodeError) as exc:
        print(f"dynamic target development dataset failed safely: {exc}", file=sys.stderr)
        return 2
    print(
        f"dynamic targets features={manifest['files']['features']['row_count']} "
        f"entries={manifest['files']['entry_targets']['row_count']} "
        f"continuations={manifest['files']['continuation_targets']['row_count']}"
    )
    print(f"entry_path_counts={dict(report['entry_path_counts'])}")
    print("holdout=False prospective=False training=False pnl=False shadow=False orders=False")
    print(f"wrote dynamic target development dataset {manifest_path.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
