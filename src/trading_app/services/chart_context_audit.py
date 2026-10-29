"""Offline P1 input-context audit; no new training or MT5 connection."""

import argparse
import sys
from pathlib import Path

from trading_app.decision_episodes.context_audit import audit_context, inspect_audit

DATASET = 'data/features/xauusd/market_prediction/icmarkets-xauusd-price-forecast-dev-20261025-01'


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    run = sub.add_parser('run')
    run.add_argument('--dataset', type=Path, default=Path(DATASET))
    run.add_argument('--audit-id', required=True)
    inspect = sub.add_parser('inspect')
    inspect.add_argument('--audit', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        report = audit_context(workspace=Path.cwd(), dataset=args.dataset, audit_id=args.audit_id, progress=print) if args.command == 'run' else inspect_audit(args.audit)
        print(f"checkpoints={report['checkpoints']} entirely_missing_columns={report['entirely_missing_columns']}/{report['columns']}")
        for name, frame in report['frames'].items():
            print(f"{name}: complete_buckets={frame['unique_complete_buckets']} resets={frame['gap_resets']} longest_contiguous_buckets={frame['maximum_contiguous_buckets']}")
            for field in ('ema20_distance_V', 'ema60_distance_V', 'return_60'):
                counts = frame['fields'][field]
                print(f"  {field}: available={counts['available']} ({counts['availability_fraction_all_checkpoints']:.2%}) requires={counts['required_complete_bars']} complete bars")
        print(f"conclusion={report['conclusion']}")
        print('training=False targets_opened=False test_opened=False orders_enabled=False feature_policy_changed=False')
        return 0
    except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
        print(f'chart context audit failed safely: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
