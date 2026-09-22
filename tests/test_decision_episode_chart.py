"""Hand-checkable causal charts and a full synthetic offline persistence build."""

import gzip
import io
import json
import math
from contextlib import redirect_stderr, redirect_stdout
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from trading_app.decision_episodes.artifacts import bind_capacity_evidence, write_protocol
from trading_app.decision_episodes.chart_dataset import (
    FLAGS, STATUS, build_chart_dataset, file_hash, inspect_chart_dataset, iter_bars, source_chunks,
)
from trading_app.decision_episodes.chart_features import (
    Bar, ChartState, FrameAggregator, GraphFeatureStream, MINUTE, Pivot, _slope,
)
from trading_app.decision_episodes.protocol import build_protocol, content_hash
from trading_app.services.decision_episode_chart_dataset import main
from test_decision_episode_build_protocol import fixture, write_json

START = datetime(2024, 1, 2, tzinfo=UTC)


def bar(i, close=100.0, high=None, low=None, open_=None):
    return Bar(START + i * MINUTE, START + (i + 1) * MINUTE,
               close if open_ is None else open_, close + 1 if high is None else high,
               close - 1 if low is None else low, close, 0.1, 10)


class ChartMathTests(TestCase):
    def state(self, bars):
        state = ChartState(0.01)
        for b in bars:
            state.push(b)
        return state

    def test_complete_bucket_ohlc_and_volume(self):
        agg = FrameAggregator(5)
        for i in range(4):
            self.assertIsNone(agg.push(bar(i, 100 + i)))
        b = agg.push(bar(4, 104))
        self.assertEqual((b.open, b.high, b.low, b.close, b.tick_volume), (100, 105, 99, 104, 50))
        self.assertEqual(b.end, START + 5 * MINUTE)

    def test_incomplete_bucket_not_synthesized(self):
        agg = FrameAggregator(5)
        for i in (0, 1, 3, 4):
            self.assertIsNone(agg.push(bar(i)))
        for i in range(5, 9):
            self.assertIsNone(agg.push(bar(i)))
        self.assertIsNotNone(agg.push(bar(9)))

    def test_pivot_is_delayed_and_ties_are_not_pivots(self):
        state = ChartState(0.01)
        for i, h in enumerate((101, 102, 105, 103)):
            state.push(bar(i, high=h))
        self.assertEqual(len(state.pivots[2, "HIGH"]), 0)
        state.push(bar(4, high=102))
        p = state.pivots[2, "HIGH"][-1]
        self.assertEqual(p.price, 105)
        self.assertEqual(p.pivot_at, (START + 3 * MINUTE).isoformat())
        self.assertEqual(p.available_at, (START + 5 * MINUTE).isoformat())
        tied = self.state([bar(i, high=h) for i, h in enumerate((101, 105, 105, 102, 101))])
        self.assertFalse(tied.pivots[2, "HIGH"])

    def test_raw_atr_scale_and_bollinger_hand_calculation(self):
        s = self.state([bar(i, 100 + i) for i in range(61)])
        v = s.snapshot()["values"]
        self.assertAlmostEqual(v["atr20"], 2)
        self.assertAlmostEqual(v["V"], 2)
        self.assertAlmostEqual(v["sma20"], 150.5)
        self.assertAlmostEqual(v["sma60"], 130.5)
        self.assertAlmostEqual(v["ema20"], 150.5)
        self.assertAlmostEqual(v["ema60"], 130.5)
        self.assertAlmostEqual(v["efficiency_60"], 1)
        self.assertAlmostEqual(v["return_20"], 20 / 140)
        self.assertAlmostEqual(v["bollinger_width_V"], 2 * math.sqrt(33.25))
        self.assertEqual(v["rsi14"], 100)
        self.assertEqual(v["prior20_high"], 160)  # excludes current high=161
        self.assertEqual(v["prior20_low"], 139)

    def test_rsi_wilder_update(self):
        s = self.state([bar(i, 100 + i) for i in range(15)])
        s.push(bar(15, 112))  # 14 one-unit gains, then one two-unit loss
        self.assertAlmostEqual(s.rsi, 100 * 13 / 15)

    def test_flat_and_warmup_are_explicit(self):
        s = self.state([bar(i, high=100, low=100) for i in range(61)])
        snapshot = s.snapshot()
        self.assertEqual(snapshot["values"]["rsi14"], 50)
        self.assertEqual(snapshot["values"]["V"], 0.1)
        for key in ("efficiency_5", "bollinger_position", "body_fraction", "expansion"):
            self.assertIsNone(snapshot["values"][key])
            self.assertIn(key, snapshot["missing_fields"])
        warm = self.state([bar(0)]).snapshot()
        self.assertIsNone(warm["values"]["rsi14"])
        self.assertIsNone(warm["values"]["V"])
        json.dumps(warm, allow_nan=False)

    def test_gap_resets_instead_of_bridging_unknown_minutes(self):
        s = self.state([bar(i, 100 + i) for i in range(65)])
        s.push(bar(70))
        self.assertEqual(s.gap_resets, 1)
        self.assertIsNone(s.snapshot()["values"]["ema20"])
        self.assertFalse(s.pivots[2, "HIGH"])

    def test_ols_descending_channel_hand_calculation(self):
        points = [Pivot("HIGH", i, 110 - 2 * i, "", "", None) for i in (1, 3, 5)]
        self.assertEqual(_slope(points), (-2, 110))
        s = self.state([bar(i) for i in range(25)])
        s.pivots[2, "HIGH"].extend(points)
        s.pivots[2, "LOW"].extend([Pivot("LOW", i, 100 - 2 * i, "", "", None) for i in (2, 4, 6)])
        result = s.snapshot()["values"]
        self.assertEqual(result["k2_structure"], "DOWN")
        self.assertEqual(result["k2_channel"]["width"], 10)

    def test_up_down_mirroring_and_divergence(self):
        s = self.state([bar(i) for i in range(25)])
        for kind, prices, rsis in (("HIGH", (102, 104), (70, 60)), ("LOW", (98, 100), (30, 40))):
            s.pivots[2, kind].extend(Pivot(kind, i, price, "", "", rsi) for i, price, rsi in zip((1, 5), prices, rsis))
        v = s.snapshot()["values"]
        self.assertEqual(v["k2_structure"], "UP")
        self.assertTrue(v["k2_high_rsi_divergence"])
        self.assertFalse(v["k2_low_rsi_divergence"])

    def test_future_append_does_not_repaint_snapshots(self):
        stream = GraphFeatureStream(0.01)
        earlier = []
        for i in range(300):
            result = stream.push(bar(i, 100 + math.sin(i / 3)))
            if result:
                earlier.append(result)
        before = json.dumps(earlier, sort_keys=True)
        for i in range(300, 400):
            stream.push(bar(i, 110 + math.sin(i / 2)))
        self.assertEqual(before, json.dumps(earlier, sort_keys=True))
        replay = GraphFeatureStream(0.01)
        again = [r for i in range(300) if (r := replay.push(bar(i, 100 + math.sin(i / 3))))]
        self.assertEqual(earlier, again)

    def test_no_incomplete_or_stale_higher_frame(self):
        stream = GraphFeatureStream(0.01)
        for i in range(60):
            result = stream.push(bar(i))
        self.assertEqual(result["H1"]["input_end"], (START + 60 * MINUTE).isoformat())
        for i in range(61, 120):  # missing minute 60 spoils next H1
            result = stream.push(bar(i))
        self.assertIsNone(result["H1"]["values"])
        self.assertIsNotNone(result["M5"]["values"])
        self.assertEqual(result["H4"]["missing_reason"], "UNBOUND_TRADING_CALENDAR")

    def test_invalid_input_rejected(self):
        for kwargs in ({"high": 90}, {"low": 110}, {"close": float("nan")}, {"close": -1}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                bar(0, **kwargs)
        s = self.state([bar(0)])
        with self.assertRaisesRegex(ValueError, "unordered"):
            s.push(bar(0))


def build_fixture(root):
    audit = fixture(root)
    binding = bind_capacity_evidence(audit=audit, workspace=root)
    source = root / binding["sources"]["m1"]["root"]
    request = json.loads((source / "request.json").read_text())
    request.update(source="mt5_bar_history", dataset_id="synthetic")
    r = write_json(source / "request.json", request)
    chunk = source / "chunks/001"
    rows = []
    for i in range(125):
        b = bar(i, 100 + math.sin(i / 4))
        rows.append({"source": "mt5_bar_history", "dataset_id": "synthetic", "chunk_id": "001",
                     "broker_name": "ICMarkets", "account_type": "demo", "canonical_symbol": "XAUUSD",
                     "broker_symbol": "XAUUSD", "timeframe": "M1", "record_type": "bar",
                     "start_time": b.start.isoformat(), "retrieved_at": "2026-07-03T01:00:00+00:00",
                     "open": b.open, "high": b.high, "low": b.low, "close": b.close,
                     "spread_points": 10, "tick_volume": 10})
    payload = chunk / "bars_m1.jsonl"
    payload.write_text("".join(json.dumps(x) + "\n" for x in rows))
    m = write_json(chunk / "manifest.json", {
        **request, "canonical_symbol": "XAUUSD", "chunk_id": "001",
        "requested_start": START.isoformat(), "requested_end": (START + 125 * MINUTE).isoformat(),
        "quality": {"quality_state": "OK", "duplicate_start_count": 0, "out_of_order_count": 0,
                    "outside_requested_range_count": 0, "bar_count": 125,
                    "first_bar_time": rows[0]["start_time"], "last_bar_time": rows[-1]["start_time"]},
        "symbol_specification": {"point": "0.01", "tick_size": "0.01"},
        "files": {"bars": "bars_m1.jsonl", "bars_sha256": file_hash(payload)},
    })
    binding["sources"]["m1"].update(request_sha256=r["sha256"],
                                    manifests=[{"path": "chunks/001/manifest.json", "sha256": m["sha256"]}],
                                    manifest_set_sha256=content_hash([m["sha256"]]))
    binding["capacity_counts"].update(m1_timestamps=125, m5_checkpoints=21, hourly_seeds=2, tick_checkpoints=1)
    protocol = build_protocol(protocol_id="chart-test", binding=binding, created_at=datetime.now(UTC))
    path = write_protocol(output_root=root / "data/research_protocols/xauusd/decision_episode_build", protocol=protocol)
    return path.parent, protocol


class ChartDatasetTests(TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.path, self.protocol = build_fixture(self.root)

    def build(self, name="chart-01"):
        return build_chart_dataset(workspace=self.root, protocol_path=self.path, dataset_id=name)

    def test_full_build_and_inspect_without_tick_or_p2_reads(self):
        original = Path.open
        opened = []

        def guard(path, mode="r", *args, **kwargs):
            if "r" in mode:
                self.assertNotIn("tick_history", path.parts)
                self.assertNotIn("p2", path.parts)
                self.assertNotEqual(path.name, "DO_NOT_READ.jsonl")
                opened.append(path.name)
            return original(path, mode, *args, **kwargs)

        with patch.object(Path, "open", guard):
            output = self.build()
            result = inspect_chart_dataset(output, verify_shards=True)
        report = result["report"]
        self.assertEqual(report["status"], STATUS)
        self.assertEqual(report["counts"]["checkpoints"], 25)
        self.assertEqual(report["capacity_reconciliation"]["additional_broad_checkpoints"], 4)
        self.assertFalse(report["model_ready"])
        self.assertIn("bars_m1.jsonl", opened)
        shard = next(output.glob("*.gz"))
        with gzip.open(shard, "rt") as handle:
            rows = [json.loads(x) for x in handle]
        self.assertEqual(len(rows), 25)
        self.assertNotIn("label", rows[0])
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(["inspect", "--dataset", str(output), "--verify-shards"]), 0)
        self.assertIn("checkpoints=25", out.getvalue())

    def test_refuse_overwrite_and_deterministic_shards(self):
        a = self.build()
        with self.assertRaises(FileExistsError):
            self.build()
        b = self.build("chart-02")
        self.assertEqual(next(a.glob("*.gz")).read_bytes(), next(b.glob("*.gz")).read_bytes())

    def test_corrupt_source_is_not_published(self):
        payload = self.root / self.protocol["binding"]["sources"]["m1"]["root"] / "chunks/001/bars_m1.jsonl"
        with payload.open("ab") as handle:
            handle.write(b"\n")
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            self.build()
        self.assertFalse((self.root / "data/features/xauusd/decision_episode_chart/chart-01").exists())

    def test_capacity_mismatch_removes_partial_output(self):
        with patch("trading_app.decision_episodes.chart_dataset.load_protocol") as load:
            self.protocol["binding"]["capacity_counts"]["m1_timestamps"] += 1
            load.return_value = self.protocol
            with self.assertRaisesRegex(ValueError, "capacity/output"):
                self.build()
        self.assertEqual(list((self.root / "data/features/xauusd/decision_episode_chart").iterdir()), [])

    def test_cutoff_block(self):
        chunks = source_chunks(self.root, self.protocol)
        with self.assertRaisesRegex(ValueError, "cutoff"):
            list(iter_bars(chunks, START))

    def test_bar_reader_rejects_identity_order_nan_and_retrieval_errors(self):
        chunks = source_chunks(self.root, self.protocol)
        payload, manifest = chunks[0]
        original = payload.read_text()
        cases = (
            (lambda r: r.update(broker_name="Exness"), "identity"),
            (lambda r: r.update(start_time=START.isoformat()), "unordered"),
            (lambda r: r.update(close="NaN"), "nonfinite"),
            (lambda r: r.update(retrieved_at=START.isoformat()), "retrieval"),
            (lambda r: r.update(spread_points=-1), "spread"),
        )
        for mutate, message in cases:
            with self.subTest(message=message):
                lines = original.splitlines()
                row = json.loads(lines[1])
                mutate(row)
                lines[1] = json.dumps(row)
                payload.write_text("\n".join(lines) + "\n")
                manifest["files"]["bars_sha256"] = file_hash(payload)
                with self.assertRaisesRegex(ValueError, message):
                    list(iter_bars(chunks, datetime(2026, 7, 3, tzinfo=UTC)))

    def test_final_source_hash_detects_edit_during_read(self):
        chunks = source_chunks(self.root, self.protocol)
        iterator = iter_bars(chunks, datetime(2026, 7, 3, tzinfo=UTC))
        next(iterator)
        # Force the declared digest to differ after the first verified row.
        chunks[0][1]["files"]["bars_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "changed while"):
            list(iterator)

    def test_metadata_inspect_does_not_reopen_raw_source(self):
        output = self.build()
        original = Path.open

        def guard(path, mode="r", *args, **kwargs):
            if "r" in mode:
                self.assertNotIn("raw", path.parts)
                self.assertEqual(path.suffix, ".json")
            return original(path, mode, *args, **kwargs)

        with patch.object(Path, "open", guard):
            self.assertFalse(inspect_chart_dataset(output)["shard_hashes_verified"])

    def test_unsafe_path_and_id(self):
        with self.assertRaises(ValueError):
            self.build("../escape")
        with self.assertRaisesRegex(ValueError, "escapes"):
            build_chart_dataset(workspace=self.root, protocol_path=Path("elsewhere"), dataset_id="x")

    def test_low_disk_refuses_before_source_payload(self):
        with patch("trading_app.decision_episodes.chart_dataset.shutil.disk_usage") as disk:
            disk.return_value.free = 0
            with self.assertRaisesRegex(OSError, "free space"):
                self.build()

    def test_inspection_detects_corrupt_shard(self):
        output = self.build()
        file = next(output.glob("*.gz"))
        data = bytearray(file.read_bytes())
        data[-1] ^= 1
        file.write_bytes(data)
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            inspect_chart_dataset(output, verify_shards=True)

    def test_cli_missing_path_safe_failure(self):
        with redirect_stderr(io.StringIO()) as out:
            self.assertEqual(main(["inspect", "--dataset", str(self.root / "absent")]), 1)
        self.assertIn("failed safely", out.getvalue())
