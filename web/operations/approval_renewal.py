"""Extend an explicitly delegated approval under the existing account and key binding."""
from copy import deepcopy
from datetime import timedelta

from . import account_configuration as config
from .models import AccountConfiguration, ConfigurationEvent, TerminalPreparation


def renew_if_delegated(account, approval, worker_id, now):
    # The caller holds the account lock and has validated the existing worker epoch.
    if not approval.enabled or account.environment not in ('demo','live') or not now < approval.expires_at <= now + timedelta(days=1):
        return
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
