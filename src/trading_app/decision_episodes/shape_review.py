"""Render deterministic historical development examples; never show a future candle."""

from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from .artifacts import _contained
from .chart_dataset import _write_json, file_hash
from .protocol import validate_id
from .strategy_shapes import EVENT_FIELDS, FAMILIES, SIDES, STAGES

OUTPUT = Path("data/research/xauusd/strategy_shape_review")
DESCRIPTIONS = ("Breakout + retest", "Sweep + shift + gap",
                "Sweep + block", "Repeated level + rejection")


def cases(data):
    """First qualifying FIT example per cell with 60 consecutive M5s.

    This is a mechanics check, not the blinded, representative label sample.
    """
    t = data["time_utc_s"]
    ready = np.zeros(len(t), bool)
    ready[59:] = ((t[59:] - t[:-59] == 59 * 300)
                  & (data["roles"][59:, 0] == 1) & (data["roles"][:-59, 0] == 1))
    used = set()
    for f in range(4):
        for side, state in [(0, "CONFIRMED"), (1, "CONFIRMED"), (0, "FAILED")]:
            valid = ready & (data["tags"][:, side, f] == STAGES.index(state))
            if f == 0:
                # Show an example of the stricter repeated-level interpretation.
                valid &= data["event_fields"][:, side, EVENT_FIELDS.index("break_prior_visits")] >= 2
            if f == 3:
                valid &= data["event_fields"][:, side, EVENT_FIELDS.index("touch_prior_visits")] == 2
            if f in (1, 2):
                # Include an actual zone rather than e.g. a missing shift.
                valid &= data["trace"][:, side, f, 4] > 0
            for index in np.flatnonzero(valid):
                if index not in used:
                    used.add(index)
                    yield f, side, state, int(index)
                    break


def render(root, dataset_id, data):
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    validate_id(dataset_id)
    parent = _contained(root, root / OUTPUT)
    out = _contained(parent, parent / dataset_id)
    if out.exists():
        raise FileExistsError(f"review already exists: {out}")
    parent.mkdir(parents=True, exist_ok=True)
    fig = Figure(figsize=(16, 12), layout="constrained")
    FigureCanvasAgg(fig)
    fig.suptitle("XAUUSD   /   M5     •     Dotted: setup start     •     Blue: level or zone"
                 "     •     Pattern tags, not trade outcomes", fontsize=15)
    axes = fig.subplots(4, 3)
    for ax in axes.flat:
        ax.set_visible(False)
    review = []
    for f, side, state, i in cases(data):
        ax = axes[f, side if state == "CONFIRMED" else 2]
        ax.set_visible(True)
        stamp = int(data["time_utc_s"][i])
        origin, level, low, high, known = data["trace"][i, side, f]
        # Zoom in on the shorter sequences; retain context for repeated levels.
        length = 24 if f in (1, 2) else 60
        first = stamp - (length - 1) * 300
        dt = datetime.fromtimestamp(stamp, UTC)
        ax.set_title(f"{FAMILIES[f]}  {DESCRIPTIONS[f]}   /   {SIDES[side]}   {state}",
                     fontsize=10, loc="left", weight="bold")
        # Don't draw a zone or level further back than the event that defined it.
        ax.hlines(level, (origin-first)/300, length+1, colors="#3554a5", linestyles="--")
        ax.axvline((origin-first)/300, color="#9aa3ba", linestyle=":", lw=1)
        if known:
            ax.fill_between([(known-first)/300, length+1], low, high, color="#c0d8ff", alpha=.65)
        x = np.arange(length)
        op, hi, lo, close = data["ohlc"][i-length+1:i+1].T
        colors = np.where(close >= op, "#007969", "#c73a30")
        ax.vlines(x, lo, hi, colors=colors, lw=1)
        ax.vlines(x, op, close, colors=colors, lw=3.3)
        ticks = [0, length//3-1, 2*length//3-1, length-1]
        ax.set_xticks(ticks, [datetime.fromtimestamp(first+k*300, UTC).strftime("%H:%M")
                              for k in ticks])
        ax.set_xlabel(f"{dt:%Y-%m-%d} UTC   /   Level {level:.2f}", fontsize=9)
        ax.tick_params(labelsize=8)
        ax.ticklabel_format(axis="y", useOffset=False)
        ax.grid(axis="y", alpha=.15)
        review.append(dict(family=FAMILIES[f], side=SIDES[side], stage=state,
                           checkpoint_utc=dt.isoformat(), row=i, level=level))
    if len(review) != 12:
        raise ValueError("incomplete example set; no chart published")
    with TemporaryDirectory(dir=parent, prefix=".review-") as name:
        temp = Path(name)
        chart = temp / "examples.png"
        fig.savefig(chart, dpi=110)
        _write_json(temp / "examples.json", dict(dataset_id=dataset_id, examples=review,
                                                 image_sha256=file_hash(chart)))
        temp.rename(out)
    return out / "examples.png"
