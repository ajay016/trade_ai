"""Run or read the immutable four-fit offline experiment; never starts trading."""
import json
from pathlib import Path
from trading_app.p2.exit_baselines import build


def main():
    try:
        report, cached = build(Path.cwd())
    except Exception as error:
        from trading_app.services.p2_demo_shadow import safe_code
        from trading_app.p2.storage.diagnostics import record_error
        record_error(Path.cwd() / 'data/p2/logs', 'exit_baselines', error)
        print(safe_code(error)); return 2
    print(json.dumps({k: report[k] for k in ('status', 'selected', 'training_fits',
        'source_decisions', 'source_episodes', 'replay', 'conclusion', 'orders_sent')}, indent=2))
    print('Cached result; no new fits.' if cached else 'Four fits completed; no trading changes.')
    print('Report: data/p2/reports/exit_baselines/index.html')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
