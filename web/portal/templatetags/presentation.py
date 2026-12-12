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
    'CREDENTIALS_ENROLLED': 'Credentials saved. Verify your MT5 login to check the connection.',
    'DEMO_LOGIN_CHECKING': 'Checking the MT5 login',
    'LIVE_LOGIN_CHECKING': 'Checking the real MT5 login',
    'LOGIN_UNVERIFIED': 'MT5 login unverified',
    'DEMO_LOGIN_VERIFIED': 'Demo login verified',
    'LIVE_LOGIN_VERIFIED': 'Real MT5 login verified',
    'MT5_SESSION_LOGIN_REQUIRED': 'MT5 could not sign in to its saved session. The new password has not been checked.',
    'BROKER_LOGIN_REJECTED': 'MT5 rejected the sign-in after TradeHum submitted your credentials. MT5 did not identify which detail caused the rejection',
    'BROKER_LOGIN_FAILED': 'MT5 could not complete the login. Check the server connection and try again',
    'MT5_READ_FAILED': 'The terminal could not read the account. Check that MT5 is connected',
    'ACCOUNT_CHANGED': 'The MT5 account changed during verification. Check which account is signed in',
    'WINDOWS_SECRET_UNAVAILABLE': 'The assigned Windows host could not open the saved credentials',
    'PORTABLE_PATH_MISMATCH': 'The connected terminal uses a different folder from the assigned terminal',
    'ENROLLMENT_TIMEOUT': 'The terminal took too long to respond',
    'ENROLLMENT_CHECK_FAILED': 'The verification service could not read the terminal',
    'MT5_DISCONNECTED': 'The terminal disconnected during verification',
    'MT5_CONNECTION_FAILED': 'TradeHum could not connect to the MT5 terminal',
    'NOT_REAL': 'You selected Real, but MT5 reports a non-real account. Check the account type and use the matching server',
    'INVALID_RESULT': 'The terminal returned an incomplete verification result',
    'TERMINAL_BUILD_CHANGED': 'MT5 was updated. Ask the administrator to review the terminal version.',
    'UNTRUSTED_TERMINAL_SIGNATURE': 'The administrator needs to verify the installed MT5 program.',
    'REDIRECTED_TERMINAL_PATH': 'The assigned MT5 folder needs administrator review',
    'INVALID_TERMINAL_FILE': 'The assigned MT5 program needs administrator review',
    'INVALID_CONFIG_PATH': 'The MT5 startup configuration needs administrator review',
    'PORTABLE_INTERACTIVE_AUTH_REQUIRED': 'The terminal needs an interactive login check',
    'PORTABLE_LOGIN_TARGET_MISMATCH': 'The terminal is asking for a different account',
    'PORTABLE_PASSWORD_STORAGE_ENABLED': 'The administrator needs to check how the terminal stores passwords',
    'PORTABLE_ENCRYPTED_CONFIG_REQUIRED': 'The terminal could not load its secure login settings',
    'PORTABLE_DIALOG_UNAVAILABLE': 'The terminal did not open its broker selection dialog',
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
    'ACCOUNT_WORKER_UNAVAILABLE': 'The account worker is unavailable.',
    'ACCOUNT_BROKER_BINDING_CHANGED': 'The account’s broker assignment has changed.',
    'HOST_HEARTBEAT_STALE': 'The host needs a fresh status report.',
    'PORTABLE_DIRECTORY_UNAVAILABLE': 'MT5 could not complete the broker server lookup.',
    'BROKER_TRADING_PERMISSION_REQUIRED': 'The broker login does not allow automated trading. Check the MT5 trading password and account permissions.',
    'IDENTITY_ALREADY_VERIFIED': 'This MT5 account is already verified on another registration.',
    'BROKER_OBSERVATION_STALE': 'A fresh broker observation is needed.',
    'ACCOUNT_HOST_MISMATCH': 'The assigned host does not match this account.',
    'EXECUTION_LEASE_REQUIRED': 'This check requires a current execution lease from the account worker.',
    'OWNER_ENTRIES_STOPPED': 'The owner has stopped new entries.',
}


@register.filter
def account_issue_label(code):
    return ACCOUNT_ISSUES.get(code, code)


@register.filter
def connection_label(code):
    return ACCOUNT_ISSUES.get(code, 'The connection needs review. Contact support if this continues.')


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
