"""Tests for prospective readiness status/refresh orchestration."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from tests.test_mt5_tick_history_collect import _settings
from trading_app.services.prospective_readiness_manager import (
    _missing_completed_weekdays,
    refresh_readiness,
)


class ProspectiveReadinessManagerTests(TestCase):
    def test_missing_completed_weekdays_excludes_weekends_and_saved_days(self) -> None:
        missing = _missing_completed_weekdays(
            date(2026, 7, 6), date(2026, 7, 13),
            {date(2026, 7, 6), date(2026, 7, 7), date(2026, 7, 10)},
        )
        self.assertEqual(
            missing,
            [date(2026, 7, 8), date(2026, 7, 9), date(2026, 7, 13)],
        )

    def test_refresh_builds_context_then_progress_with_derived_ids(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            settings = _settings(root)
            expected = root / "progress-manifest.json"
            with (
                patch(
                    "trading_app.services.prospective_readiness_manager."
                    "build_prospective_multitimeframe_context"
                ) as context_builder,
                patch(
                    "trading_app.services.prospective_readiness_manager."
                    "run_prospective_candidate_readiness",
                    return_value=expected,
                ) as progress_builder,
                patch(
                    "trading_app.services.prospective_readiness_manager."
                    "load_multifidelity_protocol",
                    return_value={"protocol_id": "prospective-01"},
                ),
            ):
                result = refresh_readiness(
                    settings,
                    multifidelity_protocol_path=root / "multi",
                    candidate_protocol_path=root / "candidate",
                    baseline_readiness=root / "baseline",
                    refresh_id="refresh-20260713-01",
                )

            self.assertEqual(result, expected)
            self.assertEqual(
                context_builder.call_args.kwargs["dataset_id"],
                "refresh-20260713-01-context",
            )
            self.assertEqual(
                progress_builder.call_args.kwargs["audit_id"],
                "refresh-20260713-01-progress",
            )

    def test_refresh_rejects_unsafe_identifier(self) -> None:
        with TemporaryDirectory() as name:
            with self.assertRaisesRegex(ValueError, "unsupported"):
                refresh_readiness(
                    _settings(Path(name)),
                    multifidelity_protocol_path=Path("multi"),
                    candidate_protocol_path=Path("candidate"),
                    baseline_readiness=Path("baseline"),
                    refresh_id="bad/id",
                )
