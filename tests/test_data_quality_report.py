import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.broker_scorecard.report import load_mt5_spread_records
from trading_app.data_storage.quality import summarize_mt5_record_quality
from trading_app.services.data_quality_report import format_quality_table


class DataQualityReportTests(TestCase):
    def test_summarizes_gaps_timestamp_status_and_tick_age(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "xauusd.jsonl"
            _write_rows(
                path,
                [
                    _row("ICMarkets", "09:00:00", "0.16", "FUTURE_ADJUSTED", 0, -1000),
                    _row("ICMarkets", "09:01:00", "0.17", "OK", 250, 250),
                    _row("ICMarkets", "09:04:00", "0.21", "OK", 500, 500),
                ],
            )

            reports = summarize_mt5_record_quality(
                load_mt5_spread_records(path),
                expected_interval_seconds=60,
            )

        self.assertEqual(len(reports), 1)
        report = reports[0]
        self.assertEqual(report.count, 3)
        self.assertEqual(report.expected_samples, 5)
        self.assertEqual(report.missing_samples_estimate, 2)
        self.assertEqual(report.gap_count, 1)
        self.assertEqual(report.max_tick_age_ms, 500)
        self.assertEqual(report.max_abs_source_time_offset_ms, 1000)
        self.assertEqual(report.timestamp_status_counts, {"FUTURE_ADJUSTED": 1, "OK": 2})

    def test_formats_quality_table(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "xauusd.jsonl"
            _write_rows(
                path,
                [
                    _row("Exness", "09:00:00", "0.24", "OK", 100, 100),
                    _row("Exness", "09:01:00", "0.24", "OK", 100, 100),
                ],
            )
            reports = summarize_mt5_record_quality(
                load_mt5_spread_records(path),
                expected_interval_seconds=60,
            )

        output = format_quality_table(reports)

        self.assertIn("missing_est", output)
        self.assertIn("Exness", output)
        self.assertIn("timestamp_status", output)

    def test_groups_quality_by_collection_run_id(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "xauusd.jsonl"
            _write_rows(
                path,
                [
                    _row("ICMarkets", "09:00:00", "0.16", "OK", 0, 0, run_id="run-a"),
                    _row("ICMarkets", "09:01:00", "0.17", "OK", 0, 0, run_id="run-a"),
                    _row("ICMarkets", "10:00:00", "0.20", "OK", 0, 0, run_id="run-b"),
                ],
            )

            reports = summarize_mt5_record_quality(
                load_mt5_spread_records(path),
                expected_interval_seconds=60,
                group_by_run=True,
            )
            output = format_quality_table(reports)

        self.assertEqual([report.collection_run_id for report in reports], ["run-a", "run-b"])
        self.assertIn("run_id", output)


def _write_rows(path: Path, rows: list[dict[str, object]]) -> None:
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row) + "\n")


def _row(
    broker_name: str,
    time_part: str,
    spread_price: str,
    timestamp_status: str,
    tick_age_ms: int,
    source_time_offset_ms: int,
    run_id: str | None = None,
) -> dict[str, object]:
    broker_symbol = "XAUUSDm" if broker_name == "Exness" else "XAUUSD"
    row = {
        "schema_version": 1,
        "source": "mt5",
        "broker_name": broker_name,
        "broker_server": f"{broker_name}-Demo",
        "account_type": "demo",
        "canonical_symbol": "XAUUSD",
        "broker_symbol": broker_symbol,
        "event_time": f"2026-06-26T{time_part}+00:00",
        "received_at": f"2026-06-26T{time_part}+00:00",
        "spread_price": spread_price,
        "spread_points": "240" if broker_symbol.endswith("m") else "16",
        "tick_age_ms": tick_age_ms,
        "source_timestamp_status": timestamp_status,
        "source_time_offset_ms": source_time_offset_ms,
        "symbol_specification": {
            "digits": 3 if broker_symbol.endswith("m") else 2,
            "point": "0.001" if broker_symbol.endswith("m") else "0.01",
            "tick_size": "0.001" if broker_symbol.endswith("m") else "0.01",
            "tick_value": "0.1" if broker_symbol.endswith("m") else "1.0",
            "contract_size": "100.0",
            "volume_min": "0.01",
            "volume_max": "200.0" if broker_symbol.endswith("m") else "100.0",
            "volume_step": "0.01",
        },
    }
    if run_id is not None:
        row["collection_run_id"] = run_id
        row["collection_mode"] = "loop"
        row["collection_started_at"] = "2026-06-26T09:00:00+00:00"
    return row
