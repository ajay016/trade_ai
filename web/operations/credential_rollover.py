"""Lease-bound key handover. Never changes policy, account scope or lease epoch."""
from copy import deepcopy
from datetime import timedelta
from django.core.exceptions import ValidationError
from worker_gateway.models import Credential, Worker, SecurityEvent
from worker_gateway.security import issue_key, cipher
from . import account_configuration as config
from .models import AccountConfiguration, ConfigurationEvent


def rollover(account, approval, worker_id, credential_id, now):
    # Caller holds the account lock and a valid runtime lease. Authentication
    # consumes a nonce first; recheck revocation here under the same lock order.
    row = AccountConfiguration.objects.filter(account=account,state='APPROVED',digest=approval.manifest_digest).first()
    if not row:
        return None  # Only manifest-bound execution keys can rotate.
    worker = Worker.objects.select_for_update().get(pk=worker_id)
    key = Credential.objects.select_for_update().get(pk=credential_id,worker=worker)
    scopes = {'native.authorize','signals.consume','runtime.lease'}
    if (not worker.active or not key.active or key.expires_at <= now or set(key.scopes) != scopes
            or list(worker.accounts.values_list('pk',flat=True)) != [account.pk] or worker.streams.exists()):
        raise ValidationError('ACCOUNT_CREDENTIAL_UNAVAILABLE')
    config.binding(account,row.manifest,now)
    if (row.actor_id != approval.actor_id or row.enrollment_version != approval.enrollment_version
            or config.digest(row.manifest) != row.digest):
        raise ValidationError('ACCOUNT_CONFIG_BINDING_INVALID')
    successor = Credential.objects.select_for_update().filter(replaces=key).first()
    if str(key.pk) != row.manifest['key_id']:
        # A lost response re-delivers exactly the committed successor. It never
        # mints a second key or restores a revoked/expired one.
        if not successor or str(successor.pk) != row.manifest['key_id']:
            raise ValidationError('ACCOUNT_CREDENTIAL_BINDING_CHANGED')
    else:
        if key.replaces_id and key.handover_at is None:
            previous = Credential.objects.select_for_update().get(pk=key.replaces_id)
            if previous.worker_id != worker.pk:
                raise ValidationError('ACCOUNT_CREDENTIAL_BINDING_CHANGED')
            previous.active = False
            previous.save(update_fields=['active'])
            key.handover_at = now
            key.save(update_fields=['handover_at'])
            SecurityEvent.objects.create(credential=previous,code='KEY_ROLLOVER_RETIRED')
            SecurityEvent.objects.create(credential=key,code='KEY_ROLLOVER_CONFIRMED')
        if key.expires_at > now + timedelta(days=1):
            return None
        if successor:
            raise ValidationError('ACCOUNT_CREDENTIAL_SUCCESSOR_CONFLICT')
        successor, _ = issue_key(worker,scopes)
        successor.replaces = key
        successor.save(update_fields=['replaces'])
        manifest = deepcopy(row.manifest)
        manifest['key_id'] = str(successor.pk)
        updated = AccountConfiguration.objects.create(account=account,actor=row.actor,manifest=manifest,
            digest=config.digest(manifest),enrollment_version=row.enrollment_version,state='APPROVED',
            prepared_at=row.prepared_at,account_key=row.account_key,recovery_result=row.recovery_result,
            renewal_preset=row.renewal_preset,renewal_policy_digest=row.renewal_policy_digest,code='WORKER_KEY_ROLLED_OVER')
        config.write_manifest(updated,f'{account.pk}.{updated.digest}.json')
        approval.manifest_digest = updated.digest
        approval.save(update_fields=['manifest_digest'])
        row.state = 'SUPERSEDED'
        row.save(update_fields=['state'])
        ConfigurationEvent.objects.create(configuration=updated,actor=row.actor,action='rotate',code=updated.code)
        SecurityEvent.objects.create(credential=successor,code='KEY_ROLLOVER_ISSUED')
    if successor.worker_id != worker.pk or not successor.active or successor.expires_at <= now or set(successor.scopes) != scopes:
        raise ValidationError('ACCOUNT_CREDENTIAL_UNAVAILABLE')
    return dict(account_id=str(account.pk),previous_key_id=str(key.pk),key_id=str(successor.pk),
        secret=cipher().decrypt(successor.encrypted_secret.encode()).decode(),expires_at=successor.expires_at.isoformat())
