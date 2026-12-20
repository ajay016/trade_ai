"""P1 R1: offline source-specific clocks, stops and grouped targets. No terminal."""

import argparse
import json
from collections import Counter, defaultdict
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from trading_app.decision_episodes import source_retest as study, source_entries as cards
from trading_app.decision_episodes import source_quotes, s05_replay as native
from trading_app.decision_episodes.artifacts import read_metadata
from trading_app.decision_episodes.chart_dataset import file_hash, _write_json
from trading_app.decision_episodes.protocol import content_hash
from trading_app.decision_episodes.public_gold import local
from trading_app.services import entry_timing, s01_comparison, s05_stops, trade_group_labels

OUTPUT = Path("data/research/xauusd/source_retest/gold-r1-01")
SOURCES = dict(s01_comparison.SOURCES, native=s05_stops.SOURCE, cache=study.CACHE_DIGEST,
               timing="d42293ef15e1444a54ad0cae58fffaf23bfbca0c45af7a2b53a98f80bd5d40b6",
               d1=cards.daily.D1_HASH, audit=cards.daily.AUDIT_HASH)
DESIGN = dict(lock="11f93d0", primary="5_60", units="USD cents", split_ms=study.entry_coverage.BOUNDARY,
              lots_100=[[6,4], [6,2,2], [7,3], [7,2,1]], tp1=[4,5,6], tp2=10, tp3=15,
              cutoff_minutes=None, fixed_stop=5, entry_ms=native.engine.ENTRY_WAIT_MS,
              gap_ms=native.engine.MAX_GAP_MS, protection_window_ms=native.engine.PROTECTION_WINDOW_MS)


def codes():
    modules = (study, cards, source_quotes, study.shapes, study.entry_coverage,
               cards.playbook, s05_stops, s01_comparison, trade_group_labels)
    return {**s05_stops.codes(), **entry_timing.codes(), **s01_comparison.codes(),
            **{p.parent.name+"/"+p.name: file_hash(p)
               for p in [Path(__file__), *(Path(m.__file__) for m in modules)]}}


def archives(root, chunks, maps, m5):
    saved, earlier = s05_stops.original(root)
    seeds = list(native.candidates(maps, m5))
    if maps != saved or seeds != [r["seed"] for r in earlier]:
        raise ValueError("different horizontal setup list")
    old = local(root, s05_stops.OUTPUT)
    s05_stops.inspect(old)
    structural = {(*study.s05_stops.key(x["seed"]), "S05_"+x["seed"]["tag"]): x
                  for x in s05_stops.read_rows(local(old, "pairs.jsonl"))}
    folder = local(root, entry_timing.OUTPUT)
    if file_hash(local(folder, "manifest.json")) != SOURCES["timing"]:
        raise ValueError("different block archive")
    entry_timing.inspect(folder)
    pairs = read_metadata(local(folder, "pairs.json"))[0]["pairs"]
    folder = local(root, trade_group_labels.TIES_OUTPUT)
    if file_hash(local(folder, "manifest.json")) != SOURCES["groups"]:
        raise ValueError("wrong group manifest")
    trade_group_labels.inspect(folder, inert_ties=True)
    fixed = {(*study.s05_stops.key(x["candidate"]), x["profile"]): x["result"]
             for x in trade_group_labels.rows(local(folder, "paths.jsonl"))}
    path = native.shape_dataset.dataset_path(root, trade_group_labels.SHAPES)
    if file_hash(local(path, "manifest.json")) != SOURCES["shapes"]:
        raise ValueError("wrong shapes")
    _, data = native.shape_dataset.inspect(root, trade_group_labels.SHAPES)
    frozen = list(study.legacy(data, chunks, fixed)) + list(study.controls(maps, seeds))
    return frozen, pairs, fixed, structural


def reproduce(records, fixed, structural):
    matched = set()
    remaining = dict(structural)
    for x in records:
        c = x["card"]
        key = study.s05_stops.key(c)
        if c["rule"] in study.shapes.FAMILIES:
            for name, profile in (("two", "2_5"), ("three", "3_5")):
                if x["fixed"][profile] != fixed[(*key, name)]:
                    raise ValueError(f"groups-02 mismatch at {key}")
                matched.add((*key, name))
        if c["rule"].startswith("S05_"):
            old = remaining.pop((*key, c["rule"]))
            if (old["fixed"] != x["fixed"]["2_5"] or
                    old["structural"].get("result") != (x["chart"] or {}).get("2_5")):
                raise ValueError(f"S05.2a mismatch at {key}")
    if matched != set(fixed) or len(matched) != 2092 or remaining or len(structural) != 79:
        raise ValueError("incomplete reproduction")
    return dict(groups02=len(matched), s05_cases=len(structural))


def report(records, meta):
    return dict(design=DESIGN, sources=SOURCES, meta=meta, flags=trade_group_labels.FLAGS,
                decision="DEVELOPMENT_ONLY_NO_PROMOTION",
                results=study.summarize(records, meta["audits"]))


def inspect(folder):
    m = read_metadata(local(folder, "manifest.json"))[0]
    r, digest, _ = read_metadata(local(folder, "report.json"))
    paths = local(folder, "paths.jsonl")
    if (m.pop("sha256") != content_hash(m) or m["id"] != OUTPUT.name or digest != m["report"]
            or m["paths"] != file_hash(paths) or r != report(list(trade_group_labels.rows(paths)), m["meta"])):
        raise ValueError("source study changed or failed reconciliation")
    return r


def publish(folder, records, meta, code):
    if folder.exists():
        raise FileExistsError("R1 already exists; use inspect")
    folder.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=folder.parent, prefix=".r1-") as work:
        tmp = Path(work)
        with (tmp/"paths.jsonl").open("x", encoding="utf-8", newline="\n") as out:
            for record in records:
                out.write(json.dumps(record, allow_nan=False, separators=(",", ":"))+"\n")
        result = report(records, meta)
        _write_json(tmp/"report.json", result)
        m = dict(id=OUTPUT.name, code=code, created_at=datetime.now(UTC).isoformat(), meta=meta,
                 paths=file_hash(tmp/"paths.jsonl"), report=file_hash(tmp/"report.json"))
        _write_json(tmp/"manifest.json", dict(m, sha256=content_hash(m)))
        if code != codes() or inspect(tmp) != result:
            raise ValueError("R1 inputs or summary changed")
        tmp.rename(folder)
    return result


def run(root):
    target = local(root, OUTPUT)
    if target.exists():
        raise FileExistsError("R1 already exists; use inspect")
    code = codes()
    maps, m5, chunks, rules = native.native(root)
    hashes = source_quotes.prepare(root, chunks)
    if content_hash(hashes) != study.CACHE_DIGEST:
        raise ValueError("different cached quotes")
    digests = {c[2]: h for c,h in zip(chunks, hashes, strict=True)}
    frozen, pairs, fixed, structural = archives(root, chunks, maps, m5)
    candles = [x for x in native.chart_dataset.source_chunks(root, native.shape_dataset._protocol(root))
               if native.utc(x[1]["requested_end"]) > native.START
               and native.utc(x[1]["requested_start"]) < native.END]
    minutes = [m for m in native.chart_dataset.iter_bars(candles, native.END)
               if native.START <= m.start < native.END]
    items = list(cards.chart_cards(minutes, maps, cards.daily.daily_reference(root)[0]))
    print("P1 candidates before quote checks:", dict(Counter(x["rule"] for x in items)), flush=True)
    audits = defaultdict(Counter)
    records = list(study.simulate(root, chunks, digests, rules, frozen, items, pairs, audits))
    meta = dict(ticks=sum(c[1]["quality"]["tick_count"] for c in chunks), minutes=len(minutes),
                rules=asdict(rules), verified=reproduce(records, fixed, structural), audits=dict(audits))
    return publish(target, records, meta, code)


def display(result, tp, percent, *, rules=study.ALL, folder=OUTPUT):
    print(result["decision"], result["meta"]["verified"], "TP1", tp, "share", percent)
    print("Rule signals fills TP1 SL unknown settled2 matched2 fixed2 chart2 joint chart2 chart3")
    def usd(v):
        return "-" if v is None else f"{v/100:+.2f}"
    for name in rules:
        row = result["results"][name]
        p = row["profiles"][f"{tp}_{percent}"]
        two, joint = p["2"], p["joint"]
        a = two["chart"]
        print(name, row["signals"], a["filled"],
              *(a["first"].get(k,0) for k in ("TARGET","ORIGINAL_SL","UNKNOWN")),
              a["settled"], two["pairs"], usd(two["fixed"]["matched"]), usd(a["matched"]),
              joint["count"], usd(joint["2"]), usd(joint["3"]))
    print("Simulated USD on matched cases only, not a portfolio. Dash = unavailable.")
    print(folder/"report.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("run", "inspect"))
    parser.add_argument("--tp1", type=int, choices=(4,5,6), default=5)
    parser.add_argument("--percent", type=int, choices=(60,70), default=60)
    args = parser.parse_args()
    try:
        root = Path.cwd()
        display(run(root) if args.action == "run" else inspect(local(root, OUTPUT)),
                args.tp1, args.percent)
    except (OSError, ValueError, KeyError, TypeError, EOFError) as exc:
        parser.exit(1, f"R1 stopped safely: {exc}\n")


if __name__ == "__main__":
    main()
