import json
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from tests.fixtures import xauusd_m1_bar, xauusd_specification
from trading_app.config import load_settings
from trading_app.mt5_gateway.fake import FakeMT5Gateway
from trading_app.services.bar_history_resample import derive_bar_history
from trading_app.services.mt5_bar_history import collect_m1_bar_history


class BarHistoryResampleTests(TestCase):
    def test_writes_and_resumes_hash_verified_derived_chunks(self) -> None:
        with TemporaryDirectory() as directory:
            settings = _settings(directory)
            source_root = _collect_source(settings)
            output_root = Path(directory) / "normalized"
            arguments = {
                "source_dataset_root": source_root,
                "normalized_data_root": output_root,
                "derivation_id": "derived-test-01",
                "timeframes": ("M5", "M10"),
            }

            first = derive_bar_history(**arguments)
            resumed = derive_bar_history(**arguments)
            manifest_path = next(first.output_root.rglob("chunks/*/manifest.json"))
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            m5_rows = (
                manifest_path.parent / manifest["files"]["M5"]["path"]
            ).read_text(encoding="utf-8").splitlines()

        self.assertEqual(first.written_chunks, 1)
        self.assertEqual(first.complete_bars, 3)
        self.assertEqual(resumed.skipped_existing_chunks, 1)
        self.assertEqual(len(m5_rows), 2)
        self.assertEqual(manifest["results"][0]["complete_bucket_count"], 2)

    def test_rejects_changed_timeframes_under_same_derivation_id(self) -> None:
        with TemporaryDirectory() as directory:
            settings = _settings(directory)
            source_root = _collect_source(settings)
            output_root = Path(directory) / "normalized"
            derive_bar_history(
                source_dataset_root=source_root,
                normalized_data_root=output_root,
                derivation_id="fixed-derivation",
                timeframes=("M5",),
            )

            with self.assertRaisesRegex(ValueError, "different request"):
                derive_bar_history(
                    source_dataset_root=source_root,
                    normalized_data_root=output_root,
                    derivation_id="fixed-derivation",
                    timeframes=("M10",),
                )

    def test_rejects_source_chunk_marked_blocked(self) -> None:
        with TemporaryDirectory() as directory:
            settings = _settings(directory)
            source_root = _collect_source(settings)
            manifest_path = next(source_root.rglob("chunks/*/manifest.json"))
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["quality"]["quality_state"] = "BLOCKED"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "quality is not OK"):
                derive_bar_history(
                    source_dataset_root=source_root,
                    normalized_data_root=Path(directory) / "normalized",
                    derivation_id="blocked-source",
                    timeframes=("M5",),
                )


def _collect_source(settings) -> Path:
    start = datetime(2026, 6, 22, 0, 0, tzinfo=UTC)
    bars = [
        replace(
            xauusd_m1_bar(),
            start_time=start + timedelta(minutes=minute),
            retrieved_at=start + timedelta(days=1),
        )
        for minute in range(10)
    ]
    gateway = FakeMT5Gateway(
        specifications={"XAUUSD": xauusd_specification()},
        ticks={"XAUUSD": []},
        bars={("XAUUSD", "M1"): bars},
    )
    summary = collect_m1_bar_history(
        settings,
        start_date=date(2026, 6, 22),
        end_date=date(2026, 6, 22),
        dataset_id="source-m1-test",
        chunk_days=1,
        gateway=gateway,
        clock=lambda: datetime(2026, 6, 30, tzinfo=UTC),
    )
    assert summary.report_path is not None
    return summary.report_path.parent


def _settings(directory: str):
    return load_settings(
        env_file=None,
        environ={
            "TRADE_AI_DATA_DIR": directory,
            "TRADE_AI_BROKER_NAME": "ICMarkets",
            "TRADE_AI_BROKER_SERVER": "ICMarkets-Demo",
            "TRADE_AI_BROKER_SYMBOL": "XAUUSD",
            "TRADE_AI_MT5_HISTORY_OFFSET_MODE": "ICMARKETS_US_DST",
        },
    )
