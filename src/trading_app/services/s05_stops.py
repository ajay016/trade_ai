"""P1 S05.2a: compare fixed and absolute initial stops on the previous native decisions."""

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from trading_app.decision_episodes import s05_stops as study
from trading_app.decision_episodes.artifacts import read_metadata
from trading_app.decision_episodes.chart_dataset import _write_json, file_hash
from trading_app.decision_episodes.protocol import content_hash
from trading_app.decision_episodes.public_gold import local
from trading_app.services import s05_structure as previous

OUTPUT = Path("data/research/xauusd/s05_stops/gold-s05-2a-01")
SOURCE = "2f42ef9cbd4592ff0fab3657e276dba1fdb2468ac9d933ae75a55efc89c95fd9"


def codes():
    return {**previous.codes(), **{path.parent.name+"/"+path.name: file_hash(path)
                                   for path in [Path(__file__), Path(study.__file__)]}}


def read_rows(path):
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle]


def original(root):
    folder = local(root, previous.OUTPUT/"native")
    if file_hash(local(folder, "manifest.json")) != SOURCE:
        raise ValueError("wrong S05.2 native artifact")
    previous.inspect(folder, "native")
    return (read_rows(local(folder, "zones.jsonl")), read_rows(local(folder, "groups.jsonl")))


def report(pairs):
    return dict(design=study.DESIGN, source=SOURCE, flags=dict(previous.prior.FLAGS,
                pnl_calculated=True, historical_fills_verified=False),
                decisions=len({study.key(x["seed"]) for x in pairs}), cases=len(pairs),
                by_rule=study.summarize(pairs), decision="DEVELOPMENT_COMPARISON_ONLY")


def inspect(folder):
    m = read_metadata(local(folder, "manifest.json"))[0]
    result, digest, _ = read_metadata(local(folder, "report.json"))
    path = local(folder, "pairs.jsonl")
    if (m.pop("sha256") != content_hash(m) or m["id"] != OUTPUT.name
            or m["pairs"] != file_hash(path) or m["report"] != digest):
        raise ValueError("structural stop evidence changed")
    if result != report(read_rows(path)):
        raise ValueError("structural stop summary mismatch")
    return result


def publish(folder, pairs, code):
    if folder.exists():
        raise FileExistsError("fixed study already exists; use inspect")
    folder.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=folder.parent, prefix=".stops-") as work:
        tmp = Path(work)
        with (tmp/"pairs.jsonl").open("x", encoding="utf-8", newline="\n") as stream:
            for item in pairs:
                stream.write(json.dumps(item, allow_nan=False)+"\n")
        result = report(pairs)
        _write_json(tmp/"report.json", result)
        m = dict(id=OUTPUT.name, code=code, created_at=datetime.now(UTC).isoformat(),
                 pairs=file_hash(tmp/"pairs.jsonl"), report=file_hash(tmp/"report.json"))
        _write_json(tmp/"manifest.json", dict(m, sha256=content_hash(m)))
        if code != codes() or inspect(tmp) != result:
            raise ValueError("source or summary changed during replay")
        tmp.rename(folder)
    return result


def run(root):
    folder = local(root, OUTPUT)
    if folder.exists():
        raise FileExistsError("fixed study already exists; use inspect")
    code = codes()
    saved_maps, controls = original(root)
    native = study.native
    maps, m5, chunks, rules = native.native(root)
    seeds = list(native.candidates(maps, m5))
    if maps != saved_maps or seeds != [x["seed"] for x in controls]:
        raise ValueError("changed S05.2 opportunities")
    windows = [(a, b) for _, _, a, b in chunks]
    blocks = native.groups.quote_blocks(chunks, lambda msg: print(msg, flush=True))
    fixed, pairs = study.compare(maps, seeds, blocks, rules, windows)
    if fixed != controls:
        raise ValueError("fixed replay disagrees with S05.2")
    return publish(folder, pairs, code)


def display(result):
    print(result["decision"], result["decisions"], "original clocks,", result["cases"], "rule cases")
    print("rule  signals  filled  TP1  SL  unknown  paired  fixed_USD  structural_USD  wider")
    for tag in study.native.TAGS:
        row = result["by_rule"][tag]
        def dollars(name):
            cents = row[name]["net_cents"]
            return "-" if cents is None else f"{cents/100:+.2f}"
        print(tag, row["signals"], row["filled"],
              *(row["first"].get(k, 0) for k in ("TARGET", "ORIGINAL_SL", "UNKNOWN")),
              row["settled_pairs"], dollars("fixed"), dollars("structural"), row["wider"])
    print("Paired USD only; different stop risks, overlapping signals, not portfolio returns.")
    print(OUTPUT/"report.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("run", "inspect"))
    args = parser.parse_args()
    root = Path.cwd()
    try:
        display(run(root) if args.action == "run" else inspect(local(root, OUTPUT)))
    except (OSError, ValueError, KeyError, TypeError, EOFError) as exc:
        parser.exit(1, f"S05.2a stopped safely: {exc}\n")


if __name__ == "__main__":
    main()
