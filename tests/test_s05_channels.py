"""Causality, direction symmetry, event ordering and reporting checks for P1 S05."""

import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np

from trading_app.decision_episodes import s05_channels as s
from trading_app.decision_episodes.chart_features import Bar, FrameAggregator
from trading_app.services import s05_channels as cli


def channel():
    return s.Channel(s.Line(-600, 99, 0, 100), s.Line(-600, 109, 0, 110))


def mirror(candles):
    return 210 - np.array(candles)[:, [0, 2, 1, 3]]


class ChartTests(unittest.TestCase):
    def test_utc_buckets_match_stream_with_gap(self):
        minutes = np.delete(np.arange(1, 242), 70)
        px = np.array([[i, i+2, i-.5, i+1] for i in minutes])
        for width in (5, 15, 60):
            clock, frames = s.frames(minutes, px, width)
            agg = FrameAggregator(width)
            expected = []
            for i, row in zip(minutes, px):
                dt = datetime.fromtimestamp(int(i)*60, UTC)
                bar = agg.push(Bar(dt, dt+timedelta(minutes=1), *row, 0, 1))
                if bar:
                    expected.append([int(bar.end.timestamp()/60), bar.open, bar.high,
                                     bar.low, bar.close])
            np.testing.assert_array_equal(np.column_stack((clock, frames)), expected)

    def test_duplicate_data_rejected(self):
        with self.assertRaises(ValueError):
            s.frames(np.array([0, 0]), np.zeros((2, 4)), 5)

    def test_confirmed_only_after_two_closed_right_hours(self):
        hours = np.arange(60, 301, 60)
        px = np.array([[5, h, 2, 5] for h in [7, 8, 9, 8, 7]])
        self.assertEqual(list(s.confirmed(hours[:-1], px[:-1])), [])
        self.assertEqual(list(s.confirmed(hours, px)), [(300, "upper", (180, 9))])
        hours[-1] += 60
        self.assertEqual(list(s.confirmed(hours, px)), [])

    def test_mixed_and_crossed_channels_rejected(self):
        self.assertIsNone(s.project(dict(lower=[(1, 9), (2, 10)], upper=[(1, 16), (2, 15)])))
        self.assertIsNone(s.project(dict(lower=[(1, 10), (2, 11)], upper=[(1, 9), (2, 12)])))

    def contacts(self, delay=0, both=False, breach=False):
        pivots = [(120, "lower", (0, 100)), (180, "upper", (60, 110)),
                  (300, "lower", (180, 101)), (360+delay, "upper", (240, 111))]
        clock = np.arange(180, 406, 15)
        quotes = np.tile([105., 106, 104, 105], (len(clock), 1))
        quotes[13:, 2] = 102
        if both:
            quotes[13:, 1] = 113
        if breach:
            quotes[13, 2:4] = 101
        return list(s.contacts(clock, quotes, pivots))

    def test_contact_after_pivot_available_at_open_and_only_once(self):
        rows = self.contacts()
        self.assertEqual(len(rows), 1)
        t, side, ch, v = rows[0]
        self.assertEqual((t, side, ch.trend, v), (375, "LONG", "RISING", 2))
        self.assertEqual(self.contacts(delay=15)[0][0], 390)

    def test_no_contact_after_breach_or_both_edges(self):
        self.assertFalse(self.contacts(both=True))
        self.assertFalse(self.contacts(breach=True))

    def test_frozen_after_later_pivot(self):
        pivots = [(120, "lower", (0, 100)), (180, "upper", (60, 110)),
                  (300, "lower", (180, 101)), (360, "upper", (240, 111)),
                  (420, "lower", (300, 90))]
        prices = np.tile([105., 106, 104, 105], (30, 1))
        prices[13, 2] = 102
        clocks = np.arange(180, 630, 15)
        first = list(s.contacts(clocks[:14], prices[:14], pivots[:-1]))
        self.assertEqual(first, list(s.contacts(clocks, prices, pivots)))

    def test_lower_then_upper_mirror(self):
        prices = [[100.5, 101.5, 100, 101], [101, 102, 100.8, 101.6]]
        times = np.array([5, 10])
        self.assertEqual(s.confirmation(0, "LONG", channel(), 2, times, np.array(prices)),
                         ("CONFIRMED", 10, 5))
        falling = s.Channel(s.Line(-600, 101, 0, 100), s.Line(-600, 111, 0, 110))
        self.assertEqual(falling.trend, "FALLING")
        self.assertEqual(s.confirmation(0, "SHORT", falling, 2, times, mirror(prices)),
                         ("CONFIRMED", 10, 5))

    def test_rejection_is_not_confirmation(self):
        t = np.arange(5, 21, 5)
        prices = np.tile([100.5, 101.5, 100, 101], (4, 1))
        self.assertEqual(s.confirmation(0, "LONG", channel(), 2, t, prices),
                         ("NO_BREAK", 20, 5))
        self.assertEqual(s.confirmation(0, "LONG", channel(), 2, t[1:], prices[1:]),
                         ("GAP", 5, None))
        prices[1] = [100, 102, 98, 99]
        self.assertEqual(s.confirmation(0, "LONG", channel(), 2, t, prices),
                         ("OUTSIDE", 10, 5))

    def test_only_three_bars_to_reject(self):
        t = np.arange(5, 31, 5)
        px = np.tile([104., 106, 103, 105], (6, 1))
        px[3] = [100.5, 101.5, 100, 101]
        self.assertEqual(s.confirmation(0, "LONG", channel(), 2, t, px),
                         ("NO_REJECTION", 15, None))


class MovementTests(unittest.TestCase):
    def test_both_touched_is_unknown(self):
        result = s.movement([1], [[100, 102, 98, 99]], 1, "SHORT", 1)
        self.assertEqual((result["reason"], result["score"]), ("AMBIGUOUS", None))

    def test_future_return_does_not_reverse_result(self):
        bars = [[100, 100, 98, 99], [99, 112, 99, 110]]
        for side, score in (("LONG", -1), ("SHORT", 1)):
            result = s.movement([1, 2], bars, 1, side, 2)
            self.assertEqual((result["score"], result["end"]), (score, 2))

    def test_open_before_intrabar_extremes(self):
        bars = [[100]*4, [102, 104, 95, 95]]
        self.assertEqual(s.movement([1, 2], bars, 1, "LONG", 2)["score"], 1)

    def test_missing_and_end_not_a_skip(self):
        bars = [[100]*4, [100, 110, 99, 105]]
        self.assertEqual(s.movement([1, 3], bars, 1, "LONG", 2)["reason"], "GAP")
        self.assertIsNone(s.movement([1], bars[:1], 1, "SHORT", 2)["score"])
        self.assertIsNone(s.movement([2], bars[1:], 1, "LONG", 2)["reference"])

    def test_no_one_hour_cutoff(self):
        rows = [[100]*4]*90 + [[100, 102, 100, 102]]
        self.assertEqual(s.movement(np.arange(91), rows, 0, "LONG", 2)["end"], 91)


def pair(t, a, b):
    return dict(start=t, end=t+10, side="LONG", trend="RISING", scale=2,
                state="CONFIRMED" if b else "NO_BREAK", decision_at=t+10,
                touch=dict(score=a, reason="a"), wait=dict(score=b, reason="b"))


class EvidenceTests(unittest.TestCase):
    def test_transitive_overlap_unknown_first_retained(self):
        rows = [pair(t, 1, 1) for t in (0, 10, 15, 26)]
        rows[0]["touch"]["score"] = None
        summary = s.summarize(rows)
        self.assertEqual((summary["overlap_removed"], summary["paired"]), (2, 1))

    def test_paired_score_includes_intentional_skips_only(self):
        rows = [pair(0, 1, 1), pair(40, -1, 0), pair(80, 1, None), pair(120, None, -1)]
        result = s.metrics(rows)
        self.assertEqual((result["confirmed"], result["paired"]), (1, 2))
        self.assertEqual(result["improvement"], 1)
        self.assertEqual(result["touch_rate"], 0.5)

    def test_interval_and_stopping_rules(self):
        rows = [pair(i*10080, -1, 1) for i in range(32)]
        rows[-1]["side"] = "SHORT"
        good = s.summarize(rows)
        self.assertEqual(good["interval"]["lower"], 2)
        self.assertEqual(s.verdict([good]*3, good), "INDEPENDENT_RESEARCH_ONLY")
        self.assertEqual(s.verdict([good, dict(good, improvement=0)], good),
                         "STOP_NO_STABLE_IMPROVEMENT")
        self.assertEqual(s.verdict([dict(good, coverage=0.79)], good), "INSUFFICIENT_EVIDENCE")
        self.assertEqual(s.verdict([dict(good, confirmed=29)], good), "INSUFFICIENT_EVIDENCE")

    def test_report_does_not_pool_ic(self):
        events = {k: [pair(cli.minute(left), 1, 1)] for k, (left, _) in cli.BOUNDS.items()}
        quality = dict.fromkeys(cli.gold.MONTHS)
        result = cli.report(events, dict.fromkeys(events), quality)
        self.assertEqual(result["external"]["raw"], 3)
        self.assertFalse(result["flags"]["pnl_calculated"])
        events[cli.CHECK][0]["start"] = cli.minute("2025-12-29")
        with self.assertRaisesRegex(ValueError, "outside period"):
            cli.report(events, dict.fromkeys(events), quality)

    def test_immutable_bundle_and_inspection(self):
        def fake(root, quality):
            quality.update(dict.fromkeys(cli.gold.MONTHS))
            for k, (left, _) in cli.BOUNDS.items():
                yield k, cli.minute(left)+np.arange(200), np.ones((200, 4))
        with TemporaryDirectory() as temp, patch.object(cli, "datasets", fake):
            root = Path(temp)
            result = cli.run(root)
            self.assertEqual(cli.inspect(root/cli.OUTPUT), result)
            with self.assertRaises(FileExistsError):
                cli.run(root)
            (root/cli.OUTPUT/"contacts.jsonl").write_bytes(b"altered")
            with self.assertRaisesRegex(ValueError, "hash"):
                cli.inspect(root/cli.OUTPUT)
