"""Local-only CLI and desktop launcher. Default action never places an order."""
import argparse
import json
import sys
import time

from trading_app.p2.storage.journal import WriterLock

from .execution import APPROVAL, enter_once, reconcile
from .records import Records, observe
from .strategy import Checks
from .terminal import HOME, Blocked, connection, credentials, local, prepare, require


def publish(data):
    if sys.stdout:
        print(json.dumps(data, indent=2), flush=True)


def run(action, *, approval=None, seconds=86400, output=publish, stopped=lambda: False):
    records = Records()
    if action == "pause":
        records.halt.touch()
        return {"status": "P3 entries paused. Existing stops and targets remain in place."}
    if action == "stop":
        records.finish.touch()
        return {"status": "Recording stop requested. No positions changed."}
    if action == "report":
        return records.summary()
    with WriterLock(local(HOME / "pilot.lock")):
        if action == "resume":
            records.halt.unlink(missing_ok=True)
            return {"status": "Pause removed. A new confirmation is required for every pair."}
        if action == "prepare":
            prepare()
            return {"status": "P3 portable terminal verified"}
        if action == "record":
            records.finish.unlink(missing_ok=True)
            records.pulse("CONNECTING")
            try:
                connected(action, records, seconds, output, stopped, approval)
            except KeyboardInterrupt:
                records.pulse("IDLE")
                raise
            except Exception as exc:
                records.pulse("STOPPED", reason=error(exc))
                raise
            records.pulse("IDLE")
            return records.summary()
        return connected(action, records, seconds, output, stopped, approval)


def connected(action, records, seconds, output, stopped, approval):
    login = credentials()
    if action == "demo":
        require(approval == APPROVAL, "Confirm one demo pair first.")
    prepare()
    import MetaTrader5 as mt5
    with connection(login, mt5) as source:
        records.bind(source)
        checks = Checks(source)
        if action == "check":
            facts, _, _ = checks.preview("check")
            return dict(status="DEMO VERIFIED", orders_sent=0, **facts)
        if action == "record":
            return observe(checks, records, seconds, output, stopped,
                           monotonic=time.monotonic, sleep=time.sleep)
        if action == "demo":
            result = enter_once(checks, records, approval)
            for _ in range(10):
                if result["status"] != "OPEN" or stopped():
                    break
                time.sleep(1)
                result = reconcile(checks, records)
            return result
        if action == "reconcile":
            return reconcile(checks, records)
        raise Blocked("Unknown action.")


def error(exc):
    if isinstance(exc, Blocked):
        return str(exc)
    # Native libraries can include sensitive account details in exception text.
    code = str(exc)
    if code.startswith(("P2_", "DIRECTORY_", "PRODUCT_", "UNTRUSTED_")) and code.replace(
        "_", ""
    ).isalnum() and code.isupper():
        return code
    if isinstance(exc, RuntimeError) and code.startswith("P2_ALREADY_RUNNING"):
        return "Another P3 command is running."
    return f"{type(exc).__name__}. Check the private P3 files and isolated terminal."


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", nargs="?", default="desktop",
                        choices=["prepare", "check", "record", "report", "pause",
                                 "demo", "reconcile", "desktop"])
    parser.add_argument("--seconds", type=int, default=86400)
    parser.add_argument("--confirm")
    args = parser.parse_args()
    if args.action == "desktop":
        from .desktop import show
        show(run, error)
        return 0
    try:
        require(1 <= args.seconds <= 172800, "Duration must be between 1 and 172800 seconds.")
        publish(run(args.action, approval=args.confirm, seconds=args.seconds))
        return 0
    except KeyboardInterrupt:
        return 130
    except Exception as exc:
        publish({"status": "STOPPED", "reason": error(exc)})
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
