"""Enrollment and delivery for independently installed Windows hosts."""
from datetime import timedelta
from hashlib import sha256
import hmac
import json
import secrets
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone
from cryptography.fernet import InvalidToken

from billing.models import BillingAudit
from worker_gateway.models import HostConnection, Worker
from worker_gateway.security import cipher, issue_key, Rejected
from .models import AccountWorker, BrokerEnrollment, WorkerHost, TerminalTransfer
from .services import _root

PREFIX = b'remote-broker-v1:'


def audit(actor, action, host):
    BillingAudit.objects.create(actor=actor, action=action, reason='Windows worker connection',
                                after={'host': str(host.pk)})


def _invitable_host(actor, host_id):
    _root(actor)
    host = WorkerHost.objects.select_for_update().get(pk=host_id)
    if not host.enabled or host.mode != 'mt5_readonly' or host.name == settings.LOCAL_MT5_NODE:
        raise ValidationError('Choose an enabled remote Windows machine.')
    if (not HostConnection.objects.filter(host=host).exists() and
            (host.slots.exists() or BrokerEnrollment.objects.filter(host=host,enabled=True).exists())):
        raise ValidationError('Register an unused machine. Existing terminals require a reviewed host transfer.')
    return host


@transaction.atomic
def invite(actor, host_id):
    host = _invitable_host(actor, host_id)
    row, _ = HostConnection.objects.get_or_create(host=host)
    row.pairing_code = None
    secret = secrets.token_urlsafe(32)
    row.invitation_digest = sha256(secret.encode()).hexdigest()
    row.invitation_expires = timezone.now() + timedelta(minutes=10)
    row.save()
    audit(actor, 'remote_host_invited', host)
    return f'{host.pk}.{secret}'


@transaction.atomic
def approve_pairing(actor, host_id, display_code):
    import re
    host = _invitable_host(actor, host_id)
    code = (display_code or '').strip().upper().replace('-', '')
    if not re.fullmatch('[A-Z2-7]{12}', code):
        raise ValidationError('Enter the 12-character code displayed by the Windows installer.')
    row, _ = HostConnection.objects.get_or_create(host=host)
    if row.worker_id or host.slots.exists() or BrokerEnrollment.objects.filter(host=host, enabled=True).exists():
        raise ValidationError('Choose an unused machine without an enrolled worker or assigned accounts.')
    row.pairing_code = code
    row.invitation_digest = ''
    row.invitation_expires = timezone.now() + timedelta(minutes=10)
    try:
        with transaction.atomic():
            row.save(update_fields=['pairing_code', 'invitation_digest', 'invitation_expires'])
    except IntegrityError:
        raise ValidationError('This code is already assigned to another machine.') from None
    audit(actor, 'remote_host_pairing_approved', host)


@transaction.atomic
def claim_pairing(device_secret):
    import re
    from .worker_download import pairing_code
    if not isinstance(device_secret, str) or not re.fullmatch('[0-9a-f]{64}', device_secret):
        raise Rejected('INVALID_DEVICE_REQUEST', 400)
    code = pairing_code(device_secret)
    host_id = HostConnection.objects.filter(pairing_code=code).values_list('host_id', flat=True).first()
    # Lock in the same order as enrollment/revocation. Recheck approval after taking the lock.
    if host_id and WorkerHost.objects.select_for_update().filter(pk=host_id, enabled=True).first():
        row = HostConnection.objects.filter(host_id=host_id, pairing_code=code, worker__isnull=True,
                                             invitation_expires__gt=timezone.now()).first()
        if row:
            token = hmac.new(bytes.fromhex(device_secret), host_id.bytes, sha256).hexdigest()
            digest = sha256(token.encode()).hexdigest()
            if not row.invitation_digest:
                row.invitation_digest = digest
                row.save(update_fields=['invitation_digest'])
            if hmac.compare_digest(row.invitation_digest, digest):
                return {'invitation': f'{host_id}.{token}'}
    return {'status': 'waiting'}


@transaction.atomic
def revoke(actor, host_id):
    _root(actor)
    host = WorkerHost.objects.select_for_update().get(pk=host_id)
    row = HostConnection.objects.select_for_update().filter(host=host).first()
    if not row:
        return
    Worker.objects.filter(pk=row.worker_id).update(active=False)
    row.worker = None
    row.pairing_code = None
    row.invitation_digest = ''
    row.invitation_expires = None
    row.save()
    host.heartbeat_at = None
    host.save(update_fields=['heartbeat_at'])
    audit(actor, 'remote_host_revoked', host)


def validate_invitation(row, token):
    if not isinstance(token, str) or not token or len(token) > 128:
        raise Rejected('INVITATION_INVALID')
    if (not row or not row.invitation_expires or row.invitation_expires <= timezone.now()
            or not hmac.compare_digest(row.invitation_digest, sha256(token.encode()).hexdigest())):
        raise Rejected('INVITATION_INVALID')


@transaction.atomic
def enroll_host(host_id, token):
    host = WorkerHost.objects.select_for_update().filter(pk=host_id, enabled=True).first()
    row = HostConnection.objects.select_for_update().filter(host=host).first() if host else None
    validate_invitation(row, token)
    Worker.objects.filter(pk=row.worker_id).update(active=False)
    from .models import WorkerReleaseReport
    WorkerReleaseReport.objects.filter(host=host).delete()
    row.worker = Worker.objects.create(label='Windows host ' + str(host_id))
    key, secret = issue_key(row.worker, ['host.sync'], days=90)
    row.invitation_digest = ''
    row.invitation_expires = None
    row.enrolled_at = timezone.now()
    row.pairing_code = None
    row.save()
    from .worker_release import inherit_main_configuration
    inherit_main_configuration(host)
    return {'host': str(host_id), 'key_id': str(key.pk), 'secret': secret, 'expires_at': key.expires_at.isoformat()}


def seal_remote(credentials, account, host, version):
    payload = {'account': str(account), 'host': str(host), 'version': str(version), **credentials}
    return PREFIX + cipher().encrypt(json.dumps(payload).encode())


def open_remote(row):
    blob = bytes(row.protected_secret)
    if not blob.startswith(PREFIX):
        raise ValidationError('Enter the MT5 credentials for this remote machine.')
    try:
        data = json.loads(cipher().decrypt(blob[len(PREFIX):]))
        if (data['account'], data['host'], data['version']) != (str(row.account_id), str(row.host_id), str(row.version)):
            raise ValueError
        return {'login': data['login'], 'password': data['password']}
    except (InvalidToken, ValueError, KeyError):
        raise ValidationError('Remote credential binding changed.') from None


@transaction.atomic
def pin_template(actor, host, broker, sha, size):
    import re
    from .models import BrokerTerminalTemplate
    _root(actor)
    if (not HostConnection.objects.filter(host=host,worker__active=True).exists() or
            not isinstance(broker,str) or not 1<=len(broker.strip())<=80 or not re.fullmatch('[0-9a-f]{64}',sha or '')
            or type(size) is not int or not 64<=size<=256*1024*1024):
        raise ValidationError('An enrolled machine and reviewed terminal hash, size and broker are required.')
    template,created=BrokerTerminalTemplate.objects.get_or_create(host=host,broker=broker.strip().lower(),
        defaults={'actor':actor,'sha256':sha,'size':size})
    if (template.sha256,template.size)!=(sha,size):
        raise ValidationError('Review the existing executable pin before replacing it.')
    if created:
        audit(actor,'remote_template_pinned',host)
    return template


def assigned(host):
    # A new enrollment owns its disabled preparation slot before the first
    # verified login. The observer assignment is populated by enrollment.finish.
    from django.db.models import F, Q
    return BrokerEnrollment.objects.filter(host=host, enabled=True, account__owner__is_active=True,
        account__accountworker__enabled=True, account__terminalpreparation__slot__host=host,
        account__terminalpreparation__slot__parked__isnull=True,
    ).exclude(account_id__in=TerminalTransfer.objects.filter(finished_at=None).values('account_id')).exclude(account__trialterminalrelease__claimed_at__isnull=False,
              account__trialterminalrelease__confirmed_at__isnull=True).filter(Q(account__accountworker__slot__isnull=True) |
             Q(account__accountworker__slot_id=F('account__terminalpreparation__slot_id'))
    ).select_related('account__terminalpreparation__template__actor', 'account__terminalpreparation__slot',
                     'account__accountworker')


def scoped_identity(account):
    return hmac.new(settings.ACCOUNT_FINGERPRINT_KEY.encode(), b'worker-identity-v1:' + account.pk.bytes,
                    sha256).hexdigest()


def identity_proof(row, credentials):
    account = row.account
    canonical = json.dumps([account.broker.strip().casefold(), account.server.strip().casefold(),
                            str(int(credentials['login']))])
    if not hmac.compare_digest(hmac.new(settings.ACCOUNT_FINGERPRINT_KEY.encode(), canonical.encode(),
                                        sha256).hexdigest(), account.enrollment_fingerprint or ''):
        raise Rejected('ASSIGNMENT_CHANGED', 409)
    key = scoped_identity(account)
    return key, hmac.new(key.encode(), canonical.encode(), sha256).hexdigest()


def connection_job(row, data):
    from . import enrollment
    prep = row.account.terminalpreparation
    if prep.slot.fingerprint != row.account.enrollment_fingerprint:
        raise Rejected('ASSIGNMENT_CHANGED', 409)
    if data['action'] == 'credentials':
        job, _ = enrollment._claim_with_reason(prep.template.actor, row.pk, remote=True)
        if not job:
            return {'status':'IDLE'}
        creds = open_remote(row)
        key, proof = identity_proof(row, creds)
        job.pop('protected_secret')
        return {'status':'VERIFY', **job, 'key':key, 'fingerprint':proof, 'credentials':creds}
    if data['action'] != 'observation' or set(data) != {'action','account','version','token','result'}:
        raise Rejected('INVALID_HOST_REQUEST',400)
    if str(row.version) != data['version'] or str(row.token) != data['token'] or row.token is None:
        raise Rejected('STALE_ENROLLMENT',409)
    job = dict(account=str(row.pk), token=str(row.token), version=str(row.version),
               environment=row.account.environment, broker=row.account.broker, server=row.account.server,
               fingerprint=row.account.enrollment_fingerprint, terminal_path=prep.slot.terminal_path)
    if not enrollment.finish(job, data['result']):
        raise Rejected('STALE_ENROLLMENT',409)
    return {'status':'RECORDED'}


@transaction.atomic
def sync(host_id, worker_id, body, *, credential_id=None):
    from worker_gateway.api import json_object
    from uuid import UUID
    data = json_object(body)
    if data.get('action')=='transfer':
        from .host_transfer import exchange
        return exchange(host_id,worker_id,data)
    host = WorkerHost.objects.select_for_update().filter(pk=host_id, enabled=True,
        hostconnection__worker_id=worker_id, hostconnection__worker__active=True).first()
    if not host:
        raise Rejected('HOST_REVOKED', 403)
    now = timezone.now()
    was_offline = not host.heartbeat_at or not now-timedelta(seconds=90) <= host.heartbeat_at <= now
    host.heartbeat_at = now
    host.save(update_fields=['heartbeat_at'])
    if was_offline:
        # Reconciliation locks the whole pool. Release the heartbeat's host lock first.
        from billing.background import capacity_changed
        capacity_changed()
    if credential_id is not None:
        from worker_gateway.models import Credential
        key=Credential.objects.select_for_update().filter(pk=credential_id,worker_id=worker_id,active=True).first()
        if not key or key.expires_at<=now:
            raise Rejected('KEY_UNAVAILABLE')
        if key.replaces_id:
            Credential.objects.filter(pk=key.replaces_id,worker_id=worker_id,active=True).update(active=False,handover_at=now)
        if data=={'action':'rotate'}:
            if key.expires_at>now+timedelta(days=14):
                return {'status':'KEY_CURRENT'}
            successor=Credential.objects.filter(replaces=key,worker_id=worker_id,active=True,expires_at__gt=now).first()
            if not successor:
                successor,secret=issue_key(key.worker,['host.sync'],days=90)
                successor.replaces=key
                successor.save(update_fields=['replaces'])
            else:
                secret=cipher().decrypt(successor.encrypted_secret.encode()).decode()
            return {'key_id':str(successor.pk),'secret':secret,'expires_at':successor.expires_at.isoformat()}
    if data == {'action':'idle_release_probe'}:
        if not host.draining or host.slots.exists() or host.bookings.exists():
            raise Rejected('HOST_NOT_EMPTY_OR_PAUSED',409)
        return {'status':'READY'}
    if data == {'action':'release_probe'}:
        return {'status':'READY'}
    if data.get('action') == 'release_status':
        import re
        from .models import WorkerReleaseReport
        if set(data) - {'transfer_protocol'} != {'action','target','active','outcome'} or type(data.get('transfer_protocol',0)) is not int or data.get('transfer_protocol',0) not in (0,1):
            raise Rejected('INVALID_RELEASE_REPORT',400)
        active, target = data['active'], data['target']
        if (not isinstance(target,str) or not re.fullmatch('[0-9a-f]{64}',target)
                or not isinstance(active,str) or active and not re.fullmatch('[0-9a-f]{64}',active)
                or data['outcome'] != ('running' if active == target else 'rollback')):
            raise Rejected('INVALID_RELEASE_REPORT',400)
        WorkerReleaseReport.objects.update_or_create(host=host,defaults=dict(target=target,active=active,
            outcome=data['outcome'],reported_at=now,transfer_protocol=data.get('transfer_protocol',0)))
        return {'status':'RECORDED'}
    from .deletion_check import pending as pending_deletions
    from .enrollment import REFRESH_PENDING
    active = assigned(host).exclude(pk__in=pending_deletions().values('account_id'))
    rows = active.exclude(code=REFRESH_PENDING)
    if data.get('action') == 'health_report' and set(data) == {'action','challenge','facts'}:
        from .server_health import record
        return record(host, data, now)
    if data == {'action': 'list'}:
        from .trial_release import remote_jobs
        from .models import TerminalCleanup
        result = {'accounts': [str(pk) for pk in rows.values_list('account_id', flat=True)]}
        cleanups = TerminalCleanup.objects.filter(slot__host=host, retry_at__lte=now).order_by('retry_at','pk')
        # Older workers only understand private terminal removal. Never give
        # them an imported installation under the private cleanup protocol.
        for pk, slot, runtime_only in cleanups.values_list('account_id','slot_id','runtime_only')[:100]:
            field = 'runtime_cleanups' if runtime_only else 'cleanups'
            result.setdefault(field, []).append(dict(account=str(pk), slot=str(slot)))
        from django.db.models import Q
        refreshes = active.filter(Q(lease_until=None) | Q(lease_until__lte=now),
                                  code=REFRESH_PENDING).order_by('updated_at', 'pk')
        for pk, slot in refreshes.values_list('pk','account__terminalpreparation__slot_id')[:100]:
            result.setdefault('cleanups', []).append(dict(account=str(pk), slot=str(slot)))
        releases = [{'account': str(pk), 'revision': str(revision)} for pk, revision in
                    remote_jobs(host).values_list('pk','revision')[:100]]
        if releases:
            result['trial_releases'] = releases
        from django.db.models import Q
        from .trial_release import without_management
        from django.db.models import Case, When, Value, BooleanField
        paid = remote_jobs(host, 'downgrade').annotate(unstarted=Case(When(without_management(now),then=Value(True)),
            default=Value(False),output_field=BooleanField())).filter(Q(unstarted=True) | Q(claimed_at__isnull=False) | Q(
            account__accountworker__code='READ_ONLY_READY', account__accountworker__snapshot__positions=0,
            account__accountworker__snapshot__pending=0, account__accountworker__last_success_at__gte=now-timedelta(seconds=90)))
        paid_releases = [dict(account=str(pk), revision=str(rev), claimed=bool(claim), unstarted=unstarted)
            for pk,rev,claim,unstarted in paid.values_list('pk','revision','claimed_at','unstarted')[:100]]
        if paid_releases:
            result['downgrade_releases'] = paid_releases
        # Separate protocol: older agents must never map an imported path onto their private tree.
        imports = []
        for reason in ('trial','downgrade'):
            candidates = remote_jobs(host,reason,imported=True)
            for pk,revision,path in candidates.values_list('pk','revision','account__terminalpreparation__slot__terminal_path')[:host.capacity]:
                imports.append(dict(account=str(pk),revision=str(revision),reason=reason,path=path))
        if imports:
            result['imported_releases'] = imports
        from .host_transfer import listing
        transfers = listing(host,now)
        if transfers:
            result['transfers'] = transfers
        from .server_health import pending
        challenge = pending(host, now).values_list('challenge', flat=True).first()
        if challenge:
            result['health_check'] = str(challenge)
        return result
    try:
        pk = UUID(data.get('account',''))
    except (ValueError, TypeError, AttributeError):
        raise Rejected('INVALID_ACCOUNT',400) from None
    if data.get('action') in ('claim_cleanup','confirm_cleanup','cleanup_failed'):
        from .terminal_cleanup import remote_cleanup, refresh_private_installation
        if active.filter(pk=pk, code=REFRESH_PENDING).exists():
            return refresh_private_installation(host, pk, data, now)
        return remote_cleanup(host, pk, data, now)
    if data.get('action') in ('claim_trial_release', 'confirm_trial_release','claim_downgrade_release','confirm_downgrade_release',
            'claim_trial_import','confirm_trial_import','claim_downgrade_import','confirm_downgrade_import'):
        imported = data['action'].endswith('_import')
        fields = {'action','account','revision','path'} if imported else {'action','account','revision'}
        if set(data) != fields:
            raise Rejected('INVALID_RELEASE',400)
        from .models import TerminalPreparation
        if imported and not TerminalPreparation.objects.filter(account_id=pk,slot__host=host,
                code='EXISTING_OBSERVER_PREPARED',slot__terminal_path=data['path']).exists():
            raise Rejected('STALE_RELEASE',409)
        from .trial_release import claim_remote, confirm_remote
        try:
            revision = UUID(data['revision'])
        except (ValueError, TypeError, AttributeError):
            raise Rejected('INVALID_RELEASE', 400) from None
        handler = claim_remote if data['action'].startswith('claim_') else confirm_remote
        return handler(host, pk, revision, now, reason=data['action'].split('_')[1], imported=data['action'].endswith('_import'))
    if data.get('action') in ('report', 'heartbeat'):
        # Serialize account evidence with password rotation and deletion. Re-read
        # the assignment only after acquiring the same locks as enrollment.
        AccountWorker.objects.select_for_update().filter(pk=pk, account__brokerenrollment__host=host).values('pk').first()
        rows = rows.select_for_update(of=('self',))
    row = rows.filter(pk=pk).first()
    if not row:
        raise Rejected('ASSIGNMENT_CHANGED',403)
    if data.get('action') == 'credentials' and set(data) != {'action','account'}:
        raise Rejected('INVALID_HOST_REQUEST',400)
    if data.get('action') in ('work','result'):
        from .remote_runtime import work
        return work(row, worker_id, data)
    if data.get('action') == 'report':
        from reporting.remote import receive
        return receive(row, worker_id, data, now)
    if data.get('action')=='heartbeat':
        facts=data.get('observation')
        account=row.account
        slot=account.accountworker.slot
        if (not slot or not slot.enabled or not row.verified_at or not isinstance(facts,dict)
                or facts.get('server')!=account.server or facts.get('terminal')!=slot.terminal_path
                or facts.get('mode')!=(0 if account.environment=='demo' else 2)
                or str(facts.get('login'))!=open_remote(row)['login']
                or any(type(facts.get(k)) is not int or not 0<=facts[k]<=10000 for k in ('positions','pending'))):
            raise Rejected('BROKER_OBSERVATION_MISMATCH',409)
        AccountWorker.objects.filter(pk=row.pk,slot=slot).update(last_success_at=now,
            code='READ_ONLY_READY',snapshot={k:facts[k] for k in ('positions','pending')})
        response = {'status':'OBSERVED'}
        if data.get('reporting') == 1:
            from reporting.remote import offer
            response.update(offer(row, worker_id, now))
        return response
    return connection_job(row, data)
