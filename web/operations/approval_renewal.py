"""Extend an explicitly delegated approval under the existing account and key binding."""
from copy import deepcopy
from datetime import datetime, timedelta

from billing.services import owner_plan_exempt
from . import account_configuration as config
from .models import AccountConfiguration, ConfigurationEvent, TerminalPreparation


def renew_bound_approval(account, approval, actor, now, *, owner_maintenance=False, worker_id=None):
    """Under the account lock, reissue the exact approved manifest with a bounded deadline."""
    from django.core.exceptions import ValidationError
    from worker_gateway.models import Credential
    from .entry_access import subscription_access
    if not approval:
        return
    if owner_maintenance and not owner_plan_exempt(account.owner):
        return
    horizon = now + timedelta(days=1) if owner_maintenance else now
    if approval.expires_at > horizon:
        return
    if (not approval.enabled or not approval.actor.is_active or not approval.actor.is_superuser
            or not subscription_access(account, at=now)['eligible']):
        raise ValidationError('ACCOUNT_EXECUTION_APPROVAL_REQUIRED')
    row = AccountConfiguration.objects.filter(account=account, state='APPROVED',
                                               digest=approval.manifest_digest).first()
    if (not row or config.digest(row.manifest) != row.digest or row.actor_id != approval.actor_id
            or row.enrollment_version != approval.enrollment_version
            or row.account_key != approval.account_key
            or row.manifest.get('settings_digest') != approval.settings_digest):
        raise ValidationError('CONFIGURATION_CHANGED')
    try:
        if datetime.fromisoformat(row.manifest['expires_at']) != approval.expires_at:
            raise ValueError
    except (KeyError,TypeError,ValueError):
        raise ValidationError('CONFIGURATION_CHANGED') from None
    key = Credential.objects.filter(pk=row.manifest.get('key_id'), active=True, worker__active=True).first()
    if worker_id is not None and (not key or str(key.worker_id) != str(worker_id)):
        raise ValidationError('ACCOUNT_CREDENTIAL_BINDING_CHANGED')
    if not key or key.expires_at <= now + timedelta(minutes=5):
        raise ValidationError('The secure worker connection has also expired. An administrator must renew the account connection before resuming.')
    manifest = deepcopy(row.manifest)
    expiry = min(key.expires_at, now + timedelta(days=7))
    if expiry <= approval.expires_at:
        return
    manifest['expires_at'] = expiry.isoformat()
    enrollment, slot, _, _ = config.binding(account, manifest, now)
    if (enrollment.version != approval.enrollment_version or slot.pk != approval.slot_id
            or manifest['binding']['terminal_path'] != approval.terminal_path
            or manifest['binding']['identity_fingerprint'] != approval.identity_fingerprint):
        raise ValidationError('ACCOUNT_CONFIG_BINDING_INVALID')
    successor = AccountConfiguration.objects.create(account=account, actor=row.actor, manifest=manifest,
        digest=config.digest(manifest), enrollment_version=row.enrollment_version, state='APPROVED',
        prepared_at=row.prepared_at, account_key=row.account_key, recovery_result=row.recovery_result,
        renewal_preset=row.renewal_preset, renewal_policy_digest=row.renewal_policy_digest,
        code='ACCOUNT_PERMISSION_RENEWED')
    if approval.expires_at <= now:
        from .live_signals import retire_expired_permission_deliveries
        retire_expired_permission_deliveries(account.pk, at=now)
    config.write_manifest(successor, f'{account.pk}.{successor.digest}.json')
    approval.manifest_digest = successor.digest
    approval.expires_at = expiry
    approval.save(update_fields=['manifest_digest', 'expires_at'])
    row.state = 'SUPERSEDED'
    row.save(update_fields=['state'])
    ConfigurationEvent.objects.create(configuration=successor, actor=actor,
                                      action='renew' if owner_maintenance else 'resume_renew', code=successor.code)


def renew_if_delegated(account, approval, worker_id, now):
    # The caller holds the account lock and has validated the existing worker epoch.
    if not approval.enabled or account.environment not in ('demo','live') or not now < approval.expires_at <= now + timedelta(days=1):
        return
    if owner_plan_exempt(account.owner):
        return renew_bound_approval(account, approval, approval.actor, now, owner_maintenance=True, worker_id=worker_id)
    row = AccountConfiguration.objects.select_related('renewal_preset__actor').filter(
        account=account, state='APPROVED', digest=approval.manifest_digest).first()
    if not row or not row.renewal_preset_id:
        return
    preset = row.renewal_preset
    if (not preset.renew_while_active or not preset.actor.is_active or not preset.actor.is_superuser
            or preset.actor_id != approval.actor_id or row.actor_id != approval.actor_id
            or row.enrollment_version != approval.enrollment_version
            or config.digest(row.manifest) != row.digest or config.digest(preset.policy) != row.renewal_policy_digest
            or not TerminalPreparation.objects.filter(account=account, template=preset.template, slot=approval.slot).exists()):
        return
    _, _, key, _ = config.binding(account, row.manifest, now)
    if str(key.worker_id) != str(worker_id):
        return
    expiry = min(key.expires_at, now + timedelta(days=7))
    if expiry <= approval.expires_at:
        return
    manifest = deepcopy(row.manifest)
    manifest['expires_at'] = expiry.isoformat()
    successor = AccountConfiguration.objects.create(account=account, actor=row.actor, manifest=manifest,
        digest=config.digest(manifest), enrollment_version=row.enrollment_version, state='APPROVED',
        prepared_at=row.prepared_at, account_key=row.account_key, recovery_result=row.recovery_result,
        renewal_preset=preset, renewal_policy_digest=row.renewal_policy_digest, code='ACTIVE_POLICY_RENEWED')
    # A rollback may leave an unused file. Only the committed approval digest can select it.
    config.write_manifest(successor, f'{account.pk}.{successor.digest}.json')
    approval.manifest_digest = successor.digest
    approval.expires_at = expiry
    approval.save(update_fields=['manifest_digest', 'expires_at'])
    row.state = 'SUPERSEDED'
    row.save(update_fields=['state'])
    ConfigurationEvent.objects.create(configuration=successor, actor=row.actor, action='renew', code=successor.code)
