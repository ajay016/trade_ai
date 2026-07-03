"""Tests for leakage-safe FRED/ALFRED historical vintages."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.macro_snapshots import load_macro_snapshot
from trading_app.macro_data.asof import resolve_as_of
from trading_app.macro_data.fred_api import FredApiError, FredVintageGateway
from trading_app.services.fred_vintage_collect import collect_fred_vintage_snapshot

KEY = "a" * 32
RETRIEVED = datetime(2026, 7, 3, 12, tzinfo=UTC)


class FredVintageGatewayTests(TestCase):
    def test_paginates_and_applies_next_day_availability(self) -> None:
        calls: list[dict[str, str]] = []
        rows = [
            {
                "realtime_start": "2026-06-02",
                "realtime_end": "2026-07-02",
                "date": "2026-06-01",
                "value": "4.00",
            },
            {
                "realtime_start": "2026-06-04",
                "realtime_end": "2026-07-02",
                "date": "2026-06-01",
                "value": "4.10",
            },
            {
                "realtime_start": "2026-06-03",
                "realtime_end": "2026-07-02",
                "date": "2026-06-02",
                "value": "4.20",
            },
        ]

        def transport(endpoint: str, parameters: dict[str, str], timeout: float):
            self.assertNotIn(KEY, endpoint)
            self.assertEqual(timeout, 5.0)
            calls.append(dict(parameters))
            offset = int(parameters["offset"])
            page = rows[offset : offset + 2]
            return {"count": len(rows), "observations": page}

        gateway = FredVintageGateway(
            api_key=KEY,
            realtime_start=date(2026, 6, 1),
            realtime_end=date(2026, 7, 2),
            transport=transport,
            timeout_seconds=5.0,
            page_size=2,
        )
        observations = gateway.fetch_series(
            "DGS10",
            start_date=date(2026, 6, 1),
            end_date=date(2026, 6, 2),
            retrieved_at=RETRIEVED,
        )

        self.assertEqual(len(calls), 2)
        self.assertEqual([call["offset"] for call in calls], ["0", "2"])
        self.assertEqual(len(observations), 3)
        self.assertEqual(
            observations[0].available_at,
            datetime(2026, 6, 3, tzinfo=UTC),
        )
        self.assertEqual(observations[1].available_at, datetime(2026, 6, 5, tzinfo=UTC))
        self.assertEqual(observations[1].vintage_end_date, date(2026, 7, 2))
        self.assertNotIn(KEY, observations[0].source_url)

    def test_revision_is_invisible_until_the_day_after_its_realtime_date(self) -> None:
        rows = [
            {
                "realtime_start": "2026-06-02",
                "realtime_end": "2026-06-03",
                "date": "2026-06-01",
                "value": "4.00",
            },
            {
                "realtime_start": "2026-06-04",
                "realtime_end": "2026-07-02",
                "date": "2026-06-01",
                "value": "4.10",
            },
        ]
        gateway = _gateway(rows)
        observations = gateway.fetch_series(
            "DGS10",
            start_date=date(2026, 6, 1),
            end_date=date(2026, 6, 1),
            retrieved_at=RETRIEVED,
        )

        before_initial = resolve_as_of(
            observations, datetime(2026, 6, 2, 23, 59, tzinfo=UTC)
        )
        initial = resolve_as_of(
            observations, datetime(2026, 6, 4, 12, tzinfo=UTC)
        )
        revised = resolve_as_of(
            observations, datetime(2026, 6, 5, 0, tzinfo=UTC)
        )
        self.assertEqual(before_initial.values, {})
        self.assertEqual(initial.values["DGS10"].value, 4.0)
        self.assertEqual(revised.values["DGS10"].value, 4.1)

    def test_errors_do_not_expose_the_key(self) -> None:
        def failing_transport(endpoint: str, parameters: dict[str, str], timeout: float):
            raise RuntimeError(parameters["api_key"])

        gateway = FredVintageGateway(
            api_key=KEY,
            realtime_start=date(2026, 6, 1),
            realtime_end=date(2026, 7, 2),
            transport=failing_transport,
        )
        with self.assertRaises(FredApiError) as context:
            gateway.fetch_series(
                "DGS10",
                start_date=date(2026, 6, 1),
                end_date=date(2026, 6, 2),
                retrieved_at=RETRIEVED,
            )
        self.assertNotIn(KEY, str(context.exception))


class FredVintageCollectionTests(TestCase):
    def test_writes_revision_quality_without_persisting_key(self) -> None:
        rows = [
            {
                "realtime_start": "2026-06-02",
                "realtime_end": "2026-06-03",
                "date": "2026-06-01",
                "value": "4.00",
            },
            {
                "realtime_start": "2026-06-04",
                "realtime_end": "2026-07-02",
                "date": "2026-06-01",
                "value": "4.10",
            },
        ]
        with TemporaryDirectory() as name:
            root = Path(name)
            manifest_path = collect_fred_vintage_snapshot(
                gateway=_gateway(rows),
                output_root=root,
                collection_id="fred-vintages-01",
                start_date=date(2026, 6, 1),
                end_date=date(2026, 6, 1),
                realtime_start=date(2026, 6, 1),
                realtime_end=date(2026, 7, 2),
                series_ids=("DGS10",),
                retrieved_at=RETRIEVED,
            )
            observations, manifest = load_macro_snapshot(manifest_path.parent)
            request_text = (manifest_path.parent / "request.json").read_text(
                encoding="utf-8"
            )
            quality = json.loads(
                (manifest_path.parent / "quality_report.json").read_text(encoding="utf-8")
            )

            self.assertEqual(len(observations), 2)
            self.assertEqual(quality["series_unique_observation_counts"]["DGS10"], 1)
            self.assertEqual(quality["series_revision_version_counts"]["DGS10"], 1)
            self.assertNotIn(KEY, request_text)
            self.assertFalse(manifest["holdout_file_opened"])
            self.assertFalse(manifest["ml_training_performed"])


def _gateway(rows: list[dict[str, str]]) -> FredVintageGateway:
    return FredVintageGateway(
        api_key=KEY,
        realtime_start=date(2026, 6, 1),
        realtime_end=date(2026, 7, 2),
        transport=lambda endpoint, parameters, timeout: {
            "count": len(rows),
            "observations": rows,
        },
    )
