"""Bounded offline chart-concept forecasting screen. No terminal connection."""

import argparse
import sys
from pathlib import Path

from trading_app.decision_episodes.concept_research import CONFIGURATIONS, inspect, run

DATASET = 'data/features/xauusd/market_prediction/icmarkets-xauusd-price-forecast-dev-20261025-01'
AUDIT = 'data/research/xauusd/chart_context_audit/icmarkets-xauusd-chart-context-20261029-01'


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    runner = sub.add_parser('run')
    runner.add_argument('--dataset', type=Path, default=Path(DATASET))
    runner.add_argument('--audit', type=Path, default=Path(AUDIT))
    runner.add_argument('--research-id', required=True)
    reader = sub.add_parser('inspect')
    reader.add_argument('--research', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        r = (run(workspace=Path.cwd(), dataset=args.dataset, audit=args.audit, research_id=args.research_id,
                 progress=lambda s: print(s, flush=True)) if args.command == 'run' else inspect(args.research))
        print('60-minute primary forecast; DEVELOPMENT only, not final test or trade accuracy')
        print('configuration     rows   accuracy  endpoint_MAE  Brier   coverage80')
        for name in ('ZERO', 'CAL_PRIOR', *CONFIGURATIONS):
            s = r['scores']['60'][name]
            accuracy = '-' if s['accuracy'] is None else f"{s['accuracy']:.4f}"
            brier = '-' if s['brier'] is None else f"{s['brier']:.4f}"
            print(f"{name:17} {s['rows']:6} {accuracy:>8} {s['mae'][0]:13.4f} {brier:>6} {s['coverage80'][0]:10.4f}")
        print(f"conclusion={r['conclusion']} candidates={r['screen_candidates']} completed_fits={r['fit_accounting']['completed_fits']}")
        print('final_test_opened=False orders_enabled=False P2_runtime_accessed=False')
        return 0
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, StopIteration) as exc:
        print(f'concept screen stopped safely: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
