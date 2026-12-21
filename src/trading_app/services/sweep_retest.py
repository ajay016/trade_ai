"""P1 R1c: offline replay of earlier swings, stacked clocks and block returns."""
import argparse
from collections import Counter, defaultdict
from dataclasses import asdict
from datetime import UTC, datetime
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from trading_app.decision_episodes import sweep_retest as sweep
from trading_app.decision_episodes.artifacts import read_metadata
from trading_app.decision_episodes.chart_dataset import file_hash, _write_json
from trading_app.decision_episodes.protocol import content_hash
from trading_app.decision_episodes.public_gold import local
from trading_app.services import source_frames as prior, source_retest as base

OUTPUT = base.OUTPUT.parent/"gold-r1c-01"


def codes():
    return {**prior.codes(), "services/sweep_retest.py": file_hash(Path(__file__)),
            "decision_episodes/sweep_retest.py": file_hash(Path(sweep.__file__))}


def verify_controls(archive, records):
    def controls(rows):
        return sorted((r for r in rows if r["card"]["rule"] in sweep.CONTROLS),
                      key=lambda r: (r["card"]["rule"], r["card"]["decision_ms"], r["card"]["side"]))

    old, new = controls(archive), controls(records)
    if not old or old != new:
        raise ValueError("R1 signal, fixed or chart path did not reproduce")
    return len(old)


def report(source, records, meta):
    previous, archive = source
    verified = verify_controls(archive, records)
    names = Counter(x["card"]["rule"] for x in records)
    for name in sweep.RULES:
        counts = meta["audits"].get(name, {})
        if names[name] != counts.get("SIGNAL", 0) or sum(counts.values()) != meta["pending"].get(name, 0):
            raise ValueError("unreconciled trigger counts")
    return dict(decision="R1C_DEVELOPMENT_ONLY_NO_PROMOTION", verified=verified,
                design=dict(previous["design"], correction="e56bece"),
                sources=previous["sources"], flags=previous["flags"],
                parent_report=prior.PARENT, parent_paths=prior.PATHS,
                meta=meta, results=sweep.results(records, meta["audits"]))


def inspect(folder, source):
    m = read_metadata(local(folder, "manifest.json"))[0]
    saved, digest, _ = read_metadata(local(folder, "report.json"))
    paths = local(folder, "paths.jsonl")
    if (m.pop("sha256") != content_hash(m) or m["id"] != OUTPUT.name
            or m["report"] != digest or m["paths"] != file_hash(paths)
            or report(source, list(base.trade_group_labels.rows(paths)), m["meta"]) != saved):
        raise ValueError("R1c reconciliation failed")
    return saved


def publish(folder, source, records, meta, code):
    if folder.exists():
        raise FileExistsError("R1c already exists; use inspect")
    with TemporaryDirectory(dir=folder.parent, prefix=".r1c-") as work:
        tmp = Path(work)
        with (tmp/"paths.jsonl").open("x", encoding="utf-8", newline="\n") as out:
            for record in records:
                out.write(json.dumps(record, allow_nan=False, separators=(",", ":"))+"\n")
        result = report(source, records, meta)
        _write_json(tmp/"report.json", result)
        m = dict(id=OUTPUT.name, created_at=datetime.now(UTC).isoformat(), code=code, meta=meta,
                 report=file_hash(tmp/"report.json"), paths=file_hash(tmp/"paths.jsonl"))
        _write_json(tmp/"manifest.json", dict(m, sha256=content_hash(m)))
        if codes() != code or inspect(tmp, source) != result:
            raise ValueError("R1c inputs or outputs changed")
        tmp.rename(folder)
    return result


def run(root, source):
    folder = local(root, OUTPUT)
    if folder.exists():
        raise FileExistsError("R1c already exists; use inspect")
    code = codes()
    _, _, chunks, rules = base.native.native(root)
    hashes = base.source_quotes.verify(root, chunks)
    if (content_hash(hashes) != base.study.CACHE_DIGEST
            or asdict(rules) != source[0]["meta"]["rules"]):
        raise ValueError("changed quote sources or costs")
    digests = {c[2]: h for c, h in zip(chunks, hashes, strict=True)}
    minutes = prior.candles(root)
    counts, audits = defaultdict(Counter), defaultdict(Counter)
    pending = list(sweep.scan(minutes, counts))
    names = dict(Counter(c["rule"] for c in pending))
    print("P1 candidates before bid checks", names, flush=True)
    records = list(sweep.tf.simulate(root, chunks, digests, rules, pending, audits))
    meta = dict(pending=names, audits=dict(audits), sweeps=dict(counts), minutes=len(minutes),
                rules=asdict(rules), ticks=source[0]["meta"]["ticks"])
    return publish(folder, source, records, meta, code)


def display(result, tp, pct):
    print(result["decision"], "reproduced:", result["verified"], "TP1:", tp, "share:", pct)
    print("side rule signals fills TP1 SL unknown_first settled2 unresolved2 joint net2 net3")

    def usd(cents):
        return "-" if cents is None else f"{cents/100:+.2f}"

    for side, samples in result["results"]["by_side"].items():
        for name in sweep.RULES:
            if name not in samples:
                continue
            sample = samples[name]
            p = sample["profiles"][f"{tp}_{pct}"]
            a, j = p["2"]["chart"], p["joint"]
            print(side, name, sample["signals"], a["filled"],
                  *(a["first"].get(k, 0) for k in ("TARGET", "ORIGINAL_SL", "UNKNOWN")),
                  a["settled"], a["unresolved"], j["count"], usd(j["2"]), usd(j["3"]))
    print("USD only where both groups settled for this rule. Not a portfolio or matched between rules.")
    if (tp, pct) == (5, 60):
        print("Same-parent comparisons: complete/common early and later; matched USD left/right")
        for side, tests in result["results"]["comparisons"].items():
            for key, test in tests.items():
                both = test["all"]
                print(side, key, *(f"{test[p]['completed']}/{test[p]['common']}" for p in ("early", "later")),
                      *(n+"TP:"+"/".join(usd(both[k][n]["cents"]) for k in ("left", "right"))
                        for n in ("2", "3")), "sufficient" if test["supported"] else "insufficient")
    print(OUTPUT/"report.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("run", "inspect"))
    parser.add_argument("--tp1", type=int, choices=(4, 5, 6), default=5)
    parser.add_argument("--percent", type=int, choices=(60, 70), default=60)
    args = parser.parse_args()
    try:
        root = Path.cwd()
        source = prior.parent(root)
        result = run(root, source) if args.action == "run" else inspect(local(root, OUTPUT), source)
        display(result, args.tp1, args.percent)
    except (OSError, ValueError, KeyError, TypeError, EOFError) as exc:
        parser.exit(1, f"R1c stopped safely: {exc}\n")


if __name__ == "__main__":
    main()
