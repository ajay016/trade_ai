import contextlib
import io
import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from trading_app.p2.schemas import CaptureMode, MessageEventKind
from trading_app.p2.signals.lifecycle import build_lifecycle, summarize, verify_saved_lifecycle
from trading_app.p2.signals.parser import parse_observation
from trading_app.p2.signals.pipeline import parse_journal
from trading_app.p2.signals.synthetic import BUY, CHAT, PROVIDER, envelope, observation
from trading_app.p2.storage.journal import Journal, WriterLock
from trading_app.services.p2_lifecycle import main, run

NOW = datetime(2026, 9, 9, tzinfo=UTC)
COMPOUND = "TP 1 & 2 are BOTH hit ✅\n\n+ 60 pips profit secured as we used double lotsize 🔥\n\nMove your SL back to entry."


def event(mid=1, body=None, received=0, source=0, reply=None, **changes):
    return observation(message_id=mid, text=envelope(BUY) if body is None else body,
                       observed_at=NOW + timedelta(seconds=received),
                       published_at=NOW + timedelta(seconds=source - 100),
                       reply_to_message_id=reply, **changes)


class UpdateTests(TestCase):
    def test_reviewed_compound_claim_and_entry_stop(self):
        result = parse_observation(event(2, COMPOUND, reply=1), PROVIDER, "a" * 64)
        self.assertEqual(result.status, "PARSED")
        self.assertEqual(result.operations, (("TP_CLAIM", "1"), ("TP_CLAIM", "2"), ("MOVE_SL_TO_ENTRY", None)))
        self.assertIsNone(result.stop_loss)

    def test_missing_reply_and_global_scope_are_never_applied(self):
        result = parse_observation(event(2, COMPOUND), PROVIDER, "a" * 64)
        self.assertEqual(result.reason, "MISSING_REPLY_TARGET")
        text = "Close all gold sell positions if you have them.\n\nWe go back to buys."
        self.assertEqual(parse_observation(event(2, text, reply=1), PROVIDER, "a" * 64).reason,
                         "AMBIGUOUS_GLOBAL_SCOPE")

    def test_update_full_match_and_invalid_claim(self):
        for text in ("EXAMPLE\n" + COMPOUND, COMPOUND + "\nOPEN A NEW TRADE", COMPOUND.replace("1 & 2", "1 & 1")):
            self.assertEqual(parse_observation(event(2, text, reply=1), PROVIDER, "a" * 64).status, "UNPARSED")


class LifecycleTests(TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.path = self.root / "data/p2/raw/journal.jsonl"
        self.j = Journal(self.path, {CHAT: PROVIDER})

    def build(self, *events, as_of=None):
        if events:
            self.j.commit(events)
        parse_journal(self.j, PROVIDER)
        return build_lifecycle(self.j, PROVIDER, as_of)

    def state(self, result):
        return next(iter(result["signals"].values()))

    def test_direct_compound_update_is_claim_and_request_not_fill(self):
        result = self.build(event(), event(2, COMPOUND, 2, 1, 1))
        state = self.state(result)
        self.assertEqual(state["claimed_targets"], [1, 2])
        self.assertEqual(state["stop_mode"], "ACTUAL_FILL_ENTRY_REQUESTED")
        self.assertIsNone(state["requested_stop_loss"])
        self.assertEqual(state["state"], "TRACKING")
        self.assertFalse(state["execution_eligible"])
        self.assertEqual(summarize(result)["applied_updates"], 1)

    def test_reply_chain_and_missing_unparsed_cross_channel_parents(self):
        result = self.build(event(), event(2, "TP1 HIT", 1, 1, 1), event(3, "MOVE SL TO 3001", 2, 2, 2))
        self.assertEqual(self.state(result)["requested_stop_loss"], "3001")
        for extra, expected in ((event(4, "CLOSE", 3, 3, 99), "PARENT_NOT_RETAINED"),
                                (event(5, "CLOSE", 4, 4, 1, reply_to_chat_id=CHAT - 1), "CROSS_CHANNEL_REPLY")):
            result = self.build(extra)
            self.assertIn(expected, [e["reason"] for e in result["events"]])
        result = self.build(event(6, "general comment", 5, 5), event(7, "CLOSE", 6, 6, 6))
        self.assertIn("PARENT_UNPARSED", [e["reason"] for e in result["events"]])

    def test_later_parent_resolution_never_backdates_availability(self):
        result = self.build(event(received=10), event(2, "CANCEL", 1, 1, 1), as_of=NOW + timedelta(seconds=5))
        self.assertFalse(result["signals"])
        self.assertEqual(result["events"][0]["reason"], "PARENT_NOT_RETAINED")
        later = self.build(as_of=NOW + timedelta(seconds=10))
        update = next(e for e in later["events"] if e["action"] == "CANCEL")
        self.assertEqual(update["available_at"], (NOW + timedelta(seconds=10)).isoformat())
        self.assertEqual(update["reason"], "DEFERRED_REFERENCE_AVAILABLE")

    def test_parent_future_source_revision_is_not_used(self):
        result = self.build(event(source=10), event(2, "CLOSE", 1, 1, 1))
        self.assertIn("PARENT_REVISION_NEWER_THAN_UPDATE_OR_UNDATED", [e["reason"] for e in result["events"]])
        self.assertEqual(self.state(result)["state"], "TRACKING")

    def test_reply_cycles_are_unresolved(self):
        result = self.build(event(1, "CLOSE", 1, 0, 2), event(2, "CLOSE", 2, 0, 1))
        self.assertTrue(all(e["status"] == "UNRESOLVED" for e in result["events"]))
        self.assertIn("REPLY_CYCLE_OR_DEPTH_LIMIT", [e["reason"] for e in result["events"]])

    def test_newer_signal_revision_updates_terms_without_new_identity(self):
        revised = event(body=envelope(BUY.replace("2990", "2985")), received=2, source=1,
                        kind=MessageEventKind.EDIT)
        result = self.build(event(), revised)
        self.assertEqual(len(result["signals"]), 1)
        self.assertEqual(self.state(result)["requested_stop_loss"], "2985")

    def test_changed_entry_and_unparsed_signal_edit_require_review(self):
        result = self.build(event(), event(body=envelope(BUY.replace("3000-3002", "3001-3002")), received=2, source=1))
        self.assertEqual(self.state(result)["state"], "NEEDS_REVIEW")
        result = self.build(event(body="correction pending", received=3, source=2))
        self.assertIn("SIGNAL_REVISION_UNPARSED", [e["reason"] for e in result["events"]])

    def test_old_revision_or_late_update_cannot_overwrite_newer_state(self):
        result = self.build(event(), event(2, "MOVE SL TO 3001", 1, 5, 1), event(3, "MOVE SL TO 2995", 2, 3, 1))
        self.assertEqual(self.state(result)["requested_stop_loss"], "3001")
        self.assertIn("LATE_SOURCE_UPDATE", [e["reason"] for e in result["events"]])

    def test_edited_update_requires_review_instead_of_undoing_prior_instruction(self):
        result = self.build(event(), event(2, "CANCEL", 1, 1, 1), event(2, "CLOSE", 2, 2, 1, kind=MessageEventKind.EDIT))
        self.assertEqual(self.state(result)["state"], "NEEDS_REVIEW")
        self.assertIn("EDITED_UPDATE_REQUIRES_REVIEW", [e["reason"] for e in result["events"]])

    def test_cancel_and_close_are_provider_states_and_not_reopened(self):
        result = self.build(event(), event(2, "CANCEL", 1, 1, 1), event(3, "MOVE SL TO 3001", 2, 2, 1))
        self.assertEqual(self.state(result)["state"], "PROVIDER_CANCELLED")
        self.assertIn("SIGNAL_TERMINAL_OR_REQUIRES_REVIEW", [e["reason"] for e in result["events"]])

    def test_unknown_target_compound_does_not_partially_apply(self):
        result = self.build(event(), event(2, COMPOUND.replace("1 & 2", "1 & 3"), 1, 1, 1))
        self.assertEqual(self.state(result)["claimed_targets"], [])
        self.assertEqual(self.state(result)["stop_mode"], "ABSOLUTE_PROVIDER_REQUEST")

    def test_tp_claim_alone_does_not_automatically_move_stop(self):
        result = self.build(event(), event(2, "TP1 HIT", 1, 1, 1))
        self.assertEqual(self.state(result)["requested_stop_loss"], "2990")

    def test_explicit_close_context_must_agree_with_replied_signal(self):
        text = "Close the extra gold sells from 3000 here with + 40 pips profit."
        result = self.build(event(), event(2, text, 1, 1, 1))
        self.assertEqual(self.state(result)["state"], "TRACKING")
        self.assertIn("UPDATE_CONTEXT_MISMATCH", [e["reason"] for e in result["events"]])

    def test_later_parent_edit_cannot_retroactively_change_old_update_link(self):
        first = event()
        result = self.build(first, event(2, "TP1 HIT", 1, 10, 1),
                            event(body=envelope(BUY.replace("2990", "2985")), received=10, source=5))
        update = next(e for e in result["events"] if e["action"] == "TP_CLAIM")
        self.assertEqual(update["root_revision"], next(e["source_revision"] for e in result["events"] if e["reason"] == "SIGNAL_RECORDED"))
        self.assertEqual(self.state(result)["requested_stop_loss"], "2990")

    def test_ambiguous_parent_versions_and_provider_scope(self):
        second = event(body=envelope(BUY.replace("2990", "2985")))
        result = self.build(event(), second, event(2, "CLOSE", 1, 1, 1))
        self.assertIn("AMBIGUOUS_PARENT_REVISION", [e["reason"] for e in result["events"]])
        self.assertEqual(self.state(result)["state"], "NEEDS_REVIEW")
        multi = Journal(self.path, {CHAT: PROVIDER, CHAT - 1: "other"})
        multi.commit([replace(event(50), chat_id=CHAT - 1)])
        self.assertNotIn(f"telegram-mtproto:{CHAT - 1}:50", build_lifecycle(multi, PROVIDER)["signals"])

    def test_torn_snapshot_and_compaction_failure_recover_without_stale_prices(self):
        self.j.save_lifecycle(self.build(event()))
        with self.path.open("ab") as stream:
            stream.write(b'{"version":1,"lifecycle":')
        restored = Journal(self.path, {CHAT: PROVIDER})
        self.assertIsNotNone(restored.lifecycle)
        with patch("trading_app.p2.storage.journal.os.replace", side_effect=OSError):
            with self.assertRaises(OSError):
                restored.commit([event(kind=MessageEventKind.DELETE)])
        restarted = Journal(self.path, {CHAT: PROVIDER})
        self.assertIsNone(restarted.lifecycle)
        self.assertFalse(restarted.rows)

    def test_tied_updates_and_conflicting_parent_revisions(self):
        result = self.build(event(), event(2, "CANCEL", 1, 1, 1), event(3, "CLOSE", 1, 1, 1))
        self.assertEqual(self.state(result)["state"], "TRACKING")
        self.assertEqual(sum(e["reason"] == "AMBIGUOUS_SIMULTANEOUS_UPDATES" for e in result["events"]), 2)

    def test_expiry_is_explicit_and_replay_horizon_is_aware(self):
        body = envelope(BUY + "\nEXPIRY: 2026-09-09T00:00:05Z")
        result = self.build(event(body=body), as_of=NOW + timedelta(seconds=6))
        self.assertEqual(self.state(result)["state"], "EXPLICITLY_EXPIRED")
        with self.assertRaises(ValueError):
            self.build(as_of=NOW.replace(tzinfo=None))

    def test_cache_replay_idempotency_and_invalidation_on_parent_delete(self):
        result = self.build(event(), event(2, "TP1 HIT", 1, 1, 1))
        self.assertTrue(self.j.save_lifecycle(result))
        reopened = Journal(self.path, {CHAT: PROVIDER})
        self.assertFalse(reopened.save_lifecycle(build_lifecycle(reopened, PROVIDER)))
        reopened.commit([event(kind=MessageEventKind.DELETE)])
        self.assertIsNone(reopened.lifecycle)
        self.assertNotIn('"signals":{', self.path.read_text())
        parse_journal(reopened, PROVIDER)
        self.assertEqual(build_lifecycle(reopened, PROVIDER)["events"][0]["reason"], "PARENT_NOT_RETAINED")

    def test_update_deletion_expiry_and_purge_invalidate_cached_projection(self):
        self.j.save_lifecycle(self.build(event(), event(2, "CANCEL", 1, 1, 1)))
        self.j.commit([event(2, kind=MessageEventKind.REDACT)])
        self.assertIsNone(self.j.lifecycle)
        self.j.save_lifecycle(self.build())
        self.j.expire(1, NOW + timedelta(days=2))
        self.assertIsNone(self.j.lifecycle)
        self.assertFalse(self.j.rows)
        self.j.purge_provider(PROVIDER)
        with self.assertRaisesRegex(ValueError, "P2_PROVIDER_BLOCKED"):
            self.build()

    def test_snapshot_write_failure_and_source_mismatch_fail_closed(self):
        result = self.build(event())
        with self.assertRaises(ValueError):
            self.j.save_lifecycle(result | {"source_fingerprint": "wrong"})
        with patch("trading_app.p2.storage.journal.os.fsync", side_effect=OSError):
            with self.assertRaises(OSError):
                self.j.save_lifecycle(result)
        self.assertIsNone(self.j.lifecycle)
        self.assertTrue(self.j.failed)

    def test_saved_verification_detects_corrupt_source_or_references(self):
        self.j.save_lifecycle(self.build(event()))
        self.assertEqual(verify_saved_lifecycle(self.j)["source_revisions_checked"], 1)
        self.j.lifecycle["events"][0]["message_key"] = "incorrect"
        with self.assertRaisesRegex(ValueError, "P2_LIFECYCLE_VERIFICATION_FAILED"):
            verify_saved_lifecycle(self.j)

    def test_lifecycle_selftest_has_expected_saved_state(self):
        from trading_app.services.p2_lifecycle_selftest import run_selftest
        report = run_selftest()
        self.assertEqual(report["status"], "P2_LIFECYCLE_SYNTHETIC_OK")
        self.assertEqual(report["summary"]["applied_updates"], 2)
        self.assertTrue(report["purge_invalidated_projection"])

    def test_cli_report_saved_safe_and_lock_enforced(self):
        (self.root / "pyproject.toml").touch()
        (self.root / ".env").write_text("P2_RETENTION_DAYS=10")
        self.build(event())
        with patch("trading_app.p2.storage.journal.utcnow", return_value=NOW):
            report = run(self.root, PROVIDER)
        self.assertEqual(report["signals"], 1)
        text = (self.root / "data/p2/reports/lifecycle_summary.json").read_text()
        for private in ("BUY GOLD", "2990", str(CHAT), '"source_revision":'):
            self.assertNotIn(private, text)
        with WriterLock(self.root / ".secrets/p2/process.lock"), self.assertRaises(RuntimeError):
            run(self.root, PROVIDER)
        with patch("trading_app.services.p2_lifecycle.run", side_effect=RuntimeError("secret details")), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main(["--provider", PROVIDER]), 2)
        self.assertNotIn("secret details", output.getvalue())
