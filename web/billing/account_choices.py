"""Allocate package slots after settlement and deliver starts through the existing activation path."""
import logging
from datetime import timedelta
from uuid import uuid4
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from .models import PackageAccountChoice, Subscription
from .services import entitlement
from trading.models import TradingAccount

log = logging.getLogger(__name__)


def allocate(sub, now):
    """Caller holds the subscription lock. A package change never deletes saved accounts."""
    if entitlement(sub, now)['state'] != 'paid':
        return
    from .models import CustomerAccessGrant
    CustomerAccessGrant.objects.filter(kind='free',email=sub.owner.email.lower(),ended_at=None,
                                       selected_account__isnull=False).update(selected_account=None)
    accounts = list(TradingAccount.objects.filter(owner_id=sub.owner_id, team_included=False).values_list('pk', 'environment'))
    fits = len(accounts) <= sub.slots
    from operations.models import AccountRuntimeControl
    running_demos = set(AccountRuntimeControl.objects.filter(account__owner_id=sub.owner_id,
        account__environment='demo', desired='running').exclude(
        account__packageaccountchoice__selected=False).values_list('account_id', flat=True))
    # A renewal can still have more saved logins than seats. Keep the customer's
    # retained activation and any retry already in progress across that payment.
    retained = {}
    if not fits:
        retained = {row.account_id: row for row in PackageAccountChoice.objects.filter(
            account__owner_id=sub.owner_id, hosting_retained=True, selected=True)}
    choices = []
    for account_id, environment in accounts:
        if account_id in retained:
            choices.append(retained[account_id])
            continue
        selected = fits and (environment == 'live' or account_id in running_demos)
        choices.append(PackageAccountChoice(account_id=account_id, selected=selected,
                       retry_at=now if selected and environment == 'live' else None))
    PackageAccountChoice.objects.bulk_create(choices, update_conflicts=True, unique_fields=['account'],
            update_fields=['selected', 'retry_at', 'generation'])
    from .downgrade import expand_retention
    expand_retention(sub)


def occupied(owner_id):
    from operations.models import AccountRuntimeControl
    choices = PackageAccountChoice.objects.filter(account__owner_id=owner_id)
    legacy = AccountRuntimeControl.objects.filter(account__owner_id=owner_id, account__team_included=False, desired='running').exclude(
            account_id__in=choices.values('account_id'))
    return choices.filter(selected=True).count() + legacy.count()


@transaction.atomic
def select_for_activation(account):
    """Reserve the last slot under the same subscription lock as payment."""
    if account.owner.is_superuser or account.team_included:
        return None
    sub = Subscription.objects.select_for_update().filter(owner_id=account.owner_id).first()
    if sub:
        from .transitions import restore_prepaid
        restore_prepaid(sub, timezone.now())
    if sub and sub.cancelled_at and sub.paid_through and sub.paid_through <= timezone.now():
        due = sub.package_changes.filter(state__in=('scheduled','prepaid_switch'), invoice__period_start__lte=timezone.now()).first()
        if due:
            from .transitions import prepare_change
            prepare_change(due.pk)
            sub.refresh_from_db()
    if not sub or entitlement(sub)['state'] not in ('paid', 'grace'):
        return None
    choices = PackageAccountChoice.objects.filter(account__owner_id=account.owner_id)
    if not choices.exists():
        return None
    if account.environment != 'live':
        raise ValidationError('Paid packages require a real Exness account.')
    row = choices.filter(pk=account.pk).first()
    if row and row.hosting_retained is False:
        raise ValidationError("This account is outside your current hosting allowance.")
    if row and row.selected:
        return None
    from operations.models import AccountRuntimeControl
    already_counted = row is None and AccountRuntimeControl.objects.filter(account=account, desired='running').exists()
    if occupied(account.owner_id) + (0 if already_counted else 1) > sub.slots:
        raise ValidationError('All trading slots are in use. Disable another account or upgrade your package.')
    generation = uuid4()
    PackageAccountChoice.objects.update_or_create(account=account, defaults={
        'selected':True, 'retry_at':None, 'generation':generation})
    return generation


def release(account_id, generation=None):
    rows = PackageAccountChoice.objects.filter(pk=account_id)
    if generation is not None:
        rows = rows.filter(generation=generation)
    rows.update(selected=False, retry_at=None, generation=uuid4())


def process_due(host, now=None):
    """Only the assigned Windows host may process the committed request."""
    from trading.account_lock import account_change
    from operations.automation import _set_automation, _resume_locked
    from operations.models import AccountRuntimeControl, AccountProcess
    from operations.entry_access import subscription_access
    now = now or timezone.now()
    jobs = list(PackageAccountChoice.objects.filter(selected=True, retry_at__lte=now,
            account__brokerenrollment__host=host).order_by('retry_at', 'pk').values_list('pk', 'generation')[:5])
    handled = 0
    for account_id, generation in jobs:
        current = PackageAccountChoice.objects.filter(pk=account_id, selected=True, generation=generation)
        try:
            with account_change(account_id):
                if not current.filter(retry_at__lte=now).update(retry_at=now + timedelta(minutes=5)):
                    continue
                account = TradingAccount.objects.select_related('owner').get(pk=account_id)
                if subscription_access(account)['eligible']:
                    running = AccountRuntimeControl.objects.filter(account=account, desired='running').exists()
                    _set_automation(account.owner, account.pk, True, source='cli', reason='Automatic activation after package payment')
                    if running and AccountProcess.objects.filter(account=account).exists():
                        from operations.account_activity import activities
                        state = activities([account], include_access=False)[str(account.pk)]['state']
                        if state in ('Needs attention', 'Execution paused'):
                            _resume_locked(account.owner, account.pk, generation, source='cli',
                                           reason='Reconcile existing worker after package payment')
                    handled += current.update(retry_at=None)
        except Exception as exc:
            # Keep other accounts recoverable. Never log broker credentials or order payloads.
            log.warning('Package activation deferred for account %s (%s)', account_id, type(exc).__name__)
    return handled
