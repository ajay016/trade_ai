"""Immutable, source-bound chart-component build (not a model-ready dataset)."""

import gzip
import hashlib
import json
import shutil
from collections import Counter, deque
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from trading_app.decision_episodes.artifacts import (
    _contained, _dataset_root, _reject_constant, _unique_pairs, load_protocol, read_metadata,
)
from trading_app.decision_episodes.chart_features import (
    Bar, GraphFeatureStream, MINUTE, VERSION, utc,
)
from trading_app.decision_episodes.protocol import content_hash, validate_id

SOURCE = "p1_decision_episode_chart_component"
STATUS = "CHART_COMPONENT_COMPLETE_EPISODE_DATASET_INCOMPLETE"
OUTPUT = Path("data/features/xauusd/decision_episode_chart")
REMAINING = [
    "REPEATED_ZONES_AND_SEPARATED_TOUCH_COUNTS", "CHANNEL_SEPARATED_TOUCH_COUNTS",
    "SIX_SETUP_STATE_MACHINES", "CALENDAR_BOUND_REFERENCE_LEVELS_AND_H4_D1",
    "VERIFIED_PAST_TICK_ACTIVITY", "TWO_SIDED_PATH_GEOMETRY_WAIT_LABELS",
    "STOP_BOUNDED_SUPERVISION", "WHOLE_EPISODE_FOLD_ADMISSION", "COMPLETE_EPISODE_QUALITY_REPORT",
]
FLAGS = {
    "source_m1_prices_opened": True, "historical_reconstructed_bar_knowledge": True,
    "recorded_live_arrival_parity_proven": False, "tick_payloads_opened": False,
    "targets_generated": False, "test_opened": False, "holdout_opened": False,
    "prospective_outcomes_opened": False, "ml_training_performed": False,
    "pnl_calculated": False, "mt5_connected": False, "orders_enabled": False,
    "p2_runtime_accessed": False, "model_ready": False,
}


def file_hash(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def source_chunks(workspace: Path, protocol: dict) -> list[tuple[Path, dict]]:
    """Only follow the allowlisted M1 source; never discover other datasets."""
    source = protocol["binding"]["sources"]["m1"]
    root = _dataset_root(workspace, source["root"], "data/raw/mt5/xauusd/bar_history")
    request, digest, _ = read_metadata(_contained(root, root / "request.json"))
    if digest != source["request_sha256"]:
        raise ValueError("M1 request changed")
    expected = {"source": "mt5_bar_history", "broker_name": "ICMarkets", "account_type": "demo",
                "broker_symbol": "XAUUSD", "timeframe": "M1", "history_time_offset_mode": "ICMARKETS_US_DST"}
    if any(request.get(k) != v for k, v in expected.items()) or request.get("broker_pricing_type") != "STANDARD":
        raise ValueError("M1 source identity mismatch")
    declared_paths = [x["path"] for x in source["manifests"]]
    actual_paths = sorted(p.relative_to(root).as_posix() for p in (root / "chunks").glob("*/manifest.json"))
    if actual_paths != declared_paths:
        raise ValueError("M1 chunk inventory changed")
    chunks = []
    units = None
    for item in source["manifests"]:
        path = _contained(root, root / item["path"])
        manifest, digest, _ = read_metadata(path)
        if digest != item["sha256"]:
            raise ValueError("M1 manifest changed")
        if any(manifest.get(k) != v for k, v in expected.items()):
            raise ValueError("M1 manifest identity mismatch")
        if manifest["dataset_id"] != request["dataset_id"] or manifest["chunk_id"] != path.parent.name:
            raise ValueError("M1 dataset/chunk identity mismatch")
        quality = manifest["quality"]
        if quality.get("quality_state") != "OK" or any(quality.get(k) != 0 for k in (
            "duplicate_start_count", "out_of_order_count", "outside_requested_range_count"
        )):
            raise ValueError("M1 manifest failed source quality")
        spec = manifest["symbol_specification"]
        this_units = (float(spec["point"]), float(spec["tick_size"]))
        if not all(0 < x < float("inf") for x in this_units) or (units is not None and units != this_units):
            raise ValueError("invalid or changing source price units")
        units = this_units
        if manifest["files"]["bars"] != "bars_m1.jsonl":
            raise ValueError("unexpected M1 payload path")
        payload = _contained(path.parent, path.parent / "bars_m1.jsonl")
        # Hash before parsing, then hash the actual bytes again during parsing.
        # Atomic output is not published if either observation differs.
        if file_hash(payload) != manifest["files"]["bars_sha256"]:
            raise ValueError(f"M1 payload hash mismatch: {path.parent.name}")
        chunks.append((payload, manifest))
    return chunks


def iter_bars(chunks: list[tuple[Path, dict]], cutoff: datetime, progress=None):
    """Validate each immutable bar and its chronology before exposing prices."""
    previous = None
    for payload, manifest in chunks:
        digest = hashlib.sha256()
        count = 0
        first, last = None, None
        start, end = utc(manifest["requested_start"]), utc(manifest["requested_end"])
        if end > cutoff or start >= end:
            raise ValueError("source chunk crosses exclusive development cutoff")
        point = float(manifest["symbol_specification"]["point"])
        with payload.open("rb") as handle:
            for raw in handle:
                digest.update(raw)
                row = json.loads(raw, parse_constant=_reject_constant, object_pairs_hook=_unique_pairs)
                if not isinstance(row, dict):
                    raise ValueError("M1 record is not an object")
                for key in ("source", "dataset_id", "chunk_id", "broker_name", "account_type",
                            "canonical_symbol", "broker_symbol", "timeframe"):
                    if row.get(key) != manifest.get(key):
                        raise ValueError(f"M1 row identity mismatch: {key}")
                if row.get("record_type") != "bar":
                    raise ValueError("unexpected M1 record type")
                timestamp = utc(row["start_time"])
                if not start <= timestamp < end or timestamp + MINUTE > cutoff:
                    raise ValueError("M1 record outside development range")
                if previous is not None and timestamp <= previous:
                    raise ValueError("duplicate or unordered M1 records")
                if utc(row["retrieved_at"]) < timestamp + MINUTE:
                    raise ValueError("retrieval precedes completed candle")
                # Preserve historical retrieval provenance in the bound raw
                # source. Candle completion is reconstructed market knowledge,
                # NOT a claim that this software received it live at that time.
                if type(row["spread_points"]) is not int:
                    raise ValueError("spread_points must be an integer")
                bar = Bar(timestamp, timestamp + MINUTE,
                          *(float(row[key]) for key in ("open", "high", "low", "close")),
                          row["spread_points"] * point, row["tick_volume"])
                previous = timestamp
                first = timestamp if first is None else first
                last = timestamp
                count += 1
                yield bar
        if digest.hexdigest() != manifest["files"]["bars_sha256"]:
            raise ValueError("M1 payload changed while being read")
        quality = manifest["quality"]
        if count != quality["bar_count"] or first != utc(quality["first_bar_time"]) or last != utc(quality["last_bar_time"]):
            raise ValueError("M1 source counts/bounds do not reconcile")
        if progress:
            progress(f"processed chunk={manifest['chunk_id']} bars={count}")


def _write_json(path: Path, value: dict) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")


def _identity(checkpoint: str) -> str:
    return content_hash(["ICMarkets_STANDARD", "XAUUSD", checkpoint])


def build_chart_dataset(*, workspace: Path, protocol_path: Path, dataset_id: str,
                        progress=None) -> Path:
    """Build feature-only monthly shards; refuse overwrite and partial publication."""
    workspace = workspace.resolve()
    validate_id(dataset_id)
    protocol_root = _contained(workspace / "data/research_protocols/xauusd/decision_episode_build",
                               workspace / protocol_path)
    protocol = load_protocol(protocol_root)
    output_root = _contained(workspace / "data/features", workspace / OUTPUT)
    target = output_root / dataset_id
    if target.exists():
        raise FileExistsError("dataset ID exists; use inspect, do not rerun build with that ID")
    if shutil.disk_usage(workspace).free < 1024 ** 3:
        raise OSError("less than 1 GiB free; free space before building")
    chunks = source_chunks(workspace, protocol)
    tick_size = float(chunks[0][1]["symbol_specification"]["tick_size"])
    stream = GraphFeatureStream(tick_size)
    cutoff = utc(protocol["specification"]["cutoff_exclusive"])
    counts, missing, structures = Counter(), Counter(), Counter()
    recent_starts = deque(maxlen=21)
    records = []
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-chart-", dir=output_root) as name:
        temporary = Path(name)
        handle = None
        month = None
        month_rows = 0

        def close_shard():
            nonlocal handle
            if handle is None:
                return
            handle.close()
            handle = None
            path = temporary / f"{month}.features.jsonl.gz"
            records.append({"path": path.name, "rows": month_rows, "bytes": path.stat().st_size,
                            "sha256": file_hash(path)})
            if progress:
                progress(f"wrote month={month} checkpoints={month_rows}")
            if shutil.disk_usage(workspace).free < 256 * 1024 ** 2:
                raise OSError("free disk fell below 256 MiB; incomplete build not published")

        try:
            for bar in iter_bars(chunks, cutoff, progress):
                counts["m1_bars"] += 1
                recent_starts.append(bar.start)
                # The older capacity audit required 20 prior minutes PLUS the
                # entry minute. The locked builder deliberately uses broader
                # past-five-only checkpoints. Reconcile the old count separately;
                # do not silently filter features by future entry availability.
                if len(recent_starts) == 21 and recent_starts[-1] - recent_starts[0] == 20 * MINUTE and bar.start.minute % 5 == 0:
                    counts["capacity_eligible_checkpoints"] += 1
                    if bar.start.minute == 0:
                        counts["capacity_hourly_seeds"] += 1
                frames = stream.push(bar)
                if frames is None:
                    continue
                checkpoint = bar.end.isoformat()
                new_month = checkpoint[:7]
                if new_month != month:
                    close_shard()
                    month, month_rows = new_month, 0
                    # Empty filename and mtime=0 prevent nondeterministic gzip headers.
                    handle = gzip.GzipFile(filename=str(temporary / f"{month}.features.jsonl.gz"),
                                           mode="wb", compresslevel=1, mtime=0)
                for frame, snapshot in frames.items():
                    end = snapshot["input_end"]
                    if end is not None and utc(end) > bar.end:
                        raise ValueError("feature available after checkpoint")
                    if snapshot["missing_reason"]:
                        missing[f"{frame}:{snapshot['missing_reason']}"] += 1
                    else:
                        for reason in set(snapshot["missing_fields"].values()):
                            missing[f"{frame}:{reason}"] += 1
                        for k in (2, 5):
                            structures[f"{frame}:k{k}:{snapshot['values'][f'k{k}_structure']}"] += 1
                row = {"checkpoint_id": _identity(checkpoint), "checkpoint_utc": checkpoint,
                       "available_at": checkpoint, "feature_version": VERSION, "values": frames,
                       "quality": "PARTIAL_CHART_COMPONENT", "missing_reasons": REMAINING,
                       "time_basis": "HISTORICAL_RECONSTRUCTED_BAR_CLOSE_NOT_LOCAL_ARRIVAL"}
                handle.write((json.dumps(row, separators=(",", ":"), allow_nan=False) + "\n").encode())
                counts["checkpoints"] += 1
                counts[f"month:{month}"] += 1
                if bar.end.minute == 0:
                    counts["hourly_checkpoints"] += 1
                month_rows += 1
            close_shard()
        finally:
            if handle is not None:
                handle.close()
        capacity = protocol["binding"]["capacity_counts"]
        if counts["m1_bars"] != capacity["m1_timestamps"] or counts["capacity_eligible_checkpoints"] != capacity["m5_checkpoints"] or counts["capacity_hourly_seeds"] != capacity["hourly_seeds"]:
            raise ValueError(f"capacity/output count mismatch: {dict(counts)}")
        report = {"source": SOURCE, "status": STATUS, "dataset_id": dataset_id,
                  "counts": dict(counts), "missing_snapshot_counts": dict(missing),
                  "structure_snapshot_counts": dict(structures),
                  "gap_resets": {k: v.gap_resets for k, v in stream.states.items()},
                  "capacity_reconciliation": {"original_counts_verified": True,
                      "additional_broad_checkpoints": counts["checkpoints"] - counts["capacity_eligible_checkpoints"],
                      "reason": "LOCKED_SPEC_PAST_FIVE_ONLY_VS_CAPACITY_PRIOR20_PLUS_ENTRY_MINUTE"},
                  "remaining_components": REMAINING, "invariant_failures": [],
                  "conclusion": "CHART_MEASUREMENTS_BUILT_NOT_PREDICTIVE_OR_PROFITABILITY_EVIDENCE",
                  **FLAGS}
        _write_json(temporary / "quality_report.json", report)
        # These are interval definitions, not label-aware row membership. That
        # admission check cannot be performed until complete episodes exist.
        _write_json(temporary / "folds.json", {"folds": protocol["folds"],
                    "row_admission_performed": False, "reason": "LABELS_NOT_BUILT"})
        for filename in ("quality_report.json", "folds.json"):
            path = temporary / filename
            records.append({"path": filename, "bytes": path.stat().st_size, "sha256": file_hash(path)})
        code_files = (Path(__file__), Path(__file__).with_name("chart_features.py"))
        manifest = {"schema_version": 1, "source": SOURCE, "status": STATUS,
                    "dataset_id": dataset_id, "feature_version": VERSION,
                    "created_at": datetime.now(UTC).isoformat(),
                    "protocol_id": protocol["protocol_id"], "protocol_sha256": protocol["protocol_sha256"],
                    "source_m1_binding": protocol["binding"]["sources"]["m1"],
                    "source_units": {"point": float(chunks[0][1]["symbol_specification"]["point"]),
                                     "tick_size": tick_size, "historical_execution_rules_proven": False},
                    "code_sha256": {p.name: file_hash(p) for p in code_files},
                    "files": records, "remaining_components": REMAINING, **FLAGS}
        _write_json(temporary / "manifest.json", manifest)
        temporary.rename(target)
    return target


def inspect_chart_dataset(path: Path, *, verify_shards: bool = False) -> dict:
    """Inspect component evidence without reopening source markets or outcomes."""
    root = path.parent if path.name == "manifest.json" else path
    manifest, _, _ = read_metadata(_contained(root, root / "manifest.json"))
    if manifest.get("source") != SOURCE or manifest.get("status") != STATUS or manifest.get("feature_version") != VERSION:
        raise ValueError("not a supported chart-component artifact")
    if any(manifest.get(k) is not v for k, v in FLAGS.items()):
        raise ValueError("unsafe component flags")
    paths = [r["path"] for r in manifest["files"]]
    if len(paths) != len(set(paths)) or "quality_report.json" not in paths or "folds.json" not in paths:
        raise ValueError("invalid component inventory")
    report = None
    for record in manifest["files"]:
        filename = record["path"]
        if Path(filename).name != filename or (filename not in ("quality_report.json", "folds.json") and not filename.endswith(".features.jsonl.gz")):
            raise ValueError("unsafe component path")
        file = _contained(root, root / filename)
        if file.stat().st_size != record["bytes"]:
            raise ValueError("component file size mismatch")
        if verify_shards or file.suffix == ".json":
            if file_hash(file) != record["sha256"]:
                raise ValueError("component file hash mismatch")
        if filename == "quality_report.json":
            report = read_metadata(file)[0]
    if report is None or report.get("dataset_id") != manifest["dataset_id"] or report.get("status") != STATUS:
        raise ValueError("component report identity mismatch")
    if any(report.get(k) is not v for k, v in FLAGS.items()) or report["invariant_failures"]:
        raise ValueError("unsafe component report")
    if sum(r.get("rows", 0) for r in manifest["files"]) != report["counts"]["checkpoints"]:
        raise ValueError("component row counts do not reconcile")
    return {"manifest": manifest, "report": report, "shard_hashes_verified": verify_shards}
