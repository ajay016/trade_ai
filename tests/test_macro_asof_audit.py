"""Tests for lifecycle-checkpoint macro availability auditing."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.position_lifecycle import write_position_lifecycle_dataset
from trading_app.macro_data.fake import FakeMacroGateway
from trading_app.research.position_lifecycle import LifecycleBuildStats
from trading_app.services.fred_macro_collect import collect_fred_macro_snapshot
from trading_app.services.macro_asof_audit import run_macro_asof_audit


class MacroAsOfAuditTests(TestCase):
    def test_reports_naive_history_as_blocked_before_retrieval(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            snapshot_manifest = collect_fred_macro_snapshot(
                gateway=FakeMacroGateway({"DGS10": [(date(2026, 1, 1), 4.2)]}),
                output_root=root / "macro",
                collection_id="fred-snapshot-01",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 1, 5),
                series_ids=("DGS10",),
                retrieved_at=datetime(2026, 1, 3, tzinfo=UTC),
            )
            lifecycle = _write_lifecycle_dataset(root)

            output = run_macro_asof_audit(
                macro_snapshot=snapshot_manifest.parent,
                lifecycle_dataset=lifecycle,
                output_root=root / "audits",
                audit_id="macro-audit-01",
            )
            report = json.loads(output.read_text(encoding="utf-8"))

            train = report["splits"]["TRAIN"]
            validation = report["splits"]["VALIDATION"]
            self.assertEqual(train["per_series"]["DGS10"]["strict_available_count"], 0)
            self.assertEqual(
                train["per_series"]["DGS10"]["observation_date_only_count_unsafe"], 1
            )
            self.assertEqual(
                train["per_series"]["DGS10"]["blocked_by_availability_count"], 1
            )
            self.assertEqual(validation["all_series_strict_coverage_fraction"], 1.0)
            self.assertFalse(report["holdout_file_opened"])
            self.assertFalse(report["ml_training_performed"])
            with self.assertRaises(FileExistsError):
                run_macro_asof_audit(
                    macro_snapshot=snapshot_manifest.parent,
                    lifecycle_dataset=lifecycle,
                    output_root=root / "audits",
                    audit_id="macro-audit-01",
                )


def _write_lifecycle_dataset(root: Path) -> Path:
    times = {
        "TRAIN": datetime(2026, 1, 2, tzinfo=UTC),
        "VALIDATION": datetime(2026, 1, 4, tzinfo=UTC),
        "TEST": datetime(2026, 1, 5, tzinfo=UTC),
    }
    rows = [
        {
            "split": split,
            "state_checkpoint_time": checkpoint.isoformat(),
            "side": "LONG",
            "stop_candidate_id": "stop-a",
        }
        for split, checkpoint in times.items()
    ]
    manifest = write_position_lifecycle_dataset(
        output_root=root / "lifecycle",
        dataset_id="lifecycle-source-01",
        request={
            "source": "test",
            "holdout_file_opened": False,
            "orders_enabled": False,
            "ml_training_performed": False,
        },
        rows=rows,
        stats=LifecycleBuildStats(),
    )
    return manifest.parent
