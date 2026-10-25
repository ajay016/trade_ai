"""Run or inspect the one permitted offline P1 recency revision."""

import argparse
import sys
from pathlib import Path

from trading_app.decision_episodes.forecast_recency import CONFIGURATIONS, inspect_revision, run_revision

DATASET = 'data/features/xauusd/market_prediction/icmarkets-xauusd-price-forecast-dev-20261025-01'
PREVIOUS = 'data/research/xauusd/market_prediction/icmarkets-xauusd-price-forecast-research-20261025-01'


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    run = sub.add_parser('run')
    run.add_argument('--dataset', type=Path, default=Path(DATASET))
    run.add_argument('--previous', type=Path, default=Path(PREVIOUS))
    run.add_argument('--research-id', required=True)
    inspect = sub.add_parser('inspect')
    inspect.add_argument('--research', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        r = run_revision(workspace=Path.cwd(), dataset=args.dataset, previous=args.previous, research_id=args.research_id) if args.command == 'run' else inspect_revision(args.research)
        print('primary horizon=60 minutes; development revision, NOT final test')
        print('configuration       rows  accuracy balanced endpoint_MAE Brier    coverage80')
        for n in CONFIGURATIONS:
            s = r['scores']['60'][n]
            print(f"{n:20} {s['rows']:5} {s['accuracy']:.4f}   {s['balanced_accuracy']:.4f}   {s['mae'][0]:.4f}       {s['brier']:.4f}   {s['coverage80'][0]:.4f}")
        b = r['primary_baseline_scores']
        print(f"best baseline endpoint_MAE={min(s['mae'][0] for s in b.values()):.4f} Brier={min(s['brier'] for s in b.values()):.4f}")
        print(f"conclusion={r['conclusion']} nominee={r['nominee']} completed_fits={r['fit_accounting']['completed_fits']}")
        print('final_test_opened=False orders_enabled=False P2_runtime_accessed=False')
        return 0
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, StopIteration) as exc:
        print(f'forecast recency failed safely: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
