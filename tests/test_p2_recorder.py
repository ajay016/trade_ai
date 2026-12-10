import asyncio
import contextlib
import io
import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase, IsolatedAsyncioTestCase
from unittest.mock import patch, AsyncMock

from trading_app.p2.config import LoginSettings, RecorderSettings, load_login_settings, load_recorder_settings, local_path
from trading_app.p2.recorder import Recorder, read_status
from trading_app.p2.schemas import CaptureMode, MessageEventKind, MessageObservation
from trading_app.p2.storage.journal import Journal, WriterLock, atomic_json, utcnow
from trading_app.p2.telegram_gateway.fake_recorder import FakeRecorderSource
from trading_app.p2.telegram_gateway.recorder_source import HistoryPage, RetryableSourceError, SourceError
from trading_app.p2.telegram_gateway.telethon_source import TelethonSource, normalize_message, private_prompt
from trading_app.services.p2_recorder import main

CHAT = -1000000000042
OTHER = -1000000000043
PROVIDERS = {CHAT: "synthetic_gold"}
NOW = datetime(2026, 9, 7, tzinfo=UTC)


def observation(**changes):
    return replace(MessageObservation(
        transport="telegram-mtproto", chat_id=CHAT, message_id=42,
        kind=MessageEventKind.NEW, capture_mode=CaptureMode.BACKFILL,
        observed_at=NOW, published_at=NOW - timedelta(days=10),
        text="SYNTHETIC GOLD 3000 SL 2990 TP 3020",
    ), **changes)


class ConfigTests(TestCase):
    def test_login_needs_only_application_credentials_and_ignores_recording_config(self):
        env = {"P2_API_ID": "123", "P2_API_HASH": "a" * 32,
               "P2_CHANNELS": "not yet configured", "P2_RETENTION_DAYS": "",
               "P2_TERMS_REVIEWED_ON": ""}
        with TemporaryDirectory() as temp:
            settings = load_login_settings(Path(temp), env)
            self.assertIsInstance(settings, LoginSettings)
            self.assertFalse(settings.providers)
            self.assertFalse(hasattr(settings, "terms_reviewed_on"))
            self.assertNotIn("a" * 32, repr(settings))

    def test_login_missing_credentials_fails_without_echoing_values(self):
        with TemporaryDirectory() as temp:
            for env in ({}, {"P2_API_ID": "123", "P2_API_HASH": "private-invalid-value"}):
                with self.assertRaises(ValueError) as error:
                    load_login_settings(Path(temp), env)
                self.assertNotIn("private-invalid-value", str(error.exception))

    def test_recording_still_requires_retention_and_review_with_valid_channel(self):
        env = {"P2_API_ID": "123", "P2_API_HASH": "a" * 32,
               "P2_CHANNELS": json.dumps({"synthetic_gold": CHAT})}
        with TemporaryDirectory() as temp, self.assertRaises(ValueError):
            load_recorder_settings(Path(temp), env)

    def test_login_and_channels_cli_do_not_load_recorder_settings_or_open_journal(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "pyproject.toml").touch()
            for command in ("login", "channels"):
                with patch("pathlib.Path.cwd", return_value=root), patch(
                    "trading_app.services.p2_recorder.load_login_settings",
                    return_value=LoginSettings(123, "a" * 32)
                ), patch("trading_app.services.p2_recorder.load_recorder_settings", side_effect=AssertionError), \
                    patch("trading_app.services.p2_recorder.Journal", side_effect=AssertionError), \
                    patch("trading_app.services.p2_recorder.network_command", new_callable=AsyncMock) as network:
                    self.assertEqual(main([command]), 0)
                    self.assertIsInstance(network.call_args.args[1], LoginSettings)
                self.assertFalse((root / "data/p2/raw").exists())

    def test_config_only_supported_p2_values_and_environment_override(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            (root / ".env").write_text(
                'TRADE_AI_ACCOUNT_TYPE=bad-for-p1\nP2_API_ID=123\nP2_API_HASH=' + 'a' * 32 +
                '\nP2_CHANNELS=\'{"synthetic_gold":' + str(CHAT) +
                '}\'\nP2_RETENTION_DAYS=1\nP2_TERMS_REVIEWED_ON=2026-01-01\n')
            settings = load_recorder_settings(root, {"P2_RETENTION_DAYS": "7"})
            self.assertEqual(settings.providers, PROVIDERS)
            self.assertEqual(settings.retention_days, 7)
            self.assertNotIn("a" * 32, repr(settings))

    def test_invalid_allowlist_retention_secrets_and_future_review_fail_closed(self):
        good = dict(api_id=123, api_hash="a" * 32, providers=PROVIDERS,
                    retention_days=7, terms_reviewed_on="2026-01-01")
        for changes in ({"providers": {-1001: "fake"}}, {"providers": {CHAT: "../private"}},
                        {"providers": {CHAT: "same", OTHER: "same"}}, {"retention_days": 0},
                        {"api_hash": "bad"}, {"terms_reviewed_on": "2999-01-01"}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                RecorderSettings(**(good | changes))

    def test_blank_allowlist_only_allowed_for_login(self):
        env = {"P2_API_ID": "123", "P2_API_HASH": "a" * 32,
               "P2_RETENTION_DAYS": "7", "P2_TERMS_REVIEWED_ON": "2026-01-01"}
        with TemporaryDirectory() as temp:
            self.assertFalse(load_recorder_settings(Path(temp), env, require_channels=False).providers)
            with self.assertRaises(ValueError):
                load_recorder_settings(Path(temp), env)

    def test_invalid_config_error_does_not_echo_input(self):
        with TemporaryDirectory() as temp:
            with self.assertRaises(ValueError) as raised:
                load_recorder_settings(Path(temp), {"P2_CHANNELS": "sensitive invalid input"})
            self.assertNotIn("sensitive", str(raised.exception))

    def test_runtime_escape_rejected(self):
        with TemporaryDirectory() as temp:
            with self.assertRaises(ValueError):
                local_path(Path(temp), "../outside")

    def test_hidden_prompt_fails_instead_of_echoing(self):
        from getpass import GetPassWarning
        import warnings
        def unsafe(*args):
            warnings.warn("no terminal", GetPassWarning)
        with patch("trading_app.p2.telegram_gateway.telethon_source.getpass", unsafe):
            with self.assertRaises(GetPassWarning):
                private_prompt("local")

    def test_offline_status_never_loads_config_or_connects(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "pyproject.toml").touch()
            with patch("pathlib.Path.cwd", return_value=root), patch(
                "trading_app.services.p2_recorder.load_recorder_settings", side_effect=AssertionError
            ), contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(main(["status"]), 0)
            self.assertEqual(json.loads(output.getvalue())["state"], "NOT_STARTED")

    def test_privacy_purge_does_not_require_credentials(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "pyproject.toml").touch()
            journal = Journal(root / "data/p2/raw/journal.jsonl", PROVIDERS)
            journal.commit([observation()])
            with patch("pathlib.Path.cwd", return_value=root), patch(
                "trading_app.services.p2_recorder.load_recorder_settings", side_effect=AssertionError
            ), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main(["purge-provider", "--provider", "synthetic_gold"]), 0)
            self.assertFalse(Journal(journal.path, {}, maintenance=True).rows)


class JournalTests(TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "journal.jsonl"
        self.journal = Journal(self.path, PROVIDERS)

    def test_duplicate_edit_and_reverted_content_are_distinct(self):
        base = observation()
        edit = replace(base, kind=MessageEventKind.EDIT, edited_at=NOW, text="NEW SYNTHETIC SL")
        revert = replace(base, kind=MessageEventKind.EDIT, edited_at=NOW + timedelta(seconds=1))
        result = self.journal.commit([base, base, edit, revert])
        self.assertEqual(result["new_revisions"], 3)
        self.assertEqual(result["duplicates"], 1)
        self.assertEqual(len(Journal(self.path, PROVIDERS).rows), 3)

    def test_history_live_overlap_preserves_actual_earlier_receipt(self):
        backfill = observation()
        live = replace(backfill, capture_mode=CaptureMode.LIVE, observed_at=NOW - timedelta(seconds=2))
        self.journal.commit([backfill])
        result = self.journal.commit([live, live])
        self.assertEqual(result["new_revisions"], 0)
        row = next(iter(Journal(self.path, PROVIDERS).rows.values()))
        self.assertEqual(len(row["first_receipts"]), 2)
        self.assertEqual(row["observation"]["observed_at"], live.observed_at.isoformat())
        self.assertFalse(row["execution_eligible"])

    def test_allowlist_applied_before_disk_and_provider_binding_is_stable(self):
        result = self.journal.commit([observation(chat_id=OTHER, text="FORBIDDEN")])
        self.assertEqual(result["filtered"], 1)
        self.assertNotIn("FORBIDDEN", self.path.read_text())
        with self.assertRaises(ValueError):
            Journal(self.path, {CHAT: "renamed"})
        with self.assertRaises(ValueError):
            Journal(self.path, {OTHER: "synthetic_gold"})

    def test_provider_identity_separates_equal_message_numbers(self):
        journal = Journal(self.path, {CHAT: "synthetic_gold", OTHER: "other_gold"})
        journal.commit([observation(), observation(chat_id=OTHER)])
        self.assertEqual(len(journal.rows), 2)

    def test_torn_append_restores_last_committed_cursor(self):
        self.journal.commit([observation()], {"older": 42})
        with self.path.open("ab") as stream:
            stream.write(b'{"version":1,"cursors":{"older":1}')
        resumed = Journal(self.path, PROVIDERS)
        self.assertEqual(resumed.cursor("older"), 42)
        self.assertEqual(len(resumed.rows), 1)
        self.assertTrue(self.path.read_bytes().endswith(b"\n"))

    def test_complete_corruption_is_not_silently_discarded(self):
        with self.path.open("ab") as stream:
            stream.write(b'{broken}\n')
        with self.assertRaisesRegex(RuntimeError, "CORRUPT"):
            Journal(self.path, PROVIDERS)

    def test_storage_failure_does_not_advance_in_memory_checkpoint(self):
        self.journal.commit([observation()], {"older": 42})
        with patch("trading_app.p2.storage.journal.os.fsync", side_effect=OSError("disk failure")):
            with self.assertRaises(OSError):
                self.journal.commit([observation(message_id=41)], {"older": 41})
        self.assertEqual(self.journal.cursor("older"), 42)
        with self.assertRaisesRegex(RuntimeError, "RESTART_REQUIRED"):
            self.journal.commit([])
        # If the OS persisted the complete line despite fsync's error, replay can
        # accept both data and cursor. It must never recover a cursor without data.
        resumed = Journal(self.path, PROVIDERS)
        self.assertEqual(len(resumed.rows), 2 if resumed.cursor("older") == 41 else 1)

    def test_delete_erases_all_revisions_and_prevents_resurrection(self):
        base = observation()
        self.journal.commit([base, replace(base, text="SYNTHETIC EDIT", edited_at=NOW)])
        self.journal.commit([replace(base, kind=MessageEventKind.DELETE, text=None)])
        self.assertNotIn("SYNTHETIC", self.path.read_text())
        self.assertEqual(len(self.journal.rows), 0)
        self.journal.commit([base])
        self.assertEqual(len(self.journal.rows), 0)
        tombstone = self.journal.redactions[self.journal.key(base)]
        self.assertEqual(tombstone["observed_at"], NOW.isoformat())
        self.assertEqual(tombstone["reason"], "TELEGRAM_DELETE_NOTICE")

    def test_interrupted_privacy_compaction_finishes_at_restart(self):
        base = observation()
        self.journal.commit([base])
        with patch.object(self.journal, "compact", side_effect=OSError("disk")):
            with self.assertRaises(OSError):
                self.journal.commit([replace(base, kind=MessageEventKind.DELETE)])
        resumed = Journal(self.path, PROVIDERS)
        self.assertFalse(resumed.rows)
        self.assertNotIn("SYNTHETIC", self.path.read_text())

    def test_retention_and_provider_purge_are_not_claimed_as_deletions(self):
        base = observation()
        self.journal.commit([base])
        self.assertEqual(self.journal.expire(7, NOW + timedelta(days=8)), 1)
        self.assertEqual(self.journal.redactions[self.journal.key(base)]["reason"], "RETENTION_EXPIRED")
        self.journal.commit([observation(message_id=50)])
        self.journal.purge_provider("synthetic_gold")
        self.journal.commit([observation(message_id=51)])
        self.assertFalse(self.journal.rows)
        self.assertIn("synthetic_gold", Journal(self.path, PROVIDERS).blocked)

    def test_writer_lock_rejects_second_writer_and_releases(self):
        path = self.path.with_suffix(".lock")
        with WriterLock(path):
            with self.assertRaisesRegex(RuntimeError, "ALREADY_RUNNING"):
                with WriterLock(path):
                    pass
        with WriterLock(path):
            pass

    def test_source_policy_survives_restart_without_credentials(self):
        self.journal.record_policy(7, "2026-01-01")
        resumed = Journal(self.path, {}, maintenance=True)
        self.assertEqual(resumed.policy["retention_days"], 7)
        self.assertFalse(resumed.policy["ai_ml_use_allowed"])
        self.assertNotIn("api_hash", self.path.read_text())

    def test_status_distinguishes_idle_stale_clock_and_stopped(self):
        path = self.path.with_suffix(".status")
        atomic_json(path, {"state": "CONNECTED_IDLE", "heartbeat_at": NOW.isoformat()})
        self.assertEqual(read_status(path, NOW)["state"], "CONNECTED_IDLE")
        self.assertEqual(read_status(path, NOW + timedelta(seconds=61))["state"], "STALE_PROCESS")
        self.assertEqual(read_status(path, NOW - timedelta(seconds=10))["state"], "CLOCK_REGRESSION")


class RecorderTests(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.journal = Journal(self.root / "journal.jsonl", PROVIDERS)
        self.waits = []
        async def sleep(seconds):
            self.waits.append(seconds)
        self.sleep = sleep

    def recorder(self, source):
        return Recorder(source, self.journal, self.root / "status.json", 365, sleep=self.sleep)

    async def test_bounded_history_resume_empty_page_and_no_gap_deletions(self):
        source = FakeRecorderSource({
            (CHAT, 0): HistoryPage((observation(message_id=50), observation(message_id=42)), 42, False),
            (CHAT, 42): HistoryPage((observation(message_id=30),), 30, False),
        })
        await self.recorder(source).run(history_pages=1, history_only=True)
        self.assertEqual(self.journal.cursor("synthetic_gold:history_before"), 42)
        self.journal = Journal(self.root / "journal.jsonl", PROVIDERS)
        source2 = FakeRecorderSource(source.pages)
        await self.recorder(source2).run(history_pages=2, history_only=True)
        self.assertEqual(source2.history_calls[0][1], 42)
        self.assertTrue(self.journal.cursor("synthetic_gold:history_exhausted"))
        self.assertFalse(self.journal.suppressed)
        self.assertEqual(len(self.journal.rows), 3)

    async def test_live_edit_delete_and_other_channel_filtered_while_backfilling(self):
        base = observation()
        source = FakeRecorderSource({(CHAT, 0): HistoryPage((base,), 42, False)}, batches=[
            (replace(base, capture_mode=CaptureMode.LIVE),
             replace(base, text="SYNTHETIC EDIT", edited_at=NOW, kind=MessageEventKind.EDIT),
             observation(chat_id=OTHER),),
            (replace(base, kind=MessageEventKind.DELETE),),
        ])
        recorder = self.recorder(source)
        await recorder.run(history_pages=1, history_only=True)
        self.assertEqual(recorder.filtered, 1)
        self.assertFalse(self.journal.rows)
        self.assertGreater(source.health_calls, 0)

    async def test_flood_wait_honored_with_heartbeat_then_reconnect(self):
        source = FakeRecorderSource(failures=[RetryableSourceError("RATE_LIMITED", 25), None])
        recorder = self.recorder(source)
        await recorder.run(history_pages=0, history_only=True)
        self.assertEqual(self.waits, [10, 10, 5])
        self.assertEqual(source.connect_calls, 2)
        self.assertEqual(read_status(recorder.status_path)["state"], "STOPPED")

    async def test_continuous_retries_more_than_five_and_clears_error(self):
        source = FakeRecorderSource(failures=[RetryableSourceError()] * 8 + [None])
        recorder = self.recorder(source)
        await recorder.run(history_pages=0, history_only=True, max_reconnects=None)
        self.assertEqual(source.connect_calls, 9)
        self.assertEqual(recorder.reconnects, 8)
        self.assertIsNone(recorder.last_error)
        self.assertEqual(read_status(recorder.status_path)["state"], "STOPPED")
        from trading_app.p2.storage.diagnostics import log_directory
        # Temp roots under data/p2 use the same central diagnostic directory as
        # the application; do not assume the status file's immediate parent.
        self.assertTrue(list(log_directory(recorder.status_path).glob('errors-*.jsonl')))

    async def test_disconnect_and_retry_exhaustion_produce_failure(self):
        source = FakeRecorderSource(failures=[RetryableSourceError()] * 3)
        recorder = self.recorder(source)
        with self.assertRaisesRegex(SourceError, "RECONNECT_LIMIT"):
            await recorder.run(history_pages=0, history_only=True, max_reconnects=1)
        self.assertEqual(read_status(recorder.status_path)["state"], "FAILED")
        self.assertTrue(source.closed)

    async def test_live_window_recovery_never_promotes_backfill(self):
        base = observation()
        source = FakeRecorderSource({(CHAT, 0): HistoryPage((base,), 42, False)})
        await self.recorder(source).run(history_pages=0, live_seconds=0.01)
        row = next(iter(self.journal.rows.values()))
        self.assertEqual(row["observation"]["capture_mode"], "HISTORICAL_BACKFILL")
        self.assertFalse(row["execution_eligible"])

    async def test_invalid_cursor_and_wrong_chat_do_not_advance_checkpoint(self):
        for page in (HistoryPage((observation(),), 0, False),
                     HistoryPage((observation(chat_id=OTHER),), 42, False)):
            source = FakeRecorderSource({(CHAT, 0): page})
            with self.assertRaises(SourceError):
                await self.recorder(source).run(history_pages=1, history_only=True)
            self.assertEqual(self.journal.cursor("synthetic_gold:history_before"), 0)

    async def test_reverification_unavailable_redacts_without_deletion_claim(self):
        self.journal.commit([observation()])
        source = FakeRecorderSource()
        source.verify = AsyncMock(return_value=((), [42]))
        await self.recorder(source).verify_retained()
        self.assertFalse(self.journal.rows)
        self.assertEqual(next(iter(self.journal.redactions.values()))["reason"], "UNAVAILABLE_OR_DELETED")

    async def test_storage_failure_stops_source_without_cursor_advance(self):
        source = FakeRecorderSource({(CHAT, 0): HistoryPage((observation(),), 42, False)})
        with patch.object(self.journal, "commit", side_effect=OSError("sensitive disk path")):
            with self.assertRaises(OSError):
                await self.recorder(source).run(history_pages=1, history_only=True)
        self.assertEqual(self.journal.cursor("synthetic_gold:history_before"), 0)
        self.assertTrue(source.closed)
        self.assertNotIn("sensitive", (self.root / "status.json").read_text())

    async def test_partial_history_disconnect_retries_from_committed_cursor_with_same_budget(self):
        class InterruptedSource(FakeRecorderSource):
            async def history(inner, chat, before, limit):
                if before == 42 and inner.connect_calls == 1:
                    raise RetryableSourceError()
                return await super().history(chat, before, limit)
        source = InterruptedSource({
            (CHAT, 0): HistoryPage((observation(),), 42, False),
            (CHAT, 42): HistoryPage((observation(message_id=40),), 40, False),
        })
        await self.recorder(source).run(history_pages=2, history_only=True)
        self.assertEqual(len(self.journal.rows), 2)
        self.assertEqual(source.connect_calls, 2)
        self.assertEqual(source.history_calls, [(CHAT, 0, 100), (CHAT, 42, 100)])

    async def test_offline_recorder_selftest(self):
        from trading_app.services.p2_recorder_selftest import run_selftest
        result = await run_selftest()
        self.assertEqual(result["status"], "P2_RECORDER_OFFLINE_OK")
        self.assertEqual(result["synthetic_benchmark_revisions"], 1000)
        self.assertFalse(result["telegram_connected"])

    async def test_modules_do_not_expose_trading_or_message_send_capabilities(self):
        import ast
        root = Path(__file__).parents[1] / "src/trading_app/p2"
        forbidden = {"order_send", "send_message", "forward_messages", "download_media",
                     "JoinChannelRequest", "send_read_acknowledge", "buy", "sell", "close_position"}
        native_methods = {
            ('demo/native_broker.py', 'NativeBroker'): {'submit', 'submit_entry_pair', 'cancel', '_manage_once', 'close_for_replacement'},
            ('demo/account_close_all.py', 'CloseAllExecutor'): {'step'},
        }
        for path in root.rglob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            authorized = set()
            for cls in (node for node in tree.body if isinstance(node, ast.ClassDef)):
                methods = native_methods.get((path.relative_to(root).as_posix(), cls.name), set())
                for method in (node for node in cls.body if isinstance(node, ast.FunctionDef) and node.name in methods):
                    sends = [node for node in ast.walk(method) if isinstance(node, ast.Call)
                             and isinstance(node.func, ast.Attribute) and node.func.attr == 'order_send']
                    self.assertLessEqual(len(sends), 1, f'{cls.name}.{method.name}')
                    authorized.update(sends)
            for node in ast.walk(tree):
                if isinstance(node, ast.Call):
                    name = getattr(node.func, "attr", getattr(node.func, "id", ""))
                    # Includes the separately granted, owner-only emergency close.
                    # The recorder, parser and shadow modules remain receive-only.
                    if node in authorized:
                        continue
                    self.assertNotIn(name, forbidden, str(path))

    async def test_access_loss_purges_and_blocks_provider(self):
        self.journal.commit([observation()])
        source = FakeRecorderSource(failures=[SourceError("P2_ACCESS_LOST")])
        with self.assertRaises(SourceError):
            await self.recorder(source).run(history_pages=0, history_only=True)
        self.assertFalse(self.journal.rows)
        self.assertIn("synthetic_gold", self.journal.blocked)


class AdapterTests(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        try:
            from telethon import types
        except ImportError:
            self.skipTest("optional Telethon extra not installed; adapter contract not verified")
        self.types = types
        self.settings = RecorderSettings(123, "a" * 32, PROVIDERS, 7, "2026-01-01")
        self.client = SimpleNamespace(add_event_handler=lambda callback: None)
        self.source = TelethonSource(self.settings, None, client=self.client, types=types)

    def message(self, **kwargs):
        return self.types.Message(id=42, peer_id=self.types.PeerChannel(42), date=NOW,
                                  message="SYNTHETIC", **kwargs)

    async def test_real_types_new_edit_caption_reply_and_deletion(self):
        types = self.types
        message = self.message(media=types.MessageMediaPhoto(),
                               reply_to=types.MessageReplyHeader(reply_to_msg_id=40), grouped_id=123)
        receipt_start = utcnow()
        await self.source.on_update(types.UpdateNewChannelMessage(message, 1, 1))
        events = await self.source.poll(0.01)
        self.assertEqual(events[0].caption, "SYNTHETIC")
        self.assertIsNone(events[0].text)
        self.assertEqual(events[0].reply_to_message_id, 40)
        self.assertEqual(events[0].grouped_id, 123)
        self.assertGreaterEqual(events[0].observed_at, receipt_start)
        self.assertLessEqual(events[0].observed_at, utcnow())
        await self.source.on_update(types.UpdateEditChannelMessage(self.message(edit_date=NOW), 2, 1))
        self.assertEqual((await self.source.poll(0.01))[0].kind, MessageEventKind.EDIT)
        await self.source.on_update(types.UpdateDeleteChannelMessages(channel_id=42, messages=[42], pts=3, pts_count=1))
        deletion = (await self.source.poll(0.01))[0]
        self.assertIsNone(deletion.published_at)
        self.assertEqual(deletion.kind, MessageEventKind.DELETE)

    async def test_reconnect_backlog_is_historical_despite_new_receipt(self):
        self.source.live_since = NOW + timedelta(seconds=1)
        await self.source.on_update(self.types.UpdateNewChannelMessage(self.message(),1,1))
        self.assertEqual((await self.source.poll(.01))[0].capture_mode,CaptureMode.BACKFILL)

    async def test_delayed_post_from_connected_period_remains_live(self):
        self.source.live_since = NOW - timedelta(minutes=2)
        await self.source.on_update(self.types.UpdateNewChannelMessage(self.message(),1,1))
        self.assertEqual((await self.source.poll(.01))[0].capture_mode,CaptureMode.LIVE)

    async def test_unallowlisted_and_chatless_deletions_never_enter_queue(self):
        types = self.types
        other = types.Message(id=42, peer_id=types.PeerChannel(43), date=NOW, message="PRIVATE")
        await self.source.on_update(types.UpdateNewChannelMessage(other, 1, 1))
        await self.source.on_update(types.UpdateDeleteMessages(messages=[42], pts=2, pts_count=1))
        self.assertEqual(await self.source.poll(0.001), ())

    async def test_protected_and_ttl_content_become_redaction_not_deletion(self):
        for message in (self.message(noforwards=True), self.message(ttl_period=60)):
            event = normalize_message(message, CHAT, CaptureMode.LIVE, NOW)
            self.assertEqual(event.kind, MessageEventKind.REDACT)
            self.assertIsNone(event.text)
            self.assertIsNone(event.caption)

    async def test_overflow_and_invalid_update_fail_visibly(self):
        self.source.queue = asyncio.Queue(maxsize=1)
        update = self.types.UpdateNewChannelMessage(self.message(), 1, 1)
        await self.source.on_update(update)
        await self.source.on_update(update)
        with self.assertRaisesRegex(SourceError, "QUEUE_OVERFLOW"):
            await self.source.poll(0.001)

    async def test_history_keeps_service_ids_for_pagination(self):
        self.source.entities = {CHAT: object()}
        service = self.types.MessageService(id=41, peer_id=self.types.PeerChannel(42), date=NOW,
                                           action=self.types.MessageActionEmpty())
        self.client.get_messages = AsyncMock(return_value=[self.message(), service])
        page = await self.source.history(CHAT, 0, 100)
        self.assertEqual(page.next_before, 41)
        self.assertEqual(len(page.events), 1)
        self.assertFalse(page.exhausted)

    async def test_rpc_exception_payload_is_not_exposed(self):
        async def fail():
            raise RuntimeError("sensitive secret message")
        with self.assertRaises(SourceError) as error:
            await self.source._call(fail())
        self.assertNotIn("sensitive", str(error.exception))

    async def test_history_response_peer_cannot_bypass_allowlist(self):
        self.source.entities = {CHAT: object()}
        wrong = self.types.Message(id=42, peer_id=self.types.PeerChannel(43), date=NOW, message="PRIVATE")
        self.client.get_messages = AsyncMock(return_value=[wrong])
        with self.assertRaisesRegex(SourceError, "CHANNEL_MISMATCH"):
            await self.source.history(CHAT, 0, 100)

    async def test_local_login_existing_session_never_prompts(self):
        self.client.connect = AsyncMock()
        self.client.is_user_authorized = AsyncMock(return_value=True)
        with patch("trading_app.p2.telegram_gateway.telethon_source.private_prompt", side_effect=AssertionError):
            await self.source.login()

    async def test_local_login_2fa_inputs_only_reach_authentication(self):
        class SessionPasswordNeededError(Exception):
            pass
        self.client.connect = AsyncMock()
        self.client.is_user_authorized = AsyncMock(side_effect=[False, True])
        self.client.send_code_request = AsyncMock()
        self.client.sign_in = AsyncMock(side_effect=[SessionPasswordNeededError(), None])
        with patch("trading_app.p2.telegram_gateway.telethon_source.private_prompt",
                   side_effect=["synthetic-phone", "synthetic-code", "synthetic-password"]), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            await self.source.login()
        self.assertEqual(output.getvalue(), "")
        self.client.sign_in.assert_any_await(phone="synthetic-phone", code="synthetic-code")
        self.client.sign_in.assert_any_await(password="synthetic-password")

    async def test_connect_requires_joined_allowlisted_broadcast_and_refuses_protection(self):
        self.client.connect = AsyncMock()
        self.client.is_user_authorized = AsyncMock(return_value=True)
        self.client.catch_up = AsyncMock()
        self.client.get_dialogs = AsyncMock(return_value=[SimpleNamespace(
            id=CHAT, entity=SimpleNamespace(broadcast=True, left=False, noforwards=False))])
        await self.source.connect()
        self.client.get_dialogs.assert_awaited_once_with(limit=500)
        self.client.catch_up.assert_awaited_once()
        self.client.get_dialogs.return_value[0].entity.noforwards = True
        with self.assertRaisesRegex(SourceError, "PROTECTED"):
            await self.source.connect()

    async def test_health_is_server_roundtrip_not_just_idle_queue(self):
        client = AsyncMock()
        client.add_event_handler = lambda callback: None
        client.is_connected = lambda: True
        source = TelethonSource(self.settings, None, client=client, types=self.types)
        await source.health()
        client.assert_awaited_once()
        client.is_connected = lambda: False
        with self.assertRaises(RetryableSourceError):
            await source.health()
