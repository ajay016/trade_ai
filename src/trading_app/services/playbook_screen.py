"""One bounded, read-only development comparison. No model, MT5 or order interface."""

import argparse
import json
from collections import Counter, defaultdict, deque
from dataclasses import asdict, dataclass
from datetime import datetime
from math import sqrt
from pathlib import Path
from statistics import mean, median

from trading_app.decision_episodes.artifacts import load_protocol
from trading_app.decision_episodes.chart_dataset import iter_bars, source_chunks
from trading_app.decision_episodes.chart_features import Bar, FrameAggregator, MINUTE, utc
from trading_app.decision_episodes.playbook import M5, Reference, detect, reference, structure_retest

PROTOCOL = Path("data/research_protocols/xauusd/decision_episode_build/"
                "icmarkets-xauusd-decision-episode-build-v1-20260922-01")
DIGEST = "fd08cbd9ad53603fdbcf14869d65b864138a29131523be1aa779bb42d0c12489"
VARIANTS = ("SNIPER", "SNIPER_ACTIVITY", "HUNT_PIN", "HUNT_PIN_ACTIVITY")
HORIZONS = (15, 60, 240)


@dataclass(frozen=True)
class Point:
    bar: Bar
    block: int
    regime: str
    momentum: int
    plans: tuple[Reference, ...]


def checkpoints(minutes, folds, tick, *, video=False):
    """At the next bar use only its open. All other inputs end at or before it."""
    five, fifteen = FrameAggregator(5), FrameAggregator(15)
    recent, history = deque(maxlen=22), deque(maxlen=22)
    windows = [(utc(f["VALIDATION"][0]), utc(f["VALIDATION"][1])) for f in folds]
    index = 0
    for minute in minutes:
        m15 = fifteen.push(minute)
        bar = five.push(minute)
        if bar:
            while index < len(windows) and bar.start >= windows[index][1]:
                index += 1
            if index < len(windows) and windows[index][0] <= bar.start:
                # Do not include the pin or its confirmation in the level.
                levels = [x for x in history if x.end <= bar.start - 2 * M5][-20:]
                if (len(recent) == 22 and len(levels) == 20 and recent[-1].end == bar.start
                        and recent[0].start == bar.start - 22 * M5
                        and levels[-1].end - levels[0].start == 60 * M5
                        and bar.start - levels[-1].end < 5 * M5):
                    bars = list(recent)
                    if video:
                        candidate = structure_retest(bars, tick)
                        signals = [candidate] if candidate else []
                    else:
                        signals = detect(bars, levels, tick)
                    plans = tuple(p for s in signals if (p := reference(s, bar.start, bar.open)))
                    move = bars[-1].close - bars[-4].close
                    # Fixed bucket at 5 bps of trailing mean M5 range, never fit on outcomes.
                    bps = 10000 * sum(b.high - b.low for b in bars[-20:]) / (20 * bars[-1].close)
                    yield Point(bar, index, "wide" if bps >= 5 else "quiet",
                                int(move > 0) - int(move < 0), plans)
            recent.append(bar)
        if m15:
            history.append(m15)


def paths(points, horizon):
    n = horizon // 5
    for i, p in enumerate(points):
        j = i + n - 1
        # Each checkpoint has a complete aligned M5 candle. Missing points,
        # market breaks and validation boundaries censor, never forward-fill.
        if (j < len(points) and p.block == points[j].block
                and points[j].bar.end == p.bar.start + horizon * MINUTE):
            yield i, points[j].bar.close - p.bar.open


def first_touch(plan: Reference, path: list[Point]) -> str:
    """Recorded OHLC threshold observations only, never inferred execution."""
    lower, upper = sorted((plan.setup.stop, plan.target))
    for p in path:
        b = p.bar
        # An opening print past a threshold is observable before the extrema.
        if lower < b.open < upper:
            if b.low <= lower and b.high >= upper:
                return "ambiguous"
            if b.low > lower and b.high < upper:
                continue
            above = b.high >= upper
        else:
            above = b.open >= upper
        return "target" if above == (plan.setup.sign > 0) else "stop"
    return "neither"


def _stats(rows):
    if not rows:
        return {"n": 0}
    weeks = defaultdict(list)
    for r in rows:
        weeks[r["time"].isocalendar()[:2]].append(r["excess"])
    excess = mean(r["excess"] for r in rows)
    # Approximate clustered uncertainty, not independent-bar p-values.
    k = len(weeks)
    interval = None
    if k > 1:
        se = sqrt(k / (k - 1) * sum((sum(v) - len(v) * excess)**2
                                    for v in weeks.values())) / len(rows)
        interval = [round(excess + z * se, 5) for z in (-1.96, 1.96)]
    return {"n": len(rows), "days": len({r["time"].date() for r in rows}), "weeks": k,
            "first_chart_touch": dict(Counter(r["touch"] for r in rows)),
            "weekly_approx95": interval, "median_signed_move": round(median(r["move"] for r in rows), 5),
            **{key: round(mean(r[key] for r in rows), 5) for key in
               ("hit", "move", "momentum_hit", "momentum_move", "matched_move", "excess",
                "favorable", "adverse")}}


def summarize(rows):
    summary = _stats(rows)
    for key, values in (("side", ("LONG", "SHORT")), ("regime", ("quiet", "wide")),
                        ("period", (1, 2, 3, 4))):
        summary[key] = {str(v): _stats([r for r in rows if r[key] == v]) for v in values}
    return summary


def decision(summary):
    if summary["n"] < 100 or summary["weeks"] < 12:
        return "INSUFFICIENT"
    positive = sum(p.get("excess", 0) > 0 for p in summary["period"].values())
    if (summary["weekly_approx95"][0] > 0 and positive >= 3 and
            summary["move"] > max(0, summary["momentum_move"])
            and summary["hit"] > max(0.5, summary["momentum_hit"])):
        return "REQUIRES_INDEPENDENT_REPLICATION"
    return "STOP_VARIANT"


def evaluate(points, horizon, variants=VARIANTS):
    moves = dict(paths(points, horizon))
    controls = defaultdict(list)
    for i, move in moves.items():
        p = points[i]
        if not p.plans:
            controls[p.block, p.bar.start.hour, p.regime].append((p.bar.start.date(), move))
    results = {k: [] for k in variants}
    skipped = {k: Counter() for k in variants}
    free = {}
    for i, p in enumerate(points):
        t = p.bar.start
        for plan in p.plans:
            s = plan.setup
            for variant in ([s.family, s.family + "_ACTIVITY"] if s.active else [s.family]):
                if variant in free and t < free[variant]:
                    skipped[variant]["overlap"] += 1
                    continue
                # Reserve first, even when the future is missing. Never let
                # outcome availability select the next eligible signal.
                free[variant] = t + horizon * MINUTE
                if i not in moves:
                    skipped[variant]["gap_or_boundary"] += 1
                    continue
                peers = [(d, m) for d, m in controls[p.block, t.hour, p.regime] if d != t.date()]
                if len({d for d, _ in peers}) < 3:
                    skipped[variant]["unmatched"] += 1
                    continue
                # Peers are evaluation controls only, never forecasting inputs.
                matched = s.sign * mean(m for _, m in peers)
                move = s.sign * moves[i]
                momentum = p.momentum * moves[i]
                path = points[i:i + horizon // 5]
                up = max(x.bar.high for x in path) - plan.entry
                down = plan.entry - min(x.bar.low for x in path)
                results[variant].append(dict(time=t, side="LONG" if s.sign > 0 else "SHORT",
                    touch=first_touch(plan, path),
                    regime=p.regime, period=1 + p.block // 5, move=move, hit=int(move > 0),
                    momentum_move=momentum, momentum_hit=int(momentum > 0),
                    matched_move=matched, excess=move - matched,
                    favorable=up if s.sign > 0 else down, adverse=down if s.sign > 0 else up))
    return {k: {**summarize(rows), "excluded": dict(skipped[k])} for k, rows in results.items()}


def screen(root: Path, *, video=False):
    protocol = load_protocol(root / PROTOCOL)
    if protocol["protocol_sha256"] != DIGEST:
        raise ValueError("not the pinned development protocol")
    chunks = source_chunks(root.resolve(), protocol)
    tick = float(chunks[0][1]["symbol_specification"]["tick_size"])
    cutoff = utc(protocol["specification"]["cutoff_exclusive"])
    points = list(checkpoints(iter_bars(chunks, cutoff), protocol["folds"], tick, video=video))
    if {p.block for p in points} != set(range(20)):
        raise ValueError("incomplete development coverage")
    variants = ("SWEEP_SHIFT_GAP",) if video else VARIANTS
    results = {str(h): evaluate(points, h, variants) for h in HORIZONS}
    examples = {}
    for p in points:
        for plan in p.plans:
            examples.setdefault(plan.setup.family, asdict(plan))
    return {"study": "p1_video_v1_development_only" if video else "p1_playbook_v1_development_only",
            "source_protocol_sha256": DIGEST,
            "checkpoints": len(points), "examples": examples, "horizons": results,
            "primary_60m": {k: decision(v) for k, v in results["60"].items()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", action="store_true", help="separate sweep/shift/gap study only")
    parser.add_argument("--json", action="store_true", help="include all breakdowns and paper examples")
    args = parser.parse_args()
    report = screen(Path.cwd(), video=args.video)
    if args.json:
        print(json.dumps(report, default=str, allow_nan=False, indent=2))
        return
    print("XAUUSD development only; no fills or orders. Checkpoints:", report["checkpoints"])
    for h, groups in report["horizons"].items():
        for name, r in groups.items():
            print(h, name, "n=", r["n"], "hit=", r.get("hit"), "signed_move=", r.get("move"),
                  "vs_matched=", r.get("excess"), "approx95=", r.get("weekly_approx95"),
                  "first_chart_touch=", r.get("first_chart_touch"),
                  report["primary_60m"][name] if h == "60" else "secondary")


if __name__ == "__main__":
    main()
