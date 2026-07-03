import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from datetime import datetime, timezone

from trading_app.broker_scorecard.report import (
    filter_records_by_received_time,
    filter_records_by_run_id,
    has_real_broker_labels,
    load_mt5_spread_records,
    summarize_mt5_jsonl,
    summarize_mt5_spread_records,
)
from trading_app.services.broker_scorecard_report import (
    format_report_table,
    format_symbol_details,
)


class BrokerScorecardReportTests(TestCase):
    def test_summarizes_mt5_jsonl_by_broker_server_and_symbol(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "xauusd.jsonl"
            _write_rows(
                path,
                [
                    _row("ICMarkets", "ICMarkets-Demo", "XAUUSD", "0.16", "16", "09:00:00"),
                    _row("ICMarkets", "ICMarkets-Demo", "XAUUSD", "0.20", "20", "09:01:00"),
                    _row("Exness", "Exness-Demo", "XAUUSDm", "0.240", "240", "09:02:00"),
                ],
            )

            reports = summarize_mt5_jsonl(path)

        self.assertEqual([report.broker_name for report in reports], ["ICMarkets", "Exness"])
        self.assertEqual(reports[0].count, 2)
        self.assertEqual(reports[0].avg_spread_price, reports[0].median_spread_price)
        self.assertEqual(reports[0].timestamp_status_counts, {"FUTURE_ADJUSTED": 2})
        self.assertEqual(reports[1].broker_symbol, "XAUUSDm")
        self.assertEqual(reports[1].point, reports[1].tick_size)

    def test_formats_summary_and_symbol_details_tables(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "xauusd.jsonl"
            _write_rows(
                path,
                [
                    _row("ICMarkets", "ICMarkets-Demo", "XAUUSD", "0.16", "16", "09:00:00"),
                    _row("Exness", "Exness-Demo", "XAUUSDm", "0.240", "240", "09:01:00"),
                ],
            )
            reports = summarize_mt5_jsonl(path)

        summary = format_report_table(reports)
        details = format_symbol_details(reports)

        self.assertIn("broker", summary)
        self.assertIn("ICMarkets", summary)
        self.assertIn("Exness", summary)
        self.assertIn("timestamp_status", summary)
        self.assertIn("tick_size", details)
        self.assertIn("contract", details)

    def test_can_filter_placeholder_broker_labels(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "xauusd.jsonl"
            _write_rows(
                path,
                [
                    _row("Your Broker Demo Name", "Your Demo Server Name", "XAUUSD", "0.21", "21", "09:00:00"),
                    _row("ICMarkets", "ICMarkets-Demo", "XAUUSD", "0.16", "16", "09:01:00"),
                ],
            )

            records = [
                record
                for record in load_mt5_spread_records(path)
                if has_real_broker_labels(record)
            ]
            reports = summarize_mt5_spread_records(records)

        self.assertEqual(len(reports), 1)
        self.assertEqual(reports[0].broker_name, "ICMarkets")

    def test_filters_records_by_received_time_window(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "xauusd.jsonl"
            _write_rows(
                path,
                [
                    _row("ICMarkets", "ICMarkets-Demo", "XAUUSD", "0.16", "16", "09:00:00"),
                    _row("ICMarkets", "ICMarkets-Demo", "XAUUSD", "0.20", "20", "09:01:00"),
                    _row("ICMarkets", "ICMarkets-Demo", "XAUUSD", "0.21", "21", "09:02:00"),
                ],
            )

            records = filter_records_by_received_time(
                load_mt5_spread_records(path),
                start=datetime(2026, 6, 26, 9, 1, tzinfo=timezone.utc),
                end=datetime(2026, 6, 26, 9, 2, tzinfo=timezone.utc),
            )

        self.assertEqual(len(records), 2)
        self.assertEqual(records[0].spread_price, records[0].spread_points / 100)

    def test_groups_and_filters_by_collection_run_id(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "xauusd.jsonl"
            _write_rows(
                path,
                [
                    _row(
                        "ICMarkets",
                        "ICMarkets-Demo",
                        "XAUUSD",
                        "0.16",
                        "16",
                        "09:00:00",
                        run_id="ic-run-1",
                    ),
                    _row(
                        "ICMarkets",
                        "ICMarkets-Demo",
                        "XAUUSD",
                        "0.20",
                        "20",
                        "09:01:00",
                        run_id="ic-run-2",
                    ),
                ],
            )

            records = filter_records_by_run_id(load_mt5_spread_records(path), run_id="ic-run-2")
            reports = summarize_mt5_spread_records(load_mt5_spread_records(path), group_by_run=True)
            table = format_report_table(reports)

        self.assertEqual(len(records), 1)
        self.assertEqual(records[0].collection_run_id, "ic-run-2")
        self.assertEqual(len(reports), 2)
        self.assertIn("run_id", table)


def _write_rows(path: Path, rows: list[dict[str, object]]) -> None:
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row) + "\n")


def _row(
    broker_name: str,
    broker_server: str,
    broker_symbol: str,
    spread_price: str,
    spread_points: str,
    time_part: str,
    run_id: str | None = None,
) -> dict[str, object]:
    point = "0.001" if broker_symbol.endswith("m") else "0.01"
    digits = 3 if broker_symbol.endswith("m") else 2
    tick_value = "0.1" if broker_symbol.endswith("m") else "1.0"
    volume_max = "200.0" if broker_symbol.endswith("m") else "100.0"
    row = {
        "schema_version": 1,
        "source": "mt5",
        "broker_name": broker_name,
        "broker_server": broker_server,
        "account_type": "demo",
        "canonical_symbol": "XAUUSD",
        "broker_symbol": broker_symbol,
        "received_at": f"2026-06-26T{time_part}+00:00",
        "spread_price": spread_price,
        "spread_points": spread_points,
        "source_timestamp_status": "FUTURE_ADJUSTED",
        "symbol_specification": {
            "digits": digits,
            "point": point,
            "tick_size": point,
            "tick_value": tick_value,
            "contract_size": "100.0",
            "volume_min": "0.01",
            "volume_max": volume_max,
            "volume_step": "0.01",
        },
    }
    if run_id is not None:
        row["collection_run_id"] = run_id
        row["collection_mode"] = "loop"
        row["collection_started_at"] = "2026-06-26T09:00:00+00:00"
    return row
