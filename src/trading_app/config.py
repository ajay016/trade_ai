"""Application configuration with safe bootstrap defaults."""

from __future__ import annotations

import os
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


@dataclass(frozen=True, slots=True)
class Settings:
    """Validated local settings.

    Credentials are deliberately absent. The first implementation supports only
    the fake read-only gateway and rejects attempts to enable a real MT5 adapter.
    """

    mode: AppMode = AppMode.COLLECTION
    canonical_symbol: str = "XAUUSD"
    broker_symbol: str = "XAUUSD"
    broker_name: str | None = None
    broker_server: str | None = None
    account_type: str = "demo"
    data_dir: Path = Path("data")
    log_dir: Path = Path("logs")
    allow_real_mt5: bool = False

    def __post_init__(self) -> None:
        if not self.canonical_symbol.strip():
            raise ValueError("canonical_symbol must not be empty")
        if not self.broker_symbol.strip():
            raise ValueError("broker_symbol must not be empty")
        if self.account_type.lower() != "demo":
            raise ValueError("only demo account_type is allowed in the initial project")
        if self.allow_real_mt5:
            raise ValueError("real MT5 connectivity is disabled in the initial project")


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
        data_dir=Path(_get(values, "DATA_DIR", "data")),
        log_dir=Path(_get(values, "LOG_DIR", "logs")),
        allow_real_mt5=_parse_bool(_get(values, "ALLOW_REAL_MT5", "false")),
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
