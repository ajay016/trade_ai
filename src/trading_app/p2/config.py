"""P2-only local settings; never load or validate P1 broker credentials."""

import json
import os
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from collections.abc import Mapping


def validate_application(api_id, api_hash):
    if type(api_id) is not int or api_id <= 0:
        raise ValueError("P2_API_ID must be a positive application ID")
    if not isinstance(api_hash, str) or not re.fullmatch(r"[a-fA-F0-9]{32}", api_hash):
        raise ValueError("P2_API_HASH must be configured locally")


@dataclass(frozen=True, repr=False)
class LoginSettings:
    """Authentication/discovery cannot enable channel-content collection."""

    api_id: int
    api_hash: str = field(repr=False)
    # Even if .env already names channels, login does not enqueue their updates.
    providers: dict[int, str] = field(default_factory=dict, init=False, repr=False)

    def __post_init__(self):
        validate_application(self.api_id, self.api_hash)


@dataclass(frozen=True, repr=False)
class RecorderSettings:
    api_id: int
    api_hash: str = field(repr=False)
    providers: dict[int, str] = field(repr=False)
    retention_days: int
    terms_reviewed_on: str

    def __post_init__(self):
        validate_application(self.api_id, self.api_hash)
        if self.providers:
            validate_providers(self.providers)
        if type(self.retention_days) is not int or not 1 <= self.retention_days <= 365:
            raise ValueError("P2_RETENTION_DAYS must be between 1 and 365")
        try:
            reviewed = date.fromisoformat(self.terms_reviewed_on)
        except (TypeError, ValueError):
            raise ValueError("P2_TERMS_REVIEWED_ON must be a local YYYY-MM-DD review date") from None
        if reviewed > date.today():
            raise ValueError("P2_TERMS_REVIEWED_ON cannot be in the future")


def validate_providers(providers: Mapping[int, str]) -> None:
    if not providers or len(providers) > 10:
        raise ValueError("configure between one and ten explicit channel/provider mappings")
    if any(type(chat) is not int or chat >= -1000000000000 for chat in providers):
        raise ValueError("use full Telethon marked channel IDs, not names or invite links")
    if any(not isinstance(alias, str) or not re.fullmatch(r"[a-z][a-z0-9_-]{0,39}", alias)
           for alias in providers.values()):
        raise ValueError("provider aliases must be short lowercase identifiers")
    if len(set(providers.values())) != len(providers):
        raise ValueError("each channel requires a different provider alias")


def read_p2_values(root, environ=None):
    values = {}
    path = root / ".env"
    if path.exists():
        # Only retain the five supported P2 keys; no expansion or evaluation of values.
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            key, sep, value = line.partition("=")
            if sep and key.strip().startswith("P2_"):
                values[key.strip()] = value.strip().strip("\"'")
    values.update({k: v for k, v in (os.environ if environ is None else environ).items()
                   if k.startswith("P2_")})
    return values


def load_retention_days(root):
    try:
        days = int(read_p2_values(root).get("P2_RETENTION_DAYS", ""))
        if not 1 <= days <= 365:
            raise ValueError
        return days
    except ValueError:
        raise ValueError("P2_RETENTION_DAYS_INVALID") from None


def load_login_settings(root: Path, environ: Mapping[str, str] | None = None):
    values = read_p2_values(root, environ)
    try:
        return LoginSettings(int(values.get("P2_API_ID", "")), values.get("P2_API_HASH", ""))
    except (ValueError, TypeError):
        raise ValueError("P2_CONFIG_INVALID: login/channels need only P2_API_ID and P2_API_HASH in .env") from None


def load_recorder_settings(root: Path, environ: Mapping[str, str] | None = None,
                           *, require_channels=True):
    values = read_p2_values(root, environ)
    try:
        aliases = json.loads(values.get("P2_CHANNELS", "") or "{}")
        if not isinstance(aliases, dict) or any(type(v) is not int for v in aliases.values()):
            raise ValueError
        if len(set(aliases.values())) != len(aliases):
            raise ValueError
        settings = RecorderSettings(
            int(values.get("P2_API_ID", "")), values.get("P2_API_HASH", ""),
            {chat: alias for alias, chat in aliases.items()},
            int(values.get("P2_RETENTION_DAYS", "")), values.get("P2_TERMS_REVIEWED_ON", ""),
        )
        if require_channels:
            validate_providers(settings.providers)
        return settings
    except (ValueError, TypeError):
        # JSON decoder and conversion exceptions may contain private config values.
        raise ValueError("P2_CONFIG_INVALID: check the five P2 keys in .env; see docs/p2_recorder.md") from None


def local_path(root: Path, relative: str) -> Path:
    path = root / relative
    if not path.resolve().is_relative_to(root.resolve()):
        raise ValueError("P2_PATH_OUTSIDE_REPOSITORY")
    # Refuse links/junctions inside the private/runtime paths, too.
    for parent in (path, *path.parents):
        if parent == root:
            break
        if parent.is_symlink() or parent.is_junction():
            raise ValueError("P2_LINKED_RUNTIME_PATH")
    return path
