"""Offline P1 setup component CLI; does not connect to MT5 or train a model."""

import argparse
import sys
from pathlib import Path

from trading_app.decision_episodes.setup_dataset import build_setup_dataset, inspect_setup_dataset
from trading_app.decision_episodes.setup_states import FAMILIES


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("build")
    build.add_argument("--protocol", type=Path, required=True)
    build.add_argument("--dataset-id", required=True)
    inspect = commands.add_parser("inspect")
    inspect.add_argument("--dataset", type=Path, required=True)
    inspect.add_argument("--verify-shards", action="store_true")
    inspect.add_argument("--examples", action="store_true", help="show first chronological triggers, not outcome-selected cases")
    args = parser.parse_args(argv)
    try:
        if args.command == "build":
            path = build_setup_dataset(workspace=Path.cwd(), protocol_path=args.protocol,
                                       dataset_id=args.dataset_id, progress=lambda s: print(s, flush=True))
            result = inspect_setup_dataset(path, verify_shards=True)
        else:
            path = args.dataset
            result = inspect_setup_dataset(path, verify_shards=args.verify_shards)
        report = result["report"]
        print(f"status={report['status']}")
        print(f"bars={report['counts']['m1_bars']} frame_snapshots={report['counts']['frame_snapshots']} setup_states={report['counts']['setup_states']}")
        print(f"trigger_transitions={report['total_trigger_transitions']} (descriptive, not trades)")
        print("family LONG_transitions SHORT_transitions (overlapping scales/frames, not independent trades)")
        for family in FAMILIES:
            totals = [sum(count for key, count in report["trigger_transition_counts"].items()
                          if key.split(":")[2:] == [side, family]) for side in ("LONG", "SHORT")]
            print(f"{family} {totals[0]} {totals[1]}")
        if getattr(args, "examples", False):
            for example in report["first_trigger_examples"].values():
                print(f"example {example['side']} {example['family']} {example['timeframe']} "
                      f"k={example['pivot_k']} origin={example['origin_at']} "
                      f"trigger={example['available_at']} level={example['level']:.6g} "
                      f"invalidation={example['invalidation']:.6g}")
        print(f"invariant_failures={len(report['invariant_failures'])} shard_hashes_verified={result['shard_hashes_verified']}")
        print("targets=False model_ready=False training=False orders=False mt5=False p2=False")
        print("next=TWO_SIDED_PATH_GEOMETRY_WAIT_AND_STOP_BOUNDED_SUPERVISION")
        print(f"dataset={path}")
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"P1 setup component failed safely: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
