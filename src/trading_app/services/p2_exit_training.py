"""Run the twelve fixed offline fit slots, or verify saved results. No orders."""
import argparse
import json
from pathlib import Path
from trading_app.p2.exit_training import build


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=('run','status'))
    args=parser.parse_args(argv)
    try:
        result,cached=build(Path.cwd(),status_only=args.command=='status')
    except Exception as error:
        from trading_app.p2.storage.diagnostics import record_error
        record_error(Path.cwd()/'data/p2/logs','exit_training',error)
        code=str(error)
        print(code if isinstance(error,ValueError) and code.startswith('P2_EXIT_') else 'P2_EXIT_TRAINING_BLOCKED: inspect local diagnostics')
        return 2
    print(json.dumps({k:v for k,v in result.items() if k not in ('comparisons','candidates')},indent=2))
    print('Saved state; no new fits.' if cached else 'Fixed fit slots processed; no trading changes.')
    print('Report: data/p2/reports/exit_training/index.html')
    return 0 if result['status']=='BOUNDED_TRAINING_COMPLETE' else 2


if __name__=='__main__':
    raise SystemExit(main())
