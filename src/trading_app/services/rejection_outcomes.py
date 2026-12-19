"""Local P1 O2 research. One fixed build, repeatable read-only inspection."""

import argparse
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import sklearn

from trading_app.decision_episodes import (
    rejection_forecast as rejection,
    shape_dataset,
    sweep_forecast as study,
)
from trading_app.decision_episodes.artifacts import _contained, read_metadata
from trading_app.decision_episodes.chart_dataset import _write_json, file_hash, source_chunks
from trading_app.decision_episodes.protocol import content_hash

OUTPUT = Path("data/research/xauusd/rejection_outcomes/icmarkets-xauusd-o2-01")
FILES = ("report.json", "predictions.npz")
SOURCES = dict(protocol=shape_dataset.DIGEST, shapes=study.SHAPE_HASH, forecast=study.FORECAST_HASH)
FLAGS = dict(test_opened=False, holdout_opened=False, prospective_outcomes_opened=False,
             p2_runtime_accessed=False, mt5_connected=False, orders_enabled=False,
             pnl_calculated=False, model_promoted=False)


def codes():
    files = [Path(__file__), Path(rejection.__file__), Path(study.__file__)]
    return {**shape_dataset._codes(), **{p.name: file_hash(p) for p in files}}


def inspect(folder):
    """Check the frozen artifact and reproduce its validation scores, without refitting."""
    manifest = read_metadata(_contained(folder, folder / "manifest.json"))[0]
    digest = manifest.pop("manifest_sha256")
    if (digest != content_hash(manifest) or manifest["study"] != OUTPUT.name
            or set(manifest["files"]) != set(FILES) or manifest["sources"] != SOURCES):
        raise ValueError("changed O2 manifest")
    for name in FILES:
        if file_hash(_contained(folder, folder / name)) != manifest["files"][name]:
            raise ValueError(f"changed O2 file: {name}")
    report = read_metadata(folder / FILES[0])[0]
    if (report["flags"] != FLAGS or report["columns"] != list(rejection.COLUMNS)
            or report["horizon_minutes"] != 60):
        raise ValueError("unexpected O2 contract")
    result = report["O2"]
    with np.load(folder / FILES[1], allow_pickle=False) as f:
        if not result["ml_training_performed"]:
            if f.files or result["decision"] != "INSUFFICIENT_CAPACITY":
                raise ValueError("unexpected results without fitting")
            return report
        rows = {k: f[k] for k in f.files}
    times = rows["time"]
    _, week = np.unique((times // 86400 + 3) // 7, return_inverse=True)
    checks = study.paired(rows, week)
    qualified = all(c["passed"] for c in checks.values())
    if (len(times) != result["evaluable"] or (np.diff(times) < 3600).any()
            or (rows["origin"] > times).any() or study.measures(rows) != result["overall"]
            or checks != result["improvement"]
            or result["decision"] != ("QUALIFIES_DEVELOPMENT_ONLY" if qualified else "STOP")):
        raise ValueError("O2 forecast reconciliation failed")
    return report


def run(root):
    target = _contained(root, root / OUTPUT)
    if target.exists():
        raise FileExistsError("O2 study exists; use inspect, not run")
    original = codes()
    protocol, data = study.inputs(root)
    chunks = source_chunks(root, protocol)
    tick = float(chunks[0][1]["symbol_specification"]["tick_size"])
    events = rejection.replay(data, tick)
    kept = study.reserve(events["time"], events["roles"])
    print(f"S04 verified: {len(events['index'])} confirmations, "
          f"{(kept == 3).sum()} later reservations before labels", flush=True)
    result, rows = rejection.compare(events, kept, *study.answers(root, protocol, data, events["index"]))
    report = dict(O2=result, flags=FLAGS, horizon_minutes=60, checkpoints=len(data["ohlc"]),
                  replayed=len(events["index"]), third_visits=int((events["visits"] == 2).sum()),
                  columns=list(rejection.COLUMNS), movement_order=["change", "up", "down"])
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent, prefix=".o2-") as work:
        tmp = Path(work)
        _write_json(tmp / FILES[0], report)
        np.savez_compressed(tmp / FILES[1], **rows)
        manifest = dict(study=OUTPUT.name, sources=SOURCES, code=original,
                        numpy=np.__version__, sklearn=sklearn.__version__,
                        created_at=datetime.now(UTC).isoformat(),
                        files={name: file_hash(tmp / name) for name in FILES})
        _write_json(tmp / "manifest.json", {**manifest, "manifest_sha256": content_hash(manifest)})
        if original != codes() or inspect(tmp) != report:
            raise ValueError("O2 study changed before publication")
        tmp.rename(target)
    return report


def show(report):
    result = report["O2"]
    print("O2", result["decision"], "| spaced", result["spaced"], "| usable", result["evaluable"],
          "| missing", result["missing"], "| weeks", result["weeks"])
    if result["ml_training_performed"]:
        scores = result["overall"]
        print(f"follow rejection {scores['setup_hit']:.2%} | momentum {scores['momentum_hit']:.2%}")
        print("forecast      hit     Brier     calibration error   MAE: endpoint / up / down")
        for k in study.METHODS:
            m = scores[k]
            print(f"{k:10} {m['hit']:7.2%}  {m['brier']:.5f} {m['calibration_error']:13.2%}",
                  "         ", " / ".join(f"{v:.3f}" for v in m["mae"]))
        print("zero / past hour MAE:", " / ".join(f"{v:.3f}" for v in scores["zero_trailing_mae"]))
        for name, check in result["improvement"].items():
            wins = sum(v > 0 for v in check["blocks"])
            low, high = check["ci95"]
            print(f"PLUS Brier gain vs {name}: {check['mean']:+.5f}, "
                  f"weekly 95% interval [{low:+.5f}, {high:+.5f}], better {wins}/4 blocks")
        for key, g in result["groups"].items():
            print(f"{key}: n={g['n']}, setup={g['setup_hit']:.2%}, PLUS={g['plus']['hit']:.2%}")
    print("Development only. No final test, P&L, orders or P2 access.")
    print(OUTPUT / FILES[0])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("run", "inspect"))
    args = parser.parse_args()
    root = Path.cwd()
    try:
        show(run(root) if args.action == "run" else inspect(_contained(root, root / OUTPUT)))
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"O2 failed safely: {exc}\n")


if __name__ == "__main__":
    main()
