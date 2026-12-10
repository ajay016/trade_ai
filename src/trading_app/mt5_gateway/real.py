"""Read-only MetaTrader 5 market-data gateway.

This module intentionally exposes no order placement, position management, or
trade modification methods. It is only for reading local terminal market data.
"""

from __future__ import annotations

from calendar import monthcalendar
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from types import ModuleType
from typing import Any, Callable

from trading_app.schemas import (
    AvailabilityState,
    BarHistoryAvailability,
    BrokerSymbolMetadata,
    CanonicalSymbol,
    HistoricalMarketTick,
    MT5DemoIdentity,
    MarketBar,
    MarketTick,
    SymbolSpecification,
)
from trading_app.schemas import SourceTimestampStatus


class MT5GatewayError(RuntimeError):
    """Base class for safe MT5 read errors."""


class MT5UnavailableError(MT5GatewayError):
    """Raised when the local MT5 terminal/module cannot be initialized."""


class MT5DemoAccountRequiredError(MT5GatewayError):
    """Raised when MT5 reports a non-demo account."""


class MT5SymbolMissingError(MT5GatewayError):
    """Raised when the configured broker symbol is unavailable."""


class MT5StaleTickError(MT5GatewayError):
    """Raised when the latest tick is too old for collection."""


class MT5HistoryUnavailableError(MT5GatewayError):
    """Raised when MT5 cannot return the requested historical range."""


Clock = Callable[[], datetime]
HistoryOffsetResolver = Callable[[datetime], timedelta]


class MT5ReadOnlyGateway:
    """Read-only adapter around the official ``MetaTrader5`` Python module."""

    def __init__(
        self,
        *,
        canonical_symbol: CanonicalSymbol = CanonicalSymbol.XAUUSD,
        terminal_path: str | Path | None = None,
        max_tick_age: timedelta = timedelta(minutes=5),
        history_time_offset: timedelta = timedelta(0),
        history_time_offset_resolver: HistoryOffsetResolver | None = None,
        mt5_module: ModuleType | Any | None = None,
        clock: Clock | None = None,
    ) -> None:
        if canonical_symbol != CanonicalSymbol.XAUUSD:
            raise ValueError("the real MT5 reader currently supports XAUUSD only")
        if max_tick_age.total_seconds() <= 0:
            raise ValueError("max_tick_age must be positive")
        if abs(history_time_offset.total_seconds()) > timedelta(hours=14).total_seconds():
            raise ValueError("history_time_offset must be within 14 hours")

        self._canonical_symbol = canonical_symbol
        self._terminal_path = Path(terminal_path) if terminal_path else None
        self._max_tick_age = max_tick_age
        self._history_time_offset = history_time_offset
        self._history_time_offset_resolver = history_time_offset_resolver
        self._mt5 = mt5_module if mt5_module is not None else _import_mt5()
        self._clock = clock or _utc_now
        self._initialized = False

    def initialize(self) -> None:
        """Initialize the local MT5 terminal and verify demo mode if reported."""

        if self._initialized:
            return

        if self._terminal_path is None:
            initialized = self._mt5.initialize()
        else:
            initialized = self._mt5.initialize(path=str(self._terminal_path))

        if not initialized:
            raise MT5UnavailableError(f"MT5 initialize failed: {self._last_error()}")

        self._initialized = True
        self._verify_demo_account_if_available()

    def close(self) -> None:
        """Close the MT5 module connection when the underlying module supports it."""

        if self._initialized and hasattr(self._mt5, "shutdown"):
            self._mt5.shutdown()
        self._initialized = False

    def __enter__(self) -> MT5ReadOnlyGateway:
        self.initialize()
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    def get_demo_identity(self) -> MT5DemoIdentity:
        """Return only non-secret account identity fields after demo verification."""

        self._ensure_initialized()
        account = self._mt5.account_info() if hasattr(self._mt5, "account_info") else None
        if account is None:
            return MT5DemoIdentity(self._clock(), None, None, None, None)
        return MT5DemoIdentity(
            observed_at=self._clock(),
            server=_optional_string_attr(account, "server"),
            company=_optional_string_attr(account, "company"),
            currency=_optional_string_attr(account, "currency"),
            trade_mode=_optional_int(_attr(account, "trade_mode", None)),
        )

    def list_symbol_metadata(self) -> list[BrokerSymbolMetadata]:
        """Read the terminal symbol catalog without quotes or account identifiers."""

        self._ensure_initialized()
        if not hasattr(self._mt5, "symbols_get"):
            raise MT5UnavailableError("MT5 symbols_get is unavailable")
        rows = self._mt5.symbols_get()
        if rows is None:
            raise MT5UnavailableError(f"MT5 symbols_get failed: {self._last_error()}")
        observed_at = self._clock()
        return [
            BrokerSymbolMetadata(
                observed_at=observed_at,
                broker_symbol=str(_attr(row, "name", "")),
                path=_optional_string_attr(row, "path"),
                description=_optional_string_attr(row, "description"),
                currency_base=_optional_string_attr(row, "currency_base"),
                currency_profit=_optional_string_attr(row, "currency_profit"),
                digits=int(_attr(row, "digits", 0)),
                point=_decimal_value(_attr(row, "point", 0)),
                trade_mode=_optional_int(_attr(row, "trade_mode", None)),
                visible=bool(_attr(row, "visible", False)),
                selected=bool(_attr(row, "select", False)),
                custom=bool(_attr(row, "custom", False)),
                start_time=_optional_epoch_attr(row, "start_time"),
                expiration_time=_optional_epoch_attr(row, "expiration_time"),
            )
            for row in rows
            if str(_attr(row, "name", "")).strip()
        ]

    def probe_bar_availability(
        self, broker_symbol: str, timeframe: str, maximum_bars: int
    ) -> BarHistoryAvailability:
        """Read a capped native bar array and retain only count/time boundaries."""

        self._ensure_initialized()
        if maximum_bars <= 0 or maximum_bars > 1_000_000:
            raise ValueError("maximum_bars must be between 1 and 1000000")
        normalized = timeframe.upper()
        if normalized not in {"M1", "M5", "M15", "H1"}:
            raise ValueError("availability timeframe must be M1, M5, M15, or H1")
        timeframe_value = getattr(self._mt5, f"TIMEFRAME_{normalized}", None)
        if timeframe_value is None or not hasattr(self._mt5, "copy_rates_from_pos"):
            raise MT5HistoryUnavailableError(
                f"MT5 {normalized} copy_rates_from_pos is unavailable"
            )
        info = self._mt5.symbol_info(broker_symbol)
        if info is None:
            raise MT5SymbolMissingError(f"MT5 symbol not found: {broker_symbol!r}")
        was_visible = bool(_attr(info, "visible", False))
        if hasattr(self._mt5, "symbol_select") and not self._mt5.symbol_select(
            broker_symbol, True
        ):
            raise MT5SymbolMissingError(
                f"MT5 symbol could not be selected: {broker_symbol!r}"
            )
        try:
            rows = self._mt5.copy_rates_from_pos(
                broker_symbol, timeframe_value, 0, maximum_bars
            )
        finally:
            # Discovery may temporarily expose a symbol in Market Watch; restore
            # its prior visibility so the probe leaves terminal state unchanged.
            if not was_visible and hasattr(self._mt5, "symbol_select"):
                self._mt5.symbol_select(broker_symbol, False)
        observed_at = self._clock()
        if rows is None:
            raise MT5HistoryUnavailableError(
                f"MT5 bar availability failed for {broker_symbol!r}: {self._last_error()}"
            )
        if len(rows) == 0:
            return BarHistoryAvailability(
                observed_at=observed_at,
                broker_symbol=broker_symbol,
                timeframe=normalized,
                state=AvailabilityState.UNAVAILABLE,
                bar_count=0,
                first_bar_time=None,
                last_bar_time=None,
                requested_max_bars=maximum_bars,
                cap_reached=False,
            )
        times = sorted(
            _normalized_history_row_time(
                row,
                prefer_milliseconds=False,
                history_time_offset=self._history_time_offset,
                history_time_offset_resolver=self._history_time_offset_resolver,
            )
            for row in rows
        )
        return BarHistoryAvailability(
            observed_at=observed_at,
            broker_symbol=broker_symbol,
            timeframe=normalized,
            state=AvailabilityState.AVAILABLE,
            bar_count=len(rows),
            first_bar_time=times[0],
            last_bar_time=times[-1],
            requested_max_bars=maximum_bars,
            cap_reached=len(rows) >= maximum_bars,
        )

    def get_symbol_specification(self, broker_symbol: str) -> SymbolSpecification:
        """Return the current broker symbol specification for XAUUSD."""

        self._ensure_initialized()
        info = self._symbol_info_or_raise(broker_symbol)

        return SymbolSpecification(
            canonical_symbol=self._canonical_symbol,
            broker_symbol=broker_symbol,
            observed_at=self._clock(),
            digits=int(_attr(info, "digits", 0)),
            point=_decimal_attr(info, "point"),
            tick_size=_decimal_attr(info, "trade_tick_size", fallback=_attr(info, "point", 0)),
            tick_value=_decimal_attr(info, "trade_tick_value", allow_zero=True),
            contract_size=_decimal_attr(info, "trade_contract_size"),
            volume_min=_decimal_attr(info, "volume_min"),
            volume_max=_decimal_attr(info, "volume_max"),
            volume_step=_decimal_attr(info, "volume_step"),
            stops_level_points=int(_attr(info, "trade_stops_level", 0)),
            freeze_level_points=int(_attr(info, "trade_freeze_level", 0)),
            trade_enabled=_symbol_trade_enabled(self._mt5, info),
            filling_modes=(_string_attr(info, "filling_mode"),),
            currency_base=_optional_string_attr(info, "currency_base"),
            currency_profit=_optional_string_attr(info, "currency_profit"),
            raw=_safe_symbol_raw(info),
        )

    def get_latest_tick(self, broker_symbol: str) -> MarketTick:
        """Return the latest XAUUSD bid/ask tick with a local arrival timestamp."""

        self._ensure_initialized()
        self._symbol_info_or_raise(broker_symbol)

        received_at = self._clock()
        tick = self._mt5.symbol_info_tick(broker_symbol)
        if tick is None:
            raise MT5UnavailableError(f"MT5 returned no latest tick for {broker_symbol!r}")

        source_event_time = _tick_source_event_time(tick)
        event_time, timestamp_status = _trusted_event_time(
            source_event_time=source_event_time,
            received_at=received_at,
        )
        if (
            timestamp_status == SourceTimestampStatus.OK
            and received_at - event_time > self._max_tick_age
        ):
            age = received_at - event_time
            raise MT5StaleTickError(
                f"latest tick for {broker_symbol!r} is stale: {int(age.total_seconds())}s old"
            )

        return MarketTick(
            canonical_symbol=self._canonical_symbol,
            broker_symbol=broker_symbol,
            event_time=event_time,
            received_at=received_at,
            bid=_decimal_value(_attr(tick, "bid", 0)),
            ask=_decimal_value(_attr(tick, "ask", 0)),
            last=_optional_decimal_value(_attr(tick, "last", None)),
            volume=_optional_decimal_value(_attr(tick, "volume", None)),
            flags=int(_attr(tick, "flags", 0)),
            sequence_or_hash=_tick_sequence(tick),
            source_event_time=source_event_time,
            source_timestamp_status=timestamp_status,
            source_time_raw=_tick_source_time_raw(tick),
        )

    def get_ticks_range(
        self,
        broker_symbol: str,
        start: datetime,
        end: datetime,
    ) -> list[HistoricalMarketTick]:
        """Read ticks for a start-inclusive, end-exclusive UTC range."""

        self._ensure_initialized()
        self._symbol_info_or_raise(broker_symbol)
        start_utc, end_utc = _validated_history_range(start, end)
        copy_ticks_all = getattr(self._mt5, "COPY_TICKS_ALL", None)
        if copy_ticks_all is None or not hasattr(self._mt5, "copy_ticks_range"):
            raise MT5HistoryUnavailableError("MT5 copy_ticks_range is unavailable")

        query_start = start_utc + self._history_offset_for(start_utc)
        query_end = end_utc + self._history_offset_for(
            end_utc - timedelta(microseconds=1)
        )
        rows = self._mt5.copy_ticks_range(broker_symbol, query_start, query_end, copy_ticks_all)
        if rows is None:
            raise MT5HistoryUnavailableError(
                f"MT5 tick history request failed for {broker_symbol!r}: {self._last_error()}"
            )
        if len(rows) == 0:
            raise MT5HistoryUnavailableError(
                f"MT5 returned no ticks for {broker_symbol!r} in the requested UTC range"
            )

        retrieved_at = self._clock()
        try:
            converted = [
                _historical_tick_from_row(
                    row,
                    canonical_symbol=self._canonical_symbol,
                    broker_symbol=broker_symbol,
                    retrieved_at=retrieved_at,
                    history_time_offset=self._history_time_offset,
                    history_time_offset_resolver=self._history_time_offset_resolver,
                )
                for row in rows
            ]
            return [row for row in converted if start_utc <= row.event_time < end_utc]
        except (TypeError, ValueError) as exc:
            raise MT5HistoryUnavailableError(f"invalid MT5 historical tick row: {exc}") from exc

    def get_bars_range(
        self,
        broker_symbol: str,
        timeframe: str,
        start: datetime,
        end: datetime,
    ) -> list[MarketBar]:
        """Read supported broker-native bars for a UTC range."""

        self._ensure_initialized()
        info = self._symbol_info_or_raise(broker_symbol)
        was_visible = bool(_attr(info, "visible", False))
        start_utc, end_utc = _validated_history_range(start, end)
        normalized_timeframe = timeframe.upper()
        supported = ("M1", "M3", "M5", "M10", "M15", "M30", "H1", "H4", "D1")
        if normalized_timeframe not in supported:
            raise ValueError(
                "native MT5 timeframe must be one of: " + ", ".join(supported)
            )
        timeframe_value = getattr(
            self._mt5,
            f"TIMEFRAME_{normalized_timeframe}",
            None,
        )
        if timeframe_value is None or not hasattr(self._mt5, "copy_rates_range"):
            raise MT5HistoryUnavailableError(
                f"MT5 {normalized_timeframe} copy_rates_range is unavailable"
            )

        query_start = start_utc + self._history_offset_for(start_utc)
        query_end = end_utc + self._history_offset_for(
            end_utc - timedelta(microseconds=1)
        )
        try:
            rows = self._mt5.copy_rates_range(
                broker_symbol,
                timeframe_value,
                query_start,
                query_end,
            )
        finally:
            # Historical context reads may temporarily expose hidden symbols.
            # Restore Market Watch state after the read-only request finishes.
            if not was_visible and hasattr(self._mt5, "symbol_select"):
                self._mt5.symbol_select(broker_symbol, False)
        if rows is None:
            raise MT5HistoryUnavailableError(
                f"MT5 bar history request failed for {broker_symbol!r}: {self._last_error()}"
            )
        if len(rows) == 0:
            raise MT5HistoryUnavailableError(
                f"MT5 returned no {normalized_timeframe} bars for {broker_symbol!r} "
                "in the requested UTC range"
            )

        retrieved_at = self._clock()
        try:
            converted = [
                _bar_from_row(
                    row,
                    canonical_symbol=self._canonical_symbol,
                    broker_symbol=broker_symbol,
                    timeframe=normalized_timeframe,
                    retrieved_at=retrieved_at,
                    history_time_offset=self._history_time_offset,
                    history_time_offset_resolver=self._history_time_offset_resolver,
                )
                for row in rows
            ]
            return [row for row in converted if start_utc <= row.start_time < end_utc]
        except (TypeError, ValueError) as exc:
            raise MT5HistoryUnavailableError(f"invalid MT5 historical bar row: {exc}") from exc

    def _ensure_initialized(self) -> None:
        if not self._initialized:
            self.initialize()

    def _history_offset_for(self, instant: datetime) -> timedelta:
        if self._history_time_offset_resolver is None:
            return self._history_time_offset
        value = self._history_time_offset_resolver(instant)
        if abs(value.total_seconds()) > timedelta(hours=14).total_seconds():
            raise ValueError("resolved history time offset must be within 14 hours")
        return value

    def _verify_demo_account_if_available(self) -> None:
        if not hasattr(self._mt5, "account_info"):
            return

        account_info = self._mt5.account_info()
        if account_info is None:
            return

        reported_mode = getattr(account_info, "trade_mode", None)
        demo_mode = getattr(self._mt5, "ACCOUNT_TRADE_MODE_DEMO", 0)
        if reported_mode is not None and reported_mode != demo_mode:
            raise MT5DemoAccountRequiredError(
                f"MT5 account is not demo; reported trade_mode={reported_mode!r}"
            )

    def _symbol_info_or_raise(self, broker_symbol: str) -> Any:
        if not broker_symbol.strip():
            raise ValueError("broker_symbol must not be empty")

        info = self._mt5.symbol_info(broker_symbol)
        if info is None:
            raise MT5SymbolMissingError(f"MT5 symbol not found: {broker_symbol!r}")

        if hasattr(self._mt5, "symbol_select") and not self._mt5.symbol_select(broker_symbol, True):
            raise MT5SymbolMissingError(f"MT5 symbol could not be selected: {broker_symbol!r}")

        return info

    def _last_error(self) -> str:
        if not hasattr(self._mt5, "last_error"):
            return "unknown"
        return repr(self._mt5.last_error())


def _import_mt5() -> ModuleType:
    try:
        import MetaTrader5  # type: ignore[import-not-found]
    except ImportError as exc:
        raise MT5UnavailableError(
            "MetaTrader5 package is not installed; install the mt5 optional dependency"
        ) from exc
    return MetaTrader5


def _utc_now() -> datetime:
    return datetime.now(tz=UTC)


def _attr(value: Any, name: str, fallback: Any = None) -> Any:
    return getattr(value, name, fallback)


def _decimal_attr(value: Any, name: str, fallback: Any = None, allow_zero: bool = False) -> Decimal:
    raw = _attr(value, name, fallback)
    decimal = _decimal_value(raw)
    if decimal < 0 or (decimal == 0 and not allow_zero):
        raise MT5UnavailableError(f"MT5 symbol field {name!r} must be positive")
    return decimal


def _decimal_value(value: Any) -> Decimal:
    return Decimal(str(value))


def _optional_decimal_value(value: Any) -> Decimal | None:
    if value is None:
        return None
    decimal = _decimal_value(value)
    return decimal if decimal > 0 else None


def _nonnegative_decimal_value(value: Any) -> Decimal:
    decimal = _decimal_value(value)
    if decimal < 0:
        raise ValueError("value must be non-negative")
    return decimal


def _string_attr(value: Any, name: str) -> str:
    return str(_attr(value, name, "UNKNOWN"))


def _optional_string_attr(value: Any, name: str) -> str | None:
    raw = _attr(value, name, None)
    return str(raw) if raw else None


def _optional_epoch_attr(value: Any, name: str) -> datetime | None:
    raw = _attr(value, name, None)
    if raw in (None, 0):
        return None
    return datetime.fromtimestamp(int(raw), tz=UTC)


def _symbol_trade_enabled(mt5: Any, info: Any) -> bool:
    trade_mode = _attr(info, "trade_mode", None)
    disabled_mode = getattr(mt5, "SYMBOL_TRADE_MODE_DISABLED", None)
    if trade_mode is None or disabled_mode is None:
        return True
    return trade_mode != disabled_mode


def _tick_source_event_time(tick: Any) -> datetime | None:
    time_msc = _attr(tick, "time_msc", None)
    if time_msc:
        return datetime.fromtimestamp(int(time_msc) / 1000, tz=UTC)

    timestamp = _attr(tick, "time", None)
    if timestamp:
        return datetime.fromtimestamp(int(timestamp), tz=UTC)

    return None


def _trusted_event_time(
    *,
    source_event_time: datetime | None,
    received_at: datetime,
    future_tolerance: timedelta = timedelta(seconds=5),
) -> tuple[datetime, SourceTimestampStatus]:
    if source_event_time is None:
        return received_at, SourceTimestampStatus.MISSING
    if source_event_time > received_at + future_tolerance:
        return received_at, SourceTimestampStatus.FUTURE_ADJUSTED
    if source_event_time > received_at:
        return received_at, SourceTimestampStatus.FUTURE_ADJUSTED
    return source_event_time, SourceTimestampStatus.OK


def _tick_sequence(tick: Any) -> str | None:
    time_msc = _attr(tick, "time_msc", None)
    flags = _attr(tick, "flags", None)
    if time_msc is None and flags is None:
        return None
    return f"mt5:{time_msc}:{flags}"


def _tick_source_time_raw(tick: Any) -> dict[str, int | None]:
    return {
        "time": _attr(tick, "time", None),
        "time_msc": _attr(tick, "time_msc", None),
    }


def _safe_symbol_raw(info: Any) -> dict[str, object]:
    fields = (
        "name",
        "path",
        "digits",
        "point",
        "trade_tick_size",
        "trade_tick_value",
        "trade_contract_size",
        "volume_min",
        "volume_max",
        "volume_step",
        "trade_stops_level",
        "trade_freeze_level",
        "trade_mode",
        "filling_mode",
        "currency_base",
        "currency_profit",
    )
    return {field: _attr(info, field, None) for field in fields}


def _validated_history_range(start: datetime, end: datetime) -> tuple[datetime, datetime]:
    if start.tzinfo is None or end.tzinfo is None:
        raise ValueError("historical MT5 range timestamps must include a timezone")
    start_utc = start.astimezone(UTC)
    end_utc = end.astimezone(UTC)
    if start_utc >= end_utc:
        raise ValueError("historical MT5 range start must be before end")
    return start_utc, end_utc


def _historical_tick_from_row(
    row: Any,
    *,
    canonical_symbol: CanonicalSymbol,
    broker_symbol: str,
    retrieved_at: datetime,
    history_time_offset: timedelta,
    history_time_offset_resolver: HistoryOffsetResolver | None = None,
) -> HistoricalMarketTick:
    event_time = _normalized_history_row_time(
        row,
        prefer_milliseconds=True,
        history_time_offset=history_time_offset,
        history_time_offset_resolver=history_time_offset_resolver,
    )
    return HistoricalMarketTick(
        canonical_symbol=canonical_symbol,
        broker_symbol=broker_symbol,
        event_time=event_time,
        retrieved_at=retrieved_at,
        bid=_decimal_value(_row_value(row, "bid")),
        ask=_decimal_value(_row_value(row, "ask")),
        last=_optional_decimal_value(_row_value(row, "last", None)),
        volume=_optional_decimal_value(_row_value(row, "volume", None)),
        volume_real=_optional_decimal_value(_row_value(row, "volume_real", None)),
        flags=int(_row_value(row, "flags", 0)),
        source_time_raw={
            "time": _optional_int(_row_value(row, "time", None)),
            "time_msc": _optional_int(_row_value(row, "time_msc", None)),
        },
    )


def _bar_from_row(
    row: Any,
    *,
    canonical_symbol: CanonicalSymbol,
    broker_symbol: str,
    timeframe: str,
    retrieved_at: datetime,
    history_time_offset: timedelta,
    history_time_offset_resolver: HistoryOffsetResolver | None = None,
) -> MarketBar:
    return MarketBar(
        canonical_symbol=canonical_symbol,
        broker_symbol=broker_symbol,
        timeframe=timeframe,
        start_time=_normalized_history_row_time(
            row,
            prefer_milliseconds=False,
            history_time_offset=history_time_offset,
            history_time_offset_resolver=history_time_offset_resolver,
        ),
        retrieved_at=retrieved_at,
        open=_decimal_value(_row_value(row, "open")),
        high=_decimal_value(_row_value(row, "high")),
        low=_decimal_value(_row_value(row, "low")),
        close=_decimal_value(_row_value(row, "close")),
        tick_volume=int(_row_value(row, "tick_volume", 0)),
        spread_points=int(_row_value(row, "spread", 0)),
        real_volume=_nonnegative_decimal_value(_row_value(row, "real_volume", 0)),
        source_time_raw={"time": _optional_int(_row_value(row, "time", None))},
    )


def _history_row_time(row: Any, *, prefer_milliseconds: bool) -> datetime:
    time_msc = _row_value(row, "time_msc", None) if prefer_milliseconds else None
    if time_msc:
        return datetime.fromtimestamp(int(time_msc) / 1000, tz=UTC)
    timestamp = _row_value(row, "time", None)
    if not timestamp:
        raise ValueError("history row has no source timestamp")
    return datetime.fromtimestamp(int(timestamp), tz=UTC)


def _normalized_history_row_time(
    row: Any,
    *,
    prefer_milliseconds: bool,
    history_time_offset: timedelta,
    history_time_offset_resolver: HistoryOffsetResolver | None,
) -> datetime:
    raw = _history_row_time(row, prefer_milliseconds=prefer_milliseconds)
    if history_time_offset_resolver is None:
        return raw - history_time_offset
    candidate = raw - history_time_offset_resolver(raw)
    return raw - history_time_offset_resolver(candidate)


def icmarkets_us_dst_history_offset(instant: datetime) -> timedelta:
    """Return ICMarkets GMT+2/GMT+3 server offset using US DST boundaries."""

    if instant.tzinfo is None or instant.utcoffset() is None:
        raise ValueError("ICMarkets history offset requires a timezone-aware timestamp")
    utc = instant.astimezone(UTC)
    start_day = _nth_sunday(utc.year, 3, 2)
    end_day = _nth_sunday(utc.year, 11, 1)
    start = datetime(utc.year, 3, start_day, 7, 0, tzinfo=UTC)
    end = datetime(utc.year, 11, end_day, 6, 0, tzinfo=UTC)
    return timedelta(hours=3 if start <= utc < end else 2)


def _nth_sunday(year: int, month: int, occurrence: int) -> int:
    sundays = [week[-1] for week in monthcalendar(year, month) if week[-1] != 0]
    return sundays[occurrence - 1]


def _row_value(row: Any, name: str, default: Any = None) -> Any:
    if isinstance(row, dict):
        return row.get(name, default)
    try:
        return row[name]
    except (IndexError, KeyError, TypeError, ValueError):
        return getattr(row, name, default)


def _optional_int(value: Any) -> int | None:
    if value is None:
        return None
    return int(value)
