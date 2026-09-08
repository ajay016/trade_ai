import contextlib
import io
import json
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from trading_app.p2.schemas import CaptureMode, MessageEventKind
from trading_app.p2.shadow.inputs import Assumptions, load_inputs, number, timestamp, validate_quotes
from trading_app.p2.shadow.replay import replay, summarize
from trading_app.p2.shadow.synthetic import NOW, assumptions, at, message, quote, two_target_quotes
from trading_app.p2.signals.lifecycle import build_lifecycle
from trading_app.p2.signals.pipeline import parse_journal
from trading_app.p2.signals.synthetic import BUY, CHAT, PROVIDER, envelope
from trading_app.p2.storage.journal import Journal, WriterLock
from trading_app.services.p2_shadow_replay import main, run
from trading_app.services.p2_shadow_selftest import run_selftest


class ReplayTests(TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.path = self.root / "data/p2/raw/journal.jsonl"
        self.j = Journal(self.path, {CHAT: PROVIDER})

    def build(self, events=None, quotes=None, policy=None):
        self.j.commit(events if events is not None else [message()])
        parse_journal(self.j, PROVIDER)
        self.lifecycle = build_lifecycle(self.j, PROVIDER)
        return replay(self.j, self.lifecycle, two_target_quotes() if quotes is None else quotes,
                      policy or assumptions(), synthetic=True)

    def state(self, result):
        return next(iter(result["signals"].values()))

    def reasons(self, result):
        return [a["reason"] for a in result["audit"]]

    def test_two_targets_reconcile_costs_and_entry_stop(self):
        result = self.build()
        state = self.state(result)
        self.assertEqual(state["entry"], "3001.1")
        self.assertEqual(state["stop"], state["entry"])
        self.assertEqual([l["exit_reason"] for l in state["legs"]], ["TP1", "TP2"])
        self.assertEqual(Decimal(summarize(result)["completed_simulations_net_usd"]), Decimal("27.46"))
        self.assertEqual(Decimal(state["initial_risk_usd"]), Decimal("22.54"))
        self.assertFalse(result["execution_eligible"])

    def test_sell_uses_bid_entry_and_ask_exit(self):
        body = envelope("SELL GOLD 3000-3002\nSL 3010\nTP1 2990\nTP2 2980")
        result = self.build([message(body=body)], [quote(1, 3001, 3002), quote(2, 2989, 2990),
                                                  quote(3, 2988, 2989), quote(4, 2979, 2980)])
        state = self.state(result)
        self.assertEqual(state["entry"], "3000.9")
        self.assertEqual([l["exit"] for l in state["legs"]], ["2990.1", "2980.1"])

    def test_stop_gap_fills_at_quote_not_original_stop(self):
        state = self.state(self.build(quotes=[quote(1, 3000, 3001), quote(2, 2980, 2981)]))
        self.assertEqual([l["exit"] for l in state["legs"]], ["2979.9", "2979.9"])
        self.assertEqual(Decimal(state["legs"][0]["net_usd"]), Decimal("-21.27"))

    def test_entry_stop_can_lose_after_costs(self):
        quotes = two_target_quotes()[:3] + [quote(4, "3001.1", "3002.1")]
        state = self.state(self.build(quotes=quotes))
        self.assertEqual(state["legs"][1]["exit_reason"], "STOP")
        self.assertEqual(Decimal(state["legs"][1]["net_usd"]), Decimal("-0.17"))

    def test_tp_claim_does_not_close_or_move_stop(self):
        result = self.build([message(), message(2, 1.5, "TP1 HIT", 1)],
                            [quote(1, 3000, 3001), quote(2, 3004, 3005)])
        state = self.state(result)
        self.assertEqual(state["stop"], "2990")
        self.assertFalse(any("exit" in l for l in state["legs"]))
        self.assertIn("PROVIDER_TP_CLAIM_NOT_A_FILL", self.reasons(result))

    def test_delayed_provider_close_uses_later_quote(self):
        state = self.state(self.build([message(), message(2, 1.5, "CLOSE", 1)],
                                     [quote(1, 3000, 3001), quote(2, 3004, 3005)]))
        self.assertEqual([l["exit_reason"] for l in state["legs"]], ["PROVIDER_CLOSE"] * 2)
        self.assertEqual(state["legs"][0]["exit_at"], at(2))

    def test_quote_first_tie_preserves_existing_stop(self):
        result = self.build([message(), message(2, 2, "MOVE SL TO ENTRY", 1)],
                            [quote(1, 3000, 3001), quote(2, 2988, 2989)])
        self.assertEqual(self.state(result)["legs"][0]["exit_reason"], "STOP")
        self.assertNotIn("STOP_AMENDMENT_SIMULATED", self.reasons(result))

    def test_cancel_before_entry_and_cancel_after_fill(self):
        result = self.build([message(), message(2, 0.5, "CANCEL", 1)], [quote(1, 3000, 3001)])
        self.assertEqual(self.state(result)["state"], "CANCELLED")
        self.j = Journal(self.root / "second.jsonl", {CHAT: PROVIDER})
        result = self.build([message(), message(2, 1.5, "CANCEL", 1)], two_target_quotes())
        self.assertIn("CANCEL_DOES_NOT_CLOSE_FILLED_ALLOCATIONS", self.reasons(result))
        self.assertEqual(self.state(result)["state"], "SHADOW_CLOSED")

    def test_history_and_initial_edits_never_enter(self):
        result = self.build([message(capture_mode=CaptureMode.BACKFILL)])
        self.assertEqual(self.state(result)["reason"], "HISTORICAL_BACKFILL_NOT_FRESH")
        self.j = Journal(self.root / "second.jsonl", {CHAT: PROVIDER})
        result = self.build([message(kind=MessageEventKind.EDIT, edited_at=NOW)])
        self.assertEqual(self.state(result)["reason"], "INITIAL_EDIT_SNAPSHOT_NOT_FRESH")

    def test_stale_signal_and_latency(self):
        result = self.build(policy=assumptions(latency_seconds="31"))
        self.assertEqual(self.state(result)["reason"], "STALE_SIGNAL_AT_AVAILABILITY")

    def test_explicit_expiry(self):
        body = envelope(BUY + "\nEXPIRES: " + at(1))
        result = self.build([message(body=body)])
        self.assertEqual(self.state(result)["state"], "EXPIRED")

    def test_gap_never_invents_target_order(self):
        state = self.state(self.build(quotes=[quote(1, 3000, 3001), quote(10, 3030, 3031)]))
        self.assertEqual(state["reason"], "QUOTE_GAP")
        self.assertFalse(any("exit" in l for l in state["legs"]))

    def test_stale_history_and_closed_session_quotes(self):
        for changes, reason in [({"received_at": at(5)}, "STALE_QUOTE"),
                                ({"provenance": "HISTORICAL_BACKFILL"}, "QUOTE_ORIGINAL_RECEIPT_UNKNOWN"),
                                ({"tradable": False}, "SESSION_UNAVAILABLE")]:
            with self.subTest(reason=reason):
                result = self.build(quotes=[quote(1, 3000, 3001, **changes)])
                self.assertEqual(self.state(result)["reason"], reason)

    def test_reject_entry_and_exit(self):
        result = self.build(quotes=[quote(1, 3000, 3001, reject_entry=True)])
        self.assertEqual(self.state(result)["reason"], "ENTRY_REJECTED")
        result = self.build(quotes=[quote(1, 3000, 3001), quote(2, 3020, 3021, reject_exit=True)])
        self.assertEqual(self.state(result)["reason"], "EXIT_REJECTED")
        self.assertIsNone(summarize(result)["completed_simulations_net_usd"])

    def test_breakeven_modification_rejected_retains_initial_stop(self):
        quotes = two_target_quotes()[:2] + [quote(3, 3011, 3012, reject_modify=True), quote(4, 2988, 2989)]
        result = self.build(quotes=quotes)
        self.assertEqual(self.state(result)["stop"], "2990")
        self.assertIn("STOP_AMENDMENT_REJECTED_OLD_STOP_RETAINED", self.reasons(result))

    def test_provider_cannot_widen_stop(self):
        result = self.build([message(), message(2, 1.5, "MOVE SL TO 2980", 1)], two_target_quotes())
        self.assertIn("STOP_AMENDMENT_REJECTED_OLD_STOP_RETAINED", self.reasons(result))

    def test_combined_risk_two_signals_cannot_double_exposure(self):
        result = self.build([message(), message(2)], policy=assumptions(max_combined_risk_usd="30"))
        self.assertEqual(summarize(result)["signal_states"], {"SHADOW_CLOSED": 1, "REJECTED": 1})
        self.assertIn("COMBINED_RISK_LIMIT", self.reasons(result))

    def test_source_edit_censors_open_trade_without_rewriting_fill(self):
        result = self.build([message(), message(seconds=1.5, body=envelope(BUY.replace("2990", "2995")),
                                                kind=MessageEventKind.EDIT, edited_at=timestamp(at(1.5)))])
        self.assertEqual(self.state(result)["reason"], "SIGNAL_OR_UPDATE_REVISION_REQUIRES_REVIEW")
        self.assertEqual(self.state(result)["entry"], "3001.1")

    def test_future_revision_cannot_change_completed_result(self):
        initial = self.build()
        later = self.build([message(seconds=10, body="unknown changed signal", kind=MessageEventKind.EDIT,
                                    edited_at=timestamp(at(10)))])
        self.assertEqual(initial["signals"], later["signals"])

    def test_future_quotes_do_not_rewrite_entry(self):
        prefix = self.state(self.build(quotes=two_target_quotes()[:1]))
        full = self.state(self.build())
        self.assertEqual((prefix["entry"], prefix["entry_at"]), (full["entry"], full["entry_at"]))

    def test_unknown_or_missing_quotes_do_not_claim_zero_profit(self):
        result = self.build(quotes=[])
        self.assertEqual(self.state(result)["state"], "NOT_EVALUATED")
        self.assertIsNone(summarize(result)["completed_simulations_net_usd"])

    def test_spread_and_slippage_filters(self):
        result = self.build(quotes=[quote(1, 2990, 3001)])
        self.assertIn("ENTRY_SPREAD_REJECTED", self.reasons(result))
        result = self.build(quotes=[quote(1, 3001, 3002)])
        self.assertEqual(self.state(result)["reason"], "SLIPPAGE_OUTSIDE_ENTRY_ZONE")

    def test_price_outside_zone_not_chased(self):
        result = self.build(quotes=[quote(1, 3010, 3011)])
        self.assertFalse(self.state(result)["legs"])
        self.assertIn("ENTRY_PRICE_OUTSIDE_PROVIDER_ZONE", self.reasons(result))

    def test_pending_order_kind_and_one_target_excluded(self):
        for body, reason in [(BUY.replace("BUY GOLD", "BUY LIMIT GOLD"), "PENDING_ORDER_KIND_NOT_IMPLEMENTED"),
                             (BUY.replace("\nTP2: 3020", ""), "TWO_TARGETS_REQUIRED")]:
            self.j = Journal(self.root / (reason + ".jsonl"), {CHAT: PROVIDER})
            result = self.build([message(body=envelope(body))])
            self.assertEqual(self.state(result)["reason"], reason)

    def test_saved_replay_removed_on_parent_delete(self):
        result = self.build()
        self.j.save_lifecycle(self.lifecycle | {"shadow_replay": result})
        self.j.commit([message(kind=MessageEventKind.DELETE)])
        reopened = Journal(self.path, {}, maintenance=True)
        self.assertIsNone(reopened.lifecycle)
        self.assertNotIn('"shadow_replay"', self.path.read_text())

    def test_saved_replay_removed_on_retention_and_purge(self):
        for method in ("expire", "purge"):
            self.j = Journal(self.root / (method + ".jsonl"), {CHAT: PROVIDER})
            result = self.build()
            self.j.save_lifecycle(self.lifecycle | {"shadow_replay": result})
            if method == "expire":
                self.j.expire(1, timestamp(at(172800)))
            else:
                self.j.purge_provider(PROVIDER)
            self.assertIsNone(Journal(self.j.path, {}, maintenance=True).lifecycle)

    def test_cli_real_history_audit_saved_repeat_and_lock(self):
        self.j.commit([message(capture_mode=CaptureMode.BACKFILL)])
        (self.root / "pyproject.toml").write_text("")
        with patch("trading_app.services.p2_shadow_replay.load_retention_days", return_value=365):
            report = run(self.root, PROVIDER)
            self.assertEqual(report["signal_reasons"], {"HISTORICAL_BACKFILL_NOT_FRESH": 1})
            self.assertTrue(report["saved_replay_verified"])
            self.assertFalse(run(self.root, PROVIDER)["snapshot_written"])
            self.assertNotIn("signal_key", json.dumps(report))
            with WriterLock(self.root / ".secrets/p2/process.lock"):
                with self.assertRaisesRegex(RuntimeError, "P2_ALREADY_RUNNING"):
                    run(self.root, PROVIDER)

    def test_cli_quote_file_replay_and_safe_error(self):
        self.j.commit([message()])
        (self.root / "pyproject.toml").write_text("")
        market = self.root / "data/p2/market"
        market.mkdir(parents=True)
        (market / "quotes.jsonl").write_text("\n".join(json.dumps(replace(q, provenance="LIVE_CAPTURE").to_dict())
                                                       for q in two_target_quotes()))
        (market / "assumptions.json").write_text(json.dumps(assumptions(evidence="UNVERIFIED_SCENARIO").to_dict()))
        with patch("trading_app.services.p2_shadow_replay.load_retention_days", return_value=365):
            report = run(self.root, PROVIDER, "data/p2/market/quotes.jsonl", "data/p2/market/assumptions.json")
        self.assertEqual(report["completed_simulations"], 1)
        with patch("trading_app.services.p2_shadow_replay.run", side_effect=RuntimeError("private credential 123")):
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(main(["--provider", PROVIDER]), 2)
            self.assertNotIn("credential", output.getvalue())

    def test_synthetic_smoke_reopens_report(self):
        report = run_selftest(self.root)
        self.assertEqual(report["status"], "P2_SHADOW_SYNTHETIC_OK")
        self.assertEqual(json.loads((self.root / "data/p2/reports/shadow_selftest.json").read_text()), report)

    def test_stop_distance_reject_and_freeze_reject(self):
        result = self.build(policy=assumptions(stops_distance="15"))
        self.assertEqual(self.state(result)["reason"], "BROKER_STOP_OR_TARGET_GEOMETRY")
        result = self.build(policy=assumptions(freeze_distance="50"))
        self.assertIn("STOP_AMENDMENT_REJECTED_OLD_STOP_RETAINED", self.reasons(result))

    def test_entry_latency_does_not_reuse_predecision_quote(self):
        result = self.build(quotes=[quote(1, 3000, 3001), quote(2, 3000, 3001, received_at=at(3))],
                            policy=assumptions(latency_seconds="2.5"))
        self.assertFalse(self.state(result)["legs"])

    def test_actual_update_latency_is_applied(self):
        result = self.build([message(), message(2, 2.5, "CLOSE", 1)],
                            [quote(2, 3000, 3001), quote(3, 3004, 3005), quote(4, 3005, 3006)],
                            assumptions(latency_seconds="1"))
        self.assertEqual(self.state(result)["legs"][0]["exit_at"], at(4))

    def test_backfilled_update_censors_instead_of_backdating(self):
        result = self.build([message(), message(2, 1.5, "CLOSE", 1, capture_mode=CaptureMode.BACKFILL)])
        self.assertEqual(self.state(result)["reason"], "BACKFILLED_UPDATE")

    def test_policy_expiry_and_overnight_censor(self):
        result = self.build(policy=assumptions(valid_until=at(2)))
        self.assertEqual(self.state(result)["reason"], "ASSUMPTIONS_OUTSIDE_VALIDITY")
        result = self.build(quotes=[quote(1, 3000, 3001), quote(86400, 3020, 3021)],
                            policy=assumptions(valid_until=at(172800), max_quote_gap_seconds="90000"))
        self.assertEqual(self.state(result)["reason"], "OVERNIGHT_FINANCING_NOT_MODELED")

    def test_missing_or_invalid_inputs_and_synthetic_mixing(self):
        self.build()
        with self.assertRaisesRegex(ValueError, "ASSUMPTIONS_REQUIRED"):
            replay(self.j, self.lifecycle, two_target_quotes())
        with self.assertRaisesRegex(ValueError, "SYNTHETIC_REAL_MIX"):
            replay(self.j, self.lifecycle, two_target_quotes(), assumptions())
        self.j.commit([message(3)])
        with self.assertRaisesRegex(ValueError, "SOURCE_MISMATCH"):
            replay(self.j, self.lifecycle, [], assumptions())

    def test_atomic_snapshot_failure_preserves_previous_saved_replay(self):
        result = self.build()
        self.j.save_lifecycle(self.lifecycle | {"shadow_replay": result})
        with patch("trading_app.p2.storage.journal.os.replace", side_effect=OSError("disk")):
            with self.assertRaises(OSError):
                self.j.compact()
        recovered = Journal(self.path, {}, maintenance=True)
        self.assertEqual(recovered.lifecycle["shadow_replay"], result)

    def test_torn_replay_transaction_cannot_replace_committed_snapshot(self):
        result = self.build()
        self.j.save_lifecycle(self.lifecycle | {"shadow_replay": result})
        with self.path.open("ab") as stream:
            stream.write(b'{"version":1,"lifecycle":')
        recovered = Journal(self.path, {}, maintenance=True)
        self.assertEqual(recovered.lifecycle["shadow_replay"], result)


class InputTests(TestCase):
    def test_invalid_numeric_timestamp_volume_and_unknown_keys(self):
        for value in ("NaN", "Infinity", "-1", True):
            with self.assertRaises(ValueError):
                number(value)
        with self.assertRaises(ValueError):
            timestamp("2026-09-09T12:00:00")
        with self.assertRaises(ValueError):
            assumptions(lots_per_allocation="0.015")
        with self.assertRaises(TypeError):
            Assumptions(**(assumptions().to_dict() | {"orders_enabled": True}))

    def test_crossed_unsorted_duplicate_and_future_quotes(self):
        for make in (lambda: quote(1, 3002, 3001), lambda: quote(1, 3000, 3001, received_at=at(0)),
                     lambda: validate_quotes([quote(2, 3000, 3001), quote(1, 3000, 3001)]),
                     lambda: validate_quotes([quote(1, 3000, 3001)] * 2)):
            with self.assertRaises(ValueError):
                make()

    def test_strict_loader_schema(self):
        with TemporaryDirectory() as d:
            p = Path(d)
            (p / "policy.json").write_text(json.dumps(assumptions().to_dict()))
            (p / "quotes.jsonl").write_text(json.dumps(quote(1, 3000, 3001).to_dict()))
            quotes, policy = load_inputs(p / "quotes.jsonl", p / "policy.json")
            self.assertEqual(len(quotes), 1)
            self.assertEqual(policy, assumptions())
            (p / "quotes.jsonl").write_text('{"bid":"secret"}')
            with self.assertRaisesRegex(ValueError, "P2_REPLAY_INPUT_SCHEMA"):
                load_inputs(p / "quotes.jsonl", p / "policy.json")

    def test_timestamps_normalize_to_utc(self):
        self.assertEqual(timestamp("2026-09-09T18:00:00+06:00"), NOW)
