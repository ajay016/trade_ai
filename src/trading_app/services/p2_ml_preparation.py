"""Freeze the bounded P2 research protocol and inventory saved metadata offline."""
import json
from pathlib import Path
import re

from trading_app.p2.ml_preparation import prepare


def main():
    try:
        report = prepare(Path.cwd())
    except Exception as error:
        from trading_app.p2.storage.diagnostics import record_error
        record_error(Path.cwd() / 'data/p2/logs', 'ml_preparation', error)
        code = str(error)
        if not re.fullmatch(r'P2_[A-Z0-9_]+', code):
            code = 'P2_ML_PREPARATION_UNAVAILABLE'
        print(code + ': see docs/p2_ml_preparation.md; content-free diagnostics saved in data/p2/logs')
        return 2
    print(json.dumps({k: report[k] for k in ('status', 'protocol_version', 'training_fits',
        'orders_sent', 'missing_evidence', 'conclusion')}, indent=2))
    print(json.dumps(report['inventory']['categories'], indent=2))
    print('Saved: data/p2/reports/ml_preparation/report.json and protocol.json')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
