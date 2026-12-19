"""Versioned P1 shape inputs. No outcomes or fitting, including for review sampling."""

from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from .artifacts import _contained, load_protocol, read_metadata
from .chart_dataset import _write_json, file_hash, iter_bars, source_chunks
from .chart_features import FRAMES, utc
from .forecast_dataset import compile_folds
from .protocol import content_hash, validate_id
from .strategy_shapes import (
    COMMON, EVENT_FIELDS, FAMILIES, SIDES, STAGES, TRACE, UNGATED, ShapeStream,
)

PROTOCOL = Path("data/research_protocols/xauusd/decision_episode_build/"
                "icmarkets-xauusd-decision-episode-build-v1-20260922-01")
DIGEST = "fd08cbd9ad53603fdbcf14869d65b864138a29131523be1aa779bb42d0c12489"
OUTPUT = Path("data/features/xauusd/strategy_shapes")
VERSION = "strategy_first_batch1_v2"
CHECKPOINTS = 199353
STATUS = "DEVELOPMENT_INPUTS_ONLY_NEEDS_INDEPENDENT_LABELS"
FLAGS = dict(ml_training_performed=False, test_opened=False, holdout_opened=False,
             prospective_outcomes_opened=False, orders_enabled=False, mt5_connected=False,
             p2_runtime_accessed=False, pnl_calculated=False, outcomes_opened=False,
             independent_labels_available=False, model_ready=False)
CONTRACT = dict(version=VERSION, common=list(COMMON), directional=list(UNGATED),
                event_fields=list(EVENT_FIELDS),
                sides=list(SIDES), families=list(FAMILIES), stages=list(STAGES),
                trace=list(TRACE), frames=FRAMES, pivot_confirmation_delay_bars=2,
                role_codes=["EXCLUDED", "FIT", "CALIBRATION", "VALIDATION"],
                time_basis="UTC_HISTORICAL_COMPLETED_CANDLE_NOT_LOCAL_ARRIVAL",
                role="PREVIOUSLY_INSPECTED_DEVELOPMENT_ONLY",
                missing="NaN measurement, zero timestamp means unavailable",
                learning_inputs=["common", "directional"],
                review_only="tags, event_fields and trace are heuristic, NOT truth or model inputs")
FILES = ("features.npz", "review_only.npz", "report.json")
INPUTS = ("time_utc_s", "ohlc", "frame_end", "common", "directional", "roles")
REVIEW = ("event_fields", "tags", "trace")


def _protocol(root):
    p = load_protocol(_contained(root, root / PROTOCOL))
    if p["protocol_sha256"] != DIGEST:
        raise ValueError("not the pinned development archive")
    return p


def _codes():
    return {name: file_hash(Path(__file__).with_name(name))
            for name in ("strategy_shapes.py", "shape_dataset.py", "chart_features.py",
                         "setup_states.py", "chart_dataset.py", "forecast_dataset.py")}


def _roles(times, folds):
    # Keep both sides and overlapping family descriptions on the same side
    # of each split. Reserve the existing four-hour forward embargo, and
    # exclude a full session of lookback at each role start.
    result = np.zeros((len(times), len(folds)), dtype=np.uint8)
    for i, fold in enumerate(compile_folds(folds)):
        for j, (start, end) in enumerate(fold, 1):
            result[(times >= start + 86400) & (times + 14400 < end), i] = j
    return result


def _allocate(n):
    return dict(time_utc_s=np.empty(n, np.int64), ohlc=np.empty((n, 4)),
                frame_end=np.empty((n, len(FRAMES)), np.int64),
                common=np.empty((n, len(COMMON)), np.float32),
                directional=np.empty((n, 2, len(UNGATED)), np.float32),
                event_fields=np.empty((n, 2, len(EVENT_FIELDS)), np.float32),
                tags=np.empty((n, 2, 4), np.uint8),
                trace=np.empty((n, 2, 4, len(TRACE))))


def _extract(minutes, tick, count, folds, progress=None):
    data = _allocate(count)
    arrays = tuple(data.values())
    stream = ShapeStream(tick)
    n = total = 0
    for bar in minutes:
        total += 1
        row = stream.push(bar)
        if row is None:
            continue
        if n >= count:
            raise ValueError("extra checkpoint")
        for a, value in zip(arrays, row, strict=True):
            a[n] = value
        n += 1
        if progress and n % 25000 == 0:
            progress(f"processed {n:,} complete M5 candles")
    if not n or n != count:
        raise ValueError("checkpoint count mismatch")
    data["roles"] = _roles(data["time_utc_s"], folds)
    return data, total


def _validate(data, folds, cutoff):
    t, bars, ends = (data[k] for k in INPUTS[:3])
    n = len(t)
    if set(data) != set(INPUTS + REVIEW) or not n:
        raise ValueError("invalid shape inventory")
    for k, example in _allocate(0).items():
        arr = data[k]
        if arr.shape != (n, *example.shape[1:]) or arr.dtype != example.dtype or np.isinf(arr).any():
            raise ValueError(f"invalid {k} array")
    if (t[0] <= 0 or t[-1] > cutoff or (np.diff(t) <= 0).any() or (t % 300).any()
            or not np.isfinite(bars).all() or (bars <= 0).any()
            or (bars[:, 1] != bars.max(axis=1)).any() or (bars[:, 2] != bars.min(axis=1)).any()):
        raise ValueError("invalid development timestamps or candles")
    if data["roles"].dtype != np.uint8 or not np.array_equal(data["roles"], _roles(t, folds)):
        raise ValueError("invalid development role")
    for i, minutes in enumerate(FRAMES.values()):
        end = ends[:, i]
        expected = t // (60 * minutes) * (60 * minutes)
        if ((end != expected) & ((end != 0) | (minutes <= 5))).any():
            raise ValueError("future or stale context")
    tags, trace = data["tags"], data["trace"]
    origin, level, lo, hi, known = np.moveaxis(trace, -1, 0)
    active, zone = tags >= STAGES.index("FORMING"), known != 0
    if ((tags >= len(STAGES)).any() or not np.array_equal(active, origin > 0)
            or not np.array_equal(active, np.isfinite(level))
            or not np.array_equal(zone, np.isfinite(lo)) or not np.array_equal(zone, np.isfinite(hi))
            or (zone & (~active | (lo >= hi) | (known < origin))).any()
            or (known > t[:, None, None]).any() or (origin > t[:, None, None]).any()
            or (origin % 300 != 0).any() or (known % 300 != 0).any()):
        raise ValueError("invalid review evidence timing")
    # An episode is born on its first visible row, or is a continuation
    # of the same episode from the immediately preceding complete candle.
    continuing = active & (origin < t[:, None, None])
    if continuing[0].any() or (continuing[1:] & (
            (origin[1:] != origin[:-1]) | (np.diff(t)[:, None, None] != 300))).any():
        raise ValueError("discontinuous episode")


def _summary(data):
    t, tags, trace = data["time_utc_s"], data["tags"], data["trace"]
    states = {}
    for i, side in enumerate(SIDES):
        states[side] = {}
        for j, family in enumerate(FAMILIES):
            a = tags[:, i, j]
            ok = a == STAGES.index("CONFIRMED")
            states[side][family] = dict(
                stages=dict(zip(STAGES, np.bincount(a, minlength=len(STAGES)).tolist(), strict=True)),
                origins=int((trace[:, i, j, 0] == t).sum()),
                confirmation_days=len(np.unique(t[ok] // 86400)),
                first_fit_confirmed=int((ok & (data["roles"][:, 0] == 1)).sum()))
    confirmed = tags == STAGES.index("CONFIRMED")
    earlier = data["event_fields"][:, :, EVENT_FIELDS.index("break_prior_visits")]
    visits = data["event_fields"][:, :, EVENT_FIELDS.index("touch_prior_visits")]
    # A confirmation is a timestamp, not an independent trade. In particular
    # S02 and S03 can describe the very same sweep or even the same return.
    return dict(checkpoints=len(t), first=datetime.fromtimestamp(int(t[0]), UTC).isoformat(),
                last=datetime.fromtimestamp(int(t[-1]), UTC).isoformat(), by_side=states,
                all_absent=int((tags == STAGES.index("ABSENT")).all(axis=(1, 2)).sum()),
                confirmed_checkpoints=int(confirmed.any(axis=(1, 2)).sum()),
                multiple_confirmations=int((confirmed.sum(axis=(1, 2)) > 1).sum()),
                repeated_breaks=(confirmed[:, :, 0] & (earlier >= 2)).sum(axis=0).tolist(),
                third_touches=(confirmed[:, :, 3] & (visits == 2)).sum(axis=0).tolist(),
                missing_context=dict(zip(FRAMES, (data["frame_end"] == 0).sum(axis=0).tolist(),
                                         strict=True)),
                available_by_feature={
                    k: np.isfinite(data[k]).sum(axis=0).tolist() for k in CONTRACT["learning_inputs"]
                },
                fold_counts=[np.bincount(c, minlength=4).tolist() for c in data["roles"].T])


def dataset_path(root, dataset_id):
    validate_id(dataset_id)
    parent = _contained(root, root / OUTPUT)
    return _contained(parent, parent / dataset_id)


def build(root, dataset_id, progress=None):
    out = dataset_path(root, dataset_id)
    if out.exists():
        raise FileExistsError("dataset already exists; use inspect instead")
    p = _protocol(root)
    codes = _codes()
    chunks = source_chunks(root.resolve(), p)
    tick = float(chunks[0][1]["symbol_specification"]["tick_size"])
    cutoff = utc(p["specification"]["cutoff_exclusive"])
    # The locked chart build counts every complete M5, not just moments
    # followed by an entry minute. Do not silently shrink that population.
    data, total = _extract(iter_bars(chunks, cutoff), tick, CHECKPOINTS, p["folds"], progress)
    if total != p["binding"]["capacity_counts"]["m1_timestamps"]:
        raise ValueError("unreconciled M1 source")
    _validate(data, p["folds"], cutoff.timestamp())
    report = dict(status=STATUS, dataset_id=dataset_id, source_minutes=total,
                  **_summary(data), **FLAGS)
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".shapes-", dir=out.parent) as name:
        temp = Path(name)
        for path, keys in zip(FILES[:2], (INPUTS, REVIEW), strict=True):
            np.savez_compressed(temp / path, **{k: data[k] for k in keys})
        _write_json(temp / "report.json", report)
        manifest = dict(status=STATUS, dataset_id=dataset_id, source_protocol_sha256=DIGEST,
                        code_sha256=codes, created_at=datetime.now(UTC).isoformat(),
                        contract=CONTRACT, folds=p["folds"], **FLAGS,
                        files={f: file_hash(temp / f) for f in FILES})
        _write_json(temp / "manifest.json", {**manifest, "manifest_sha256": content_hash(manifest)})
        del data
        _read(temp, dataset_id, p)
        if codes != _codes():
            raise ValueError("source code changed during build")
        temp.rename(out)
    return report


def _read(path, dataset_id, protocol):
    def local(name):
        return _contained(path, path / name)

    m = read_metadata(local("manifest.json"))[0]
    digest = m.pop("manifest_sha256")
    if (digest != content_hash(m) or m["status"] != STATUS or m["dataset_id"] != dataset_id
            or m["contract"] != CONTRACT or set(m["files"]) != set(FILES)
            or m["folds"] != protocol["folds"] or m["source_protocol_sha256"] != DIGEST
            or any(m.get(k) is not v for k, v in FLAGS.items())):
        raise ValueError("unsupported or altered shape dataset")
    for name in FILES:
        if file_hash(local(name)) != m["files"][name]:
            raise ValueError(f"shape artifact hash mismatch: {name}")
    arrays = {}
    for name, keys in zip(FILES[:2], (INPUTS, REVIEW), strict=True):
        with np.load(local(name), allow_pickle=False) as f:
            if set(f.files) != set(keys):
                raise ValueError("unexpected array inventory")
            arrays.update({k: f[k] for k in keys})
    _validate(arrays, m["folds"], utc(protocol["specification"]["cutoff_exclusive"]).timestamp())
    if len(arrays["time_utc_s"]) != CHECKPOINTS:
        raise ValueError("wrong number of complete M5 checkpoints")
    report = read_metadata(local("report.json"))[0]
    expected = dict(status=STATUS, dataset_id=dataset_id, **_summary(arrays), **FLAGS,
                    source_minutes=protocol["binding"]["capacity_counts"]["m1_timestamps"])
    if report != expected:
        raise ValueError("shape report does not reconcile")
    return report, arrays


def inspect(root, dataset_id):
    return _read(dataset_path(root, dataset_id), dataset_id, _protocol(root))
