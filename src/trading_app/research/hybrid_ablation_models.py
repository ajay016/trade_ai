"""Paired gates for the locked price-only versus hybrid-context models."""

from __future__ import annotations

from typing import Any, Mapping


def selected_binary_metrics(report: Mapping[str, Any]) -> Mapping[str, Any]:
    """Return metrics for the later-TRAIN-selected weighting variant."""

    variant = str(report["selected_weighting_variant"])
    return report["candidate_reports"][variant]["validation_metrics"]


def paired_binary_checks(
    *,
    control_report: Mapping[str, Any],
    treatment_report: Mapping[str, Any],
    gates: Mapping[str, Any],
) -> dict[str, Any]:
    """Compare paired validation probabilities without selecting on validation."""

    control = selected_binary_metrics(control_report)
    treatment = selected_binary_metrics(treatment_report)
    auc_delta = float(treatment["roc_auc"]) - float(control["roc_auc"])
    brier_ratio = _safe_ratio(treatment["brier"], control["brier"])
    log_loss_ratio = _safe_ratio(treatment["log_loss"], control["log_loss"])
    checks = {
        "treatment_absolute_gate": treatment_report.get("status") == "PASS",
        "roc_auc_delta": auc_delta >= float(gates["minimum_roc_auc_delta"]),
        "brier_ratio": brier_ratio <= float(gates["maximum_brier_ratio_to_control"]),
        "log_loss_ratio": log_loss_ratio
        <= float(gates["maximum_log_loss_ratio_to_control"]),
    }
    return {
        "control_validation_metrics": dict(control),
        "treatment_validation_metrics": dict(treatment),
        "treatment_minus_control_roc_auc": _round(auc_delta),
        "treatment_to_control_brier_ratio": _round(brier_ratio),
        "treatment_to_control_log_loss_ratio": _round(log_loss_ratio),
        "checks": checks,
        "status": "PASS" if all(checks.values()) else "REJECT",
    }


def paired_regression_checks(
    *,
    control_report: Mapping[str, Any],
    treatment_report: Mapping[str, Any],
    gates: Mapping[str, Any],
) -> dict[str, Any]:
    """Compare paired validation magnitude errors under the frozen gate."""

    control = control_report["validation_metrics"]
    treatment = treatment_report["validation_metrics"]
    mae_ratio = _safe_ratio(
        treatment["mae_normalized"], control["mae_normalized"]
    )
    checks = {
        "treatment_absolute_gate": treatment_report.get("status") == "PASS",
        "mae_ratio": mae_ratio <= float(gates["maximum_mae_ratio_to_control"]),
    }
    return {
        "control_validation_metrics": dict(control),
        "treatment_validation_metrics": dict(treatment),
        "treatment_to_control_mae_ratio": _round(mae_ratio),
        "checks": checks,
        "status": "PASS" if all(checks.values()) else "REJECT",
    }


def summarize_side_horizon(
    *,
    fold_reports: Mapping[str, Mapping[str, Any]],
    minimum_passing_folds: int,
    final_two_folds: tuple[str, str] = ("fold_4", "fold_5"),
) -> dict[str, Any]:
    """Apply the predeclared 4/5 and final-two-fold package rule."""

    passed = [name for name, report in fold_reports.items() if report["status"] == "PASS"]
    final_two_pass = all(fold_reports[name]["status"] == "PASS" for name in final_two_folds)
    package_pass = len(passed) >= minimum_passing_folds and final_two_pass
    return {
        "passed_fold_count": len(passed),
        "passed_folds": passed,
        "minimum_passing_folds": minimum_passing_folds,
        "final_two_folds": list(final_two_folds),
        "final_two_folds_passed": final_two_pass,
        "status": "PASS" if package_pass else "REJECT",
    }


def summarize_branch(groups: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """Require at least one passed LONG and one passed SHORT package."""

    passed_long = [
        key for key, value in groups.items()
        if value["side"] == "LONG" and value["package_summary"]["status"] == "PASS"
    ]
    passed_short = [
        key for key, value in groups.items()
        if value["side"] == "SHORT" and value["package_summary"]["status"] == "PASS"
    ]
    passed = bool(passed_long and passed_short)
    return {
        "passed_long_packages": passed_long,
        "passed_short_packages": passed_short,
        "status": "PASS" if passed else "REJECT",
    }


def _safe_ratio(numerator: object, denominator: object) -> float:
    parsed = float(denominator)
    if parsed <= 0:
        raise ValueError("paired metric denominator must be positive")
    return float(numerator) / parsed


def _round(value: float) -> float:
    return round(float(value), 12)
