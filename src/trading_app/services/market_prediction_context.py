"""Build/inspect C2 observed-complete M30/H1 context. No training or trading."""

import argparse
import sys
from pathlib import Path

from trading_app.decision_episodes.context_dataset import build_context_dataset, inspect_context_dataset

DATASET = 'data/features/xauusd/market_prediction/icmarkets-xauusd-price-forecast-dev-20261025-01'
AUDIT = 'data/research/xauusd/chart_context_audit/icmarkets-xauusd-chart-context-20261029-01'


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    build = sub.add_parser('build')
    build.add_argument('--dataset', type=Path, default=Path(DATASET))
    build.add_argument('--audit', type=Path, default=Path(AUDIT))
    build.add_argument('--dataset-id', required=True)
    inspect = sub.add_parser('inspect')
    inspect.add_argument('--dataset', type=Path, required=True)
    inspect.add_argument('--verify-shards', action='store_true')
    args = parser.parse_args(argv)
    try:
        if args.command == 'build':
            path = build_context_dataset(workspace=Path.cwd(), dataset=args.dataset, audit=args.audit,
                     dataset_id=args.dataset_id, progress=lambda s: print(s, flush=True))
            r = inspect_context_dataset(path, verify_shards=True)
            print(f'wrote context dataset {path}')
        else:
            r = inspect_context_dataset(args.dataset, verify_shards=args.verify_shards)
        print(f"checkpoints={r['checkpoints']} additional_columns={r['columns']}")
        for frame, values in r['frames'].items():
            print(f"{frame}: complete_buckets={values['complete_buckets']} gaps_retained={values['gaps_retained']}")
            for field in ('ema20_distance_V', 'ema60_distance_V', 'return_60'):
                f = values['fields'][field]
                print(f"  {field}: strict_available={f['strict_available']} observed_available={f['observed_available']} ({f['observed_fraction']:.2%})")
        print(f"conclusion={r['conclusion']}")
        print('training=False targets_opened=False test_opened=False orders_enabled=False original_features_modified=False')
        return 0
    except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
        print(f'observed context failed safely: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
