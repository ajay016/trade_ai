"""Presentation only: recovery authorization and broker checks stay in services."""
from operations.mt5_permissions import PERMISSION_MESSAGES
from operations.worker_diagnostics import CHECK_FAILURES, TERMINAL_FAILURES

def recovery_feedback(code):
    ok = code == 'ACCOUNT_RECONCILED_START_SEPARATELY'
    messages = {
        'ACCOUNT_CLOSE_RECOVERY_EVIDENCE_REQUIRED': ('TradeHum could not verify the history of close requests.', 'Trading remains off. Contact support to review the account history before retrying.'),
        'ACCOUNT_OWNER_CLOSE_UNRESOLVED': ('A previous close request is unresolved.', 'Check your open positions and contact support before resuming trading.'),
        'ACCOUNT_TERMINAL_HAS_OPEN_EXPOSURE': ('MT5 needs to restart, but positions or orders are open.', 'TradeHum left them unchanged. Review the account with support.'),
        'ACCOUNT_TERMINAL_SESSION_BUSY': ('Another MT5 check is in progress.', 'Wait for it to finish, then try again.'),
        'ACCOUNT_TERMINAL_EXTERNAL_PYTHON_DISABLED': ('MT5 is blocking automated access.', 'Trading remains off. Contact support to review the MT5 permissions.'),
        'ACCOUNT_TERMINAL_IDENTITY_MISMATCH': ('MT5 returned a different account.', 'Trading remains off. Contact support to review the connection.'),
        'ACCOUNT_TERMINAL_LOGIN_FAILED': ('MT5 could not sign in during startup.', 'Open the connection details to check the latest login result.'),
        'ACCOUNT_REMOTE_CHECK_TIMEOUT': ('The MT5 check timed out.', 'Trading remains off. Check the connection status before trying again.'),
        'PRODUCT_WAITING_FOR_FIRST_BROKER_QUOTE': ('MT5 has not received a quote yet.', 'Wait for a new quote before trying again.'),
        'ACCOUNT_OPENING_EQUITY_REQUIRED': ('This account’s margin limit depends on its opening equity.', 'Its current equity is zero. Contact support to review the account setup.'),
        'P2_REPLAY_NUMBER_INVALID': ('TradeHum could not validate a numeric value during the account check.', 'Contact support with the account label so they can review the failed check.'),
        **PERMISSION_MESSAGES,
        'ACCOUNT_EXECUTION_APPROVAL_REQUIRED': ('Trading permission needs review.', 'Open Accounts to see whether permission has expired or been withdrawn. Expired permission can be renewed from an activated account card.'),
        'ACCOUNT_CONFIG_BINDING_INVALID': ('The saved connection no longer matches this account.', 'Ask the administrator to review the account connection before resuming. No risk settings were changed.'),
        'ACCOUNT_RECONCILED_START_SEPARATELY': ('Recovery check passed.', 'Return to Trading controls and request Start. This check did not start trading or send orders.'),
        'PRODUCT_GRANT_UNAVAILABLE': ('The trading service could not be reached.', 'Please contact support if trading does not resume.'),
        'ACCOUNT_PORTABLE_START_NOT_CONFIRMED': ('MT5 startup could not be confirmed.', 'Check your MT5 connection. If the problem persists, contact support.'),
        'ACCOUNT_LEASE_BUSY': ('This account is still active.', 'Wait for trading to stop before requesting another check.'),
        'ACCOUNT_PROCESS_ACTIVE': ('Trading is still active on this account.', 'Use Trading controls to check its status before requesting recovery.'),
        'ACCOUNT_PREPARATION_BUSY': ('An account check is already in progress.', 'Wait for that check to finish before trying again.'),
        'CONFIGURATION_CHANGED': ('The saved account configuration could not be verified.', 'The account has not recovered. Review its approved configuration before trying again.'),
        'APPROVAL_REQUIRED': ('An approved account configuration is required.', 'The account has not recovered. Review the account setup before trying again.'),
        'P2_DEMO_TERMINAL_ALGO_TRADING_OFF': ('Automated trading is disabled in MT5.', 'Check your MT5 trading permissions before trying again.'),
        'P2_DEMO_ACCOUNT_OR_TERMINAL_INVALID': ('The MT5 account did not pass the trading-readiness check.', 'Review the account connection, account type and MT5 trading permissions before trying again.'),
    }
    fallback = ('Recovery check did not pass.', 'Contact support with your account label so they can review the failed check.')
    if code in TERMINAL_FAILURES:
        fallback = ('TradeHum could not prepare MT5 for automated trading.', 'Trading remains off. Check your connection status. If this continues, contact support.')
    elif code in CHECK_FAILURES or code in ('ACCOUNT_RECONCILIATION_BLOCKED', 'ACCOUNT_REMOTE_HOST_UNAVAILABLE', 'ACCOUNT_PREPARE_FAILED_CHECK_TERMINAL'):
        fallback = ('TradeHum could not verify the trading state in MT5.', 'Trading remains off. Review your connection and try again once it is available.')
    message, hint = messages.get(code, fallback)
    import re
    diagnostic = code if isinstance(code,str) and re.fullmatch(r'[A-Z][A-Z0-9_]{1,79}',code) else 'ACCOUNT_RECOVERY_CHECK_FAILED'
    return dict(ok=ok,message=message,hint=hint,diagnostic=diagnostic)
