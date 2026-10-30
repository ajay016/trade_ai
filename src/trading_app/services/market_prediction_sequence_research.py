"""Run or inspect the fixed S2 sequence forecasting experiment, offline only."""

import argparse
import json
import sys
from pathlib import Path

from trading_app.decision_episodes.sequence_research import run_experiment, inspect_experiment, experiment_status
from trading_app.decision_episodes.sequence_models import runtime_smoke


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    run = sub.add_parser('run')
    run.add_argument('--dataset', type=Path, default=Path('data/features/xauusd/market_prediction/icmarkets-xauusd-price-forecast-dev-20261025-01'))
    run.add_argument('--context', type=Path, default=Path('data/features/xauusd/observed_context/icmarkets-xauusd-observed-context-20261030-01'))
    run.add_argument('--sequences', type=Path, default=Path('data/features/xauusd/candle_sequences/icmarkets-xauusd-candle-sequences-20261030-01'))
    run.add_argument('--research-id', required=True)
    inspect = sub.add_parser('inspect')
    inspect.add_argument('--research', type=Path, required=True)
    status = sub.add_parser('status')
    status.add_argument('--research', type=Path, required=True)
    sub.add_parser('smoke')
    args = parser.parse_args(argv)
    try:
        if args.command == 'smoke':
            print(json.dumps(runtime_smoke(), indent=2))
            return 0
        if args.command == 'status':
            print(json.dumps(experiment_status(args.research), indent=2))
            return 0
        if args.command == 'run':
            r = run_experiment(workspace=Path.cwd(), dataset=args.dataset, context=args.context,
                               sequences=args.sequences, research_id=args.research_id, progress=lambda s: print(s, flush=True))
        else:
            r = inspect_experiment(args.research)
        print(r['conclusion'])
        for name, s in r['scores']['60'].items():
            print(f'{name}: rows={s["rows"]} accuracy={s["accuracy"]:.4f} endpoint_MAE={s["mae"][0]:.6f} Brier={s["brier"]:.6f} coverage80={s["coverage80"][0]:.4f}')
        print(f'nominee={r["nominee"]} final_test_opened=False orders_enabled=False')
        return 0
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, TimeoutError) as exc:
        print(f'S2 failed safely: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
