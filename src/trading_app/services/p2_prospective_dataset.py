"""Assemble saved prospective market pages offline; no broker calls or training."""
import json
from pathlib import Path
from trading_app.p2.prospective_dataset import build


def main():
    try: report = build(Path.cwd())
    except Exception as error:
        from trading_app.services.p2_demo_shadow import safe_code
        from trading_app.p2.storage.diagnostics import record_error
        record_error(Path.cwd()/'data/p2/logs','prospective_dataset',error)
        print(safe_code(error));return 2
    print(json.dumps({k:report[k] for k in ('status','source_pages','source_ticks','decisions',
        'resolved_labels','censored_labels','episode_statuses','orders_sent','training_fits')},indent=2))
    print('Report: data/p2/reports/prospective_dataset/index.html');return 0


if __name__ == '__main__':raise SystemExit(main())
