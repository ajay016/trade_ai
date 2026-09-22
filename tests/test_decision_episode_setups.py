"""Hand-calculated third touches and mirrored setup lifecycles; no MT5 required."""

import gzip
import io
import json
import math
from contextlib import redirect_stderr, redirect_stdout
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from trading_app.decision_episodes.chart_features import Bar, MINUTE
from trading_app.decision_episodes.setup_dataset import build_setup_dataset, inspect_setup_dataset
from trading_app.decision_episodes.setup_states import (
    ConfirmedLevel, FAMILIES, SetupFrame, SetupMachine, SetupStream, cluster_levels,
    separated_touches,
)
from trading_app.services.decision_episode_setup_dataset import main
from test_decision_episode_chart import START, bar, build_fixture


def candle(i, o, h, l, c):
    return Bar(START + i * MINUTE, START + (i + 1) * MINUTE, o, h, l, c, 0.1, 10)


def mirror(b):
    return Bar(b.start, b.end, 200 - b.open, 200 - b.low, 200 - b.high, 200 - b.close,
               b.spread, b.tick_volume)


def context(side="LONG", structure="UP"):
    v = {"V": 1, "prior20_low": 100, "prior20_high": 102,
         "ema20": 100, "ema60": 100,
         "k2_structure": structure, "k2_low_price": 100, "k2_high_price": 102}
    if side == "SHORT":
        v["prior20_low"], v["prior20_high"] = 98, 100
        v["k2_low_price"], v["k2_high_price"] = 98, 100
        v["k2_structure"] = {"UP": "DOWN", "DOWN": "UP", "MIXED": "MIXED"}.get(structure)
    return v


def evidence(side="LONG", *, count=3, earlier=2, new=True):
    return {"missing_reason": None, "scales": {"2": {"zones": {
        ("LOW" if side == "LONG" else "HIGH"): [
            {"center": 100, "first_ordinal": 0, "touches": {
                "count": count, "earlier_count": earlier, "contact": True, "new_touch": new}}
        ]}, "channels": {}}}}


class TouchTests(TestCase):
    def test_third_touch_requires_departure_and_spacing(self):
        bars = [(i, bar(i, c, high=c + 0.1, low=c - 0.1))
                for i, c in enumerate((100, 101, 101, 100, 101, 101, 100))]
        r = separated_touches(bars, center=100, scale=1)
        self.assertEqual((r["count"], r["earlier_count"], r["new_touch"]), (3, 2, True))
        self.assertTrue(r["third_touch"])
        self.assertEqual(r["age_bars"], 0)

    def test_lingering_at_level_is_one_touch(self):
        r = separated_touches([(i, bar(i, 100)) for i in range(10)], center=100, scale=1)
        self.assertEqual(r["count"], 1)
        self.assertFalse(r["third_touch"])

    def test_same_bar_close_cannot_supply_intervening_departure(self):
        history = [(i, candle(i, 100, 102, 100, 101)) for i in (0, 3)]
        self.assertEqual(separated_touches(history, center=100, scale=1)["count"], 1)

    def test_early_touch_after_departure_does_not_increment(self):
        history = [(i, bar(i, c, high=c + .1, low=c - .1))
                   for i, c in enumerate((100, 101, 100))]
        self.assertEqual(separated_touches(history, center=100, scale=1)["count"], 1)

    def test_departure_must_be_half_V_beyond_band(self):
        history = [(i, bar(i, c, high=c + .01, low=c - .01))
                   for i, c in enumerate((100, 100.74, 100.74, 100))]
        self.assertEqual(separated_touches(history, center=100, scale=1)["count"], 1)

    def test_sloping_channel_uses_line_at_each_bar(self):
        history = [(i, candle(i, 99 - i, 100 - i, 98 - i, 99 - i)) for i in range(7)]
        r = separated_touches(history, center=94, scale=1, slope=-1, anchor=6, kind="HIGH")
        self.assertEqual(r["count"], 3)
        self.assertTrue(r["third_touch"])

    def test_cluster_tie_goes_to_oldest_and_uses_confirmation_scale(self):
        zones = cluster_levels([ConfirmedLevel(0, 100, 1), ConfirmedLevel(1, 102, 1),
                                ConfirmedLevel(2, 101, 8)])
        self.assertEqual([(z["center"], z["members"]) for z in zones], [(100.5, 2), (102, 1)])

    def test_cluster_ignores_unscaled_pivot_and_retains_twenty(self):
        self.assertEqual(cluster_levels([ConfirmedLevel(0, 100, None)]), [])
        zones = cluster_levels([ConfirmedLevel(i, 100 + i * 10, 1) for i in range(21)])
        self.assertEqual(len(zones), 20)
        self.assertEqual(zones[0]["first_ordinal"], 1)


class SetupLifecycleTests(TestCase):
    def test_all_rejection_families_trigger_both_sides(self):
        for side in ("LONG", "SHORT"):
            for family in ("TREND_PULLBACK", "ZONE_OR_CHANNEL_REJECTION", "RANGE_REVERSAL"):
                with self.subTest(side=side, family=family):
                    b = candle(0, 100.1, 100.8, 99.7, 100.4)
                    b = mirror(b) if side == "SHORT" else b
                    v = context(side, "MIXED" if family == "RANGE_REVERSAL" else "UP")
                    r = SetupMachine(side, family).step(b, 0, v, evidence(side), 2)
                    self.assertEqual(r["state"], "TRIGGERED")
                    self.assertTrue(r["entered_triggered"])
                    self.assertEqual(r["invalidation"], 99 if side == "LONG" else 101)

    def test_breakout_and_transition_require_later_retest_both_sides(self):
        for side in ("LONG", "SHORT"):
            for family in ("BREAKOUT_RETEST", "STRUCTURAL_TRANSITION"):
                with self.subTest(side=side, family=family):
                    machine = SetupMachine(side, family)
                    b = candle(0, 102.2, 102.6, 102.1, 102.4)
                    c = candle(1, 102.3, 102.6, 101.8, 102.4)
                    if side == "SHORT":
                        b, c = mirror(b), mirror(c)
                    previous = "DOWN" if side == "LONG" else "UP"
                    first = machine.step(b, 0, context(side), evidence(side), 2, previous)
                    self.assertEqual(first["state"], "FORMING")
                    second = machine.step(c, 1, context(side), evidence(side), 2, previous)
                    self.assertEqual(second["state"], "TRIGGERED")
                    self.assertEqual(first["level"], second["level"])

    def test_failed_break_reclaim_both_sides(self):
        for side in ("LONG", "SHORT"):
            b = candle(0, 100.1, 100.8, 99.7, 100.4)
            if side == "SHORT":
                b = mirror(b)
            r = SetupMachine(side, "FAILED_BREAK_RECLAIM").step(b, 0, context(side), evidence(side), 2)
            self.assertEqual(r["state"], "TRIGGERED")

    def test_second_touch_linger_not_third_touch_origin(self):
        b = candle(0, 100.1, 100.8, 99.7, 100.4)
        machine = SetupMachine("LONG", "ZONE_OR_CHANNEL_REJECTION")
        r = machine.step(b, 0, context(), evidence(count=2, earlier=2, new=False), 2)
        self.assertEqual(r["state"], "ABSENT")

    def test_channel_can_form_independently_of_repeated_zones(self):
        ev = evidence()
        ev["scales"]["2"]["zones"]["LOW"] = []
        ev["scales"]["2"]["channels"]["LOW"] = {"center": 100, "touches": {"contact": True, "count": 1}}
        b = candle(0, 100.1, 100.8, 99.7, 100.4)
        r = SetupMachine("LONG", "ZONE_OR_CHANNEL_REJECTION").step(b, 0, context(), ev, 2)
        self.assertEqual(r["state"], "TRIGGERED")
        self.assertEqual(r["source"], "CHANNEL")

    def test_frozen_level_scale_and_trigger_preserved(self):
        machine = SetupMachine("LONG", "TREND_PULLBACK")
        first = machine.step(candle(0, 100.1, 100.8, 99.7, 100.4), 0, context(), evidence(), 2)
        altered = context()
        altered.update(V=50, k2_low_price=80, k2_structure=None)
        second = machine.step(bar(1, 100.5), 1, altered, evidence(), 2)
        self.assertEqual(second["state"], "TRIGGERED")
        self.assertFalse(second["entered_triggered"])
        self.assertEqual((second["level"], second["frozen_V"], second["origin_at"]),
                         (first["level"], first["frozen_V"], first["origin_at"]))

    def test_invalidated_has_precedence_over_expiration(self):
        machine = SetupMachine("LONG", "TREND_PULLBACK")
        machine.step(candle(0, 100.1, 100.8, 99.7, 100.4), 0, context(), evidence(), 2)
        r = machine.step(bar(10, 98), 10, context(), evidence(), 2)
        self.assertEqual(r["state"], "INVALIDATED")

    def test_triggered_cross_back_failed_then_reset_next_bar(self):
        machine = SetupMachine("LONG", "TREND_PULLBACK")
        b = candle(0, 100.1, 100.8, 99.7, 100.4)
        machine.step(b, 0, context(), evidence(), 2)
        r = machine.step(bar(1, 99.5), 1, context(), evidence(), 2)
        self.assertEqual(r["state"], "FAILED")
        r = machine.step(bar(2, 105), 2, context(), evidence(), 2)
        self.assertEqual(r["state"], "ABSENT")
        self.assertIsNone(r["origin_at"])

    def test_trigger_window_boundary_and_expiration(self):
        for end_age, expected in ((5, "TRIGGERED"), (6, "FAILED"), (10, "EXPIRED")):
            with self.subTest(age=end_age):
                machine = SetupMachine("LONG", "BREAKOUT_RETEST")
                machine.step(candle(0, 102.2, 102.6, 102.1, 102.4), 0, context(), evidence(), 2)
                r = machine.step(candle(end_age, 102.3, 102.6, 101.8, 102.4), end_age, context(), evidence(), 2)
                self.assertEqual(r["state"], expected)

    def test_missing_context_absent_not_strength(self):
        v = context()
        v["V"] = None
        r = SetupMachine("LONG", "TREND_PULLBACK").step(bar(0), 0, v, evidence(), 2)
        self.assertEqual(r["state"], "ABSENT")
        self.assertEqual(r["missing_reason"], "VOLATILITY_WARMUP")
        self.assertIsNone(r["strengths"]["distance_V"])

    def test_gap_clears_candidate_history(self):
        stream = SetupFrame(.01)
        for i in range(100):
            stream.push(bar(i, 100 + math.sin(i / 3)))
        r = stream.push(bar(105))
        self.assertTrue(r["reset_for_unknown_gap"])
        self.assertTrue(all(x["state"] == "ABSENT" for x in r["setups"]))
        self.assertEqual(len(stream.evidence.history), 1)

    def test_future_append_does_not_revise_states_or_zone_history(self):
        stream = SetupFrame(.01)
        snapshots = [stream.push(bar(i, 100 + math.sin(i / 2))) for i in range(120)]
        encoded = json.dumps(snapshots, sort_keys=True)
        for i in range(120, 150):
            stream.push(bar(i, 120 + math.cos(i)))
        self.assertEqual(encoded, json.dumps(snapshots, sort_keys=True))
        again = SetupFrame(.01)
        self.assertEqual(snapshots, [again.push(bar(i, 100 + math.sin(i / 2))) for i in range(120)])

    def test_confirmation_scale_never_filled_using_later_volatility(self):
        frame = SetupFrame(.01)
        for i in range(20):
            frame.push(bar(i, 100 + math.sin(i)))
        unknown = {key for key, scale in frame.evidence.scales.items() if scale is None}
        self.assertTrue(unknown)
        for i in range(20, 28):
            frame.push(bar(i, 105 + math.sin(i)))
        retained = unknown & frame.evidence.scales.keys()
        self.assertTrue(retained)
        self.assertTrue(all(frame.evidence.scales[key] is None for key in retained))

    def test_reclaim_three_bar_window_is_inclusive(self):
        for age, expected in ((3, "TRIGGERED"), (4, "FAILED")):
            machine = SetupMachine("LONG", "FAILED_BREAK_RECLAIM")
            r = machine.step(candle(0, 100, 100.1, 99.7, 99.9), 0, context(), evidence(), 2)
            self.assertEqual(r["state"], "FORMING")
            r = machine.step(candle(age, 100.1, 100.5, 100, 100.4), age, context(), evidence(), 2)
            self.assertEqual(r["state"], expected)

    def test_short_failure_and_invalidation_are_mirrored(self):
        for close, expected in ((100.5, "FAILED"), (101.5, "INVALIDATED")):
            machine = SetupMachine("SHORT", "TREND_PULLBACK")
            machine.step(mirror(candle(0, 100.1, 100.8, 99.7, 100.4)),
                         0, context("SHORT"), evidence("SHORT"), 2)
            r = machine.step(bar(1, close), 1, context("SHORT"), evidence("SHORT"), 2)
            self.assertEqual(r["state"], expected)

    def test_zone_wins_equal_distance_tie_with_channel(self):
        ev = evidence()
        ev["scales"]["2"]["channels"]["LOW"] = {"center": 100, "touches": {"contact": True, "count": 4}}
        r = SetupMachine("LONG", "ZONE_OR_CHANNEL_REJECTION").step(
            candle(0, 100.1, 100.8, 99.7, 100.4), 0, context(), ev, 2)
        self.assertEqual(r["source"], "REPEATED_ZONE")

    def test_real_pipeline_third_resistance_rejection_before_third_pivot_confirmation(self):
        frame = SetupFrame(.01)
        for i in range(46):
            b = candle(i, 104, 105, 103, 103.5) if i in (25, 35, 45) else candle(i, 100, 100.5, 99.5, 100)
            snapshot = frame.push(b)
            row = next(r for r in snapshot["setups"] if (r["pivot_k"], r["side"], r["family"]) ==
                       (2, "SHORT", "ZONE_OR_CHANNEL_REJECTION"))
            if i == 44:
                self.assertEqual(row["state"], "ABSENT")
        self.assertEqual(row["state"], "TRIGGERED")
        self.assertEqual(row["source"], "REPEATED_ZONE")
        self.assertEqual(row["strengths"]["touch_count"], 3)
        # The third high is only a developing turn now; we did not wait for or
        # secretly use bars46/47 to manufacture its confirmation.
        self.assertEqual([p.ordinal for p in frame.chart.pivots[2, "HIGH"]], [25, 35])
        self.assertEqual(row["origin_at"], (START + 46 * MINUTE).isoformat())

    def test_24_independent_states_and_no_incomplete_frame(self):
        stream = SetupStream(.01)
        for i in range(4):
            self.assertEqual(stream.push(bar(i)), [])
        rows = stream.push(bar(4))
        self.assertEqual([x["timeframe"] for x in rows], ["M5"])
        self.assertEqual(len(rows[0]["setups"]), 24)
        self.assertEqual({x["side"] for x in rows[0]["setups"]}, {"LONG", "SHORT"})


class SetupDatasetTests(TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.protocol, _ = build_fixture(self.root)

    def build(self, name="setup-01"):
        return build_setup_dataset(workspace=self.root, protocol_path=self.protocol, dataset_id=name)

    def test_full_synthetic_build_and_inspect(self):
        output = self.build()
        result = inspect_setup_dataset(output, verify_shards=True)
        self.assertEqual(result["report"]["counts"]["frame_snapshots"], 39)
        self.assertEqual(result["report"]["counts"]["setup_states"], 936)
        self.assertFalse(result["report"]["model_ready"])
        with gzip.open(next(output.glob("*.gz")), "rt") as handle:
            rows = [json.loads(line) for line in handle]
        self.assertEqual(len(rows), 39)
        self.assertEqual({r["timeframe"] for r in rows}, {"M5", "M15", "M30", "H1"})
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(["inspect", "--dataset", str(output), "--verify-shards"]), 0)
        self.assertIn("descriptive, not trades", out.getvalue())

    def test_source_access_never_opens_tick_or_p2(self):
        original = Path.open

        def guard(path, mode="r", *args, **kwargs):
            if "r" in mode:
                self.assertNotIn("tick_history", path.parts)
                self.assertNotIn("p2", path.parts)
                self.assertNotEqual(path.name, "DO_NOT_READ.jsonl")
            return original(path, mode, *args, **kwargs)

        with patch.object(Path, "open", guard):
            self.build()

    def test_no_overwrite_and_deterministic_shards(self):
        a = self.build()
        with self.assertRaises(FileExistsError):
            self.build()
        b = self.build("setup-02")
        self.assertEqual(next(a.glob("*.gz")).read_bytes(), next(b.glob("*.gz")).read_bytes())

    def test_invalid_id_and_low_disk(self):
        with self.assertRaises(ValueError):
            self.build("../escape")
        with patch("trading_app.decision_episodes.setup_dataset.shutil.disk_usage") as disk:
            disk.return_value.free = 0
            with self.assertRaises(OSError):
                self.build()

    def test_partial_failure_not_published(self):
        with patch("trading_app.decision_episodes.setup_dataset.SetupStream.push", side_effect=ValueError("fixture failure")):
            with self.assertRaisesRegex(ValueError, "fixture failure"):
                self.build()
        self.assertEqual(list((self.root / "data/features/xauusd/decision_episode_setups").iterdir()), [])

    def test_changed_output_and_unsafe_manifest_rejected(self):
        output = self.build()
        manifest_path = output / "manifest.json"
        manifest = json.loads(manifest_path.read_text())
        manifest["orders_enabled"] = True
        manifest_path.write_text(json.dumps(manifest))
        with self.assertRaisesRegex(ValueError, "unsafe"):
            inspect_setup_dataset(output)

    def test_bad_shard_hash(self):
        output = self.build()
        shard = next(output.glob("*.gz"))
        raw = bytearray(shard.read_bytes())
        raw[-1] ^= 1
        shard.write_bytes(raw)
        with self.assertRaisesRegex(ValueError, "hash/size"):
            inspect_setup_dataset(output, verify_shards=True)

    def test_cli_missing_artifact(self):
        with redirect_stderr(io.StringIO()) as out:
            self.assertEqual(main(["inspect", "--dataset", str(self.root / "missing")]), 1)
        self.assertIn("failed safely", out.getvalue())
