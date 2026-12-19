"""P1 3.3a: paired return vs confirmation study on pinned development data."""

import argparse
import json
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from trading_app.decision_episodes import (
    chart_dataset,
    chart_features,
    daily_sweep,
    entry_timing,
    entry_timing_report,
    shape_dataset,
    tick_outcomes,
    tick_source,
    trade_group_labels,
)
from trading_app.decision_episodes.artifacts import _contained, read_metadata
from trading_app.decision_episodes.chart_dataset import _write_json, file_hash
from trading_app.decision_episodes.protocol import content_hash
from trading_app.simulator import trade_groups

OUTPUT = Path("data/research/xauusd/entry_timing/icmarkets-xauusd-block-timing-02")
SOURCES = dict(protocol=shape_dataset.DIGEST, daily=daily_sweep.D1_HASH, audit=daily_sweep.AUDIT_HASH)
DESIGN = dict(version="p1_3_3a_01", A="FIRST_RETURN", B="NEXT_M5_BREAK",
              trigger="BID", split_utc=entry_timing_report.SPLIT, return_bars=6,
              plan=asdict(trade_groups.PLANS["two"]), max_gap_ms=trade_groups.MAX_GAP_MS,
              delay_ms=trade_groups.ENTRY_WAIT_MS, holding_timeout_ms=None,
              basis="RECONSTRUCTED_DEVELOPMENT_NOT_LIVE_ARRIVAL")
FLAGS = dict(test_opened=False, holdout_opened=False, prospective_outcomes_opened=False,
             orders_enabled=False, mt5_connected=False, p2_runtime_accessed=False,
             ml_training_performed=False, model_promoted=False, historical_fills_verified=False)


def codes():
    modules = (entry_timing, entry_timing_report, chart_dataset, chart_features, daily_sweep,
               tick_source, tick_outcomes, shape_dataset, trade_group_labels, trade_groups)
    paths = [Path(__file__), *(Path(m.__file__) for m in modules)]
    return {p.parent.name + "/" + p.name: file_hash(p) for p in paths}


def examples(rows):
    selected = {}
    for row in rows:
        for name in entry_timing_report.categories(row):
            selected.setdefault(name, row["parent"]["id"])
    return selected


def reconcile(parents, rows, scan):
    ids = [p["id"] for p in parents]
    if len(ids) != len(set(ids)) or [p for p in parents if p["tick_covered"]] != [
            r["parent"] for r in rows]:
        raise ValueError("parent IDs or coverage mismatch")
    for stage, records in (("archive", parents), ("tick_dates", [r["parent"] for r in rows])):
        for side in entry_timing.DIRECTIONS:
            c = scan[stage][side]
            count = sum(p["side"] == side for p in records)
            if (c.get("parents", 0) != count
                    or c.get("aligned_PUSH", 0) - c.get("aligned_lost", 0) != count):
                raise ValueError("block funnel does not reconcile")
    for r in rows:
        p = r["parent"]
        a, b = r["A"]["decision_ms"], r["B"]["decision_ms"]
        if a is not None and not p["known_ms"] <= a < min(
                p["session_end_ms"], p["known_ms"]+6*entry_timing.FIVE):
            raise ValueError("return outside validity")
        if b is not None and (a is None or not a < r["retest_end_ms"] <= b < min(
                p["session_end_ms"], r["retest_end_ms"]+entry_timing.FIVE)):
            raise ValueError("break outside validity")
        for key in entry_timing_report.ARMS:
            arm = r[key]
            if arm["decision_ms"] is None:
                if (arm["status"] not in ("SKIP", "UNKNOWN") or
                        arm["net_cents"] != (0 if arm["status"] == "SKIP" else None)):
                    raise ValueError("missing evidence cannot be a pass")
                continue
            result = arm["result"]
            if (result["side"] != p["side"] or result["evidence_end_ms"] != arm["end_ms"]
                    or any(arm[k] != result[k] for k in ("decision_ms", "status", "reason"))
                    or arm["net_cents"] != result["group_net_cents"]):
                raise ValueError("result mismatch")
            if result["legs"]:
                if (len(result["legs"]) != 2 or
                        not trade_groups.ENTRY_WAIT_MS <= result["entry_ms"]-arm["decision_ms"]
                        <= trade_groups.MAX_GAP_MS):
                    raise ValueError("bad simulated entry")
                if arm["status"] == "SETTLED" and arm["net_cents"] != sum(
                        leg["net_cents"] for leg in result["legs"]):
                    raise ValueError("settled cash mismatch")


def inspect(folder):
    """Recompute the paired results without reopening price history."""
    m = read_metadata(_contained(folder, folder/"manifest.json"))[0]
    if (m.pop("manifest_sha256") != content_hash(m) or m["study"] != OUTPUT.name
            or m["sources"] != SOURCES or content_hash(m["design"]) != content_hash(DESIGN)):
        raise ValueError("different research protocol or manifest")
    for name, digest in m["files"].items():
        if Path(name).name != name or file_hash(_contained(folder, folder/name)) != digest:
            raise ValueError("changed timing artifact")
    report = read_metadata(_contained(folder, folder/"report.json"))[0]
    parents = read_metadata(_contained(folder, folder/"blocks.json"))[0]["parents"]
    rows = read_metadata(_contained(folder, folder/"pairs.json"))[0]["pairs"]
    reconcile(parents, rows, report["scan"])
    charts = examples(rows)
    if (report["flags"] != FLAGS or report["examples"] != charts
            or set(m["files"]) != {"blocks.json", "pairs.json", "report.json",
                                   *(name+".png" for name in charts)}
            or report["results"] != entry_timing_report.summarize(rows)):
        raise ValueError("timing evidence mismatch")
    return report


def publish(target, parents, scan, stream, context, original):
    if target.exists():
        raise FileExistsError("timing study exists; use inspect")
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".timing-", dir=target.parent) as work:
        tmp = Path(work)
        rows, charts = [], {}
        for row, q in stream:
            rows.append(row)
            for name in entry_timing_report.categories(row):
                if name not in charts:
                    entry_timing_report.chart(tmp/(name+".png"), row, q)
                    charts[name] = row["parent"]["id"]
        reconcile(parents, rows, scan)
        report = dict(flags=FLAGS, scan=scan, context=context, examples=charts,
                      results=entry_timing_report.summarize(rows))
        _write_json(tmp/"report.json", report)
        _write_json(tmp/"blocks.json", dict(parents=parents))
        _write_json(tmp/"pairs.json", dict(pairs=rows))
        m = dict(study=OUTPUT.name, sources=SOURCES, design=DESIGN, code=original,
                 created_at=datetime.now(UTC).isoformat(),
                 files={p.name: file_hash(p) for p in tmp.iterdir()})
        _write_json(tmp/"manifest.json", {**m, "manifest_sha256": content_hash(m)})
        if codes() != original or content_hash(inspect(tmp)) != content_hash(report):
            raise ValueError("study changed during replay")
        tmp.rename(target)
    return report


def run(root):
    target = _contained(root, root/OUTPUT)
    if target.exists():
        raise FileExistsError("timing study exists; use inspect")
    original = codes()
    protocol = shape_dataset._protocol(root)
    bars = chart_dataset.source_chunks(root, protocol)
    chunks = tick_source.tick_chunks(root, protocol)
    rules = trade_group_labels.rules_from(bars)
    reference, _ = daily_sweep.daily_reference(root)
    cutoff = chart_features.utc(protocol["specification"]["cutoff_exclusive"])
    print("Scanning bound development candles only...", flush=True)
    parents, scan = entry_timing.scan(chart_dataset.iter_bars(bars, cutoff), reference,
                                      [c[2:] for c in chunks])
    if scan["m1_count"] != protocol["binding"]["capacity_counts"]["m1_timestamps"]:
        raise ValueError("source minute count mismatch")
    print(f"{len(parents)} blocks; {sum(p['tick_covered'] for p in parents)} in quote archive",
          flush=True)
    stream = entry_timing.study(parents, chunks, rules, lambda s: print(s, flush=True))
    context = dict(bound_chunks=len(chunks), rules=asdict(rules),
                   bound_quotes=sum(c[1]["quality"]["tick_count"] for c in chunks))
    return publish(target, parents, scan, stream, context, original)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["run", "inspect"])
    action = parser.parse_args().action
    root = Path.cwd()
    try:
        report = run(root) if action == "run" else inspect(_contained(root, root/OUTPUT))
    except (OSError, KeyError, ValueError, ImportError) as exc:
        parser.exit(1, f"timing study failed safely: {exc}\n")
    print("Development only; incomplete evidence is not a loss or a skip.")
    print(json.dumps(report["results"]["all"], indent=2))
    for period, summary in report["results"]["periods"].items():
        print(period, "blocks", summary["parents"], "known touched pairs", summary["touched_known"])
    print("No training, orders, or approval. See", OUTPUT/"report.json")


if __name__ == "__main__":
    main()
