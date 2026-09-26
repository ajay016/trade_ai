"""Collect one year-request of independent Exness M1 data; never send orders."""
import argparse
from datetime import timedelta
import json
from pathlib import Path

from trading_app.p2.market_bar_extension import collect
from trading_app.services.p2_independent_history import BrokerHistory


class BarSource(BrokerHistory):
    def read_bars(self, start, end):
        self.source.check_identity()
        module = self.source.module
        if getattr(module.terminal_info(), 'connected', False) is not True:
            raise ValueError('P2_HISTORY_TERMINAL_DISCONNECTED')
        rows = module.copy_rates_range(self.source.settings.broker_symbol, module.TIMEFRAME_M1,
                                      start, end - timedelta(seconds=1))
        self.source.check_identity()
        return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--terminal-path', required=True)
    parser.add_argument('--retry-failed', action='store_true', help='Retry failed acquisition with original dates; preserve failure history')
    args = parser.parse_args()
    root = Path.cwd()
    try:
        result = collect(root, BarSource(root, args.terminal_path), retry_failed=args.retry_failed)
        print(json.dumps(result, indent=2))
        return 2 if result['state'] == 'FAILED' else 0
    except Exception as error:
        from trading_app.services.p2_demo_shadow import safe_code
        from trading_app.p2.storage.diagnostics import record_error
        record_error(root / 'data/p2/logs', 'market_bar_extension', error)
        print(safe_code(error))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
