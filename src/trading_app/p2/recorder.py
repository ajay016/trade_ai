"""Bounded history, live observation persistence, reconnect and content-free health."""

import asyncio
import json
from datetime import UTC, datetime

from trading_app.p2.storage.journal import status_json, utcnow
from trading_app.p2.telegram_gateway.recorder_source import RetryableSourceError, SourceError


def read_status(path, now=None):
    if not path.exists():
        return {"state": "NOT_STARTED", "orders_enabled": False}
    report = json.loads(path.read_text(encoding="utf-8"))
    age = ((now or utcnow()) - datetime.fromisoformat(report["heartbeat_at"])).total_seconds()
    report["heartbeat_age_seconds"] = round(age, 1)
    if age < -5:
        report["state"] = "CLOCK_REGRESSION"
    elif age > 60 and report["state"] not in ("STOPPED", "FAILED"):
        report["state"] = "STALE_PROCESS"
    return report


class Recorder:
    def __init__(self, source, journal, status_path, retention_days, *, sleep=asyncio.sleep):
        self.source, self.journal = source, journal
        self.status_path, self.retention_days = status_path, retention_days
        self.sleep = sleep
        self.last_roundtrip = None
        self.last_observation = None
        self.last_error = None
        self.reconnects = 0
        self.recovered_pages = 0
        self.history_pages = 0
        self.duplicates = 0
        self.filtered = 0
        self.verify_offsets = {}
        self.pages_used = {}
        self.operation = "startup"
        self.cleanup_checked_at = None
        self.cleanup_pending = []

    def status(self, state, **extra):
        from trading_app.p2.storage.cache_cleanup import pending
        now=utcnow()
        if self.cleanup_checked_at is None or (now-self.cleanup_checked_at).total_seconds()>=10:
            self.cleanup_pending=pending(self.journal.path,retry=True)
            self.cleanup_checked_at=now
        status_json(self.status_path, {
            "state": state, "heartbeat_at": utcnow().isoformat(),
            "report_cleanup_pending": self.cleanup_pending,
            "last_server_roundtrip_at": self.last_roundtrip,
            "last_observation_at": self.last_observation, "last_error": self.last_error,
            "reconnects": self.reconnects, "history_pages_this_run": self.history_pages,
            "recovery_pages_this_run": self.recovered_pages,
            "duplicate_deliveries_this_run": self.duplicates,
            "filtered_deliveries_this_run": self.filtered,
            "coverage": "BOUNDED_ACCESSIBLE_HISTORY_ONLY_MISSED_REVISIONS_POSSIBLE",
            "orders_enabled": False, "ml_training_performed": False,
            **self.journal.counts(), **extra,
        })

    def persist(self, events, cursors=None):
        counts = self.journal.commit(events, cursors)
        self.duplicates += counts["duplicates"]
        self.filtered += counts["filtered"]
        retained = [e for e in events if e.chat_id in self.journal.providers]
        if retained:
            stamp = max(e.observed_at for e in retained).astimezone(UTC).isoformat()
            self.last_observation = max(stamp, self.last_observation or stamp)

    async def drain(self):
        events = await self.source.poll(0.001)
        if events:
            self.persist(events)

    async def history(self, pages, *, recovery=False):
        for chat, alias in self.journal.providers.items():
            if alias in self.journal.blocked:
                continue
            name = f"{alias}:history_before"
            before = 0 if recovery else self.journal.cursor(name)
            if not recovery and self.journal.cursor(f"{alias}:history_exhausted"):
                continue
            remaining = pages if recovery else max(0, pages - self.pages_used.get(alias, 0))
            for _ in range(remaining):
                self.operation = "telegram_history"
                page = await self.source.history(chat, before, 100)
                if not page.exhausted and (page.next_before <= 0 or
                                          (before and page.next_before >= before)):
                    raise SourceError("P2_HISTORY_CURSOR_INVALID")
                if any(e.chat_id != chat for e in page.events):
                    raise SourceError("P2_HISTORY_CHANNEL_MISMATCH")
                cursors = {} if recovery else {
                    name: page.next_before, f"{alias}:history_exhausted": page.exhausted}
                self.persist(page.events, cursors)
                before = page.next_before
                self.last_roundtrip = utcnow().isoformat()
                if recovery:
                    self.recovered_pages += 1
                else:
                    self.history_pages += 1
                    self.pages_used[alias] = self.pages_used.get(alias, 0) + 1
                await self.drain()
                self.status("RECOVERING" if recovery else "BACKFILLING")
                if page.exhausted:
                    break
                await self.sleep(1)

    async def verify_retained(self):
        for chat, alias in self.journal.providers.items():
            ids = sorted({row["observation"]["message_id"] for row in self.journal.rows.values()
                          if row["provider_id"] == alias
                          and row["observation"]["transport"] == "telegram-mtproto"})
            if not ids:
                continue
            offset = self.verify_offsets.get(chat, 0) % len(ids)
            selection = ids[offset:offset + 100]
            events, unavailable = await self.source.verify(chat, selection)
            if any(e.chat_id != chat or e.message_id not in selection for e in events):
                raise SourceError("P2_VERIFY_RESPONSE_INVALID")
            if any(i not in selection for i in unavailable):
                raise SourceError("P2_VERIFY_RESPONSE_INVALID")
            self.persist(events)
            if unavailable:
                self.journal.redact(f"telegram-mtproto:{chat}:{i}" for i in unavailable)
            self.verify_offsets[chat] = offset + len(selection)

    async def backoff(self, seconds, state, deadline=None):
        # Never retry before Telegram's full flood wait; keep heartbeat while waiting.
        remaining = max(1, seconds)
        while remaining > 0:
            if deadline is not None and asyncio.get_running_loop().time() >= deadline:
                return False
            self.status(state, retry_in_seconds=remaining)
            step = min(remaining, 10)
            if deadline is not None:
                step = min(step, max(0, deadline - asyncio.get_running_loop().time()))
            await self.sleep(step)
            remaining -= step
        return True

    async def run(self, *, history_pages=2, live_seconds=None, history_only=False,
                  max_reconnects=5):
        if not 0 <= history_pages <= 100 or (live_seconds is not None and live_seconds <= 0):
            raise ValueError("P2_INVALID_RUN_BOUND")
        loop = asyncio.get_running_loop()
        deadline = None if live_seconds is None else loop.time() + live_seconds
        attempts = 0
        self.status("STARTING")
        try:
            self.journal.expire(self.retention_days)
            while True:
                try:
                    self.operation = "telegram_connect"
                    await self.source.connect()
                    self.last_roundtrip = utcnow().isoformat()
                    # Restart head scan is deliberately independent of the older-history cursor.
                    # All fetched records remain historical, including new posts during downtime.
                    if not history_only:
                        await self.history(2, recovery=True)
                    await self.history(history_pages)
                    self.operation = "telegram_health"
                    await self.source.health()
                    self.operation = "verify_retained"
                    await self.verify_retained()
                    # Count consecutive failures, not a lifetime budget consumed
                    # by harmless outages across a multi-day continuous run.
                    attempts = 0
                    self.last_error = None
                    self.status("CONNECTED_IDLE")
                    if history_only:
                        break
                    next_health = loop.time()
                    while deadline is None or loop.time() < deadline:
                        self.operation = "telegram_poll"
                        batch = await self.source.poll(1)
                        if batch:
                            self.persist(batch)
                        if loop.time() >= next_health:
                            self.operation = "telegram_health"
                            await self.source.health()
                            self.last_roundtrip = utcnow().isoformat()
                            self.operation = "verify_retained"
                            await self.verify_retained()
                            self.journal.expire(self.retention_days)
                            next_health = loop.time() + 15
                        self.status("RECORDING" if batch else "CONNECTED_IDLE")
                    break
                except RetryableSourceError as exc:
                    from trading_app.p2.storage.diagnostics import record_error, log_directory
                    record_error(log_directory(self.status_path), self.operation, exc)
                    attempts += 1
                    self.reconnects += 1
                    self.last_error = exc.code
                    await self.source.close()
                    if max_reconnects is not None and attempts > max_reconnects:
                        raise SourceError("P2_RECONNECT_LIMIT_REACHED") from None
                    if deadline is not None and loop.time() >= deadline:
                        break
                    if not await self.backoff(max(exc.retry_after, min(2 ** min(attempts, 5), 30)),
                                              exc.code, deadline):
                        break
            await self.drain()
            self.status("STOPPED")
        except asyncio.CancelledError:
            # Ctrl+C can lose queued uncommitted updates. Record this, never claim clean coverage.
            self.status("STOPPED", stop_reason="INTERRUPTED_RECOVERY_REQUIRED")
            raise
        except Exception as exc:
            from trading_app.p2.storage.diagnostics import record_error, log_directory
            record_error(log_directory(self.status_path), self.operation, exc)
            if isinstance(exc, SourceError) and str(exc) in (
                "P2_ACCESS_LOST", "P2_CHANNEL_PROTECTED", "P2_ACCESS_OR_PROTECTION_CHANGED",
                "P2_CHANNEL_NOT_ACCESSIBLE_IN_BOUNDED_DIALOG_LIST",
            ):
                for alias in self.journal.providers.values():
                    self.journal.purge_provider(alias)
            self.last_error = str(exc) if isinstance(exc, SourceError) else "P2_LOCAL_FAILURE"
            self.status("FAILED")
            raise
        finally:
            await self.source.close()
