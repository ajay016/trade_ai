"""Private local records for a single isolated pilot. Never record login or password."""

import json
import sqlite3
from contextlib import ExitStack, closing, contextmanager
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from trading_app.p2.shadow.inputs import fingerprint, number, timestamp
from trading_app.p2.shadow.quote_capture import AccountInfoUnavailable
from trading_app.p2.storage.journal import WriterLock, atomic_json, utcnow

from .strategy import START
from .terminal import HOME, Blocked, local, require

OBSERVATION_SECONDS = 24 * 3600
INTERVAL = timedelta(minutes=15)


def entry_blocker(attempts, now):
    if not attempts:
        return ""
    last = attempts[-1]
    if last["status"] != "CLOSED":
        if last["status"] == "OPEN":
            return "The last pair is open. Check fills after both positions close."
        return "Waiting for MT5 to confirm the last pair. Use Check fills before another entry."
    created = timestamp(last["created"])
    if Decimal(last["net_usd"]) < 0 and now.date() <= created.date():
        return "Loss recorded. New entries paused until the next UTC day."
    if now < created + INTERVAL:
        return f"15-minute cooldown. Next entry at {(created + INTERVAL):%H:%M:%S} UTC."
    return ""


class Records:
    def __init__(self, directory=HOME):
        self.directory = directory
        self.path = local(directory / "recording.sqlite")
        self.ledger = local(directory / "pilot.json")
        self.halt = local(directory / "STOP")
        self.finish = local(directory / "stop-recording")
        self.heartbeat = local(directory / "monitor.json")

    def pulse(self, status, **values):
        atomic_json(self.heartbeat, dict(at=utcnow().isoformat(), status=status, **values))

    def monitor(self):
        if not self.heartbeat.is_file():
            return {"status": "IDLE"}
        value = json.loads(self.heartbeat.read_text(encoding="utf-8"))
        if value["status"] in {"CONNECTING", "RECORDING"}:
            age = (utcnow() - timestamp(value["at"])).total_seconds()
            if not 0 <= age <= (45 if value["status"] == "RECORDING" else 150):
                value["status"] = "STALE"
        return value

    @contextmanager
    def command(self, action):
        # The recorder owns the original session lock for its lifetime. A second
        # client may attach to it but must never sign in or change the terminal.
        session = local(self.directory / "pilot.lock")
        control = local(self.directory / "operator.lock")
        if action == "record":
            with WriterLock(session):
                with WriterLock(control):
                    self.finish.unlink(missing_ok=True)
                    self.pulse("CONNECTING")
                yield False
            return
        with WriterLock(control), ExitStack() as stack:
            try:
                stack.enter_context(WriterLock(session))
            except RuntimeError:
                signal = self.monitor()
                require(action in {"check", "demo", "reconcile", "sync", "resume", "show"}
                        and signal["status"] == "RECORDING",
                        "Wait for the P3 recorder to connect.")
                if action == "demo":
                    require(signal.get("quality") == "OK" and not self.finish.exists(),
                            "Wait for fresh quotes from P3.")
                yield True
            else:
                yield False

    def bind(self, source):
        user = source.check_identity()
        key = fingerprint(["p3-v1", user.login, user.server, source.settings.broker_symbol])
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS identity (binding TEXT PRIMARY KEY)")
            db.execute("CREATE TABLE IF NOT EXISTS quotes (received INTEGER, broker INTEGER, "
                       "bid TEXT, ask TEXT, spread REAL)")
            db.execute("CREATE TABLE IF NOT EXISTS coverage (second INTEGER PRIMARY KEY)")
            db.execute("CREATE TABLE IF NOT EXISTS previews (at INTEGER, data TEXT)")
            db.execute("CREATE TABLE IF NOT EXISTS feed (received INTEGER, broker INTEGER, "
                       "bid REAL, ask REAL)")
            bound = db.execute("SELECT binding FROM identity").fetchall()
            if not bound:
                require(not self.ledger.exists(), "Existing pilot missing its recording.")
                db.execute("INSERT INTO identity VALUES (?)", (key,))
            else:
                require(bound == [(key,)], "This P3 workspace belongs to a different demo.")
        if self.ledger.exists():
            require(self.read()["binding"] == key, "Pilot account changed.")
        else:
            require(not bound, "Pilot ledger missing. Review the private P3 files.")
            self.save({"binding": key, "attempts": []})

    def read(self):
        return json.loads(self.ledger.read_text(encoding="utf-8"))

    def save(self, value):
        atomic_json(self.ledger, value)

    def summary(self):
        require(self.path.exists() and self.ledger.exists(), "Run Preview BUY + SELL first.")
        with closing(sqlite3.connect(self.path)) as db:
            n, low, avg, high = db.execute(
                "SELECT COUNT(*),MIN(spread),AVG(spread),MAX(spread) FROM quotes"
            ).fetchone()
            seconds = db.execute("SELECT COUNT(*) FROM coverage").fetchone()[0]
            plans = db.execute("SELECT COUNT(*) FROM previews").fetchone()[0]
            has_feed = db.execute("SELECT 1 FROM sqlite_master WHERE name='feed'").fetchone()
            ticks = db.execute("SELECT COUNT(*) FROM feed").fetchone()[0] if has_feed else 0
            latest = db.execute("SELECT data FROM previews ORDER BY rowid DESC LIMIT 1").fetchone()
        monitor = self.monitor()
        history = self.read()["attempts"]
        net = [Decimal(a["net_usd"]) for a in history if a["status"] == "CLOSED"]
        last = history[-1] if history else {}
        reason = entry_blocker(history, utcnow())
        if self.halt.exists():
            reason = "Entries paused. Click Resume entries to allow new pairs."
        elif not plans:
            reason = "Start recording to collect the first quote preview."
        elif monitor["status"] == "CONNECTING":
            reason = "The recorder is connecting."
        elif monitor["status"] == "RECORDING" and monitor.get("quality") != "OK":
            reason = "Waiting for a fresh quote."
        return dict(
            quote_changes=n, broker_ticks=ticks, fresh_seconds=seconds,
            observation_goal_seconds=OBSERVATION_SECONDS,
            spread_min=low, spread_mean=round(avg, 6) if n else None, spread_max=high,
            shadow_previews=plans, completed=len(net), winners=sum(p > 0 for p in net),
            losses=sum(p < 0 for p in net), net_usd=str(sum(net)),
            last_status=history[-1]["status"] if history else "NO ORDERS",
            entry_blocker=reason,
            last_pair={k: last[k] for k in ("status", "legs", "fill_gap_ms", "net_usd") if k in last},
            entries_paused=self.halt.exists(), monitor=monitor,
            last_preview=json.loads(latest[0]) if latest else {},
        )

    def admit(self, source):
        require(not self.halt.exists(), "Demo entries paused.")
        with closing(sqlite3.connect(self.path)) as db:
            require(db.execute("SELECT 1 FROM previews LIMIT 1").fetchone(),
                    "Start recording and wait for the first demo preview.")
        state = self.read()
        attempts = state["attempts"]
        reason = entry_blocker(attempts, source.clock())
        require(not reason, reason)
        if not attempts:
            require(number(source.check_identity().balance) == START,
                    "Expected a $100 starting balance for this pilot.")
        return state


def collect_feed(source, db, start, end):
    # Read completed seconds separately. Never substitute archived prices for
    # contemporaneous observations or use archive ticks for trade decisions.
    ticks = source.module.copy_ticks_range(
        source.settings.broker_symbol, datetime.fromtimestamp(start, UTC),
        datetime.fromtimestamp(end, UTC), source.module.COPY_TICKS_ALL)
    if ticks is None:
        return False
    received = int(source.clock().timestamp() * 1000)
    source.check_identity()
    # Half-open windows preserve multiple ticks with the same millisecond.
    db.executemany("INSERT INTO feed VALUES (?,?,?,?)", (
        (received, int(t["time_msc"]), float(t["bid"]), float(t["ask"]))
        for t in ticks if start * 1000 <= t["time_msc"] < end * 1000
    ))
    return True


def observe(checks, records, duration, publish, stopped, *, monotonic, sleep):
    """Poll the live quote stream. No trading permissions or order calls are needed."""
    source = checks.source
    deadline = monotonic() + duration
    last, report, preview, commit, heartbeat = None, 0, 0, 0, 0
    start = int(source.clock().timestamp())
    with closing(sqlite3.connect(records.path)) as db, db:
        while monotonic() < deadline and not stopped() and not records.finish.exists():
            try:
                source.check_identity()
                sample = source.poll()
            except AccountInfoUnavailable:
                # No gap counts toward the pilot. Accept only a reconnect to the
                # same terminal and identity. Never switch accounts or send orders.
                db.commit()
                records.pulse("RECORDING", quality="DISCONNECTED")
                sleep(5)
                continue
            now = monotonic()
            quality = sample["quality"]
            if quality == "OK":
                bid, ask = (number(sample[k], positive=True) for k in ("bid", "ask"))
                require(bid <= ask, "Crossed gold quote.")
                received = int(timestamp(sample["received_at"]).timestamp() * 1000)
                quote = (sample["raw_time_msc"], sample["bid"], sample["ask"])
                if quote != last:
                    db.execute("INSERT INTO quotes VALUES (?,?,?,?,?)",
                               (received, *quote, float(ask - bid)))
                    last = quote
                db.execute("INSERT OR IGNORE INTO coverage VALUES (?)", (received // 1000,))
                if now >= preview:
                    try:
                        facts, _, _ = checks.preview("shadow")
                    except Blocked as exc:
                        publish({"preview_skipped": str(exc)})
                    else:
                        db.execute("INSERT INTO previews VALUES (?,?)", (received, json.dumps(facts)))
                        publish(facts)
                    preview = now + INTERVAL.total_seconds()
            if now >= commit:
                end = int(source.clock().timestamp()) - 1
                if quality == "OK" and end > start:
                    if collect_feed(source, db, max(start, end - 10), end):
                        start = end
                db.commit()
                commit = now + 2
            if now >= heartbeat:
                observed = db.execute("SELECT COUNT(*) FROM coverage").fetchone()[0]
                records.pulse("RECORDING", quality=quality, bid=sample["bid"], ask=sample["ask"])
                if observed >= OBSERVATION_SECONDS and duration > OBSERVATION_SECONDS:
                    break
                heartbeat = now + 10
            if now >= report:
                publish({"status": "MONITORING", "quality": quality, "bid": sample["bid"],
                         "ask": sample["ask"], "remaining_seconds": int(deadline - now)})
                report = now + 60
            sleep(.1 if quality == "OK" else 1)
    return records.summary()
