"""Offline Phase 4.2 tests: synthetic quotes and disposable artifacts only."""

import unittest
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from trading_app.decision_episodes import s01_evidence as audit
from trading_app.decision_episodes.tick_outcomes import QuoteWindow
from trading_app.services import s01_evidence as cli
from trading_app.simulator.trade_groups import Group, PLANS, Rules

T = 1_800_000_000_000
RULES = Rules()


def window(changes, end=20000):
    times = [T+offset for offset, _ in changes]
    bids = [p/100 for _, p in changes]
    return QuoteWindow(times, bids, [p+0.02 for p in bids], coverage_end=T+end)


def canonical(q):
    seed = dict(decision_ms=T, side="LONG")
    _, _, result = next(audit.paths.replay([seed], [(T-1, q)], RULES,
                                           {"two": PLANS["two"]}, inert_ties=True))
    return result


def path(tail, end=20000):
    return window([(-1, 10000), (250, 10000), *tail], end)


def trace(q):
    frozen = canonical(q)
    before = deepcopy(frozen)
    study = audit.trace(frozen, q, audit.paths.ticks(q), RULES)
    if before != frozen:
        raise AssertionError("canonical input was mutated")
    return study


def opened(side="LONG"):
    g = Group(T, side, PLANS["two"], RULES, reference_ms=T-1)
    g.observe(T+250, 10000, 10002)
    return g


def example():
    q = path([(500, 10503), (800, 10504), (6100, 9900)])
    row = dict(id="d", start=T, side="LONG", arms=["A", "B", "D"], visits=2,
               result=canonical(q), audit=trace(q))
    return dict(rows=[row], verified=dict(verified_paths=1),
                inventory=dict(authorized_separate_chunks=0))


class OrderTests(unittest.TestCase):
    def test_all_orders_cross_both_targets_immediately(self):
        for order in ((11004, 11003), (11003, 11004)):
            q = path([(500, order[0]), (500, order[1])])
            result = trace(q)
            self.assertEqual(result["ties"][0]["verdict"], "UNANIMOUS")
            self.assertEqual(result["diagnostic"]["group_net_cents"], 6990)
            self.assertEqual(result["diagnostic"]["evidence_end_ms"], T+500)

    def test_equal_net_different_protection_requests_do_not_agree(self):
        # A direct jump through TP2 has no runner to protect. If TP1
        # arrived first, a protection request would have been recorded.
        result = trace(path([(500, 10503), (500, 11003)]))
        self.assertEqual(result["ties"][0]["verdict"], "ORDER_DEPENDENT")

    def test_original_stop_vs_target_order_not_known(self):
        for order in ((9503, 11003), (11003, 9503)):
            result = trace(path([(500, order[0]), (500, order[1])]))
            self.assertEqual(result["ties"][0]["verdict"], "ORDER_DEPENDENT")
            self.assertIsNone(result["diagnostic"]["group_net_cents"])

    def test_same_stop_but_different_cash_still_unknown(self):
        result = trace(path([(500, 9503), (500, 9500)]))
        self.assertEqual(result["ties"][0]["verdict"], "ORDER_DEPENDENT")

    def test_short_uses_ask_even_if_bid_always_crosses(self):
        g = opened("SHORT")
        before = deepcopy(vars(g))
        state, kind = audit.unanimous(g, T+300, [(9400, 9501), (9400, 9498)])
        self.assertEqual(kind, "UNANIMOUS")
        self.assertEqual(state.legs[0].reason, "TARGET")
        self.assertEqual(state.legs[0].exit_ms, T+300)
        self.assertEqual(vars(g), before)

    def test_protection_clock_does_not_advance_within_a_millisecond(self):
        q = path([(500, 10503), (749, 10499), (749, 10498), (750, 10400), (800, 10003)])
        result = trace(q)["diagnostic"]
        self.assertEqual(result["legs"][1]["protected_ms"], T+750)
        self.assertEqual(result["group_net_cents"], 2990)

    def test_pending_protection_and_crossed_entry_disagree(self):
        q = path([(500, 10503), (750, 10400), (750, 10003)])
        result = trace(q)
        self.assertEqual(result["ties"][0]["verdict"], "ORDER_DEPENDENT")
        self.assertEqual(result["diagnostic"]["realized_cents"], 2994)

    def test_guardrails(self):
        g = opened()
        self.assertEqual(audit.unanimous(g, T+300, [(3, 2), (4, 5)])[1], "BAD_QUOTE")
        self.assertEqual(audit.unanimous(g, T+300, [(3, 4)]*6)[1], "BUCKET_LIMIT")
        with self.assertRaisesRegex(ValueError, "fresh"):
            audit.unanimous(g, T+6000, [(3, 4)]*2)


class EvidenceTests(unittest.TestCase):
    def test_gap_never_uses_target_after_interruption(self):
        result = trace(path([(5251, 11003)]))
        self.assertEqual(result["silence_ms"], 5001)
        self.assertEqual(result["diagnostic"]["evidence_end_ms"], T+5250)
        self.assertIsNone(result["diagnostic"]["group_net_cents"])

    def test_gap_after_agreed_tp1_keeps_only_booked_cash(self):
        result = trace(path([(500, 10503), (500, 10504), (5501, 11003)]))
        self.assertEqual(result["diagnostic"]["realized_cents"], 2994)
        self.assertEqual(result["diagnostic"]["reason"], "QUOTE_GAP")
        self.assertIsNone(result["diagnostic"]["group_net_cents"])

    def test_diagnostic_chunk_end_is_not_an_exit(self):
        q = path([(500, 10503), (500, 10504)], end=2000)
        self.assertEqual(trace(q)["diagnostic"]["reason"], "CHUNK_BOUNDARY")

    def test_path_reproduction_includes_original_money(self):
        q = path([(5251, 11003)])
        frozen = canonical(q)
        frozen["legs"][0]["entry"] += 1
        with self.assertRaisesRegex(ValueError, "reproduce"):
            audit.trace(frozen, q, audit.paths.ticks(q), RULES)

    def test_replay_needs_source_for_every_incomplete_path(self):
        with self.assertRaisesRegex(ValueError, "missing development"):
            audit.replay(example()["rows"], [], RULES)

    def test_day_batch(self):
        q = path([(500, 10503), (800, 10504), (6100, 9900)])
        rows = example()["rows"]
        del rows[0]["audit"]
        chunk = (None, dict(quality=dict(tick_count=len(q.t))), T-1, T+20000)
        with patch.object(audit.paths, "quote_blocks", return_value=[(T-1, q)]):
            count = audit.replay(rows, [chunk], RULES)
        self.assertEqual(count, dict(chunks=1, ticks=5, verified_paths=1))
        self.assertEqual(rows[0]["audit"]["silence_ms"], 5300)

    def test_unmatched_label_rejected(self):
        with self.assertRaisesRegex(ValueError, "changed 4.1"):
            list(audit.representatives(dict(setups=[]), [None], []))


class CashTests(unittest.TestCase):
    def test_tp1_counted_once_with_protected_runner(self):
        r = audit.report(example())
        d = r["overall"]["canonical"]["arms"]["D"]
        self.assertEqual(d["booked_in_unresolved_cents"], 2994)
        self.assertEqual(d["completed_cents"], 0)
        self.assertEqual(d["planned_stop_stress_cents"], 2990)
        self.assertEqual(d["whole_group_stress_cents"]["-1000"], -1000)
        self.assertEqual(d["remaining_cash_mean_to_zero_cents"], -2994)
        self.assertEqual(d["protected_runner"], 1)
        self.assertEqual(r["decision"], "PARK_S01")

    def test_unprotected_runner_keeps_initial_stop(self):
        p = canonical(path([(500, 10503), (6500, 10000)]))
        self.assertEqual(audit.sensitivity([p])["planned_stop_stress_cents"], 990)

    def test_whole_group_not_imputed_from_first_race(self):
        p = canonical(path([(5251, 11003)]))
        win = canonical(path([(500, 11003)]))
        stats = audit.sensitivity([p, win])
        self.assertEqual(stats["planned_stop_stress_cents"], 1980)
        self.assertEqual(stats["unknown_first"], 1)
        self.assertEqual(stats["missing_group_mean_to_zero_cents"], -6990)

    def test_common_unknown_cancels_and_skips_drive_pair_difference(self):
        rows = example()["rows"]
        rows.extend([dict(arms=["A", "B"], result=canonical(path([(500, 9503)]))),
                     dict(arms=["A", "B"], result=canonical(path([(6000, 10200)]))),
                     dict(arms=["A"], result=canonical(path([(500, 11003)])))])
        diff = audit.comparison(rows)["d_minus"]
        self.assertEqual(diff["A"]["delta_cents"], -1980)
        self.assertEqual(diff["B"]["delta_cents"], 5010)
        self.assertEqual(diff["B"]["skipped_unresolved"], 1)
        self.assertEqual(diff["B"]["skipped_mean_to_tie_cents"], 5010)

    def test_diagnostic_kept_separate(self):
        evidence = example()
        q = path([(500, 11004), (500, 11003)])
        evidence["rows"][0].update(result=canonical(q), audit=trace(q))
        r = audit.report(evidence)["d"]
        self.assertEqual(r["newly_settled"], 1)
        self.assertEqual(r["canonical"]["arms"]["D"]["completed"], 0)
        self.assertEqual(r["diagnostic"]["arms"]["D"]["completed"], 1)

    def test_gap_magnitude_and_capacities(self):
        r = audit.report(example())
        self.assertEqual(r["d"]["gaps"]["median_ms"], 5300)
        self.assertEqual(r["capacity"]["later"]["max_possible"], 1)
        self.assertEqual(r["capacity"]["early"]["max_possible"], 0)

    def test_duplicate_representative_or_missing_count_rejected(self):
        evidence = example()
        evidence["rows"] *= 2
        with self.assertRaisesRegex(ValueError, "duplicate"):
            audit.report(evidence)
        evidence = example()
        evidence["verified"]["verified_paths"] = 0
        with self.assertRaisesRegex(ValueError, "missing audit"):
            audit.report(evidence)


class InventoryTests(unittest.TestCase):
    def test_display_distinguishes_original_and_diagnostic(self):
        evidence = example()
        q = path([(500, 11004), (500, 11003)])
        evidence["rows"][0].update(result=canonical(q), audit=trace(q))
        screen = StringIO()
        with redirect_stdout(screen):
            cli.display(audit.report(evidence))
        original, diagnostic = screen.getvalue().split("4.2 diagnostic only")
        self.assertIn("D settled 0 / 1", original)
        self.assertIn("D settled 1 / 1 wins 1 known net USD +69.90", diagnostic)

    def setUp(self):
        self.feed = dict(broker_name="ICMarkets", broker_server="test", broker_symbol="XAUUSD",
                         broker_pricing_type="STANDARD", account_type="demo")
        self.record = dict(**self.feed, requested_start=audit.iso(T),
                           requested_end=audit.iso(T+86400000), quality=dict(tick_count=1))
        sample = dict(start=audit.iso(T-10000), end=audit.iso(T), status="AVAILABLE", tick_count=3)
        self.probe = dict(**self.feed, chunks_detail=[dict(windows=[sample])])

    def test_probe_is_not_a_full_session_and_smoke_is_duplicate(self):
        result = audit.capacity(self.record, self.record, self.probe, [(T, T+86400000)], self.record)
        self.assertEqual(result["outside_positive"], 1)
        self.assertTrue(result["smoke_duplicated"])
        self.assertEqual(result["authorized_separate_chunks"], 0)

    def test_mixed_feeds_rejected(self):
        with self.assertRaisesRegex(ValueError, "different feed"):
            audit.capacity(self.record, self.record, dict(self.probe, broker_name="other"), [], self.record)

    def test_distinct_chunk_does_not_authorize_automatic_advance(self):
        extra = dict(self.record, requested_start=audit.iso(T-86400000), requested_end=audit.iso(T))
        data = example()
        data["inventory"] = audit.capacity(self.record, extra, self.probe, [], extra)
        self.assertEqual(audit.report(data)["decision"], "REQUIRES_SEPARATE_REVIEW")

    def test_inspect_integrity_and_overwrite_refusal(self):
        with TemporaryDirectory() as tmp:
            target = Path(tmp)/"audit"
            r = cli.publish(target, example(), cli.codes())
            self.assertEqual(cli.inspect(target), r)
            with self.assertRaises(FileExistsError):
                cli.publish(target, example(), cli.codes())
            (target/"evidence.json").write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "changed audit input"):
                cli.inspect(target)
