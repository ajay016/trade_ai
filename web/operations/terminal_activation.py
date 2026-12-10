"""Host-side permission setup for an exact, approved demo account."""
import base64
import json
import logging
import re
from pathlib import Path
import subprocess

from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils import timezone

from .account_supervisor import private_env
from .models import AccountConfiguration, AccountExecutionApproval, TerminalPreparation
from .provisioning import safe_path, template_path


def accepts_vendor_update(account_id):
    allowed = settings.MT5_AUTO_UPDATE_ACCOUNTS
    return '*' in allowed or str(account_id).lower() in allowed


def probe_outcome(result, account_id):
    """Retain bounded diagnostic metadata, never subprocess text or secrets."""
    fallback='ACCOUNT_TERMINAL_PREPARATION_UNCONFIRMED'
    try:
        outcome=json.loads(result.stdout)
        if not isinstance(outcome,dict):raise ValueError
        code=outcome.get('code')
        if not isinstance(code,str) or not re.fullmatch(r'ACCOUNT_[A-Z0-9_]{1,56}',code):raise ValueError
        if result.returncode or code!='ACCOUNT_TERMINAL_TRADING_READY' or type(outcome.get('orders_sent')) is not int or outcome['orders_sent']!=0:
            def bounded(key, pattern):
                value=outcome.get(key)
                return value if isinstance(value,str) and re.fullmatch(pattern,value) else 'unavailable'
            logging.getLogger(__name__).warning('Terminal preparation failed account=%s code=%s type=%s location=%s',
                account_id,code,bounded('failure_type',r'[A-Za-z]{1,50}'),
                bounded('failure_location',r'[a-z_]{1,60}\.py:[0-9]{1,6}'))
            raise ValidationError(code if code!='ACCOUNT_TERMINAL_TRADING_READY' else fallback)
        return code
    except (ValueError,TypeError):
        raise ValidationError(fallback) from None


def prepare_terminal(account_id, manifest, *, recovery=False):
    from .account_configuration import binding, digest, runtime_root
    approval = AccountExecutionApproval.objects.select_related('account__owner', 'actor').get(pk=account_id)
    now = timezone.now()
    account = approval.account
    if (not approval.enabled or approval.expires_at <= now or not account.owner.is_active
            or not approval.actor.is_active or not approval.actor.is_superuser
            or approval.manifest_digest != digest(manifest)
            or approval.settings_digest != manifest['settings_digest']):
        raise ValidationError('ACCOUNT_EXECUTION_APPROVAL_REQUIRED')
    enrollment, slot, _, _ = binding(account, manifest, now)
    if not AccountConfiguration.objects.filter(account=account, state='APPROVED',
            digest=approval.manifest_digest, enrollment_version=enrollment.version).exists():
        raise ValidationError('ACCOUNT_CONFIG_BINDING_INVALID')
    if recovery:
        from .models import AccountRuntimeControl, AccountLease
        if not AccountRuntimeControl.objects.filter(account=account,desired__in=['running','close_only']).exists():
            raise ValidationError('RECOVERY_INTENT_CHANGED')
        if AccountLease.objects.filter(account=account,expires_at__gt=now).exists():
            raise ValidationError('ACCOUNT_LEASE_BUSY')
    prep = TerminalPreparation.objects.select_related('template').get(pk=account_id,slot=slot)
    terminal = safe_path(slot.terminal_path)
    if not terminal.is_relative_to(safe_path(settings.MT5_INSTALL_ROOT)):
        raise ValidationError('ACCOUNT_TERMINAL_OUTSIDE_INSTALL_ROOT')
    workspace = safe_path(runtime_root()/'workspaces')
    workspace.mkdir(parents=True, exist_ok=True)
    payload = dict(account=str(account_id), terminal_path=str(terminal), sha256=prep.template.sha256,
                   workspace=str(workspace), host=str(enrollment.host_id), version=str(enrollment.version),
                   broker=account.broker, server=account.server, fingerprint=account.identity_fingerprint, environment=account.environment,
                   protected_secret=base64.b64encode(bytes(enrollment.protected_secret)).decode(),
                   key=settings.ACCOUNT_FINGERPRINT_KEY, existing_observer=prep.code=='EXISTING_OBSERVER_PREPARED',
                   recovery=recovery)
    if not payload['existing_observer'] and accepts_vendor_update(account_id):
        payload['update_reference'] = str(template_path(prep.template))
    try:
        result = subprocess.run([str(settings.BASE_DIR.parent/'venv/Scripts/python.exe'), '-m',
                                 'operations.trading_terminal_probe'], cwd=settings.BASE_DIR, env=private_env(),
                                input=json.dumps(payload), text=True, capture_output=True, timeout=95,
                                creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    except subprocess.TimeoutExpired:
        # The bounded read-only probe can time out after MT5 has started.
        # Reconcile on the next paced attempt; never infer an invalid setup or send.
        raise ValidationError('ACCOUNT_TERMINAL_PROBE_TIMEOUT') from None
    except (subprocess.SubprocessError,OSError,ValueError):
        raise ValidationError('ACCOUNT_TERMINAL_PREPARATION_UNCONFIRMED') from None
    return probe_outcome(result,account_id)
