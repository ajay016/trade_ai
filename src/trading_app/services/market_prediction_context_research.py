"""Run/inspect the single C3 paired forecasting comparison; no trading access."""

import argparse
import sys
from pathlib import Path

from trading_app.decision_episodes.context_research import run_comparison, inspect_comparison

DATASET = 'data/features/xauusd/market_prediction/icmarkets-xauusd-price-forecast-dev-20261025-01'
CONTEXT = 'data/features/xauusd/observed_context/icmarkets-xauusd-observed-context-20261030-01'
PREVIOUS = 'data/research/xauusd/market_prediction/icmarkets-xauusd-price-forecast-research-20261025-01'


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    run = sub.add_parser('run')
    run.add_argument('--dataset', type=Path, default=Path(DATASET))
    run.add_argument('--context', type=Path, default=Path(CONTEXT))
    run.add_argument('--previous', type=Path, default=Path(PREVIOUS))
    run.add_argument('--research-id', required=True)
    inspect = sub.add_parser('inspect')
    inspect.add_argument('--research', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        r = run_comparison(workspace=Path.cwd(), dataset=args.dataset, context=args.context,
                           previous=args.previous, research_id=args.research_id,
                           progress=lambda s: print(s, flush=True)) if args.command == 'run' else inspect_comparison(args.research)
        print('Primary horizon=60 minutes; reused DEVELOPMENT validation, NOT final test')
        print('configuration        rows  accuracy balanced endpoint_MAE Brier    coverage80')
        for name in ('ZERO', 'FAIR', 'CAL_PRIOR', 'TREE_GRAPH', 'TREE_GRAPH_CONTEXT'):
            s = r['scores']['60'][name]
            print(f"{name:20} {s['rows']:5} {s['accuracy']:.4f}   {s['balanced_accuracy']:.4f}   {s['mae'][0]:.4f}       {s['brier']:.4f}   {s['coverage80'][0]:.4f}")
        d = r['context_vs_control']['60']
        print(f"context_vs_control endpoint_MAE_improvement={d['endpoint_mae_improvement_fraction']:.2%} accuracy_change_pp={d['accuracy_change_percentage_points']:.3f}")
        print(f"conclusion={r['conclusion']} nominee={r['nominee']} completed_fits={r['fit_accounting']['completed_fits']}")
        print('final_test_opened=False orders_enabled=False P2_runtime_accessed=False')
        return 0
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, StopIteration) as exc:
        print(f'C3 forecast comparison failed safely: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
