"""Finite error vocabulary shared by the Windows package and the web service."""
import json
import subprocess

from .mt5_permissions import PERMISSION_MESSAGES


TERMINAL_FAILURES = frozenset({
    *PERMISSION_MESSAGES,
    'ACCOUNT_TERMINAL_UNAVAILABLE', 'ACCOUNT_TERMINAL_IPC_UNAVAILABLE',
    'ACCOUNT_TERMINAL_EXTERNAL_PYTHON_DISABLED', 'ACCOUNT_TERMINAL_PERMISSION_UNCONFIRMED',
    'ACCOUNT_TERMINAL_GRACEFUL_EXIT_UNCONFIRMED', 'ACCOUNT_TERMINAL_PROBE_TIMEOUT',
    'ACCOUNT_TERMINAL_SESSION_BUSY', 'ACCOUNT_TERMINAL_IDENTITY_MISMATCH',
    'ACCOUNT_TERMINAL_LOGIN_FAILED', 'ACCOUNT_TERMINAL_HAS_OPEN_EXPOSURE',
    'ACCOUNT_TERMINAL_PATH_MISMATCH', 'ACCOUNT_TERMINAL_CONFIG_AMBIGUOUS',
    'ACCOUNT_TERMINAL_START_FAILED', 'ACCOUNT_TERMINAL_START_UNCONFIRMED',
    'ACCOUNT_PORTABLE_START_EXITED', 'ACCOUNT_PORTABLE_START_NOT_CONFIRMED',
    'ACCOUNT_PORTABLE_ENCRYPTED_CONFIG_REQUIRED', 'ACCOUNT_TERMINAL_BUILD_CHANGED',
    'ACCOUNT_EXPOSURE_UNKNOWN', 'ACCOUNT_TRADING_TERMINAL_UNAVAILABLE',
    'ACCOUNT_DESKTOP_UNAVAILABLE', 'ACCOUNT_PROFILE_PATH_REDIRECTED',
    'ACCOUNT_UNTRUSTED_TERMINAL_SIGNATURE', 'ACCOUNT_REDIRECTED_TERMINAL_PATH',
    'ACCOUNT_INVALID_TERMINAL_FILE', 'ACCOUNT_INVALID_CONFIG_PATH',
})
CHECK_FAILURES = TERMINAL_FAILURES | {
    'ACCOUNT_REMOTE_CHECK_FAILED', 'ACCOUNT_REMOTE_CHECK_TIMEOUT',
    'ACCOUNT_OWNER_CLOSE_UNRESOLVED', 'ACCOUNT_OPENING_EQUITY_REQUIRED',
    'P2_REPLAY_NUMBER_INVALID', 'P2_DEMO_ACCOUNT_OR_TERMINAL_INVALID',
    'P2_DEMO_TERMINAL_ALGO_TRADING_OFF', 'P2_MANAGEMENT_UNCONFIRMED',
    'P2_MT5_IDENTITY_MISMATCH', 'P2_MT5_IDENTITY_CHANGED', 'P2_MT5_SYMBOL_UNAVAILABLE',
    'PRODUCT_WORKER_RECONCILIATION_REQUIRED', 'PRODUCT_WAITING_FOR_FIRST_BROKER_QUOTE',
    'PRODUCT_LAUNCH_EXPIRED', 'PRODUCT_LAUNCH_CONFIG_INVALID',
}


def terminal_failure(proc):
    """Return None only for an explicit successful, order-free activation probe."""
    try:
        data = json.loads(proc.stdout)
        code = data['code']
        if not proc.returncode and type(data.get('orders_sent')) is int and data['orders_sent'] == 0:
            if code == 'ACCOUNT_TERMINAL_TRADING_READY':
                return None
            if isinstance(code, str) and code in TERMINAL_FAILURES:
                return code
    except (ValueError, KeyError, TypeError):
        pass
    return 'ACCOUNT_TERMINAL_PROBE_TIMEOUT' if proc.returncode == 54 else 'ACCOUNT_TERMINAL_UNAVAILABLE'


def read_check(cmd, secrets, flags):
    """Forward an exact failure code, never arbitrary stdout or stderr."""
    try:
        proc = subprocess.run(cmd, input=json.dumps(secrets), text=True, capture_output=True,
                              timeout=45, creationflags=flags)
        if proc.returncode:
            code = proc.stdout.strip()
            if code in CHECK_FAILURES:
                return {'status': code}
        else:
            data = json.loads(proc.stdout)
            if isinstance(data, dict) and data.get('status') in (
                    'ACCOUNT_PREPARED_NO_ORDERS', 'ACCOUNT_RECONCILED_START_SEPARATELY'):
                return data
    except subprocess.TimeoutExpired:
        return {'status':'ACCOUNT_REMOTE_CHECK_TIMEOUT'}
    except (ValueError, OSError):
        pass
    return {'status':'ACCOUNT_REMOTE_CHECK_FAILED'}
