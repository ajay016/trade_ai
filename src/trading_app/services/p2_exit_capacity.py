"""Audit the saved prospective exit snapshot; no MT5, Telegram or training calls."""
import json
from pathlib import Path
from trading_app.p2.exit_capacity import build


def main():
    try:report=build(Path.cwd())
    except Exception as error:
        from trading_app.services.p2_demo_shadow import safe_code
        print(safe_code(error));return 2
    print(json.dumps({k:report[k] for k in ('status','selected_episodes','decision_rows',
        'stages','reasons','orders_sent','training_fits')},indent=2))
    print('Report: data/p2/reports/exit_capacity/index.html')
    return 0


if __name__=='__main__':raise SystemExit(main())
