"""Build/inspect P1's offline feature component, never train or access MT5/P2."""

import argparse
import sys
from pathlib import Path

from trading_app.decision_episodes.chart_dataset import build_chart_dataset, inspect_chart_dataset


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    build = sub.add_parser("build")
    build.add_argument("--protocol", type=Path, required=True)
    build.add_argument("--dataset-id", required=True)
    inspect = sub.add_parser("inspect")
    inspect.add_argument("--dataset", type=Path, required=True)
    inspect.add_argument("--verify-shards", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.command == "build":
            path = build_chart_dataset(workspace=Path.cwd(), protocol_path=args.protocol,
                                       dataset_id=args.dataset_id, progress=lambda x: print(x, flush=True))
            result = inspect_chart_dataset(path, verify_shards=True)
        else:
            path = args.dataset
            result = inspect_chart_dataset(path, verify_shards=args.verify_shards)
        report = result["report"]
        print(f"status={report['status']}")
        print(f"bars={report['counts']['m1_bars']} checkpoints={report['counts']['checkpoints']} hourly={report['counts']['hourly_checkpoints']}")
        print(f"invariant_failures={len(report['invariant_failures'])} shard_hashes_verified={result['shard_hashes_verified']}")
        print("targets=False model_ready=False training=False orders=False mt5=False p2=False")
        print("next=CONTINUE_EPISODE_BUILDER_ZONES_TOUCHES_AND_SETUP_STATES")
        print(f"dataset={path}")
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"P1 chart component failed safely: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
