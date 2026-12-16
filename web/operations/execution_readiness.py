"""Read-only explanations for activation gates. Never enable a service here."""
from django.conf import settings


def disabled_services():
    return [f'WEB_{name}' for name in ('WORKER_GATEWAY_ENABLED', 'NATIVE_GRANTS_ENABLED', 'LIVE_SIGNALS_ENABLED')
            if not getattr(settings, name)]


def activation_issue(code, *, owner):
    """Only give the owner allowlisted configuration names, never raw exceptions or values."""
    if code == 'execution_disabled':
        if owner:
            return ('Trading activation is disabled',
                    'The web service has disabled ' + ', '.join(disabled_services()) +
                    '. Check the gateway and approved broker policy before enabling execution. '
                    'MT5 login checks and reports run separately.')
        return ('Trading activation is temporarily unavailable',
                'Trading is paused by TradeHum. You do not need to change your MT5 password. '
                'Try again later or contact support.')
    if code == 'policy_missing':
        return ('Trading setup is incomplete',
                'No approved trading policy matches this account on the assigned server. Review the broker preset.'
                if owner else 'TradeHum needs to finish the trading setup for this account. Please contact support.')
    if code == 'execution_offline':
        return ('Trading connection unavailable',
                'Check the assigned server’s heartbeat under Windows hosting before trying again.'
                if owner else 'We cannot reach the trading service. Try again shortly or contact support.')
    return None


def remote_activation_issue(account, *, owner):
    """Mirror the activation checks that can be checked without contacting MT5."""
    from django.core.exceptions import ValidationError
    from .automation import preset_for
    if disabled_services():
        return activation_issue('execution_disabled', owner=owner)
    try:
        preset_for(account)
    except ValidationError as exc:
        return activation_issue(getattr(exc, 'code', None), owner=owner)
    return None
