"""Point-in-time FRED coverage rules for the hybrid XAUUSD context branch."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Iterable, Mapping, Sequence

from trading_app.macro_data.asof import resolve_as_of
from trading_app.macro_data.schemas import MacroObservation


def audit_hybrid_fred_asof(
    *,
    observations: Iterable[MacroObservation],
    checkpoints: Sequence[datetime],
    required_series: Sequence[str],
    auxiliary_series: Sequence[str],
    maximum_age_days: int,
    required_coverage: float,
) -> dict[str, Any]:
    """Measure strict availability and age without storing observation values."""

    if not checkpoints:
        raise ValueError("hybrid FRED audit requires at least one checkpoint")
    if maximum_age_days < 0:
        raise ValueError("maximum FRED age cannot be negative")
    if not 0 < required_coverage <= 1:
        raise ValueError("required FRED coverage must be in (0, 1]")
    if any(point.tzinfo is None for point in checkpoints):
        raise ValueError("hybrid FRED checkpoints must be timezone-aware")
    ordered = tuple(point.astimezone(UTC) for point in checkpoints)
    if any(current <= previous for previous, current in zip(ordered, ordered[1:])):
        raise ValueError("hybrid FRED checkpoints must be unique and increasing")
    required = tuple(required_series)
    auxiliary = tuple(auxiliary_series)
    if not required or set(required) & set(auxiliary):
        raise ValueError("required and auxiliary FRED series must be distinct")
    values = tuple(observations)
    allowed = set(required) | set(auxiliary)
    unexpected = sorted({row.series_id for row in values} - allowed)
    if unexpected:
        raise ValueError(f"unexpected FRED series in hybrid snapshot: {unexpected}")

    per_series = {
        series: {
            "requirement": "REQUIRED" if series in required else "AUXILIARY",
            "strict_available_count": 0,
            "within_maximum_age_count": 0,
            "missing_count": 0,
            "stale_count": 0,
            "ages_days": [],
            "selected_observation_dates": set(),
            "availability_bases": set(),
        }
        for series in required + auxiliary
    }
    all_required_strict = 0
    all_required_fresh = 0
    for checkpoint in ordered:
        selected = resolve_as_of(values, checkpoint).values
        strict_ok = True
        fresh_ok = True
        for series, bucket in per_series.items():
            observation = selected.get(series)
            if observation is None:
                bucket["missing_count"] += 1
                if series in required:
                    strict_ok = False
                    fresh_ok = False
                continue
            age = (checkpoint.date() - observation.observation_date).days
            if age < 0:
                raise ValueError("FRED as-of selection used a future observation date")
            bucket["strict_available_count"] += 1
            bucket["ages_days"].append(age)
            bucket["selected_observation_dates"].add(
                observation.observation_date.isoformat()
            )
            bucket["availability_bases"].add(observation.availability_basis.value)
            if age <= maximum_age_days:
                bucket["within_maximum_age_count"] += 1
            else:
                bucket["stale_count"] += 1
                if series in required:
                    fresh_ok = False
        all_required_strict += int(strict_ok)
        all_required_fresh += int(strict_ok and fresh_ok)

    count = len(ordered)
    series_reports = {}
    for series, bucket in per_series.items():
        ages = list(bucket.pop("ages_days"))
        selected_dates = sorted(bucket.pop("selected_observation_dates"))
        bases = sorted(bucket.pop("availability_bases"))
        series_reports[series] = {
            **bucket,
            "strict_coverage_fraction": bucket["strict_available_count"] / count,
            "fresh_coverage_fraction": bucket["within_maximum_age_count"] / count,
            "minimum_age_days": min(ages) if ages else None,
            "maximum_age_days": max(ages) if ages else None,
            "selected_unique_observation_date_count": len(selected_dates),
            "first_selected_observation_date": selected_dates[0] if selected_dates else None,
            "last_selected_observation_date": selected_dates[-1] if selected_dates else None,
            "availability_bases": bases,
        }
    strict_fraction = all_required_strict / count
    fresh_fraction = all_required_fresh / count
    passed = fresh_fraction >= required_coverage
    return {
        "checkpoint_count": count,
        "first_checkpoint": ordered[0].isoformat(),
        "last_checkpoint": ordered[-1].isoformat(),
        "checkpoint_policy": "EARLIEST_XAUUSD_M1_BAR_ON_EACH_COMMON_TRADING_DATE",
        "maximum_fred_age_days": maximum_age_days,
        "required_coverage_fraction": required_coverage,
        "all_required_strict_available_count": all_required_strict,
        "all_required_strict_coverage_fraction": strict_fraction,
        "all_required_fresh_count": all_required_fresh,
        "all_required_fresh_coverage_fraction": fresh_fraction,
        "per_series": series_reports,
        "gate_passed": passed,
    }
