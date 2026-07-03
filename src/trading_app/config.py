"""Application configuration with safe bootstrap defaults."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Mapping

ENV_PREFIX = "TRADE_AI_"


class AppMode(StrEnum):
    """Modes allowed before any live-trading implementation exists."""

    COLLECTION = "COLLECTION"
    RESEARCH = "RESEARCH"
    SHADOW = "SHADOW"
    DEMO = "DEMO"


class HistoryOffsetMode(StrEnum):
    """How raw broker-history wall-clock timestamps are normalized to UTC."""

    FIXED = "FIXED"
    ICMARKETS_US_DST = "ICMARKETS_US_DST"


class BrokerPricingType(StrEnum):
    """Retail pricing tier, kept separate from demo/real account mode."""

    UNSPECIFIED = "UNSPECIFIED"
    STANDARD = "STANDARD"
    RAW_SPREAD = "RAW_SPREAD"


@dataclass(frozen=True, slots=True)
class Settings:
    """Validated local settings.

    Broker credentials are deliberately absent. The optional FRED key is only
    for the official read-only macro-data API; order submission is not part of
    the settings or gateway contract.
    """

    mode: AppMode = AppMode.COLLECTION
    canonical_symbol: str = "XAUUSD"
    broker_symbol: str = "XAUUSD"
    broker_name: str | None = None
    broker_server: str | None = None
    account_type: str = "demo"
    broker_pricing_type: BrokerPricingType = BrokerPricingType.UNSPECIFIED
    data_dir: Path = Path("data")
    log_dir: Path = Path("logs")
    allow_real_mt5: bool = False
    mt5_terminal_path: Path | None = None
    mt5_max_tick_age_seconds: int = 300
    mt5_history_time_offset_hours: int = 0
    mt5_history_offset_mode: HistoryOffsetMode = HistoryOffsetMode.FIXED
    fred_api_key: str | None = None

    def __post_init__(self) -> None:
        if not self.canonical_symbol.strip():
            raise ValueError("canonical_symbol must not be empty")
        if not self.broker_symbol.strip():
            raise ValueError("broker_symbol must not be empty")
        if self.account_type.lower() != "demo":
            raise ValueError("only demo account_type is allowed in the initial project")
        if self.mt5_max_tick_age_seconds <= 0:
            raise ValueError("mt5_max_tick_age_seconds must be positive")
        if not -14 <= self.mt5_history_time_offset_hours <= 14:
            raise ValueError("mt5_history_time_offset_hours must be between -14 and 14")
        if self.fred_api_key is not None and not re.fullmatch(
            r"[a-z0-9]{32}", self.fred_api_key
        ):
            raise ValueError("fred_api_key must be a 32-character lowercase alphanumeric key")


def load_settings(
    env_file: str | Path | None = ".env",
    environ: Mapping[str, str] | None = None,
) -> Settings:
    """Load settings from an optional dotenv file, then environment variables.

    Environment variables take precedence over values in the dotenv file.
    Unknown keys are ignored so later phases can add configuration gradually.
    """

    values: dict[str, str] = {}
    if env_file is not None:
        values.update(_read_dotenv(Path(env_file)))

    source = os.environ if environ is None else environ
    for key, value in source.items():
        if key.startswith(ENV_PREFIX):
            values[key] = value

    return Settings(
        mode=AppMode(_get(values, "MODE", AppMode.COLLECTION.value).upper()),
        canonical_symbol=_get(values, "CANONICAL_SYMBOL", "XAUUSD").upper(),
        broker_symbol=_get(values, "BROKER_SYMBOL", "XAUUSD"),
        broker_name=_optional(values, "BROKER_NAME"),
        broker_server=_optional(values, "BROKER_SERVER"),
        account_type=_get(values, "ACCOUNT_TYPE", "demo").lower(),
        broker_pricing_type=BrokerPricingType(
            _get(values, "BROKER_PRICING_TYPE", BrokerPricingType.UNSPECIFIED.value)
            .strip()
            .upper()
        ),
        data_dir=Path(_get(values, "DATA_DIR", "data")),
        log_dir=Path(_get(values, "LOG_DIR", "logs")),
        allow_real_mt5=_parse_bool(_get(values, "ALLOW_REAL_MT5", "false")),
        mt5_terminal_path=_optional_path(values, "MT5_TERMINAL_PATH"),
        mt5_max_tick_age_seconds=int(_get(values, "MT5_MAX_TICK_AGE_SECONDS", "300")),
        mt5_history_time_offset_hours=int(
            _get(values, "MT5_HISTORY_TIME_OFFSET_HOURS", "0")
        ),
        mt5_history_offset_mode=HistoryOffsetMode(
            _get(values, "MT5_HISTORY_OFFSET_MODE", HistoryOffsetMode.FIXED.value)
            .strip()
            .upper()
        ),
        fred_api_key=_optional(values, "FRED_API_KEY"),
    )


def _read_dotenv(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}

    values: dict[str, str] = {}
    for line_number, raw_line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            raise ValueError(f"invalid dotenv line {line_number}: expected KEY=VALUE")
        key, value = line.split("=", 1)
        key = key.strip()
        if not key:
            raise ValueError(f"invalid dotenv line {line_number}: empty key")
        values[key] = _strip_matching_quotes(value.strip())
    return values


def _get(values: Mapping[str, str], name: str, default: str) -> str:
    return values.get(f"{ENV_PREFIX}{name}", default)


def _optional(values: Mapping[str, str], name: str) -> str | None:
    value = _get(values, name, "").strip()
    return value or None


def _optional_path(values: Mapping[str, str], name: str) -> Path | None:
    value = _optional(values, name)
    return Path(value) if value else None


def _parse_bool(value: str) -> bool:
    normalized = value.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    raise ValueError(f"invalid boolean value: {value!r}")


def _strip_matching_quotes(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        return value[1:-1]
    return value
