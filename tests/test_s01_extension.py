"""Synthetic P1 data only. No MT5, P2, private or reserved files."""

import unittest
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from trading_app.data_storage.tick_history import prepare_tick_dataset, summarize_ticks, write_tick_chunk
from trading_app.decision_episodes import s01_extension as ext
from trading_app.decision_episodes.chart_dataset import _write_json
from trading_app.decision_episodes.chart_features import Bar
from trading_app.decision_episodes.tick_outcomes import QuoteWindow, iso
from trading_app.schemas import CanonicalSymbol, HistoricalMarketTick
from trading_app.services import s01_extension as cli
from trading_app.simulator.trade_groups import Rules


def fixture():
    origins, setups, outcomes, bars = [], [], [], {}
    for start in (ext.START, ext.SPLIT):
        d = ext.day(start).isoformat()
        bars[d] = {}
        for i in range(80):
            at = start + (i+1)*300_000
            side = ("LONG", "SHORT")[i % 2]
            uid = f"{at}:{side}"
            row = dict(side=side, start=at, visits=2, id=uid, shape_row=len(setups),
                       trend="aligned" if i < 40 else "opposed", rejection=i < 48,
                       origin_ms=at-300_000)
            setups.append(row)
            origins.append(dict(start=row["origin_ms"], side=side))
            win = i < 40 and i % 4 != 0
            outcomes.append(dict(id=uid, end=at+500, status="SETTLED", net=3000 if win else -5000,
                                 first="TARGET" if win else "ORIGINAL_SL", reason=None))
            for n in range(1, 6):
                bars[d][at-n*ext.MINUTE] = (10000,)*4
    return dict(breakouts=origins, setups=setups, excluded={}), bars, outcomes


class CapacityTests(unittest.TestCase):
    def setUp(self):
        self.events, self.bars, self.outcomes = fixture()
        self.calendar = {k: len(v) for k, v in self.bars.items()}

    def test_calendar_and_nested_counts(self):
        result = cli.screen(self.events, self.bars)
        self.assertFalse(result["failed"])
        self.assertEqual(result["confirmation_minutes"], 800)
        for year in ("2024", "2025"):
            part = result["periods"][year]["repeated"]
            self.assertEqual(part["b_only"], 8)
            self.assertEqual(part["arms"]["B"]["skipped_vs_a"], 32)
            self.assertEqual(part["arms"]["D"]["sides"], {"LONG": 20, "SHORT": 20})
        self.assertNotIn("observations", result)

    def test_weekend_and_period_crossing_excluded(self):
        events = dict(breakouts=[], setups=[dict(start=t, origin_ms=t-300_000)
                                             for t in (ext.START+5*ext.DAY, ext.SPLIT,
                                                       ext.SPLIT+300_000)])
        result = ext.select(events)
        self.assertEqual(len(result["setups"]), 1)
        self.assertEqual(result["excluded"], {"setups_crossing": 1, "setups_weekend": 1})

    def test_exclusive_end(self):
        with self.assertRaisesRegex(ValueError, "outside"):
            ext.select(dict(breakouts=[dict(start=ext.END)], setups=[]))

    def test_no_favorable_side_selection(self):
        for r in self.events["setups"][:80]:
            r["side"] = "LONG"
        result = cli.screen(self.events, self.bars)
        self.assertIn("2024_all_D_missing_side", result["failed"])

    def test_repeated_gate_and_no_quote_access(self):
        for r in self.events["setups"][:11]:
            r["visits"] = 1
        result = cli.screen(self.events, self.bars)
        self.assertIn("2024_repeated_D_too_few", result["failed"])
        with patch.object(cli, "inspect", return_value=result), patch.object(cli, "inventory") as read:
            with self.assertRaisesRegex(ValueError, "count gate"):
                cli.run(Path.cwd(), "admit")
            read.assert_not_called()
        with self.assertRaisesRegex(ValueError, "failed capacity"):
            cli.replay(self.events, self.calendar, None, Rules())

    def test_insufficient_skips(self):
        for r in self.events["setups"]:
            r["rejection"] = True
        self.assertIn("2025_all_B_too_few_skips", cli.screen(self.events, self.bars)["failed"])

    def test_missing_confirmation_minute(self):
        self.bars["2024-01-01"].pop(ext.START)
        with self.assertRaisesRegex(ValueError, "confirmation minute"):
            cli.screen(self.events, self.bars)

    def test_duplicate_rejected(self):
        self.events["setups"].append(self.events["setups"][0])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            cli.screen(self.events, self.bars)

    def test_purge_transitive_overlap_not_previous_group(self):
        rows = [dict(id=str(a), start=ext.SPLIT+a, end=ext.SPLIT+b)
                for a, b in [(-80, -70), (-10, -4), (-4, 1), (1, 9), (9, 20), (21, 22)]]
        reps, stats = ext.representatives(list(reversed(rows)))
        self.assertEqual([r["id"] for r in reps], ["-80", "21"])
        self.assertEqual(stats["crossing_groups_removed"], 1)
        self.assertEqual(stats["overlap_removed"], 3)

    def test_exact_join_required(self):
        with self.assertRaisesRegex(ValueError, "reconcile"):
            ext.compare(self.events, self.calendar, self.outcomes[:-1])

    def test_pass_only_means_replication_and_pairing(self):
        result = ext.compare(self.events, self.calendar, self.outcomes)
        self.assertEqual(result["verdicts"]["D"], "REPLICATION_ONLY")
        self.assertEqual(result["verdicts"]["B"], "STOP_NON_IMPROVEMENT")
        pair = result["results"]["2025_repeated"]["d_vs_b"]
        self.assertEqual((pair["delta_cents"], pair["skipped"]), (40000, 8))

    def test_coverage_floor_and_missing_skips(self):
        for row in self.outcomes[:9] + self.outcomes[40:41]:
            row.update(status="UNRESOLVED", net=None, first=None, reason="QUOTE_GAP")
        report = ext.compare(self.events, self.calendar, self.outcomes)
        self.assertEqual(report["verdicts"]["D"], "INSUFFICIENT_EVIDENCE")
        self.assertIn("LOW_COVERAGE", report["checks"]["D"]["2024_all"]["support"])
        pair = report["results"]["2024_all"]["d_vs_b"]
        self.assertEqual((pair["skipped_unresolved"], pair["delta_cents"]), (1, 35000))

    def test_real_simulator_both_sides_and_partial_exit(self):
        blocks = []
        for start in (ext.START, ext.SPLIT):
            times, prices = [], []
            for i in range(80):
                at = start + (i+1)*300_000
                times.extend([at-1, at+250, at+500, at+750, at+1000])
                sign = 1 if i % 2 == 0 else -1
                prices.extend([100, 100, 100+sign*6, 100+sign*6, 100])
            blocks.append((start, QuoteWindow(times, prices, prices, coverage_end=start+ext.DAY)))
        result = cli.replay(self.events, self.calendar, blocks, Rules())
        self.assertEqual(len(result["observations"]), 160)
        # TP1: 499 ticks x 6. Runner gaps one tick through entry and slips another x 4.
        self.assertTrue(all(r["first"] == "TARGET" and r["net"] == 2986
                            for r in result["observations"]))
        self.assertIn("MISSING_FIRST_EVENT", result["checks"]["D"]["2024_all"]["support"])


class AlignmentTests(unittest.TestCase):
    def window(self, times, bids, asks=None):
        return QuoteWindow(times, bids, bids if asks is None else asks, coverage_end=ext.DAY)

    def test_first_high_low_last_on_bid(self):
        q = self.window([0, 5, 15, 30], [100, 98, 102, 101], [101, 99, 103, 102])
        self.assertTrue(ext.alignment({0: (10000, 10200, 9800, 10100)}, q, {0})["passed"])

    def test_exact_99_percent_but_required_mismatch_blocks(self):
        bars = {i*ext.MINUTE: (10000,)*4 for i in range(100)}
        q = self.window(list(bars), [101] + [100]*99)
        self.assertTrue(ext.alignment(bars, q, set())["passed"])
        self.assertFalse(ext.alignment(bars, q, {0})["passed"])

    def test_union_penalizes_missing_and_extra(self):
        q = self.window([0, ext.MINUTE], [100, 100])
        result = ext.alignment({0: (10000,)*4, 2*ext.MINUTE: (10000,)*4}, q, set())
        self.assertEqual((result["missing"], result["extra"], result["union"]), (1, 1, 3))
        self.assertFalse(result["passed"])

    def test_crossed_invalid_and_off_grid_prices(self):
        for price in [0, 99, 100.001, float("inf"), float("nan")]:
            with self.subTest(ask=price), self.assertRaises(ValueError):
                ext.alignment({0: (10000,)*4}, self.window([0], [100], [price]), set())

    def test_midnight_confirmation_uses_previous_minutes(self):
        req = ext.mandatory_minutes([dict(start=ext.START+ext.DAY)])
        self.assertEqual(list(req), ["2024-01-01"])
        self.assertEqual(len(req["2024-01-01"]), 5)

    def test_weekday_calendar_and_grid(self):
        def candle(d, price):
            t = datetime(2024, 1, d, tzinfo=UTC)
            return Bar(t, t+timedelta(minutes=1), price, price, price, price, 0, 1)
        bars = ext.index_bars([candle(1, 100), candle(6, 100)], ext.START, ext.END)
        self.assertEqual(bars, {"2024-01-01": {ext.START: (10000,)*4}})
        with self.assertRaisesRegex(ValueError, "off-grid"):
            ext.index_bars([candle(1, 100.001)], ext.START, ext.END)


class NativeExportTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.events, self.bars, _ = fixture()
        self.request = dict(source="mt5_compressed_tick_history", broker_name="ICMarkets",
                            account_type="demo", broker_pricing_type="STANDARD",
                            broker_server="ICMarkets-Demo", broker_symbol="XAUUSD",
                            dataset_id=cli.DATASET, tick_time_rule="BROKER_SEASONAL_OFFSET",
                            timestamp_audit_content_sha256=cli.CLOCK, compression="gzip",
                            chunk_unit="UTC_CALENDAR_DAY", orders_enabled=False,
                            requested_start=iso(ext.START), requested_end=iso(ext.END))

    def export(self, **changes):
        folder = prepare_tick_dataset(root=self.root/cli.TICKS, dataset_id=cli.DATASET,
                                      request={**self.request, **changes})
        for d, minutes in self.bars.items():
            start = datetime.fromisoformat(d).replace(tzinfo=UTC)
            end = start + timedelta(days=1)
            ticks = [HistoricalMarketTick(CanonicalSymbol.XAUUSD, "XAUUSD",
                                          datetime.fromtimestamp(t/1000, UTC), end,
                                          Decimal(100), Decimal("100.01"))
                     for t in sorted(minutes)]
            write_tick_chunk(dataset_root=folder, chunk_id=d, ticks=ticks,
                             quality=summarize_ticks(ticks), requested_start=start, requested_end=end)
        return folder

    def test_full_pipeline_native_chunks_and_missing_paths(self):
        self.export()
        with (patch.object(cli.ext, "opportunities", return_value=self.events),
              patch.object(cli, "shapes", return_value={}),
              patch.object(cli, "candles", return_value=(self.bars, Rules())),
              patch.object(cli, "progress")):
            cli.run(self.root, "screen")
            with self.assertRaises(FileNotFoundError):
                cli.run(self.root, "replay")
            receipt = cli.run(self.root, "admit")
            self.assertEqual(receipt["checks"]["2025-01-01"]["matched"], 400)
            result = cli.run(self.root, "replay")
        self.assertEqual(result["verdicts"]["D"], "INSUFFICIENT_EVIDENCE")
        self.assertEqual(result["results"]["2024_all"]["arms"]["A"]["fills"], 0)
        self.assertEqual(cli.inspect(self.root/cli.OUTPUT/"replay", "replay"), result)

    def test_missing_export_leaves_no_receipt(self):
        cli.publish(self.root/cli.OUTPUT/"screen", "screen",
                    cli.screen(self.events, self.bars), cli.codes())
        with self.assertRaisesRegex(FileNotFoundError, "no separate"):
            cli.run(self.root, "admit")
        self.assertFalse((self.root/cli.OUTPUT/"admit").exists())

    def test_incomplete_inventory_blocked_before_decoding(self):
        self.export()
        with patch.object(cli.tick_source, "tick_chunks") as read:
            with self.assertRaisesRegex(ValueError, "missing 1"):
                cli.inventory(self.root, {**self.bars, "2024-01-02": {}})
            read.assert_not_called()

    def test_different_valid_native_export_after_admission_blocks_replay(self):
        self.export()
        with (patch.object(cli.ext, "opportunities", return_value=self.events),
              patch.object(cli, "shapes", return_value={}),
              patch.object(cli, "candles", return_value=(self.bars, Rules())),
              patch.object(cli, "progress")):
            cli.run(self.root, "screen")
            cli.run(self.root, "admit")
        revised = dict(self.request, timestamp_audit="different-audit-path")
        _write_json(self.root/cli.TICKS/cli.DATASET/"request.json",
                    dict(revised, content_sha256=cli.content_hash(revised)))
        with patch.object(cli, "replay") as score:
            with self.assertRaisesRegex(ValueError, "changed after admission"):
                cli.run(self.root, "replay")
            score.assert_not_called()

    def test_changed_decision_stream_blocks_admission(self):
        self.export()
        with (patch.object(cli.ext, "opportunities", return_value=self.events),
              patch.object(cli, "shapes", return_value={}),
              patch.object(cli, "candles", return_value=(self.bars, Rules()))):
            cli.run(self.root, "screen")
            # Counts stay identical, but the prior chart key must still match.
            self.events["setups"][0]["shape_row"] += 1
            with self.assertRaisesRegex(ValueError, "no longer reproduces"):
                cli.run(self.root, "admit")

    def test_wrong_broker(self):
        self.export(broker_pricing_type="RAW")
        with self.assertRaisesRegex(ValueError, "identity"):
            cli.inventory(self.root, self.bars)

    def test_different_audit(self):
        self.export(timestamp_audit_content_sha256="0"*64)
        with self.assertRaisesRegex(ValueError, "audit"):
            cli.inventory(self.root, self.bars)

    def test_extra_or_reserved_period_blocked(self):
        self.export(requested_end=iso(ext.END + ext.DAY))
        with self.assertRaisesRegex(ValueError, "date range"):
            cli.inventory(self.root, self.bars)

    def test_duplicate_day_cannot_be_used_as_evidence(self):
        self.export(dataset_id=cli.audit.SMOKE)
        with self.assertRaisesRegex(ValueError, "wrong export"):
            cli.inventory(self.root, self.bars)

    def test_failed_alignment_prevents_admission(self):
        self.export()
        self.bars["2024-01-01"][ext.START] = (20000,)*4
        with (patch.object(cli.ext, "opportunities", return_value=self.events),
              patch.object(cli, "shapes", return_value={}),
              patch.object(cli, "candles", return_value=(self.bars, Rules()))):
            cli.run(self.root, "screen")
            with self.assertRaisesRegex(ValueError, "1 required"):
                cli.run(self.root, "admit")
        self.assertFalse((self.root/cli.OUTPUT/"admit").exists())

    def test_payload_tampering(self):
        folder = self.export()
        (folder/"chunks/2024-01-01/ticks.jsonl.gz").write_bytes(b"not valid")
        with self.assertRaisesRegex(ValueError, "payload"):
            cli.inventory(self.root, self.bars)

    def test_report_is_write_once_and_detects_tampering(self):
        folder = self.root/cli.OUTPUT/"screen"
        result = cli.screen(self.events, self.bars)
        cli.publish(folder, "screen", result, cli.codes())
        with self.assertRaises(FileExistsError):
            cli.publish(folder, "screen", result, cli.codes())
        _write_json(folder/"report.json", {})
        with self.assertRaisesRegex(ValueError, "changed"):
            cli.inspect(folder, "screen")

    def test_code_drift_and_path_escape_blocked(self):
        folder = self.root/cli.OUTPUT/"screen"
        with self.assertRaisesRegex(ValueError, "code changed"):
            cli.publish(folder, "screen", {}, {})
        self.assertFalse(folder.exists())
        with self.assertRaises(ValueError):
            cli.local(self.root, "../another-directory")
