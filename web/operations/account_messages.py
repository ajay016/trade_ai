"""Customer-facing account health copy; diagnostic codes remain in owner evidence."""

MESSAGES = {
    'ACCOUNT_CONFIG_CHECK_TIMEOUT': 'The account setup check took too long. The system will retry automatically.',
    'ACCOUNT_TERMINAL_PROBE_TIMEOUT': 'MT5 did not finish its connection check. Recovery will retry automatically.',
    'ACCOUNT_TERMINAL_UPDATE_RECOVERY_UNCONFIRMED': 'MT5 update recovery could not be confirmed. Review the account before resuming.',
    'TERMINAL_PATH_MISMATCH': 'The MT5 connection used the wrong account installation. Review its terminal assignment.',
    'ACCOUNT_TERMINAL_SESSION_BUSY': 'The previous account process is still releasing MT5. Recovery will check again automatically.',
    'PRODUCT_GRANT_UNAVAILABLE': 'The trading service is unavailable. Recovery is required before trading can continue.',
    'ACCOUNT_PORTABLE_START_NOT_CONFIRMED': 'MT5 startup has not been confirmed. The connection needs recovery.',
    'ACCOUNT_TERMINAL_START_UNCONFIRMED': 'MT5 is taking longer than expected to start.',
    'ACCOUNT_TERMINAL_IPC_UNAVAILABLE': 'The account cannot connect to MT5 yet.',
    'WAITING_FOR_BROKER_RECOVERY': 'Waiting for MT5 to reconnect. The system will check again automatically.',
    'WAITING_FOR_GATEWAY_RECOVERY': 'Waiting for the trading service to reconnect. The system will check again automatically.',
    'READ_ONLY_RECOVERY_STARTED': 'Checking the account connection and existing trades before resuming.',
    'ACCOUNT_TERMINAL_IDENTITY_MISMATCH': 'The connected MT5 account does not match this registration.',
    'ACCOUNT_TERMINAL_LOGIN_FAILED': 'MT5 login failed. Check the saved login, password and server.',
    'ACCOUNT_TERMINAL_BUILD_CHANGED': 'MT5 updated. Its new installation needs verification before trading can resume.',
    'ACCOUNT_OWNER_CLOSE_UNRESOLVED': 'A previous close request needs verification before trading can resume.',
}


def health_message(state, worker_code, last_error, fresh):
    # An old failed worker file must not override the current startup observation.
    code=(last_error if fresh else None) or worker_code
    if state in ('Listening for signals', 'Disabled'):
        return ''
    if code in MESSAGES:
        return MESSAGES[code]
    return 'Review account status for the next recovery step.' if state in ('Needs attention','Execution paused') else ''
