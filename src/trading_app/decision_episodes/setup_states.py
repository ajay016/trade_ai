"""Causal repeated-level evidence and independent descriptive setup machines.

All measurements describe completed candles; TRIGGERED is not an order or a
probability of success. Current reconstructions never rewrite previous snapshots.
"""

from dataclasses import dataclass
from math import isfinite

from trading_app.decision_episodes.chart_features import Bar, ChartState, FrameAggregator

VERSION = "graph_setups_component_v1"
FAMILIES = (
    "TREND_PULLBACK", "ZONE_OR_CHANNEL_REJECTION", "BREAKOUT_RETEST",
    "FAILED_BREAK_RECLAIM", "RANGE_REVERSAL", "STRUCTURAL_TRANSITION",
)
SETUP_FRAMES = {"M5": 5, "M15": 15, "M30": 30, "H1": 60}
TERMINAL = {"FAILED", "INVALIDATED", "EXPIRED"}
RULES = {
    "pivot_scales": [2, 5], "side_order": ["LONG", "SHORT"],
    "cluster_tolerance_V_at_confirmation": 0.25, "zone_band_half_width_V": 0.25,
    "touch_minimum_bar_separation": 3, "departure_beyond_band_V": 0.5,
    "touch_history": "CURRENT_ASOF_GEOMETRY_FROM_EARLIEST_MEMBER_PIVOT; NEVER_REWRITE_PAST_ROWS",
    "warmup_pivots": "EXCLUDE_FROM_ZONES_IF_V_UNKNOWN_AT_CONFIRMATION",
    "channel_history": "CURRENT_ASOF_LINES_FROM_EARLIEST_OF_LAST3_HIGH_AND_LOW_PIVOTS",
    "channel_contact": "ABS_EXTREME_MINUS_LINE_LE_0.25V",
    "scale_after_geometry_confirmation": "CURRENT_COMPLETED_BAR_V_FOR_DESCRIPTIVE_TOUCH_RECONSTRUCTION",
    "zone_or_channel_choice": "NEAREST_CLOSE_THEN_ZONE_BEFORE_CHANNEL_THEN_OLDEST_ZONE",
    "repeated_zone_origin": "NEW_SEPARATED_TOUCH_WITH_AT_LEAST_TWO_EARLIER_TOUCHES",
    "active_context": "FROZEN_LEVEL_V_AND_ORIGIN; NEW_CONTEXT_REQUIRED_ONLY_TO_FORM",
    "missing_bar": "RESET_ALL_STATE; DO_NOT_CARRY_ACTIVE_SETUP_ACROSS_UNKNOWN_GAP",
    "trigger_on_origin": "REJECTION_AND_RECLAIM_ALLOWED; RETEST_REQUIRES_LATER_BAR",
    "trigger_window_inclusive": {"BREAKOUT_RETEST": 5, "STRUCTURAL_TRANSITION": 5,
                                  "FAILED_BREAK_RECLAIM": 3},
    "lifetime_bars": 10,
    "physical_rows": "ONE_COMPLETE_FRAME_SNAPSHOT_WITH_24_STATES; NO_FORWARD_FILL_ACROSS_GAPS",
    "higher_frames": "H4_D1_ABSENT_WITH_UNBOUND_TRADING_CALENDAR; NO_FABRICATED_ROWS",
}


def intersects(bar: Bar, center: float, scale: float) -> bool:
    return bar.low <= center + 0.25 * scale and bar.high >= center - 0.25 * scale


def separated_touches(history: list[tuple[int, Bar]], *, center: float, scale: float,
                      slope: float = 0.0, anchor: int = 0, kind: str | None = None) -> dict:
    """Reconstruct separated visits to geometry known NOW, not past live signals.

    An intervening departure must occur on an earlier candle than the new touch;
    the current candle's close cannot justify its own touch retrospectively.
    """
    if scale <= 0 or not isfinite(scale):
        raise ValueError("touch scale must be finite and positive")
    count, last, departed = 0, None, False
    before_current, new_current, contact_current = 0, False, False
    for index, bar in history:
        level = center + slope * (index - anchor)
        contact = (abs((bar.high if kind == "HIGH" else bar.low) - level) <= 0.25 * scale
                   if kind else intersects(bar, level, scale))
        before_current = count
        new_current = contact and (last is None or (index - last >= 3 and departed))
        if new_current:
            count += 1
            last, departed = index, False
        elif last is not None and abs(bar.close - level) >= 0.75 * scale:
            departed = True
        contact_current = contact
    return {"count": count, "earlier_count": before_current, "third_touch": count >= 3,
            "new_touch": new_current, "contact": contact_current,
            "age_bars": history[-1][0] - last if history and last is not None else None}


@dataclass(frozen=True)
class ConfirmedLevel:
    ordinal: int
    price: float
    confirmation_scale: float | None


def cluster_levels(points: list[ConfirmedLevel]) -> list[dict]:
    """Oldest-first last20 pivots, nearest eligible running mean, oldest tie."""
    zones: list[dict] = []
    for point in points[-20:]:
        if point.confirmation_scale is None:
            continue
        candidates = [(abs(point.price - z["center"]), i) for i, z in enumerate(zones)
                      if abs(point.price - z["center"]) <= 0.25 * point.confirmation_scale]
        if candidates:
            _, index = min(candidates)
            zone = zones[index]
            zone["members"] += 1
            zone["sum"] += point.price
            zone["center"] = zone["sum"] / zone["members"]
        else:
            zones.append({"center": point.price, "sum": point.price, "members": 1,
                          "first_ordinal": point.ordinal})
    return [{k: v for k, v in zone.items() if k != "sum"} for zone in zones]


class LevelEvidence:
    """Retain confirmation-time scales; measure zones/channels only as of now."""

    def __init__(self):
        self.scales = {}
        self.history: list[tuple[int, Bar]] = []

    def update(self, chart: ChartState, values: dict) -> dict:
        self.history.append((chart.ordinal, chart.bars[-1]))
        scale = values["V"]
        live_keys = set()
        earliest = chart.ordinal - 20
        for (k, kind), points in chart.pivots.items():
            for p in points:
                key = k, kind, p.ordinal
                live_keys.add(key)
                if key not in self.scales:
                    # Record a null if confirmation preceded volatility warmup;
                    # do not assign a later, hindsight confirmation scale.
                    self.scales[key] = scale
                earliest = min(earliest, p.ordinal)
        self.scales = {key: value for key, value in self.scales.items() if key in live_keys}
        self.history = [(i, b) for i, b in self.history if i >= earliest]
        if scale is None:
            return {"missing_reason": "VOLATILITY_WARMUP", "scales": {}}
        output = {}
        for k in (2, 5):
            record = {"zones": {}, "channels": {}, "unscaled_pivots": {}}
            for kind in ("HIGH", "LOW"):
                points = [ConfirmedLevel(p.ordinal, p.price, self.scales[k, kind, p.ordinal])
                          for p in chart.pivots[k, kind]]
                record["unscaled_pivots"][kind] = sum(p.confirmation_scale is None for p in points)
                zones = cluster_levels(points)
                for zone in zones:
                    history = [(i, b) for i, b in self.history if i >= zone["first_ordinal"]]
                    zone["touches"] = separated_touches(history, center=zone["center"], scale=scale)
                record["zones"][kind] = zones
            channel = values[f"k{k}_channel"]
            if channel is not None:
                first = min(chart.pivots[k, kind][-3].ordinal for kind in ("HIGH", "LOW"))
                history = [(i, b) for i, b in self.history if i >= first]
                for kind, name in (("HIGH", "upper"), ("LOW", "lower")):
                    record["channels"][kind] = {
                        "center": channel[name],
                        "touches": separated_touches(history, center=channel[name], scale=scale,
                            slope=channel[name + "_slope_V"] * scale, anchor=chart.ordinal, kind=kind),
                    }
            output[str(k)] = record
        return {"missing_reason": None, "scales": output}


class SetupMachine:
    """One independent side/family/scale lifecycle; no model or risk authority."""

    def __init__(self, side: str, family: str):
        if side not in ("LONG", "SHORT") or family not in FAMILIES:
            raise ValueError("invalid setup identity")
        self.side, self.family = side, family
        self.sign = 1 if side == "LONG" else -1
        self.reset()

    def reset(self):
        self.state = "ABSENT"
        self.level = self.scale = self.origin = self.origin_at = None
        self.touch_count = None
        self.source = None

    def _candidate(self, b: Bar, v: dict, evidence: dict, k: int, previous_structure):
        sign, scale = self.sign, v["V"]
        if scale is None:
            return None, None, None, "VOLATILITY_WARMUP"
        kind = "LOW" if sign == 1 else "HIGH"
        structure = v[f"k{k}_structure"]
        level = v[f"k{k}_{kind.lower()}_price"]
        prior_support = v["prior20_low" if sign == 1 else "prior20_high"]
        prior_break = v["prior20_high" if sign == 1 else "prior20_low"]
        adverse_extreme = b.low if sign == 1 else b.high
        family = self.family
        if family == "TREND_PULLBACK":
            if structure is None or level is None:
                return None, None, None, "NEED_CONFIRMED_STRUCTURE"
            if structure == ("UP" if sign == 1 else "DOWN") and intersects(b, level, scale):
                return level, None, "LATEST_CONFIRMED_SWING", None
        elif family == "ZONE_OR_CHANNEL_REJECTION":
            e = evidence["scales"].get(str(k))
            if e is None:
                return None, None, None, evidence["missing_reason"]
            choices = []
            for z in e["zones"][kind]:
                if z["touches"]["earlier_count"] >= 2 and z["touches"]["new_touch"]:
                    choices.append((abs(b.close - z["center"]), 0, z["first_ordinal"],
                                    z["center"], z["touches"]["count"], "REPEATED_ZONE"))
            channel = e["channels"].get(kind)
            if channel and channel["touches"]["contact"]:
                choices.append((abs(b.close - channel["center"]), 1, 0, channel["center"],
                                channel["touches"]["count"], "CHANNEL"))
            if choices:
                selected = min(choices)
                return selected[3], selected[4], selected[5], None
            if not e["zones"][kind] and channel is None:
                return None, None, None, "NO_CONFIRMED_ZONE_OR_CHANNEL"
        elif family == "BREAKOUT_RETEST":
            if prior_break is None:
                return None, None, None, "PRIOR20_WARMUP"
            if sign * (b.close - prior_break) > 0.1 * scale:
                return prior_break, None, "PRIOR20_BREAK", None
        elif family == "FAILED_BREAK_RECLAIM":
            if prior_support is None:
                return None, None, None, "PRIOR20_WARMUP"
            if sign * (adverse_extreme - prior_support) < -0.1 * scale:
                return prior_support, None, "PRIOR20_BREACH", None
        elif family == "RANGE_REVERSAL":
            if structure is None or prior_support is None or v["ema60"] is None:
                return None, None, None, "STRUCTURE_OR_EMA_WARMUP"
            if structure == "MIXED" and abs(v["ema20"] - v["ema60"]) <= 0.5 * scale and intersects(b, prior_support, scale):
                return prior_support, None, "RANGE_BOUNDARY", None
        elif family == "STRUCTURAL_TRANSITION":
            opposite = v[f"k{k}_{'high' if sign == 1 else 'low'}_price"]
            if previous_structure is None or opposite is None:
                return None, None, None, "NEED_PREVIOUS_STRUCTURE_AND_SWING"
            if previous_structure == ("DOWN" if sign == 1 else "UP") and sign * (b.close - opposite) > 0.1 * scale:
                return opposite, None, "CONFIRMED_STRUCTURE_BREAK", None
        return None, None, None, None

    def step(self, b: Bar, ordinal: int, v: dict, evidence: dict, k: int,
             previous_structure=None) -> dict:
        if self.state in TERMINAL:
            self.reset()
        missing = None
        if self.state == "ABSENT":
            level, touches, source, missing = self._candidate(b, v, evidence, k, previous_structure)
            if level is not None:
                self.state, self.level, self.scale = "FORMING", level, v["V"]
                self.origin, self.origin_at = ordinal, b.end.isoformat()
                self.touch_count, self.source = touches, source
        age = ordinal - self.origin if self.origin is not None else None
        before = self.state
        if self.state != "ABSENT":
            signed_close = self.sign * (b.close - self.level)
            body = self.sign * (b.close - b.open)
            wick = min(b.open, b.close) - b.low if self.sign == 1 else b.high - max(b.open, b.close)
            rejection = body > 0 and signed_close > 0 and wick >= body
            window = RULES["trigger_window_inclusive"].get(self.family)
            # Frozen invalidation has priority over expiration and apparent
            # triggers. No active candidate is replaced by a more flattering one.
            if signed_close < -self.scale:
                self.state = "INVALIDATED"
            elif age >= 10:
                self.state = "EXPIRED"
            elif before == "TRIGGERED":
                if signed_close < 0:
                    self.state = "FAILED"
            elif window is not None and age > window:
                self.state = "FAILED"
            elif self.family == "FAILED_BREAK_RECLAIM":
                if signed_close > 0.1 * self.scale:
                    self.state = "TRIGGERED"
            elif self.family in ("BREAKOUT_RETEST", "STRUCTURAL_TRANSITION"):
                if age > 0 and intersects(b, self.level, self.scale) and (
                    signed_close > 0 if self.family == "BREAKOUT_RETEST" else rejection
                ):
                    self.state = "TRIGGERED"
            elif rejection:
                self.state = "TRIGGERED"
        width = b.high - b.low
        wick = min(b.open, b.close) - b.low if self.sign == 1 else b.high - max(b.open, b.close)
        return {"side": self.side, "family": self.family, "state": self.state,
                "entered_triggered": self.state == "TRIGGERED" and before != "TRIGGERED",
                "origin_at": self.origin_at, "available_at": b.end.isoformat(),
                "level": self.level, "frozen_V": self.scale,
                "invalidation": self.level - self.sign * self.scale if self.level is not None else None,
                "source": self.source, "strengths": {
                    "distance_V": self.sign * (b.close - self.level) / self.scale if self.level is not None else None,
                    "touch_count": self.touch_count, "age_bars": age,
                    "rejection_wick_fraction": wick / width if width else None,
                    "break_distance_V": self.sign * (b.close - self.level) / self.scale if self.level is not None else None,
                }, "missing_reason": missing}


class SetupFrame:
    """One complete-frame stream, both pivot scales, six families and two sides."""

    def __init__(self, tick_size: float):
        self.chart = ChartState(tick_size)
        self.evidence = LevelEvidence()
        self.machines = {(k, side, family): SetupMachine(side, family)
                         for k in (2, 5) for side in ("LONG", "SHORT") for family in FAMILIES}
        self.previous_structure = {2: None, 5: None}

    def push(self, bar: Bar) -> dict:
        gap = bool(self.chart.bars and self.chart.bars[-1].end != bar.start)
        self.chart.push(bar)
        if gap:
            self.evidence = LevelEvidence()
            self.previous_structure = {2: None, 5: None}
            for machine in self.machines.values():
                machine.reset()
        values = self.chart.snapshot()["values"]
        evidence = self.evidence.update(self.chart, values)
        states = []
        for (k, side, family), machine in self.machines.items():
            row = machine.step(bar, self.chart.ordinal, values, evidence, k, self.previous_structure[k])
            states.append({"pivot_k": k, **row})
        self.previous_structure = {k: values[f"k{k}_structure"] for k in (2, 5)}
        return {"available_at": bar.end.isoformat(), "input_end": bar.end.isoformat(),
                "input_start": bar.start.isoformat(), "evidence": evidence, "setups": states,
                "reset_for_unknown_gap": gap, "gap_resets": self.chart.gap_resets}


class SetupStream:
    def __init__(self, tick_size: float):
        self.aggregators = {name: FrameAggregator(minutes) for name, minutes in SETUP_FRAMES.items()}
        self.frames = {name: SetupFrame(tick_size) for name in SETUP_FRAMES}

    def push(self, bar: Bar) -> list[dict]:
        output = []
        for name, aggregator in self.aggregators.items():
            complete = aggregator.push(bar)
            if complete is not None:
                output.append({"timeframe": name, **self.frames[name].push(complete)})
        return output
