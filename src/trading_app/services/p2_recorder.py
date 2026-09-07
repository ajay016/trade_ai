"""Local operator CLI. Importing it has no connection or configuration side effects."""

import argparse
import asyncio
import json
from pathlib import Path

from trading_app.p2.config import load_login_settings, load_recorder_settings, load_retention_days, local_path
from trading_app.p2.recorder import Recorder, read_status
from trading_app.p2.storage.journal import Journal, WriterLock
from trading_app.p2.telegram_gateway.telethon_source import TelethonSource
from trading_app.p2.telegram_gateway.recorder_source import SourceError, RetryableSourceError


def parser():
    result = argparse.ArgumentParser(description="P2 local recorder using the Telegram API; receive-only")
    commands = result.add_subparsers(dest="command", required=True)
    commands.add_parser("login", help="owner-operated hidden local login")
    channels = commands.add_parser("channels", help="print joined broadcast IDs/titles locally only")
    channels.add_argument("--limit", type=int, choices=range(1, 501), default=100, metavar="1..500")
    history = commands.add_parser("history", help="resume bounded accessible history")
    history.add_argument("--pages", type=int, choices=range(1, 101), default=2, metavar="1..100")
    history.add_argument("--restart-head", action="store_true",
                         help="explicitly restart bounded history at newest accessible messages")
    record = commands.add_parser("record", help="record until Ctrl+C or --seconds")
    record.add_argument("--history-pages", type=int, choices=range(0, 101), default=2, metavar="0..100")
    record.add_argument("--seconds", type=int)
    commands.add_parser("status", help="local heartbeat/counters; never connects")
    purge = commands.add_parser("purge-provider", help="remove local provider content and block reingestion")
    purge.add_argument("--provider", required=True)
    commands.add_parser("maintain", help="enforce retention locally, including while recorder is stopped")
    return result


async def network_command(args, settings, root, journal=None):
    session = local_path(root, ".secrets/p2/user")
    session.parent.mkdir(parents=True, exist_ok=True)
    source = TelethonSource(settings, session)
    try:
        if args.command == "login":
            await source.login()
            print("P2_LOGIN_OK (local session saved; no content recorded)")
        elif args.command == "channels":
            print("LOCAL PRIVATE OUTPUT: joined broadcast channels; do not paste into chat.")
            for chat, title in await source.channels(args.limit):
                # JSON escapes terminal control sequences in untrusted titles.
                print(json.dumps({"channel_id": chat, "title": title}, ensure_ascii=True))
        else:
            print("P2_STARTING: use a second terminal for p2_recorder status; Ctrl+C stops collection.")
            recorder = Recorder(source, journal, local_path(root, "data/p2/state/status.json"),
                                settings.retention_days)
            await recorder.run(history_pages=args.pages if args.command == "history" else args.history_pages,
                               history_only=args.command == "history",
                               live_seconds=getattr(args, "seconds", None))
            print(json.dumps(read_status(recorder.status_path), indent=2))
    finally:
        await source.close()


def main(argv=None):
    args = parser().parse_args(argv)
    root = Path.cwd().resolve()
    try:
        if not (root / "pyproject.toml").is_file():
            raise ValueError("P2_RUN_FROM_REPOSITORY_ROOT")
        status_path = local_path(root, "data/p2/state/status.json")
        if args.command == "status":
            print(json.dumps(read_status(status_path), indent=2))
            return 0
        if getattr(args, "seconds", None) is not None and args.seconds <= 0:
            raise ValueError("P2_SECONDS_MUST_BE_POSITIVE")
        with WriterLock(local_path(root, ".secrets/p2/process.lock")):
            if args.command in ("purge-provider", "maintain"):
                # Privacy operations must still work after credentials/access are removed.
                journal = Journal(local_path(root, "data/p2/raw/journal.jsonl"), {}, maintenance=True)
                if args.command == "purge-provider":
                    journal.purge_provider(args.provider)
                    print("P2_PROVIDER_PURGED_AND_BLOCKED")
                    days = 1  # Unused: status does not expire or ingest anything.
                else:
                    days = load_retention_days(root)
                    count = journal.expire(days)
                    print(json.dumps({"status": "P2_MAINTENANCE_OK", "expired_messages": count}))
                Recorder(None, journal, status_path, days).status("STOPPED")
                return 0
            if args.command in ("login", "channels"):
                settings = load_login_settings(root)
                asyncio.run(network_command(args, settings, root))
            else:
                settings = load_recorder_settings(root)
                journal = Journal(local_path(root, "data/p2/raw/journal.jsonl"), settings.providers)
                if set(settings.providers.values()) & journal.blocked:
                    raise ValueError("P2_PROVIDER_BLOCKED: remove purged providers from local configuration")
                journal.record_policy(settings.retention_days, settings.terms_reviewed_on)
                if getattr(args, "restart_head", False):
                    journal.commit([], {f"{alias}:{suffix}": 0 for alias in settings.providers.values()
                                        for suffix in ("history_before", "history_exhausted")})
                asyncio.run(network_command(args, settings, root, journal))
        return 0
    except KeyboardInterrupt:
        print("P2_STOPPED: restart reconciles a bounded history window; missed revisions remain possible")
        return 130
    except (SourceError, RetryableSourceError) as exc:
        print(str(exc))
        return 2
    except Exception as exc:
        # Never emit traceback/config/RPC representations on the owner's terminal.
        candidate = str(exc).partition(":")[0]
        known = {"P2_CONFIG_INVALID", "P2_PROVIDER_BLOCKED", "P2_ALREADY_RUNNING",
                 "P2_JOURNAL_CORRUPT", "P2_PROVIDER_BINDING_CHANGED", "P2_PROVIDER_ALIAS_REUSED",
                 "P2_RUN_FROM_REPOSITORY_ROOT", "P2_SECONDS_MUST_BE_POSITIVE", "P2_UNKNOWN_PROVIDER",
                 "P2_RETENTION_DAYS_INVALID", "P2_STORAGE_FAILED_RESTART_REQUIRED",
                 "P2_PATH_OUTSIDE_REPOSITORY", "P2_LINKED_RUNTIME_PATH"}
        code = candidate if candidate in known else "P2_LOCAL_OR_CONFIG_FAILURE"
        print(f"{code}: see docs/p2_recorder.md and run status; no secrets logged")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
