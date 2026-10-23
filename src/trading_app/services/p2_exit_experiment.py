"""Freeze/verify the next offline exit experiment; no trading or model fitting."""
import argparse
import json
from pathlib import Path
from trading_app.p2.exit_experiment import register, verify, publish


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=('register','status'))
    args=parser.parse_args(argv)
    try:
        root=Path.cwd()
        result=register(root) if args.command=='register' else verify(root)
        if args.command=='status':publish(root,result)
    except Exception as error:
        code=str(error)
        print(code if isinstance(error,ValueError) and code.startswith('P2_EXIT_EXPERIMENT_') else 'P2_EXIT_EXPERIMENT_BLOCKED: inspect saved source/configuration')
        return 2
    print(json.dumps({k:result[k] for k in ('status','registered_at','decisions','stages','max_fits',
        'holdout','ready_for_bounded_training','training_fits','orders_sent','execution_eligible','next_step')},indent=2))
    print('Report: data/p2/reports/exit_experiment/index.html')
    return 0


if __name__=='__main__':
    raise SystemExit(main())
