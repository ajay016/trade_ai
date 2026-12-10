"""Independent LONG/SHORT utility scoring and deterministic arbitration."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class SideForecast:
    """One side-specific forecast contract; no order authority is carried."""

    side: str
    expected_gross_ticks: Decimal
    estimated_round_trip_cost_ticks: Decimal
    uncertainty_penalty_ticks: Decimal
    probability_positive_after_cost: Decimal
    evidence_rows: int
    quality_state: str

    def __post_init__(self) -> None:
        if self.side not in {"LONG", "SHORT"}:
            raise ValueError("forecast side must be LONG or SHORT")
        decimals = (
            self.expected_gross_ticks,
            self.estimated_round_trip_cost_ticks,
            self.uncertainty_penalty_ticks,
            self.probability_positive_after_cost,
        )
        if any(not value.is_finite() for value in decimals):
            raise ValueError("forecast values must be finite")
        if self.estimated_round_trip_cost_ticks < 0 or self.uncertainty_penalty_ticks < 0:
            raise ValueError("cost and uncertainty cannot be negative")
        if not Decimal("0") <= self.probability_positive_after_cost <= Decimal("1"):
            raise ValueError("probability must be between zero and one")
        if self.evidence_rows < 0:
            raise ValueError("evidence rows cannot be negative")
        if self.quality_state not in {"OK", "DEGRADED", "BLOCKED"}:
            raise ValueError("unsupported forecast quality state")


@dataclass(frozen=True, slots=True)
class ArbitrationConfig:
    """Reviewed gates supplied by a future development-only protocol."""

    minimum_net_utility_ticks: Decimal
    minimum_probability_positive_after_cost: Decimal
    minimum_direction_margin_ticks: Decimal
    minimum_evidence_rows: int

    def __post_init__(self) -> None:
        decimals = (
            self.minimum_net_utility_ticks,
            self.minimum_probability_positive_after_cost,
            self.minimum_direction_margin_ticks,
        )
        if any(not value.is_finite() for value in decimals):
            raise ValueError("arbitration values must be finite")
        if self.minimum_net_utility_ticks < 0 or self.minimum_direction_margin_ticks < 0:
            raise ValueError("utility and margin gates cannot be negative")
        if not Decimal("0") <= self.minimum_probability_positive_after_cost <= Decimal("1"):
            raise ValueError("probability gate must be between zero and one")
        if self.minimum_evidence_rows <= 0:
            raise ValueError("minimum evidence rows must be positive")


@dataclass(frozen=True, slots=True)
class SideOpportunityScore:
    side: str
    net_utility_ticks: Decimal
    probability_positive_after_cost: Decimal
    eligible: bool
    reason_codes: tuple[str, ...]

    def json(self) -> dict[str, object]:
        value = asdict(self)
        value["net_utility_ticks"] = str(self.net_utility_ticks)
        value["probability_positive_after_cost"] = str(
            self.probability_positive_after_cost
        )
        value["reason_codes"] = list(self.reason_codes)
        return value


@dataclass(frozen=True, slots=True)
class TwoSidedDecision:
    action: str
    decision_code: str
    selected_side: str | None
    selected_net_utility_ticks: Decimal | None
    utility_margin_ticks: Decimal | None
    long_score: SideOpportunityScore
    short_score: SideOpportunityScore

    def json(self) -> dict[str, object]:
        return {
            "action": self.action,
            "decision_code": self.decision_code,
            "selected_side": self.selected_side,
            "selected_net_utility_ticks": (
                str(self.selected_net_utility_ticks)
                if self.selected_net_utility_ticks is not None
                else None
            ),
            "utility_margin_ticks": (
                str(self.utility_margin_ticks)
                if self.utility_margin_ticks is not None
                else None
            ),
            "long_score": self.long_score.json(),
            "short_score": self.short_score.json(),
        }


def score_side(
    forecast: SideForecast, *, config: ArbitrationConfig
) -> SideOpportunityScore:
    """Score one direction without inspecting or depending on the other side."""

    net = (
        forecast.expected_gross_ticks
        - forecast.estimated_round_trip_cost_ticks
        - forecast.uncertainty_penalty_ticks
    )
    reasons: list[str] = []
    if forecast.quality_state != "OK":
        reasons.append("QUALITY_NOT_OK")
    if forecast.evidence_rows < config.minimum_evidence_rows:
        reasons.append("INSUFFICIENT_EVIDENCE")
    if net < config.minimum_net_utility_ticks:
        reasons.append("UTILITY_BELOW_GATE")
    if (
        forecast.probability_positive_after_cost
        < config.minimum_probability_positive_after_cost
    ):
        reasons.append("PROBABILITY_BELOW_GATE")
    return SideOpportunityScore(
        side=forecast.side,
        net_utility_ticks=net,
        probability_positive_after_cost=forecast.probability_positive_after_cost,
        eligible=not reasons,
        reason_codes=tuple(reasons),
    )


def arbitrate_two_sided(
    long_forecast: SideForecast,
    short_forecast: SideForecast,
    *,
    config: ArbitrationConfig,
) -> TwoSidedDecision:
    """Combine independent side scores into LONG, SHORT, or auditable NO_TRADE."""

    if long_forecast.side != "LONG" or short_forecast.side != "SHORT":
        raise ValueError("arbiter requires one LONG and one SHORT forecast")
    long = score_side(long_forecast, config=config)
    short = score_side(short_forecast, config=config)
    all_reasons = set((*long.reason_codes, *short.reason_codes))
    if "QUALITY_NOT_OK" in all_reasons:
        return _no_trade("NO_TRADE_QUALITY", long, short)
    if "INSUFFICIENT_EVIDENCE" in all_reasons:
        return _no_trade("NO_TRADE_EVIDENCE", long, short)
    if not long.eligible and not short.eligible:
        gross_edge_exists = (
            long_forecast.expected_gross_ticks > 0
            or short_forecast.expected_gross_ticks > 0
        )
        code = "NO_TRADE_COST_OR_UNCERTAINTY" if gross_edge_exists else "NO_TRADE_NO_EDGE"
        return _no_trade(code, long, short)
    if long.eligible and not short.eligible:
        return _select("LONG", long, short, margin=None)
    if short.eligible and not long.eligible:
        return _select("SHORT", long, short, margin=None)

    margin = abs(long.net_utility_ticks - short.net_utility_ticks)
    if margin < config.minimum_direction_margin_ticks or margin == 0:
        return _no_trade("NO_TRADE_CONFLICT", long, short, margin=margin)
    selected = "LONG" if long.net_utility_ticks > short.net_utility_ticks else "SHORT"
    return _select(selected, long, short, margin=margin)


def _select(
    side: str,
    long: SideOpportunityScore,
    short: SideOpportunityScore,
    *,
    margin: Decimal | None,
) -> TwoSidedDecision:
    score = long if side == "LONG" else short
    return TwoSidedDecision(
        action=side,
        decision_code=f"OPEN_{side}",
        selected_side=side,
        selected_net_utility_ticks=score.net_utility_ticks,
        utility_margin_ticks=margin,
        long_score=long,
        short_score=short,
    )


def _no_trade(
    code: str,
    long: SideOpportunityScore,
    short: SideOpportunityScore,
    *,
    margin: Decimal | None = None,
) -> TwoSidedDecision:
    return TwoSidedDecision(
        action="NO_TRADE",
        decision_code=code,
        selected_side=None,
        selected_net_utility_ticks=None,
        utility_margin_ticks=margin,
        long_score=long,
        short_score=short,
    )
