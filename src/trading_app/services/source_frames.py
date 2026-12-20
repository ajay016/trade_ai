"""P1 only. R1b corrected timeframe replay; retain R1 and replace, never pool."""
import argparse
from collections import Counter, defaultdict
from dataclasses import asdict
from datetime import UTC, datetime
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from trading_app.decision_episodes import source_frames as frames
from trading_app.decision_episodes.artifacts import read_metadata
from trading_app.decision_episodes.chart_dataset import file_hash, _write_json
from trading_app.decision_episodes.protocol import content_hash
from trading_app.decision_episodes.public_gold import local
from trading_app.services import source_retest as base

OUTPUT = base.OUTPUT.parent/"gold-r1b-01"
PARENT = "f610fb8f0eb7de85b899f8eeb2a93b7f8e83ecd70cbdb3abc8a6074c5dfe60c7"
PATHS = "26871d376cbcff9c4869afcc071a6c1c74345b7ce2ea3597d9c4028704d4dda1"


def codes():
    return {**base.codes(), "services/source_frames.py": file_hash(Path(__file__)),
            "decision_episodes/source_frames.py": file_hash(Path(frames.__file__))}


def parent(root):
    folder = local(root, base.OUTPUT)
    m = read_metadata(local(folder,"manifest.json"))[0]
    if m["report"] != PARENT or m["paths"] != PATHS:
        raise ValueError("different R1 evidence")
    report = base.inspect(folder)
    rows = list(base.trade_group_labels.rows(local(folder,"paths.jsonl")))
    if file_hash(local(folder, "paths.jsonl")) != PATHS:
        raise ValueError("R1 changed during read")
    return report, rows


def report(source, records, meta):
    prior, original = source
    audits = prior["meta"]["audits"]
    names = Counter(r["card"]["rule"] for r in records)
    for name in (*frames.REPLACE, frames.EXTRA):
        stats = meta["audits"].get(name,{})
        if names[name] != stats.get("SIGNAL",0) or sum(stats.values()) != meta["pending"].get(name,0):
            raise ValueError("pending counts don't reconcile")
    results = frames.merge(original, records, audits, meta["audits"])
    return dict(design=prior["design"], sources=prior["sources"], flags=prior["flags"],
                parent_report=PARENT, parent_paths=PATHS, replaced=list(frames.REPLACE),
                decision="R1B_REPLACES_M5_DEVELOPMENT_ONLY_NO_PROMOTION", results=results,
                meta={**meta, "verified":prior["meta"]["verified"], "ticks":prior["meta"]["ticks"]})


def inspect(folder, source):
    m = read_metadata(local(folder,"manifest.json"))[0]
    r,digest,_ = read_metadata(local(folder,"report.json"))
    paths = local(folder,"paths.jsonl")
    if (m.pop("sha256") != content_hash(m) or m["id"] != OUTPUT.name or m["report"] != digest
            or m["paths"] != file_hash(paths)
            or report(source, list(base.trade_group_labels.rows(paths)), m["meta"]) != r):
        raise ValueError("R1b reconciliation failed")
    return r


def publish(folder, source, records, meta, code):
    if folder.exists():
        raise FileExistsError("R1b already exists; use inspect")
    with TemporaryDirectory(dir=folder.parent,prefix=".r1b-") as work:
        tmp = Path(work)
        with (tmp/"paths.jsonl").open("x",encoding="utf-8",newline="\n") as out:
            for record in records:
                out.write(json.dumps(record, allow_nan=False, separators=(",",":"))+"\n")
        result = report(source, records, meta)
        _write_json(tmp/"report.json",result)
        m = dict(id=OUTPUT.name, created_at=datetime.now(UTC).isoformat(), code=code, meta=meta,
                 report=file_hash(tmp/"report.json"), paths=file_hash(tmp/"paths.jsonl"))
        _write_json(tmp/"manifest.json",dict(m,sha256=content_hash(m)))
        if codes() != code or inspect(tmp, source) != result:
            raise ValueError("R1b inputs or outputs changed")
        tmp.rename(folder)
    return result


def candles(root):
    n = base.native
    parts = [x for x in n.chart_dataset.source_chunks(root,n.shape_dataset._protocol(root))
             if n.utc(x[1]["requested_end"]) > n.START and n.utc(x[1]["requested_start"]) < n.END]
    return [m for m in n.chart_dataset.iter_bars(parts,n.END) if n.START <= m.start < n.END]


def run(root, source):
    target = local(root, OUTPUT)
    if target.exists():
        raise FileExistsError("R1b already exists; use inspect")
    code = codes()
    _, _, chunks, rules = base.native.native(root)
    hashes = base.source_quotes.verify(root,chunks)
    if (content_hash(hashes) != base.study.CACHE_DIGEST or
            asdict(rules) != source[0]["meta"]["rules"]):
        raise ValueError("changed quote sources or costs")
    digests = {c[2]:h for c,h in zip(chunks,hashes,strict=True)}
    minutes = candles(root)
    h4 = list(frames.broker_h4(minutes))
    hours, quarters = (list(map(base.cards.bar,base.cards.frames(minutes,k))) for k in (60,15))
    pending = list(frames.scan(h4, hours, quarters))
    counts = dict(Counter(c["rule"] for c in pending))
    print("P1 corrected cards before quote checks", counts, flush=True)
    audits = defaultdict(Counter)
    records = list(frames.simulate(root, chunks, digests, rules, pending, audits))
    meta = dict(pending=counts, audits=dict(audits), minutes=len(minutes), h4=len(h4),
                h1=len(hours), m15=len(quarters))
    return publish(target,source,records,meta,code)


def risk_view(root, source):
    """Read-only supplement: no new filters or reranking based on missing trades."""
    folder = local(root, OUTPUT)
    inspect(folder, source)
    rows = list(base.trade_group_labels.rows(local(folder,"paths.jsonl")))
    archive = [x for x in source[1] if x["card"]["rule"] not in frames.REPLACE]
    print("TP1=5, 60% allocation; amounts USD. Stress is a scenario, NOT observed or a bound.")
    print("rule legs settled unknown settled_net median_initial_risk if_unknown_stopped")
    for name in frames.RULES:
        sample = [x for x in archive+rows if name in x["card"]["tags"]]
        for n in (2,3):
            stats = frames.exposure(sample, f"{n}_5")
            if stats["settled"] or stats["unknown"]:
                print(name,n,stats["settled"],stats["unknown"],
                      *("-" if stats[k] is None else f"{stats[k]/100:.2f}"
                        for k in ("known_net","median_risk","stress_total")))
    history = {x["end"]: seq for seq in frames.sequences(frames.broker_h4(candles(root))) for x in seq}
    print("V18 UTC decision, side, pre-mother move, mother/baby tick counts, prior support/resistance")
    for row in rows:
        c = row["card"]
        if c["rule"] == "V18_inside":
            v = frames.inside_context(history[c["known"]], c)
            print(datetime.fromtimestamp(c["decision_ms"]/1000,UTC).isoformat(), c["side"],
                  v["delta"]/100, *v["measurements"],
                  *("-" if v[k] is None else v[k]/100 for k in ("support","resistance")))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("inspect","run","risk"))
    parser.add_argument("--tp1",type=int,choices=(4,5,6),default=5)
    parser.add_argument("--percent",type=int,choices=(60,70),default=60)
    args = parser.parse_args()
    try:
        root = Path.cwd()
        source = parent(root)
        if args.action == "risk":
            if (args.tp1,args.percent) != (5,60):
                parser.error("risk uses only the predeclared 5/60 setting")
            return risk_view(root, source)
        result = run(root,source) if args.action=="run" else inspect(local(root,OUTPUT),source)
        base.display(result,args.tp1,args.percent,rules=frames.RULES,folder=OUTPUT)
    except (OSError, ValueError, KeyError, TypeError, EOFError) as exc:
        parser.exit(1, f"R1b stopped safely: {exc}\n")


if __name__ == "__main__":
    main()
