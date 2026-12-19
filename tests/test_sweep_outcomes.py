"""Synthetic O1/O1b regressions: never use the owner's files in tests."""

import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np

from trading_app.decision_episodes import daily_sweep as daily
from trading_app.decision_episodes import sweep_forecast as study
from trading_app.decision_episodes.chart_features import MINUTE, Bar
from trading_app.decision_episodes.strategy_shapes import STAGES
from trading_app.services import sweep_outcomes as cli

DAY = datetime(2025, 1, 6, tzinfo=UTC)
M15 = [(100, 101, 99, 100), (100, 102, 99, 101), (101, 104, 100, 102),
       (102, 103, 99, 101), (101, 102, 99, 100), (100, 101, 97, 99),
       (99, 106, 99, 105), (105, 107, 103, 106), (106, 107, 102, 103),
       (103, 108, 102, 107)]


def candles(prices=M15, sign=1, length=15):
    for i, (o, h, low, c) in enumerate(prices):
        at = DAY + i * length * MINUTE
        if sign < 0:
            o, h, low, c = 200-o, 200-low, 200-h, 200-c
        yield Bar(at, at + length * MINUTE, o, h, low, c, .1, 10)


class DailyTests(unittest.TestCase):
    def test_mirror_and_no_backdating(self):
        for sign in (1, -1):
            bars = list(candles(sign=sign))
            path = daily.sequence(bars, 100 - 2 * sign, sign)
            self.assertEqual(tuple(path), daily.STAGES)
            self.assertEqual(path["sweep"], bars[5].end.timestamp())
            self.assertEqual(path["engulf"], bars[-1].end.timestamp())
            self.assertNotIn("engulf", daily.sequence(bars[:-1], 100 - 2 * sign, sign))

    def test_sweep_only_and_peak_not_yet_known(self):
        path = daily.sequence(list(candles())[2:], 98, 1)
        self.assertEqual(list(path), ["sweep"])
        self.assertIsNone(daily.last_peak([1, 2, 3, 1]))
        self.assertIsNone(daily.last_peak([1, 2, 3, 3, 1]))

    def test_no_look_through_missing_candle(self):
        bars = list(candles())
        del bars[7]
        self.assertEqual(tuple(daily.sequence(bars, 98, 1)), daily.STAGES[:3])

    def test_no_gap_or_break_or_engulf(self):
        for i, candle, absent in [(7, (105, 107, 101, 106), "gap"),
                                  (6, (99, 106, 99, 103), "break"),
                                  (9, (104, 107, 102, 106), "engulf")]:
            bars = list(candles(M15[:i] + [candle] + M15[i+1:]))
            # The seventh candle cannot substitute for a failed crossing in this prefix.
            self.assertNotIn(absent, daily.sequence(bars[:i+1], 98, 1))

    def test_stale_or_invalidated_gap_cannot_return(self):
        for late in [[(105, 107, 104, 106)] * 8, [(105, 106, 99, 100)]]:
            bars = list(candles(M15[:8] + late + M15[8:]))
            self.assertNotIn("engulf", daily.sequence(bars, 98, 1))

    def test_weekend_dst_and_no_holiday_guess(self):
        monday = datetime(2025, 3, 10, tzinfo=UTC)
        self.assertEqual(daily.prior_weekday(monday).day, 7)
        self.assertEqual(daily.offset(monday).total_seconds(), 10800)
        self.assertEqual(daily.offset(daily.prior_weekday(monday)).total_seconds(), 7200)
        self.assertEqual(daily.prior_weekday(datetime(2025, 12, 26)).day, 25)

    def test_prior_daily_bar_alignment_and_incomplete_decision_day(self):
        # Friday broker-local 01:00 is Thursday 23:00 UTC in winter.
        first = DAY - timedelta(days=3, hours=1)
        friday = [Bar(first + i*MINUTE, first + (i+1)*MINUTE, 100, 102, 98, 101, .1, 10)
                  for i in range(1380)]
        bucket = datetime(2025, 1, 3)
        start = first - timedelta(hours=1)
        ref = {start: (1380, 100, 102, 98, 101)}
        self.assertEqual(daily.verify_day(bucket, friday, ref), ("verified", start))
        self.assertEqual(daily.verify_day(bucket, friday[6:], ref)[0], "incomplete")
        self.assertEqual(daily.verify_day(bucket, friday[1:], ref)[0], "daily_mismatch")
        self.assertEqual(daily.verify_day(bucket, friday, {})[0], "no_accepted_reference")
        summary, _ = daily.scan(friday + list(candles(length=1)), ref, {start}, set())
        self.assertEqual(summary["usable_days"], 1)
        self.assertEqual(summary["native_audit_overlap"], 1)
        self.assertFalse(summary["outcomes_opened"])
        self.assertEqual(summary["decision"], "INSUFFICIENT_CAPACITY")


class ForecastTests(unittest.TestCase):
    def test_atr_replay_not_review_features(self):
        prices = [(100, 101, 99, 100)]*22 + [(100, 100.5, 98, 99.5),
                                             (99.5, 104, 99.4, 103),
                                             (103, 104, 102, 103), (102, 104, 101, 103)]
        n = len(prices)
        tags = np.zeros((n, 2, 4), int)
        tags[-1, 0, 1] = STAGES.index("CONFIRMED")
        data = dict(ohlc=np.array(prices), time_utc_s=300*np.arange(1, n+1),
                    roles=np.ones((n, 1), int), tags=tags)
        event = study.replay(data, .01)
        self.assertEqual(event["index"].tolist(), [n-1])
        self.assertEqual(event["x"][0, 0], 1)
        tags[-1, 0, 1] = 0
        with self.assertRaisesRegex(ValueError, "replay"):
            study.replay(data, .01)

    def test_spacing_before_censoring_cross_side_and_ties(self):
        t = np.array([100, 900, 3700, 7300, 7300, 7400])
        kept = study.reserve(t, np.full((len(t), 1), 3))
        self.assertEqual(kept[:, 0].tolist(), [3, 0, 3, 0, 0, 3])
        e = dict(x=np.ones((6, len(study.PLUS))), roles=kept, time=t)
        summary, rows = study.evaluate(e, kept, None, np.arange(6) != 0, np.array(["gap"]*6))
        self.assertEqual(summary["missing"], {"gap": 1})
        self.assertEqual(summary["evaluable"], 2)
        self.assertFalse(summary["ml_training_performed"])
        self.assertFalse(rows)
        with self.assertRaisesRegex(ValueError, "repeated"):
            study.reserve(t, np.hstack([kept, kept]))

    def test_check_reference_timestamp_and_embargo(self):
        t = np.arange(2)
        roles = np.array([[0], [1]])
        data = dict(time_utc_s=t, ohlc=np.ones((2, 4)), roles=roles)
        study.join_check(data, t, np.ones(2), np.ones((2, 1)))
        for arrays in [(t[::-1], np.ones(2), roles), (t, np.zeros(2), roles),
                       (t, np.ones(2), roles*2)]:
            with self.assertRaises(ValueError):
                study.join_check(data, *arrays)

    def test_validation_targets_cannot_change_predictions(self):
        rng = np.random.default_rng(8)
        x = rng.normal(size=(160, len(study.PLUS)))
        x[:, 0] = np.sign(x[:, 0])
        roles = np.repeat([1, 2, 3], [100, 20, 40])
        y = rng.normal(size=(len(x), 3))
        pred, shifts = study.train_fold(x, y, roles)
        y[roles == 3] = np.nan
        same, again = study.train_fold(x, y, roles)
        self.assertEqual(shifts, again)
        for k in pred:
            np.testing.assert_array_equal(pred[k], same[k])
        for k in study.METHODS:
            self.assertTrue(((pred[k] >= 0) & (pred[k] <= 1)).all())
            self.assertTrue((pred[k + "_size"][:, 1:] >= 0).all())
        with self.assertRaisesRegex(ValueError, "unordered"):
            study.train_fold(x, y, roles[::-1])

    def test_native_sign_and_flat_scoring(self):
        y = np.array([[-1., 2, 4], [0., 1, 1]])
        side = np.array([-1., 1.])
        aligned = study.reflect(y, side)
        np.testing.assert_array_equal(aligned[0], [1, 4, 2])
        np.testing.assert_array_equal(study.reflect(aligned, side), y)
        rows = dict(answer=y, side=side, momentum=-side, trailing=y)
        for k in study.METHODS:
            rows[k] = np.array([1., 0.])
            rows[k+"_size"] = y
        score = study.measures(rows)
        self.assertEqual(score["flat"], 1)
        self.assertEqual(score["plus"]["hit"], .5)
        self.assertEqual(score["plus"]["brier"], 0)
        self.assertEqual(score["momentum_hit"], 0)

    def test_weekly_pairing_and_block_gate(self):
        rows = dict(side=np.ones(200), answer=np.ones((200, 3)), fold=np.repeat(np.arange(1, 21), 10),
                    plus=np.ones(200), basic=np.full(200, .5), frequency=np.full(200, .5))
        weeks = np.arange(200)//5
        self.assertEqual(study.paired(rows, weeks)["basic"]["ci95"], [.25, .25])
        rows["basic"][:100] = 1
        self.assertFalse(study.paired(rows, weeks)["basic"]["passed"])

    def test_complete_expanding_validation_keeps_every_scored_row_once(self):
        rng = np.random.default_rng(51)
        n = 480
        x = rng.normal(size=(n, len(study.PLUS)))
        x[:, 0] = np.tile([1., -1.], n // 2)
        t = 86400 * np.arange(1, n + 1)
        roles = np.zeros((n, 20), int)
        for i in range(20):
            start = 280 + 10*i
            roles[:start-10, i] = 1
            roles[start-10:start, i] = 2
            roles[start:start+10, i] = 3
        y = rng.normal(size=(n, 3))
        valid = np.arange(n) % 17 != 0
        y[~valid] = np.nan
        events = dict(x=x, time=t, roles=roles, trailing=np.zeros_like(y))
        args = (events, study.reserve(t, roles), y, valid, np.where(valid, "COMPLETE", "gap"))
        result, rows = study.evaluate(*args)
        self.assertEqual(result["spaced"], 200)
        self.assertEqual(result["evaluable"] + result["missing"]["gap"], 200)
        self.assertEqual(len(result["folds"]), 20)
        np.testing.assert_array_equal(rows["time"], t[280:][valid[280:]])
        self.assertTrue(all(np.isfinite(arr).all() for arr in rows.values()))
        # Preserve the total while separately failing the side and week gates.
        x[:, 0] = 1
        self.assertFalse(study.evaluate(*args)[0]["ml_training_performed"])
        x[:, 0] = np.tile([1., -1.], n // 2)
        events["time"] = t // 24
        self.assertFalse(study.evaluate(*args)[0]["ml_training_performed"])

    def test_weekly_interval_must_exclude_zero(self):
        rows = dict(side=np.ones(200), answer=np.ones((200, 3)), fold=np.repeat(np.arange(1, 21), 10),
                    plus=np.ones(200), basic=np.full(200, .8), frequency=np.full(200, .5))
        rows["plus"][:5] = 0
        result = study.paired(rows, np.arange(200)//5)
        self.assertTrue(result["frequency"]["passed"])
        self.assertGreater(result["basic"]["mean"], 0)
        self.assertLess(result["basic"]["ci95"][0], 0)
        self.assertFalse(result["basic"]["passed"])

    def test_pinned_archives_and_no_overwrite(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / study.FORECAST
            source.mkdir(parents=True)
            (source / "manifest.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "unexpected forecast"):
                study.answers(root, {}, {}, [])
            (root / cli.OUTPUT).mkdir(parents=True)
            with self.assertRaises(FileExistsError):
                cli.run(root)

    def test_cli_round_trip_inspect_and_tamper(self):
        with TemporaryDirectory() as tmp, patch.object(study, "inputs") as inputs, \
                patch.object(cli, "source_chunks") as chunks, patch.object(study, "replay") as replay, \
                patch.object(study, "answers", return_value=()), patch.object(study, "evaluate") as ev, \
                patch.object(daily, "feasibility") as check:
            root = Path(tmp)
            inputs.return_value = {}, dict(time_utc_s=np.array([1]), roles=np.array([[1]]), ohlc=[1])
            chunks.return_value = [(None, {"symbol_specification": {"tick_size": .01}})]
            replay.return_value = dict(index=[0], time=np.array([1]), roles=np.array([[1]]))
            check.return_value = dict(outcomes_opened=False, ml_training_performed=False), {}
            ev.return_value = dict(ml_training_performed=False), {}
            result = cli.run(root)
            self.assertEqual(cli.inspect(root / cli.OUTPUT), result)
            self.assertEqual(inputs.call_count, 1)
            (root / cli.OUTPUT / "predictions.npz").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "changed study file"):
                cli.inspect(root / cli.OUTPUT)
