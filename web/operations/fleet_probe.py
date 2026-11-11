"""One isolated observation process. No trading engine, login or order API calls."""
import hashlib
import hmac
import json
import os
from pathlib import Path
import sys


def probe(mt5, job, key, process_check):
    terminal = Path(job['terminal_path']).resolve()
    if not process_check(terminal):
        return {'status':'WAITING_FOR_MT5', 'orders_sent':0}
    options={'timeout':10000}
    if job.get('portable'):options['portable']=True
    if not mt5.initialize(str(terminal), **options):
        return {'status':'MT5_CONNECTION_FAILED', 'orders_sent':0}
    try:
        info, before = mt5.terminal_info(), mt5.account_info()
        if info is None or not info.connected or before is None:
            return {'status':'MT5_DISCONNECTED', 'orders_sent':0}
        if job.get('portable') and (Path(getattr(info,'path','')).resolve()!=terminal.parent
                or Path(getattr(info,'data_path','')).resolve()!=terminal.parent):
            return {'status':'TERMINAL_PATH_MISMATCH','orders_sent':0}
        if job.get('environment','demo') not in ('demo','live') or before.trade_mode != (2 if job.get('environment','demo')=='live' else 0):
            return {'status':'ACCOUNT_MODE_MISMATCH', 'orders_sent':0}
        identity = json.dumps([job['broker'].strip().casefold(), before.server.strip().casefold(), str(int(before.login))])
        digest = hmac.new(key.encode(), identity.encode(), hashlib.sha256).hexdigest()
        if before.server.casefold() != job['server'].casefold() or not hmac.compare_digest(digest, job['fingerprint']):
            return {'status':'IDENTITY_MISMATCH', 'orders_sent':0}
        positions, pending, after = mt5.positions_get(), mt5.orders_get(), mt5.account_info()
        if positions is None or pending is None or after is None:
            return {'status':'MT5_READ_FAILED', 'orders_sent':0}
        if (before.login, before.server, before.trade_mode) != (after.login, after.server, after.trade_mode):
            return {'status':'ACCOUNT_CHANGED', 'orders_sent':0}
        return {'status':'READ_ONLY_READY', 'snapshot':{'positions':len(positions), 'pending':len(pending)}, 'orders_sent':0}
    finally:
        mt5.shutdown()  # Disconnect this IPC client, not the terminal or positions.


def main():
    try:
        data = json.loads(sys.stdin.read(8192))
        job = data['job']
        if job['mode'] == 'simulation':
            mode = job.get('fixture_mode', 'ok')
            if mode == 'crash':
                os._exit(7)
            if mode == 'hang':
                import time
                time.sleep(30)
            result = {'status':'READ_ONLY_READY', 'snapshot':{'positions':0,'pending':0}, 'orders_sent':0}
        elif job['mode'] == 'mt5_readonly' and len(data['key']) >= 32:
            import MetaTrader5 as mt5
            sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
            from reporting.mt5_source import running_terminal, CaptureError
            try:
                result = probe(mt5, job, data['key'], running_terminal)
            except CaptureError:
                result = {'status':'TERMINAL_CHECK_FAILED', 'orders_sent':0}
        else:
            result = {'status':'INVALID_RESULT', 'orders_sent':0}
    except Exception:
        # Never send raw native exceptions, account numbers or environment values
        # to the process log; the parent stores bounded incident codes only.
        result = {'status':'WORKER_CRASH', 'orders_sent':0}
    print(json.dumps(result))


if __name__ == '__main__':
    main()
