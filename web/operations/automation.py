"""Self-service account activation. A customer selects only their own account; the preset supplies all infrastructure."""
from .account_mode import verified_code
from copy import deepcopy
from datetime import timedelta
import json
import hashlib
import re
from uuid import uuid4

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from trading.models import TradingAccount
from . import account_configuration as config, account_credentials, enrollment, provisioning
from .entry_access import subscription_access
from .fleet_runtime import tick
from .managed_host import ensure_host, require_execution_services
from .models import (BrokerTerminalTemplate, BrokerAutomationPreset, BrokerEnrollment, AccountConfiguration, AccountExecutionApproval,
                     AccountRuntimeControl, PlatformControl, TerminalPreparation)
from .runtime_controls import control
from .services import _root

PRESET_FIELDS=('version','settings','settings_digest','providers','origin','source_clock','retention_days')


@transaction.atomic
def publish_preset(actor,row,*,renew=False,scope='server'):
    _root(actor)
    if (row.state!='APPROVED' or not row.account.owner.is_superuser or config.digest(row.manifest)!=row.digest or
            not AccountExecutionApproval.objects.filter(account=row.account,manifest_digest=row.digest,
                    enabled=True,expires_at__gt=timezone.now()).exists()):
        raise ValidationError('Use a current approved administrator demo policy.')
    preparation=row.account.terminalpreparation
    policy={k:deepcopy(row.manifest[k]) for k in PRESET_FIELDS}
    if scope in ('base-server','base-default'):
        base=BrokerTerminalTemplate.objects.filter(host=preparation.template.host,broker=provisioning.SHARED_BASE,
            host__enabled=True,actor__is_active=True,actor__is_superuser=True).first()
        if not base:raise ValidationError('Register a shared MT5 base on this host first.')
        if scope=='base-default':
            policy['settings']['broker_name']=policy['settings']['expected_server']=provisioning.SHARED_BASE
            policy['settings_digest']=hashlib.sha256(config.encoded(policy['settings'])+b'\n').hexdigest()
        return install_broker_policy(actor,base.pk,json.dumps(policy),renew=renew)
    if scope!='server':raise ValidationError('Invalid policy scope.')
    preset,_=BrokerAutomationPreset.objects.update_or_create(template=preparation.template,
        server=row.account.server.casefold(),defaults={'actor':actor,'policy':policy,'renew_while_active':renew})
    if renew and row.actor_id==actor.pk:
        row.renewal_preset=preset
        row.renewal_policy_digest=config.digest(policy)
        row.save(update_fields=['renewal_preset','renewal_policy_digest'])
    return preset


def install_broker_policy(actor,template_id,raw,*,renew=False):
    """Publish a reviewed account-independent policy, without an admin trading account."""
    template,scope,policy=validate_broker_policy(actor,template_id,raw)
    preset,_=BrokerAutomationPreset.objects.update_or_create(template=template,server=scope,
        defaults=dict(policy=policy,actor=actor,renew_while_active=renew))
    return preset


def validate_broker_policy(actor,template_id,raw):
    """Shared offline inspection for owner uploads and deployment previews."""
    _root(actor)
    template=BrokerTerminalTemplate.objects.select_related('host').get(pk=template_id,host__enabled=True)
    policy=config.parse(raw)
    if set(policy)!=set(PRESET_FIELDS) or not isinstance(policy['settings'],dict):
        raise ValidationError('Use the reviewed broker policy fields.')
    broker=str(policy['settings'].get('broker_name','')).casefold()
    if not broker or template.broker not in (broker,provisioning.SHARED_BASE):
        raise ValidationError('Use a complete reviewed broker policy matching the template, without account or credential fields.')
    if broker==provisioning.SHARED_BASE and policy['source_clock']!='utc':
        raise ValidationError('A shared default needs a UTC feed. Publish a server-specific policy for a different broker clock.')
    from .gateway_tls import status
    from worker_gateway.models import HostConnection
    from django.conf import settings
    remote=HostConnection.objects.filter(host=template.host).exists()
    expected_origin=settings.REMOTE_WORKER_ORIGIN if remote else status()['origin']
    if not expected_origin or policy['origin']!=expected_origin:raise ValidationError('The policy must use this node’s trusted gateway.')
    manifest=deepcopy(policy)
    from .remote_runtime import WORKSPACE
    manifest.update(binding=dict(account_id=str(uuid4()),identity_fingerprint='0'*64,
        terminal_path=(r'C:\ProgramData\TradeHum\worker\broker\terminal64.exe' if remote else str(provisioning.template_path(template)))),key_id=str(uuid4()),
        workspace=WORKSPACE if remote else str(config.runtime_root()/'workspaces'),expires_at=(timezone.now()+timedelta(hours=1)).isoformat())
    config.inspect_manifest(manifest)
    scope=provisioning.SHARED_BASE
    if template.broker==provisioning.SHARED_BASE and broker!=provisioning.SHARED_BASE:
        scope=policy['settings']['expected_server'].casefold()
        if scope==provisioning.SHARED_BASE:
            raise ValidationError('Use the exact server in a broker-specific policy on the shared base.')
    return template,scope,policy


def connection_template(account):
    """Choose a trusted broker installation for login proof, independently of order policy."""
    broker=account.broker.casefold()
    server=account.server.casefold()
    reviewed=BrokerAutomationPreset.objects.filter(server=server,template__broker=broker,actor__is_active=True,actor__is_superuser=True).exists()
    if not (reviewed or provisioning.directory_server(account)):
        raise ValidationError('Choose a broker directory server name. Network addresses and unrelated server names cannot be used.')
    choices=BrokerTerminalTemplate.objects.filter(broker__in=(broker,provisioning.SHARED_BASE),host__enabled=True,host__mode='mt5_readonly',
        actor__is_active=True,actor__is_superuser=True).select_related('host','actor').order_by('host__registration_order')
    preparation=TerminalPreparation.objects.filter(pk=account.pk).first()
    if preparation:choices=choices.filter(pk=preparation.template_id)
    from .capacity import fits
    for template in sorted(choices,key=lambda t:t.broker==provisioning.SHARED_BASE):
        if preparation or fits(template.host, account):return template
    if choices:
        raise ValidationError(provisioning.FULL_HOST)
    raise ValidationError(provisioning.FULL_HOST)


def preset_for(account):
    broker=account.broker.casefold()
    choices=BrokerAutomationPreset.objects.filter(template__broker__in=(broker,provisioning.SHARED_BASE),
        template__host__enabled=True,actor__is_active=True,actor__is_superuser=True
    ).select_related('actor','template__host').order_by('template__host__registration_order','pk')
    preparation=TerminalPreparation.objects.filter(pk=account.pk).first()
    if preparation:
        choices=choices.filter(template_id=preparation.template_id)
    server=account.server.casefold()
    from .capacity import fits
    available=[p for p in choices if preparation or fits(p.template.host, account)]
    available=[p for p in available if p.template.broker!=provisioning.SHARED_BASE or
               str(p.policy.get('settings',{}).get('broker_name','')).casefold() in (broker,provisioning.SHARED_BASE)]
    available.sort(key=lambda p:p.template.broker==provisioning.SHARED_BASE)
    for preset in available:
        if preset.server==server:return preset
    # Accept broker directory identifiers only, never a customer-defined IP, URL
    # or hostname to which a terminal might send credentials. The reviewed prefix
    # limits lookup to sibling names of a trusted broker installation.
    if re.fullmatch(r'[a-z][a-z0-9]*-[a-z0-9][a-z0-9-]{0,79}',server):
        family=server.split('-',1)[0]+'-'
        siblings=[p for p in available if p.server.startswith(family)]
        policies=set()
        for p in siblings:
            policy=deepcopy(p.policy)
            policy.pop('settings_digest',None)
            policy['settings'].pop('expected_server',None)
            policies.add(config.digest(policy))
        if len(policies)==1:return siblings[0]
        if len(policies)>1:raise ValidationError('This broker has different approved policies. A matching server policy is required.')
    # A broker-wide preset requires a separate, explicit owner review. It can
    # apply only after verifying this server through its trusted terminal template.
    for preset in available:
        if preset.server=='*' and connection_template(account).pk==preset.template_id:return preset
    if preparation:
        raise ValidationError('No approved trading policy matches this account.', code='policy_missing')
    raise ValidationError(provisioning.FULL_HOST)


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
    facts=account.brokerenrollment.capabilities
    if facts:
        if facts.get('currency')!='USD' or facts.get('hedging') is not True:
            raise ValidationError('This strategy currently requires a USD hedging account.')
        symbols=facts.get('tradable_gold_symbols',[])
        configured=manifest['settings']['broker_symbol']
        known_ic=account.broker.casefold() in ('ic markets','icmarkets') and configured=='XAUUSD'
        if not known_ic and configured not in symbols:
            if not facts.get('directory_complete') or len(symbols)!=1:
                raise ValidationError('A unique tradeable XAU/USD contract could not be verified for this account.')
            manifest['settings']['broker_symbol']=symbols[0]
    manifest['settings']['broker_name']=account.broker
    manifest['settings']['expected_server']=account.server
    manifest['settings_digest']=hashlib.sha256(config.encoded(manifest['settings'])+b'\n').hexdigest()
    manifest.update(binding={'account_id':str(account.pk),'identity_fingerprint':account.identity_fingerprint,
                 'terminal_path':account.terminalpreparation.slot.terminal_path, 'environment':account.environment},
        key_id=key['key_id'],workspace=config.manifest_workspace(account),
        expires_at=(min(timezone.datetime.fromisoformat(key['expires_at']), now+timedelta(days=7))).isoformat())
    row=config.stage(preset.actor,account.pk,json.dumps(manifest))
    row=config.prepare(preset.actor,account.pk,row.pk)
    if row.state!='PREPARED':
        raise ValidationError(row.code)
    row=config.approve(preset.actor,account.pk,row.pk,row.digest)
    if preset.renew_while_active:
        row.renewal_preset=preset
        row.renewal_policy_digest=config.digest(preset.policy)
        row.save(update_fields=['renewal_preset','renewal_policy_digest'])
    return row


def set_automation(actor,account_id,enable):
    from trading.account_lock import account_change
    with account_change(account_id):
        from billing.account_choices import release, select_for_activation
        account = enrollment.account_access(actor, account_id)
        if enable:
            # A stale account card must not reserve a package slot or start a
            # second verification while the assigned host is already retrying.
            enrollment.require_verified_enrollment(account)
        generation = select_for_activation(account) if enable else None
        try:
            result = _set_automation(actor, account_id, enable)
        except Exception:
            if generation:
                release(account_id, generation)
            raise
        if not enable:
            release(account_id)
        return result


def resume_automation(actor,account_id,request_id,*,source='web'):
    """One account-card action; the host performs reconciliation before restart."""
    from trading.account_lock import account_change
    from uuid import UUID
    try:request_id=UUID(str(request_id))
    except (ValueError,TypeError):raise ValidationError('Refresh the account page before requesting recovery.') from None
    with account_change(account_id):
        return _resume_locked(actor, account_id, request_id, source=source)


def _resume_locked(actor, account_id, request_id, *, source, reason='Resume requested from account card'):
    from .account_activity import activities
    from .models import AccountProcess
    account=enrollment.account_access(actor,account_id)
    if not subscription_access(account)['eligible']:
        raise ValidationError('An eligible subscription or trial is required for this account.')
    if not AccountRuntimeControl.objects.filter(account=account,desired='running').exists():
        raise ValidationError('Choose Activate trading first. This account is currently disabled.')
    enrollment.require_verified_enrollment(account)
    from .remote_runtime import connection
    paired = connection(account.pk)
    if not paired and not AccountProcess.objects.filter(account=account).exists():
        raise ValidationError('Activation is still in progress. Your trading status will update automatically.')
    require_execution_services()
    preset=preset_for(account)
    ensure_host(preset.template.host,preset.actor)
    from .managed_host import observed
    if paired:
        # A paired agent sees the committed revision through signed work polls.
        # It never creates a native supervisor file or AccountProcess on Linux.
        supported = (paired.host_id == preset.template.host.pk and paired.worker_id
                     and paired.worker.active and preset.template.host.enabled)
    else:
        supported = observed(preset.template.host.pk).get('account_resume_supported') is True
    if not supported:
        raise ValidationError('Recovery is temporarily unavailable. Please contact support.')
    status=activities([account])[str(account.pk)]
    if status.get('resume_pending'):
        return 'Recovery is already requested. Waiting for the trading service to process it.'
    state=status['state']
    if state=='Listening for signals':return 'This account is already listening for signals.'
    if state=='Waiting for Telegram publisher':return status['message']
    if state in ('Recovering connection','Waiting for recovery','Waiting for MT5','Waiting for gateway'):
        return 'Recovery is already in progress. The status below will update automatically.'
    control(actor,account.pk,'resume',request_id,reason,source=source,
            own_account=actor.pk==account.owner_id)
    return 'Resume requested. We’re checking your existing trades before resuming trading.'


def _set_automation(actor,account_id,enable, *, source='web', reason='Activated from account card'):
    account=enrollment.account_access(actor,account_id)
    if not enable:
        return control(actor,account.pk,'stop',uuid4(),'Disabled from account card',source='web',
                       own_account=actor.pk==account.owner_id)
    if account.environment not in ('demo','live'):
        raise ValidationError('Unsupported account environment.')
    access = subscription_access(account)
    if access['code'] == 'ORIGINAL_PROFILE_RECOVERY':
        from trading.partner_verification import RECOVER_PROFILE
        raise ValidationError(RECOVER_PROFILE)
    if not access['eligible']:
        raise ValidationError('An eligible subscription or trial is required for this account.')
    # Payment activation also calls this path directly.
    enrollment.require_verified_enrollment(account)
    from trading.partner_verification import require_verified
    require_verified(account)
    if settings.LOCAL_COMPOSE_CONTAINER:
        from .pending_setup import native_target
        if native_target(account_id):
            # Only an explicit activation with verified credentials can
            # reach this branch. Windows must inspect its own MT5 files.
            # Reuse the same cancellable, generation-checked handoff as
            # paid activation. The host repeats all checks before starting.
            from billing.models import PackageAccountChoice
            from .deletion_check import require_not_deleting
            require_not_deleting(account_id)
            require_execution_services()
            preset = preset_for(account)
            if preset.template.host.name != settings.LOCAL_MT5_NODE:
                raise ValidationError("Account setup changed. Please check the latest account details before trying again.")
            if AccountRuntimeControl.objects.filter(account=account,desired='running').exists():
                ensure_host(preset.template.host,preset.actor)
                return
            PackageAccountChoice.objects.update_or_create(
                account=account, defaults=dict(selected=True, retry_at=timezone.now(), generation=uuid4()))
            return
    from .terminal_capacity import reclaim
    reclaim(account_id)
    # Recheck an observed broker restriction before starting services or preparing
    # execution. Every new activation also checks live permissions in reconciliation.
    restricted = BrokerEnrollment.objects.filter(account=account, enabled=True,
        capabilities__broker_trading_allowed=False).exists()
    if restricted and not AccountRuntimeControl.objects.filter(account=account,desired='running').exists():
        verifier = connection_template(account).actor
        result = enrollment.connect_once(verifier, account.pk, activation=True)
        if result['status'] == 'REMOTE_VERIFICATION_PENDING':
            # Preserve the failed-activation rollback while distinguishing a
            # deferred read-only check from a rejection in the account UI.
            raise ValidationError(result['reason'], code='verification_pending')
        if not result.get('accepted') or result['status'] != verified_code(account):
            raise ValidationError(result.get('reason') or 'MT5 could not verify the current account permissions. Check the connection and retry.')
        from .mt5_permissions import permission_error
        restriction = permission_error(enrollment.status(actor, account.pk)['capabilities'])
        if restriction:
            raise ValidationError(restriction)
    require_execution_services()
    preset=preset_for(account)
    if AccountRuntimeControl.objects.filter(account=account,desired='running').exists():
        ensure_host(preset.template.host,preset.actor)
        return
    ensure_provisioned(account,preset)
    if not enrollment.status(actor,account_id)['credentials_saved']:
        raise ValidationError('Save the MT5 login and password in Connect account, then activate.')
    if not account.brokerenrollment.verified_at or account.brokerenrollment.code!=verified_code(account):
        result=enrollment.connect_once(preset.actor,account.pk)
        if result['status']=='REMOTE_VERIFICATION_PENDING':
            raise ValidationError(result['reason'], code='verification_pending')
        if result['status']!=verified_code(account):
            raise ValidationError(result.get('reason') or result['status'])
    from .remote_runtime import connection
    if not connection(account_id):
        tick(preset.template.host_id)
    account.refresh_from_db()
    row=verified_manifest(account,preset)
    checked=config.reconcile(preset.actor,account.pk,row.pk,activate_terminal=True)
    if checked.recovery_result.get('status')!='ACCOUNT_RECONCILED_START_SEPARATELY':
        raise ValidationError(checked.code)
    config.routes(preset.actor,account.pk,row.pk,row.digest)
    config.export(preset.actor,account.pk,row.pk)
    with transaction.atomic():
        if actor.is_superuser:
            PlatformControl.objects.get_or_create(pk=1,defaults={'entries_blocked':False})
        # Starting a worker also enables management. Each new order requires its own grant.
        event=control(actor,account.pk,'start',uuid4(),reason,source=source,
                      own_account=actor.pk==account.owner_id)
    # The scheduler-owned host checks committed intent before opening workers.
    ensure_host(preset.template.host,preset.actor)
    return event
