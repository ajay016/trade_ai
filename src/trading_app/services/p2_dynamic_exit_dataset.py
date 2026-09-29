"""Build causal dynamic-exit research records from existing local broker archives."""
import json
from pathlib import Path
from trading_app.p2.dynamic_exit_dataset import build

def main():
    try:report=build(Path.cwd())
    except Exception as error:
        from trading_app.services.p2_demo_shadow import safe_code
        from trading_app.p2.storage.diagnostics import record_error
        record_error(Path.cwd()/'data/p2/logs','dynamic_exit_dataset',error)
        print(safe_code(error));return 2
    print(json.dumps({k:report[k] for k in ('status','source_episodes','groups','quality','orders_sent','training_fits')},indent=2))
    print('Report: data/p2/reports/dynamic_exit_dataset/index.html');return 0

if __name__=='__main__':raise SystemExit(main())
