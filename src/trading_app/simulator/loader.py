"""Load immutable normalized MT5 history as an offline replay dataset."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Mapping

from trading_app.schemas import (
    CanonicalSymbol,
    HistoricalMarketTick,
    MarketBar,
    SymbolSpecification,
)


@dataclass(frozen=True, slots=True)
class ReplayDataset:
    source_run_id: str
    broker_name: str
    broker_server: str
    ticks: tuple[HistoricalMarketTick, ...]
    specification: SymbolSpecification
    manifest_path: Path
    bars: tuple[MarketBar, ...] = ()
    requested_start: datetime | None = None
    requested_end: datetime | None = None
    missing_bar_estimate: int | None = None


def load_replay_dataset(input_path: Path) -> ReplayDataset:
    """Load a normalized XAUUSD history run from its directory or manifest."""

    manifest_path = input_path / "manifest.json" if input_path.is_dir() else input_path
    if not manifest_path.is_file():
        raise ValueError(f"simulator manifest does not exist: {manifest_path}")

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest.get("canonical_symbol") != CanonicalSymbol.XAUUSD.value:
            raise ValueError("simulator currently supports XAUUSD history only")
        if "history_time_offset_hours" not in manifest:
            raise ValueError("legacy history run has no UTC normalization metadata")
        source_run_id = str(manifest["run_id"])
        broker_symbol = str(manifest["broker_symbol"])
        specification = _specification_from_manifest(manifest, broker_symbol)
        tick_filename = str(manifest["files"]["ticks"])
        bar_filename = str(manifest["files"]["bars"])
        ticks = _load_ticks(
            manifest_path.parent / tick_filename,
            source_run_id=source_run_id,
            broker_symbol=broker_symbol,
        )
        bars = _load_bars(
            manifest_path.parent / bar_filename,
            source_run_id=source_run_id,
            broker_symbol=broker_symbol,
        )
        return ReplayDataset(
            source_run_id=source_run_id,
            broker_name=str(manifest["broker_name"]),
            broker_server=str(manifest["broker_server"]),
            ticks=tuple(ticks),
            specification=specification,
            manifest_path=manifest_path,
            bars=tuple(bars),
            requested_start=datetime.fromisoformat(str(manifest["requested_start"])),
            requested_end=datetime.fromisoformat(str(manifest["requested_end"])),
            missing_bar_estimate=int(manifest["quality"]["missing_bar_estimate"]),
        )
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise ValueError(f"invalid simulator history input {manifest_path}: {exc}") from exc


def _load_ticks(
    path: Path,
    *,
    source_run_id: str,
    broker_symbol: str,
) -> list[HistoricalMarketTick]:
    if not path.is_file():
        raise ValueError(f"simulator tick file does not exist: {path}")
    ticks: list[HistoricalMarketTick] = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, raw_line in enumerate(handle, 1):
            if not raw_line.strip():
                continue
            try:
                payload = json.loads(raw_line)
                if payload.get("run_id") != source_run_id:
                    raise ValueError("tick run_id does not match manifest")
                if payload.get("broker_symbol") != broker_symbol:
                    raise ValueError("tick broker_symbol does not match manifest")
                ticks.append(_tick_from_payload(payload))
            except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
                raise ValueError(f"invalid simulator tick {path}:{line_number}: {exc}") from exc
    if not ticks:
        raise ValueError("simulator history contains no ticks")
    if any(current.event_time < previous.event_time for previous, current in zip(ticks, ticks[1:])):
        raise ValueError("simulator ticks must be ordered by event_time")
    return ticks


def _tick_from_payload(payload: Mapping[str, Any]) -> HistoricalMarketTick:
    return HistoricalMarketTick(
        canonical_symbol=CanonicalSymbol(str(payload["canonical_symbol"])),
        broker_symbol=str(payload["broker_symbol"]),
        event_time=datetime.fromisoformat(str(payload["event_time"])),
        retrieved_at=datetime.fromisoformat(str(payload["retrieved_at"])),
        bid=Decimal(str(payload["bid"])),
        ask=Decimal(str(payload["ask"])),
        last=_optional_decimal(payload.get("last")),
        volume=_optional_decimal(payload.get("volume")),
        volume_real=_optional_decimal(payload.get("volume_real")),
        flags=int(payload.get("flags", 0)),
        source_time_raw=payload.get("source_time_raw") or {},
    )


def _load_bars(
    path: Path,
    *,
    source_run_id: str,
    broker_symbol: str,
) -> list[MarketBar]:
    if not path.is_file():
        raise ValueError(f"simulator bar file does not exist: {path}")
    bars: list[MarketBar] = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, raw_line in enumerate(handle, 1):
            if not raw_line.strip():
                continue
            try:
                payload = json.loads(raw_line)
                if payload.get("run_id") != source_run_id:
                    raise ValueError("bar run_id does not match manifest")
                if payload.get("broker_symbol") != broker_symbol:
                    raise ValueError("bar broker_symbol does not match manifest")
                bars.append(_bar_from_payload(payload))
            except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
                raise ValueError(f"invalid simulator bar {path}:{line_number}: {exc}") from exc
    if not bars:
        raise ValueError("simulator history contains no bars")
    if any(current.start_time <= previous.start_time for previous, current in zip(bars, bars[1:])):
        raise ValueError("simulator bars must be strictly ordered by start_time")
    return bars


def _bar_from_payload(payload: Mapping[str, Any]) -> MarketBar:
    return MarketBar(
        canonical_symbol=CanonicalSymbol(str(payload["canonical_symbol"])),
        broker_symbol=str(payload["broker_symbol"]),
        timeframe=str(payload["timeframe"]),
        start_time=datetime.fromisoformat(str(payload["start_time"])),
        retrieved_at=datetime.fromisoformat(str(payload["retrieved_at"])),
        open=Decimal(str(payload["open"])),
        high=Decimal(str(payload["high"])),
        low=Decimal(str(payload["low"])),
        close=Decimal(str(payload["close"])),
        tick_volume=int(payload["tick_volume"]),
        spread_points=int(payload["spread_points"]),
        real_volume=Decimal(str(payload["real_volume"])),
    )


def _specification_from_manifest(
    manifest: Mapping[str, Any],
    broker_symbol: str,
) -> SymbolSpecification:
    value = manifest["symbol_specification"]
    if not isinstance(value, Mapping):
        raise ValueError("symbol_specification must be an object")
    return SymbolSpecification(
        canonical_symbol=CanonicalSymbol.XAUUSD,
        broker_symbol=broker_symbol,
        observed_at=datetime.fromisoformat(str(value["observed_at"])),
        digits=int(value["digits"]),
        point=Decimal(str(value["point"])),
        tick_size=Decimal(str(value["tick_size"])),
        tick_value=Decimal(str(value["tick_value"])),
        contract_size=Decimal(str(value["contract_size"])),
        volume_min=Decimal(str(value["volume_min"])),
        volume_max=Decimal(str(value["volume_max"])),
        volume_step=Decimal(str(value["volume_step"])),
        stops_level_points=int(value["stops_level_points"]),
        freeze_level_points=int(value["freeze_level_points"]),
        trade_enabled=bool(value["trade_enabled"]),
    )


def _optional_decimal(value: object) -> Decimal | None:
    return None if value is None else Decimal(str(value))
