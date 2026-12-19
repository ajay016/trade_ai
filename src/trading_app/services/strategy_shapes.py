"""Build or verify the fixed P1 Batch 1 archive, never an order or training job."""

import argparse
import json
from pathlib import Path

from trading_app.decision_episodes.shape_dataset import build, inspect

DEFAULT_ID = "icmarkets-xauusd-batch1-shapes-02"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("build", "inspect", "charts"))
    parser.add_argument("--dataset-id", default=DEFAULT_ID)
    parser.add_argument("--json", action="store_true", help="include all stage/coverage counts")
    args = parser.parse_args()
    root = Path.cwd().resolve()
    try:
        if args.action == "build":
            report = build(root, args.dataset_id,
                           None if args.json else lambda message: print(message, flush=True))
        else:
            report, data = inspect(root, args.dataset_id)
            if args.action == "charts":
                from trading_app.decision_episodes.shape_review import render

                print("Wrote historical examples:", render(root, args.dataset_id, data))
                return
        if args.json:
            print(json.dumps(report, indent=2, allow_nan=False))
            return
        print(report["status"], report["dataset_id"])
        print("M1 bars:", report["source_minutes"], "M5 checkpoints:", report["checkpoints"])
        print("Distinct confirmation times:", report["confirmed_checkpoints"],
              "multiple tags:", report["multiple_confirmations"])
        print("S01 repeated levels [LONG, SHORT]:", report["repeated_breaks"])
        print("S04 third visits [LONG, SHORT]:", report["third_touches"])
        print("Rule descriptions only (not trades, labels or accuracy)")
        for side, families in report["by_side"].items():
            for name, result in families.items():
                counts = result["stages"]
                print(f"{name} {side}: started={result['origins']} confirmed={counts['CONFIRMED']} "
                      f"failed={counts['FAILED']} expired={counts['EXPIRED']}")
    except (ValueError, KeyError, OSError, ImportError) as exc:
        parser.exit(1, f"Shape research stopped: {exc}\n")


if __name__ == "__main__":
    main()
