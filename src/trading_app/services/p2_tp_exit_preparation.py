"""Read-only runner-exit research preparation; no trading or model fitting."""
import json
import argparse
from pathlib import Path
import re

from trading_app.p2.tp_exit_preparation import prepare


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--audit-data', action='store_true',
                        help='Verify known saved archive hashes and calendar capacity; no fitting or downloads')
    args = parser.parse_args()
    try:
        report = prepare(Path.cwd(), audit_data=args.audit_data)
    except Exception as error:
        from trading_app.p2.storage.diagnostics import record_error
        record_error(Path.cwd() / 'data/p2/logs', 'tp_exit_preparation', error)
        code = str(error)
        if not re.fullmatch(r'P2_[A-Z0-9_]+', code):
            code = 'P2_EXIT_PREPARATION_UNAVAILABLE'
        print(code + ': see docs/p2_tp_exit_preparation.md; diagnostics in data/p2/logs')
        return 2
    print(json.dumps({key: report[key] for key in (
        'status', 'preparation_status', 'protocol_version', 'training_fits',
        'orders_sent', 'missing_evidence', 'conclusion')}, indent=2))
    print('Saved: data/p2/reports/tp_exit_preparation/index.html and report.json')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
