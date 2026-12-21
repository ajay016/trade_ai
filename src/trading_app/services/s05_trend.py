"""Local P1 S05.3: compare the unchanged breakout to trend alone, no trading."""
import argparse
from collections import Counter
from datetime import UTC, datetime
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from trading_app.decision_episodes import public_gold as gold, s05_trend as study
from trading_app.decision_episodes.artifacts import read_metadata
from trading_app.decision_episodes.chart_dataset import _write_json, file_hash
from trading_app.decision_episodes.protocol import content_hash

OUTPUT = Path("data/research/xauusd/s05_trend/gold-s05-3-01")
FLAGS = dict(development_only=True, test_opened=False, holdout_opened=False,
             prospective_outcomes_opened=False, mt5_connected=False, p2_runtime_accessed=False,
             pnl_calculated=False, ml_training_performed=False, orders_enabled=False)


def codes():
    files = [Path(__file__), *(Path(m.__file__) for m in (gold, study, study.charts, study.zones))]
    return {p.parent.name+"/"+p.name: file_hash(p) for p in files}


def datasets(root, quality):
    monthly = iter(gold.months(root, early=True))
    for label, (start, end) in study.PERIODS.items():
        times, prices = [], []
        for year in range(start, end):
            for m in range(1, 13):
                item = next(monthly, None)
                if not item or item[0] != f"{year}-{m:02}":
                    raise ValueError("missing or unordered early month")
                month, t, px, stats = item
                quality[month] = stats
                times.append(t)
                prices.append(px)
        yield label, np.concatenate(times), np.concatenate(prices)
    if next(monthly, None) is not None:
        raise ValueError("extra history outside S05.3")


def verify_setups(plans, quality):
    if set(quality) != set(gold.EARLY_MONTHS) or set(plans) != set(study.PERIODS):
        raise ValueError("wrong source periods")
    for k, (start, end) in study.PERIODS.items():
        n = sum(x["kept"] for m, x in quality.items() if start <= int(m[:4]) < end)
        counts = Counter(r["signal"]["side"] for r in plans[k])
        if (n, counts["LONG"], counts["SHORT"]) != study.CAPACITY[k]:
            raise ValueError("different chart capacity: "+k)
        used, last = set(), -1
        for row in plans[k]:
            a, b = row["signal"], row["control"]
            if a["start"] <= last or a["role"] != "break":
                raise ValueError("invalid signal order")
            last = a["start"]
            if b:
                if b["start"] in used or not study.compatible(a, b):
                    raise ValueError("control reused or mismatched")
                used.add(b["start"])
            for c in (a, b):
                if not c:
                    continue
                if (not study.minute(start) <= c["start"]-5 < study.minute(end)
                        or max(c["h1"])+120 > c["start"]-5 or c["scale"] <= 0
                        or c["side"] not in study.charts.SIDES or "path" in c):
                    raise ValueError("invalid pre-decision evidence")


def report(plans, events, quality):
    verify_setups(plans, quality)
    # Signal and control identities were fixed without any outcome fields.
    for label, rows in events.items():
        for row, pair in zip(rows, plans[label], strict=True):
            for name in ("signal", "control"):
                arm = row[name]
                if arm is None and pair[name] is None:
                    continue
                if not arm or {k: v for k, v in arm.items() if k != "path"} != pair[name]:
                    raise ValueError("changed assignment")
                p = arm["path"]
                if (p["score"] != {"FAVORABLE": 1, "ADVERSE": -1, "END": None,
                                   "AMBIGUOUS": None, "GAP": None}[p["reason"]]
                        or not arm["start"] <= p["end"] <= study.minute(study.PERIODS[label][1])):
                    raise ValueError("invalid chart path")
    return dict(flags=FLAGS, design=study.DESIGN, source=gold.REVISION, catalog=gold.EARLY_HASH,
                plan_sha256=content_hash(plans), quality=quality, **study.evaluate(events))


def inspect(folder):
    manifest = read_metadata(gold.local(folder, "manifest.json"))[0]
    if (manifest.pop("sha256") != content_hash(manifest) or manifest["id"] != OUTPUT.name
            or set(manifest["files"]) != {"plans", "events", "report"}):
        raise ValueError("wrong study or altered manifest")
    data = {}
    for name, digest in manifest["files"].items():
        data[name], actual, _ = read_metadata(gold.local(folder, name+".json"))
        if digest != actual:
            raise ValueError("changed evidence: "+name)
    saved = data["report"]
    if report(data["plans"], data["events"], saved["quality"]) != saved:
        raise ValueError("unreconciled S05.3 report")
    return saved


def run(root):
    folder = gold.local(root, OUTPUT)
    if folder.exists():
        raise FileExistsError("S05.3 already exists; use inspect")
    original, quality, plans, history = codes(), {}, {}, {}
    for label, times, prices in datasets(root, quality):
        history[label] = (times, prices)
        plans[label] = study.setup(times, prices)
        print(label, len(plans[label]), "signals,", sum(bool(r["control"]) for r in plans[label]),
              "prior matches before overlap checks", flush=True)
    verify_setups(plans, quality)
    folder.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=folder.parent, prefix=".s05-3-") as work:
        tmp = Path(work)
        # No outcome query until all three independent assignment sets are sealed.
        _write_json(tmp/"plans.json", plans)
        print("Bound before scoring:", content_hash(plans), flush=True)
        events = {k: list(study.score(plans[k], *history[k])) for k in study.PERIODS}
        result = report(plans, events, quality)
        _write_json(tmp/"events.json", events)
        _write_json(tmp/"report.json", result)
        manifest = dict(id=OUTPUT.name, created_at=datetime.now(UTC).isoformat(), code=original,
                        files={k: file_hash(tmp/(k+".json")) for k in ("plans", "events", "report")})
        _write_json(tmp/"manifest.json", dict(manifest, sha256=content_hash(manifest)))
        if codes() != original or inspect(tmp) != result:
            raise ValueError("code or evidence changed during replay")
        tmp.rename(folder)
    return result


def display(r):
    print("S05.3", r["decision"], "chart movement only, no trading P&L")
    print("period raw representatives matched known favorable_break favorable_trend difference_pp")
    for k in (*study.PERIODS, "pooled"):
        x = r["pooled"] if k == "pooled" else r["periods"][k]
        print(k, x["raw"], x["representatives"], x["matched"], x["n"],
              x["wins"], x["control_wins"], "-" if not x["n"] else f"{x['lift_pp']:+.2f}")
    print("Lower bounds:", r["lower"])
    print("Pooled pairs by side: count, favorable break, favorable trend")
    for side, x in r["pooled"]["groups"].get("side", {}).items():
        print(side, x["n"], x["wins"], x["control_wins"])
    print(OUTPUT/"report.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("fetch", "run", "inspect"))
    action = parser.parse_args().action
    root = Path.cwd()
    try:
        if action == "fetch":
            print(gold.fetch(root, early=True))
        elif action == "run":
            display(run(root))
        else:
            display(inspect(gold.local(root, OUTPUT)))
    except (ValueError, OSError, KeyError, TypeError, EOFError) as exc:
        parser.exit(1, f"S05.3 stopped safely: {exc}\n")


if __name__ == "__main__":
    main()
