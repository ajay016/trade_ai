"""Foreground paired Telegram/broker read-only collection. No order APIs."""

import argparse
import asyncio
from contextlib import ExitStack
from dataclasses import replace
import json
from pathlib import Path
import re
from threading import Event

from trading_app.config import HistoryOffsetMode, load_settings
from trading_app.p2.config import load_recorder_settings, local_path
from trading_app.p2.recorder import Recorder, read_status
from trading_app.p2.shadow.quote_capture import LocalMT5Source, capture, materialize
from trading_app.p2.shadow.inputs import timestamp
from trading_app.p2.shadow.scenario import load as load_scenario
from trading_app.p2.storage.journal import Journal, WriterLock, atomic_json, utcnow
from trading_app.p2.telegram_gateway.telethon_source import TelethonSource


async def paired_jobs(quote_job, telegram_job, stop, seconds):
    """Cancel the sibling on failure; a stopped task never leaves an orphan collector."""
    quotes = asyncio.create_task(asyncio.to_thread(quote_job))
    telegram = asyncio.create_task(telegram_job)
    try:
        done, pending = await asyncio.wait({quotes, telegram}, timeout=seconds + 30,
                                           return_when=asyncio.FIRST_EXCEPTION)
        for task in done:
            if task.exception():
                raise task.exception()
        if pending:
            raise RuntimeError("P2_CAPTURE_DURATION_EXCEEDED")
        return quotes.result()
    finally:
        stop.set()
        if not telegram.done():
            telegram.cancel()
        await asyncio.gather(telegram, return_exceptions=True)
        # to_thread cancellation cannot stop a terminal call. Wait for the bounded
        # call/loop cleanup before releasing its process lock or returning to owner.
        await asyncio.shield(asyncio.gather(quotes, return_exceptions=True))


def selected_run(root, run_id):
    market = local_path(root, "data/p2/market")
    if run_id == "latest":
        run_id = json.loads((market / "latest.json").read_text())["run_id"]
    if not re.fullmatch(r"\d{8}T\d{6}Z-[a-f0-9]{8}", run_id):
        raise ValueError("P2_CAPTURE_RUN_ID_INVALID")
    return local_path(root, "data/p2/market/" + run_id)


def run(root, *, seconds, interval, quotes_only=False, terminal_path=None, expected_server=None, source_clock="utc",
        scenario_file=None, on_started=None, broker=None, broker_symbol=None):
    if not (root / "pyproject.toml").is_file():
        raise ValueError("P2_RUN_FROM_REPOSITORY_ROOT")
    if not 1 <= seconds <= 3600 or not 0.1 <= interval <= 5:
        raise ValueError("P2_CAPTURE_BOUNDS_INVALID")
    from trading_app.services.p2_shadow_replay import market_path
    scenario = load_scenario(market_path(root, scenario_file)) if scenario_file else None
    if scenario is not None and quotes_only:
        raise ValueError('P2_SCENARIO_PAIRED_CAPTURE_REQUIRED')
    settings = load_settings(root / ".env")
    if broker:
        if broker not in {'ICMarkets', 'Exness'} or not expected_server or not broker_symbol:
            raise ValueError('P2_BROKER_OVERRIDE_REQUIRES_SERVER_AND_SYMBOL')
        settings = replace(settings, broker_name=broker, broker_symbol=broker_symbol)
    elif broker_symbol:
        raise ValueError('P2_BROKER_OVERRIDE_REQUIRES_SERVER_AND_SYMBOL')
    # Overrides are confined to P2; the shared .env and P1 broker stay untouched.
    if settings.broker_name == 'Exness':
        settings = replace(settings, mt5_history_offset_mode=HistoryOffsetMode.FIXED, mt5_history_time_offset_hours=0)
    if terminal_path:
        settings = replace(settings, mt5_terminal_path=Path(terminal_path))
    if expected_server:
        settings = replace(settings, broker_server=expected_server)
    source = LocalMT5Source(settings, source_clock=source_clock)
    stop = Event()
    status_path = local_path(root, "data/p2/state/quotes_status.json")
    with ExitStack() as stack:
        stack.enter_context(WriterLock(local_path(root, ".secrets/p2/quotes.lock")))
        if not quotes_only:
            stack.enter_context(WriterLock(local_path(root, ".secrets/p2/process.lock")))
            telegram_settings = load_recorder_settings(root)
            if scenario is not None and scenario['provider'] not in telegram_settings.providers.values():
                raise ValueError('P2_SCENARIO_PROVIDER_NOT_ALLOWLISTED')
            journal = Journal(local_path(root, "data/p2/raw/journal.jsonl"), telegram_settings.providers)
            if set(telegram_settings.providers.values()) & journal.blocked:
                raise ValueError("P2_PROVIDER_BLOCKED")
            journal.record_policy(telegram_settings.retention_days, telegram_settings.terms_reviewed_on)
            telegram = TelethonSource(telegram_settings, local_path(root, ".secrets/p2/user"))
            recorder = Recorder(telegram, journal, local_path(root, "data/p2/state/status.json"),
                                telegram_settings.retention_days)
        atomic_json(status_path, {"state": "STARTING", "heartbeat_at": utcnow().isoformat(),
                                  "orders_enabled": False, "paired_requested": not quotes_only})
        def job():
            return capture(source, local_path(root, "data/p2/market"), seconds=seconds,
                           interval=interval, stop=stop, status_path=status_path, scenario=scenario,on_started=on_started)
        try:
            report = job() if quotes_only else asyncio.run(paired_jobs(
                job, recorder.run(history_pages=0, live_seconds=seconds), stop, seconds))
            report["paired_requested"] = not quotes_only
            if not quotes_only:
                start, end = timestamp(report["started_at"]), timestamp(report["ended_at"])
                receipts = [r["observation"] for r in journal.rows.values()
                            if start <= timestamp(r["observation"]["observed_at"]) <= end]
                report["telegram_revisions_received_in_quote_window"] = len(receipts)
                report["telegram_live_revisions_in_quote_window"] = sum(
                    r["capture_mode"] == "LIVE_CAPTURE" for r in receipts)
                report["telegram_final_state"] = read_status(recorder.status_path)["state"]
            report["paired_signal_outcomes_measured"] = False
            atomic_json(local_path(root, "data/p2/reports/capture_summary.json"), report)
            return report
        except BaseException:
            stop.set()
            atomic_json(status_path, {"state": "FAILED", "heartbeat_at": utcnow().isoformat(),
                                     "last_error": "P2_CAPTURE_STOPPED_WITH_ERROR", "orders_enabled": False})
            raise


def main(argv=None):
    parser = argparse.ArgumentParser(description="Bounded paired P2 collection; no trading")
    commands = parser.add_subparsers(dest="command", required=True)
    record = commands.add_parser("record")
    record.add_argument("--seconds", type=int, default=60)
    record.add_argument("--interval", type=float, default=0.25)
    record.add_argument("--quotes-only", action="store_true")
    record.add_argument('--scenario', dest='scenario_file', help='Complete pre-capture scenario under data/p2/market')
    record.add_argument('--broker', choices=('ICMarkets', 'Exness'))
    record.add_argument('--broker-symbol')
    record.add_argument("--terminal-path", help="Optional installed MT5 executable; no credentials")
    record.add_argument("--expected-server", help="Exact demo server override for this P2 run only")
    record.add_argument("--source-clock", choices=("utc", "icmarkets-server"), default="utc",
                        help="Explicit timestamp convention; server mode uses existing ICMarkets DST configuration")
    commands.add_parser("status")
    inspect = commands.add_parser("inspect")
    inspect.add_argument("--run-id", default="latest")
    readiness = commands.add_parser("readiness", help="Explain a saved capture's clocks and quote quality; no connection")
    readiness.add_argument("--run-id", default="latest")
    args = parser.parse_args(argv)
    root = Path.cwd().resolve()
    try:
        if args.command == "status":
            report = {"quotes": read_status(local_path(root, "data/p2/state/quotes_status.json")),
                      "telegram": read_status(local_path(root, "data/p2/state/status.json"))}
        elif args.command in {"inspect", "readiness"}:
            with WriterLock(local_path(root, ".secrets/p2/quotes.lock")):
                if args.command == "readiness":
                    from trading_app.p2.shadow.quote_readiness import inspect_readiness
                    report = inspect_readiness(selected_run(root, args.run_id))
                    atomic_json(local_path(root, "data/p2/reports/quote_readiness.json"), report)
                else:
                    report = materialize(selected_run(root, args.run_id))
        else:
            print("P2_CAPTURE_STARTING: read-only; status may run in another terminal; Ctrl+C stops both collectors.", flush=True)
            report = run(root, seconds=args.seconds, interval=args.interval,
                         quotes_only=args.quotes_only, terminal_path=args.terminal_path,
                         expected_server=args.expected_server, source_clock=args.source_clock, scenario_file=args.scenario_file,
                         broker=args.broker, broker_symbol=args.broker_symbol)
        print(json.dumps(report, indent=2))
        return 0
    except KeyboardInterrupt:
        print("P2_CAPTURE_INTERRUPTED: inspect the run before using any exported quotes")
        return 130
    except Exception as error:
        code = str(error).partition(":")[0]
        if not re.fullmatch(r"P2_[A-Z0-9_]{1,70}", code):
            code = "P2_CAPTURE_LOCAL_FAILURE"
        print(f"{code}: see docs/p2_quote_capture.md; private details suppressed")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
