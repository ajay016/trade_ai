"""Read-only MT5 report capture. Importable without Django or the trading engine."""
import argparse
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import subprocess
import uuid
try:
    from .history_clock import CLOCKS, query_window, utc_stamp
except ImportError:  # Standalone collector uses the native MT5 virtual environment.
    from history_clock import CLOCKS, query_window, utc_stamp

ACCOUNT_FIELDS = ('login', 'server', 'currency', 'balance', 'equity', 'profit', 'margin', 'margin_free', 'credit')
POSITION_FIELDS = ('ticket', 'identifier', 'symbol', 'type', 'volume', 'price_open', 'price_current', 'sl', 'tp', 'profit', 'swap', 'time_msc')
DEAL_FIELDS = ('ticket', 'time_msc', 'type', 'entry', 'position_id', 'symbol', 'volume', 'price', 'profit', 'commission', 'swap', 'fee')


class CaptureError(Exception):
    pass


def running_terminal(path):
    """Query only terminal executable paths; never inspect command-line credentials."""
    if os.name != 'nt':
        return False
    result = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command',
        "@(Get-CimInstance Win32_Process -Filter \"name='terminal64.exe'\" | Select-Object -ExpandProperty ExecutablePath) | ConvertTo-Json -Compress"],
        capture_output=True, timeout=15, creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:
        raise CaptureError('TERMINAL_CHECK_FAILED')
    values = json.loads(result.stdout.decode('utf-8-sig').strip() or '[]')
    values = [values] if isinstance(values, str) else values
    return any(p and os.path.normcase(os.path.abspath(p)) == os.path.normcase(str(path)) for p in values)


def identity(account):
    return (account.login, account.server, account.trade_mode, account.currency)


def selected(row, fields):
    # Only allowlisted accounting data leaves the terminal API. Never comments,
    # passwords, account holder names or complete namedtuple dictionaries.
    return {field: getattr(row, field) for field in fields}


def capture(mt5, terminal, start, end, process_check=running_terminal, *, source_clock='utc', portable=False):
    now = datetime.now(timezone.utc)
    if start.tzinfo is None or end.tzinfo is None or not timedelta(0) < end-start <= timedelta(days=31) or end > now:
        raise CaptureError('INVALID_CAPTURE_WINDOW')
    terminal = Path(terminal).resolve()
    if not process_check(terminal):
        raise CaptureError('WAITING_FOR_MT5')
    options={'timeout':10000}
    if portable:options['portable']=True
    if not mt5.initialize(str(terminal), **options):
        raise CaptureError('MT5_CONNECTION_FAILED')
    try:
        info = mt5.terminal_info()
        before = mt5.account_info()
        if info is None or not info.connected or before is None:
            raise CaptureError('MT5_DISCONNECTED')
        if portable and (Path(getattr(info,'path','')).resolve()!=Path(terminal).resolve().parent
                or Path(getattr(info,'data_path','')).resolve()!=Path(terminal).resolve().parent):
            raise CaptureError('TERMINAL_PATH_MISMATCH')
        positions = mt5.positions_get()
        query_start, query_end = query_window(start, end, source_clock)
        deals = mt5.history_deals_get(query_start, query_end)
        after = mt5.account_info()
        if positions is None or deals is None or after is None:
            raise CaptureError('MT5_READ_FAILED')
        if identity(before) != identity(after):
            raise CaptureError('ACCOUNT_CHANGED_DURING_CAPTURE')
        if len(positions) > 1000 or len(deals) > 10000:
            raise CaptureError('CAPTURE_TOO_LARGE_USE_SHORTER_WINDOW')
        modes = {mt5.ACCOUNT_TRADE_MODE_DEMO: 'demo', mt5.ACCOUNT_TRADE_MODE_REAL: 'live'}
        if after.trade_mode not in modes:
            raise CaptureError('UNSUPPORTED_ACCOUNT_MODE')
        account = selected(after, ACCOUNT_FIELDS)
        account['environment'] = modes[after.trade_mode]
        # Broker history endpoints may include the upper boundary; keep a stable
        # half-open UTC interval so adjacent collection windows cannot overlap it.
        try:
            rows = [selected(row, DEAL_FIELDS) for row in deals if start <= utc_stamp(row.time_msc, source_clock) < end]
        except ValueError as exc:
            raise CaptureError('ACCOUNT_HISTORY_CLOCK_AMBIGUOUS') from exc
        data = {'schema': 1, 'collection_id': str(uuid.uuid4()), 'observed_at': datetime.now(timezone.utc).isoformat(),
                'window_start': start.isoformat(), 'window_end': end.isoformat(), 'account': account,
                'positions': [selected(row, POSITION_FIELDS) for row in positions], 'deals': rows}
        if source_clock != 'utc':
            data.update(schema=2, source_clock=source_clock)
        return data
    finally:
        # Disconnects this Python client only; does not close the terminal or trades.
        mt5.shutdown()


def main():
    parser = argparse.ArgumentParser(description='Capture a bounded read-only report from an already running MT5 terminal.')
    parser.add_argument('--terminal-path', required=True)
    parser.add_argument('--days', type=int, default=1)
    parser.add_argument('--start')
    parser.add_argument('--end')
    parser.add_argument('--source-clock', choices=CLOCKS, default='utc')
    parser.add_argument('--portable', action='store_true')
    args = parser.parse_args()
    if not 1 <= args.days <= 31:
        parser.error('--days must be 1–31')
    try:
        import MetaTrader5 as mt5
        if bool(args.start) != bool(args.end):
            raise CaptureError('INVALID_CAPTURE_WINDOW')
        end = datetime.fromisoformat(args.end) if args.end else datetime.now(timezone.utc)
        start = datetime.fromisoformat(args.start) if args.start else end-timedelta(days=args.days)
        data = capture(mt5, args.terminal_path, start, end, source_clock=args.source_clock,portable=args.portable)
        folder = Path(__file__).resolve().parents[2] / 'data/product_platform/broker_reports'
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / ('mt5_' + data['collection_id'] + '.json')
        encoded = json.dumps(data, allow_nan=False, separators=(',', ':'))
        with path.open('x', encoding='utf-8') as stream:
            stream.write(encoded)
        print(json.dumps({'status': 'READ_ONLY_CAPTURED', 'file': str(path), 'deals': len(data['deals']),
                          'positions': len(data['positions']), 'orders_sent': 0}))
    except (CaptureError, ImportError, OSError, ValueError, subprocess.SubprocessError) as exc:
        code = str(exc) if isinstance(exc, CaptureError) else 'CAPTURE_UNAVAILABLE'
        print(json.dumps({'status': code, 'orders_sent': 0}))
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
