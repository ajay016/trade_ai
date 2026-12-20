"""Offline P1 S05.2. Separate write-once quote diagnostic and chart screen."""

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from trading_app.decision_episodes import s05_channels, s05_comparison as comparison
from trading_app.decision_episodes import s05_replay as native
from trading_app.decision_episodes import s05_structure as study
from trading_app.decision_episodes.artifacts import read_metadata
from trading_app.decision_episodes.chart_dataset import _write_json, file_hash
from trading_app.decision_episodes.protocol import content_hash
from trading_app.services import s05_channels as prior

OUTPUT = Path("data/research/xauusd/s05_structure/gold-s05-2-01")
FILES = {"native": ("zones", "groups"), "charts": ("events",)}


def codes():
    modules = (native, native.groups, native.engine, native.tick_source, native.entry_timing,
               native.shape_dataset, native.chart_dataset, study, prior, prior.gold, s05_channels,
               comparison)
    paths = [Path(__file__), *(Path(m.__file__) for m in modules)]
    return {p.parent.name+"/"+p.name: file_hash(p) for p in paths}


def charts(root):
    quality, counts, all_events = {}, {}, []
    for name, times, prices in prior.datasets(root, quality):
        maps, _ = study.scan(times, prices)
        print(name, len(times), "M1", len(maps), "maps", flush=True)
        counts[name] = len(times)
        all_events.extend(comparison.score(dict(row, period=name), times, prices) for row in maps)
    return dict(events=all_events), dict(quality=quality, candles=counts)


def chart_report(events, meta):
    if set(meta["quality"]) != set(prior.gold.MONTHS) or set(meta["candles"]) != set(prior.BOUNDS):
        raise ValueError("missing S05.2 source blocks")
    batches = {name: [] for name in prior.BOUNDS}
    for row in events:
        name = row["period"]
        a, b = prior.BOUNDS[name]
        if not prior.minute(a) <= row["start"] < prior.minute(b):
            raise ValueError("outside development block")
        if batches[name] and row["start"] < batches[name][-1]["start"]:
            raise ValueError("unordered S05.2 maps")
        if set(row["paths"]) != set(row["signals"]):
            raise ValueError("missing signal path")
        batches[name].append(row)
    periods = {k: comparison.summary(v) for k, v in batches.items()}
    public = [r for k in prior.BLOCKS for r in batches[k]]
    return dict(periods=periods, channel=comparison.summary(public)["channel"],
                public=comparison.pooled(public, [periods[k] for k in prior.BLOCKS]))


def report(mode, evidence, meta):
    flags = dict(prior.FLAGS, pnl_calculated=mode == "native", historical_fills_verified=False)
    if mode == "native":
        result = native.summarize(evidence["groups"])
        expected = {(sig["at"]*60000, row["side"]) for row in evidence["zones"]
                    for sig in row["signals"].values() if sig["reason"] == "ENTER"}
        if expected != {(r["seed"]["decision_ms"], r["seed"]["side"]) for r in evidence["groups"]}:
            raise ValueError("native clock mismatch")
    else:
        result = chart_report(evidence["events"], meta)
    return dict(mode=mode, design=study.DESIGN, sources=prior.SOURCES, flags=flags,
                inputs=meta, results=result)


def inspect(folder, mode):
    local = prior.gold.local
    m = read_metadata(local(folder, "manifest.json"))[0]
    saved, digest, _ = read_metadata(local(folder, "report.json"))
    if (m.pop("sha256") != content_hash(m) or m["mode"] != mode or m["study"] != OUTPUT.name
            or m["report"] != digest or set(m["files"]) != set(FILES[mode])):
        raise ValueError("changed manifest or summary")
    data = {}
    for name in FILES[mode]:
        path = local(folder, name+".jsonl")
        if file_hash(path) != m["files"][name]:
            raise ValueError("changed evidence: "+name)
        with path.open(encoding="utf-8") as stream:
            data[name] = [json.loads(line) for line in stream]
    if saved != report(mode, data, saved["inputs"]):
        raise ValueError("summary does not reconcile")
    return saved


def publish(folder, mode, evidence, meta, original):
    if folder.exists():
        raise FileExistsError("fixed S05.2 output exists; use inspect")
    folder.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=folder.parent, prefix=".staging-") as work:
        tmp = Path(work)
        hashes = {}
        for name in FILES[mode]:
            path = tmp/(name+".jsonl")
            with path.open("x", encoding="utf-8", newline="\n") as stream:
                for row in evidence[name]:
                    stream.write(json.dumps(row, allow_nan=False)+"\n")
            hashes[name] = file_hash(path)
        result = report(mode, evidence, meta)
        _write_json(tmp/"report.json", result)
        m = dict(study=OUTPUT.name, mode=mode, files=hashes, report=file_hash(tmp/"report.json"),
                 code=original, created_at=datetime.now(UTC).isoformat())
        _write_json(tmp/"manifest.json", dict(m, sha256=content_hash(m)))
        if inspect(tmp, mode) != result or original != codes():
            raise ValueError("study changed during run")
        tmp.rename(folder)
    return result


def run(root, mode):
    folder = prior.gold.local(root, OUTPUT/mode)
    if folder.exists():
        raise FileExistsError("fixed S05.2 output exists; use inspect")
    original = codes()
    if mode == "native":
        maps, records, meta = native.run(root, lambda s: print(s, flush=True))
        evidence = dict(zones=maps, groups=records)
    else:
        evidence, meta = charts(root)
    return publish(folder, mode, evidence, meta, original)


def percent(p):
    return "-" if p is None else f"{p:.1%}"


def display(data):
    r = data["results"]
    if data["mode"] == "native":
        print("Native development replay only, unique", r["unique"], r["statuses"])
        for name in native.TAGS:
            info = r["by_rule"][name]
            c = info["counts"]
            print(name, "signals", info["signals"], "TP1/SL/unresolved race",
                  *(c.get(k, 0) for k in ("tp1_first_yes", "original_sl_first", "tp1_unknown")),
                  "settled", c.get("SETTLED", 0), "protected", c.get("protected_groups", 0))
    else:
        print("Public development movement only | signal wins / known signals | score vs immediate")
        for rule in study.RULES:
            b = r["public"][rule]
            print(rule, b["wins"], "/", b["signals"], percent(b["rate"]), b["score"],
                  "vs", b["control"], b["decision"])
    print(OUTPUT/data["mode"]/"report.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("charts", "native", "inspect"))
    args = parser.parse_args()
    root = Path.cwd()
    try:
        if args.action == "inspect":
            for mode in FILES:
                display(inspect(prior.gold.local(root, OUTPUT/mode), mode))
        else:
            display(run(root, args.action))
    except (OSError, TypeError, ValueError, KeyError, EOFError) as exc:
        parser.exit(1, f"S05.2 stopped safely: {exc}\n")


if __name__ == "__main__":
    main()
