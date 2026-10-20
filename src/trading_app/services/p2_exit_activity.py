"""Build the frozen activity-split and censor report from saved files only."""
import json
from pathlib import Path

from trading_app.p2.exit_activity import build


def main():
    try:
        report=build(Path.cwd())
    except Exception as error:
        from trading_app.services.p2_demo_shadow import safe_code
        print(safe_code(error));return 2
    print(json.dumps({k:report[k] for k in ('status','selected_episodes','decision_rows',
          'partition_boundaries_utc','stages','source_coverage','censor_diagnosis','next_step',
          'orders_sent','training_fits')},indent=2))
    print('Report: data/p2/reports/exit_activity/index.html')
    return 0


if __name__=='__main__':
    raise SystemExit(main())
