"""Customer-facing account health copy; diagnostic codes remain in owner evidence."""

MESSAGES = {
    'ACCOUNT_AUTOMATIC_RECOVERY_BLOCKED': 'Trading is stopped because automatic recovery failed. Choose Resume trading to check the connection and existing trades again. Trading resumes only after the checks pass.',
    'ACCOUNT_READ_ONLY_CHECK_TIMEOUT': 'The account recovery check took too long. The system will retry automatically.',
    'ACCOUNT_CONFIG_CHECK_TIMEOUT': 'The account setup check took too long. The system will retry automatically.',
    'ACCOUNT_TERMINAL_PROBE_TIMEOUT': 'MT5 did not finish its connection check. Recovery will retry automatically.',
    'ACCOUNT_TERMINAL_UPDATE_RECOVERY_UNCONFIRMED': 'MT5 update recovery could not be confirmed. Review the account before resuming.',
    'TERMINAL_PATH_MISMATCH': 'The MT5 connection used the wrong account installation. Review its terminal assignment.',
    'ACCOUNT_TERMINAL_SESSION_BUSY': 'The previous account process is still releasing MT5. Recovery will check again automatically.',
    'PRODUCT_GRANT_UNAVAILABLE': 'The trading service is unavailable. Recovery is required before trading can continue.',
    'ACCOUNT_PORTABLE_START_NOT_CONFIRMED': 'MT5 startup has not been confirmed. The connection needs recovery.',
    'ACCOUNT_TERMINAL_START_UNCONFIRMED': 'MT5 is taking longer than expected to start.',
    'ACCOUNT_TERMINAL_START_FAILED': 'MT5 closed during startup. The system will retry the connection and check existing trades before resuming.',
    'ACCOUNT_PORTABLE_START_EXITED': 'MT5 closed before startup finished. The system will retry the connection and check existing trades before resuming.',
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
    # Current supervisor recovery state outranks a previous worker's failure.
    if state=='Needs attention' and worker_code=='ACCOUNT_AUTOMATIC_RECOVERY_BLOCKED':
        return MESSAGES[worker_code]
    if state=='Waiting for gateway':
        return MESSAGES['WAITING_FOR_GATEWAY_RECOVERY']
    if state=='Waiting for MT5' and (worker_code=='WAITING_FOR_MT5_OBSERVATION' or
                                    code in ('PRODUCT_OBSERVATION_UNAVAILABLE','PRODUCT_OBSERVATION_EXPIRED')):
        return 'Waiting for a fresh MT5 account check. Trading is paused. TradeHum will check again automatically.'
    if state in ('Recovering connection','Waiting for recovery'):
        return 'Automatic recovery is checking the connection and existing trades. Wait for the result; new entries are paused.'
    if code in MESSAGES:
        return MESSAGES[code]
    if state=='Needs attention':
        return 'Trading is stopped and needs a recovery check. Choose Resume trading. If the check fails, use the displayed reason to get help.'
    if state=='Execution paused':
        return 'New entries are paused. Choose Resume trading to check the account and existing trades. An unresolved broker action must be verified before entries resume.'
    return ''
