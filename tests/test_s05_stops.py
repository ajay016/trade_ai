"""S05.2a tests use only fabricated bars, quotes and temporary local artifacts."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from trading_app.decision_episodes import s05_stops as study
from trading_app.decision_episodes.tick_outcomes import QuoteWindow
from trading_app.services import s05_stops as cli
from trading_app.simulator.trade_groups import Group, PLANS, Rules

T = 300*60_000


def setup(side="LONG"):
    return dict(start=300, h1=[60, 120, 150, 160], side=side, role="touch",
                zone=dict(low=98, high=102, anchors=[160]),
                signals=dict(immediate=dict(at=300, reason="ENTER")))


def compare(low=98, *, sweep=False, end=110, intermediate=97, advance=False):
    row = setup()
    row["zone"]["low"] = low
    if sweep:
        row["signals"]["sweep"] = dict(at=300, reason="ENTER", wick_extreme=94)
    bars = np.array([[100, 100, 94, 100]], float)
    seeds = list(study.native.candidates([row], (np.array([300]), bars)))
    times = [T-250, T-200, T-50, T+250, T+500, T+750, T+1000]
    price = [100, 94, 100, 100, intermediate, 106 if advance else 100, end]
    quotes = QuoteWindow(times, price, price, coverage_end=T+1100)
    return study.compare([row], seeds, [(0, quotes)], Rules(slip=0), [(0, T+1100)])


class StructuralStops(unittest.TestCase):
    def test_outward_rounding_and_buffer(self):
        self.assertEqual(study.level(4472.87166666667, "SHORT"), 447289)
        self.assertEqual(study.level(4472.87166666667, "LONG"), 447286)
        self.assertEqual(study.level(100, "LONG"), 9999)
        self.assertEqual(study.level(100, "SHORT"), 10001)
        for price in (float("nan"), float("inf"), .01, 0, -10):
            with self.assertRaises(ValueError):
                study.level(price, "LONG")

    def test_anchor_selection_both_directions(self):
        for side, zone, wick, area in [("LONG", 9799, 9599, 9899),
                                       ("SHORT", 10201, 10401, 10101)]:
            row = setup(side)
            def anchored(tag, **info):
                return study.anchor(row, tag, dict(at=305, reason="ENTER", **info))["stop"]
            self.assertEqual(study.anchor(row, "immediate", row["signals"]["immediate"])["stop"], zone)
            self.assertEqual(anchored("sweep", wick_extreme=96 if side == "LONG" else 104), wick)
            for tag in ("gap", "gap_context", "block"):
                self.assertEqual(anchored(tag, area=[99, 101], formed=300, origin=295), area)
            row["role"] = "break"
            self.assertEqual(anchored("retest", area=[98, 102], formed=300), zone)

    def test_no_future_or_same_candle_formation(self):
        row = setup()
        with self.assertRaises(ValueError):
            study.anchor(row, "gap", dict(at=305, formed=305, reason="ENTER", area=[99, 101]))
        row["h1"][-1] = 180
        with self.assertRaises(ValueError):
            study.anchor(row, "immediate", row["signals"]["immediate"])

    def test_simultaneous_touch_and_sweep(self):
        controls, pairs = compare(sweep=True)
        self.assertEqual(len(controls), 1)
        self.assertEqual(len(pairs), 2)
        summary = study.summarize(pairs)
        self.assertEqual(summary["sweep"]["structural"]["tp1"], 1)
        self.assertEqual(summary["touch_now"]["lost"], 1)
        self.assertEqual(summary["touch_now"]["structural"]["net_cents"], -3000)
        self.assertEqual(summary["touch_now"]["maximum_risk_cents"], 2010)
        with self.assertRaises(ValueError):
            study.summarize(pairs+pairs)

    def test_slippage_does_not_recenter_and_both_legs_share_stop(self):
        for side, stop in (("LONG", 9700), ("SHORT", 10700)):
            group = Group(T, side, PLANS["two"], reference_ms=T-1, initial_stop=stop)
            group.observe(T+250, 10010, 10030)
            self.assertEqual([l.original_sl for l in group.legs], [stop, stop])
            self.assertEqual(group.legs[0].entry, 10031 if side == "LONG" else 10009)

    def test_stop_breached_in_latency(self):
        group = Group(T, "SHORT", PLANS["two"], reference_ms=T-1, initial_stop=10010)
        group.observe(T+100, 9999, 10010)
        group.observe(T+250, 9999, 10000)
        self.assertEqual(group.result()["reason"], "INVALIDATED_BEFORE_FILL")
        self.assertEqual(group.result()["status"], "NO_FILL")

    def test_no_automatic_widening_or_missing_price(self):
        for bad in (0, True, 100.5):
            with self.assertRaises(ValueError):
                Group(T, "LONG", PLANS["two"], reference_ms=T-1, initial_stop=bad)
        for rules in [Rules(stops=10), Rules(freeze=10)]:
            group = Group(T, "LONG", PLANS["two"], rules, reference_ms=T-1, initial_stop=9990)
            group.observe(T+250, 10000, 10003)
            self.assertEqual(group.result()["reason"], "STRUCTURAL_DISTANCE_REJECTED")

    def test_reject_before_decision_not_a_zero_return(self):
        _, pairs = compare(low=101)
        summary = study.summarize(pairs)["touch_now"]
        self.assertEqual(summary["statuses"], {"INVALID_AT_DECISION": 1})
        self.assertIsNone(summary["fixed"]["net_cents"])
        self.assertEqual(summary["settled_pairs"], 0)

    def test_wider_stop_preserves_tp_and_be(self):
        _, pairs = compare(low=92, intermediate=94, advance=True, end=105)
        row = pairs[0]
        self.assertEqual(row["fixed"]["legs"][0]["reason"], "ORIGINAL_SL")
        # Protection requested, but no executable return to entry or TP2 in the source.
        self.assertEqual(row["structural"]["result"]["legs"][1]["protected_ms"], T+1000)
        self.assertEqual(study.summarize(pairs)["touch_now"]["settled_pairs"], 0)
        _, pairs = compare(low=92, intermediate=94, advance=True, end=110)
        stats = study.summarize(pairs)["touch_now"]
        self.assertEqual((stats["saved"], stats["wider"]), (1, 1))
        self.assertEqual(stats["structural"]["net_cents"], 7000)
        self.assertAlmostEqual(stats["structural"]["mean_r"], 7000/8010)

    def test_exact_stop_then_tp1_then_protected_exit(self):
        g = Group(T, "SHORT", PLANS["two"], Rules(slip=0), reference_ms=T-1, initial_stop=11000)
        for dt, price in [(250, 10000), (500, 10600), (750, 9500), (1000, 9500), (1250, 10000)]:
            g.observe(T+dt, price, price)
        self.assertEqual(g.legs[1].original_sl, 11000)
        self.assertEqual(g.legs[1].protected_ms, T+1000)
        self.assertEqual(g.legs[1].reason, "ENTRY_STOP")
        self.assertEqual(g.result()["group_net_cents"], 3000)

    def test_artifact_no_overwrite_and_integrity(self):
        _, pairs = compare()
        with TemporaryDirectory() as tmp:
            target = Path(tmp).resolve()/"study"
            saved = cli.publish(target, pairs, cli.codes())
            self.assertEqual(cli.inspect(target), saved)
            with self.assertRaises(FileExistsError):
                cli.publish(target, pairs, cli.codes())
            with (target/"pairs.jsonl").open("a", encoding="utf-8") as stream:
                stream.write("{}\n")
            with self.assertRaises(ValueError):
                cli.inspect(target)

    def test_detect_changed_entry_and_level(self):
        _, pairs = compare()
        pairs[0]["structural"]["result"]["legs"][0]["entry"] += 1
        with self.assertRaises(ValueError):
            study.summarize(pairs)
        _, pairs = compare()
        pairs[0]["seed"]["stop"] -= 1
        with self.assertRaises(ValueError):
            study.summarize(pairs)
