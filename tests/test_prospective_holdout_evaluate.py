import json
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from tests.test_research_holdout import _holdout_dataset, _protocol
from trading_app.research.holdout import evaluate_prospective_holdout
from trading_app.services.prospective_holdout_evaluate import _write_report


class ProspectiveHoldoutEvaluateTests(TestCase):
    def test_writes_immutable_auditable_report(self) -> None:
        with TemporaryDirectory() as directory:
            protocol = _protocol(directory)
            report = evaluate_prospective_holdout(
                protocol,
                [
                    _holdout_dataset(date(2026, 7, day))
                    for day in range(1, 6)
                ],
                evaluation_id="holdout-report-01",
            )
            path = _write_report(Path(directory), report)
            payload = json.loads(path.read_text(encoding="utf-8"))

            with self.assertRaises(FileExistsError):
                _write_report(Path(directory), report)

        self.assertEqual(payload["research_kind"], "prospective_fixed_rule_holdout")
        self.assertFalse(payload["rule_changes_allowed"])
        self.assertFalse(payload["ml_training_performed"])
        self.assertEqual(payload["report"]["selected_baseline"], "MEAN_REVERSION")
        self.assertEqual(payload["report"]["cost_multiplier"], "2")
