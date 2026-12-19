"""Count, compare or verify four frozen P1 S01 development rules offline."""

import argparse
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from trading_app.decision_episodes import (
    entry_coverage, s01_comparison as study, shape_dataset, strategy_shapes, tick_source,
)
from trading_app.decision_episodes.artifacts import _contained, read_metadata
from trading_app.decision_episodes.chart_dataset import _write_json, file_hash
from trading_app.decision_episodes.protocol import content_hash
from trading_app.services import trade_group_labels as groups

OUTPUT = Path("data/research/xauusd/s01_comparison/icmarkets-xauusd-s01-01")
GROUP_HASH = "07a853ad6eb20c5933d30c509e59243bede566f286dc0ff06f5d4a9578e60bf4"
SOURCES = dict(protocol=shape_dataset.DIGEST, shapes=groups.SHAPE_HASH, groups=GROUP_HASH)
FILES = ("evidence.json", "report.json")
FLAGS = dict(test_opened=False, holdout_opened=False, prospective_outcomes_opened=False,
             mt5_connected=False, p2_runtime_accessed=False, ml_training_performed=False,
             orders_enabled=False, model_promoted=False, development_only=True)


def codes():
    files = [Path(__file__), *(Path(m.__file__) for m in (
        study, strategy_shapes, shape_dataset, entry_coverage, tick_source, groups))]
    return {p.parent.name + "/" + p.name: file_hash(p) for p in files}


def collect(root):
    # Shape keys and tick windows alone decide whether labels can be opened.
    folder = shape_dataset.dataset_path(root, groups.SHAPES)
    if file_hash(_contained(folder, folder/"manifest.json")) != groups.SHAPE_HASH:
        raise ValueError("wrong shape archive")
    _, data = shape_dataset.inspect(root, groups.SHAPES)
    chunks = tick_source.tick_chunks(root, shape_dataset._protocol(root))
    return study.scan(data, chunks)


def outcomes(root, events):
    if study.frequency(events)["failed"]:
        return []
    folder = _contained(root, root/groups.TIES_OUTPUT)
    manifest = _contained(folder, folder/"manifest.json")
    if file_hash(manifest) != GROUP_HASH:
        raise ValueError("wrong group archive")
    groups.inspect(folder, inert_ties=True)
    return study.attach(events["setups"], groups.rows(_contained(folder, folder/"paths.jsonl")))


def report(evidence):
    rows = evidence["observations"]
    return dict(design=study.DESIGN, flags=dict(FLAGS, development_paths_used=bool(rows)),
                **study.compare(evidence["events"], rows))


def inspect(folder):
    """Reconcile the saved counts and dollar comparisons without price or label archives."""
    manifest = read_metadata(_contained(folder, folder/"manifest.json"))[0]
    if (manifest.pop("manifest_sha256") != content_hash(manifest)
            or manifest["study"] != OUTPUT.name or manifest["design"] != study.DESIGN
            or manifest["sources"] != SOURCES or set(manifest["files"]) != set(FILES)):
        raise ValueError("S01 manifest mismatch")
    values = []
    for name in FILES:
        data, digest, _ = read_metadata(_contained(folder, folder/name))
        if manifest["files"][name] != digest:
            raise ValueError(f"changed S01 file: {name}")
        values.append(data)
    if report(values[0]) != values[1]:
        raise ValueError("S01 results do not reconcile")
    return values[1]


def publish(target, evidence, original):
    if target.exists():
        raise FileExistsError("S01 study exists; use inspect")
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".s01-", dir=target.parent) as work:
        tmp = Path(work)
        _write_json(tmp/FILES[0], evidence)
        _write_json(tmp/FILES[1], report(evidence))
        manifest = dict(study=OUTPUT.name, design=study.DESIGN, sources=SOURCES, code=original,
                        created_at=datetime.now(UTC).isoformat(),
                        files={f: file_hash(tmp/f) for f in FILES})
        _write_json(tmp/"manifest.json", {**manifest, "manifest_sha256": content_hash(manifest)})
        verified = inspect(tmp)
        if codes() != original:
            raise ValueError("code changed during S01 comparison")
        tmp.rename(target)
    return verified


def print_counts(counts):
    for period, part in counts["periods"].items():
        totals = {k: part["arms"][k]["total"] for k in study.ARMS}
        print(period, "breakouts", part["breakouts"]["total"], "confirmed", totals,
              "strict TRAP count only", part["trap"]["total"], flush=True)
    print("Count gate:", counts["failed"] or "PASS", flush=True)


def run(root):
    target = _contained(root, root/OUTPUT)
    if target.exists():
        raise FileExistsError("S01 study exists; use inspect")
    original = codes()
    events = collect(root)
    print_counts(study.frequency(events))
    observations = outcomes(root, events)
    return publish(target, dict(events=events, observations=observations), original)


def money(cents):
    return "-" if cents is None else f"{cents/100:+.2f}"


def display(result):
    print(result["decision"])
    if "samples" in result:
        for name in ("all", "repeated"):
            sample = result["samples"][name]
            print(name, "after overlap removal | simulated USD, not portfolio P&L")
            print("arm  fills  TP1/SL/?  settled  net  per_common_A  vs_A  early_net  later_net")
            for arm in study.ARMS:
                r = sample["total"][arm]
                first = f"{r['tp1']}/{r['stop']}/{r['first_unknown']}"
                print(arm, r["fills"], first, r["settled"], money(r["net_cents"]),
                      money(r["cents_per_opportunity"]), money(r["delta_cents"]),
                      *(money(sample["periods"][p][arm]["net_cents"]) for p in study.PERIODS))
        for arm in study.ARMS:
            print(arm, result["verdict"][arm]["status"])
    print("No training, reserved outcomes, terminal or orders.")
    print(OUTPUT/FILES[1])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["count", "run", "inspect"])
    action = parser.parse_args().action
    root = Path.cwd()
    try:
        if action == "count":
            print_counts(study.frequency(collect(root)))
            return
        if action == "inspect":
            result = inspect(_contained(root, root/OUTPUT))
            print_counts(result["counts"])
        else:
            result = run(root)
        display(result)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.exit(1, f"S01 comparison failed safely: {exc}\n")


if __name__ == "__main__":
    main()
