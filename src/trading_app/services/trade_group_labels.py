"""P1 Phase 3: create or verify a fixed local development-only label artifact."""

import argparse
import json
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from trading_app.decision_episodes import shape_dataset as shapes
from trading_app.decision_episodes import tick_source, tick_outcomes
from trading_app.decision_episodes import trade_group_labels as labels
from trading_app.decision_episodes.artifacts import _contained, read_metadata
from trading_app.decision_episodes.chart_dataset import _write_json, file_hash, source_chunks
from trading_app.decision_episodes.protocol import content_hash
from trading_app.simulator import trade_groups as engine

OUTPUT = Path("data/normalized/mt5/xauusd/trade_group_labels/icmarkets-xauusd-groups-01")
SHAPES = "icmarkets-xauusd-batch1-shapes-02"
SHAPE_HASH = "0beff14c37f35c37d6277b112aef30a970cdc961f697f67fa6537a5044a92a8b"
SOURCES = dict(protocol=shapes.DIGEST, shapes=SHAPE_HASH)
FLAGS = dict(test_opened=False, holdout_opened=False, prospective_outcomes_opened=False,
             p2_runtime_accessed=False, mt5_connected=False, orders_enabled=False,
             pnl_calculated=True, model_promoted=False, ml_training_performed=False,
             historical_fills_verified=False)
FILES = ("report.json", "labels.jsonl", "paths.jsonl")


def codes():
    files = [Path(__file__), *(Path(m.__file__) for m in
                              (labels, engine, tick_source, tick_outcomes, shapes))]
    return {f.name: file_hash(f) for f in files}


def rows(path):
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            yield json.loads(line)


def inspect(folder):
    """Verify saved files without reopening historical prices or the terminal."""
    manifest = read_metadata(_contained(folder, folder / "manifest.json"))[0]
    digest = manifest.pop("manifest_sha256")
    if (digest != content_hash(manifest) or manifest["study"] != OUTPUT.name
            or manifest["sources"] != SOURCES or set(manifest["files"]) != set(FILES)):
        raise ValueError("changed group manifest")
    for f in FILES:
        if file_hash(_contained(folder, folder / f)) != manifest["files"][f]:
            raise ValueError(f"changed group artifact: {f}")
    report = read_metadata(folder / FILES[0])[0]
    if report["flags"] != FLAGS:
        raise ValueError("unexpected study flags")
    saved, keys = [], set()
    for row, path in zip(rows(folder / FILES[1]), rows(folder / FILES[2]), strict=True):
        candidate, profile, result = path["candidate"], path["profile"], path["result"]
        key = (candidate["decision_ms"], candidate["side"], profile)
        if (key in keys or key[:2] != (result["decision_ms"], result["side"])
                or row != labels.label(candidate, profile, result)):
            raise ValueError("group label mismatch")
        keys.add(key)
        saved.append((candidate, profile, result))
    if (len(keys) != report["candidates"] * len(engine.PLANS)
            or len({key[:2] for key in keys}) != report["candidates"]
            or content_hash(labels.summarize(saved)) != content_hash(report["profiles"])):
        raise ValueError("group counts do not reconcile")
    return report


def publish(target, report, records, original):
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent, prefix=".groups-") as work:
        tmp = Path(work)
        _write_json(tmp / FILES[0], report)
        with (tmp / FILES[1]).open("w", encoding="utf-8") as answers, \
                (tmp / FILES[2]).open("w", encoding="utf-8") as paths:
            for candidate, name, result in records:
                trace = dict(candidate=candidate, profile=name, result=result)
                paths.write(json.dumps(trace, allow_nan=False) + "\n")
                answers.write(json.dumps(labels.label(candidate, name, result), allow_nan=False) + "\n")
        m = dict(study=OUTPUT.name, sources=SOURCES, code=original,
                 created_at=datetime.now(UTC).isoformat(), files={k: file_hash(tmp / k) for k in FILES})
        _write_json(tmp / "manifest.json", {**m, "manifest_sha256": content_hash(m)})
        if original != codes() or content_hash(inspect(tmp)) != content_hash(report):
            raise ValueError("group study changed during build")
        tmp.rename(target)


def run(root):
    target = _contained(root, root / OUTPUT)
    if target.exists():
        raise FileExistsError("group study exists; use inspect, not run")
    original = codes()
    protocol = shapes._protocol(root)
    path = shapes.dataset_path(root, SHAPES)
    if file_hash(_contained(path, path / "manifest.json")) != SHAPE_HASH:
        raise ValueError("unexpected shapes archive")
    _, data = shapes.inspect(root, SHAPES)
    rules = labels.rules_from(source_chunks(root, protocol))
    chunks = tick_source.tick_chunks(root, protocol)
    seeds = list(labels.candidates(data, chunks))
    if not seeds:
        raise ValueError("no eligible development events")
    print(f"{len(seeds)} decision/side pairs, two fixed profiles; no model fitting", flush=True)
    blocks = labels.quote_blocks(chunks, lambda s: print(s, flush=True))
    records = sorted(labels.replay(seeds, blocks, rules),
                     key=lambda r: (r[0]["decision_ms"], r[0]["side"], r[1]))
    if len(records) != len(seeds) * len(engine.PLANS):
        raise ValueError("missing group records")
    report = dict(flags=FLAGS, candidates=len(seeds), chunks=len(chunks),
                  ticks=sum(m["quality"]["tick_count"] for _, m, _, _ in chunks),
                  rules=asdict(rules), max_gap_ms=engine.MAX_GAP_MS,
                  entry_delay_ms=engine.ENTRY_WAIT_MS, protection_window_ms=engine.PROTECTION_WINDOW_MS,
                  holding_timeout_ms=None, profiles=labels.summarize(records))
    publish(target, report, records, original)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("run", "inspect"))
    args = parser.parse_args()
    root = Path.cwd()
    try:
        report = run(root) if args.action == "run" else inspect(_contained(root, root / OUTPUT))
    except (ValueError, KeyError, OSError) as exc:
        parser.exit(1, f"group study failed safely: {exc}\n")
    print(f"Development only: {report['ticks']:,} quotes; {report['candidates']} candidates.")
    for name, summary in report["profiles"].items():
        print(name, summary["counts"], summary["interruptions"])
    print("No time exit, ML, P2 access or orders. Unresolved is not a loss.")
    print(OUTPUT / FILES[0])


if __name__ == "__main__":
    main()
