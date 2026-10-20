"""Saved-data tie-invariance report; no MT5, Telegram, fitting or execution."""
import json
from pathlib import Path
from trading_app.p2.exit_ties import build


def main():
    try:
        r=build(Path.cwd())
    except Exception as error:
        from trading_app.services.p2_demo_shadow import safe_code
        print(safe_code(error))
        return 2
    print(json.dumps({k:r[k] for k in ('status','selected_episodes','decision_rows',
        'resolved_labels','censored_labels','previous_resolved_labels_preserved',
        'tied_groups','stages','next_step','orders_sent','training_fits')},indent=2))
    print('Report: data/p2/reports/exit_ties/index.html')
    return 0


if __name__=='__main__':
    raise SystemExit(main())
