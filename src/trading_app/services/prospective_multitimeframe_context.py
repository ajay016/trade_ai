"""Build past-only prospective XAUUSD context after the candidate is frozen."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import sys
from datetime import UTC, datetime
from decimal import Decimal, ROUND_CEILING
from pathlib import Path
from typing import Any, Iterable, Iterator, Mapping

from trading_app.config import Settings, load_settings
from trading_app.data_storage.derived_bars import (
    discover_m1_chunk_manifests,
    load_verified_m1_chunk,
)
from trading_app.data_storage.features import write_feature_dataset
from trading_app.data_storage.multifidelity_protocols import load_multifidelity_protocol
from trading_app.data_storage.multitimeframe_candidate_protocols import (
    load_multitimeframe_candidate_protocol,
)
from trading_app.data_storage.tick_history import verify_existing_chunk
from trading_app.research.broker_profiles import research_profile_for
from trading_app.research.multitimeframe_context import (
    DEFAULT_CONTEXT_TIMEFRAMES,
    MultiTimeframeSeries,
    context_feature_names,
    generate_multitimeframe_context_rows,
)
from trading_app.schemas import CanonicalSymbol, MarketBar
from trading_app.services.lock_multifidelity_protocol import _m1_inventory
from trading_app.services.prospective_tick_collection import (
    _validate_collection_request,
)

_SEED_ACTIVE_MINUTES = 1600


def build_prospective_multitimeframe_context(
    settings: Settings,
    *,
    multifidelity_protocol_path: Path,
    candidate_protocol_path: Path,
    dataset_id: str,
) -> Path:
    """Create checkpoint features while never inspecting a future price path."""

    multifidelity = load_multifidelity_protocol(multifidelity_protocol_path)
    candidate = load_multitimeframe_candidate_protocol(candidate_protocol_path)
    _validate_protocol_pair(settings, multifidelity, candidate)
    holdout_start = datetime.fromisoformat(
        str(multifidelity["prospective_holdout"]["start"])
    ).astimezone(UTC)
    m1_inventory = multifidelity["source_inventory"]["m1"]
    historical_root = Path(str(m1_inventory["path"]))
    if _m1_inventory(historical_root) != m1_inventory:
        raise ValueError("locked historical M1 inventory changed")
    manifests = discover_m1_chunk_manifests(historical_root)
    seed_bars = _load_seed_bars(manifests)
    specification = _symbol_specification(manifests[-1])
    point = Decimal(str(specification["point"]))
    tick_size = Decimal(str(specification["tick_size"]))

    prospective_root = (
        settings.data_dir / "raw" / "mt5" / "xauusd"
        / "prospective_holdout_ticks" / str(multifidelity["protocol_id"])
    )
    _validate_collection_request(
        prospective_root, protocol_path=multifidelity_protocol_path
    )
    chunk_manifests = tuple(sorted((prospective_root / "chunks").glob("*/manifest.json")))
    if not chunk_manifests:
        raise ValueError("no prospective tick chunks are available")
    prospective_bars = list(
        _aggregate_prospective_m1(
            chunk_manifests,
            holdout_start=holdout_start,
            point=point,
        )
    )
    if not prospective_bars:
        raise ValueError("prospective ticks produced no completed M1 bars")
    if seed_bars[-1].start_time >= prospective_bars[0].start_time:
        raise ValueError("historical and prospective M1 periods overlap")

    series = MultiTimeframeSeries.from_bars(
        [*seed_bars, *prospective_bars], tick_size=tick_size, point=point
    )
    profile = research_profile_for(settings)
    rows = _prospective_rows(
        generate_multitimeframe_context_rows(
            series,
            timeframes=DEFAULT_CONTEXT_TIMEFRAMES,
            local_offset_resolver=profile.local_offset_resolver,
        ),
        start=holdout_start,
    )
    request = {
        "source": "xauusd_prospective_multitimeframe_context",
        "dataset_id": dataset_id,
        "multifidelity_protocol": str(multifidelity_protocol_path),
        "multifidelity_manifest_sha256": _sha256(
            _manifest_path(multifidelity_protocol_path)
        ),
        "candidate_protocol": str(candidate_protocol_path),
        "candidate_manifest_sha256": _sha256(_manifest_path(candidate_protocol_path)),
        "candidate_protocol_id": candidate["protocol_id"],
        "candidate_frozen_before_feature_build": True,
        "historical_seed_dataset": str(historical_root),
        "historical_seed_active_minutes": len(seed_bars),
        "prospective_tick_dataset": str(prospective_root),
        "prospective_chunk_manifest_sha256": {
            str(path): _sha256(path) for path in chunk_manifests
        },
        "holdout_start": holdout_start.isoformat(),
        "broker_name": settings.broker_name,
        "broker_server": settings.broker_server,
        "broker_symbol": settings.broker_symbol,
        "account_pricing_type": settings.broker_pricing_type.value,
        "m1_price_side": "BID",
        "m1_spread_policy": "CEILING_LAST_TICK_SPREAD_POINTS",
        "checkpoint_rule": "AFTER_COMPLETED_M1_BAR_PAST_ONLY",
        "prospective_price_values_used_for_features": True,
        "future_price_values_used_at_each_checkpoint": False,
        "outcome_labels_created": False,
        "future_outcomes_opened": False,
        "pnl_calculated": False,
        "ml_training_performed": False,
        "orders_enabled": False,
        "holdout_opened": False,
    }
    output_root = settings.data_dir / "features" / "xauusd" / "prospective_multitimeframe_context"
    return write_feature_dataset(
        output_root=output_root,
        dataset_id=dataset_id,
        request=request,
        rows=rows,
        feature_names=context_feature_names(DEFAULT_CONTEXT_TIMEFRAMES),
        source="xauusd_prospective_multitimeframe_context",
    )


def _aggregate_prospective_m1(
    manifests: Iterable[Path], *, holdout_start: datetime, point: Decimal,
) -> Iterator[MarketBar]:
    """Aggregate BID ticks by UTC minute; never look beyond the current minute."""

    current_minute: datetime | None = None
    state: dict[str, Any] | None = None
    previous_event: datetime | None = None
    for manifest_path in manifests:
        verify_existing_chunk(manifest_path)
        manifest = _read_json(manifest_path)
        data_path = manifest_path.parent / str(manifest["file"]["path"])
        with gzip.open(data_path, "rt", encoding="utf-8") as handle:
            for line in handle:
                value = json.loads(line)
                event = datetime.fromisoformat(str(value["event_time"])).astimezone(UTC)
                if event < holdout_start:
                    continue
                if previous_event is not None and event < previous_event:
                    raise ValueError("prospective ticks are not chronological")
                previous_event = event
                minute = event.replace(second=0, microsecond=0)
                bid = Decimal(str(value["bid"]))
                ask = Decimal(str(value["ask"]))
                spread_points = int(
                    ((ask - bid) / point).to_integral_value(rounding=ROUND_CEILING)
                )
                retrieved = datetime.fromisoformat(str(value["retrieved_at"]))
                if current_minute is not None and minute != current_minute:
                    assert state is not None
                    yield _bar_from_state(current_minute, state)
                    state = None
                if state is None:
                    current_minute = minute
                    state = {
                        "open": bid, "high": bid, "low": bid, "close": bid,
                        "ticks": 1, "spread_points": spread_points,
                        "retrieved_at": retrieved,
                        "broker_symbol": str(value["broker_symbol"]),
                    }
                else:
                    state["high"] = max(state["high"], bid)
                    state["low"] = min(state["low"], bid)
                    state["close"] = bid
                    state["ticks"] += 1
                    state["spread_points"] = spread_points
                    state["retrieved_at"] = max(state["retrieved_at"], retrieved)
    if current_minute is not None and state is not None:
        yield _bar_from_state(current_minute, state)


def _bar_from_state(minute: datetime, state: Mapping[str, Any]) -> MarketBar:
    return MarketBar(
        canonical_symbol=CanonicalSymbol.XAUUSD,
        broker_symbol=str(state["broker_symbol"]),
        timeframe="M1",
        start_time=minute,
        retrieved_at=state["retrieved_at"],
        open=state["open"], high=state["high"], low=state["low"],
        close=state["close"], tick_volume=int(state["ticks"]),
        spread_points=int(state["spread_points"]), real_volume=Decimal("0"),
    )


def _load_seed_bars(manifests: tuple[Path, ...]) -> list[MarketBar]:
    bars: list[MarketBar] = []
    for manifest in reversed(manifests):
        _, rows = load_verified_m1_chunk(manifest)
        bars[0:0] = rows
        if len(bars) >= _SEED_ACTIVE_MINUTES:
            break
    if len(bars) < 1440:
        raise ValueError("historical M1 source lacks the D1 context seed")
    return bars[-_SEED_ACTIVE_MINUTES:]


def _prospective_rows(
    rows: Iterable[Mapping[str, Any]], *, start: datetime,
) -> Iterator[Mapping[str, Any]]:
    for row in rows:
        if datetime.fromisoformat(str(row["checkpoint_time"])) >= start:
            yield row


def _validate_protocol_pair(
    settings: Settings, multifidelity: Mapping[str, Any], candidate: Mapping[str, Any],
) -> None:
    for field in ("broker_name", "broker_server", "broker_symbol"):
        expected = getattr(settings, field)
        if multifidelity.get(field) != expected or candidate.get(field) != expected:
            raise ValueError(f"prospective context identity differs: {field}")
    if multifidelity.get("account_pricing_type") != settings.broker_pricing_type.value:
        raise ValueError("multifidelity pricing type differs from settings")
    candidate_pricing = str(candidate.get("account_pricing_type", "")).replace(
        "ICMARKETS_", ""
    )
    if candidate_pricing != settings.broker_pricing_type.value:
        raise ValueError("candidate pricing type differs from settings")
    if candidate.get("schema_version") != 2:
        raise ValueError("prospective context requires the schema-2 candidate")
    if candidate.get("holdout_file_opened") is not False or candidate.get("orders_enabled") is not False:
        raise ValueError("candidate safety flags are invalid")


def _symbol_specification(manifest_path: Path) -> Mapping[str, Any]:
    manifest = _read_json(manifest_path)
    return manifest["symbol_specification"]


def _manifest_path(path: Path) -> Path:
    return path / "manifest.json" if path.is_dir() else path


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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", default=".env")
    parser.add_argument("--multifidelity-protocol", type=Path, required=True)
    parser.add_argument("--candidate-protocol", type=Path, required=True)
    parser.add_argument("--dataset-id", required=True)
    args = parser.parse_args(argv)
    try:
        manifest_path = build_prospective_multitimeframe_context(
            load_settings(args.env_file),
            multifidelity_protocol_path=args.multifidelity_protocol,
            candidate_protocol_path=args.candidate_protocol,
            dataset_id=args.dataset_id,
        )
        manifest = _read_json(manifest_path)
        request = _read_json(manifest_path.parent / "request.json")
    except (FileExistsError, KeyError, OSError, TypeError, ValueError, json.JSONDecodeError) as exc:
        print(f"prospective context build failed safely: {exc}", file=sys.stderr)
        return 2
    print(
        f"prospective context rows={manifest['row_count']} "
        f"quality_ok={manifest['quality_counts'].get('OK', 0)} "
        f"degraded={manifest['quality_counts'].get('DEGRADED', 0)}"
    )
    print(
        f"past_only=True prices_for_features="
        f"{request['prospective_price_values_used_for_features']} "
        "future_outcomes=False pnl=False training=False orders=False"
    )
    print(f"wrote prospective context dataset {manifest_path.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
