"""Frozen offline forecasting experiment. Never connects to MT5 or sends orders."""

import argparse
import sys
from pathlib import Path

from trading_app.decision_episodes.forecast_research import inspect_research, run_research

DEFAULT_DATASET = 'data/features/xauusd/market_prediction/icmarkets-xauusd-price-forecast-dev-20261025-01'


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='command', required=True)
    run = sub.add_parser('run')
    run.add_argument('--dataset', type=Path, default=Path(DEFAULT_DATASET))
    run.add_argument('--research-id', required=True)
    inspect = sub.add_parser('inspect')
    inspect.add_argument('--research', type=Path, required=True)
    args = p.parse_args(argv)
    try:
        if args.command == 'run':
            r = run_research(workspace=Path.cwd(), dataset=args.dataset, research_id=args.research_id)
        else:
            r = inspect_research(args.research)
        print('primary horizon=60 minutes; development validation, NOT final test')
        print('configuration              rows  accuracy  endpoint_MAE  Brier    coverage80')
        for name, s in r['scores']['60'].items():
            print(f"{name:26} {s['rows']:5} {s['accuracy']:.4f}    {s['mae'][0]:.4f}       {s['brier']:.4f}   {s['coverage80'][0]:.4f}")
        print(f"conclusion={r['conclusion']} nominee={r['nominee']} completed_fits={r['fit_accounting']['completed_fits']}")
        print('final_test_opened=False orders_enabled=False P2_runtime_accessed=False')
        return 0
    except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
        print(f'forecast research failed safely: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
