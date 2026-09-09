import contextlib
from decimal import Decimal
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest import TestCase
from unittest.mock import patch

from trading_app.p2.schemas import CaptureMode, MessageEventKind
from trading_app.p2.shadow.context import build_context, measure, summarize
from trading_app.p2.shadow.quote_capture import capture
from trading_app.p2.shadow.synthetic import NOW, at, message, quote
from trading_app.p2.signals.lifecycle import build_lifecycle
from trading_app.p2.signals.pipeline import parse_journal
from trading_app.p2.signals.synthetic import CHAT, PROVIDER
from trading_app.p2.storage.journal import Journal, WriterLock
from trading_app.services.p2_capture_selftest import FakeClock, FakeQuoteSource
from trading_app.services.p2_context import main, run
from trading_app.services.p2_context_selftest import run_selftest


class ContextTests(TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.path = self.root / "data/p2/raw/journal.jsonl"
        self.journal = Journal(self.path, {CHAT: PROVIDER})
        self.quotes = [quote(-4, 2999, 3001), quote(-3, 3003, 3005), quote(-2, 3001, 3003),
                       quote(-1, 3005, 3007), quote(0, 9000, 9002)]

    def build(self, messages=None, quotes=None, **kwargs):
        self.journal.commit(messages or [message()])
        parse_journal(self.journal, PROVIDER)
        self.lifecycle = build_lifecycle(self.journal, PROVIDER)
        return build_context(self.journal, self.lifecycle, self.quotes if quotes is None else quotes,
                             5, synthetic=True, **kwargs)

    def context(self, result):
        return next(iter(result["records"].values()))["context"]

    def test_measured_values_and_strict_publication_cutoff(self):
        context = self.context(self.build())
        self.assertEqual(context["quote_count"], 4)
        metrics = context["metrics"]
        self.assertEqual(Decimal(metrics["mid_change"]), 6)
        self.assertEqual(Decimal(metrics["mid_range"]), 6)
        self.assertEqual(Decimal(metrics["mid_return_bps"]), 20)
        self.assertEqual(Decimal(metrics["path_efficiency"]), Decimal("0.6"))
        self.assertEqual(metrics["direction"], "UP")
        self.assertEqual(metrics["confirmed_local_high_count"], 1)
        self.assertEqual(metrics["confirmed_local_low_count"], 1)
        self.assertEqual(context["trailing_unobserved_seconds"], 1)

    def test_extremum_requiring_post_cutoff_confirmation_is_absent(self):
        quotes = [quote(-2, 2999, 3001), quote(-1, 3009, 3011), quote(0, 2998, 3000)]
        metrics = self.context(self.build(quotes=quotes))["metrics"]
        self.assertEqual(metrics["confirmed_local_high_count"], 0)

    def test_future_prices_cannot_change_context(self):
        a = self.build()
        b = build_context(self.journal, self.lifecycle, self.quotes[:-1]+[quote(1, 1, 2)], 5, synthetic=True)
        self.assertEqual(a["records"], b["records"])

    def test_delayed_receipt_of_signal_does_not_move_cutoff(self):
        context = self.context(self.build([message(observed_at=NOW.replace(second=20))]))
        self.assertEqual(context["cutoff"], at(0))
        self.assertEqual(context["quote_count"], 4)

    def test_live_context_excludes_late_received_and_backfill_quotes(self):
        quotes = [quote(-4, 3000, 3001, received_at=at(1)),
                  quote(-3, 3001, 3002, received_at=at(2), provenance="HISTORICAL_BACKFILL")]
        self.assertEqual(self.context(self.build(quotes=quotes))["status"], "NO_MATCHING_PRE_SIGNAL_QUOTES")

    def test_historical_context_can_use_later_retrieved_history_but_is_labelled(self):
        quotes = [quote(-4, 3000, 3001, received_at=at(1), provenance="HISTORICAL_BACKFILL"),
                  quote(-3, 3001, 3002, received_at=at(2), provenance="HISTORICAL_BACKFILL")]
        result = self.build([message(capture_mode=CaptureMode.BACKFILL)], quotes)
        context = self.context(result)
        self.assertEqual(context["quote_count"], 2)
        self.assertEqual(context["late_received_quotes"], 2)
        self.assertEqual(context["basis"], "HISTORICAL_SOURCE_TIME_RECONSTRUCTION")
        self.assertFalse(next(iter(result["records"].values()))["initial_snapshot_unedited_live"])

    def test_no_data_is_unknown_not_loss_and_counts_remain_visible(self):
        report = summarize(self.build(quotes=[]))
        self.assertEqual(report["signals_examined"], 1)
        self.assertEqual(report["context_statuses"], {"NO_MATCHING_PRE_SIGNAL_QUOTES": 1})
        self.assertIsNone(report["win_rate"])
        self.assertIsNone(report["net_pnl"])
        self.assertFalse(report["context_used_as_filter"])

    def test_edited_snapshot_is_reconstruction_even_if_received_live(self):
        context = self.context(self.build([message(kind=MessageEventKind.EDIT, edited_at=NOW)]))
        self.assertEqual(context["basis"], "HISTORICAL_SOURCE_TIME_RECONSTRUCTION")

    def test_requested_window_excludes_older_quotes(self):
        context = measure(self.quotes, NOW, 2, synthetic=True)
        self.assertEqual(context["quote_count"], 2)
        self.assertEqual(context["first_event_at"], at(-2))

    def test_service_rejects_bad_capture_before_source_projection(self):
        (self.root/"pyproject.toml").write_text("")
        with patch("trading_app.services.p2_context.selected_run", return_value=self.root), \
                patch("trading_app.services.p2_context.materialize", return_value={"quotes_exported": False}):
            with self.assertRaisesRegex(ValueError, "CAPTURE_NOT_READY"):
                run(self.root, PROVIDER, "latest", 5)
        self.assertIsNone(Journal(self.path, {}, maintenance=True).lifecycle)

    def test_single_quote_insufficient_and_flat_prices_defined(self):
        self.assertEqual(self.context(self.build(quotes=self.quotes[:1]))["status"], "INSUFFICIENT_PRE_SIGNAL_QUOTES")
        context = measure([quote(-2, 3000, 3002), quote(-1, 3000, 3002)], NOW, 5, synthetic=True)
        self.assertEqual(context["metrics"]["direction"], "FLAT")
        self.assertEqual(Decimal(context["metrics"]["sampled_return_population_std_bps"]), 0)

    def test_claims_separate_from_context_and_outcomes(self):
        report = self.build([message(), message(2, 1, "TP1 HIT", 1), message(3, 2, "TP2 HIT", 1)])
        record = next(iter(report["records"].values()))
        self.assertEqual(record["provider_claimed_targets"], [1, 2])
        self.assertEqual(record["price_outcome"], "NOT_EVALUATED")
        self.assertEqual(record["context"]["quote_count"], 4)
        self.assertEqual(summarize(report)["signals_with_tp2_claim"], 1)

    def test_source_fingerprint_invalidated_and_synthetic_mix_rejected(self):
        self.build()
        with self.assertRaisesRegex(ValueError, "SYNTHETIC_REAL_MIX"):
            build_context(self.journal, self.lifecycle, self.quotes, 5)
        self.journal.commit([message(2, 1, "hello")])
        with self.assertRaisesRegex(ValueError, "SOURCE_MISMATCH"):
            build_context(self.journal, self.lifecycle, [], 5)

    def test_invalid_bounds_and_unordered_quotes_fail(self):
        self.build()
        for n in [0, 86401, True, 1.5]:
            with self.assertRaisesRegex(ValueError, "LOOKBACK_INVALID"):
                build_context(self.journal, self.lifecycle, [], n)
        with self.assertRaisesRegex(ValueError, "QUOTE_ORDER"):
            build_context(self.journal, self.lifecycle, self.quotes[::-1], 5, synthetic=True)

    def test_privacy_removal_scrubs_saved_context(self):
        result = self.build()
        self.journal.save_lifecycle(self.lifecycle | {"market_context": result})
        self.journal.redact(list(result["records"]))
        saved = Journal(self.path, {}, maintenance=True)
        self.assertIsNone(saved.lifecycle)
        self.assertNotIn('"market_context"', self.path.read_text())

    def test_unparsed_rows_visible_without_becoming_signals(self):
        result = self.build([message(), message(2, 1, "BUY GOLD nonsense")])
        self.assertEqual(sum(result["parser_statuses"].values()), 2)
        self.assertEqual(len(result["records"]), 1)

    def test_saved_selftest(self):
        result = run_selftest(self.root)
        self.assertEqual(result["status"], "P2_CONTEXT_SYNTHETIC_OK")
        self.assertTrue(result["privacy_invalidation_verified"])
        self.assertEqual(json.loads((self.root/"data/p2/reports/context_selftest.json").read_text()), result)

    def test_cli_rebuild_repeat_and_preserve_replay(self):
        (self.root/"pyproject.toml").write_text("")
        clock = FakeClock()
        source = FakeQuoteSource(clock)
        source.synthetic = False  # Exercise real CLI provenance with a wholly fake local source.
        captured = capture(source, self.root/"data/p2/market", seconds=4, interval=1, stop=Event(),
                           clock=clock.now, monotonic=lambda:clock.seconds, sleep=clock.sleep)
        self.build([message(seconds=4)])
        self.journal.save_lifecycle(self.lifecycle | {"shadow_replay": {"test_marker": True}})
        with patch("trading_app.services.p2_context.load_retention_days", return_value=10), \
                patch("trading_app.p2.storage.journal.utcnow", return_value=NOW):
            report = run(self.root, PROVIDER, captured["run_id"], 5)
            repeat = run(self.root, PROVIDER, captured["run_id"], 5)
        self.assertTrue(report["saved_context_verified"])
        self.assertFalse(repeat["snapshot_written"])
        self.assertEqual(report["context_statuses"], {"DESCRIPTIVE_CONTEXT_AVAILABLE": 1})
        saved = Journal(self.path, {}, maintenance=True)
        self.assertEqual(saved.lifecycle["shadow_replay"], {"test_marker": True})
        with WriterLock(self.root/".secrets/p2/quotes.lock"):
            with self.assertRaisesRegex(RuntimeError, "P2_ALREADY_RUNNING"):
                run(self.root, PROVIDER, "latest", 5)

    def test_cli_suppresses_private_exception(self):
        stream = io.StringIO()
        with patch("trading_app.services.p2_context.run", side_effect=RuntimeError("SECRET")), \
                contextlib.redirect_stdout(stream):
            self.assertEqual(main(["--provider", PROVIDER, "--lookback-seconds", "60"]), 2)
        self.assertNotIn("SECRET", stream.getvalue())
