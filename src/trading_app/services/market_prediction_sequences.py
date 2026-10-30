"""Build/inspect S1 ordered-candle inputs; this command does not train models."""

import argparse
import json
import sys
from pathlib import Path

from trading_app.decision_episodes.sequence_dataset import build_sequence_dataset, inspect_sequence_dataset, environment_preflight

DATASET = 'data/features/xauusd/market_prediction/icmarkets-xauusd-price-forecast-dev-20261025-01'
AUDIT = 'data/research/xauusd/chart_context_audit/icmarkets-xauusd-chart-context-20261029-01'


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='command', required=True)
    build = sub.add_parser('build')
    build.add_argument('--dataset', type=Path, default=Path(DATASET))
    build.add_argument('--audit', type=Path, default=Path(AUDIT))
    build.add_argument('--dataset-id', required=True)
    inspect = sub.add_parser('inspect')
    inspect.add_argument('--dataset', type=Path, required=True)
    inspect.add_argument('--verify-shards', action='store_true')
    sub.add_parser('preflight')
    args = p.parse_args(argv)
    try:
        if args.command == 'preflight':
            print(json.dumps(environment_preflight(Path.cwd()), indent=2))
            return 0
        if args.command == 'build':
            path = build_sequence_dataset(workspace=Path.cwd(), dataset=args.dataset, audit=args.audit,
                                          dataset_id=args.dataset_id, progress=lambda s: print(s, flush=True))
            r = inspect_sequence_dataset(path)
            print(f'wrote sequence dataset {path}')
        else:
            r = inspect_sequence_dataset(args.dataset, verify_shards=args.verify_shards)
        print(f'status={r["status"]} checkpoints={r["checkpoints"]} rows_dropped={r["rows_dropped"]}')
        for f, c in r['frame_coverage'].items():
            print(f'{f} unique_candles={r["unique_candles"][f]} full_windows={c["full_window"]} partial_windows={c["partial_window"]} unavailable={c["unavailable"]}')
        print('ml_training_performed=False target_payloads_opened=False orders_enabled=False P2_runtime_accessed=False')
        return 0
    except (OSError, ValueError, KeyError, TypeError, StopIteration) as exc:
        print(f'S1 sequence dataset failed safely: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
