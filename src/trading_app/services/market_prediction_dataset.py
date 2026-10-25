"""Build/inspect offline price-prediction data without connecting to MT5."""

import argparse
import json
import sys
from pathlib import Path

from trading_app.decision_episodes.forecast_dataset import build_forecast_dataset, inspect_forecast_dataset

PROTOCOL = 'data/research_protocols/xauusd/decision_episode_build/icmarkets-xauusd-decision-episode-build-v1-20260922-01'
CHART = 'data/features/xauusd/decision_episode_chart/icmarkets-xauusd-decision-chart-v1-20260922-01'
SETUPS = 'data/features/xauusd/decision_episode_setups/icmarkets-xauusd-decision-setups-v1-20260922-01'
LABELS = 'data/normalized/mt5/xauusd/decision_episode_outcomes/icmarkets-xauusd-m1-outcomes-v1-20260927-01'


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    build = sub.add_parser('build')
    for key, default in (('protocol', PROTOCOL), ('chart', CHART), ('setups', SETUPS), ('labels', LABELS)):
        build.add_argument('--' + key, type=Path, default=Path(default))
    build.add_argument('--dataset-id', required=True)
    inspect = sub.add_parser('inspect')
    inspect.add_argument('--dataset', type=Path, required=True)
    inspect.add_argument('--verify-shards', action='store_true')
    inspect.add_argument('--examples', action='store_true')
    args = parser.parse_args(argv)
    try:
        if args.command == 'build':
            path = build_forecast_dataset(workspace=Path.cwd(), protocol_path=args.protocol,
                chart_path=args.chart, setup_path=args.setups, label_path=args.labels,
                dataset_id=args.dataset_id, progress=print)
            print(f'wrote prediction dataset {path}')
            result = inspect_forecast_dataset(path)
        else:
            result = inspect_forecast_dataset(args.dataset, verify_shards=args.verify_shards)
        r, m = result['report'], result['manifest']
        print(f"status={r['status']} checkpoints={r['counts']['checkpoints']} features={len(m['contract']['features'])} folds={len(m['folds'])}")
        for h in m['contract']['horizons_minutes']:
            print(f"horizon={h}m complete={r['counts'].get(f'h{h}:COMPLETE', 0)}")
        print(f"training=False orders=False final_test_assigned=False shard_hashes_verified={result['shard_hashes_verified']}")
        if getattr(args, 'examples', False):
            print(json.dumps(r['first_chronological_examples'], indent=2))
        return 0
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f'prediction dataset failed safely: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
