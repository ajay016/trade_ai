"""Offline group accounting, execution sequence, labels and publication."""

import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np

from trading_app.decision_episodes import trade_group_labels as lab
from trading_app.decision_episodes.tick_outcomes import QuoteWindow
from trading_app.services import trade_group_labels as cli
from trading_app.simulator.trade_groups import PLANS, Group, Plan, Rules

BASE = 330000
D = 10000
SEED = dict(decision_ms=D, side="SHORT", checkpoint_id="fake", shape_row=1, families=["S04"])
FREE = Rules(slip=0)


def group(side="SHORT", profile="three", rules=FREE):
    obj = Group(D, side, PLANS[profile], rules, reference_ms=D-10)
    obj.observe(D+250, BASE, BASE)
    return obj


def move(obj, ms, ticks):
    price = BASE + obj.sign * ticks
    obj.observe(D+ms, price, price)


def block(start, end, quotes):
    t, bid, ask = zip(*quotes, strict=True)
    return start, QuoteWindow(t, bid, ask, coverage_end=end)


def outcomes(obj):
    return lab.label(SEED, "three", obj.result())["answers"]


class GroupTests(unittest.TestCase):
    def test_sell_partial_reversal_not_later_endpoint(self):
        obj = group()
        move(obj, 400, 500)
        self.assertEqual(obj.request_ms, D+400)
        self.assertEqual(obj.legs[0].net_cents, 3000)
        self.assertIsNone(obj.legs[1].protected_ms)
        move(obj, 650, 400)
        self.assertEqual([l.protected_ms for l in obj.legs], [None, D+650, D+650])
        move(obj, 900, 0)
        saved = obj.result()
        move(obj, 3600000, -400)
        self.assertEqual(obj.result(), saved)
        self.assertEqual(saved["group_net_cents"], 3000)
        self.assertEqual([l.reason for l in obj.legs], ["TARGET", "ENTRY_STOP", "ENTRY_STOP"])
        self.assertTrue(outcomes(obj)["tp1_first"]["value"])
        self.assertFalse(outcomes(obj)["tp2_given_tp1"]["value"])
        self.assertIsNone(outcomes(obj)["tp3_given_tp2"]["value"])

    def test_tp2_then_entry_and_both_sides(self):
        for side in ("LONG", "SHORT"):
            obj = group(side)
            move(obj, 500, 500)
            move(obj, 750, 1000)
            move(obj, 1300, 0)
            self.assertEqual(obj.result()["group_net_cents"], 5000)
            self.assertEqual(obj.legs[2].protected_ms, D+750)
            self.assertIsNone(obj.legs[1].protected_ms)
            self.assertFalse(outcomes(obj)["tp3_given_tp2"]["value"])

    def test_all_targets_crossed_on_one_quote_no_overshoot_gain(self):
        for side in ("LONG", "SHORT"):
            for name, cents in (("three", 8000), ("two", 7000)):
                obj = group(side, name)
                move(obj, 300, 1700)
                self.assertEqual(obj.result()["group_net_cents"], cents)
                self.assertIsNone(obj.request_ms)
                self.assertTrue(all(l.reason == "TARGET" for l in obj.legs))

    def test_stop_before_target_negative_only_for_first_label(self):
        obj = group()
        move(obj, 300, -600)
        self.assertEqual(obj.result()["group_net_cents"], -6000)
        self.assertIsNone(obj.request_ms)
        self.assertFalse(outcomes(obj)["tp1_first"]["value"])
        self.assertIsNone(outcomes(obj)["tp2_given_tp1"]["value"])
        self.assertFalse(outcomes(obj)["profitable"]["value"])

    def test_no_exit_at_one_hour(self):
        obj = group()
        for t in range(1000, 7201000, 1000):
            move(obj, t, 4)
        with self.assertRaisesRegex(ValueError, "still open"):
            obj.result()
        move(obj, 7201500, 1500)
        self.assertEqual(obj.result()["evidence_end_ms"], D+7201500)
        self.assertEqual(obj.result()["group_net_cents"], 8000)

    def test_adverse_stop_during_ack_latency(self):
        obj = group()
        move(obj, 400, 500)
        move(obj, 649, -900)
        self.assertEqual(obj.result()["group_net_cents"], -600)
        self.assertEqual(obj.legs[1].reason, "ORIGINAL_SL")
        self.assertIsNone(obj.legs[2].protected_ms)
        self.assertTrue(outcomes(obj)["tp1_first"]["value"])
        self.assertFalse(outcomes(obj)["profitable"]["value"])

    def test_fresh_crossed_entry_is_market_close_not_phantom_flat(self):
        obj = group()
        move(obj, 400, 500)
        move(obj, 650, -100)
        self.assertEqual(obj.legs[1].reason, "CROSSED_ENTRY")
        self.assertEqual(obj.result()["group_net_cents"], 2600)

    def test_trigger_requires_executable_side_and_adverse_slip(self):
        obj = group(rules=Rules(commission_cents_per_lot_side=350))
        self.assertEqual(obj.legs[0].entry, BASE-1)
        obj.observe(D+300, BASE-550, BASE-500)
        self.assertIsNone(obj.request_ms)
        obj.observe(D+400, BASE-550, BASE-501)
        self.assertEqual(obj.legs[0].fill, BASE-500)
        self.assertEqual(obj.legs[0].net_cents, 499*6-42)
        obj.observe(D+650, BASE-510, BASE-490)
        obj.observe(D+750, BASE-20, BASE-1)
        self.assertEqual(obj.legs[1].net_cents, -2-14)
        self.assertEqual(obj.result()["group_net_cents"], 2920)

    def test_long_opens_ask_exits_bid_and_gaps_through_entry(self):
        obj = Group(D, "LONG", PLANS["two"], FREE, reference_ms=D-1)
        obj.observe(D+249, BASE-100, BASE-90)
        obj.observe(D+250, BASE-10, BASE)
        self.assertEqual(obj.legs[0].entry, BASE)
        obj.observe(D+300, BASE+495, BASE+510)
        self.assertIsNone(obj.request_ms)
        obj.observe(D+400, BASE+500, BASE+510)
        obj.observe(D+650, BASE+490, BASE+500)
        obj.observe(D+700, BASE-30, BASE-20)
        self.assertEqual(obj.legs[1].fill, BASE-30)
        self.assertEqual(obj.result()["group_net_cents"], 2880)

    def test_freeze_deferral_and_per_runner_recheck(self):
        obj = group(rules=replace(FREE, freeze=30))
        move(obj, 400, 500)
        move(obj, 650, 985)
        self.assertEqual(obj.legs[1].deferrals, 1)
        self.assertIsNone(obj.legs[1].protected_ms)
        self.assertEqual(obj.legs[2].protected_ms, D+650)
        move(obj, 1000, 600)
        self.assertIsNone(obj.legs[1].protected_ms)
        move(obj, 1650, 500)
        self.assertEqual(obj.legs[1].protected_ms, D+1650)
        self.assertEqual(obj.legs[2].protected_ms, D+650)

    def test_unsuccessful_modification_never_marks_break_even(self):
        obj = group(rules=replace(FREE, stops=20))
        move(obj, 400, 500)
        for ms in range(650, 11000, 1000):
            move(obj, ms, 10)
        move(obj, 11100, 300)
        move(obj, 11200, -500)
        self.assertEqual(obj.legs[1].reason, "ORIGINAL_SL")
        self.assertIsNone(obj.legs[1].protected_ms)

    def test_rejected_entry_is_not_a_losing_trade(self):
        for rules in (replace(FREE, step=3), replace(FREE, minimum=3),
                      replace(FREE, maximum=5), replace(FREE, stops=500)):
            obj = group(rules=rules)
            self.assertEqual(obj.result()["status"], "NO_FILL")
            self.assertIsNone(obj.result()["group_net_cents"])
            self.assertFalse(obj.legs)
            self.assertIsNone(outcomes(obj)["tp1_first"]["value"])

    def test_configurable_split_and_targets(self):
        for distance in (400, 600):
            obj = Group(D, "LONG", Plan((7, 3), (distance, 1200)), FREE, reference_ms=D-1)
            move(obj, 250, 0)
            move(obj, 300, distance)
            move(obj, 600, distance-10)
            move(obj, 650, 0)
            self.assertEqual(obj.result()["group_net_cents"], 7*distance)
        for bad in ((500,), (500, 400), (500, 500), (0, 500)):
            with self.assertRaises(ValueError):
                Plan(targets=bad)
        with self.assertRaises(ValueError):
            Rules(slip=-1)

    def test_unavailable_timings_or_gap(self):
        for ref in (None, D, D-5001):
            g = Group(D, "LONG", PLANS["two"], FREE, reference_ms=ref)
            self.assertEqual(g.result()["reason"], "NO_FRESH_REFERENCE")
        obj = group()
        move(obj, 5250, 1)
        move(obj, 10251, 1700)
        self.assertEqual(obj.result()["status"], "UNRESOLVED")
        self.assertIsNone(outcomes(obj)["tp1_first"]["value"])

    def test_sequence_clock_monotonicity(self):
        with self.assertRaisesRegex(ValueError, "ordered"):
            move(group(), 200, 500)


class LabelsTests(unittest.TestCase):
    def test_matching_families_are_one_event_and_no_hourly_spacing(self):
        tags = np.zeros((3, 2, 4), int)
        tags[0, 1, :2] = tags[1, 0, 2] = tags[2, 0, 3] = lab.STAGES.index("CONFIRMED")
        data = dict(tags=tags, time_utc_s=np.array([300, 600, 900]))
        seeds = list(lab.candidates(data, [(None, None, 0, 900000)]))
        self.assertEqual([s["side"] for s in seeds], ["SHORT", "LONG"])
        self.assertEqual(seeds[0]["families"], ["S01", "S02"])

    def test_no_synthetic_close_or_backfill_on_partial_data(self):
        q = block(0, D+600, [(D-1, 3300, 3300), (D+250, 3300, 3300), (D+400, 3295, 3295)])
        for seed, name, result in lab.replay([SEED], [q], FREE):
            self.assertEqual(result["status"], "UNRESOLVED")
            self.assertEqual(result["realized_cents"], 3000)
            labels = lab.label(seed, name, result)["answers"]
            self.assertEqual(labels["tp1_first"], dict(value=True, end_ms=D+400))
            for k in ("tp2_given_tp1", "tp3_given_tp2", "group_net_cents", "profitable"):
                self.assertEqual(labels[k], dict(value=None, end_ms=None))

    def test_contiguous_files_continue_but_missing_file_stops(self):
        a = block(0, D+500, [(D-1, 3300, 3300), (D+250, 3300, 3300), (D+400, 3295, 3295)])
        for start, status in ((D+500, "SETTLED"), (D+501, "UNRESOLVED")):
            b = block(start, D+1500, [(D+650, 3296, 3296), (D+800, 3300, 3300)])
            records = list(lab.replay([SEED], [a, b], FREE))
            self.assertEqual(len(records), 2)
            self.assertTrue(all(r["status"] == status for _, _, r in records))

    def test_conflicting_same_ms_is_not_resolved_by_row_order(self):
        for pair in ((3295, 3305), (3305, 3295), (3295, 3295)):
            quotes = [(D-1, 3300, 3300), (D+250, 3300, 3300)]
            quotes.extend((D+300, v, v) for v in pair)
            q = block(0, D+500, quotes)
            result = next(lab.replay([SEED], [q], FREE))[2]
            if pair[0] != pair[1]:
                self.assertEqual(result["reason"], "INVALID_OR_UNORDERED")
                self.assertIsNone(result["legs"][0]["reason"])
            else:
                self.assertEqual(result["legs"][0]["reason"], "TARGET")

    def test_interior_ties_do_not_pick_a_price_or_depend_on_order(self):
        for side in ("LONG", "SHORT"):
            for pair in ((3298, 3301), (3301, 3298)):
                quotes = [(D-1, 3300, 3300), (D+250, 3300, 3300)]
                quotes.extend((D+5000, v, v) for v in pair)
                exit_price = 3316 if side == "LONG" else 3284
                quotes.append((D+10000, exit_price, exit_price))
                q = block(0, D+11000, quotes)
                seeds = [dict(SEED, side=side)]
                strict = next(lab.replay(seeds, [q], FREE))[2]
                self.assertEqual(strict["status"], "UNRESOLVED")
                extended = next(lab.replay(seeds, [q], FREE, inert_ties=True))[2]
                self.assertEqual(extended["group_net_cents"], 7000)

    def test_ties_never_set_entries_or_hide_touches_bad_prices_or_gaps(self):
        for at, other in ((250, 3302), (300, 3295), (300, 3305),
                          (300, 0), (300, 3300.001), (300, float("nan")), (5251, 3301)):
            q = block(0, D+6000, [(D-1, 3300, 3300), (D+250, 3300, 3300),
                                   (D+at, other, other), (D+at, 3300, 3300),
                                   (D+5500, 3280, 3280)])
            result = next(lab.replay([SEED], [q], FREE, inert_ties=True))[2]
            self.assertEqual(result["status"], "NO_FILL" if at == 250 else "UNRESOLVED")
            if at == 5251:
                self.assertEqual(result["reason"], "QUOTE_GAP")

    def test_tie_pending_protection_or_at_entry_stop(self):
        for acknowledge in (False, True):
            obj = group()
            move(obj, 400, 500)
            if acknowledge:
                move(obj, 650, 400)
                obj.observe_tie(D+660, [(BASE-300, BASE-290), (BASE-100, BASE-90)])
                self.assertIsNone(obj.end)
            ask = BASE if acknowledge else BASE-400
            obj.observe_tie(D+700, [(BASE-500, ask), (BASE-300, BASE-290)])
            self.assertEqual(obj.result()["status"], "UNRESOLVED")
            self.assertTrue(outcomes(obj)["tp1_first"]["value"])
            self.assertIsNone(outcomes(obj)["tp2_given_tp1"]["value"])

    def test_source_ends_after_tp2_only_third_leg_unknown(self):
        obj = group()
        move(obj, 400, 500)
        move(obj, 700, 1000)
        obj.interrupt("SOURCE_END", D+900)
        self.assertEqual(outcomes(obj)["tp2_given_tp1"], dict(value=True, end_ms=D+700))
        self.assertIsNone(outcomes(obj)["tp3_given_tp2"]["value"])
        self.assertIsNone(outcomes(obj)["profitable"]["value"])
        self.assertEqual(obj.result()["realized_cents"], 5000)

    def test_extension_checks_original_answers_and_separate_publication(self):
        with TemporaryDirectory() as tmp:
            target = Path(tmp) / cli.OUTPUT
            extended = Path(tmp) / cli.TIES_OUTPUT
            q = block(0, D+1000, [(D-1, 3300, 3300), (D+250, 3300, 3300),
                                  (D+350, 3299, 3299), (D+350, 3300, 3300),
                                  (D+450, 3284, 3284)])
            for ties, path in ((False, target), (True, extended)):
                records = list(lab.replay([SEED], [q], FREE, inert_ties=ties))
                report = dict(flags=cli.FLAGS, candidates=1, profiles=lab.summarize(records))
                if ties:
                    report.update(prior_manifest=cli.file_hash(target / "manifest.json"),
                                  tie_policy="ONLY_PROVEN_NON_EVENTS")
                cli.publish(path, report, records, cli.codes(), inert_ties=ties)
            self.assertEqual(cli.inspect(extended, inert_ties=True)["candidates"], 1)
            self.assertEqual(cli.inspect(target)["profiles"]["two"]["counts"]["UNRESOLVED"], 1)
            saved = list(cli.rows(extended / "paths.jsonl"))
            with self.assertRaisesRegex(ValueError, "changed previously known"):
                cli.check_extension(saved, cli.rows(target / "paths.jsonl"))

    def test_bad_first_quote_is_not_skipped(self):
        for bad in ((3300, 3299), (0, 0), (3300.001, 3301)):
            q = block(0, D+500, [(D-1, 3300, 3300), (D+250, *bad), (D+300, 3300, 3300)])
            self.assertEqual(next(lab.replay([SEED], [q], FREE))[2]["status"], "NO_FILL")

    def test_boundary_uses_previous_predecision_reference(self):
        a = block(0, D, [(D-1, 3300, 3300)])
        b = block(D, D+500, [(D+250, 3300, 3300), (D+400, 3280, 3280)])
        self.assertEqual(next(lab.replay([SEED], [a, b], FREE))[2]["status"], "SETTLED")

    def test_publish_inspection_tamper_and_overwrite_guard(self):
        q = block(0, D+500, [(D-1, 3300, 3300), (D+250, 3300, 3300), (D+400, 3280, 3280)])
        records = list(lab.replay([SEED], [q], FREE))
        report = dict(flags=cli.FLAGS, candidates=1, profiles=lab.summarize(records))
        with TemporaryDirectory() as tmp:
            target = Path(tmp) / cli.OUTPUT
            cli.publish(target, report, records, cli.codes())
            with patch.object(cli.tick_source, "tick_chunks", side_effect=AssertionError):
                self.assertEqual(cli.inspect(target)["candidates"], 1)
                with self.assertRaises(FileExistsError):
                    cli.run(Path(tmp))
            (target / "labels.jsonl").write_bytes(b"bad")
            with self.assertRaisesRegex(ValueError, "changed group"):
                cli.inspect(target)
