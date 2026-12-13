"""Durable local raw-file spool. Each fsynced line commits data AND its cursor.

This is a bounded single-owner recorder, not the future PostgreSQL decision store.
No session credentials or unfiltered Telegram objects belong in this journal.
"""

import hashlib
import json
import os
import time
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from pathlib import Path

from trading_app.p2.config import validate_providers
from trading_app.p2.schemas import MessageEventKind, MessageObservation
from trading_app.p2.storage.report_cache import invalidate, reconcile
from trading_app.p2.storage import live_report_cache


def utcnow():
    return datetime.now(UTC)


def encode(value):
    return (json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":")) + "\n").encode()


def replace_with_retry(temporary: Path, path: Path):
    """Keep atomic replacement when Windows briefly denies rename/delete sharing."""
    for attempt in range(8):
        try:
            os.replace(temporary, path)
            return
        except PermissionError:
            # Readers/scanners can hold the destination without delete sharing.
            # Never delete it or fall back to truncating a durable ledger. Retry
            # only replacement, for under one second total; permanent faults fail.
            if os.name != 'nt' or attempt == 7:
                raise
            time.sleep(min(0.025 * 2**attempt, 0.2))


def atomic_json(path: Path, value):
    _replace_json(path, value, durable=True)


def _replace_json(path: Path, value, *, durable):
    operation = 'create_directory'
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(path.suffix + ".tmp")
        operation = 'write_flush_fsync_temporary' if durable else 'write_status_temporary'
        with temporary.open("wb") as stream:
            stream.write(encode(value))
            if durable:
                stream.flush()
                os.fsync(stream.fileno())
        operation = 'atomic_replace'
        replace_with_retry(temporary, path)
    except OSError as error:
        error.p2_path, error.p2_operation = path, operation
        from trading_app.p2.storage.diagnostics import record_error, log_directory
        record_error(log_directory(path), operation, error)
        raise


def status_json(path: Path, value):
    """A locked display snapshot must not terminate otherwise healthy recording.

    Financial ledgers still use atomic_json and propagate every failure. A
    persistently stale controller report still trips the parent's watchdog.
    """
    try:
        # Regular display heartbeats are replaced on the next poll. Keep the
        # atomic rename, but do not wait for three physical disk flushes per
        # idle account cycle. Failure/exit evidence and ledgers stay durable.
        heartbeat = isinstance(value, dict) and value.get('state') in ('RUNNING', 'CONNECTED_IDLE', 'RECORDING')
        _replace_json(path, value, durable=not heartbeat)
        return True
    except PermissionError:
        return False


class WriterLock:
    """OS lock released after a crash; never delete a possibly active lock file."""

    def __init__(self, path):
        self.path = path
        self.stream = None

    def __enter__(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.stream = self.path.open("a+b")
        self.stream.seek(0, 2)
        if not self.stream.tell():
            self.stream.write(b"0")
            self.stream.flush()
        self.stream.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(self.stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self.stream.close()
            raise RuntimeError("P2_ALREADY_RUNNING: stop the other P2 command first") from None
        return self

    def __exit__(self, *args):
        self.stream.close()


class Journal:
    """Caller holds WriterLock. Replay only complete commits; reject corruption."""

    def __init__(self, path: Path, providers: dict[int, str], *, maintenance=False):
        if providers or not maintenance:
            validate_providers(providers)
        self.path, self.providers = path, providers.copy()
        self.rows, self.cursors, self.suppressed = {}, {}, set()
        self.redactions = {}
        self.bindings = {}
        self.policy = {}
        self.lifecycle = None
        self.blocked = set()
        self.transactions = 0
        self.failed = False
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            with path.open("r+b") as stream:
                while line := stream.readline():
                    if not line.endswith(b"\n"):
                        # A torn last append never committed its checkpoint.
                        stream.seek(-len(line), 1)
                        stream.truncate()
                        stream.flush()
                        os.fsync(stream.fileno())
                        break
                    try:
                        self._apply(json.loads(line))
                    except (ValueError, KeyError, TypeError):
                        raise RuntimeError("P2_JOURNAL_CORRUPT: preserve file and investigate") from None
        for chat, alias in providers.items():
            old = self.bindings.get(str(chat))
            if old is not None and old != alias:
                raise ValueError("P2_PROVIDER_BINDING_CHANGED")
            if alias in self.bindings.values() and old != alias:
                raise ValueError("P2_PROVIDER_ALIAS_REUSED")
        self.bindings.update({str(k): v for k, v in providers.items()})
        if self.lifecycle and self.lifecycle.get("source_fingerprint") != self.source_fingerprint():
            self.lifecycle = None
        # Finish any interrupted privacy scrub before allowing new ingestion.
        self.compact()

    def _apply(self, tx):
        if tx["version"] != 1:
            raise ValueError("unknown journal version")
        # A cross-message projection is invalid after ANY dependency changes.
        # Never retain a price copied from a deleted/expired parent in a child cache.
        if tx.get("rows") or tx.get("redact") or tx.get("blocked"):
            self.lifecycle = None
        self.bindings.update(tx.get("bindings", {}))
        self.policy.update(tx.get("policy", {}))
        self.blocked.update(tx.get("blocked", []))
        self.suppressed.update(tx.get("redact", []))
        self.redactions.update(tx.get("redactions", {}))
        for row in tx.get("rows", []):
            if row["key"] not in self.suppressed:
                self.rows[row["revision"]] = row
        self.rows = {k: v for k, v in self.rows.items() if v["key"] not in self.suppressed}
        self.cursors.update(tx.get("cursors", {}))
        if "lifecycle" in tx:
            self.lifecycle = tx["lifecycle"]
        self.transactions += 1

    def _append(self, tx):
        if self.failed:
            raise RuntimeError("P2_STORAGE_FAILED_RESTART_REQUIRED")
        try:
            if tx.get("rows") or tx.get("redact") or tx.get("blocked") or "lifecycle" in tx:
                # Scrub detached managed reports BEFORE a durable source change,
                # including the crash window between journal append and compaction.
                invalidate(self.path)
                live_report_cache.invalidate(self.path)
            had_lifecycle = self.lifecycle is not None
            with self.path.open("ab") as stream:
                stream.write(encode(tx))
                stream.flush()
                os.fsync(stream.fileno())
            self._apply(tx)
            if had_lifecycle and self.lifecycle is None:
                self.compact()
        except Exception:
            self.failed = True
            raise

    def compact(self):
        try:
            reconcile(self.path,self.source_fingerprint(),(self.lifecycle or {}).get('historical_replay'))
            live_report_cache.reconcile(self.path,self.source_fingerprint())
            atomic_json(self.path, {"version": 1, "rows": list(self.rows.values()),
                        "cursors": self.cursors, "redact": sorted(self.suppressed),
                        "redactions": self.redactions,
                        "policy": self.policy,
                        "bindings": self.bindings, "blocked": sorted(self.blocked),
                        "lifecycle": self.lifecycle})
        except Exception:
            self.failed = True
            raise

    @staticmethod
    def key(event):
        return f"{event.transport}:{event.chat_id}:{event.message_id}"

    @staticmethod
    def revision(event):
        payload = asdict(event)
        for name in ("observed_at", "published_at", "edited_at"):
            stamp = payload[name]
            payload[name] = stamp.astimezone(UTC).isoformat() if stamp else None
        # Capture mode/receipt/kind describe delivery, not a content revision.
        # History and a live EDIT snapshot can be the same source revision.
        identity = {k: v for k, v in payload.items()
                    if k not in ("observed_at", "capture_mode", "kind", "delivery_context", "adapter_version")}
        revision = hashlib.sha256(encode(identity)).hexdigest()
        return payload,revision

    def commit(self, events, cursors=None):
        rows, redact, seen, redactions = {}, [], dict(self.rows), {}
        filtered = duplicate = 0
        for event in events:
            if event.chat_id not in self.providers or self.providers[event.chat_id] in self.blocked:
                filtered += 1
                continue
            key = self.key(event)
            if event.kind in (MessageEventKind.DELETE, MessageEventKind.REDACT):
                redact.append(key)
                redactions[key] = {
                    "reason": "PRIVACY_RESTRICTED" if event.kind == MessageEventKind.REDACT
                    else "TELEGRAM_DELETE_NOTICE",
                    "observed_at": event.observed_at.astimezone(UTC).isoformat(),
                    "capture_mode": event.capture_mode.value,
                    "source_deletion_time": None,
                }
                continue
            if key in self.suppressed:
                duplicate += 1
                continue
            payload,revision=self.revision(event)
            if revision in seen:
                duplicate += 1
                old = seen[revision]
                receipts = dict(old.get("first_receipts", {}))
                mode, stamp = payload["capture_mode"], payload["observed_at"]
                if mode not in receipts or stamp < receipts[mode]:
                    receipts[mode] = stamp
                    # History can commit while an earlier received live update is queued.
                    # Preserve both proven receipt times without making either executable.
                    updated = {**old, "first_receipts": receipts}
                    if stamp < old["observation"]["observed_at"]:
                        updated["observation"] = payload
                    rows[revision] = seen[revision] = updated
                continue
            row = {"key": key, "revision": revision,
                         "provider_id": self.providers[event.chat_id],
                         "schema_version": 1, "execution_eligible": False,
                         "first_receipts": {payload["capture_mode"]: payload["observed_at"]},
                         "observation": payload}
            rows[revision] = seen[revision] = row
        new_count = len(set(rows) - set(self.rows))
        tx = {"version": 1, "rows": list(rows.values()), "redact": redact,
              "redactions": redactions, "cursors": cursors or {}}
        # A transaction may contain deletion and an earlier snapshot: redaction wins.
        self._append(tx)
        if redact:
            self.compact()
        return {"new_revisions": new_count, "duplicates": duplicate,
                "filtered": filtered, "redactions": len(set(redact))}

    def save_signal_parses(self, results):
        """Attach versioned derived fields to their retained source, in one commit.

        Keeping them in the same row makes privacy scrubbing cover both source
        and derived prices. A parser pass never changes observation or cursor.
        """
        rows = []
        for revision, parsed in results.items():
            row = self.rows.get(revision)
            if row is None or parsed.get("source_revision") != revision or \
                    parsed.get("source_key") != row["key"] or \
                    parsed.get("provider_id") != row["provider_id"] or \
                    parsed.get("execution_eligible") is not False:
                raise ValueError("P2_PARSE_SOURCE_MISMATCH")
            if row.get("signal_parse") != parsed or "signal_parsed_at" not in row:
                # Processing time is separate from both source and receipt time.
                rows.append({**row, "signal_parse": parsed, "signal_parsed_at": utcnow().isoformat()})
        if rows:
            self._append({"version": 1, "rows": rows})
        return len(rows)

    def save_demo_check(self, revision, result):
        """Keep derived request/quote evidence with its deletable source revision."""
        row = self.rows.get(revision)
        if row is None or result.get('execution_eligible') is not False or result.get('orders_sent') != 0:
            raise ValueError('P2_DEMO_SHADOW_SOURCE_MISMATCH')
        # Never replace an earlier arrival-time decision with a later quote.
        if 'demo_shadow' not in row:
            self._append({'version': 1, 'rows': [{**row, 'demo_shadow': result}]})

    def save_demo_decision(self, revision, result):
        """Retain the first execution decision with its source, including privacy expiry."""
        row = self.rows.get(revision)
        if row is None:
            raise ValueError('P2_DEMO_DECISION_SOURCE_MISSING')
        if 'demo_decision' not in row:
            self._append({'version': 1, 'rows': [{**row, 'demo_decision': result}]})

    def save_exit_comparison(self, revision, result):
        """Keep prospective research evidence under source deletion/expiry."""
        row = self.rows.get(revision)
        if row is None or result.get('orders_sent') != 0 or result.get('execution_eligible') is not False:
            raise ValueError('P2_EXIT_COMPARISON_SOURCE_INVALID')
        if row.get('demo_exit_comparison') != result:
            self._append({'version': 1, 'rows': [{**row, 'demo_exit_comparison': result}]})

    def source_fingerprint(self):
        return hashlib.sha256(encode({"rows": self.rows, "suppressed": sorted(self.suppressed),
                                      "bindings": self.bindings, "blocked": sorted(self.blocked)})).hexdigest()

    def save_lifecycle(self, snapshot):
        if snapshot.get("source_fingerprint") != self.source_fingerprint() or \
                snapshot.get("execution_eligible") is not False:
            raise ValueError("P2_LIFECYCLE_SOURCE_MISMATCH")
        if self.lifecycle and {k: v for k, v in self.lifecycle.items() if k != "computed_at"} == snapshot:
            return False
        self._append({"version": 1, "lifecycle": {**snapshot, "computed_at": utcnow().isoformat()}})
        return True

    def redact(self, keys, blocked=(), reason="UNAVAILABLE_OR_DELETED"):
        keys = list(keys)
        self._append({"version": 1, "redact": keys, "blocked": list(blocked),
                      "redactions": {key: {"reason": reason, "observed_at": utcnow().isoformat(),
                                           "source_deletion_time": None} for key in keys}})
        self.compact()

    def purge_provider(self, alias):
        if alias not in self.bindings.values():
            raise ValueError("P2_UNKNOWN_PROVIDER")
        self.redact([v["key"] for v in self.rows.values() if v["provider_id"] == alias],
                    [alias], "PROVIDER_PURGED")

    def expire(self, days, now=None):
        cutoff = (now or utcnow()) - timedelta(days=days)
        keys = [v["key"] for v in self.rows.values()
                if datetime.fromisoformat(v["observation"]["observed_at"]) < cutoff]
        if keys:
            self.redact(keys, reason="RETENTION_EXPIRED")
        return len(set(keys))

    def cursor(self, name):
        return self.cursors.get(name, 0)

    def record_policy(self, retention_days, reviewed_on):
        self._append({"version": 1, "policy": {
            "retention_days": retention_days, "terms_reviewed_on": reviewed_on,
            "adapter": "Telethon 1.44.0", "access": "authorized_user_allowlisted_broadcast_channels",
            "telegram_terms_url": "https://core.telegram.org/api/terms",
            "ai_ml_use_allowed": False, "recorded_at": utcnow().isoformat(),
        }})

    def counts(self):
        modes = {}
        for row in self.rows.values():
            mode = row["observation"]["capture_mode"]
            modes[mode] = modes.get(mode, 0) + 1
        return {"retained_revisions": len(self.rows), "suppressed_messages": len(self.suppressed),
                "capture_modes": modes, "history_cursors": self.cursors.copy(),
                "blocked_providers": sorted(self.blocked), "execution_eligible": False}
