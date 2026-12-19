"""Read-only multi-day MT5 historical session backfill for XAUUSD."""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from enum import StrEnum
from pathlib import Path

from trading_app.config import Settings, load_settings
from trading_app.mt5_gateway.interface import MT5MarketDataGateway
from trading_app.mt5_gateway.real import MT5GatewayError
from trading_app.services.mt5_recorder import build_real_xauusd_gateway

_SAFE_PREFIX = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")


class BackfillStatus(StrEnum):
    WRITTEN = "WRITTEN"
    SKIPPED_EXISTING = "SKIPPED_EXISTING"
    SKIPPED_WEEKEND = "SKIPPED_WEEKEND"
    FAILED = "FAILED"


@dataclass(frozen=True, slots=True)
class BackfillWindowResult:
    session_date: date
    start: datetime
    end: datetime
    run_id: str
    status: BackfillStatus
    manifest_path: Path | None = None
    error: str | None = None


@dataclass(frozen=True, slots=True)
class BackfillSummary:
    windows: tuple[BackfillWindowResult, ...]

    @property
    def written(self) -> int:
        return sum(window.status == BackfillStatus.WRITTEN for window in self.windows)

    @property
    def skipped_existing(self) -> int:
        return sum(
            window.status == BackfillStatus.SKIPPED_EXISTING for window in self.windows
        )

    @property
    def skipped_weekend(self) -> int:
        return sum(
            window.status == BackfillStatus.SKIPPED_WEEKEND for window in self.windows
        )

    @property
    def failed(self) -> int:
        return sum(window.status == BackfillStatus.FAILED for window in self.windows)


def run_history_backfill(
    settings: Settings,
    *,
    start_date: date,
    end_date: date,
    session_start: time,
    session_end: time,
    run_prefix: str,
    include_weekends: bool = False,
    gateway: MT5MarketDataGateway | None = None,
) -> BackfillSummary:
    """Download one fixed UTC session for each date in an inclusive range."""

    # The recorder imports storage, which exposes research helpers that import
    # this module. Only the actual backfill needs the recorder, not its callers.
    from trading_app.services.mt5_history_recorder import collect_historical_xauusd

    _validate_request(start_date, end_date, session_start, session_end, run_prefix)
    owned_gateway = gateway is None
    active_gateway = gateway if gateway is not None else build_real_xauusd_gateway(settings)
    windows: list[BackfillWindowResult] = []

    try:
        for session_date in _date_range(start_date, end_date):
            start = datetime.combine(session_date, session_start, tzinfo=UTC)
            end = datetime.combine(session_date, session_end, tzinfo=UTC)
            run_id = _run_id(run_prefix, session_date, session_start, session_end)
            if session_date.weekday() >= 5 and not include_weekends:
                windows.append(
                    BackfillWindowResult(
                        session_date=session_date,
                        start=start,
                        end=end,
                        run_id=run_id,
                        status=BackfillStatus.SKIPPED_WEEKEND,
                    )
                )
                continue
            try:
                result = collect_historical_xauusd(
                    settings,
                    start=start,
                    end=end,
                    run_id=run_id,
                    gateway=active_gateway,
                )
            except FileExistsError as exc:
                windows.append(
                    BackfillWindowResult(
                        session_date=session_date,
                        start=start,
                        end=end,
                        run_id=run_id,
                        status=BackfillStatus.SKIPPED_EXISTING,
                        error=str(exc),
                    )
                )
            except (LookupError, MT5GatewayError, OSError, ValueError) as exc:
                windows.append(
                    BackfillWindowResult(
                        session_date=session_date,
                        start=start,
                        end=end,
                        run_id=run_id,
                        status=BackfillStatus.FAILED,
                        error=str(exc),
                    )
                )
            else:
                windows.append(
                    BackfillWindowResult(
                        session_date=session_date,
                        start=start,
                        end=end,
                        run_id=run_id,
                        status=BackfillStatus.WRITTEN,
                        manifest_path=result.manifest_path,
                    )
                )
    finally:
        if owned_gateway and hasattr(active_gateway, "close"):
            active_gateway.close()  # type: ignore[attr-defined]

    return BackfillSummary(windows=tuple(windows))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Backfill fixed UTC XAUUSD sessions from local MT5 demo history."
    )
    parser.add_argument("--env-file", default=".env", help="dotenv file; defaults to .env")
    parser.add_argument("--from-date", required=True, help="inclusive YYYY-MM-DD")
    parser.add_argument("--to-date", required=True, help="inclusive YYYY-MM-DD")
    parser.add_argument("--session-start", required=True, help="UTC HH:MM")
    parser.add_argument("--session-end", required=True, help="UTC HH:MM")
    parser.add_argument("--run-prefix", required=True, help="immutable run ID prefix")
    parser.add_argument(
        "--include-weekends",
        action="store_true",
        help="request weekends too; disabled by default for XAUUSD",
    )
    args = parser.parse_args(argv)

    try:
        summary = run_history_backfill(
            load_settings(env_file=args.env_file),
            start_date=date.fromisoformat(args.from_date),
            end_date=date.fromisoformat(args.to_date),
            session_start=time.fromisoformat(args.session_start),
            session_end=time.fromisoformat(args.session_end),
            run_prefix=args.run_prefix,
            include_weekends=args.include_weekends,
        )
    except (MT5GatewayError, OSError, ValueError) as exc:
        print(f"MT5 history backfill failed safely: {exc}", file=sys.stderr)
        return 2

    for window in summary.windows:
        print(
            "backfill window "
            f"date={window.session_date} "
            f"run_id={window.run_id} "
            f"status={window.status.value} "
            f"manifest={window.manifest_path or '-'} "
            f"error={window.error or '-'}"
        )
    print(
        "backfill summary "
        f"written={summary.written} "
        f"skipped_existing={summary.skipped_existing} "
        f"skipped_weekend={summary.skipped_weekend} "
        f"failed={summary.failed}"
    )
    return 0 if summary.failed == 0 else 2


def _validate_request(
    start_date: date,
    end_date: date,
    session_start: time,
    session_end: time,
    run_prefix: str,
) -> None:
    if start_date > end_date:
        raise ValueError("from-date must not be after to-date")
    if (end_date - start_date).days > 30:
        raise ValueError("one backfill command is limited to 31 calendar days")
    if session_start.tzinfo is not None or session_end.tzinfo is not None:
        raise ValueError("session times must be plain UTC HH:MM values")
    if session_start.second or session_start.microsecond:
        raise ValueError("session-start must be on an exact minute boundary")
    if session_end.second or session_end.microsecond:
        raise ValueError("session-end must be on an exact minute boundary")
    if session_start >= session_end:
        raise ValueError("session-start must be before session-end on the same UTC date")
    if not _SAFE_PREFIX.fullmatch(run_prefix):
        raise ValueError("run-prefix contains unsupported characters")


def _date_range(start_date: date, end_date: date):
    current = start_date
    while current <= end_date:
        yield current
        current += timedelta(days=1)


def _run_id(prefix: str, session_date: date, start: time, end: time) -> str:
    return (
        f"{prefix}-{session_date.strftime('%Y%m%d')}-"
        f"{start.strftime('%H%M')}-{end.strftime('%H%M')}"
    )


if __name__ == "__main__":
    raise SystemExit(main())
