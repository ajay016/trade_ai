"""Build independent causal market features and sampled bar/tick alignment offline."""
import json
from pathlib import Path

from trading_app.p2.market_features import build


def main():
    try:
        report = build(Path.cwd())
    except Exception as error:
        from trading_app.services.p2_demo_shadow import safe_code
        from trading_app.p2.storage.diagnostics import record_error
        record_error(Path.cwd()/'data/p2/logs','market_features',error)
        print(safe_code(error))
        return 2
    print(json.dumps({k:report[k] for k in ('status','rows','complete_feature_rows','history_resets',
                                         'sampled_tick_pages','orders_sent','training_fits')},indent=2))
    print(json.dumps(report['alignment']['best'],indent=2))
    print('Saved: data/p2/reports/market_features/index.html')
    return 0


if __name__ == '__main__': raise SystemExit(main())
