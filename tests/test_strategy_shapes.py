"""P1 Batch 1: historical inputs and review tags, no training or execution."""

import importlib.util
import json
import unittest
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np

from trading_app.decision_episodes import shape_dataset as dataset
from trading_app.decision_episodes.chart_features import MINUTE, Bar, ChartState
from trading_app.decision_episodes.shape_review import cases, render
from trading_app.decision_episodes.strategy_shapes import (
    EVENT_FIELDS, STAGES, UNGATED, Level, Levels, ShapeStream, Side, describe,
)

T = datetime(2024, 1, 1, tzinfo=UTC)
NOW = int(T.timestamp())
FOLDS = [{"FIT": ["2024-01-01T00:00:00+00:00", "2024-01-05T00:00:00+00:00"],
          "CALIBRATION": ["2024-01-06T00:00:00+00:00", "2024-01-10T00:00:00+00:00"],
          "VALIDATION": ["2024-01-11T00:00:00+00:00", "2024-01-15T00:00:00+00:00"]}]


def bar(index, ohlc=(100, 101, 99, 100), minutes=5, sign=1, multiple=1):
    start = T + index * minutes * MINUTE
    o, h, low, c = ohlc
    if sign < 0:
        o, h, low, c = 200 - o, 200 - low, 200 - h, 200 - c
    return Bar(start, start + minutes * MINUTE, o*multiple, h*multiple, low*multiple,
               c*multiple, .05, 10)


def minutes(n):
    return [bar(i, minutes=1) for i in range(n)]


def track(prices, sign=1, resistance=None, support=None):
    side = Side(sign)
    past = [bar(i, sign=sign) for i in range(-22, 0)]
    rows = []
    for i, price in enumerate(prices):
        b = bar(i, price, sign=sign)
        rows.append(side.step(b, past, 2., resistance, support))
        past.append(b)
    return rows


SWEEP = (100, 100.5, 98, 99.5)
SHIFT = (99.5, 104, 99.4, 103)
GAP = (103, 104, 102, 103)
RETURN = (102, 104, 101, 103)


class ShapeTests(unittest.TestCase):
    def test_breakout_needs_later_retest_and_holds_frozen_level(self):
        side = Side(1)
        past = [bar(i) for i in range(-22, 0)]
        a = bar(0, (100, 104, 99, 103))
        _, stages, _ = side.step(a, past, 2., Level(101, 3, 7, True), None)
        self.assertEqual(stages[0], "FORMING")
        b = bar(1, (102, 103, 101, 102.5))
        x, stages, trace = side.step(b, past + [a], 4., Level(108, 1, 4, True), None)
        self.assertEqual(stages[0], "CONFIRMED")
        self.assertEqual(trace[0][1], 101)
        self.assertEqual(x["break_prior_visits"], 3)

    def test_retest_failure_expiry_and_mirror(self):
        start = (100, 104, 99, 103)
        for sign in (1, -1):
            level = Level(100+sign, 1, 5, True)
            failed = track([start, (103, 104, 99, 100)], sign, level)
            self.assertEqual(failed[1][1][0], "FAILED")
            late = track([start] + [(103, 104, 102, 103)] * 7, sign, level)
            self.assertEqual(late[-1][1][0], "EXPIRED")

    def test_single_sweep_shared_but_returns_differ(self):
        for sign in (1, -1):
            rows = track([SWEEP, SHIFT, GAP, RETURN, (100, 104, 99.5, 102)], sign)
            self.assertEqual(rows[1][1][1:3], ["FORMING", "FORMING"])
            self.assertEqual(rows[1][2][1][-1], 0)
            self.assertEqual(rows[1][2][2][-1], NOW + 600)
            self.assertEqual(rows[2][2][1][-1], NOW + 900)
            self.assertEqual(rows[2][0]["gap_fill"], 0)
            self.assertAlmostEqual(rows[3][0]["gap_fill"], 2/3)
            self.assertEqual(rows[3][1][1:3], ["CONFIRMED", "FORMING"])
            self.assertEqual(rows[4][1][1:3], ["ABSENT", "CONFIRMED"])
            self.assertEqual(rows[4][2][2][0], rows[3][2][1][0])

    def test_clearance_measured_even_without_perfect_pattern(self):
        x, tags, _ = track([SWEEP, SHIFT, (103, 104, 100.4, 103)])[-1]
        self.assertEqual(tags[1], "FAILED")
        self.assertAlmostEqual(x["gap_separation_atr"], -.05)
        self.assertAlmostEqual(x["three_bar_clearance_atr"], -.05)
        self.assertEqual(tags[2], "RETEST")

    def test_different_recovery_speeds_and_no_reclaim(self):
        dip = (100, 101, 98, 98.5)
        rows = track([dip, dip, SWEEP])
        self.assertEqual(rows[2][0]["recovery_bars"], 2)
        self.assertEqual(track([dip]*4)[-1][1][1:3], ["EXPIRED", "EXPIRED"])
        self.assertEqual(track([SWEEP, dip])[-1][1][1:3], ["FAILED", "FAILED"])

    def test_third_touch_and_no_duplicate_while_lingering(self):
        candle = (100, 102, 99, 101)
        for sign in (1, -1):
            for visits, left, expected in ((2, True, "CONFIRMED"), (1, True, "ABSENT"),
                                           (2, False, "ABSENT")):
                level = Level(100-sign, visits, 4, left)
                rows = track([candle] * 3, sign, support=level)
                self.assertEqual(rows[0][1][3], expected)
                self.assertEqual(rows[1][1][3], "ABSENT")

    def test_confirmed_m15_pivots_need_right_bars_and_departure(self):
        chart, levels = ChartState(.01), Levels()
        for i in range(33):
            low = 96 if i in (22, 30) else 99
            chart.push(bar(i, (100, 101, low, 100), 15))
            levels.update(chart)
            level = levels.nearest(chart, "LOW", 100)
            if i < 24:
                self.assertIsNone(level)
            elif i < 32:
                self.assertEqual(level.visits, 1)
        self.assertEqual(level, Level(96, 2, 3, True))

    def test_scale_invariance_of_chart_geometry(self):
        charts = [ChartState(.01), ChartState(.1)]
        for i in range(24):
            for chart, multiple in zip(charts, (1, 10), strict=True):
                chart.push(bar(i, (100, 102, 99, 101), multiple=multiple))
        np.testing.assert_allclose(describe(charts[0]), describe(charts[1]), equal_nan=True)

    def test_prefix_invariance_and_frame_closes(self):
        before = minutes(125)
        a, _ = dataset._extract(before, .01, 25, FOLDS)
        b, _ = dataset._extract(before + [bar(i, SHIFT, 1) for i in range(125, 150)],
                                .01, 30, FOLDS)
        for k in a:
            np.testing.assert_equal(a[k], b[k][:25])
        self.assertEqual(a["frame_end"][-1].tolist(), [NOW+7500]*2 + [NOW+7200]*3)

    def test_gap_resets_history_and_incomplete_buckets(self):
        stream = ShapeStream(.01)
        for b in minutes(122):
            stream.push(b)
        outputs = [stream.push(bar(i, minutes=1)) for i in range(123, 130)]
        self.assertTrue(all(v is None for v in outputs[:-1]))
        self.assertEqual(outputs[-1][2][-3:], [0, 0, 0])
        self.assertEqual(outputs[-1][-2], [[STAGES.index("UNKNOWN")]*4]*2)
        with self.assertRaisesRegex(ValueError, "unordered"):
            stream.push(bar(129, minutes=1))


class ArchiveTests(unittest.TestCase):
    def test_boundary_lookback_and_embargo(self):
        times = NOW + np.array([0, 86400, 4*86400 - 14400, 6*86400, 11*86400])
        self.assertEqual(dataset._roles(times, FOLDS).ravel().tolist(), [0, 1, 0, 2, 3])

    def test_bad_timestamps_and_roles(self):
        for key, expected in (("roles", "role"), ("frame_end", "context"),
                              ("trace", "timing")):
            data, _ = dataset._extract(minutes(120), .01, 24, FOLDS)
            data[key][0].fill(1)
            with self.assertRaisesRegex(ValueError, expected):
                dataset._validate(data, FOLDS, NOW+7200)

    def test_only_independent_measurements_in_recognition_file(self):
        self.assertFalse(set(dataset.INPUTS) & set(dataset.REVIEW))
        self.assertFalse(set(UNGATED) & set(EVENT_FIELDS))
        self.assertIn("trigger_tick_ratio", EVENT_FIELDS)
        self.assertNotIn("trigger_tick_ratio", UNGATED)
        self.assertNotIn("tags", dataset.CONTRACT["learning_inputs"])

    def test_review_sampling_never_reads_a_validation_example(self):
        data, _ = dataset._extract(minutes(400), .01, 80, FOLDS)
        data["tags"][:, :, :] = STAGES.index("CONFIRMED")
        data["trace"][:, :, :, -1] = NOW
        data["event_fields"][:, :, :] = 2
        data["roles"][:, 0] = 3
        self.assertFalse(list(cases(data)))
        data["roles"][5:, 0] = 1
        self.assertEqual([i for _, _, _, i in cases(data)], list(range(64, 72)))

    @unittest.skipUnless(importlib.util.find_spec("matplotlib"), "optional reports dependency")
    def test_chart_export_requires_every_cell_and_refuses_overwrite(self):
        data, _ = dataset._extract(minutes(400), .01, 80, FOLDS)
        data["roles"][:, 0] = 1
        data["tags"].fill(STAGES.index("CONFIRMED"))
        data["event_fields"].fill(2)
        for trace, stamp in zip(data["trace"], data["time_utc_s"], strict=True):
            trace[:] = (stamp - 900, 100, 99, 100, stamp - 300)
        with TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "incomplete example"):
                render(Path(tmp), "test", data)
            data["tags"][::4, 0, :] = STAGES.index("FAILED")
            image = render(Path(tmp), "test", data)
            index = json.loads(image.with_name("examples.json").read_text())
            self.assertEqual(index["image_sha256"], dataset.file_hash(image))
            self.assertEqual(len({item["row"] for item in index["examples"]}), 12)
            with self.assertRaises(FileExistsError):
                render(Path(tmp), "test", data)

    def test_shift_requires_fresh_close_across_the_old_boundary(self):
        outside = (100, 104, 98, 102)
        rows = track([outside, SHIFT, GAP])
        self.assertEqual(rows[-1][1][1:3], ["FORMING", "FORMING"])
        self.assertEqual(rows[-1][2][2][-1], 0)

    def test_measurements_do_not_encode_retest_tag_by_presence(self):
        b = bar(0, (100, 101, 99, 100.5))
        past = [bar(i) for i in range(-22, 0)]
        a, c = Side(1), Side(1)
        a.step(bar(-1, (100, 104, 99, 103)), past[:-1], 2, Level(101, 2, 4, True), None)
        x, tags, _ = a.step(b, past, 2, None, None)
        y, other, _ = c.step(b, past, 2, None, None)
        self.assertNotEqual(tags[0], other[0])
        np.testing.assert_equal([x[k] for k in UNGATED], [y[k] for k in UNGATED])

    def test_pinned_parent_before_prices_and_path_constraints(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            for name in ("", "../unsafe", "NUL"):
                with self.assertRaises(ValueError):
                    dataset.dataset_path(root, name)
            with patch.object(dataset, "load_protocol", return_value={"protocol_sha256": "wrong"}), \
                    patch.object(dataset, "source_chunks") as source:
                with self.assertRaisesRegex(ValueError, "not the pinned"):
                    dataset.build(root, "test")
                source.assert_not_called()

    def test_publish_recheck_and_refuse_overwrite(self):
        p = dict(folds=FOLDS, specification={"cutoff_exclusive": "2024-02-01T00:00:00+00:00"},
                 binding={"capacity_counts": {"m1_timestamps": 150}})
        chunks = [(None, {"symbol_specification": {"tick_size": .01}})]
        with TemporaryDirectory() as temp, patch.object(dataset, "_protocol", return_value=p), \
                patch.object(dataset, "source_chunks", return_value=chunks), \
                patch.object(dataset, "iter_bars", return_value=minutes(150)), \
                patch.object(dataset, "CHECKPOINTS", 30):
            root = Path(temp)
            report = dataset.build(root, "test")
            self.assertEqual(report, dataset.inspect(root, "test")[0])
            self.assertEqual(report["checkpoints"], 30)
            self.assertFalse(report["model_ready"])
            with self.assertRaises(FileExistsError):
                dataset.build(root, "test")
            folder = dataset.dataset_path(root, "test")
            with np.load(folder / "features.npz", allow_pickle=False) as a:
                self.assertEqual(set(a.files), set(dataset.INPUTS))
            with (folder / "features.npz").open("ab") as f:
                f.write(b"damaged")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                dataset.inspect(root, "test")
            m = json.loads((folder / "manifest.json").read_text())
            self.assertFalse(m["outcomes_opened"])
