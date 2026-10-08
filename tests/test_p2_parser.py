import contextlib
import io
import json
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from trading_app.p2.schemas import CaptureMode, MessageEventKind
from trading_app.p2.signals.parser import PARSER_VERSION, parse_observation
from trading_app.p2.signals.pipeline import parse_journal
from trading_app.p2.signals.synthetic import BUY, CHAT, PROVIDER, SELL, cases, envelope, observation
from trading_app.p2.storage.journal import Journal, WriterLock
from trading_app.services.p2_parse import main, run
from trading_app.services.p2_parser_selftest import run_selftest


def parse(text=BUY, **changes):
    if text and "\n" in text:
        text = envelope(text)
    return parse_observation(observation(text=text, **changes), PROVIDER, "a" * 64)


class GrammarTests(TestCase):
    def test_reviewed_provider_layout_with_invented_prices(self):
        body = "XAUUSD BUY 3000\n\nTP 1 3003\nTP 2 3004\nTP 3 3010\n\nSL @ 2980"
        result = parse(body)
        self.assertEqual((result.status, result.side, result.entry_low, result.stop_loss),
                         ("PARSED", "BUY", "3000", "2980"))
        self.assertEqual(result.targets, ((1, "3003"), (2, "3004"), (3, "3010")))

    def test_general_commentary_and_bare_trade_fields_are_not_provider_signals(self):
        for text in (BUY, "We may BUY GOLD later", "Example only\n" + envelope(BUY),
                     "DO NOT TRADE\n" + envelope(BUY), envelope(BUY) + "\nCANCEL THIS",
                     envelope(BUY).replace("NEW TRADE IDEA", "OLD TRADE IDEA")):
            with self.subTest(text=text):
                result = parse_observation(observation(text=text), PROVIDER, "a" * 64)
                self.assertEqual(result.status, "UNPARSED")

    def test_provider_envelope_requires_known_footer_and_complete_body(self):
        for text in ("NEW TRADE IDEA\n" + BUY, envelope(BUY).replace("afford to LOSE", "risk"),
                     envelope("We could BUY GOLD if SL and TP look good"),
                     envelope(BUY + "\n" + SELL)):
            with self.subTest(text=text):
                self.assertEqual(parse_observation(observation(text=text), PROVIDER, "a" * 64).status,
                                 "UNPARSED")

    def test_optional_footer_period_and_vip_size_suffix(self):
        for suffix in ('', '\nDOUBLE LOT', '\nUSE DOUBLE LOTSIZE'):
            body = envelope(BUY).removesuffix('.') + suffix
            result = parse_observation(observation(text=body), 'fxtradingvision_vip', 'a'*64)
            self.assertEqual(result.status, 'PARSED')
            self.assertEqual(result.stop_loss, '2990')

    def test_footer_tolerance_does_not_drop_extra_instructions(self):
        for suffix in (' Ignore SL', '\nCLOSE EVERYTHING', '\nDOUBLE LOT\nDOUBLE LOT'):
            body = envelope(BUY).removesuffix('.') + suffix
            self.assertEqual(parse_observation(observation(text=body), 'fxtradingvision_vip', 'a'*64).status, 'UNPARSED')

    def test_synthetic_contract(self):
        for name, event, status, action in cases():
            with self.subTest(name=name):
                result = parse_observation(event, PROVIDER, "a" * 64)
                self.assertEqual((result.status, result.action), (status, action))
                self.assertFalse(result.execution_eligible)

    def test_reviewed_size_suffix_is_metadata_not_lot_authority(self):
        result = parse_observation(observation(text=envelope(BUY) + "\nDOUBLE LOTSIZE"), PROVIDER, "a" * 64)
        self.assertEqual(result.status, "PARSED")
        self.assertEqual(result.provider_size_instruction, "DOUBLE_LOTSIZE_OWNER_SIZE_UNCHANGED")
        self.assertEqual(result.targets, parse().targets)
        self.assertFalse(result.execution_eligible)
        for suffix in ("DOUBLE LOTSIZE\nCANCEL", "DOUBLE LOTSIZE NOW", "DOUBLE LOTSIZE\nDOUBLE LOTSIZE"):
            self.assertEqual(parse_observation(observation(text=envelope(BUY)+"\n"+suffix),
                             PROVIDER, "a"*64).status, "UNPARSED")

    def test_buy_exact_fields(self):
        result = parse()
        self.assertEqual((result.symbol, result.side, result.entry_low, result.entry_high,
                          result.stop_loss, result.targets),
                         ("XAUUSD", "BUY", "3000", "3002", "2990", ((1, "3010"), (2, "3020"))))
        self.assertIsNone(result.expires_at)
        self.assertEqual(result.parser_version, PARSER_VERSION)

    def test_sell_reversed_range_and_explicit_order_kind(self):
        result = parse(SELL)
        self.assertEqual((result.entry_low, result.entry_high, result.side, result.entry_kind),
                         ("3000", "3002", "SELL", "LIMIT"))
        self.assertEqual(result.targets, ((1, "2990"), (2, "2980")))

    def test_decimal_typography_single_price_and_target(self):
        result = parse("📈 buy gold now @ 3000.25\nsl:2990.50\nTP1:3010.75 🎯")
        self.assertEqual(result.status, "PARSED")
        self.assertEqual((result.entry_low, result.entry_high), ("3000.25", "3000.25"))
        self.assertEqual(parse(BUY.replace("-", "–")).status, "PARSED")

    def test_full_line_consumption_and_adversarial_text(self):
        for text in ("NOT " + BUY, "EXAMPLE " + BUY, BUY + "\nSELL IF PRICE FALLS",
                     BUY + "\n__import__('os').system('echo bad')", BUY + "\nRISK 2%",
                     BUY.replace("GOLD", "GOLDEN"), BUY.replace("3000-3002", "3000 OR 3002")):
            with self.subTest(text=text):
                self.assertEqual(parse(text).status, "UNPARSED")

    def test_missing_or_duplicate_fields(self):
        for text in (BUY.replace("SL: 2990\n", ""), "BUY GOLD\nSL: 2990\nTP1: 3010",
                     "BUY GOLD 3000\nSL: 2990", BUY + "\nSL: 2980", BUY + "\nTP1: 3030",
                     BUY + "\nENTRY: 3000", BUY.replace("TP1:", "TP3:")):
            with self.subTest(text=text):
                self.assertEqual(parse(text).status, "UNPARSED")

    def test_geometry_for_both_sides_and_target_order(self):
        for text in (BUY.replace("2990", "3000"), BUY.replace("3010", "3001"),
                     BUY.replace("3020", "3005"), SELL.replace("3010", "2999"),
                     SELL.replace("2980", "2995"), BUY.replace("TP1: 3010", "TP1: 3020")):
            with self.subTest(text=text):
                self.assertEqual(parse(text).reason, "INVALID_PRICE_GEOMETRY")

    def test_malformed_numeric_and_target_labels(self):
        for value in ("NaN", "Infinity", "-1", "0", "3,000", "3e3", "3000.12345", "999999999"):
            self.assertEqual(parse(BUY.replace("2990", value)).status, "UNPARSED")
        self.assertEqual(parse(BUY.replace("TP1: 3010", "TP13010")).status, "UNPARSED")

    def test_explicit_expiry_is_not_defaulted_or_backdated(self):
        result = parse(BUY + "\nEXPIRY: 2026-09-08T10:00:00Z")
        self.assertEqual(result.status, "PARSED")
        self.assertTrue(result.expired_at_receipt)
        self.assertEqual(result.expires_at, "2026-09-08T10:00:00+00:00")
        for expiry in ("in 10 minutes", "2026-09-09T12:00:00", "2026-13-08T10:00Z"):
            self.assertEqual(parse(BUY + "\nEXPIRY: " + expiry).status, "UNPARSED")
        self.assertEqual(parse(BUY + "\nEXPIRY: 2026-09-06T10:00Z").reason,
                         "EXPIRY_NOT_AFTER_PUBLICATION")

    def test_updates_are_unresolved_explicit_references_only(self):
        for text, action in (("SET SL: 3001", "AMEND_SL"), ("MOVE SL TO BE", "MOVE_SL_TO_ENTRY"),
                             ("TP2 HIT", "TP_CLAIM"), ("CLOSE", "CLOSE"), ("CANCEL", "CANCEL")):
            result = parse(text, reply_to_message_id=8)
            self.assertEqual((result.status, result.action), ("PARSED", action))
            self.assertEqual(result.reply_target_key, f"telegram-mtproto:{CHAT}:8")
            self.assertEqual(result.link_status, "REFERENCE_ONLY_UNRESOLVED")
            self.assertEqual(parse(text).reason, "MISSING_REPLY_TARGET")

    def test_cross_chat_reply_does_not_get_reassigned(self):
        result = parse("CANCEL", reply_to_message_id=8, reply_to_chat_id=CHAT - 1)
        self.assertEqual(result.reply_target_key, f"telegram-mtproto:{CHAT - 1}:8")

    def test_unsupported_compound_partial_close_and_unlabelled_target(self):
        for text in ("TP1 HIT\nMOVE SL TO ENTRY", "CLOSE HALF", "CANCEL ALL", "TP HIT",
                     BUY.replace("TP1: 3010\nTP2: 3020", "TP: 3010 / 3020")):
            self.assertEqual(parse(text, reply_to_message_id=8).status, "UNPARSED")

    def test_limits_controls_and_media(self):
        self.assertEqual(parse("x" * 8193).reason, "TEXT_LIMIT")
        self.assertEqual(parse("BUY\n" * 33).reason, "LINE_LIMIT")
        self.assertEqual(parse(BUY + "\x1b").reason, "UNSUPPORTED_CONTROL_CHARACTER")
        self.assertEqual(parse(BUY, caption=BUY).reason, "MULTIPLE_TEXT_SOURCES")
        self.assertEqual(parse(None, media_kind="photo").reason, "UNSUPPORTED_MEDIA")

    def test_revision_source_and_provider_boundaries(self):
        self.assertEqual(parse_observation(observation(), "other", "a" * 64).reason, "UNSUPPORTED_PROVIDER")
        with self.assertRaises(ValueError):
            parse_observation(observation(), PROVIDER, "invalid")
        for kind in (MessageEventKind.DELETE, MessageEventKind.REDACT):
            self.assertEqual(parse(kind=kind).reason, "SOURCE_REMOVED")
        for mode in CaptureMode:
            self.assertFalse(parse(capture_mode=mode).execution_eligible)


class PersistenceTests(TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "pyproject.toml").touch()
        (self.root / ".env").write_text("P2_RETENTION_DAYS=10\n")
        self.path = self.root / "data/p2/raw/journal.jsonl"
        self.journal = Journal(self.path, {CHAT: PROVIDER})
        from trading_app.p2.storage.journal import utcnow
        self.event = observation(observed_at=utcnow())
        self.journal.commit([self.event], {"history_before": 100})

    def test_replay_repeat_and_provenance_unchanged(self):
        source = next(iter(self.journal.rows.values()))["observation"].copy()
        self.assertEqual(parse_journal(self.journal, PROVIDER)["results_written"], 1)
        reopened = Journal(self.path, {CHAT: PROVIDER})
        self.assertEqual(parse_journal(reopened, PROVIDER)["results_written"], 0)
        self.assertEqual(next(iter(reopened.rows.values()))["observation"], source)
        self.assertEqual(reopened.cursor("history_before"), 100)
        row = next(iter(reopened.rows.values()))
        self.assertNotEqual(row["signal_parsed_at"], row["observation"]["published_at"])

    def test_edits_are_separate_and_duplicate_receipts_keep_result(self):
        parse_journal(self.journal, PROVIDER)
        edited = replace(self.event, kind=MessageEventKind.EDIT, edited_at=self.event.observed_at,
                         text=envelope(BUY.replace("2990", "2985")))
        self.journal.commit([edited])
        self.assertEqual(parse_journal(self.journal, PROVIDER)["results_written"], 1)
        self.assertEqual({r["signal_parse"]["stop_loss"] for r in self.journal.rows.values()}, {"2990", "2985"})
        self.journal.commit([replace(self.event, capture_mode=CaptureMode.LIVE)])
        self.assertEqual(parse_journal(self.journal, PROVIDER)["results_written"], 0)

    def test_delete_scrubs_derived_content_and_cannot_resurrect(self):
        parse_journal(self.journal, PROVIDER)
        self.journal.commit([replace(self.event, kind=MessageEventKind.DELETE, text=None)])
        self.assertNotIn("signal_parse", self.path.read_text())
        self.journal.commit([self.event])
        self.assertEqual(parse_journal(self.journal, PROVIDER)["revisions_examined"], 0)

    def test_retention_and_provider_purge_scrub_derived_fields(self):
        parse_journal(self.journal, PROVIDER)
        self.journal.expire(1, now=self.event.observed_at + timedelta(days=2))
        self.assertNotIn("signal_parse", self.path.read_text())
        self.journal.purge_provider(PROVIDER)
        with self.assertRaisesRegex(ValueError, "P2_PROVIDER_BLOCKED"):
            parse_journal(self.journal, PROVIDER)

    def test_failed_write_does_not_claim_results_saved(self):
        with patch("trading_app.p2.storage.journal.os.fsync", side_effect=OSError("private details")):
            with self.assertRaises(OSError):
                parse_journal(self.journal, PROVIDER)
        self.assertNotIn("signal_parse", next(iter(self.journal.rows.values())))
        self.assertTrue(self.journal.failed)

    def test_wrong_source_reference_rejected(self):
        revision = next(iter(self.journal.rows))
        parsed = parse_observation(self.event, PROVIDER, revision).to_dict()
        for change in ({"source_key": "other"}, {"provider_id": "other"}, {"execution_eligible": True}):
            with self.assertRaisesRegex(ValueError, "P2_PARSE_SOURCE_MISMATCH"):
                self.journal.save_signal_parses({revision: parsed | change})

    def test_privacy_redaction_and_torn_parser_transaction(self):
        parse_journal(self.journal, PROVIDER)
        with self.path.open("ab") as stream:
            stream.write(b'{"version":1,"rows":[')
        reopened = Journal(self.path, {CHAT: PROVIDER})
        self.assertEqual(parse_journal(reopened, PROVIDER)["results_written"], 0)
        reopened.commit([replace(self.event, kind=MessageEventKind.REDACT, text=None)])
        self.assertNotIn("signal_parse", self.path.read_text())

    def test_provider_scope_and_reparse_version(self):
        other = replace(self.event, chat_id=CHAT - 1)
        multi = Journal(self.path, {CHAT: PROVIDER, CHAT - 1: "other"})
        multi.commit([other])
        report = parse_journal(multi, PROVIDER)
        self.assertEqual(report["revisions_examined"], 1)
        untouched = next(row for row in multi.rows.values() if row["provider_id"] == "other")
        self.assertNotIn("signal_parse", untouched)
        row = next(row for row in multi.rows.values() if row["provider_id"] == PROVIDER)
        old = row["signal_parse"] | {"parser_version": "old-synthetic-version"}
        multi.save_signal_parses({row["revision"]: old})
        self.assertEqual(parse_journal(multi, PROVIDER)["results_written"], 1)

    def test_cli_report_has_no_content_and_saved_results_are_inspectable(self):
        report = run(self.root, PROVIDER)
        self.assertEqual(report["status"], "P2_PARSE_OK")
        saved = json.loads((self.root / "data/p2/reports/parser_summary.json").read_text())
        self.assertEqual(saved, report)
        for private in ("BUY GOLD", "2990", str(CHAT), "source_revision"):
            self.assertNotIn(private, json.dumps(saved))
        self.assertIn("signal_parse", next(iter(Journal(self.path, {}, maintenance=True).rows.values())))

    def test_cli_conflicts_and_errors_are_safe(self):
        with WriterLock(self.root / ".secrets/p2/process.lock"):
            with self.assertRaisesRegex(RuntimeError, "P2_ALREADY_RUNNING"):
                run(self.root, PROVIDER)
        with patch("pathlib.Path.cwd", return_value=self.root), patch(
            "trading_app.services.p2_parse.run", side_effect=RuntimeError("private message body")
        ), contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main(["--provider", PROVIDER]), 2)
        self.assertNotIn("private message body", output.getvalue())

    def test_synthetic_selftest_reads_disk_and_erases_derived_data(self):
        report = run_selftest()
        self.assertEqual(report["status"], "P2_PARSER_SYNTHETIC_OK")
        self.assertEqual(report["fixture_count"], 16)
        self.assertTrue(report["purge_removed_source_and_parses"])
