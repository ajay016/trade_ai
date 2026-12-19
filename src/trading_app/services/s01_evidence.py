"""Phase 4.2 offline S01 uncertainty audit. No new broker requests."""

import argparse
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from trading_app.decision_episodes import (
    s01_evidence as audit, shape_dataset, tick_source,
)
from trading_app.decision_episodes.artifacts import _contained, read_metadata
from trading_app.decision_episodes.chart_dataset import _write_json, file_hash
from trading_app.decision_episodes.protocol import content_hash
from trading_app.services import s01_comparison as prior
from trading_app.services import trade_group_labels as groups
from trading_app.simulator.trade_groups import Rules

OUTPUT = Path("data/research/xauusd/s01_evidence/icmarkets-xauusd-s01-evidence-01")
PROBE = Path("data/research/xauusd/tick_history_probes/icmarkets-xauusd-standard-ticks-five-year-availability-01.json")
SMOKE = "icmarkets-xauusd-standard-ticks-smoke-20260702-01"
SOURCES = dict(prior.SOURCES,
               smoke_chunk="724b2ebc0b05f7489b3b76bc7c8bdea6c3fd8c6859b0eb4c21b5ef1b49ed6f6d",
               comparison="511eb4921f2a06880d43a17d71e0c38bf989132127cfb8e1b35c31a614918dd9",
               probe="71fb856f4f48f7c0f9b00f26d8b9af5e53dcdaae4c86dc91c9c0e2cc8aff4045",
               smoke="c84c788abfe911a910170471e8ab77f944b10b7b41a9c6cc04e6f65c0447d04e")
FLAGS = dict(prior.FLAGS, diagnostic_only=True, prior_labels_changed=False, collected_ticks=False)
FILES = ("evidence.json", "report.json")


def codes():
    return {**prior.codes(), **groups.codes(), "services/s01_evidence.py": file_hash(Path(__file__)),
            "decision_episodes/s01_evidence.py": file_hash(Path(audit.__file__))}


def _pinned(root, path, digest):
    data, actual, _ = read_metadata(_contained(root, path))
    if actual != digest:
        raise ValueError("changed audit input: " + path.name)
    return data


def inputs(root):
    comparison = _contained(root, root/prior.OUTPUT)
    labels = _contained(root, root/groups.TIES_OUTPUT)
    for folder, source, code in ((comparison, "comparison", prior.codes()), (labels, "groups", groups.codes())):
        m = _pinned(folder, folder/"manifest.json", SOURCES[source])
        if m["code"] != code:
            raise ValueError("4.1 or group source code changed")
    reference = prior.inspect(comparison)
    profile = groups.inspect(labels, inert_ties=True)
    if profile["rules"] != asdict(Rules()) or profile["max_gap_ms"] != audit.MAX_GAP_MS:
        raise ValueError("unexpected execution rules")
    original = read_metadata(_contained(comparison, comparison/"evidence.json"))[0]
    records = groups.rows(_contained(labels, labels/"paths.jsonl"))
    rows = list(audit.representatives(original["events"], original["observations"], records))
    expected = reference["samples"]["all"]["total"]
    before = audit.comparison(rows)["arms"]
    for k, r in before.items():
        if (r["fills"], r["completed"], r["completed_cents"], r["confirmed_wins"]) != (
                expected[k]["fills"], expected[k]["settled"], expected[k]["net_cents"], expected[k]["wins"]):
            raise ValueError("4.1 baseline mismatch")
    protocol = shape_dataset._protocol(root)
    chunks = tick_source.tick_chunks(root, protocol)
    spec = protocol["binding"]["sources"]["ticks"]
    folder = _contained(root, root/spec["root"])
    primary = _pinned(folder, folder/"request.json", spec["request_sha256"])
    smoke = _pinned(folder.parent, folder.parent/SMOKE/"request.json", SOURCES["smoke"])
    probe = _pinned(root, root/PROBE, SOURCES["probe"])
    smoke_chunk = _pinned(folder.parent, folder.parent/SMOKE/"chunks/2026-07-02/manifest.json",
                          SOURCES["smoke_chunk"])
    inventory = audit.capacity(primary, smoke, probe, [(a, b) for _, _, a, b in chunks], smoke_chunk)
    return rows, chunks, inventory


def inspect(folder):
    manifest = read_metadata(_contained(folder, folder/"manifest.json"))[0]
    if (manifest.pop("manifest_sha256") != content_hash(manifest)
            or manifest["study"] != OUTPUT.name or manifest["design"] != audit.DESIGN
            or manifest["sources"] != SOURCES or manifest["flags"] != FLAGS
            or set(manifest["files"]) != set(FILES)):
        raise ValueError("S01 audit manifest mismatch")
    evidence, result = [_pinned(folder, folder/name, manifest["files"][name]) for name in FILES]
    if audit.report(evidence) != result:
        raise ValueError("S01 audit counts do not reconcile")
    return result


def publish(target, evidence, original):
    if target.exists():
        raise FileExistsError("S01 audit exists; use inspect")
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".s01-evidence-", dir=target.parent) as work:
        tmp = Path(work)
        _write_json(tmp/FILES[0], evidence)
        _write_json(tmp/FILES[1], audit.report(evidence))
        manifest = dict(study=OUTPUT.name, sources=SOURCES, design=audit.DESIGN, flags=FLAGS,
                        created_at=datetime.now(UTC).isoformat(), code=original,
                        files={name: file_hash(tmp/name) for name in FILES})
        _write_json(tmp/"manifest.json", {**manifest, "manifest_sha256": content_hash(manifest)})
        result = inspect(tmp)
        if codes() != original:
            raise ValueError("audit code changed during verification")
        tmp.rename(target)
    return result


def run(root):
    target = _contained(root, root/OUTPUT)
    if target.exists():
        raise FileExistsError("S01 audit exists; use inspect")
    original = codes()
    rows, chunks, inventory = inputs(root)
    print("Replaying incomplete development paths against pinned quotes...", flush=True)
    verified = audit.replay(rows, chunks, Rules(), lambda s: print(s, flush=True))
    return publish(target, dict(rows=rows, inventory=inventory, verified=verified), original)


def display(report):
    print(report["decision"], report["verified"])
    overall = report["overall"]["canonical"]
    print("Original 4.1 | simulated completed groups only")
    for key, row in overall["arms"].items():
        print(key, "settled", row["completed"], "/", row["fills"], "known net USD",
              prior.money(row["completed_cents"]), "first unknown", row["unknown_first"],
              "runner unknown", row["unknown_runner"])
    d = overall["arms"]["D"]
    print("D: partial TP1 USD", prior.money(d["booked_in_unresolved_cents"]),
          "mean unresolved group to erase net USD", prior.money(d["missing_group_mean_to_zero_cents"]))
    print("D interruptions", report["d"]["interruptions"], "diagnostic newly settled",
          report["d"]["newly_settled"])
    for k, diff in overall["d_minus"].items():
        print("D minus", k, "USD", prior.money(diff["delta_cents"]), "skipped unknown",
              diff["skipped_unresolved"], "mean to tie USD", prior.money(diff["skipped_mean_to_tie_cents"]))
    print("4.2 diagnostic only | same entries, unanimous quote ordering")
    diagnostic = report["overall"]["diagnostic"]
    for key, row in diagnostic["arms"].items():
        print(key, "settled", row["completed"], "/", row["fills"], "wins", row["confirmed_wins"],
              "known net USD", prior.money(row["completed_cents"]), "unknown", row["unresolved"])
    updated = diagnostic["arms"]["D"]
    print("D: unknown first", updated["unknown_first"], "unknown runner", updated["unknown_runner"],
          "mean missing group to erase net USD", prior.money(updated["missing_group_mean_to_zero_cents"]))
    later = report["periods"]["later"]["d_minus"]["B"]
    print("Later D minus B (original) USD", prior.money(later["delta_cents"]),
          "unknown differences", later["skipped_unresolved"])
    print("Additional authorized chunks:", report["inventory"]["authorized_separate_chunks"])
    print("No label changes, training, broker, reserved outcomes or orders.")
    print(OUTPUT/FILES[1])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["run", "inspect"])
    args = parser.parse_args()
    root = Path.cwd()
    try:
        display(run(root) if args.action == "run" else inspect(_contained(root, root/OUTPUT)))
    except (ValueError, OSError, TypeError, KeyError) as exc:
        parser.exit(1, f"S01 evidence audit failed safely: {exc}\n")


if __name__ == "__main__":
    main()
