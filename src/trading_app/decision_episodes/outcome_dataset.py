"""Source-bound monthly M1 labels; no feature writes, MT5 or model imports."""

import gzip
import json
import shutil
from collections import Counter, deque
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from trading_app.decision_episodes.artifacts import _contained, load_protocol, read_metadata
from trading_app.decision_episodes.chart_dataset import _identity, _write_json, file_hash, iter_bars, source_chunks
from trading_app.decision_episodes.chart_features import MINUTE, utc
from trading_app.decision_episodes.outcomes import HORIZONS, RULES, VERSION, label_checkpoint
from trading_app.decision_episodes.protocol import content_hash, validate_id

OUTPUT = Path("data/normalized/mt5/xauusd/decision_episode_outcomes")
SOURCE = "p1_decision_episode_m1_outcomes"
STATUS = "M1_OUTCOME_COMPONENT_COMPLETE_EPISODE_DATASET_INCOMPLETE"
TABLES = ("price_paths", "paths", "geometry", "wait", "supervision")
FLAGS = {"targets_generated": True, "source_m1_prices_opened": True,
         "tick_payloads_opened": False, "test_opened": False, "holdout_opened": False,
         "prospective_outcomes_opened": False, "ml_training_performed": False,
         "orders_enabled": False, "mt5_connected": False, "p2_runtime_accessed": False,
         "model_ready": False, "account_currency_pnl_calculated": False,
         "proxy_cost_adjusted_movements_calculated": True}
REMAINING = ["TICK_VERIFIED_OUTCOMES", "TICK_RESOLUTION_OF_AMBIGUOUS_WAIT_AND_BARRIERS",
             "CALENDAR_AND_HISTORICAL_RULES", "WHOLE_EPISODE_FOLD_ADMISSION",
             "FEATURE_SETUP_LABEL_ASSEMBLY", "COMPLETE_DATASET_QUALITY"]


def iter_checkpoints(bars, counts):
    """Bound memory to 21 past + 255 future bars, retaining waited/cross-month paths."""
    source = iter(bars)
    ahead = deque()
    past = deque(maxlen=21)

    def replenish():
        while len(ahead) < 256:
            try:
                ahead.append(next(source))
            except StopIteration:
                break

    replenish()
    while ahead:
        bar = ahead.popleft()
        past.append(bar)
        counts["m1_bars"] += 1
        # Reconcile the older, stricter capacity check independently of broad
        # chart eligibility. No outcome quality is allowed to select inputs.
        if len(past) == 21 and bar.start-past[0].start == 20*MINUTE and bar.start.minute % 5 == 0:
            counts["capacity_checkpoints"] += 1
            if bar.start.minute == 0:
                counts["capacity_hourly"] += 1
        if len(past) >= 5 and bar.end.minute % 5 == 0 and bar.start-past[-5].start == 4*MINUTE:
            counts["eligible_checkpoints"] += 1
            yield list(past), list(ahead)
        replenish()


def build_outcome_dataset(*, workspace: Path, protocol_path: Path, dataset_id: str,
                          max_checkpoints: int | None = None, progress=None):
    workspace = workspace.resolve()
    validate_id(dataset_id)
    if max_checkpoints is not None and (type(max_checkpoints) is not int or max_checkpoints <= 0):
        raise ValueError("max_checkpoints must be a positive integer")
    protocol = load_protocol(_contained(workspace / "data/research_protocols/xauusd/decision_episode_build",
                                        workspace / protocol_path))
    root = _contained(workspace / "data/normalized", workspace / OUTPUT)
    target = root / dataset_id
    if target.exists():
        raise FileExistsError("dataset ID exists; inspect it instead of rebuilding")
    if shutil.disk_usage(workspace).free < 2*1024**3:
        raise OSError("less than 2 GiB free; no build started")
    chunks = source_chunks(workspace, protocol)
    units = chunks[0][1]["symbol_specification"]
    counts, censors, events = Counter(), Counter(), Counter()
    examples, records = [], []
    root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-outcomes-", dir=root) as directory:
        tmp = Path(directory)
        handles, shard_rows = {}, Counter()
        month = None

        def close_month():
            for table, handle in handles.items():
                handle.close()
                path = tmp / f"{month}.{table}.jsonl.gz"
                records.append({"path": path.name, "table": table, "rows": shard_rows[table],
                                "bytes": path.stat().st_size, "sha256": file_hash(path)})
            handles.clear()
            shard_rows.clear()
            if progress and month:
                progress(f"wrote month={month} labeled_checkpoints={counts['labeled_checkpoints']}")
            if shutil.disk_usage(workspace).free < 512*1024**2:
                raise OSError("less than 512 MiB free; incomplete output not published")

        def write(table, row):
            if table not in handles:
                handles[table] = gzip.GzipFile(str(tmp / f"{month}.{table}.jsonl.gz"), "wb", compresslevel=1, mtime=0)
            handles[table].write((json.dumps(row, separators=(",", ":"), allow_nan=False)+"\n").encode())
            shard_rows[table] += 1
            counts[f"rows:{table}"] += 1

        try:
            bars = iter_bars(chunks, utc(protocol["specification"]["cutoff_exclusive"]), progress)
            for past, future in iter_checkpoints(bars, counts):
                # A smoke build still drains/verifies the entire bound source;
                # only label calculation is limited, never mislabeled full.
                if max_checkpoints is not None and counts["labeled_checkpoints"] >= max_checkpoints:
                    continue
                result = label_checkpoint(past, future, point=float(units["point"]), tick_size=float(units["tick_size"]))
                checkpoint = result["checkpoint_utc"]
                if checkpoint[:7] != month:
                    close_month()
                    month = checkpoint[:7]
                common = {"checkpoint_id": _identity(checkpoint), "checkpoint_utc": checkpoint,
                          "label_version": VERSION, "role": "DEVELOPMENT_LABEL_ONLY"}
                write("price_paths", {**common, "outcomes": result["price_only"]})
                for row in result["price_only"]:
                    censors[f"price:{row['horizon_minutes']}:{row['censor_reason'] or 'COMPLETE'}"] += 1
                for side, labels in result["sides"].items():
                    base = {**common, "side": side, "fidelity": "M1_PROXY", "entry_time": labels["entry_time"]}
                    for table in ("paths", "geometry", "wait"):
                        write(table, {**base, "outcomes": labels[table]})
                    sup = labels["supervision"]
                    if sup["status"] != "NOT_HOURLY_SEED":
                        write("supervision", {**base, "episode_id": content_hash([common["checkpoint_id"], side, "CANONICAL_STOP"]), "outcomes": sup})
                        counts["supervision_snapshots"] += len(sup["rows"])
                    for row in labels["paths"]:
                        censors[f"proxy:{side}:{row['horizon_minutes']}:{row['censor_reason'] or 'COMPLETE'}"] += 1
                    for row in labels["geometry"]["rows"]:
                        for z in row.get("zones", []):
                            event = z.get("first_event")
                            events[f"{side}:{event['event'] if event else z.get('censor_reason') or 'NEITHER_WITHIN_WINDOW'}"] += 1
                    for row in labels["wait"]["rows"]:
                        events[f"wait:{side}:{row['probe_id']}:{row['fill_or_expiry']}"] += 1
                counts["labeled_checkpoints"] += 1
                # First chronological examples, never selected for good outcomes.
                if len(examples) < 2 and result["frozen_context"] is not None:
                    examples.append({**common, "price_5m": result["price_only"][1],
                                     "long_5m": result["sides"]["LONG"]["paths"][1],
                                     "short_5m": result["sides"]["SHORT"]["paths"][1]})
            close_month()
        finally:
            for handle in handles.values():
                handle.close()
        capacity = protocol["binding"]["capacity_counts"]
        if (counts["m1_bars"], counts["capacity_checkpoints"], counts["capacity_hourly"]) != (
            capacity["m1_timestamps"], capacity["m5_checkpoints"], capacity["hourly_seeds"]):
            raise ValueError("source/capacity counts do not reconcile")
        report = {"source": SOURCE, "status": STATUS, "dataset_id": dataset_id,
                  "counts": dict(counts), "censor_counts": dict(censors), "event_counts": dict(events),
                  "first_chronological_examples": examples, "invariant_failures": [],
                  "coverage": "FULL_BOUND_M1_SOURCE" if max_checkpoints is None else "LIMITED_SMOKE_NOT_FULL_DATASET",
                  "max_checkpoints": max_checkpoints, "remaining": REMAINING,
                  "conclusion": "HISTORICAL_M1_LABELS_NOT_PREDICTIVE_OR_PROFITABILITY_EVIDENCE", **FLAGS}
        _write_json(tmp / "quality_report.json", report)
        path = tmp / "quality_report.json"
        records.append({"path": path.name, "bytes": path.stat().st_size, "sha256": file_hash(path)})
        manifest = {"source": SOURCE, "status": STATUS, "dataset_id": dataset_id,
                    "created_at": datetime.now(UTC).isoformat(), "label_version": VERSION,
                    "protocol_id": protocol["protocol_id"], "protocol_sha256": protocol["protocol_sha256"],
                    "source_m1_binding": protocol["binding"]["sources"]["m1"],
                    "source_units": {k: float(units[k]) for k in ("point", "tick_size")},
                    "rules": RULES, "rules_sha256": content_hash(RULES),
                    "code_sha256": {p.name: file_hash(p) for p in (Path(__file__), Path(__file__).with_name("outcomes.py"), Path(__file__).with_name("chart_dataset.py"))},
                    "files": records, "coverage": report["coverage"], **FLAGS}
        _write_json(tmp / "manifest.json", manifest)
        tmp.rename(target)
    return target


def inspect_outcome_dataset(path: Path, *, verify_shards=False):
    root = path.parent if path.name == "manifest.json" else path
    m = read_metadata(_contained(root, root / "manifest.json"))[0]
    if (m.get("source"), m.get("status"), m.get("label_version")) != (SOURCE, STATUS, VERSION):
        raise ValueError("unsupported outcome component")
    if m.get("rules") != RULES or m.get("rules_sha256") != content_hash(RULES):
        raise ValueError("outcome rules changed")
    if any(m.get(k) is not v for k, v in FLAGS.items()):
        raise ValueError("unsafe outcome flags")
    names = [x["path"] for x in m["files"]]
    if len(names) != len(set(names)) or "quality_report.json" not in names:
        raise ValueError("invalid outcome inventory")
    report, counts = None, Counter()
    for record in m["files"]:
        name = record["path"]
        if Path(name).name != name or (name != "quality_report.json" and not any(name.endswith(f".{t}.jsonl.gz") for t in TABLES)):
            raise ValueError("unsafe outcome path")
        file = _contained(root, root / name)
        if file.stat().st_size != record["bytes"]:
            raise ValueError("outcome size mismatch")
        if (verify_shards or name == "quality_report.json") and file_hash(file) != record["sha256"]:
            raise ValueError("outcome hash mismatch")
        if name == "quality_report.json":
            report = read_metadata(file)[0]
        else:
            table = record.get("table")
            if table not in TABLES or not name.endswith(f".{table}.jsonl.gz"):
                raise ValueError("outcome table mismatch")
            counts[f"rows:{table}"] += record["rows"]
    if report is None or report.get("dataset_id") != m["dataset_id"] or report.get("status") != STATUS or report.get("coverage") != m.get("coverage"):
        raise ValueError("outcome report mismatch")
    if any(report.get(k) is not v for k, v in FLAGS.items()) or report["invariant_failures"]:
        raise ValueError("unsafe outcome report")
    if any(report["counts"].get(k, 0) != v for k, v in counts.items()):
        raise ValueError("outcome counts mismatch")
    n = report["counts"]["labeled_checkpoints"]
    if counts["rows:price_paths"] != n or any(counts[f"rows:{t}"] != 2*n for t in ("paths", "geometry", "wait")):
        raise ValueError("side/checkpoint counts mismatch")
    return {"manifest": m, "report": report, "shard_hashes_verified": verify_shards}
