"""Connect a registered account using existing protected enrollment; never activate trading."""
from django.core.exceptions import ValidationError
from django.views.decorators.debug import sensitive_variables
from . import enrollment, provisioning
from .account_mode import verified_code
from .automation import connection_template
from .models import TerminalPreparation


def correct_unverified_type(actor, account_id, target):
    from django.db import transaction
    from django.utils import timezone
    from billing.models import Subscription
    from billing.services import owner_plan_exempt
    from trading.account_lock import account_change
    from trading.models import TradingAccount
    from trading.partner_verification import original_payment_due, RECOVER_PROFILE
    from .models import (AccountConfiguration, AccountRuntimeControl, AccountWorker,
                         BrokerEnrollment, EnrollmentEvent)

    # A saved demo draft can be corrected to Real. Check its immutable login
    # before allowing an existing enrollment to start real-account checks.
    from trading.admission import screen, check_owner
    from trading.models import PartnerAdmission
    before = enrollment.account_access(actor, account_id)
    from team.allowance import active_members
    if before.team_included or (target == "demo" and active_members().filter(user_id=before.owner_id).exists()):
        raise ValidationError("Team administrators can add real Exness accounts only.")
    proof = None
    if (target == 'live' and before.environment == 'demo' and before.saved_type_error
            and not before.owner.is_superuser and before.enrollment_fingerprint):
        proof = screen(before.broker, before.server, before.enrollment_fingerprint)
    with account_change(account_id), transaction.atomic():
        enrollment.account_access(actor, account_id)
        account = TradingAccount.objects.select_for_update().get(pk=account_id)
        expected = 'live' if account.environment == 'demo' else 'demo'
        if target != expected or not account.saved_type_error or account.partner_status in ('verified','conflict'):
            raise ValidationError('Only a mismatched, unverified registration can be corrected.')
        if not account.owner.is_active or original_payment_due(account.owner_id):
            raise ValidationError(RECOVER_PROFILE)
        if not owner_plan_exempt(account.owner):
            sub = Subscription.objects.select_for_update().filter(owner=account.owner).first()
            from billing.customer_access import trading_access
            state = trading_access(account.owner, sub)['state']
            if state not in ('trial','paid','grace','complimentary') or (target == 'demo' and state != 'trial'):
                raise ValidationError('Your current package does not allow this account type.')
        worker = AccountWorker.objects.select_for_update().filter(account=account).first()
        row = BrokerEnrollment.objects.select_for_update().filter(account=account).first()
        now = timezone.now()
        if ((worker and (worker.slot_id or worker.lease_until and worker.lease_until > now))
                or (row and (row.verified_at or row.lease_until and row.lease_until > now))
                or AccountConfiguration.objects.filter(account=account).exists()
                or AccountRuntimeControl.objects.filter(account=account).exists()
                or EnrollmentEvent.objects.filter(enrollment_id=account.pk,
                    code__in=('LIVE_LOGIN_VERIFIED','DEMO_LOGIN_VERIFIED')).exists()):
            raise ValidationError('This account is in use or has already been verified. Its type cannot be changed.')
        if target == 'live' and not account.owner.is_superuser:
            if not proof or proof[0] != account.enrollment_fingerprint:
                raise ValidationError('We cannot verify this saved login. Remove this incomplete account and register it again.')
            check_owner(proof[1], account.owner_id)
            PartnerAdmission.objects.update_or_create(account=account, defaults={'client_uid':proof[1], 'checked_at':now})
        else:
            PartnerAdmission.objects.filter(account=account).delete()
        account.environment = target
        account.partner_status = 'pending' if target == 'live' and not account.owner.is_superuser else ''
        account.save(update_fields=['environment','partner_status'])
        if row:
            row.code = 'CREDENTIALS_ENROLLED'
            row.token = row.lease_until = row.next_attempt_at = None
            row.failures = 0
            row.save(update_fields=['code','token','lease_until','next_attempt_at','failures'])
            EnrollmentEvent.objects.create(enrollment=row, actor=actor, code='REGISTRATION_TYPE_CORRECTED')
        return account


@sensitive_variables()
def connect_registered(actor, account_id, login, password):
    account = enrollment.account_access(actor, account_id)
    state = enrollment.status(actor, account_id)
    # Retrying a successful registration must not replace credentials or reset a live worker.
    if state['code'] == verified_code(account) or state['checking']:
        return {'status': state['code'], 'orders_sent': 0}
    template = connection_template(account)
    if not TerminalPreparation.objects.filter(pk=account_id, code__in=enrollment.READY_PREPARATIONS).exists():
        result = provisioning.prepare(template.actor, account_id, template.pk, source='web')
        if result['status'] not in enrollment.READY_PREPARATIONS:
            raise ValidationError(result.get('detail') or result['status'])
    enrollment.enroll(actor, account_id, login, password)
    from worker_gateway.models import HostConnection
    if HostConnection.objects.filter(host__brokerenrollment__account_id=account.pk).exists():
        return {'status':'REMOTE_VERIFICATION_PENDING', 'orders_sent':0}
    # The trusted template owner authorizes the read-only check for customer accounts.
    return enrollment.connect_once(template.actor, account_id)
