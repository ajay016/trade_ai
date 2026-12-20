"""Synthetic timestamps only. No terminal, external downloads or live services."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np

from trading_app.decision_episodes import s05_structure as s, s05_comparison as comp
from trading_app.decision_episodes import s05_replay as replay
from trading_app.decision_episodes.tick_outcomes import QuoteWindow
from trading_app.services import s05_structure as service
from trading_app.simulator.trade_groups import Rules


def sample():
    bars = np.array([[103, 104, 101, 102]]*30, dtype=float)
    bars[3, 1] = 109
    bars[8, 1] = 105
    bars[11] = [103, 104, 101, 102]
    bars[12] = [101, 102, 97, 101.5]
    bars[13] = [101.5, 107, 101, 106]
    bars[14] = [105, 107, 103, 106]
    bars[15] = [105, 106, 102.5, 105.5]
    bars[16] = [101.5, 107, 101, 106]
    return bars


def decide(bars, short=False, role="touch", ends=None):
    zone = s.Zone(99, 100, [], {})
    if short:
        zone = s.Zone(-100, -99, [], {})
        bars = s.orient(bars, -1)
    if ends is None:
        ends = np.arange(len(bars))*5
    return s.decisions(60, "SHORT" if short else "LONG", role, zone, 2, ends, bars, 12)


class ClockTests(unittest.TestCase):
    def test_distinct_clocks(self):
        a, z = decide(sample())
        self.assertEqual((a["swing_at"], a["swing"], a["shift_at"]), (40, 105, 65))
        self.assertEqual(z["sweep"]["at"], 60)
        self.assertEqual(z["gap"]["area"], [102, 103])
        self.assertEqual(z["gap"]["formed"], 70)
        self.assertEqual(z["gap"]["at"], 75)
        self.assertEqual(z["gap_context"]["reason"], "ENTER")
        self.assertEqual(z["block"]["origin"], 55)
        self.assertEqual(z["block"]["at"], 70)
        self.assertTrue(all(k["reason"] == "ENTER" for k in z.values()))

    def test_reverse_short(self):
        a, z = decide(sample(), True)
        self.assertEqual(a["swing"], -105)
        self.assertEqual(z["block"]["area"], [-104, -101])
        self.assertEqual(z["gap"]["area"], [-103, -102])
        self.assertEqual((z["gap"]["at"], z["sweep"]["wick_extreme"]), (75, -97))

    def test_no_sweep_on_touch_or_failed_reclaim(self):
        b = sample()
        b[12, 2] = 99
        self.assertEqual(decide(b)[1]["sweep"]["reason"], "NO_SWEEP")
        b[12] = [101, 102, 97, 98]
        self.assertEqual(decide(b)[1]["gap"]["reason"], "INVALIDATED")
        self.assertEqual(decide(b)[1]["sweep"]["reason"], "INVALIDATED")

    def test_no_swing_from_rejection_extreme(self):
        b = sample()
        b[:12, 1] = 104
        self.assertEqual(decide(b)[1]["gap"]["reason"], "NO_SWING")

    def test_not_just_above_rejection_high(self):
        b = sample()
        b[8, 1] = 108
        self.assertEqual(decide(b)[1]["gap"]["reason"], "NO_SHIFT")

    def test_same_bar_cannot_retest_gap(self):
        b = sample()[:15]
        self.assertEqual(decide(b)[1]["gap"]["reason"], "GAP")

    def test_no_shift_gap_without_nonoverlap(self):
        b = sample()
        b[14, 2] = 102
        self.assertEqual(decide(b)[1]["gap"]["reason"], "NO_FVG")
        self.assertEqual(decide(b)[1]["block"]["reason"], "ENTER")

    def test_context_is_optional_and_must_be_unconsumed(self):
        b = sample()
        b[3, 1] = 106.5
        a, z = decide(b)
        self.assertEqual(a["approach"], "STAIR")
        self.assertEqual(z["gap"]["reason"], "ENTER")
        self.assertEqual(z["gap_context"]["reason"], "NO_CONTEXT")

    def test_sharp_approach(self):
        b = sample()
        b[3, 1] = 104
        b[0] = [110, 111, 103, 104]
        self.assertEqual(decide(b)[0]["approach"], "SHARP")

    def test_missing_m5_is_not_a_skip(self):
        b = sample()
        ends = np.arange(len(b))*5
        ends[13:] += 5
        z = decide(b, ends=ends)[1]
        self.assertEqual(z["gap"]["reason"], "GAP")
        self.assertEqual(z["sweep"]["reason"], "ENTER")

    def test_return_cancel_and_expiration(self):
        b = sample()
        b[15] = [105, 106, 100, 101]
        self.assertEqual(decide(b)[1]["gap"]["reason"], "INVALIDATED")
        b[15:21] = [106, 110, 104, 109]
        self.assertEqual(decide(b)[1]["gap"]["reason"], "NO_RETURN")

    def test_body_fraction_not_wick(self):
        self.assertTrue(s.decisive(98, 103, 100))
        self.assertFalse(s.decisive(97, 101, 100))
        self.assertFalse(s.decisive(101, 103, 100))

    def test_first_retest_only(self):
        b = sample()
        b[12] = [99, 104, 98, 103]
        b[13] = [101, 102, 99.5, 100.5]
        b[14] = [100, 103, 99, 102]
        self.assertEqual(decide(b, role="break")[1]["retest"]["reason"], "NO_REJECTION")
        b[13] = [100, 103, 99.5, 102]
        z = decide(b, role="break")[1]
        self.assertEqual(z["retest"]["at"], 65)
        self.assertEqual(z["retest"]["reason"], "ENTER")

    def test_decision_unchanged_by_later_candles(self):
        b = sample()
        self.assertEqual(decide(b), decide(b[:16]))

    def test_grade_uses_only_confirmed_history(self):
        hours = np.arange(12)*60
        b = np.array([[104, 106, 103, 104]]*12, dtype=float)
        b[2, 2], b[7, 2] = 99.5, 100
        b[10] = [100, 100, 95, 96]
        with self.assertRaises(ValueError):
            s.grade(hours, b, [2, 7], "lower", 2, 480)
        level = s.grade(hours, b, [2, 7], "lower", 2, 540)
        self.assertEqual(sum(level.checks.values()), 4)
        self.assertEqual([level.low, level.high], [99.5, 101])
        self.assertFalse(s.grade(hours, b, [2, 7], "lower", 2, 600).checks["clear"])

    def test_trend_and_earliest_eligible_clock(self):
        h = np.arange(1, 15)*60
        hp = np.array([[105, 106, 104, 105]]*14, dtype=float)
        hp[2, 2], hp[4, 1], hp[7, 2], hp[9, 1] = 98, 110, 100, 113
        q = np.arange(15, 841, 15)
        qp = np.array([[103, 104, 102, 103]]*len(q), dtype=float)
        ends = np.arange(5, 841, 5)
        b = np.array([[103, 104, 102, 103]]*len(ends), dtype=float)
        b[ends >= 720] = [103, 104, 99, 103]
        def scan(sign):
            return list(s.horizontal((h, s.orient(hp, sign)), (q, s.orient(qp, sign)),
                                     (ends, s.orient(b, sign))))
        for sign, side in [(1, "LONG"), (-1, "SHORT")]:
            self.assertEqual([(r["start"], r["side"]) for r in scan(sign)], [(725, side)])
        hp[9, 1] = 109
        self.assertEqual(scan(1), [])


class StudyTests(unittest.TestCase):
    def test_unknown_skip_and_first_overlap(self):
        rows = []
        for at, reason in [(10, "GAP"), (11, "ENTER"), (20, "NO_SHIFT"), (35, "ENTER")]:
            row = dict(start=at, side="LONG", scale=1, signals={
                "immediate": s.event("ENTER", at), "gap": s.event(reason, at)})
            rows.append(comp.score(row, np.arange(50), np.array([[100, 102, 100, 101]]*50)))
        part = comp.measure(rows, "gap")
        self.assertEqual((part["reps"], part["missing"], part["passes"]), (3, 1, 1))
        self.assertEqual((part["score"], part["control"]), (1, 2))

    def test_gates(self):
        p = dict(signals=30, sides={"LONG": 14, "SHORT": 16}, coverage=.85, score=5, change=2)
        total = dict(lower=dict(signal=.01, change=.01))
        self.assertEqual(comp.verdict([p]*3, total), "INDEPENDENT_RESEARCH_ONLY")
        self.assertEqual(comp.verdict([dict(p, signals=29)], total), "INSUFFICIENT_EVIDENCE")
        self.assertEqual(comp.verdict([p, dict(p, change=0)], total), "STOP_NO_STABLE_IMPROVEMENT")
        total["lower"]["signal"] = -.01
        self.assertEqual(comp.verdict([p]*3, total), "STOP_NO_STABLE_IMPROVEMENT")

    def test_weekly_pairing(self):
        sample = [dict(start=i*10080, score=1, control=1) for i in range(7)]
        result = comp.lower_bounds(sample)
        self.assertEqual(result, dict(weeks=7, signal=1.0, change=0.0))

    def test_immutable_inputs(self):
        with TemporaryDirectory() as d:
            root = Path(d).resolve()
            with patch.object(service, "charts", return_value=(
                    dict(events=[]), dict(candles={k: 1 for k in service.prior.BOUNDS},
                                          quality={k: {} for k in service.prior.gold.MONTHS}))):
                service.run(root, "charts")
                with self.assertRaises(FileExistsError):
                    service.run(root, "charts")
            folder = root/service.OUTPUT/"charts"
            self.assertEqual(service.inspect(folder, "charts")["mode"], "charts")
            with patch.object(service, "file_hash", return_value="changed"), self.assertRaises(ValueError):
                service.inspect(folder, "charts")


class NativeTests(unittest.TestCase):
    def seeds(self):
        row = dict(role="touch", side="LONG", signals={
            "immediate": s.event("ENTER", 5), "gap": s.event("ENTER", 5),
            "block": s.event("NO_RETURN", 10)})
        return list(replay.candidates([row], (np.array([5]), np.array([[100, 100, 100, 100]]))))

    def test_group_after_tp1(self):
        seeds = self.seeds()
        self.assertEqual(len(seeds), 1)
        self.assertEqual(seeds[0]["tags"], ["gap", "touch_now"])
        t = [299900, 300250, 300400, 300700, 300800]
        bid = np.array([100, 100, 105.5, 106, 100])
        q = QuoteWindow(t, bid, bid+.10, coverage_end=301000)
        rec = replay.replay(seeds, [(0, q)], Rules(), [(0, 301000)])
        self.assertEqual(rec[0]["status"], "SETTLED")
        self.assertEqual(rec[0]["result"]["legs"][1]["protected_ms"], 300700)
        self.assertEqual(replay.summarize(rec)["by_rule"]["gap"]["counts"]["tp1_first_yes"], 1)
        with TemporaryDirectory() as d:
            rows = [dict(side="LONG", role="touch", signals={
                "immediate": s.event("ENTER", 5), "gap": s.event("ENTER", 5)})]
            root = Path(d).resolve()
            with patch.object(service.native, "run", return_value=(rows, rec, {})):
                result = service.run(root, "native")
            self.assertEqual(result, service.inspect(root/service.OUTPUT/"native", "native"))
        with self.assertRaises(ValueError):
            replay.summarize(rec+rec)

    def test_unverified_quotes_are_not_fills(self):
        seeds = self.seeds()
        q = QuoteWindow([299900, 300250], [98, 98], [99, 99], coverage_end=301000)
        rec = replay.replay(seeds, [(0, q)], Rules(), [(0, 301000)])
        self.assertEqual(rec[0]["status"], "UNMATCHED")
        self.assertNotIn("result", rec[0])
        self.assertEqual(replay.replay(seeds, [], Rules(), [])[0]["status"], "NO_WINDOW")
