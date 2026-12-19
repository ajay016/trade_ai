"""S02 replay and shared fixed one-hour development comparison for O1/O2."""

from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.preprocessing import StandardScaler

from . import forecast_dataset as forecast
from . import shape_dataset as shapes
from .artifacts import _contained, read_metadata
from .chart_dataset import file_hash
from .chart_features import Bar, ChartState
from .daily_sweep import engulfs
from .strategy_shapes import STAGES, Side, scale

SHAPES = "icmarkets-xauusd-batch1-shapes-02"
FORECAST = Path("data/features/xauusd/market_prediction/icmarkets-xauusd-price-forecast-dev-20261025-01")
SHAPE_HASH = "0beff14c37f35c37d6277b112aef30a970cdc961f697f67fa6537a5044a92a8b"
FORECAST_HASH = "9cc81340ddaeb2f3eac6c0ceaee0a9b2132c77113869578f40854d0dcda61ea4"
BASIC = ("side", "log_atr", "move15", "move60", "body")
SEQUENCE = ("breach_atr", "recovery_atr", "recovery_bars", "shift_body_atr",
            "shift_delay", "gap_width_atr", "gap_fill")
PLUS = BASIC + SEQUENCE + ("engulf", "block_confirmation")
METHODS = ("frequency", "basic", "plus")


def inputs(root):
    protocol = shapes._protocol(root)
    path = shapes.dataset_path(root, SHAPES)
    if file_hash(_contained(path, path / "manifest.json")) != SHAPE_HASH:
        raise ValueError("unexpected shape archive")
    _, data = shapes.inspect(root, SHAPES)
    return protocol, data


def replay(data, tick):
    """Recompute from OHLC; archive tags only assert parity, never supply predictors."""
    events = []
    detected = np.zeros((len(data["ohlc"]), 2, 2), bool)
    for i, (now, prices) in enumerate(zip(data["time_utc_s"], data["ohlc"], strict=True)):
        end = datetime.fromtimestamp(int(now), UTC)
        # S02/03 do not use spread or activity. Never fabricate a volume feature.
        b = Bar(end - timedelta(minutes=5), end, *map(float, prices), 0, 0)
        if not i or b.start != chart.bars[-1].end:
            chart = ChartState(tick)
            sides = [Side(1), Side(-1)]
        past, v = list(chart.bars), scale(chart)
        for j, side in enumerate(sides):
            x, stages, _ = side.step(b, past, v, None, None)
            confirmed, block = (s == "CONFIRMED" for s in stages[1:3])
            detected[i, j] = confirmed, block
            if not confirmed:
                continue
            sign = side.s
            features = [sign, np.log(v), sign * (b.close - past[-3].close) / v,
                        sign * (b.close - past[-12].close) / v, sign * (b.close - b.open) / v,
                        *(x[k] for k in SEQUENCE), engulfs(past[-1], b, sign), block]
            hour = past[-11:] + [b]
            events.append((i, features, [0, max(p.high for p in hour) - b.close,
                                         b.close - min(p.low for p in hour)]))
        chart.push(b)
    if not np.array_equal(detected, data["tags"][:, :, 1:3] == STAGES.index("CONFIRMED")):
        raise ValueError("closed-price sweep replay disagrees with archived confirmations")
    ids, features, naive = map(np.asarray, zip(*events, strict=True))
    if not np.isfinite(features).all():
        raise ValueError("incomplete event measurement")
    return dict(index=ids, time=data["time_utc_s"][ids], roles=data["roles"][ids],
                x=features, trailing=naive)


def reserve(times, roles):
    """Space BEFORE looking at coverage. Never replace a censored event with its neighbor."""
    unique = np.ones(len(times), bool)
    unique[1:] &= np.diff(times) != 0
    unique[:-1] &= np.diff(times) != 0
    kept = np.zeros_like(roles)
    for i, fold in enumerate(roles.T):
        for role in (1, 2, 3):
            next_time = 0
            for j in np.flatnonzero(unique & (fold == role)):
                if times[j] >= next_time:
                    kept[j, i] = role
                    next_time = times[j] + 3600
    if ((kept == 3).sum(axis=1) > 1).any():
        raise ValueError("repeated validation event")
    return kept


def join_check(data, times, bids, roles):
    if not np.array_equal(times, data["time_utc_s"]):
        raise ValueError("forecast timestamps disagree")
    if bids.shape != times.shape or not np.allclose(bids, data["ohlc"][:, 3], atol=1e-7, rtol=0):
        raise ValueError("reference bid mismatch")
    required = data["roles"]
    if roles.shape != required.shape or ((required != 0) & (required != roles)).any():
        raise ValueError("forecast role mismatch")


def answers(root, protocol, data, ids):
    """Only access the pinned development price archive; no label path arguments."""
    folder = _contained(root, root / FORECAST)
    if file_hash(_contained(folder, folder / "manifest.json")) != FORECAST_HASH:
        raise ValueError("unexpected forecast archive")
    m = forecast.inspect_forecast_dataset(folder, verify_shards=True)["manifest"]
    if m["protocol_sha256"] != shapes.DIGEST or m["folds"] != protocol["folds"]:
        raise ValueError("incompatible development sources")
    for record in m["source_manifests"].values():
        source, digest, _ = read_metadata(_contained(root, root / record["path"]))
        if (digest != record["sha256"] or source["protocol_sha256"] != shapes.DIGEST
                or source["source_m1_binding"] != protocol["binding"]["sources"]["m1"]):
            raise ValueError("forecast source binding changed")

    def array(table, name):
        values = []
        for item in sorted(m["files"], key=lambda row: row["path"]):
            if item.get("table") == table:
                with np.load(_contained(folder, folder / item["path"]), allow_pickle=False) as f:
                    values.append(f[name])
        return np.concatenate(values)

    join_check(data, array("features", "time_utc_s"), array("targets", "reference_bid"),
               array("admission", "roles"))
    h = forecast.HORIZONS.index(60)
    y, valid, reason = (array("targets", k)[ids, h] for k in ("y", "valid", "reason"))
    if (not np.array_equal(valid, reason == "COMPLETE") or not np.isfinite(y[valid]).all()
            or not np.isnan(y[~valid]).all()):
        raise ValueError("invalid forecast labels")
    return y, valid, reason


def reflect(y, sign):
    """Involution: native change/up/down <-> setup change/favorable/adverse."""
    out = y.copy()
    out[:, 0] *= sign
    out[sign < 0, 1:] = y[sign < 0, 2:0:-1]
    return out


def train_fold(x, y, roles):
    """No validation answers are passed to either estimator or calibrator."""
    fit, cal, val = (np.flatnonzero(roles == k) for k in (1, 2, 3))
    if not all(map(len, (fit, cal, val))) or not fit[-1] < cal[0] <= cal[-1] < val[0]:
        raise ValueError("empty or unordered fold")
    sign, atr = x[:, 0], np.exp(x[:, 1])
    train = reflect(y[fit], sign[fit]) / atr[fit, None]
    success = train[:, 0] > 0
    if np.unique(success).size != 2:
        raise ValueError("single class in FIT")
    observed = y[cal, 0] * sign[cal] > 0
    later = np.r_[cal, val]
    prob = {"frequency": np.full(len(later), success.mean())}
    size = {"frequency": np.tile(np.median(train, axis=0), (len(val), 1))}
    # Both studies use the same five controls. The full design is study-specific;
    # slicing O2 at the O1 width would silently discard two rejection inputs.
    for name, design in (("basic", x[:, :len(BASIC)]), ("plus", x)):
        scaler = StandardScaler().fit(design[fit])
        X = scaler.transform(design[fit])
        model = LogisticRegression(C=0.1, max_iter=1000).fit(X, success)
        prob[name] = model.predict_proba(scaler.transform(design[later]))[:, 1]
        size[name] = Ridge(alpha=10).fit(X, train).predict(scaler.transform(design[val]))
    adjustments = {}
    for name, p in prob.items():
        # Shrink the small calibration month's correction toward zero.
        adjustments[name] = float((observed - p[:len(cal)]).sum() / (50 + len(cal)))
        prob[name] = np.clip(p[len(cal):] + adjustments[name], 0, 1)
        native = reflect(size[name] * atr[val, None], sign[val])
        native[:, 1:] = np.maximum(0, native[:, 1:])
        size[name] = native
    return dict(active=atr[val] >= np.median(atr[fit]), **prob,
                **{k + "_size": v for k, v in size.items()}), adjustments


def measures(rows):
    side, y = rows["side"], rows["answer"]
    correct = side * y[:, 0] > 0
    out = dict(n=len(side), flat=int((y[:, 0] == 0).sum()), setup_hit=float(correct.mean()),
               momentum_hit=float((rows["momentum"] * y[:, 0] > 0).mean()),
               zero_trailing_mae=np.abs(y - rows["trailing"]).mean(axis=0).tolist())
    for method in METHODS:
        p = rows[method]
        bins = np.minimum((p * 5).astype(int), 4)
        calibration = []
        for i in np.unique(bins):
            mask = bins == i
            calibration.append(dict(bin=int(i), n=int(mask.sum()), predicted=float(p[mask].mean()),
                                    actual=float(correct[mask].mean())))
        error = sum(b["n"] * abs(b["actual"] - b["predicted"]) for b in calibration)
        out[method] = dict(brier=float(np.mean((p - correct)**2)),
                           hit=float((np.where(p >= .5, side, -side) * y[:, 0] > 0).mean()),
                           mean_probability=float(p.mean()), calibration=calibration,
                           calibration_error=error / len(side),
                           mae=np.abs(y - rows[method + "_size"]).mean(axis=0).tolist())
    return out


def paired(rows, week):
    actual = rows["side"] * rows["answer"][:, 0] > 0
    losses = {k: (rows[k] - actual)**2 for k in METHODS}
    weights = np.bincount(week)
    draw = np.random.default_rng(341).integers(len(weights), size=(2000, len(weights)))
    counts = weights[draw].sum(axis=1)
    result = {}
    for name in ("frequency", "basic"):
        diff = losses[name] - losses["plus"]
        # Sample whole weeks, pairing the same events for each competing forecast.
        per_week = np.bincount(week, weights=diff)
        boot = per_week[draw].sum(axis=1) / counts
        lower, upper = np.percentile(boot, [2.5, 97.5])
        blocks = [float(diff[(rows["fold"] - 1) // 5 == i].mean()) for i in range(4)]
        result[name] = dict(mean=float(diff.mean()), ci95=[float(lower), float(upper)],
                            blocks=blocks, passed=bool(diff.mean() > 0 and lower > 0
                                                      and sum(b > 0 for b in blocks) >= 3))
    return result


def evaluate(events, kept, y, valid, reason, *, columns=PLUS):
    x, roles, times = events["x"], events["roles"], events["time"]
    if columns[:len(BASIC)] != BASIC or x.shape[1] != len(columns):
        raise ValueError("incompatible forecast columns")
    before = (kept == 3).any(axis=1)
    selected = before & valid
    eligible = np.where(valid[:, None], kept, 0)
    side = x[selected, 0]
    _, week = np.unique((times[selected] // 86400 + 3) // 7, return_inverse=True)
    n_weeks = len(np.unique(week))
    summary = dict(raw=int((roles == 3).sum()), spaced=int(before.sum()),
                   missing=dict(Counter(reason[before & ~valid].tolist())),
                   evaluable=int(selected.sum()), long=int((side > 0).sum()),
                   short=int((side < 0).sum()), weeks=n_weeks)
    if "block_confirmation" in columns:
        summary["overlapping_s03"] = int(x[selected, columns.index("block_confirmation")].sum())
    if len(side) < 100 or min(summary["long"], summary["short"]) < 30 or n_weeks < 12:
        return dict(summary, decision="INSUFFICIENT_CAPACITY", ml_training_performed=False), {}
    folds, predictions = [], []
    for i, fold in enumerate(eligible.T, 1):
        val = fold == 3
        pred, adjustments = train_fold(x, y, fold)
        predictions.append(dict(**pred, fold=np.full(val.sum(), i), time=times[val],
                                side=x[val, 0], momentum=np.sign(x[val, 2]) * x[val, 0],
                                trailing=events["trailing"][val], answer=y[val]))
        folds.append(dict(fold=i, reserved=np.bincount(kept[:, i-1], minlength=4)[1:].tolist(),
                          usable=np.bincount(fold, minlength=4)[1:].tolist(),
                          calibration_shift=adjustments))
    rows = {k: np.concatenate([p[k] for p in predictions]) for k in predictions[0]}
    if not np.array_equal(rows["time"], times[selected]) or (np.diff(rows["time"]) < 3600).any():
        raise ValueError("validation series is not chronological and non-overlapping")
    groups = {"LONG": side > 0, "SHORT": side < 0, "active": rows["active"], "quiet": ~rows["active"]}
    checks = paired(rows, week)
    decision = "QUALIFIES_DEVELOPMENT_ONLY" if all(v["passed"] for v in checks.values()) else "STOP"
    return dict(summary, decision=decision, ml_training_performed=True, folds=folds,
                overall=measures(rows), improvement=checks,
                groups={key: measures({k: v[g] for k, v in rows.items()})
                        for key, g in groups.items() if g.any()}), rows
