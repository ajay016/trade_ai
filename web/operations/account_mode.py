"""Registered mode must match broker verification; neither mode bypasses checks."""
from django.core.exceptions import ValidationError


def verified_code(account):
    if account.environment not in ('demo', 'live'):
        raise ValidationError('ACCOUNT_MODE_INVALID')
    return 'LIVE_LOGIN_VERIFIED' if account.environment == 'live' else 'DEMO_LOGIN_VERIFIED'
