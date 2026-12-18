"""Synthetic chronology and scoring tests: no terminal, credentials or data files."""

import unittest
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from trading_app.decision_episodes.chart_features import Bar, MINUTE
from trading_app.decision_episodes.playbook import M5, Setup, detect, reference, structure_retest
from trading_app.services import playbook_screen as screen


T = datetime(2025, 1, 6, 12, 10, tzinfo=UTC)


def candle(end, values=(100, 101, 99, 100), volume=10, step=M5):
    return Bar(end-step, end, *values, 0.1, volume)


def reflected(bar):
    return replace(bar, open=200-bar.open, high=200-bar.low, low=200-bar.high, close=200-bar.close)


def inputs():
    bars = [candle(T - i*M5) for i in reversed(range(22))]
    levels = [candle(T - (2+3*i)*M5, (100, 101, 99, 100.5 if not i else 100),
                     step=3*M5) for i in reversed(range(20))]
    return bars, levels


def inside():
    bars, levels = inputs()
    bars[-3:] = [candle(T-2*M5, (99, 101, 99, 101)),
                 candle(T-M5, (100, 100.5, 99.5, 100), 5),
                 candle(T, (100, 102, 100, 101.5), 16)]
    return bars, levels


def pin():
    bars, levels = inputs()
    bars[-2:] = [candle(T-M5, (100, 101, 97, 100.5), 15),
                 candle(T, (100, 102, 99, 101.5))]
    return bars, levels


def structure():
    bars, _ = inputs()
    bars[10] = candle(bars[10].end, (100, 110, 99, 100))
    bars[-4:] = [candle(T-3*M5, (100, 101, 98, 100)),
                 candle(T-2*M5, (100, 105, 100, 104)),
                 candle(T-M5, (104, 106, 103, 105)),
                 candle(T, (105, 106, 102, 104))]
    return bars


class PatternTests(unittest.TestCase):
    def test_inside_break(self):
        bars, levels = inside()
        s, = detect(bars, levels, 0.01)
        self.assertEqual(s, Setup("SNIPER", 1, T, 101, 99.49, True))
        self.assertEqual(reference(s, T, 101.5).target, 107.53)
        bars[-1] = replace(bars[-1], close=101)
        self.assertFalse(detect(bars, levels, 0.01))

    def test_sweep_and_activity_separate(self):
        bars, levels = pin()
        s, = detect(bars, levels, 0.01)
        self.assertEqual(s, Setup("HUNT_PIN", 1, T, 101, 96.5, True))
        self.assertEqual(reference(s, T, 102).target, 113)
        bars[-2] = replace(bars[-2], tick_volume=14)
        self.assertFalse(detect(bars, levels, 0.01)[0].active)
        bars[-1] = replace(bars[-1], low=97)
        self.assertFalse(detect(bars, levels, 0.01))

    def test_mirror_and_late_entry(self):
        for fn in (inside, pin):
            bars, levels = fn()
            s, = detect(list(map(reflected, bars)), list(map(reflected, levels)), 0.01)
            self.assertEqual(s.sign, -1)
            self.assertLess(reference(s, T, 98).target, 98)
            self.assertIsNone(reference(s, T, 100))
            self.assertIsNone(reference(s, T + M5, 98))

    def test_no_future_context_or_holes(self):
        bars, levels = inside()
        with self.assertRaises(ValueError):
            detect(bars, [replace(x, start=x.start+3*M5, end=x.end+3*M5) for x in levels], .01)
        bars[4] = bars[3]
        self.assertFalse(detect(bars, levels, .01))

    def test_gap_retest_and_mirror(self):
        bars = structure()
        s = structure_retest(bars, .01)
        self.assertEqual(s, Setup("SWEEP_SHIFT_GAP", 1, T, 103, 100.99, False, 110))
        self.assertEqual(reference(s, T, 104).target, 110)
        self.assertIsNone(reference(s, T, 110))
        short = structure_retest(list(map(reflected, bars)), .01)
        self.assertEqual(short.structural_target, 90)
        self.assertEqual(short.stop, 99.01)

    def test_gap_already_consumed_or_target_reached(self):
        bars = structure()
        bars[-1] = replace(bars[-1], high=110)
        self.assertIsNone(structure_retest(bars, .01))
        bars = structure()
        bars = bars[1:] + [candle(T + M5, (104, 106, 102, 104))]
        self.assertIsNone(structure_retest(bars, .01))


class EvaluationTests(unittest.TestCase):
    def test_thresholds_are_not_fills_or_assumed_intrabar_paths(self):
        def point(opening, low, high):
            return screen.Point(candle(T+M5, (opening, high, low, 100)), 0, "quiet", 0, ())

        long = reference(Setup("HUNT_PIN", 1, T, 99, 99, False), T, 100)
        short = reference(Setup("HUNT_PIN", -1, T, 101, 101, False), T, 100)
        both = point(100, 98, 102)
        self.assertEqual(screen.first_touch(long, [both]), "ambiguous")
        self.assertEqual(screen.first_touch(long, [point(100, 100, 102), both]), "target")
        self.assertEqual(screen.first_touch(short, [point(100, 100, 102)]), "stop")
        self.assertEqual(screen.first_touch(short, [point(100, 99, 100)]), "neither")
        self.assertEqual(screen.first_touch(short, [point(98, 98, 102)]), "target")

    def test_gate_rejects_single_good_period_and_momentum_tie(self):
        r = dict(n=100, weeks=12, weekly_approx95=[0.1, 1.2], move=1, momentum_move=.2,
                 hit=.6, momentum_hit=.5, period={k: {"excess": 1} for k in range(4)})
        self.assertEqual(screen.decision(r), "REQUIRES_INDEPENDENT_REPLICATION")
        self.assertEqual(screen.decision(dict(r, momentum_hit=.6)), "STOP_VARIANT")
        self.assertEqual(screen.decision(dict(r, period={0: {"excess": 1}})), "STOP_VARIANT")

    def test_checkpoint_excludes_entry_candle_prices_except_open(self):
        start = T - timedelta(hours=7, minutes=10)
        folds = [{"VALIDATION": [T.isoformat(), (T+M5).isoformat()]}]
        minutes = [candle(start + (i+1)*MINUTE, step=MINUTE) for i in range(435)]
        with patch.object(screen, "detect", return_value=[Setup("SNIPER", 1, T, 99, 98, False)]) as detect_fn:
            p, = screen.checkpoints(minutes, folds, .01)
            minutes[-1] = replace(minutes[-1], high=150, close=145)
            q, = screen.checkpoints(minutes, folds, .01)
            self.assertEqual(p.plans, q.plans)
            self.assertEqual(detect_fn.call_args.args[0][-1].end, T)
            self.assertEqual(detect_fn.call_args.args[1][-1].end, T-2*M5)

    def test_paths_censor_missing_and_split_boundaries(self):
        pts = [screen.Point(candle(T+i*M5), 1, "wide", 1, ()) for i in range(4)]
        self.assertEqual(list(screen.paths(pts, 15)), [(0, 0), (1, 0)])
        self.assertFalse(list(screen.paths(pts[:1] + pts[2:], 15)))
        pts[1] = replace(pts[1], block=0)
        pts[0] = replace(pts[0], block=0)
        self.assertFalse(list(screen.paths(pts, 15)))

    def test_matching_and_nonoverlap(self):
        points = []
        for day in range(4):
            for i in range(4):
                t = T + timedelta(days=day) + i*M5
                bar = candle(t+M5, (100, 102, 99, 101 if day == 0 else 100))
                s = Setup("SNIPER", 1, t, 99, 98, True)
                plans = (reference(s, t, 100),) if day == 0 and i < 2 else ()
                points.append(screen.Point(bar, 0, "quiet", -1, plans))
        r = screen.evaluate(points, 15)
        for k in ("SNIPER", "SNIPER_ACTIVITY"):
            self.assertEqual(r[k]["n"], 1)
            self.assertEqual(r[k]["excess"], 1)
            self.assertEqual(r[k]["momentum_move"], -1)
            self.assertEqual(r[k]["excluded"], {"overlap": 1})
            self.assertEqual(screen.decision(r[k]), "INSUFFICIENT")
        self.assertEqual(screen.evaluate(points[:-4], 15)["SNIPER"]["n"], 0)

    def test_reject_other_protocol_before_payloads(self):
        with patch.object(screen, "load_protocol", return_value={"protocol_sha256": "different"}), \
                patch.object(screen, "source_chunks") as source:
            with self.assertRaises(ValueError):
                screen.screen(Path.cwd())
            source.assert_not_called()
