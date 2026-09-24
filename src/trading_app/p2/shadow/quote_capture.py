"""Bounded read-only MT5 snapshots, durable capture runs and verifiable exports."""

from dataclasses import fields
from datetime import UTC, datetime
from decimal import Decimal
import json
import os
import time
import uuid

from trading_app.p2.shadow.inputs import Assumptions, Quote, fingerprint, number, timestamp, validate_quotes
from trading_app.p2.shadow.scenario import bind, bound_assumptions, validate as validate_scenario
from trading_app.p2.storage.journal import atomic_json, encode, utcnow
from trading_app.config import HistoryOffsetMode
from trading_app.mt5_gateway.real import icmarkets_us_dst_history_offset

VERSION = "p2-quote-capture-1.0.0"
GOLD_SYMBOLS = {"ICMarkets": {"XAUUSD"}, "Exness": {"XAUUSD", "XAUUSDm", "XAUUSDr", "XAUUSDz"}}


class CaptureError(RuntimeError):
    pass


class AccountInfoUnavailable(CaptureError):
    """No identity evidence; monitoring may retry, order submission may not."""

    def __init__(self):
        super().__init__("P2_MT5_ACCOUNT_INFO_UNAVAILABLE")


class LocalMT5Source:
    """Expose only initialization, identity/spec reads, latest quote and shutdown.

    Keep P1's existing reader untouched. P2 stamps receipt AFTER the blocking
    terminal call and never replaces a missing/future source clock with receipt.
    """

    allowed_brokers = frozenset(GOLD_SYMBOLS)

    def __init__(self, settings, *, module=None, clock=utcnow, source_clock="utc"):
        if (not settings.allow_real_mt5 or settings.account_type != "demo" or
                settings.broker_name not in self.allowed_brokers or
                settings.canonical_symbol != "XAUUSD" or
                settings.broker_symbol not in GOLD_SYMBOLS.get(settings.broker_name, set()) or not settings.broker_server):
            raise CaptureError("P2_CAPTURE_CONFIG_INVALID")
        if module is None:
            import MetaTrader5 as module
        self.module, self.settings, self.clock = module, settings, clock
        if (settings.broker_name == "Exness" and source_clock != "utc") or source_clock not in {"utc", "icmarkets-server"} or (source_clock == "icmarkets-server" and
                settings.mt5_history_offset_mode != HistoryOffsetMode.ICMARKETS_US_DST):
            raise CaptureError("P2_CAPTURE_SOURCE_CLOCK_CONFIG_INVALID")
        self.source_clock = source_clock
        self._account_token = None  # Memory-only identity check; never serialized or logged.

    def initialize(self):
        kwargs = {"timeout": 10000}
        if self.settings.mt5_terminal_path:
            kwargs["path"] = str(self.settings.mt5_terminal_path)
        if not self.module.initialize(**kwargs):
            self.module.shutdown()
            raise CaptureError("P2_MT5_CONNECTION_FAILED")
        self.check_identity()

    def check_identity(self):
        identity = self.module.account_info()
        if identity is None:
            # Preserve the bound token across outages: a different account after
            # recovery must still fail the identity check.
            raise AccountInfoUnavailable()
        server = getattr(identity, "server", None)
        if (getattr(identity, "trade_mode", None) != 0 or server != self.settings.broker_server or
                not server or self.settings.broker_name.lower() not in server.lower() or
                getattr(identity, "currency", None) != "USD" or getattr(identity, "login", None) is None):
            raise CaptureError("P2_MT5_IDENTITY_MISMATCH")
        token = identity.login
        if self._account_token is not None and token != self._account_token:
            raise CaptureError("P2_MT5_IDENTITY_CHANGED")
        self._account_token = token
        return identity

    def specification(self):
        self.check_identity()
        spec = self.module.symbol_info(self.settings.broker_symbol)
        if spec is None:
            raise CaptureError("P2_MT5_SYMBOL_UNAVAILABLE")
        if not getattr(spec, "visible", False) and not self.module.symbol_select(self.settings.broker_symbol, True):
            raise CaptureError("P2_MT5_SYMBOL_UNAVAILABLE")
        if getattr(spec, "currency_profit", None) != "USD":
            raise CaptureError("P2_MT5_PROFIT_CURRENCY_UNSUPPORTED")
        if self.settings.broker_name == "Exness" and getattr(spec, "currency_base", None) != "XAU":
            raise CaptureError("P2_MT5_GOLD_CONTRACT_UNVERIFIED")
        def decimal(name, positive=True):
            return number(getattr(spec, name, None), positive=positive)
        point = decimal("point")
        # Whitelist scalar broker facts; exclude account identifiers and raw bags.
        return {"observed_at": self.clock().isoformat(), "broker": self.settings.broker_name, "symbol": "XAUUSD",
                "broker_symbol": self.settings.broker_symbol,
                "account_type": "demo", "currency_profit": "USD", "server_matches_config": True,
                "contract_size": str(decimal("trade_contract_size")), "volume_min": str(decimal("volume_min")),
                "volume_max": str(decimal("volume_max")), "volume_step": str(decimal("volume_step")),
                "tick_size": str(decimal("trade_tick_size")), "point": str(point),
                "stops_distance": str(point * decimal("trade_stops_level", False)),
                "freeze_distance": str(point * decimal("trade_freeze_level", False)),
                "trade_enabled": getattr(spec, "trade_mode", None) == getattr(self.module, "SYMBOL_TRADE_MODE_FULL", 4),
                "commission_per_lot_per_side": None,
                "commission_evidence": "NOT_OBSERVED_NO_DEALS_REQUESTED"}

    def poll(self):
        raw = self.module.symbol_info_tick(self.settings.broker_symbol)
        connected = getattr(self.module.terminal_info(), "connected", None)
        received = self.clock()
        if raw is None:
            raise CaptureError("P2_MT5_QUOTE_UNAVAILABLE")
        raw_msc = getattr(raw, "time_msc", None)
        raw_seconds = getattr(raw, "time", None)
        source = (datetime.fromtimestamp(raw_msc / 1000, UTC) if raw_msc else
                  datetime.fromtimestamp(raw_seconds, UTC) if raw_seconds else None)
        original_source = source
        offset = 0
        if source and self.source_clock == "icmarkets-server":
            # Explicit existing broker-clock convention, NOT an offset fitted to
            # make a quote appear fresh. Independent PC clock skew still fails.
            delta = icmarkets_us_dst_history_offset(received)
            source -= delta
            offset = int(delta.total_seconds())
        sample = {"received_at": received.isoformat(), "terminal_connected": connected if type(connected) is bool else None,
                  "raw_time_msc": raw_msc,
                  "raw_time_seconds": raw_seconds, "event_at": source.isoformat() if source else None,
                  "original_source_at": original_source.isoformat() if original_source else None,
                  "source_clock_offset_seconds": offset,
                  "bid": str(getattr(raw, "bid", None)), "ask": str(getattr(raw, "ask", None))}
        # A cached quote can look recent after disconnection. Preserve its clocks,
        # but never certify that snapshot as a usable connected broker feed.
        if connected is not True:
            sample["quality"] = "TERMINAL_DISCONNECTED" if connected is False else "TERMINAL_CONNECTION_UNKNOWN"
        elif source is None:
            sample["quality"] = "SOURCE_TIME_MISSING"
        elif source > received:
            sample["quality"] = "SOURCE_TIME_FUTURE"
        elif (received - source).total_seconds() > self.settings.mt5_max_tick_age_seconds:
            sample["quality"] = "STALE_QUOTE"
        else:
            sample["quality"] = "OK"
        return sample

    def close(self):
        self.module.shutdown()


class CaptureLog:
    """Fsynced hash chain; inspect ignores only an incomplete trailing commit."""

    def __init__(self, directory):
        self.directory = directory
        directory.mkdir(parents=True, exist_ok=False)
        self.path = directory / "capture.jsonl"
        self.previous = "0" * 64

    def append(self, kind, payload):
        row = {"version": VERSION, "previous": self.previous, "kind": kind, "payload": payload}
        digest = fingerprint(row)
        with self.path.open("ab") as stream:
            stream.write(encode(row | {"digest": digest}))
            stream.flush()
            os.fsync(stream.fileno())
        self.previous = digest


def read_log(directory):
    path = directory / "capture.jsonl"
    if path.stat().st_size > 64_000_000:
        raise CaptureError("P2_CAPTURE_FILE_LIMIT")
    rows, previous, torn = [], "0" * 64, False
    with path.open("rb") as stream:
        for line in stream:
            if not line.endswith(b"\n"):
                torn = True
                break
            try:
                row = json.loads(line)
                digest = row.pop("digest")
                if row["version"] != VERSION or row["previous"] != previous or fingerprint(row) != digest:
                    raise ValueError()
                previous = digest
                rows.append(row)
            except (ValueError, KeyError, TypeError):
                raise CaptureError("P2_CAPTURE_HASH_MISMATCH") from None
    if not rows or rows[0]["kind"] != "START":
        raise CaptureError("P2_CAPTURE_LOG_INVALID")
    return rows, previous, torn


def materialize(directory):
    """Rebuild from committed samples; never fabricate gaps or original receipts."""
    rows, digest, torn = read_log(directory)
    start = rows[0]["payload"]
    spec = start["specification"]
    scenario_binding = start.get('scenario_binding')
    if scenario_binding is not None:
        # A snapshot is accepted only from the first committed START record.
        bound_assumptions({'scenario_binding': scenario_binding, 'started_at': start['started_at'],
                           'ended_at': None}, scenario_binding['plan']['provider'])
        if bind(scenario_binding['plan'], spec, start['started_at']) != scenario_binding:
            raise CaptureError('P2_SCENARIO_BINDING_INVALID')
    quotes, duplicates, problems, raw_spreads = [], 0, [], []
    for row in rows[1:]:
        if row["kind"] == "ISSUE":
            problems.append(row["payload"]["code"])
        if row["kind"] != "SAMPLE":
            continue
        sample = row["payload"]
        try:
            bid, ask = number(sample["bid"], positive=True), number(sample["ask"], positive=True)
            if ask >= bid:
                raw_spreads.append(ask - bid)
        except ValueError:
            pass
        if sample["quality"] != "OK":
            problems.append(sample["quality"])
            continue
        try:
            quote = Quote(event_at=sample["event_at"], received_at=sample["received_at"],
                          bid=sample["bid"], ask=sample["ask"], broker=spec["broker"], symbol=spec["symbol"],
                          provenance=start["provenance"], tradable=spec["trade_enabled"],
                          reject_entry=False, reject_exit=False, reject_modify=False)
        except ValueError:
            problems.append("INVALID_BID_ASK")
            continue
        if quotes:
            prior = quotes[-1]
            if timestamp(quote.event_at) == timestamp(prior.event_at) and (quote.bid, quote.ask) == (prior.bid, prior.ask):
                duplicates += 1
                continue
            if (timestamp(quote.event_at) <= timestamp(prior.event_at) or
                    timestamp(quote.received_at) <= timestamp(prior.received_at)):
                problems.append("AMBIGUOUS_OR_REGRESSING_QUOTE")
                continue
        quotes.append(quote)
    completed = rows[-1]["kind"] == "END" and not torn
    end = rows[-1]["payload"] if completed else {}
    if not completed:
        problems.append("INTERRUPTED_CAPTURE")
    if end.get("state") == "FAILED":
        problems.append("CAPTURE_FAILED")
    # A sampled feed is never complete tick history. Export a validated sequence
    # only for a clean completed run; raw anomalous samples stay inspectable.
    exportable = bool(quotes) and completed and not problems
    quote_path = directory / "quotes.jsonl"
    if exportable:
        validate_quotes(quotes)
        temporary = quote_path.with_suffix(".tmp")
        with temporary.open("wb") as stream:
            for quote in quotes:
                stream.write(encode(quote.to_dict()))
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, quote_path)
    else:
        quote_path.unlink(missing_ok=True)
    template = {field.name: None for field in fields(Assumptions)}
    for field in ("broker", "symbol", "contract_size", "volume_min", "volume_max", "volume_step",
                  "stops_distance", "freeze_distance"):
        template[field] = spec[field]
    template.update(evidence="SYNTHETIC" if start["provenance"] == "SYNTHETIC" else "UNVERIFIED_SCENARIO",
                    valid_from=start["started_at"], valid_until=end.get("ended_at"))
    atomic_json(directory / "replay_assumptions.template.json", template)
    spreads = [Decimal(q.ask) - Decimal(q.bid) for q in quotes]
    ages = [(timestamp(q.received_at) - timestamp(q.event_at)).total_seconds() for q in quotes]
    gaps = [(timestamp(b.event_at) - timestamp(a.event_at)).total_seconds() for a, b in zip(quotes, quotes[1:])]
    report = {"status": "P2_QUOTES_CAPTURED" if exportable else "P2_QUOTES_NOT_REPLAY_READY",
              "run_id": directory.name, "version": VERSION, "state": end.get("state", "INTERRUPTED"),
              "started_at": start["started_at"], "ended_at": end.get("ended_at"),
              "samples": sum(row["kind"] == "SAMPLE" for row in rows), "distinct_quotes": len(quotes),
              "duplicate_snapshots": duplicates, "issues": sorted(set(problems)),
              "capture_digest": digest, "quote_fingerprint": fingerprint([q.to_dict() for q in quotes]),
              "quotes_exported": exportable, "spread_min": str(min(spreads)) if spreads else None,
              "spread_max": str(max(spreads)) if spreads else None,
              "raw_snapshot_spread_min": str(min(raw_spreads)) if raw_spreads else None,
              "raw_snapshot_spread_max": str(max(raw_spreads)) if raw_spreads else None,
              "raw_spread_time_quality_independent": True,
              "quote_age_seconds_min": min(ages) if ages else None,
              "quote_age_seconds_max": max(ages) if ages else None,
              "max_observed_quote_gap_seconds": max(gaps) if gaps else None,
              "measured_symbol_facts": {key: spec[key] for key in ("contract_size", "volume_min", "volume_max",
                                        "volume_step", "stops_distance", "freeze_distance")},
              "coverage": "LATEST_TICK_POLLING_MISSED_INTERMEDIATE_TICKS_POSSIBLE",
              "source_clock": start.get("source_clock", "utc"),
              "broker": spec["broker"], "broker_symbol": spec.get("broker_symbol", spec["symbol"]),
              "quote_provenance": start["provenance"],
              "commission_measured": False, "replay_assumptions_complete": scenario_binding is not None,
              "orders_enabled": False, "execution_eligible": False}
    if scenario_binding is not None:
        report['scenario_binding'] = scenario_binding
    atomic_json(directory / "summary.json", report)
    # Verify exported bytes, not only the sequence in memory.
    if exportable:
        saved = [Quote(**json.loads(line)) for line in quote_path.read_text().splitlines()]
        if saved != quotes:
            raise CaptureError("P2_CAPTURE_EXPORT_VERIFICATION_FAILED")
    return report


def capture(source, market_dir, *, seconds, interval, stop, clock=utcnow, monotonic=time.monotonic,
            sleep=time.sleep, status_path=None, scenario=None, on_started=None):
    if not 1 <= seconds <= 3600 or not 0.1 <= interval <= 5:
        raise CaptureError("P2_CAPTURE_BOUNDS_INVALID")
    if scenario is not None:
        validate_scenario(scenario)
    started = clock()
    directory = market_dir / (started.strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8])
    log, state = None, "STOPPED"
    try:
        source.initialize()
        spec = source.specification()
        start_at = clock().isoformat()
        binding = bind(scenario, spec, start_at) if scenario is not None else None
        log = CaptureLog(directory)
        log.append("START", {"started_at": start_at, "specification": spec,
                             "provenance": "SYNTHETIC" if getattr(source, "synthetic", False) else "LIVE_CAPTURE",
                             "source_clock": getattr(source, "source_clock", "synthetic"),
                             "interval_seconds": interval, "duration_seconds": seconds,
                             **({'scenario_binding': binding} if binding is not None else {})})
        atomic_json(market_dir / "latest.json", {"run_id": directory.name})
        if on_started is not None:
            on_started(directory.name)  # Durable coordinator link before any sample.
        deadline = monotonic() + seconds
        attempts, failures = 0, 0
        while monotonic() < deadline and not stop.is_set():
            attempts += 1
            try:
                current = source.specification()
                if {k: v for k, v in current.items() if k != "observed_at"} != {k: v for k, v in spec.items() if k != "observed_at"}:
                    raise CaptureError("P2_MT5_SPEC_CHANGED")
                sample = source.poll()
                log.append("SAMPLE", sample)
                failures = 0
                if status_path:
                    atomic_json(status_path, {"state": "CAPTURING", "heartbeat_at": clock().isoformat(),
                                             "run_id": directory.name, "attempts": attempts,
                                             "last_sample_quality": sample["quality"], "orders_enabled": False})
            except CaptureError as error:
                log.append("ISSUE", {"at": clock().isoformat(), "code": str(error)})
                failures += 1
                if str(error) not in {"P2_MT5_QUOTE_UNAVAILABLE", "P2_MT5_CONNECTION_FAILED"} or failures >= 3:
                    raise
                source.close()
                source.initialize()
            sleep(min(interval, max(0, deadline - monotonic())))
    except Exception:
        state = "FAILED"
        raise
    finally:
        source.close()
        if log:
            log.append("END", {"ended_at": clock().isoformat(), "state": state})
            report = materialize(directory)
            if status_path:
                atomic_json(status_path, report | {"heartbeat_at": clock().isoformat()})
    return report
