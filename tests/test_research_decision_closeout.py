"""Tests for the consolidated ICMarkets research-decision report."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.services.research_decision_closeout import (
    build_research_decision_closeout,
)


class ResearchDecisionCloseoutTests(TestCase):
    def test_closeout_verifies_branches_and_keeps_holdout_sealed(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            first = _artifact(
                root / "artifacts" / "entry-01",
                research_id="entry-01",
                promotion={
                    "status": "PROMOTION_NOT_ALLOWED",
                    "reason": "ENTRY_GATE_FAILED",
                },
            )
            second = _artifact(
                root / "artifacts" / "lifecycle-01",
                research_id="lifecycle-01",
                promotion=None,
            )
            registry = _registry(root, (first, second))

            manifest_path = build_research_decision_closeout(
                registry_path=registry,
                output_root=root / "decisions",
                report_id="closeout-01",
            )
            report = _read(manifest_path.parent / "report.json")
            manifest = _read(manifest_path)

            self.assertEqual(report["branch_count"], 2)
            self.assertEqual(report["rejected_branch_count"], 2)
            self.assertEqual(report["ml_trained_branch_count"], 2)
            self.assertTrue(report["safety"]["all_declared_artifacts_verified"])
            self.assertFalse(report["safety"]["holdout_opened"])
            self.assertFalse(report["safety"]["orders_enabled"])
            self.assertEqual(
                report["branches"][0]["observed_gate"]["status"],
                "PROMOTION_NOT_ALLOWED",
            )
            self.assertEqual(
                report["branches"][1]["observed_gate"]["status"],
                "LEGACY_ARTIFACT_NO_STANDARD_GATE",
            )
            self.assertFalse(manifest["holdout_opened"])
            self.assertFalse(manifest["ml_training_performed"])
            self.assertFalse(manifest["orders_enabled"])
            with self.assertRaises(FileExistsError):
                build_research_decision_closeout(
                    registry_path=registry,
                    output_root=root / "decisions",
                    report_id="closeout-01",
                )

    def test_closeout_rejects_tampering_and_opened_holdout(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            tampered = _artifact(
                root / "artifacts" / "tampered-01",
                research_id="tampered-01",
                promotion=None,
            )
            (tampered / "report.json").write_text("{}\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                build_research_decision_closeout(
                    registry_path=_registry(root, (tampered,), name="tampered.json"),
                    output_root=root / "decisions",
                    report_id="tampered-closeout",
                )

            opened = _artifact(
                root / "artifacts" / "opened-01",
                research_id="opened-01",
                promotion=None,
                holdout_opened=True,
            )
            with self.assertRaisesRegex(ValueError, "opened/evaluated HOLDOUT"):
                build_research_decision_closeout(
                    registry_path=_registry(root, (opened,), name="opened.json"),
                    output_root=root / "decisions",
                    report_id="opened-closeout",
                )


def _artifact(
    root: Path,
    *,
    research_id: str,
    promotion: dict[str, object] | None,
    holdout_opened: bool = False,
) -> Path:
    root.mkdir(parents=True)
    report = {
        "schema_version": 1,
        "research_id": research_id,
        "holdout": {"opened": holdout_opened, "evaluated": False},
        "ml_training_performed": True,
        "orders_enabled": False,
    }
    if promotion is not None:
        report["promotion_summary"] = promotion
    report_path = root / "report.json"
    report_path.write_text(json.dumps(report) + "\n", encoding="utf-8")
    manifest = {
        "schema_version": 1,
        "research_id": research_id,
        "files": {
            "report": {
                "path": "report.json",
                "sha256": _sha256(report_path),
                "bytes": report_path.stat().st_size,
            }
        },
        "holdout_opened": holdout_opened,
        "ml_training_performed": True,
        "orders_enabled": False,
    }
    (root / "manifest.json").write_text(json.dumps(manifest) + "\n", encoding="utf-8")
    return root


def _registry(root: Path, artifacts: tuple[Path, ...], *, name: str = "registry.json") -> Path:
    branches = []
    for artifact in artifacts:
        artifact_id = artifact.name
        branches.append(
            {
                "branch_id": artifact_id,
                "title": artifact_id,
                "category": "TEST",
                "artifact_id": artifact_id,
                "artifact_path": str(artifact),
                "decision": "REJECTED",
                "reason": "TEST_GATE_FAILED",
            }
        )
    registry = {
        "schema_version": 1,
        "source": "xauusd_icmarkets_standard_research_registry",
        "scope": "TEST_SCOPE",
        "instrument": "XAUUSD",
        "broker": "ICMarkets Demo",
        "pricing_type": "STANDARD",
        "branches": branches,
        "final_decision": {
            "status": "NO_CURRENT_CANDIDATE_PROMOTED",
            "reason": "TEST",
        },
    }
    path = root / name
    path.write_text(json.dumps(registry) + "\n", encoding="utf-8")
    return path


def _read(path: Path) -> dict[str, object]:
    return json.loads(path.read_text(encoding="utf-8"))


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()
