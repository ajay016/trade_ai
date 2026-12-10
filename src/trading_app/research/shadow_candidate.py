"""Pure, order-free shadow decisions for the frozen XAUUSD candidate."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any, Mapping


@dataclass(frozen=True, slots=True)
class ShadowDecision:
    checkpoint_time: datetime
    intended_action: str
    eligibility_reasons: tuple[str, ...]
    safe_windows: int
    minimum_windows: int
    readiness_gate_passed: bool
    protocol_shadow_allowed: bool
    delivery_state: str

    def json(self) -> dict[str, object]:
        value = asdict(self)
        value["checkpoint_time"] = self.checkpoint_time.isoformat()
        value["eligibility_reasons"] = list(self.eligibility_reasons)
        return value


def decide_shadow(
    context: Mapping[str, Any], *, protocol: Mapping[str, Any],
    progress: Mapping[str, Any],
) -> ShadowDecision:
    """Evaluate intent, then independently enforce readiness/protocol gates."""

    checkpoint = datetime.fromisoformat(str(context["checkpoint_time"]))
    if checkpoint.tzinfo is None or checkpoint.utcoffset() is None:
        raise ValueError("shadow checkpoint must be timezone-aware")
    reasons: list[str] = []
    if context.get("quality_state") != "OK":
        reasons.append("QUALITY_NOT_OK")
    interval = int(protocol["candidate"]["decision_interval_minutes"])
    if checkpoint.minute % interval or checkpoint.second or checkpoint.microsecond:
        reasons.append("OFF_DECISION_CADENCE")
    features = context.get("features")
    if not isinstance(features, Mapping):
        raise ValueError("shadow context has no feature mapping")
    required = protocol["candidate"]["entry_rule"]["required_trend_directions"]
    for name, expected in required.items():
        if int(features.get(name, 0)) != int(expected):
            reasons.append(f"{name.upper()}_MISMATCH")
    maximum_spread = Decimal(
        str(protocol["candidate"]["entry_rule"]["maximum_spread_points"])
    )
    if Decimal(str(features.get("spread_points", "Infinity"))) > maximum_spread:
        reasons.append("SPREAD_LIMIT")

    intended = "LONG" if not reasons else "NO_TRADE"
    safe = int(progress["combined_safe_windows"])
    minimum = int(protocol["one_time_acceptance_gate"]["minimum_independent_positions"])
    readiness_passed = safe >= minimum
    protocol_allowed = protocol.get("shadow_mode_allowed") is True
    if intended == "NO_TRADE":
        delivery = "NO_SIGNAL"
    elif not readiness_passed:
        delivery = "BLOCKED_READINESS_GATE"
    elif not protocol_allowed:
        delivery = "BLOCKED_PROTOCOL_GATE"
    else:
        delivery = "SHADOW_SIGNAL_ALLOWED"
    return ShadowDecision(
        checkpoint_time=checkpoint,
        intended_action=intended,
        eligibility_reasons=tuple(reasons),
        safe_windows=safe,
        minimum_windows=minimum,
        readiness_gate_passed=readiness_passed,
        protocol_shadow_allowed=protocol_allowed,
        delivery_state=delivery,
    )
