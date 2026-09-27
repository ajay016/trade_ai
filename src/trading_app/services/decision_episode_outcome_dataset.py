"""Build/inspect P1 M1 future labels offline. No model or trading execution."""

import argparse
import json
import sys
from pathlib import Path

from trading_app.decision_episodes.outcome_dataset import build_outcome_dataset, inspect_outcome_dataset


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    build = sub.add_parser("build")
    build.add_argument("--protocol", type=Path, required=True)
    build.add_argument("--dataset-id", required=True)
    build.add_argument("--max-checkpoints", type=int, help="first N only; marked incomplete smoke coverage")
    inspect = sub.add_parser("inspect")
    inspect.add_argument("--dataset", type=Path, required=True)
    inspect.add_argument("--verify-shards", action="store_true")
    inspect.add_argument("--examples", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.command == "build":
            path = build_outcome_dataset(workspace=Path.cwd(), protocol_path=args.protocol,
                                         dataset_id=args.dataset_id, max_checkpoints=args.max_checkpoints,
                                         progress=lambda s: print(s, flush=True))
            result = inspect_outcome_dataset(path, verify_shards=True)
        else:
            path = args.dataset
            result = inspect_outcome_dataset(path, verify_shards=args.verify_shards)
        r = result["report"]
        print(f"status={r['status']} coverage={r['coverage']}")
        print(json.dumps(r["counts"], sort_keys=True))
        for h in (5, 60, 240):
            for kind in ("price", "proxy:LONG", "proxy:SHORT"):
                print(f"{kind} horizon={h} complete={r['censor_counts'].get(f'{kind}:{h}:COMPLETE', 0)}")
        if getattr(args, "examples", False):
            print(json.dumps(r["first_chronological_examples"], indent=2))
        print(f"invariant_failures={len(r['invariant_failures'])} shard_hashes_verified={result['shard_hashes_verified']}")
        print("targets=True model_ready=False training=False orders=False mt5=False p2=False")
        print("next=PHASE_1_3_TICK_VERIFIED_OUTCOMES_THEN_PHASE_1_4_ASSEMBLY")
        print(f"dataset={path}")
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"P1 M1 outcome build failed safely: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
