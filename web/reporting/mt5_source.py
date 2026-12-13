"""Read-only MT5 report capture. Importable without Django or the trading engine."""
import argparse
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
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


def terminal_paths():
    """Read only matching image paths. A nested PowerShell/WMI query could outlive the probe."""
    if os.name != 'nt':
        raise CaptureError('TERMINAL_CHECK_FAILED')
    import ctypes as c
    from ctypes import wintypes as w

    class ProcessEntry(c.Structure):
        _fields_ = [
            ('size', w.DWORD), ('usage', w.DWORD), ('pid', w.DWORD),
            ('heap', c.c_size_t), ('module', w.DWORD), ('threads', w.DWORD),
            ('parent', w.DWORD), ('priority', w.LONG), ('flags', w.DWORD),
            ('name', w.WCHAR * 260),
        ]

    api = c.WinDLL('kernel32', use_last_error=True)
    api.CreateToolhelp32Snapshot.argtypes = [w.DWORD, w.DWORD]
    api.CreateToolhelp32Snapshot.restype = w.HANDLE
    for read in (api.Process32FirstW, api.Process32NextW):
        read.argtypes = [w.HANDLE, c.POINTER(ProcessEntry)]
        read.restype = w.BOOL
    api.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]
    api.OpenProcess.restype = w.HANDLE
    api.QueryFullProcessImageNameW.argtypes = [w.HANDLE, w.DWORD, w.LPWSTR, c.POINTER(w.DWORD)]
    api.QueryFullProcessImageNameW.restype = w.BOOL
    api.CloseHandle.argtypes = [w.HANDLE]
    snapshot = api.CreateToolhelp32Snapshot(0x2, 0)  # TH32CS_SNAPPROCESS
    if snapshot == w.HANDLE(-1).value:
        raise CaptureError('TERMINAL_CHECK_FAILED')
    paths, complete = [], True
    try:
        entry = ProcessEntry(size=c.sizeof(ProcessEntry))
        more = api.Process32FirstW(snapshot, c.byref(entry))
        while more:
            if entry.name.casefold() == 'terminal64.exe':
                handle = api.OpenProcess(0x1000, False, entry.pid)  # PROCESS_QUERY_LIMITED_INFORMATION
                if handle:
                    try:
                        image = c.create_unicode_buffer(32768)
                        size = w.DWORD(len(image))
                        if api.QueryFullProcessImageNameW(handle, 0, image, c.byref(size)):
                            paths.append(image.value)
                        else:
                            complete = False
                    finally:
                        api.CloseHandle(handle)
                else:
                    complete = False
            more = api.Process32NextW(snapshot, c.byref(entry))
        if c.get_last_error() != 18:  # ERROR_NO_MORE_FILES
            raise CaptureError('TERMINAL_CHECK_FAILED')
    finally:
        api.CloseHandle(snapshot)
    return paths, complete


def running_terminal(path):
    """Require the exact assigned executable, even when other MT5 instances are running."""
    if os.name != 'nt':
        return False
    target = os.path.normcase(os.path.abspath(path))
    paths, complete = terminal_paths()
    if any(os.path.normcase(os.path.abspath(image)) == target for image in paths):
        return True
    # An inaccessible terminal cannot be treated as proof it is safe to start a second copy.
    if not complete:
        raise CaptureError('TERMINAL_CHECK_FAILED')
    return False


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
    except (CaptureError, ImportError, OSError, ValueError) as exc:
        code = str(exc) if isinstance(exc, CaptureError) else 'CAPTURE_UNAVAILABLE'
        print(json.dumps({'status': code, 'orders_sent': 0}))
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
