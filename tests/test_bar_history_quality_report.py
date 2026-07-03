from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from tests.test_bar_history_resample import _collect_source, _settings
from trading_app.data_storage.derived_quality import audit_derived_bar_dataset
from trading_app.services.bar_history_quality_report import (
    format_quality_table,
    main,
)
from trading_app.services.bar_history_resample import derive_bar_history


class BarHistoryQualityReportTests(TestCase):
    def test_audits_alignment_counts_hashes_and_completeness(self) -> None:
        with TemporaryDirectory() as directory:
            settings = _settings(directory)
            source_root = _collect_source(settings)
            summary = derive_bar_history(
                source_dataset_root=source_root,
                normalized_data_root=Path(directory) / "normalized",
                derivation_id="quality-test",
                timeframes=("M5", "M10"),
            )

            report = audit_derived_bar_dataset(summary.output_root)
            table = format_quality_table(report)
            exit_code = main(["--input", str(summary.output_root)])

        self.assertEqual(exit_code, 0)
        self.assertEqual(report.quality_state, "OK")
        self.assertEqual(report.source_chunk_count, 1)
        self.assertEqual(report.derived_chunk_count, 1)
        self.assertEqual(report.timeframes[0].bar_count, 2)
        self.assertEqual(report.timeframes[1].bar_count, 1)
        self.assertIn("complete_pct", table)
        self.assertIn("M10", table)

    def test_rejects_tampered_derived_file(self) -> None:
        with TemporaryDirectory() as directory:
            settings = _settings(directory)
            source_root = _collect_source(settings)
            summary = derive_bar_history(
                source_dataset_root=source_root,
                normalized_data_root=Path(directory) / "normalized",
                derivation_id="tampered-quality-test",
                timeframes=("M5",),
            )
            bars_path = next(summary.output_root.rglob("bars_m5.jsonl"))
            bars_path.write_text("changed\n", encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                audit_derived_bar_dataset(summary.output_root)
