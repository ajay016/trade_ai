"""Tests for read-only FRED parsing, point-in-time rules, and storage."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.macro_snapshots import load_macro_snapshot
from trading_app.macro_data.asof import resolve_as_of
from trading_app.macro_data.fake import FakeMacroGateway
from trading_app.macro_data.fred import FredCsvGateway
from trading_app.services.fred_macro_collect import collect_fred_macro_snapshot


class MacroDataTests(TestCase):
    def test_fred_csv_is_retrieval_time_conservative(self) -> None:
        retrieved_at = datetime(2026, 7, 3, 12, tzinfo=UTC)
        requested_urls: list[str] = []

        def transport(url: str, timeout: float) -> bytes:
            requested_urls.append(url)
            self.assertEqual(timeout, 10.0)
            return b"observation_date,DGS10\n2026-06-29,4.25\n2026-06-30,.\n"

        observations = FredCsvGateway(
            transport=transport, timeout_seconds=10.0
        ).fetch_series(
            "DGS10",
            start_date=date(2026, 6, 29),
            end_date=date(2026, 6, 30),
            retrieved_at=retrieved_at,
        )

        self.assertEqual(len(observations), 1)
        self.assertEqual(observations[0].value, 4.25)
        self.assertEqual(observations[0].available_at, retrieved_at)
        self.assertIn("id=DGS10", requested_urls[0])
        self.assertNotIn("api_key", requested_urls[0])
        with self.assertRaises(ValueError):
            FredCsvGateway(transport=transport).fetch_series(
                "UNAPPROVED",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 1, 2),
                retrieved_at=retrieved_at,
            )

    def test_asof_does_not_backdate_a_historical_download(self) -> None:
        retrieved_at = datetime(2026, 7, 3, 12, tzinfo=UTC)
        observation = FakeMacroGateway(
            {"DGS10": [(date(2025, 1, 2), 4.25)]}
        ).fetch_series(
            "DGS10",
            start_date=date(2025, 1, 1),
            end_date=date(2025, 1, 3),
            retrieved_at=retrieved_at,
        )[0]

        before_retrieval = resolve_as_of(
            [observation], datetime(2026, 7, 3, 11, 59, tzinfo=UTC)
        )
        after_retrieval = resolve_as_of(
            [observation], datetime(2026, 7, 3, 12, 1, tzinfo=UTC)
        )
        self.assertEqual(before_retrieval.values, {})
        self.assertEqual(after_retrieval.values["DGS10"].value, 4.25)

    def test_collection_is_hash_verified_and_immutable(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            manifest_path = collect_fred_macro_snapshot(
                gateway=FakeMacroGateway(
                    {
                        "DGS2": [(date(2026, 6, 29), 3.9)],
                        "DGS10": [(date(2026, 6, 29), 4.2)],
                    }
                ),
                output_root=root,
                collection_id="fred-test-01",
                start_date=date(2026, 6, 1),
                end_date=date(2026, 6, 30),
                series_ids=("DGS2", "DGS10"),
                retrieved_at=datetime(2026, 7, 3, tzinfo=UTC),
            )
            observations, manifest = load_macro_snapshot(manifest_path.parent)
            self.assertEqual(len(observations), 2)
            self.assertEqual(manifest["series_counts"], {"DGS10": 1, "DGS2": 1})
            self.assertFalse(manifest["orders_enabled"])
            request = json.loads(
                (manifest_path.parent / "request.json").read_text(encoding="utf-8")
            )
            self.assertFalse(request["api_key_used"])
            with self.assertRaises(FileExistsError):
                collect_fred_macro_snapshot(
                    gateway=FakeMacroGateway({"DGS2": [(date(2026, 6, 29), 3.9)]}),
                    output_root=root,
                    collection_id="fred-test-01",
                    start_date=date(2026, 6, 1),
                    end_date=date(2026, 6, 30),
                    series_ids=("DGS2",),
                    retrieved_at=datetime(2026, 7, 3, tzinfo=UTC),
                )
