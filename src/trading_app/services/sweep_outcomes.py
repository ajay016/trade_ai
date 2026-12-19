"""One immutable local P1 O1/O1b run; inspect does not open price archives."""

import argparse
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import sklearn

from trading_app.decision_episodes import daily_sweep, shape_dataset, sweep_forecast
from trading_app.decision_episodes.artifacts import _contained, read_metadata
from trading_app.decision_episodes.chart_dataset import _write_json, file_hash, source_chunks
from trading_app.decision_episodes.protocol import content_hash

OUTPUT = Path("data/research/xauusd/sweep_outcomes/icmarkets-xauusd-o1-01")
FLAGS = dict(test_opened=False, holdout_opened=False, prospective_outcomes_opened=False,
             p2_runtime_accessed=False, mt5_connected=False, orders_enabled=False,
             pnl_calculated=False, model_promoted=False)
SOURCES = dict(protocol=shape_dataset.DIGEST, shapes=sweep_forecast.SHAPE_HASH,
               forecast=sweep_forecast.FORECAST_HASH, daily=daily_sweep.D1_HASH,
               native=daily_sweep.AUDIT_HASH)
FILES = ("report.json", "predictions.npz", "daily_audit.json")


def codes():
    files = [Path(__file__), Path(daily_sweep.__file__), Path(sweep_forecast.__file__)]
    return {p.name: file_hash(p) for p in files}


def inspect(folder):
    manifest = read_metadata(_contained(folder, folder / "manifest.json"))[0]
    digest = manifest.pop("manifest_sha256")
    if (digest != content_hash(manifest) or manifest["sources"] != SOURCES
            or set(manifest["files"]) != set(FILES) or manifest["flags"] != FLAGS):
        raise ValueError("changed study manifest")
    for name in FILES:
        if file_hash(_contained(folder, folder / name)) != manifest["files"][name]:
            raise ValueError(f"changed study file: {name}")
    report = read_metadata(folder / "report.json")[0]
    if (report["flags"] != FLAGS or report["O1b"]["outcomes_opened"] is not False
            or report["O1b"]["ml_training_performed"] is not False):
        raise ValueError("unexpected study flags")
    return report


def run(root):
    target = _contained(root, root / OUTPUT)
    if target.exists():
        raise FileExistsError("study exists; use inspect, not run")
    original = codes()
    protocol, data = sweep_forecast.inputs(root)
    chunks = source_chunks(root, protocol)
    tick = float(chunks[0][1]["symbol_specification"]["tick_size"])
    events = sweep_forecast.replay(data, tick)
    kept = sweep_forecast.reserve(events["time"], events["roles"])
    later = data["time_utc_s"][(data["roles"] == 3).any(axis=1)]
    print("O1 replay verified; checking prior broker days and M15 sequences", flush=True)
    capacity, audit = daily_sweep.feasibility(root, protocol, chunks, set(later))
    print("O1b count complete; joining development labels for O1 only", flush=True)
    answers = sweep_forecast.answers(root, protocol, data, events["index"])
    evaluation, rows = sweep_forecast.evaluate(events, kept, *answers)
    report = dict(O1=evaluation, O1b=capacity, flags=FLAGS,
                  checkpoints=len(data["ohlc"]), replayed=len(events["index"]),
                  columns=list(sweep_forecast.PLUS), movement_order=["change", "up", "down"])
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent, prefix=".sweep-") as work:
        tmp = Path(work)
        _write_json(tmp / FILES[0], report)
        np.savez_compressed(tmp / FILES[1], **rows)
        _write_json(tmp / FILES[2], audit)
        manifest = dict(sources=SOURCES, flags=FLAGS, code=original,
                        created_at=datetime.now(UTC).isoformat(), study=OUTPUT.name,
                        numpy=np.__version__, sklearn=sklearn.__version__,
                        files={name: file_hash(tmp / name) for name in FILES})
        _write_json(tmp / "manifest.json", {**manifest, "manifest_sha256": content_hash(manifest)})
        if original != codes() or inspect(tmp) != report:
            raise ValueError("study changed during publication")
        tmp.rename(target)
    return report


def show(report):
    study, daily = report["O1"], report["O1b"]
    print("O1", study["decision"], "spaced", study["spaced"], "usable", study["evaluable"],
          "missing", study["missing"], "weeks", study["weeks"])
    if study["ml_training_performed"]:
        overall = study["overall"]
        print(f"setup hit {overall['setup_hit']:.2%} | momentum hit {overall['momentum_hit']:.2%}")
        print("forecast     Brier   hit     calibration error    MAE: endpoint / up / down")
        for name in sweep_forecast.METHODS:
            r = overall[name]
            print(f"{name:10} {r['brier']:.5f} {r['hit']:7.2%} {r['calibration_error']:13.2%}",
                  "          ", " / ".join(f"{v:.3f}" for v in r["mae"]))
        print("zero / past hour MAE:", " / ".join(f"{v:.3f}" for v in overall["zero_trailing_mae"]))
        for name, result in study["improvement"].items():
            print(f"PLUS gain vs {name}: {result['mean']:+.5f}, weekly 95% interval",
                  "to".join(f" {v:+.5f} " for v in result["ci95"]))
    print("O1b", daily["decision"], "usable days", daily["usable_days"])
    print("full:", daily["full"])
    print("later:", daily["validation_at_stage"])
    print("Development only. No final test, P&L, orders or P2 access.")
    print(OUTPUT / "report.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("run", "inspect"))
    args = parser.parse_args()
    root = Path.cwd()
    try:
        show(run(root) if args.action == "run" else inspect(_contained(root, root / OUTPUT)))
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"sweep study failed safely: {exc}\n")


if __name__ == "__main__":
    main()
