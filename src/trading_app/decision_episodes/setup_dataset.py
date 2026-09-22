"""Build hash-bound offline setup snapshots, separate from future outcomes."""

import gzip
import json
import shutil
from collections import Counter, deque
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from trading_app.decision_episodes.artifacts import _contained, load_protocol, read_metadata
from trading_app.decision_episodes.chart_dataset import (
    FLAGS, _identity, _write_json, file_hash, iter_bars, source_chunks,
)
from trading_app.decision_episodes.chart_features import MINUTE, utc
from trading_app.decision_episodes.protocol import content_hash, validate_id
from trading_app.decision_episodes.setup_states import (
    FAMILIES, RULES, SETUP_FRAMES, VERSION, SetupStream,
)

SOURCE = "p1_decision_episode_setup_component"
STATUS = "SETUP_COMPONENT_COMPLETE_EPISODE_DATASET_INCOMPLETE"
OUTPUT = Path("data/features/xauusd/decision_episode_setups")
REMAINING = ["CALENDAR_BOUND_H4_D1_AND_REFERENCE_LEVELS", "VERIFIED_PAST_TICK_ACTIVITY",
             "TWO_SIDED_PATH_GEOMETRY_WAIT_LABELS", "STOP_BOUNDED_SUPERVISION",
             "WHOLE_EPISODE_FOLD_ADMISSION", "COMPLETE_EPISODE_QUALITY_REPORT"]


def build_setup_dataset(*, workspace: Path, protocol_path: Path, dataset_id: str,
                        progress=None) -> Path:
    workspace = workspace.resolve()
    validate_id(dataset_id)
    protocol_path = _contained(workspace / "data/research_protocols/xauusd/decision_episode_build",
                               workspace / protocol_path)
    protocol = load_protocol(protocol_path)
    output = _contained(workspace / "data/features", workspace / OUTPUT)
    target = output / dataset_id
    if target.exists():
        raise FileExistsError("setup dataset ID exists; inspect instead of rebuilding it")
    if shutil.disk_usage(workspace).free < 2 * 1024 ** 3:
        raise OSError("need at least 2 GiB free for the setup build")
    chunks = source_chunks(workspace, protocol)
    stream = SetupStream(float(chunks[0][1]["symbol_specification"]["tick_size"]))
    counts, state_counts, trigger_counts, missing, touches = (Counter() for _ in range(5))
    examples = {}
    recent = deque(maxlen=21)
    output.mkdir(parents=True, exist_ok=True)
    files = []
    with TemporaryDirectory(prefix=".partial-setups-", dir=output) as temp:
        root = Path(temp)
        handle = None
        month = None
        shard_rows = 0

        def close_shard():
            nonlocal handle
            if handle is None:
                return
            handle.close()
            handle = None
            path = root / f"{month}.setups.jsonl.gz"
            files.append({"path": path.name, "rows": shard_rows, "bytes": path.stat().st_size,
                          "sha256": file_hash(path)})
            if progress:
                progress(f"wrote month={month} frame_snapshots={shard_rows}")
            if shutil.disk_usage(workspace).free < 512 * 1024 ** 2:
                raise OSError("free space below 512 MiB; partial dataset not published")

        try:
            for bar in iter_bars(chunks, utc(protocol["specification"]["cutoff_exclusive"]), progress):
                counts["m1_bars"] += 1
                recent.append(bar.start)
                if len(recent) == 21 and recent[-1] - recent[0] == 20 * MINUTE and bar.start.minute % 5 == 0:
                    counts["capacity_checkpoints"] += 1
                    if bar.start.minute == 0:
                        counts["capacity_hourly"] += 1
                for snapshot in stream.push(bar):
                    timestamp, frame = snapshot["available_at"], snapshot["timeframe"]
                    if utc(timestamp) != bar.end:
                        raise ValueError("setup available after checkpoint")
                    new_month = timestamp[:7]
                    if new_month != month:
                        close_shard()
                        month, shard_rows = new_month, 0
                        handle = gzip.GzipFile(filename=str(root / f"{month}.setups.jsonl.gz"),
                                               mode="wb", compresslevel=1, mtime=0)
                    rows = snapshot["setups"]
                    expected = {(k, side, family) for k in (2, 5) for side in ("LONG", "SHORT") for family in FAMILIES}
                    if {(r["pivot_k"], r["side"], r["family"]) for r in rows} != expected or len(rows) != 24:
                        raise ValueError("setup identity inventory mismatch")
                    counts["frame_snapshots"] += 1
                    counts[f"frame:{frame}"] += 1
                    counts["setup_states"] += len(rows)
                    for row in rows:
                        key = f"{frame}:k{row['pivot_k']}:{row['side']}:{row['family']}"
                        state_counts[key + ":" + row["state"]] += 1
                        if row["origin_at"] is not None and utc(row["origin_at"]) > bar.end:
                            raise ValueError("future setup origin")
                        if row["missing_reason"]:
                            missing[row["missing_reason"]] += 1
                        if row["entered_triggered"]:
                            trigger_counts[key] += 1
                            # First chronological example only, never the
                            # prettiest example selected using later outcomes.
                            examples.setdefault(row["side"] + ":" + row["family"],
                                                {"timeframe": frame, **row})
                    for k, ev in snapshot["evidence"]["scales"].items():
                        for kind, zones in ev["zones"].items():
                            for zone in zones:
                                if zone["touches"]["new_touch"] and zone["touches"]["count"] == 3:
                                    touches[f"{frame}:k{k}:{kind}:third_touch_snapshot"] += 1
                    snapshot.update(checkpoint_id=_identity(timestamp), checkpoint_utc=timestamp,
                                    feature_version=VERSION, quality="PARTIAL_SETUP_COMPONENT",
                                    time_basis="HISTORICAL_RECONSTRUCTED_BAR_CLOSE_NOT_LOCAL_ARRIVAL")
                    handle.write((json.dumps(snapshot, separators=(",", ":"), allow_nan=False) + "\n").encode())
                    shard_rows += 1
            close_shard()
        finally:
            if handle is not None:
                handle.close()
        capacity = protocol["binding"]["capacity_counts"]
        if (counts["m1_bars"], counts["capacity_checkpoints"], counts["capacity_hourly"]) != (
            capacity["m1_timestamps"], capacity["m5_checkpoints"], capacity["hourly_seeds"]
        ):
            raise ValueError("source capacity counts do not reconcile")
        if counts["setup_states"] != 24 * counts["frame_snapshots"]:
            raise ValueError("setup state counts do not reconcile")
        report = {"source": SOURCE, "dataset_id": dataset_id, "status": STATUS,
                  "counts": dict(counts), "state_counts": dict(state_counts),
                  "trigger_transition_counts": dict(trigger_counts),
                  "total_trigger_transitions": sum(trigger_counts.values()),
                  "reconstructed_third_touch_counts": dict(touches),
                  "missing_state_counts": dict(missing), "first_trigger_examples": examples,
                  "gap_resets": {k: s.chart.gap_resets for k, s in stream.frames.items()},
                  "unavailable_frames": {k: "UNBOUND_TRADING_CALENDAR" for k in ("H4", "D1")},
                  "invariant_failures": [], "remaining_components": REMAINING,
                  "conclusion": "SETUP_DESCRIPTIONS_ONLY_NOT_TRADE_OR_PROFITABILITY_EVIDENCE", **FLAGS}
        _write_json(root / "quality_report.json", report)
        path = root / "quality_report.json"
        files.append({"path": path.name, "bytes": path.stat().st_size, "sha256": file_hash(path)})
        code = [Path(__file__), Path(__file__).with_name("setup_states.py"),
                Path(__file__).with_name("chart_features.py"), Path(__file__).with_name("chart_dataset.py")]
        manifest = {"source": SOURCE, "schema_version": 1, "status": STATUS,
                    "dataset_id": dataset_id, "feature_version": VERSION,
                    "created_at": datetime.now(UTC).isoformat(), "rules": RULES,
                    "rules_sha256": content_hash(RULES),
                    "protocol_id": protocol["protocol_id"], "protocol_sha256": protocol["protocol_sha256"],
                    "source_m1_binding": protocol["binding"]["sources"]["m1"],
                    "code_sha256": {p.name: file_hash(p) for p in code},
                    "files": files, "remaining_components": REMAINING, **FLAGS}
        _write_json(root / "manifest.json", manifest)
        root.rename(target)
    return target


def inspect_setup_dataset(path: Path, *, verify_shards=False) -> dict:
    root = path.parent if path.name == "manifest.json" else path
    manifest = read_metadata(_contained(root, root / "manifest.json"))[0]
    if manifest.get("source") != SOURCE or manifest.get("status") != STATUS or manifest.get("schema_version") != 1:
        raise ValueError("unsupported setup artifact")
    if manifest.get("rules") != RULES or manifest.get("rules_sha256") != content_hash(RULES):
        raise ValueError("setup rules differ")
    if any(manifest.get(k) is not v for k, v in FLAGS.items()):
        raise ValueError("unsafe setup manifest flags")
    names = [f["path"] for f in manifest["files"]]
    if len(names) != len(set(names)) or "quality_report.json" not in names:
        raise ValueError("invalid setup file inventory")
    report = None
    for record in manifest["files"]:
        filename = record["path"]
        if Path(filename).name != filename or (filename != "quality_report.json" and not filename.endswith(".setups.jsonl.gz")):
            raise ValueError("unsafe setup file path")
        file = _contained(root, root / filename)
        if file.stat().st_size != record["bytes"] or ((verify_shards or filename == "quality_report.json") and file_hash(file) != record["sha256"]):
            raise ValueError("setup artifact file hash/size mismatch")
        if filename == "quality_report.json":
            report = read_metadata(file)[0]
    if report is None or report.get("dataset_id") != manifest["dataset_id"] or report.get("source") != SOURCE or report.get("status") != STATUS:
        raise ValueError("setup report identity mismatch")
    if any(report.get(k) is not v for k, v in FLAGS.items()) or report["invariant_failures"]:
        raise ValueError("unsafe setup report flags")
    count = report["counts"]["frame_snapshots"]
    if sum(r.get("rows", 0) for r in manifest["files"]) != count or report["counts"]["setup_states"] != count * 24:
        raise ValueError("setup counts do not reconcile")
    return {"manifest": manifest, "report": report, "shard_hashes_verified": verify_shards}
