"""P1 R2. Rebuild source decisions and replay offline. Never attach to a trading terminal."""
import argparse
from collections import Counter, defaultdict
from dataclasses import asdict
from datetime import UTC, datetime
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from trading_app.decision_episodes import source_audit as audit, source_retest as study
from trading_app.decision_episodes.artifacts import read_metadata
from trading_app.decision_episodes.chart_dataset import file_hash, _write_json
from trading_app.decision_episodes.protocol import content_hash
from trading_app.decision_episodes.public_gold import local
from trading_app.services import source_frames as prior, source_retest as base, sweep_retest as swings

OUTPUT = base.OUTPUT.parent / "gold-r2-01"
PARENTS = {
    prior.OUTPUT: "8b0a6b2380839451bf172e75ed6dde457307842967882a52c0ff186b56a53c1c",
    swings.OUTPUT: "f13c33dbcce0c8dcf55d8dd0c0cf62f3fbd055503ef3242e6bbe2949b4c31265",
}
OLD = {k: k for k in (*audit.e.RULES, audit.tf.EXTRA, "V01_return", "V21_swing", "H4_swing")
       if k in audit.RULES}
OLD.update(V06_gap="V06_wick_gap", V27_H1_M5="V27_return")
KEY = study.s05_stops.key


def codes():
    return {**swings.codes(), "services/source_audit.py": file_hash(Path(__file__)),
            "decision_episodes/source_audit.py": file_hash(Path(audit.__file__)),
            "decision_episodes/source_books.py": file_hash(Path(audit.books.__file__))}


def parents(root):
    original = prior.parent(root)
    rows = [r for r in original[1] if r["card"]["rule"] not in audit.tf.REPLACE]
    for module in (prior, swings):
        folder = local(root, module.OUTPUT)
        module.inspect(folder, original)
        m = read_metadata(local(folder, "manifest.json"))[0]
        paths = local(folder, "paths.jsonl")
        if (m.pop("sha256") != PARENTS[module.OUTPUT] or content_hash(m) != PARENTS[module.OUTPUT]
                or file_hash(paths) != m["paths"]):
            raise ValueError("wrong historical controls")
        for r in base.trade_group_labels.rows(paths):
            if module is prior or r["card"]["rule"] not in audit.sweep.CONTROLS:
                rows.append(r)
        if file_hash(paths) != m["paths"]:
            raise ValueError("control changed during read")
    return original[0], [r for r in rows if r["card"]["rule"] in OLD.values()]


def resolve(pending, q, counts):
    """Apply caps independently, including the two different TRAP stop placements."""
    seen, per_day = set(), Counter()
    hits = []
    for c in pending:
        name = c["rule"]
        at, reason = audit.e.trigger(c, q)
        if at is not None and name in audit.books.BOOKS:
            clock = "HUNT_ATR" if name == "HUNT_close" else name
            if not audit.e.window(clock, at):
                at, reason = None, "OUTSIDE_WINDOW"
        if at is None:
            counts[name][reason] += 1
        else:
            hits.append(dict(c, decision_ms=at, tags=[name], trigger=reason))
    for c in sorted(hits, key=lambda x: (*KEY(x), x["rule"], -x["known"])):
        name = c["rule"]
        key = (name, *KEY(c))
        date = (name, (c["decision_ms"]+330*audit.e.MIN)//audit.e.DAY)
        if key in seen:
            counts[name]["SAME_CLOCK"] += 1
        elif name in audit.books.BOOKS and per_day[date] >= 2:
            counts[name]["DAILY_CAP"] += 1
        else:
            seen.add(key)
            per_day[date] += 1
            counts[name]["SIGNAL"] += 1
            yield c


def replay(root, chunks, digests, rules, pending, old, counts):
    """Old cards never select new entries. Replay both sets through the same quote engine."""
    pending = list(pending)
    verified = 0
    for i, batch in enumerate(study.weeks(chunks), 1):
        start, end = batch[0][2], batch[-1][3]
        batch_cards = [x for x in pending if start <= x["known"] < end]
        pending = [x for x in pending if not start <= x["known"] < end]
        blocks = [base.source_quotes.read(root, c, digests[c[2]]) for c in batch]
        q = base.source_quotes.QuoteWindow(*(np.concatenate([getattr(x,k) for _,x in blocks])
                                            for k in ("t","bid","ask")), coverage_end=end)
        cases = list(resolve(batch_cards, q, counts))
        del q
        controls = [x for x in old if start <= x["card"]["decision_ms"] < end]
        print(f"Window {i}: {len(cases)} decisions / {len(controls)} controls", flush=True)
        results = study.replay(cases+[x["card"] for x in controls], blocks, rules)
        for _ in cases:
            yield next(results)
        # Compare all legs, statuses, times and prices, not just net totals.
        if list(results) != controls:
            raise ValueError("historical path did not reproduce")
        verified += len(controls)
        blocks.clear()
    for c in pending:
        counts[c["rule"]]["NO_WINDOW"] += 1
    if verified != len(old) or not verified:
        raise ValueError("incomplete control replay")


def comparison(old, new):
    prev = {KEY(x["card"]):x for x in old}
    curr = {KEY(x["card"]):x for x in new}
    common = prev.keys() & curr.keys()
    unchanged = [k for k in common if prev[k]["card"]["stop"] == curr[k]["card"]["stop"]]
    if (len(prev) != len(old) or len(curr) != len(new)
            or any(prev[k]["chart"] != curr[k]["chart"] for k in unchanged)):
        raise ValueError("duplicate or inconsistent paths")
    paired = [k for k in common if all(audit.sweep.settled(rows[k]) for rows in (prev, curr))]
    return dict(signals=len(old), same_clock=len(common), stop_changed=len(common)-len(unchanged),
                added=len(curr)-len(common), dropped=len(prev)-len(common),
                previous=study.comparison(old)["joint"], paired=len(paired),
                same_entries={label: study.comparison([rows[k] for k in paired])["joint"]
                              for label, rows in (("old",prev), ("new",curr))})


def report(source, records, meta):
    original, old = source
    results = study.summarize(records, meta["counts"], audit.RULES)
    groups, history = defaultdict(list), defaultdict(list)
    for r in records:
        c = r["card"]
        if c["tags"] != [c["rule"]] or c["known"] != c["formation"][-1]["end"]:
            raise ValueError("unexpected clock or extra tag")
        groups[c["rule"]].append(r)
    for r in old:
        history[r["card"]["rule"]].append(r)
    if (meta["controls"] != len(old) or meta["rules"] != original["meta"]["rules"]
            or meta["ticks"] != original["meta"]["ticks"]
            or (set(meta["counts"]) | set(meta["pending"])) - set(results)):
        raise ValueError("wrong input inventory")
    for name, sample in results.items():
        rows = groups[name]
        counts = sample["resolutions"]
        if (len(rows) != counts.get("SIGNAL",0)
                or sum(counts.values()) != meta["pending"].get(name,0)):
            raise ValueError("candidate count mismatch")
        sample["common_grid"] = audit.tf.common(rows)
        sample["exposure"] = {k: audit.tf.exposure(rows, k+"_5") for k in study.SPLITS}
        if name in OLD:
            sample["baseline"] = dict(name=OLD[name], **comparison(history[OLD[name]], rows))
    return dict(decision="R2_DEVELOPMENT_ONLY_NO_PROMOTION", design=dict(base.DESIGN, lock="341ba64"),
                flags=original["flags"], sources=original["sources"], meta=meta, results=results,
                parents={str(k.name):v for k,v in PARENTS.items()})


def inspect(folder, source):
    m = read_metadata(local(folder, "manifest.json"))[0]
    saved, digest, _ = read_metadata(local(folder,"report.json"))
    paths = local(folder, "paths.jsonl")
    if (m.pop("sha256") != content_hash(m) or m["id"] != OUTPUT.name or m["report"] != digest
            or m["paths"] != file_hash(paths)
            or report(source, list(base.trade_group_labels.rows(paths)), m["meta"]) != saved):
        raise ValueError("R2 reconciliation failed")
    return saved


def run(root, source):
    folder = local(root, OUTPUT)
    if folder.exists():
        raise FileExistsError("R2 already exists; use inspect")
    code = codes()
    _, _, chunks, rules = base.native.native(root)
    hashes = base.source_quotes.verify(root, chunks)
    if content_hash(hashes) != study.CACHE_DIGEST or asdict(rules) != source[0]["meta"]["rules"]:
        raise ValueError("changed quote archive or costs")
    digests = {c[2]: h for c,h in zip(chunks, hashes, strict=True)}
    minutes = prior.candles(root)
    pending = list(audit.scan(minutes, audit.e.daily.daily_reference(root)[0]))
    counts = defaultdict(Counter)
    records = list(replay(root, chunks, digests, rules, pending, source[1], counts))
    meta = dict(minutes=len(minutes), ticks=sum(c[1]["quality"]["tick_count"] for c in chunks),
                pending=dict(Counter(x["rule"] for x in pending)), counts=dict(counts),
                rules=asdict(rules), controls=len(source[1]))
    result = report(source, records, meta)
    with TemporaryDirectory(dir=folder.parent, prefix=".r2-") as work:
        tmp = Path(work)
        with (tmp/"paths.jsonl").open("x", encoding="utf-8", newline="\n") as out:
            for r in records:
                out.write(json.dumps(r, allow_nan=False, separators=(",", ":"))+"\n")
        _write_json(tmp/"report.json", result)
        m = dict(id=OUTPUT.name, created_at=datetime.now(UTC).isoformat(), meta=meta, code=code,
                 report=file_hash(tmp/"report.json"), paths=file_hash(tmp/"paths.jsonl"))
        _write_json(tmp/"manifest.json", dict(m, sha256=content_hash(m)))
        if code != codes() or inspect(tmp,source) != result:
            raise ValueError("R2 changed before publication")
        tmp.rename(folder)
    return result


def display(result, tp, pct, side=None):
    print(result["decision"], "verified controls", result["meta"]["controls"],
          "TP1", tp, "share", pct, side or "both directions")
    print("rule signals filled TP1 SL unknown settled2 open2 joint net2 net3")
    for name in audit.RULES:
        row = result["results"][name]
        data = row["primary_by_group"][side] if side else row["profiles"][f"{tp}_{pct}"]
        a, j = data["2"]["chart"], data["joint"]
        print(name, data["count"] if side else row["signals"], a["filled"],
              *(a["first"].get(k, 0) for k in ("TARGET", "ORIGINAL_SL", "UNKNOWN")),
              a["settled"], a["unresolved"], j["count"],
              *("-" if j[n] is None else f"{j[n]/100:+.2f}" for n in ("2","3")))
    print("Joint simulated USD on settled pairs only; not portfolio results.")
    print(OUTPUT/"report.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("run", "inspect"))
    parser.add_argument("--tp1", type=int, choices=(4,5,6), default=5)
    parser.add_argument("--percent", type=int, choices=(60,70), default=60)
    parser.add_argument("--side", choices=("LONG","SHORT","early","later"))
    args = parser.parse_args()
    if args.side and (args.tp1, args.percent) != (5,60):
        parser.error("side and period breakdowns are for primary 5/60 only")
    try:
        root = Path.cwd()
        source = parents(root)
        result = run(root, source) if args.action == "run" else inspect(local(root, OUTPUT), source)
        display(result, args.tp1, args.percent, args.side)
    except (ValueError, KeyError, TypeError, OSError, EOFError) as exc:
        parser.exit(1, f"R2 stopped safely: {exc}\n")


if __name__ == "__main__":
    main()
