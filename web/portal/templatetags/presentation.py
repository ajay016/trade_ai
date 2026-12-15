from decimal import Decimal,InvalidOperation
from datetime import timezone
from django import template
from django.utils.dateparse import parse_datetime

register=template.Library()
from portal.activity_copy import activity_label, activity_guidance
register.filter('activity_label', activity_label)
register.filter('activity_guidance', activity_guidance)

@register.simple_tag
def exness_partner_summary():
    from billing.website_policies import partner_summary
    return partner_summary()


ACCOUNT_ISSUES = {
    'CREDENTIALS_REQUIRED': 'Enter your MT5 login and trading password',
    'REMOTE_VERIFICATION_PENDING': 'Your MT5 login is queued for verification',
    'INITIAL_CONNECTION_REFRESH': 'Preparing a fresh MT5 connection',
    'CREDENTIALS_ENROLLED': 'Credentials saved. Verify your MT5 login to check the connection.',
    'DEMO_LOGIN_CHECKING': 'Checking the MT5 login',
    'LIVE_LOGIN_CHECKING': 'Checking the real MT5 login',
    'LOGIN_UNVERIFIED': 'MT5 login unverified',
    'DEMO_LOGIN_VERIFIED': 'Demo login verified',
    'LIVE_LOGIN_VERIFIED': 'Real MT5 login verified',
    'MT5_SESSION_LOGIN_REQUIRED': 'MT5 could not sign in to its saved session. The new password has not been checked.',
    'BROKER_LOGIN_REJECTED': 'MT5 rejected the sign-in after TradeHum submitted your credentials. MT5 did not identify which detail caused the rejection',
    'BROKER_LOGIN_FAILED': 'MT5 could not complete the login. Check the server connection and try again',
    'MT5_READ_FAILED': 'We couldn’t read your account details. Check your MT5 connection',
    'ACCOUNT_CHANGED': 'The MT5 account changed during verification. Check which account is signed in',
    'WINDOWS_SECRET_UNAVAILABLE': 'We couldn’t access your saved MT5 login. Please contact support',
    'PORTABLE_PATH_MISMATCH': 'We couldn’t confirm your MT5 connection. Please contact support',
    'ENROLLMENT_TIMEOUT': 'MT5 took too long to respond',
    'ENROLLMENT_CHECK_FAILED': 'We couldn’t verify your MT5 login. Please try again',
    'MT5_DISCONNECTED': 'MT5 disconnected during verification',
    'MT5_CONNECTION_FAILED': 'TradeHum could not connect to MT5',
    'VERIFICATION_PAUSED': 'MT5 verification paused',
    'NOT_REAL': 'You selected Real, but MT5 reports a non-real account. Check the account type and use the matching server',
    'INVALID_RESULT': 'MT5 did not confirm the verification result',
    'TERMINAL_BUILD_CHANGED': 'We need to verify the MT5 connection again. Please contact support.',
    'UNTRUSTED_TERMINAL_SIGNATURE': 'We couldn’t confirm the MT5 connection. Please contact support.',
    'REDIRECTED_TERMINAL_PATH': 'Your MT5 connection needs review. Please contact support',
    'INVALID_TERMINAL_FILE': 'Your MT5 connection needs review. Please contact support',
    'INVALID_CONFIG_PATH': 'Your MT5 connection needs review. Please contact support',
    'PORTABLE_INTERACTIVE_AUTH_REQUIRED': 'We need help verifying your MT5 login. Please contact support',
    'PORTABLE_LOGIN_TARGET_MISMATCH': 'The connected MT5 account doesn’t match your saved login',
    'PORTABLE_PASSWORD_STORAGE_ENABLED': 'We couldn’t verify your login securely. Please contact support',
    'PORTABLE_ENCRYPTED_CONFIG_REQUIRED': 'We couldn’t verify your login securely. Please contact support',
    'PORTABLE_DIALOG_UNAVAILABLE': 'MT5 couldn’t find your broker. Check the MT5 server name',
    'PORTABLE_START_EXITED': 'MT5 closed during startup',
    'PORTABLE_START_NOT_CONFIRMED': 'MT5 did not finish starting',
    'IDENTITY_MISMATCH': 'The terminal is signed into a different account',
    'NOT_DEMO': 'You selected Demo, but MT5 reports a non-demo account. Check the account type and use the matching server',
    'SUBSCRIPTION_REQUIRED': 'This customer needs a subscription.',
    'SUBSCRIPTION_EXPIRED': 'The subscription has expired.',
    'CUSTOMER_DISABLED': 'Customer access is disabled.',
    'ACCOUNT_CAPACITY_REQUIRES_REVIEW': 'Review this account against the subscription’s account allowance.',
    'MANAGED_LOGIN_UNVERIFIED': 'Verify this account’s MT5 login and registered account type.',
    'PARTNER_VERIFICATION_REQUIRED': 'TradeHum needs a verified Exness partner match before trading can start.',
    'ORIGINAL_PROFILE_RECOVERY': 'Recover your original profile to resolve an outstanding payment.',
    'ACCOUNT_MODE_MISMATCH': 'MT5 reported a different account type from the registered account.',
    'ACCOUNT_MODE_INVALID': 'Choose a supported Demo or Real account type.',
    'DEMO_ONLY': 'This check supports demo accounts only.',
    'MANAGED_DEMO_LOGIN_UNVERIFIED': 'The managed demo login needs verification.',
    'ACCOUNT_WORKER_UNAVAILABLE': 'We can’t confirm your trading status right now.',
    'ACCOUNT_BROKER_BINDING_CHANGED': 'The account’s broker assignment has changed.',
    'HOST_HEARTBEAT_STALE': 'Waiting for an updated connection check.',
    'PORTABLE_DIRECTORY_UNAVAILABLE': 'MT5 could not complete the broker server lookup.',
    'BROKER_TRADING_PERMISSION_REQUIRED': 'The broker login does not allow automated trading. Check the MT5 trading password and account permissions.',
    'IDENTITY_ALREADY_VERIFIED': 'This MT5 account is already verified on another registration.',
    'BROKER_OBSERVATION_STALE': 'A fresh broker observation is needed.',
    'ACCOUNT_HOST_MISMATCH': 'Your account connection needs review. Please contact support.',
    'EXECUTION_LEASE_REQUIRED': 'Waiting for confirmation that trade management is active.',
    'OWNER_ENTRIES_STOPPED': 'The owner has stopped new entries.',
}


@register.filter
def account_issue_label(code):
    return ACCOUNT_ISSUES.get(code, 'Account access needs review. Please contact support.')


@register.filter
def connection_label(code):
    from operations.mt5_directory import DIRECTORY_ERRORS
    if code in DIRECTORY_ERRORS:
        return 'The broker connection could not be completed on this attempt.'
    return ACCOUNT_ISSUES.get(code, 'The connection needs review. Contact support if this continues.')


@register.filter
def owner_connection_label(code):
    from operations.mt5_directory import DIRECTORY_ERRORS
    return DIRECTORY_ERRORS.get(code) or connection_label(code)


@register.filter
def precise_number(value):
    """Readable broker prices/volumes without rounding their meaningful precision."""
    try:
        number=Decimal(str(value))
        if not number.is_finite():return '—'
        if not number:return '0'
        result=format(number,'f')
        return result.rstrip('0').rstrip('.') if '.' in result else result
    except (InvalidOperation,ValueError,TypeError):return value


@register.filter
def money(value):
    try:return f'{Decimal(str(value)):,.2f}'
    except (InvalidOperation,ValueError,TypeError):return value


@register.filter
def utcstamp(value):
    try:
        dt=parse_datetime(value) if isinstance(value,str) else value
        return dt.astimezone(timezone.utc).strftime('%d %b %Y · %H:%M:%S') if dt else '—'
    except (ValueError,TypeError,AttributeError):return value


@register.simple_tag
def row_number(paging, index):
    """Display position in the filtered/sorted table, never a record identity."""
    start=paging.get('start',1) if isinstance(paging,dict) else 1
    return max(1,int(start or 1))+int(index)


@register.simple_tag
def admin_row_number(changelist,index):
    return (changelist.page_num-1)*changelist.list_per_page+int(index)+1


@register.simple_tag
def request_uuid():
    from uuid import uuid4
    return str(uuid4())
