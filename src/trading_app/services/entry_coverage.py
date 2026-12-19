"""Audit Phase 3.3a observation limits offline. No broker calls or fitted models."""

import argparse
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from trading_app.decision_episodes import (
    chart_dataset,
    entry_coverage as audit,
    entry_timing,
    shape_dataset,
    tick_outcomes,
    tick_source,
    trade_group_labels,
)
from trading_app.decision_episodes.artifacts import _contained, read_metadata
from trading_app.decision_episodes.chart_dataset import _write_json, file_hash
from trading_app.decision_episodes.chart_features import utc
from trading_app.decision_episodes.protocol import content_hash
from trading_app.services import entry_timing as timing_cli
from trading_app.services import trade_group_labels as groups_cli
from trading_app.simulator import trade_groups

OUTPUT = Path("data/research/xauusd/entry_coverage/icmarkets-xauusd-entry-coverage-01")
PROBE = Path("data/research/xauusd/tick_history_probes/icmarkets-xauusd-standard-ticks-five-year-availability-01.json")
INPUTS = {
    timing_cli.OUTPUT/"manifest.json": "d42293ef15e1444a54ad0cae58fffaf23bfbca0c45af7a2b53a98f80bd5d40b6",
    groups_cli.TIES_OUTPUT/"manifest.json": "07a853ad6eb20c5933d30c509e59243bede566f286dc0ff06f5d4a9578e60bf4",
    shape_dataset.OUTPUT/groups_cli.SHAPES/"manifest.json": groups_cli.SHAPE_HASH,
    PROBE: "71fb856f4f48f7c0f9b00f26d8b9af5e53dcdaae4c86dc91c9c0e2cc8aff4045",
}
SOURCES = {path.as_posix(): digest for path, digest in INPUTS.items()}
SOURCES["protocol"] = shape_dataset.DIGEST
FILES = ("evidence.json", "report.json")
DESIGN = dict(version="3.3b-01", split_ms=audit.BOUNDARY, min_pairs=audit.MIN_PAIRS,
              min_coverage=audit.MIN_COVERAGE, max_gap_ms=trade_groups.MAX_GAP_MS,
              diagnostic="ONLY_INERT_WAIT_BUCKETS_BOTH_ORDERS", primary="UNCHANGED_02")
FLAGS = dict(timing_cli.FLAGS, diagnostic_only=True, sealed_outcomes_opened=False,
             historical_availability_confirmed=False, collected_ticks=False)


def codes():
    modules = (audit, entry_timing, chart_dataset, shape_dataset, tick_source, tick_outcomes,
               trade_group_labels, trade_groups, timing_cli, groups_cli)
    files = [Path(__file__), *(Path(m.__file__) for m in modules)]
    return {p.parent.name+"/"+p.name: file_hash(p) for p in files}


def verify_inputs(root):
    for path, digest in INPUTS.items():
        if file_hash(_contained(root, root/path)) != digest:
            raise ValueError(f"unrecognized audit source: {path}")


def report(evidence):
    traces = evidence["traces"]
    inventory = evidence["uncovered"]
    for r in traces:
        a, b = r["original"], r["diagnostic"]
        if a["id"] != b["id"] or a["start"] != b["start"]:
            raise ValueError("unpaired diagnostics")
        for k in audit.ARMS:
            if a[k]["status"] != "UNKNOWN" and a[k] != b[k]:
                raise ValueError("prior observation changed")
    names = [r["original"]["id"] for r in traces] + [r["id"] for r in inventory]
    if (len(set(names)) != len(names) or len(names) != evidence["blocks"]
            or len(traces) != evidence["covered"]):
        raise ValueError("block totals do not reconcile")
    study = audit.summary(traces)
    periods = study["original"]["periods"].values()
    decision = ("PARK_INSUFFICIENT_EVIDENCE" if any(p["failed"] for p in periods)
                else "REQUIRES_SEPARATE_STABILITY_REVIEW")
    return dict(flags=FLAGS, design=DESIGN, decision=decision, timing=study,
                sensitivity=evidence["sensitivity"], probe=evidence["probe"],
                older=audit.inventory_summary(inventory),
                legacy=audit.legacy_summary(evidence["legacy"]))


def inspect(folder):
    """Check integrity and recompute counts using saved observations, not market data."""
    m = read_metadata(_contained(folder, folder/"manifest.json"))[0]
    if (m.pop("manifest_sha256") != content_hash(m) or m["study"] != OUTPUT.name
            or m["sources"] != SOURCES or m["design"] != DESIGN or set(m["files"]) != set(FILES)):
        raise ValueError("coverage manifest mismatch")
    values = []
    for name in FILES:
        data, digest, _ = read_metadata(_contained(folder, folder/name))
        if digest != m["files"][name]:
            raise ValueError(f"changed coverage file: {name}")
        values.append(data)
    if report(values[0]) != values[1]:
        raise ValueError("coverage totals do not reconcile")
    return values[1]


def publish(target, evidence, original):
    if target.exists():
        raise FileExistsError("coverage study exists; use inspect")
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".coverage-", dir=target.parent) as work:
        tmp = Path(work)
        _write_json(tmp/FILES[0], evidence)
        _write_json(tmp/FILES[1], report(evidence))
        manifest = dict(study=OUTPUT.name, design=DESIGN, sources=SOURCES,
                        created_at=datetime.now(UTC).isoformat(), code=original,
                        files={name: file_hash(tmp/name) for name in FILES})
        _write_json(tmp/"manifest.json", {**manifest, "manifest_sha256": content_hash(manifest)})
        verified = inspect(tmp)
        if original != codes():
            raise ValueError("code changed during audit")
        tmp.rename(target)
    return verified


def run(root):
    target = _contained(root, root/OUTPUT)
    if target.exists():
        raise FileExistsError("coverage study exists; use inspect")
    original = codes()
    verify_inputs(root)
    timing = _contained(root, root/timing_cli.OUTPUT)
    old = _contained(root, root/groups_cli.TIES_OUTPUT)
    baseline = timing_cli.inspect(timing)
    legacy = groups_cli.inspect(old, inert_ties=True)
    parents = read_metadata(timing/"blocks.json")[0]["parents"]
    pairs = read_metadata(timing/"pairs.json")[0]["pairs"]
    probe = read_metadata(root/PROBE)[0]
    protocol = shape_dataset._protocol(root)
    _, shapes = shape_dataset.inspect(root, groups_cli.SHAPES)
    records = list(audit.legacy_rows(groups_cli.rows(old/"paths.jsonl"), shapes))
    del shapes
    if len(records) != legacy["candidates"]:
        raise ValueError("legacy unique decisions mismatch")
    print("Checking uncovered dates against bound M1 ranges only...", flush=True)
    candles = chart_dataset.source_chunks(root, protocol)
    minutes = chart_dataset.iter_bars(candles, utc(protocol["specification"]["cutoff_exclusive"]))
    dates, count = audit.inventory(parents, minutes, probe)
    if count != baseline["scan"]["m1_count"]:
        raise ValueError("M1 inventory changed")
    chunks = tick_source.tick_chunks(root, protocol)
    if any(p["tick_covered"] != any(a <= p["known_ms"] < b for _, _, a, b in chunks)
           for p in parents):
        raise ValueError("tick inventory changed")
    rules = trade_group_labels.rules_from(candles)
    traces = list(audit.diagnostics(pairs, chunks, rules, lambda s: print(s, flush=True)))
    evidence = dict(blocks=len(parents), covered=len(pairs), traces=traces, uncovered=dates,
                    legacy=records, sensitivity=audit.sensitivity(pairs),
                    probe=probe["summary"])
    verify_inputs(root)
    return publish(target, evidence, original)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["run", "inspect"])
    args = parser.parse_args()
    root = Path.cwd()
    try:
        result = run(root) if args.action == "run" else inspect(_contained(root, root/OUTPUT))
    except (ValueError, OSError, KeyError, TypeError) as exc:
        parser.exit(1, f"coverage audit failed safely: {exc}\n")
    print(result["decision"])
    for key in ("original", "diagnostic"):
        data = result["timing"][key]
        print(key, "blocks", data["parents"], "known incl skips", data["complete"],
              "known with fill", data["informative"])
        for period, part in data["periods"].items():
            print(" ", period, "informative", part["informative"], "of", part["parents"],
                  "blocks; failures", part["failed"])
    print("First wait conflicts:", result["timing"]["first_ties"])
    older = result["older"]
    print("Outside archive:", older["blocks"], "blocks on", older["utc_dates"], "UTC dates;",
          "possible returns (not fills):", older["range_candidates"]["blocks"])
    print("Prior study only: known TP1 races after overlap:",
          result["legacy"]["representatives"]["known"])
    print("No scores replaced, training, broker queries or orders.")
    print(OUTPUT/FILES[1])


if __name__ == "__main__":
    main()
