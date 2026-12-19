"""O2 synthetic tests. No broker connection, local market files or P2 required."""

import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np

from trading_app.decision_episodes import rejection_forecast as o2
from trading_app.decision_episodes import sweep_forecast as study
from trading_app.decision_episodes.chart_features import Bar
from trading_app.decision_episodes.strategy_shapes import EVENT_FIELDS, STAGES
from trading_app.services import rejection_outcomes as cli

START = datetime(2025, 1, 6, tzinfo=UTC)


def candle(i, values, sign=1):
    start = START + i * o2.M5
    o, h, low, c = values
    if sign < 0:
        o, h, low, c = 200-o, 200-low, 200-h, 200-c
    return Bar(start, start+o2.M5, o, h, low, c, 0, 0)


def history(sign=1, turns=(22, 30), n=33):
    for i in range(n*3):
        yield candle(i, (100, 101, 96 if i//3 in turns else 99, 100), sign)


def ready(sign=1, **kwargs):
    stream = o2.RejectionStream(.01)
    for b in history(sign, **kwargs):
        stream.push(b)
    return stream


def archive():
    candles = list(history()) + [candle(99, (97, 100, 96, 99))]
    n = len(candles)
    tags = np.zeros((n, 2, 4))
    trace = np.zeros((n, 2, 4, 5))
    fields = np.full((n, 2, len(EVENT_FIELDS)), np.nan)
    t = np.array([int(b.end.timestamp()) for b in candles])
    tags[-1, 0, 3] = STAGES.index("CONFIRMED")
    trace[-1, 0, 3, :2] = t[-1], 96
    fields[-1, 0, EVENT_FIELDS.index("touch_prior_visits")] = 2
    return dict(ohlc=np.array([[b.open, b.high, b.low, b.close] for b in candles]),
                time_utc_s=t, roles=np.ones((n, 1)), tags=tags, trace=trace, event_fields=fields)


def example():
    rng = np.random.default_rng(5)
    n = 500
    times = 86400 * np.arange(1, n+1)
    x = rng.normal(size=(n, len(o2.COLUMNS)))
    x[:, 0] = np.tile([1., -1.], n//2)
    visits = np.where(np.arange(n) % 3 == 0, 3, 2)
    x[:, 5] = visits == 2
    roles = np.zeros((n, 20), dtype=int)
    for i in range(20):
        start = 300 + i * 10
        roles[:start-20, i] = 1
        roles[start-20:start, i] = 2
        roles[start:start+10, i] = 3
    data = dict(index=np.arange(n), time=times, x=x, roles=roles, visits=visits, origin=times,
                level=np.ones(n), trailing=np.zeros((n, 3)))
    valid = np.arange(n) % 13 != 0
    y = rng.normal(size=(n, 3))
    y[:, 1:] = np.abs(y[:, 1:]) + np.abs(y[:, :1])
    y[~valid] = np.nan
    return data, (y, valid, np.where(valid, "COMPLETE", "gap"))


class ReplayTests(unittest.TestCase):
    def test_third_visit_and_mirrored_geometry(self):
        values = []
        for sign in (1, -1):
            stream = ready(sign)
            x, trailing, event = stream.push(candle(99, (97, 100, 96, 99), sign))[0]
            self.assertEqual(event.visits, 2)
            self.assertEqual(x[0], sign)
            fields = dict(zip(o2.COLUMNS, x, strict=True))
            self.assertEqual(fields["third_visit"], 1)
            self.assertEqual(fields["spacing_m15"], 3)
            self.assertEqual(fields["breach"], 0)
            self.assertEqual(fields["delay_m5"], 0)
            self.assertGreater(fields["last_bounce"], 0)
            self.assertEqual(trailing[0], 0)
            values.append(x[1:])
        np.testing.assert_allclose(*values)

    def test_fourth_visit_not_third(self):
        stream = ready(turns=(22, 26, 30))
        x, _, event = stream.push(candle(99, (97, 100, 96, 99)))[0]
        self.assertEqual(event.visits, 3)
        self.assertFalse(x[o2.COLUMNS.index("third_visit")])

    def test_one_previous_visit_is_ineligible(self):
        stream = ready(turns=(30,))
        self.assertEqual(stream.push(candle(99, (97, 100, 96, 99))), [])

    def test_new_m15_close_cannot_qualify_touch_at_its_own_open(self):
        stream = ready(n=32)
        for i in (96, 97):
            stream.push(candle(i, (100, 101, 99, 100)))
        self.assertEqual(stream.push(candle(98, (97, 100, 96.2, 99))), [])
        self.assertEqual(len(stream.push(candle(99, (97, 100, 96, 99)))), 1)

    def test_delayed_confirmation_keeps_original_features(self):
        stream = ready()
        for i in (99, 100):
            stream.push(candle(i, (100, 101, 99, 100)))
        self.assertEqual(stream.push(candle(101, (99, 100, 95.7, 96))), [])
        # A new M15 has just closed; destroy the level memory to prove no reselection.
        stream.levels = o2.Levels()
        self.assertEqual(stream.push(candle(102, (96, 97, 95.4, 96))), [])
        x, _, e = stream.push(candle(103, (96, 99, 96, 98)))[0]
        fields = dict(zip(o2.COLUMNS, x, strict=True))
        self.assertEqual(fields["delay_m5"], 2)
        self.assertAlmostEqual(fields["contact_wick"], .3/e.v)
        self.assertAlmostEqual(fields["breach"], .6/e.v)
        self.assertAlmostEqual(fields["close_clearance"], 2/e.v)

    def test_gap_interrupts_pending_rejection(self):
        stream = ready()
        stream.push(candle(99, (99, 100, 96, 96)))
        self.assertEqual(stream.push(candle(101, (96, 99, 96, 98))), [])
        self.assertFalse(stream.m15.bars)

    def test_parity_is_required_not_a_feature_source(self):
        data = archive()
        event = o2.replay(data, .01)
        self.assertEqual(event["index"].tolist(), [99])
        data["event_fields"][:, :, 0] = 123
        np.testing.assert_array_equal(event["x"], o2.replay(data, .01)["x"])
        data["trace"][-1, 0, 3, 1] += 1
        with self.assertRaisesRegex(ValueError, "history mismatch"):
            o2.replay(data, .01)
        data["tags"][-1, 0, 3] = 0
        with self.assertRaisesRegex(ValueError, "confirmation replay"):
            o2.replay(data, .01)

    def test_bounce_change_uses_only_two_confirmation_closes(self):
        stream = o2.RejectionStream(.01)
        for i, bar in enumerate(history()):
            if i in (31*3+2, 32*3+2):
                bar = candle(i, (100, 103, 99, 102))
            stream.push(bar)
        x, _, _ = stream.push(candle(99, (97, 100, 96, 99)))[0]
        fields = dict(zip(o2.COLUMNS, x, strict=True))
        self.assertAlmostEqual(fields["last_bounce"], 6 / ((2*16 + 5*2 + 4*2) / 20))
        self.assertAlmostEqual(fields["bounce_change"], fields["last_bounce"] - 4 / 2.15)


class TrainingTests(unittest.TestCase):
    def test_plus_uses_final_column_and_no_validation_targets(self):
        rng = np.random.default_rng(9)
        x = np.ones((200, len(o2.COLUMNS)))
        x[:, -1] = np.arange(200) % 2
        y = rng.normal(size=(200, 3))
        y[:, 0] = 2 * x[:, -1] - 1
        roles = np.repeat([1, 2, 3], [140, 20, 40])
        pred, _ = study.train_fold(x, y, roles)
        self.assertGreater(np.ptp(pred["plus"]), .5)
        self.assertEqual(np.ptp(pred["basic"]), 0)
        y[roles == 3] = np.nan
        after, _ = study.train_fold(x, y, roles)
        for key, expected in pred.items():
            np.testing.assert_array_equal(expected, after[key])

    def test_mismatched_design_refused(self):
        data, args = example()
        data["x"] = data["x"][:, :-1]
        with self.assertRaisesRegex(ValueError, "columns"):
            o2.compare(data, data["roles"], *args)

    def test_chronological_match_spacing_and_subgroups(self):
        data, args = example()
        roles = study.reserve(data["time"], data["roles"])
        report, rows = o2.compare(data, roles, *args)
        self.assertNotIn("overlapping_s03", report)
        self.assertEqual(len(report["folds"]), 20)
        self.assertEqual(report["evaluable"] + report["missing"]["gap"], 200)
        self.assertEqual(sum(report["groups"][k]["n"] for k in ("later", "third")),
                         report["evaluable"])
        np.testing.assert_array_equal(rows["visits"] == 2, rows["x"][:, 5])
        np.testing.assert_array_equal(rows["time"], data["time"][300:][args[1][300:]])

    def test_too_few_stops_without_fitting(self):
        data, args = example()
        with patch.object(study, "train_fold", side_effect=AssertionError):
            result, rows = o2.compare(data, np.zeros_like(data["roles"]), *args)
        self.assertEqual(result["decision"], "INSUFFICIENT_CAPACITY")
        self.assertFalse(rows)

    def test_atomic_artifact_read_only_inspection_and_refusal(self):
        events, args = example()
        with TemporaryDirectory() as tmp, patch.object(study, "inputs", return_value=({}, archive())), \
                patch.object(cli, "source_chunks", return_value=[
                    (None, {"symbol_specification": {"tick_size": .01}})]), \
                patch.object(o2, "replay", return_value=events), \
                patch.object(study, "answers", return_value=args) as answers:
            root = Path(tmp)
            report = cli.run(root)
            self.assertEqual(cli.inspect(root / cli.OUTPUT), report)
            self.assertFalse(any(report["flags"].values()))
            with self.assertRaises(FileExistsError):
                cli.run(root)
            self.assertEqual(answers.call_count, 1)
            (root / cli.OUTPUT / "predictions.npz").write_bytes(b"corrupt")
            with self.assertRaisesRegex(ValueError, "changed O2 file"):
                cli.inspect(root / cli.OUTPUT)
