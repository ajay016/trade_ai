"""Closed-bar and matched-pair invariants. Synthetic charts only."""
import unittest
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np

from trading_app.decision_episodes import s05_trend as s, public_gold as gold
from trading_app.services import s05_trend as cli

D = s.DAY
T = s.minute(2011)+10*D+600


def candidate(t, role="trend", side="LONG", v=1.0):
    return dict(start=t, role=role, side=side, previous=1000., scale=v,
                zone=dict(anchors=[t-240]), h1=[t-360, t-240, t-340, t-220])


def opportunity(t, a=1, b=-1, day=1):
    def arm(at, value, role):
        path = dict(end=at+3, score=value, reason={1:"FAVORABLE", -1:"ADVERSE", None:"GAP"}[value],
                    minutes=3, favorable_v=.2, adverse_v=.1)
        return dict(candidate(at, role), path=path)
    return dict(signal=arm(t, a, "break"), control=arm(t-day*D, b, "trend") if day else None)


class Matches(unittest.TestCase):
    def test_isolated_archive(self):
        self.assertFalse(set(gold.MONTHS) & set(gold.EARLY_MONTHS))
        self.assertEqual(len(gold.EARLY_MONTHS), 72)
        self.assertNotEqual(gold.EARLY_RAW, gold.RAW)
        for m, early in [("2010-01", False), ("2016-01", True), ("2026-01", True)]:
            with self.assertRaises(ValueError):
                gold.key(m, "bid", early=early)
        self.assertIn("2010_01", gold.key("2010-01", "bid", early=True))

    def test_dst_mismatches_in_utc(self):
        def offsets(month, day, hour):
            return s.clocks(int(datetime(2011, month, day, hour, tzinfo=UTC).timestamp()//3600))[1:]
        self.assertEqual(offsets(3, 13, 6), (0, -5))
        self.assertEqual(offsets(3, 13, 7), (0, -4))
        self.assertEqual(offsets(3, 27, 1), (1, -4))
        self.assertEqual(offsets(10, 30, 1), (0, -4))
        self.assertEqual(offsets(11, 6, 6), (0, -5))
        t = s.minute(2011)+72*D+600
        self.assertFalse(s.compatible(candidate(t, "break"), candidate(t-2*D)))

    def test_newest_compatible_once_never_same_day_or_future(self):
        rows = [candidate(T-2*D), candidate(T-D+10), candidate(T),
                candidate(T+5, "break"), candidate(T+10, "break"),
                candidate(T+15, "break"), candidate(T+25)]
        bindings = list(s.bind(rows))
        self.assertEqual([p["control"] for p in bindings], [rows[1], rows[0], None])
        with self.assertRaises(ValueError):
            list(s.bind(rows[::-1]))

    def test_limits_and_matching_scale(self):
        a = candidate(T, "break")
        self.assertTrue(s.compatible(a, candidate(T-14*D, v=1.2)))
        for b in (candidate(T-15*D), candidate(T-D+60), candidate(T-D, side="SHORT"),
                  candidate(T-D, v=.799), candidate(T-D, "break")):
            self.assertFalse(s.compatible(a, b))
        self.assertTrue(s.compatible(a, dict(candidate(T-D, v=2), previous=2000)))

    def test_same_frozen_break_as_s052_and_no_later_retest_dependency(self):
        h, q, f = [np.arange(w, 841, w) for w in (60, 15, 5)]
        hp, qp, fp = [np.array([[105., 106, 104, 105]]*len(ts)) for ts in (h, q, f)]
        hp[2, 2], hp[4, 1], hp[7, 2], hp[9, 1] = 98, 110, 100, 113
        fp[(f == 730) | (f == 745)] = [112, 118, 111, 117]
        for sign in (1, -1):
            inputs = [(a, s.zones.orient(b, sign)) for a, b in ((h,hp), (q,qp), (f,fp))]
            expected = [c for c in s.zones.horizontal(*inputs) if c["role"] == "break"]
            with patch.object(s.zones, "decisions", side_effect=AssertionError):
                got = list(s.zones.horizontal(*inputs, trend_comparison=True))
            self.assertEqual([c["start"] for c in expected], [730])
            self.assertNotIn(745, [c["start"] for c in got])
            first = next(c for c in got if c["role"] == "break")
            for key in ("start", "scale", "side", "zone", "h1"):
                self.assertEqual(first[key], expected[0][key])
            cropped = [(a[a<=730], b[a<=730]) for a,b in inputs]
            self.assertEqual(first, list(s.zones.horizontal(*cropped, trend_comparison=True))[-1])


class Evidence(unittest.TestCase):
    def test_transitive_cross_arm_overlap_and_missing_first(self):
        a = opportunity(T, None)
        b = opportunity(T+3)
        c = opportunity(T+D+6)
        d = opportunity(T+2*D+20)
        self.assertEqual(s.representatives([a,b,c,d]), [a,d])
        self.assertEqual(s.describe([a,b,c,d], [a,d])["unknown"], 1)

    def test_does_not_enclose_the_whole_matching_gap(self):
        a, b = opportunity(T, day=5), opportunity(T+D, day=3)
        self.assertEqual(s.representatives([a,b]), [a,b])
        a["control"]["path"]["end"] = T
        self.assertFalse(s.usable(a))

    def test_movement_unknown_and_excursions_before_resolving_candle_only(self):
        px = np.array([[100.,100.5,99.8,100],[100,104,99.2,101]])
        times = np.array([T,T+1])
        p = s.path(candidate(T, "break", "SHORT"), times, px)
        self.assertEqual((p["score"],p["minutes"],p["adverse_v"]), (-1,2,.5))
        self.assertAlmostEqual(p["favorable_v"], .2)
        px[1, 2] = 98
        self.assertEqual(s.path(candidate(T),times,px)["reason"], "AMBIGUOUS")
        self.assertEqual(s.path(candidate(T),times+1,px)["reason"], "GAP")

    def test_missing_are_not_wins_or_skips(self):
        rows = [opportunity(T), opportunity(T+60,-1,1), opportunity(T+120,None,1),
                opportunity(T+180,1,None), opportunity(T+240,day=0)]
        d = s.describe(rows,rows)
        self.assertEqual((d["n"],d["unmatched"],d["unknown"],d["better"],d["worse"]), (2,1,2,1,1))
        self.assertEqual((d["match_rate"],d["coverage"]), (.8,.5))
        self.assertEqual(d["arms"]["control"]["worst_for_break"], 2)

    def test_verdict_and_pp(self):
        x = s.outcome([opportunity(T), opportunity(T+60,1,1)])
        self.assertEqual(x["lift_pp"], 50)
        ok = dict(n=30, match_rate=.8, coverage=.8, score=2, change=4, groups={"side":{"LONG":1,"SHORT":1}})
        self.assertEqual(s.verdict([ok], {"a":.1,"b":.4}), "INDEPENDENT_RESEARCH_ONLY")
        self.assertEqual(s.verdict([ok], {"a":.1,"b":0}), "PARK_IMPRECISE")
        self.assertEqual(s.verdict([ok,dict(ok,change=0)], None), "STOP_NO_STABLE_GAIN")
        self.assertEqual(s.verdict([dict(ok,n=29)], None), "PARK_INSUFFICIENT_COVERAGE")

    def test_week_resampling_keeps_the_pair_and_period(self):
        periods = {k: [opportunity(s.minute(a)+i*D) for i in range(2,720,7)]
                   for k,(a,b) in s.PERIODS.items()}
        self.assertEqual(s.bounds(periods), {"mean_score":1., "lift_pp":100.})
        self.assertIsNone(s.bounds({k:[] for k in periods}))

    def test_report_rejects_post_assignment_change(self):
        pair = opportunity(T)
        plan = {k:{a:b for a,b in c.items() if a != "path"} for k,c in pair.items()}
        pair["control"]["start"] -= 5
        with patch.object(cli, "verify_setups"):
            with self.assertRaisesRegex(ValueError, "assignment"):
                cli.report({"2010-11":[plan]}, {"2010-11":[pair]}, {})

    def test_reject_missing_month_or_already_published(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            with patch.object(gold,"months",return_value=[]):
                with self.assertRaisesRegex(ValueError, "month"):
                    list(cli.datasets(root, {}))
            (root/cli.OUTPUT).mkdir(parents=True)
            with self.assertRaises(FileExistsError):
                cli.run(root)
