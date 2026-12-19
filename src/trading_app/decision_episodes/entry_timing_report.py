"""Paired development diagnostics. Cash totals are comparisons, not portfolio returns."""

from collections import Counter, defaultdict
from datetime import UTC, datetime
from statistics import mean

import numpy as np

from .entry_timing import DIRECTIONS, FIVE
from .tick_outcomes import iso

SPLIT = "2026-06-08"
ARMS = ("A", "B")


def _mean(values):
    return mean(values) if values else None


def _arm(rows, name):
    items = [r[name] for r in rows]
    fills = [i["result"] for i in items if i.get("result", {}).get("legs")]
    settled = [r["group_net_cents"] for r in fills if r["status"] == "SETTLED"]
    return dict(
        status=Counter(i["status"] for i in items),
        reasons=Counter(i["reason"] for i in items if i["reason"]),
        triggers=sum(i["decision_ms"] is not None for i in items),
        fills=len(fills), settled=len(settled), settled_net_cents=sum(settled),
        tp1_race=Counter(f["legs"][0]["reason"] or "UNKNOWN" for f in fills),
        after_tp1=Counter(f["legs"][1]["reason"] or "UNKNOWN" for f in fills
                          if f["legs"][0]["reason"] == "TARGET"),
    )


def paired(rows):
    """Count known passes as zero, never substitute zero for absent evidence."""
    known = [r for r in rows if all(r[k]["net_cents"] is not None for k in ARMS)]
    both = [r for r in known if all(r[k]["status"] == "SETTLED" for k in ARMS)]
    skipped = [r["A"]["net_cents"] for r in known if r["B"]["status"] == "SKIP"
               and r["A"]["status"] == "SETTLED"]
    delays, worse = [], []
    for r in rows:
        a, b = (r[k].get("result") for k in ARMS)
        if a and b and a["legs"] and b["legs"]:
            delays.append(b["entry_ms"] - a["entry_ms"])
            sign = DIRECTIONS[r["parent"]["side"]]
            worse.append(sign * (b["legs"][0]["entry"] - a["legs"][0]["entry"]))

    def comparison(sample):
        delta = [r["B"]["net_cents"] - r["A"]["net_cents"] for r in sample]
        return dict(count=len(sample), mean_B_minus_A_cents=_mean(delta),
                    net_cents={k: sum(r[k]["net_cents"] for r in sample) for k in ARMS})

    return dict(parents=len(rows), A=_arm(rows, "A"), B=_arm(rows, "B"),
                paired=comparison(known), both_settled=comparison(both),
                unknown_pairs=len(rows)-len(known),
                touched_known=sum(r["A"]["decision_ms"] is not None for r in known),
                avoided_losses=sum(x < 0 for x in skipped),
                missed_winners=sum(x > 0 for x in skipped),
                both_filled=len(delays), mean_delay_ms=_mean(delays),
                mean_worse_entry_points=_mean(worse))


def summarize(rows):
    grouped = defaultdict(list)
    for r in rows:
        at = datetime.fromtimestamp(r["parent"]["known_ms"]/1000, UTC)
        grouped[at.strftime("%G-W%V")].append(r)
    return dict(all=paired(rows), weeks={k: paired(v) for k, v in grouped.items()},
                sides={s: paired([r for r in rows if r["parent"]["side"] == s]) for s in DIRECTIONS},
                periods={label: paired([r for r in rows
                                        if (iso(r["parent"]["known_ms"])[:10] < SPLIT) == early])
                         for label, early in (("early", True), ("later", False))})


def categories(row):
    if row["B"]["decision_ms"] is not None:
        yield "both_triggered"
    if row["A"]["decision_ms"] is not None and row["B"]["status"] == "SKIP":
        yield "A_only"
    if row["B"]["reason"] == "NO_RETURN":
        yield "no_return"
    if row["B"]["reason"] in ("JUMP_THROUGH", "INVALIDATED"):
        yield "invalidation"
    if any(row[k]["status"] == "UNKNOWN" for k in ARMS):
        yield "missing_evidence"


def chart(path, row, q):
    """Each panel ends at its own decision or wait boundary. Never plot the exit."""
    import matplotlib.dates as dates
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    p = row["parent"]
    block = p["block"]
    fig = Figure(figsize=(11, 6.6), layout="constrained")
    FigureCanvasAgg(fig)
    fig.suptitle(f'XAUUSD   /   {p["side"]}   /   {iso(p["known_ms"])[:10]} UTC'
                 '      •      D1 + H1 rejection → M5 block', weight="bold")
    for ax, key, label in zip(fig.subplots(2), ARMS, ("first return", "wait for break"), strict=True):
        arm = row[key]
        # After a fill, end_ms describes the exit or evidence loss. Showing
        # even one tick beyond the trigger would leak the later path.
        limit = arm["decision_ms"] if arm["decision_ms"] is not None else arm["end_ms"]
        right = "right" if arm["decision_ms"] is not None or arm["reason"] in (
            "JUMP_THROUGH", "INVALIDATED") else "left"
        a = np.searchsorted(q.t, block["start"])
        b = np.searchsorted(q.t, limit, side=right)
        x = q.t[a:b] / 86400000
        ax.plot(x, q.bid[a:b], color="#173954", linewidth=1)
        ax.axhspan(block["low"]/100, block["high"]/100, color="#e9ae49", alpha=.28,
                   label="block")
        ax.axvline(p["known_ms"]/86400000, color="#88682d", ls="--", label="block known")
        if key == "B" and row["break_level"] is not None:
            ax.hlines(row["break_level"]/100, row["retest_end_ms"]/86400000,
                      limit/86400000, color="#8b3f9b", linestyles="--", label="break level")
        if arm["decision_ms"] is not None:
            price = row["touch_bid" if key == "A" else "trigger_bid"]/100
            if b <= a or q.t[b-1] != limit or q.bid[b-1] != price:
                raise ValueError("chart does not end at observed trigger")
            ax.scatter(limit/86400000, price, color="#008268", s=40, label="trigger (not fill)")
        title = "trigger" if arm["decision_ms"] is not None else arm["reason"]
        ax.set_title(f"{key}   {label}   /   {title} at {iso(limit)[11:23]}", loc="left", fontsize=11)
        ax.xaxis.set_major_formatter(dates.DateFormatter("%H:%M", tz=UTC))
        ax.set_ylabel("Bid")
        ax.grid(alpha=.12)
        ax.legend(loc="upper left", fontsize=8, ncols=4)
        ax.set_xlim(block["start"]/86400000, (limit+FIVE/8)/86400000)
    fig.savefig(path, dpi=120)
    return fig
