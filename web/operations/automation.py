"""Self-service demo activation. A customer selects only their own account; the preset supplies all infrastructure."""
from copy import deepcopy
from datetime import timedelta
import json
from uuid import uuid4

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from trading.models import TradingAccount
from . import account_configuration as config, account_credentials, enrollment, provisioning
from .entry_access import subscription_access
from .fleet_runtime import tick
from .managed_host import ensure_host
from .models import (BrokerAutomationPreset, AccountConfiguration, AccountExecutionApproval,
                     AccountRuntimeControl, PlatformControl, TerminalPreparation)
from .runtime_controls import control
from .services import _root

PRESET_FIELDS=('version','settings','settings_digest','providers','origin','source_clock','retention_days')


def publish_preset(actor,row):
    _root(actor)
    if (row.state!='APPROVED' or not row.account.owner.is_superuser or config.digest(row.manifest)!=row.digest or
            not AccountExecutionApproval.objects.filter(account=row.account,manifest_digest=row.digest,
                    enabled=True,expires_at__gt=timezone.now()).exists()):
        raise ValidationError('Use a current approved administrator demo policy.')
    preparation=row.account.terminalpreparation
    preset,_=BrokerAutomationPreset.objects.update_or_create(template=preparation.template,
        server=row.account.server.casefold(),defaults={'actor':actor,'policy':{k:row.manifest[k] for k in PRESET_FIELDS}})
    return preset


def preset_for(account):
    choices=BrokerAutomationPreset.objects.filter(server=account.server.casefold(),
        template__broker=account.broker.casefold(),template__host__enabled=True,actor__is_active=True,
        actor__is_superuser=True).select_related('actor','template__host').order_by('template__host_id')
    preparation=TerminalPreparation.objects.filter(pk=account.pk).first()
    if preparation:
        choices=choices.filter(template_id=preparation.template_id)
    for preset in choices:
        if preparation or preset.template.host.slots.count()<preset.template.host.capacity:
            return preset
    raise ValidationError('No available Windows terminal slot with a reviewed policy for this broker and server.')


def ensure_provisioned(account,preset):
    if not TerminalPreparation.objects.filter(pk=account.pk,code__in=enrollment.READY_PREPARATIONS).exists():
        result=provisioning.prepare(preset.actor,account.pk,preset.template_id,source='web')
        if result['status'] not in enrollment.READY_PREPARATIONS:
            raise ValidationError(result['detail'])


def verified_manifest(account,preset):
    now=timezone.now()
    row=AccountConfiguration.objects.filter(account=account,state='APPROVED',
          enrollment_version=account.brokerenrollment.version).first()
    if row and AccountExecutionApproval.objects.filter(account=account,enabled=True,manifest_digest=row.digest,
                expires_at__gt=now+timedelta(minutes=5)).exists():
        return row
    key=account_credentials.create(preset.actor,account.pk)
    manifest=deepcopy(preset.policy)
    manifest.update(binding={'account_id':str(account.pk),'identity_fingerprint':account.identity_fingerprint,
                 'terminal_path':account.terminalpreparation.slot.terminal_path},
        key_id=key['key_id'],workspace=str(config.runtime_root()/'workspaces'),
        expires_at=(min(timezone.datetime.fromisoformat(key['expires_at']), now+timedelta(days=7))).isoformat())
    row=config.stage(preset.actor,account.pk,json.dumps(manifest))
    row=config.prepare(preset.actor,account.pk,row.pk)
    if row.state!='PREPARED':
        raise ValidationError(row.code)
    return config.approve(preset.actor,account.pk,row.pk,row.digest)


def set_automation(actor,account_id,enable):
    from trading.account_lock import account_change
    with account_change(account_id):
        return _set_automation(actor,account_id,enable)


def _set_automation(actor,account_id,enable):
    account=enrollment.account_access(actor,account_id)
    if not enable:
        return control(actor,account.pk,'stop',uuid4(),'Disabled from account card',source='web',
                       own_account=actor.pk==account.owner_id)
    if account.environment!='demo':
        raise ValidationError('Live execution has not been enabled for this product.')
    if not subscription_access(account)['eligible']:
        raise ValidationError('An eligible subscription or trial is required for this account.')
    preset=preset_for(account)
    if AccountRuntimeControl.objects.filter(account=account,desired='running').exists():
        ensure_host(preset.template.host,preset.actor)
        return
    ensure_provisioned(account,preset)
    if not enrollment.status(actor,account_id)['credentials_saved']:
        raise ValidationError('Save the MT5 login and password in Connect account, then activate.')
    if not account.brokerenrollment.verified_at or account.brokerenrollment.code!='DEMO_LOGIN_VERIFIED':
        result=enrollment.connect_once(preset.actor,account.pk)
        if result['status']!='DEMO_LOGIN_VERIFIED':
            raise ValidationError(result.get('reason') or result['status'])
    tick(preset.template.host_id)
    account.refresh_from_db()
    row=verified_manifest(account,preset)
    checked=config.reconcile(preset.actor,account.pk,row.pk,activate_terminal=True)
    if checked.recovery_result.get('status')!='ACCOUNT_RECONCILED_START_SEPARATELY':
        raise ValidationError(checked.code)
    config.routes(preset.actor,account.pk,row.pk,row.digest)
    config.export(preset.actor,account.pk,row.pk)
    ensure_host(preset.template.host,preset.actor)
    with transaction.atomic():
        if actor.is_superuser:
            PlatformControl.objects.get_or_create(pk=1,defaults={'entries_blocked':False})
        if not PlatformControl.objects.filter(pk=1,entries_blocked=False).exists():
            raise ValidationError('The owner has stopped new entries for this platform.')
        return control(actor,account.pk,'start',uuid4(),'Activated from account card',source='web',
                       own_account=actor.pk==account.owner_id)
