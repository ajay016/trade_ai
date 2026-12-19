"""Tests use synthetic candles and quotes only, never the owner's archives."""

import unittest
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from trading_app.decision_episodes import entry_coverage as audit
from trading_app.decision_episodes import entry_timing as timing
from trading_app.decision_episodes.chart_features import MINUTE, Bar
from trading_app.services import entry_coverage as cli
from trading_app.simulator.trade_groups import Rules

from tests.test_entry_timing import BOTH, F, T, TOUCH, market, window


def sample(changes, side="LONG", **kwargs):
    p = market(side)
    q = window(p, changes, **kwargs)
    row = timing.compare(p, q, Rules())
    return audit.diagnose(row, q, Rules())


class TieTests(unittest.TestCase):
    def test_tie_before_return_preserves_first_contact_and_reproduces_both(self):
        for side in timing.DIRECTIONS:
            for pair in ((42, 39), (39, 42)):
                data = sample([(0, pair[0]), (0, pair[1]), (80, 40), *BOTH[1:-1],
                               (F+120, 46), (F+400, 48), (F+500, 1200)], side)
                self.assertEqual(data["ties"], [dict(at=T, kind="INERT")])
                self.assertFalse(data["original"]["complete"])
                self.assertTrue(data["diagnostic"]["complete"])
                self.assertEqual(data["diagnostic"]["A"]["decision"], T+501)
                self.assertEqual(data["diagnostic"]["B"]["decision"], T+F+120)

    def test_pre_touch_extreme_cannot_be_discarded(self):
        row = sample([(0, 45), (0, 40), (100, 38), *BOTH[1:], (F+500, 46)])
        self.assertEqual(row["diagnostic"]["B"]["decision"], T+F+500)

    def test_tie_at_first_return_stays_unknown(self):
        for prices in ((20, 10), (10, 9), (10, -1)):
            data = sample([(0, x) for x in prices])
            self.assertEqual(data["ties"][0]["kind"], "MAY_TOUCH_OR_CANCEL")
            self.assertEqual(data["original"], data["diagnostic"])

    def test_tied_break_and_cancellation_not_resolved_by_first_price(self):
        for prices, expected in [((3, 41), "MAY_TRIGGER"), ((-1, 41), "MAY_CANCEL")]:
            data = sample(TOUCH+[(F, x) for x in prices])
            self.assertEqual(data["ties"][0]["kind"], expected)
            self.assertEqual(data["original"], data["diagnostic"])

    def test_high_from_tie_in_retest_and_later_no_break(self):
        data = sample(TOUCH+[(900, 50), (900, 45), (F+5, 50), (F+5, 49)])
        self.assertEqual(len(data["ties"]), 2)
        self.assertEqual(data["diagnostic"]["B"]["reason"], "NO_BREAK")
        self.assertEqual(data["original"]["A"], data["diagnostic"]["A"])

    def test_same_millisecond_identical_quotes_are_not_conflicts(self):
        result = sample([(0, 40), *BOTH])
        self.assertFalse(result["ties"])
        self.assertEqual(result["original"], result["diagnostic"])

    def test_no_inert_reference_or_fill_shortcut(self):
        data = sample([(0, 39), (0, 40), *BOTH[1:]])
        self.assertEqual(data["diagnostic"]["A"]["reason"], "NO_FRESH_REFERENCE")
        self.assertFalse(data["diagnostic"]["complete"])
        data = sample(TOUCH+[(800, 9)])
        self.assertEqual(data["diagnostic"]["A"]["status"], "NO_FILL")

    def test_inert_then_gap_and_bad_quotes(self):
        data = sample([(0, 39), (0, 40)], gap=(4000, 12000))
        self.assertEqual(data["diagnostic"]["B"]["reason"], "QUOTE_GAP")
        self.assertEqual(sample([(0, 50), (0, -11000)])["ties"][0]["kind"], "BAD_QUOTE")

    def test_frozen_pair_mismatch_rejected(self):
        parent = market()
        q = window(parent, BOTH)
        row = timing.compare(parent, q, Rules())
        row["touch_bid"] += 1
        with self.assertRaisesRegex(ValueError, "reproduce"):
            audit.diagnose(row, q, Rules())


class CoverageTests(unittest.TestCase):
    def test_overlap_chain_and_boundary_purge(self):
        split = audit.BOUNDARY
        items = [dict(start=split+a, end=split+b, id=i) for i, (a, b) in enumerate(
            [(-30, -22), (-28, -26), (-22, -20), (-15, -2), (-3, 0), (0, 5), (6, 8)])]
        reps, stats = audit.separated(items[::-1])
        self.assertEqual([r["id"] for r in reps], [0, 6])
        self.assertEqual(stats["crossing_groups_removed"], 1)
        self.assertEqual(stats["groups"], 3)

    def test_skips_only_do_not_pass_capacity(self):
        data = sample([], end=7*F)
        summary = audit.summary([data])["original"]
        self.assertEqual(summary["complete"], 1)
        self.assertFalse(summary["informative"])
        self.assertIn("TOO_FEW_PAIRS", summary["periods"]["early"]["failed"])
        self.assertIsNone(summary["periods"]["early"]["touched_coverage"])

    def test_coverage_and_direction_and_class_thresholds(self):
        rows = []
        for i in range(30):
            arm = dict(first="TARGET" if i % 2 else "ORIGINAL_SL")
            rows.append(dict(id=i, start=i*5, end=i*5+3, complete=True,
                             touched=True, filled=True, side="LONG" if i % 3 else "SHORT",
                             A=arm, B=arm))
        self.assertFalse(audit.capacity(rows)["periods"]["early"]["failed"])
        for r in rows[:7]:
            r.update(complete=False)
        self.assertIn("LOW_OR_UNKNOWN_COVERAGE",
                      audit.capacity(rows)["periods"]["early"]["failed"])

    def test_sensitivity_unknown_is_not_zero(self):
        data = audit.sensitivity([dict(A=dict(net_cents=70), B=dict(net_cents=0)),
                                  dict(A=dict(net_cents=None), B=dict(net_cents=0))])
        self.assertEqual(data["missing_total_to_tie_cents"], 70)
        self.assertEqual(data["missing"], 1)

    def test_minute_range_cannot_prove_fill(self):
        p = market()
        stamp = datetime.fromtimestamp(T/1000, UTC)
        def first(low, opening):
            return Bar(stamp, stamp+MINUTE, opening, 101, low, 100.2, .1, 4)
        for low, opening, answer in [(100.05, 100.12, "RANGE_RETURNS"),
                                     (99.99, 100.12, "RANGE_ALSO_CROSSES_INVALIDATION"),
                                     (99.9, 99.95, "OPEN_BEYOND_INVALIDATION"),
                                     (100.15, 100.16, "INCOMPLETE_MINUTES")]:
            rows, count = audit.inventory([dict(p, tick_covered=False, day="1970-01-01")],
                                          [first(low, opening)], {"chunks_detail": []})
            self.assertEqual(count, 1)
            self.assertEqual(rows[0]["minute_screen"], answer)
        prices = {T+i*60000: first(100.19, 100.2) for i in range(30)}
        prices[T+6*F] = first(100.03, 100.1)
        self.assertEqual(audit._minute_screen(p, prices)[0], "NO_RETURN_IN_BARS")

    def test_legacy_first_label_deduplicated_and_runner_not_used(self):
        row = timing.compare(market(), window(market(), BOTH+[(F+500, 600)]), Rules())
        group = row["A"]["result"]
        seed = dict(decision_ms=group["decision_ms"], shape_row=0, side="LONG", families=["S01"])
        shapes = dict(time_utc_s=np.array([seed["decision_ms"]/1000]),
                      common=np.zeros((1, len(audit.COMMON))))
        paths = [dict(profile=k, candidate=seed, result=group) for k in ["two", "three"]]
        one, = audit.legacy_rows(paths, shapes)
        self.assertEqual(one["end"], group["legs"][0]["exit_ms"])
        self.assertLess(one["end"], group["evidence_end_ms"])
        with self.assertRaises(ValueError):
            list(audit.legacy_rows(paths*2, shapes))
        with self.assertRaises(ValueError):
            list(audit.legacy_rows(paths[:1], shapes))

    def test_publish_inspect_tamper_and_refuse_overwrite(self):
        record = sample(BOTH+[(F+800, 2000)])
        evidence = dict(traces=[record], uncovered=[], legacy=[], sensitivity={},
                        blocks=1, covered=1, probe={})
        with TemporaryDirectory() as temp:
            target = Path(temp)/"test"
            report = cli.publish(target, evidence, cli.codes())
            self.assertEqual(report, cli.inspect(target))
            self.assertEqual(report["decision"], "PARK_INSUFFICIENT_EVIDENCE")
            with self.assertRaises(FileExistsError):
                cli.publish(target, evidence, cli.codes())
            (target/"evidence.json").write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "changed coverage"):
                cli.inspect(target)

    def test_short_inventory_respects_session_end_and_half_open_probe(self):
        p = dict(market("SHORT"), tick_covered=False, day="1970-01-01",
                 session_end_ms=T+60000)
        dt = datetime.fromtimestamp(T/1000, UTC)
        minute = Bar(dt, dt+MINUTE, 99.8, 99.95, 99, 99.9, .1, 5)
        probe = dict(chunks_detail=[dict(windows=[
            dict(start=audit.iso(T-5000), end=audit.iso(T), status="UNAVAILABLE"),
            dict(start=audit.iso(T), end=audit.iso(T+1), status="AVAILABLE"),
            dict(start=audit.iso(T+60000), end=audit.iso(T+70000), status="UNAVAILABLE"),
        ])])
        rows, _ = audit.inventory([p], [minute], probe)
        self.assertEqual(rows[0]["minute_screen"], "RANGE_RETURNS")
        self.assertEqual(rows[0]["overlapping_probe_windows"], ["AVAILABLE"])
        self.assertEqual(audit.inventory_summary(rows)["range_candidates"]["sides"], {"SHORT": 1})

    def test_representative_cannot_be_chosen_by_known_label(self):
        early = dict(start=0, end=10, id="0", state="MISSING")
        later = dict(start=2, end=6, id="1", state="TARGET")
        self.assertEqual(audit.separated([later, early])[0], [early])

    def test_trigger_and_gap_rules_unchanged_on_both_sides(self):
        for side in timing.DIRECTIONS:
            row = sample(TOUCH+[(F, 39), (F, 41)], side)
            self.assertEqual(row["ties"][-1]["kind"], "MAY_TRIGGER")
            self.assertFalse(row["diagnostic"]["complete"])
            row = sample([(0, 20), (0, 39), (5001, 10)], side, gap=(1, 5000))
            self.assertEqual(row["diagnostic"]["A"]["reason"], "QUOTE_GAP")
