"""Fixed offline S05 comparison: touch vs wait. No ML, broker or P2 interface."""

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from trading_app.decision_episodes import chart_dataset, public_gold as gold
from trading_app.decision_episodes import s05_channels as study
from trading_app.decision_episodes import shape_dataset
from trading_app.decision_episodes.artifacts import read_metadata
from trading_app.decision_episodes.chart_dataset import _write_json, file_hash
from trading_app.decision_episodes.chart_features import utc
from trading_app.decision_episodes.protocol import content_hash

OUTPUT = Path("data/research/xauusd/s05_channels/gold-s05-01")
BLOCKS = {"2016-19": ("2016-01-01", "2020-01-01"),
          "2020-22": ("2020-01-01", "2023-01-01"),
          "2023-25": ("2023-01-01", "2025-12-29")}
CHECK = "ICMarkets_2024-25"
BOUNDS = {**BLOCKS, CHECK: ("2024-01-01", "2025-12-29")}
FLAGS = dict(development_only=True, test_opened=False, holdout_opened=False,
             prospective_outcomes_opened=False, mt5_connected=False, p2_runtime_accessed=False,
             pnl_calculated=False, ml_training_performed=False, orders_enabled=False)
SOURCES = dict(mirror=gold.REVISION, tree=gold.TREE_HASH, ic_protocol=shape_dataset.DIGEST)


def minute(date):
    return int(np.datetime64(date, "m").astype(int))


def codes():
    files = [Path(__file__), *(Path(m.__file__) for m in
                              (study, gold, chart_dataset, shape_dataset))]
    return {f.parent.name + "/" + f.name: file_hash(f) for f in files}


def ic_candles(root):
    """Read only the prior development source, not outcomes or the user's terminal."""
    p = shape_dataset._protocol(root)
    start, end = (utc(d+"T00:00:00+00:00") for d in BOUNDS[CHECK])
    chunks = [(f, m) for f, m in chart_dataset.source_chunks(root, p)
              if utc(m["requested_end"]) > start and utc(m["requested_start"]) < end]
    cutoff = utc(p["specification"]["cutoff_exclusive"])
    rows = ((int(b.start.timestamp()//60), b.open, b.high, b.low, b.close)
            for b in chart_dataset.iter_bars(chunks, cutoff) if start <= b.start < end)
    values = np.fromiter(rows, dtype=np.dtype((np.float64, 5)))
    return values[:, 0].astype(np.int64), values[:, 1:]


def datasets(root, quality):
    # Process each period separately: no fitted values, pivots, or pending races cross the split.
    stream = iter(gold.months(root))
    for label, (first, end) in BLOCKS.items():
        times, prices = [], []
        for month, t, px, info in stream:
            quality[month] = info
            take = (minute(first) <= t) & (t < minute(end))
            times.append(t[take])
            prices.append(px[take])
            if month == str((np.datetime64(end) - np.timedelta64(1, "D")).astype("datetime64[M]")):
                break
        yield label, np.concatenate(times), np.concatenate(prices)
    if tuple(quality) != gold.MONTHS:
        raise ValueError("incomplete monthly history")
    yield CHECK, *ic_candles(root)


def report(events, counts, quality):
    if set(events) != set(BOUNDS) or set(counts) != set(BOUNDS) or set(quality) != set(gold.MONTHS):
        raise ValueError("incomplete study inventory")
    stats = {}
    pooled = []
    for name, (start, end) in BOUNDS.items():
        rows = events[name]
        if any(not minute(start) <= r["start"] < minute(end) for r in rows):
            raise ValueError("decision outside period")
        if any(b["start"] <= a["start"] for a, b in zip(rows, rows[1:])):
            raise ValueError("duplicate or unordered S05 contacts")
        stats[name] = study.summarize(rows)
        if name in BLOCKS:
            pooled.extend(rows)
    combined = study.summarize(pooled)
    decision = study.verdict([stats[name] for name in BLOCKS], combined)
    return dict(decision=decision, external=combined, periods=stats, frames=counts, quality=quality,
                flags=FLAGS, sources=SOURCES, design=study.DESIGN)


def inspect(folder):
    m = read_metadata(gold.local(folder, "manifest.json"))[0]
    data, digest, _ = read_metadata(gold.local(folder, "report.json"))
    path = gold.local(folder, "contacts.jsonl")
    if (m.pop("manifest_sha256") != content_hash(m) or m["report"] != digest
            or m["contacts"] != file_hash(path) or m["id"] != OUTPUT.name
            or m["bounds"] != {k: list(v) for k, v in BOUNDS.items()}):
        raise ValueError("S05 source or report hash mismatch")
    events = {name: [] for name in BOUNDS}
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            events[row.pop("block")].append(row)
    if report(events, data["frames"], data["quality"]) != data:
        raise ValueError("S05 summary does not reconcile")
    return data


def run(root):
    target = gold.local(root, OUTPUT)
    if target.exists():
        raise FileExistsError("fixed S05 result exists; use inspect")
    original = codes()
    events, counts, quality = {}, {}, {}
    for name, times, prices in datasets(root, quality):
        if not len(times):
            raise ValueError("empty chart block")
        events[name], counts[name] = study.scan(times, prices)
        print(name, counts[name], "raw contacts", len(events[name]), flush=True)
    result = report(events, counts, quality)
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent, prefix=".s05-") as work:
        tmp = Path(work)
        with (tmp/"contacts.jsonl").open("x", encoding="utf-8", newline="\n") as out:
            for name, rows in events.items():
                for r in rows:
                    out.write(json.dumps(dict(block=name, **r), allow_nan=False)+"\n")
        _write_json(tmp/"report.json", result)
        m = dict(id=OUTPUT.name, code=original, created_at=datetime.now(UTC).isoformat(),
                 bounds=BOUNDS, contacts=file_hash(tmp/"contacts.jsonl"),
                 report=file_hash(tmp/"report.json"))
        _write_json(tmp/"manifest.json", dict(m, manifest_sha256=content_hash(m)))
        if inspect(tmp) != result or original != codes():
            raise ValueError("S05 result or code changed during processing")
        tmp.rename(target)
    return result


def display(result):
    print(result["decision"], "| movement only, not trade returns")
    for name, b in [*result["periods"].items(), ("External only", result["external"])]:
        def percent(x):
            return f"{x:.1%}" if x is not None else "n/a"
        print(name, "paired", b["paired"], "/", b["representatives"], "confirmed", b["confirmed"],
              "touch", percent(b["touch_rate"]), "wait", percent(b["wait_rate"]),
              "scores", b["touch_score"], "vs", b["wait_score"])
    print("Paired change per opportunity (UTC week bootstrap):", result["external"]["interval"])
    print(OUTPUT/"report.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("run", "inspect"))
    args = parser.parse_args()
    root = Path.cwd()
    try:
        display(run(root) if args.action == "run" else inspect(gold.local(root, OUTPUT)))
    except (ValueError, KeyError, TypeError, OSError, EOFError) as exc:
        parser.exit(1, f"S05 stopped safely: {exc}\n")


if __name__ == "__main__":
    main()
