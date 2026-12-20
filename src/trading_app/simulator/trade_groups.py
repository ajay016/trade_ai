"""Offline XAUUSD trade groups. Integer prices in .01 ticks, volumes in .01 lots.

One tick on one centilot is one USD cent for the bound 100-ounce contract.
No terminal, order interface, clock service, chat or portfolio state.
"""

from dataclasses import asdict, dataclass

MAX_GAP_MS = 5000
ENTRY_WAIT_MS = 250
PROTECTION_WINDOW_MS = 10_000


@dataclass(frozen=True)
class Plan:
    lots_100: tuple[int, ...] = (6, 4)
    targets: tuple[int, ...] = (500, 1000)
    stop: int = 500

    def __post_init__(self):
        if (len(self.targets) not in (2, 3) or len(self.targets) != len(self.lots_100)
                or any(type(x) is not int or x <= 0
                       for x in (*self.targets, *self.lots_100, self.stop))
                or any(a >= b for a, b in zip(self.targets, self.targets[1:]))):
            raise ValueError("need two or three positive allocations with increasing targets")


PLANS = {"two": Plan(), "three": Plan((6, 2, 2), (500, 1000, 1500))}


@dataclass(frozen=True)
class Rules:
    slip: int = 1
    commission_cents_per_lot_side: int = 0
    minimum: int = 1
    maximum: int = 10000
    step: int = 1
    stops: int = 0
    freeze: int = 0
    protection_ms: int = 250

    def __post_init__(self):
        if (any(type(x) is not int or x < 0 for x in asdict(self).values())
                or not 0 < self.minimum <= self.maximum or not self.step):
            raise ValueError("invalid execution rules")


@dataclass
class Leg:
    volume_100: int
    entry: int
    original_sl: int
    tp: int
    protected_ms: int | None = None
    exit_ms: int | None = None
    reason: str | None = None
    fill: int | None = None
    net_cents: int | None = None
    deferrals: int = 0
    retry_ms: int = 0


class Group:
    """Feed ordered quotes until settled or evidence runs out. Never time-close a leg."""

    def __init__(self, decision_ms, side, plan, rules=Rules(), *, reference_ms, initial_stop=None):
        if side not in ("LONG", "SHORT"):
            raise ValueError("unsupported direction")
        if initial_stop is not None and (type(initial_stop) is not int or initial_stop <= 0):
            raise ValueError("absolute stop must be a positive integer price in ticks")
        # An absolute level belongs to the chart at decision time, not to the later fill.
        self.initial_stop = initial_stop
        self.sign = 1 if side == "LONG" else -1
        self.side, self.plan, self.rules = side, plan, rules
        self.decision, self.last = decision_ms, reference_ms
        self.entry_ms = self.request_ms = self.end = self.reason = None
        self.legs = []
        if any(v < rules.minimum or v > rules.maximum or v % rules.step for v in plan.lots_100):
            self.interrupt("VOLUME_REJECTED", decision_ms)
        elif reference_ms is None or not 0 < decision_ms - reference_ms <= MAX_GAP_MS:
            self.interrupt("NO_FRESH_REFERENCE", decision_ms)

    def interrupt(self, reason, at):
        # Preserve already realized events; no fictitious liquidation at the last price.
        if self.end is None:
            self.reason, self.end = reason, at

    def _open(self, at, bid, ask):
        s, r = self.sign, self.rules
        entry = (ask if s == 1 else bid) + s * r.slip
        stop = self.initial_stop if self.initial_stop is not None else entry - s * self.plan.stop
        quote = bid if s == 1 else ask
        if self.initial_stop is not None and s * (quote-stop) <= max(r.stops, r.freeze):
            self.interrupt("STRUCTURAL_DISTANCE_REJECTED", at)
            return
        targets = [entry + s * distance for distance in self.plan.targets]
        if (min(entry, stop, *targets) <= 0 or s * (quote - stop) <= r.stops
                or any(s * (p - quote) <= r.stops for p in targets)):
            self.interrupt("ENTRY_DISTANCE_REJECTED", at)
            return
        self.entry_ms = at
        self.legs = [Leg(v, entry, stop, p)
                     for v, p in zip(self.plan.lots_100, targets, strict=True)]

    def _close(self, leg, at, price, reason):
        leg.fill = price - self.sign * self.rules.slip
        leg.reason, leg.exit_ms = reason, at
        # Both sides of commission rounded once per allocation, half-up to cents.
        fees = (2 * self.rules.commission_cents_per_lot_side * leg.volume_100 + 50) // 100
        leg.net_cents = self.sign * (leg.fill - leg.entry) * leg.volume_100 - fees

    def _protect(self, leg, at, quote):
        r, s = self.rules, self.sign
        if (at < max(leg.retry_ms, self.request_ms + r.protection_ms)
                or at > self.request_ms + PROTECTION_WINDOW_MS):
            return
        # Mirror the fresh P2 TP1-to-entry policy. If the quote has already
        # crossed, closing at market is different from a retroactive zero loss.
        distance = max(r.freeze, r.stops)
        remaining = s * (leg.tp - quote)
        favorable = s * (quote - leg.entry)
        frozen = r.freeze and min(remaining, abs(quote - leg.original_sl)) <= r.freeze
        if frozen or (favorable > 0 and min(favorable, remaining) <= distance):
            leg.retry_ms = at + min(30, 2**min(leg.deferrals, 5)) * 1000
            leg.deferrals += 1
        elif favorable <= 0:
            self._close(leg, at, quote, "CROSSED_ENTRY")
        else:
            leg.protected_ms = at

    def observe_tie(self, at, quotes):
        """Advance only time if *every* ordering has exactly the same non-event."""
        if self.end is not None:
            return
        if at < self.decision or at <= self.last:
            raise ValueError("quotes must be distinct, ordered and post-decision")
        if at - self.last > MAX_GAP_MS:
            self.interrupt("QUOTE_GAP", self.last + MAX_GAP_MS)
            return
        # Even prices far from targets might change an entry or protection attempt.
        open_legs = [leg for leg in self.legs if not leg.reason]
        if (not open_legs or len(quotes) < 2
                or (self.request_ms is not None and any(
                    leg.protected_ms is None for leg in open_legs))):
            self.interrupt("INVALID_OR_UNORDERED", at)
            return
        for bid, ask in quotes:
            price = bid if self.sign == 1 else ask
            for leg in open_legs:
                stop = leg.entry if leg.protected_ms is not None else leg.original_sl
                if (bid <= 0 or ask < bid or self.sign * (price - stop) <= 0
                        or self.sign * (leg.tp - price) <= 0):
                    self.interrupt("INVALID_OR_UNORDERED", at)
                    return
        self.last = at

    def observe(self, at, bid, ask):
        """One unambiguous market observation, in ascending millisecond order."""
        if self.end is not None:
            return
        if at < self.decision or at <= self.last:
            raise ValueError("quotes must be distinct, ordered and post-decision")
        if at - self.last > MAX_GAP_MS:
            self.interrupt("QUOTE_GAP", self.last + MAX_GAP_MS)
            return
        if bid <= 0 or ask < bid:
            self.interrupt("INVALID_QUOTE", at)
            return
        self.last = at
        if not self.legs:
            # A breach during simulated latency invalidates the pending idea, even
            # if the market recovers by the time the first fill is possible.
            quote = bid if self.sign == 1 else ask
            if self.initial_stop is not None and self.sign * (quote-self.initial_stop) <= 0:
                self.interrupt("INVALIDATED_BEFORE_FILL", at)
                return
            if at < self.decision + ENTRY_WAIT_MS:
                return
            if at > self.decision + MAX_GAP_MS:
                self.interrupt("NO_TIMELY_FILL", self.decision + MAX_GAP_MS)
                return
            self._open(at, bid, ask)
            return

        quote = bid if self.sign == 1 else ask
        # Native exits have priority over a stop change arriving on this quote.
        # A jump through several TPs settles every touched target, once.
        for leg in self.legs:
            if leg.reason:
                continue
            protected = leg.protected_ms is not None
            stop = leg.entry if protected else leg.original_sl
            if self.sign * (quote - stop) <= 0:
                self._close(leg, at, quote, "ENTRY_STOP" if protected else "ORIGINAL_SL")
            elif self.sign * (quote - leg.tp) >= 0:
                self._close(leg, at, leg.tp, "TARGET")
        if self.legs[0].reason == "TARGET":
            if self.request_ms is None and any(not x.reason for x in self.legs[1:]):
                self.request_ms = at
            for leg in self.legs[1:]:
                if not leg.reason and leg.protected_ms is None:
                    self._protect(leg, at, quote)
        if all(leg.reason for leg in self.legs):
            self.end = at

    def result(self):
        if self.end is None:
            raise ValueError("group still open; supply more quotes or an evidence boundary")
        status = "NO_FILL" if not self.legs else "UNRESOLVED" if self.reason else "SETTLED"
        realized = sum(leg.net_cents or 0 for leg in self.legs)
        return dict(side=self.side, decision_ms=self.decision, entry_ms=self.entry_ms,
                    protection_requested_ms=self.request_ms, status=status, reason=self.reason,
                    evidence_end_ms=self.end, legs=[asdict(x) for x in self.legs],
                    realized_cents=realized if self.legs else None,
                    group_net_cents=realized if status == "SETTLED" else None)
