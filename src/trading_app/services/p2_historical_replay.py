"""Offline managed historical scenarios; no native terminal or network calls."""

import argparse
from collections import Counter
from dataclasses import asdict, replace
from datetime import timedelta
from decimal import Decimal
import json
from pathlib import Path
import re

from trading_app.p2.config import local_path
from trading_app.p2.shadow.historical_replay import VERSION, Scenario, reconstruct
from trading_app.p2.shadow.history import load_window
from trading_app.p2.shadow.inputs import fingerprint, number, timestamp
from trading_app.p2.signals.lifecycle import build_lifecycle, verify_saved_lifecycle
from trading_app.p2.signals.parser import PROFILES
from trading_app.p2.storage.journal import Journal, WriterLock, atomic_json, utcnow
from trading_app.services.p2_history import choose, directory_for, run as inspect_history


def scenarios(mode, reference, latency, slippage, cost):
    result = []
    if mode in {"archive","both"}:
        result.append(Scenario("ARCHIVE_DIAGNOSTIC","0",latency,slippage,cost))
    if mode in {"reference","both"}:
        if not reference or not reference["time_and_midpoint_reference_match"]:
            raise ValueError("P2_HISTORICAL_REFERENCE_REQUIRED")
        deltas = reference["live_minus_history_deltas"]
        if len(deltas) != 1 or deltas[0]["count"] != reference["reference_quotes_in_window"]:
            raise ValueError("P2_HISTORICAL_REFERENCE_NOT_UNIFORM")
        bid, ask = Decimal(deltas[0]["bid"]), Decimal(deltas[0]["ask"])
        if bid != -ask or ask < 0:
            raise ValueError("P2_HISTORICAL_REFERENCE_NOT_SYMMETRIC")
        result.append(Scenario("REFERENCE_SPREAD_EXTRAPOLATION",str(ask),latency,slippage,cost))
    if not result:
        raise ValueError("P2_HISTORICAL_SCENARIO_INVALID")
    return result


def calculate(journal, lifecycle, directory, manifest, policy, window_cache=None):
    rows,_ = choose(journal,lifecycle,manifest["signals"],manifest.get("skip_signals",0),manifest.get('publication_date_utc'))
    cache = {} if window_cache is None else window_cache
    records = {}
    for index,row in enumerate(rows):
        cutoff = timestamp(row["observation"]["published_at"])
        # Reuse identical quotes within a pass; saved verification rereads disk.
        if index not in cache:
            cache[index] = load_window(directory,index,cutoff-timedelta(seconds=manifest["before_seconds"]),
                                       cutoff+timedelta(seconds=manifest["after_seconds"]))
        quotes,coverage = cache[index]
        if any(k in coverage["issues"] for k in ("REGRESSING_TIME","INVALID_QUOTE")):
            outcome = {"status":"UNCERTAIN","reason":"SOURCE_QUOTE_QUALITY","legs":[],"audit":[],
                       "equal_weight_gross_price_units":None,"equal_weight_net_price_units":None}
        else:
            outcome = reconstruct(row,lifecycle["events"],journal,quotes,policy)
        records[row["key"]] = {"coverage":coverage, **outcome}
    return {"scenario":asdict(policy),"records":records}


def summary(result):
    reports = []
    for item in result["scenarios"]:
        records = list(item["records"].values())
        closed = [r for r in records if r["status"]=="CLOSED"]
        bounded = [r for r in records if r["status"]=="CLOSED_WITH_ALTERNATIVES"]
        gross_ranges = [[r["equal_weight_gross_price_units"]]*2 for r in closed]+[r["gross_price_units_range"] for r in bounded]
        gross_total = [sum(Decimal(r[i]) for r in gross_ranges) for i in (0,1)] if gross_ranges else None
        net_ranges = [[r["equal_weight_net_price_units"]]*2 for r in closed]+[r["net_price_units_range"] for r in bounded] if item["scenario"]["round_trip_cost_price_units"] is not None else []
        net_total = [sum(Decimal(r[i]) for r in net_ranges) for i in (0,1)] if net_ranges else None
        reports.append({"scenario":item["scenario"], "signals":len(records),
                        "states":dict(Counter(r["status"] for r in records)),
                        "reasons":dict(Counter(r["reason"] for r in records)),
                        "entry_diagnostics":{key:sum(bool(r.get("entry_diagnostics",{}).get(key)) for r in records)
                            for key in ("entry_zone_quote_observed","slippage_rejected_candidate")},
                        "allocation_exits":dict(Counter(l["reason"] for r in records for l in r["legs"] if "exit" in l)),
                        "audit_reasons":dict(Counter(a["reason"] for r in records for a in r["audit"])),
                        "completed_conditional_paths":len(closed),
                        "completed_with_bounded_alternatives":len(bounded),
                        "sum_completed_gross_price_units_range":[str(v) for v in gross_total] if gross_total else None,
                        "sum_completed_net_price_units_range":[str(v) for v in net_total] if net_total else None,
                        "sum_equal_weight_gross_price_units":str(gross_total[0]) if gross_total and gross_total[0]==gross_total[1] else None,
                        "sum_equal_weight_net_price_units":str(net_total[0]) if net_total and net_total[0]==net_total[1] else None})
    return {"status":"P2_HISTORICAL_REPLAY_OK","version":VERSION,"run_id":result["run_id"],
            "scenarios":reports,"net_pnl_usd":None,"win_rate":None,"orders_enabled":False,
            "ml_training_performed":False,"reference_is_historical_cost_calibration":False,
            "interpretation":"CONDITIONAL_SOURCE_TIME_PATHS_NOT_EXECUTABLE_PROVIDER_PERFORMANCE"}


def entry_variants(entry_policy, deviations=None):
    if entry_policy in {'market-on-availability','compare-market'}:
        if not deviations:
            raise ValueError('P2_ENTRY_DEVIATION_REQUIRED')
        if len(deviations)>24:
            raise ValueError('P2_SENSITIVITY_GRID_LIMIT')
        limits=list(dict.fromkeys(str(number(d).normalize()) for d in deviations))
        variants=[('market-on-availability',d) for d in limits]
        return ([('strict-zone',None),('touch-market',None)] if entry_policy=='compare-market' else [])+variants
    if deviations is not None:
        raise ValueError('P2_ENTRY_DEVIATION_NOT_APPLICABLE')
    return [('strict-zone',None),('touch-market',None)] if entry_policy=='both' else [(entry_policy,None)]


def run(root, provider, run_id, spread_scenario, latency_seconds, slippage_price_units, round_trip_cost_price_units=None, *, grid=None, entry_policy="strict-zone", max_entry_deviations=None):
    # Validate explicit numeric choices before any maintenance or file mutation.
    Scenario("ARCHIVE_DIAGNOSTIC","0",latency_seconds,slippage_price_units,round_trip_cost_price_units)
    choices = [(latency_seconds,slippage_price_units,round_trip_cost_price_units)] if grid is None else grid
    entry_modes = entry_variants(entry_policy,max_entry_deviations)
    for mode,limit in entry_modes:
        Scenario("ARCHIVE_DIAGNOSTIC","0",latency_seconds,slippage_price_units,entry_policy=mode,max_entry_deviation_price_units=limit)
    if not choices or len(choices)*(2 if spread_scenario=="both" else 1)*len(entry_modes)>24:
        raise ValueError("P2_SENSITIVITY_GRID_LIMIT")
    for latency,slippage,cost in choices:
        Scenario("ARCHIVE_DIAGNOSTIC","0",latency,slippage,cost)
    inspection = inspect_history(root,provider,command="inspect",run_id=run_id)
    with WriterLock(local_path(root,".secrets/p2/quotes.lock")), WriterLock(local_path(root,".secrets/p2/process.lock")):
        directory = directory_for(root,inspection["run_id"])
        manifest_wrapper = json.loads((directory/"manifest.json").read_text())
        manifest = manifest_wrapper["manifest"]
        if fingerprint(manifest)!=manifest_wrapper["digest"]:
            raise ValueError("P2_HISTORY_HASH_MISMATCH")
        path = local_path(root,"data/p2/raw/journal.jsonl")
        journal = Journal(path,{},maintenance=True)
        if journal.source_fingerprint()!=manifest["source_fingerprint"]:
            raise ValueError("P2_HISTORY_SOURCE_CHANGED")
        lifecycle = build_lifecycle(journal,provider)
        reference = inspection["reference_validation"]
        policies = [replace(p,entry_policy=mode,max_entry_deviation_price_units=limit) for latency,slippage,cost in choices
                    for p in scenarios(spread_scenario,reference,latency,slippage,cost) for mode,limit in entry_modes]
        cache = {}
        result = {"version":VERSION,"run_id":directory.name,"source_fingerprint":journal.source_fingerprint(),
                  "manifest_digest":manifest_wrapper["digest"],"reference_validation":reference,
                  "scenarios":[calculate(journal,lifecycle,directory,manifest,p,cache) for p in policies],
                  "execution_eligible":False}
        if grid is not None:
            _,universe = choose(journal,lifecycle,manifest["signals"],manifest.get("skip_signals",0),manifest.get('publication_date_utc'))
            result["sensitivity"] = {"version":"p2-sensitivity-1.0.0", "signals_available":universe,
                "skip_signals":manifest.get("skip_signals",0), "signals_requested":manifest["signals"],
                "selection":"PUBLICATION_RECENCY_SAME_SIGNALS_ALL_SCENARIOS",
                "assumptions_are_measured":False, "best_scenario_selected":False}
        old = journal.lifecycle or {}
        extras = {k:old[k] for k in ("shadow_replay","market_context","history_review") if k in old}
        written = journal.save_lifecycle(lifecycle | extras | {"historical_replay":result})
        saved = Journal(path,{},maintenance=True)
        verify_saved_lifecycle(saved)
        cache.clear()  # Release long-window quotes before independent disk verification.
        verification_cache = {}
        if saved.lifecycle["historical_replay"]!=result or [calculate(saved,lifecycle,directory,manifest,p,verification_cache) for p in policies]!=result["scenarios"]:
            raise ValueError("P2_HISTORICAL_SAVED_VERIFICATION_FAILED")
        report = summary(result) | {"snapshot_written":written,"saved_replay_verified":True,"generated_at":utcnow().isoformat()}
        if grid is not None:
            report.update(status="P2_SENSITIVITY_OK", sensitivity=result["sensitivity"])
        output = local_path(root,"data/p2/reports/"+("sensitivity_summary.json" if grid is not None else "historical_replay_summary.json"))
        atomic_json(output,report)
        if json.loads(output.read_text())!=report:
            raise ValueError("P2_HISTORICAL_SAVED_VERIFICATION_FAILED")
        return report


def main(argv=None):
    parser = argparse.ArgumentParser(description="Offline P2 historical equal-allocation scenarios")
    parser.add_argument("--provider",required=True,choices=sorted(PROFILES))
    parser.add_argument("--run-id",default="latest")
    parser.add_argument("--spread-scenario",required=True,choices=("archive","reference","both"))
    parser.add_argument("--latency-seconds",required=True)
    parser.add_argument("--slippage-price-units",required=True)
    parser.add_argument("--round-trip-cost-price-units",help="Optional declared fee per unit; omitted means net unknown")
    parser.add_argument("--entry-policy",choices=("strict-zone","touch-market","both","market-on-availability","compare-market"),default="strict-zone")
    parser.add_argument('--max-entry-deviation-price-units',dest='max_entry_deviations',action='append',
                        help='Required for market entry; repeat for a bounded comparison, no live default')
    args = parser.parse_args(argv)
    try:
        print("P2_HISTORICAL_REPLAY_STARTING: offline conditional reconstruction; no orders.",flush=True)
        print(json.dumps(run(Path.cwd().resolve(),**vars(args)),indent=2))
        return 0
    except Exception as error:
        code = str(error).partition(":")[0]
        if not re.fullmatch(r"P2_[A-Z0-9_]{1,70}",code):
            code="P2_HISTORICAL_LOCAL_FAILURE"
        print(f"{code}: see docs/p2_historical_replay.md; private details suppressed")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
