"""Choose the hosted accounts for a smaller package at its billing boundary."""
from uuid import UUID
from django.core import signing
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone
from .models import BillingAudit, PackageAccountChoice, Subscription
from trading.models import TradingAccount

OPEN = ('waiting', 'payment', 'scheduled', 'prepaid_switch', 'prepaid_return')


def candidates(sub):
    # Stable even when labels change. Preserve live accounts before demo accounts.
    return TradingAccount.objects.filter(owner_id=sub.owner_id, team_included=False).order_by('-environment', 'created_at', 'pk')


def selection(item, accounts):
    explicit = list(accounts.filter(pk__in=item.retained_accounts).values_list('pk',flat=True)[:item.slots])
    remaining = item.slots - len(explicit)
    fallback = accounts.exclude(pk__in=explicit).values_list('pk',flat=True)[:remaining]
    return [str(pk) for pk in (*explicit, *fallback)]


def selection_token(item, page):
    visible = [str(a.pk) for a in page]
    prior = sorted(set(item.retained_accounts).intersection(visible))
    return signing.dumps([item.pk, visible, prior], salt='downgrade-selection', compress=True)


@transaction.atomic
def save_selection(actor, subscription_id, change_id, values, *, page_token=None):
    sub = Subscription.objects.select_for_update().get(pk=subscription_id)
    if not actor.is_active or actor.pk != sub.owner_id and not actor.is_superuser:
        raise PermissionDenied
    item = sub.package_changes.select_for_update(of=('self',)).select_related('invoice').filter(pk=change_id).first()
    if not item or item.state not in OPEN or item.slots >= sub.slots:
        raise ValidationError('This package change is no longer available for selection.')
    if item.state in ('scheduled', 'prepaid_switch', 'prepaid_return') and item.invoice.period_start <= timezone.now():
        raise ValidationError('The new allowance has already taken effect.')
    accounts = candidates(sub)
    try:
        ids = [UUID(str(v)) for v in values]
    except (TypeError, ValueError):
        raise ValidationError('Choose accounts from this subscription.') from None
    needed = min(item.slots, accounts.count())
    if len(ids) != len(set(ids)) or accounts.filter(pk__in=ids).count() != len(ids):
        raise ValidationError('Choose distinct accounts belonging to this subscription.')
    preferred = {str(pk) for pk in ids}
    if page_token is None:
        if len(ids) != needed:
            raise ValidationError(f'Choose {needed} accounts from this subscription.')
    else:
        try:
            key, visible, prior = signing.loads(page_token,salt='downgrade-selection')
        except signing.BadSignature:
            raise ValidationError('Reload the account list and try again.') from None
        if key != item.pk or not preferred.issubset(visible) or sorted(set(item.retained_accounts).intersection(visible)) != prior:
            raise ValidationError('Your account selection changed. Reload this page before saving.')
        previous = accounts.filter(pk__in=item.retained_accounts).exclude(pk__in=visible).values_list('pk',flat=True)
        preferred.update(str(pk) for pk in previous)
        if len(preferred) > needed:
            raise ValidationError(f'Your package allows {needed} preferences. Clear another preference first.')
    item.retained_accounts = sorted(preferred)
    item.save(update_fields=['retained_accounts'])
    BillingAudit.objects.create(actor=actor, subscription=sub, action='downgrade_selection',
        reason='Accounts to retain at the package change', after={'change':item.pk, 'accounts':item.retained_accounts})


def running_accounts(sub):
    from operations.models import AccountRuntimeControl
    return set(AccountRuntimeControl.objects.filter(account__owner_id=sub.owner_id, account__team_included=False, desired='running').exclude(
        account__packageaccountchoice__selected=False).values_list('account_id',flat=True))


def apply_retention(item, sub, now, running):
    """Called only under the subscription lock, after settlement takes effect."""
    from operations.models import PendingAccountSetup, TerminalPreparation, TrialTerminalRelease, WindowsSeat
    accounts = candidates(sub)
    kept = selection(item, accounts)
    excess = list(accounts.exclude(pk__in=kept).values_list("pk",flat=True))
    choices = PackageAccountChoice.objects.filter(account__owner_id=sub.owner_id)
    choices.filter(pk__in=kept).update(hosting_retained=True,selected=False,retry_at=None)
    choices.filter(pk__in=running,hosting_retained=True).update(selected=True)
    choices.filter(pk__in=excess).update(hosting_retained=False, selected=False, retry_at=None)
    WindowsSeat.objects.filter(account_id__in=excess).delete()
    PendingAccountSetup.objects.filter(pk__in=excess,state__in=('waiting','verifying','attention')).update(
        state='cancelled',protected_details=b'')
    installed = TerminalPreparation.objects.filter(pk__in=excess,slot__parked__isnull=True)
    TrialTerminalRelease.objects.bulk_create([
        TrialTerminalRelease(account_id=pk,reason='downgrade',deadline=now)
        for pk in installed.values_list('pk',flat=True)],ignore_conflicts=True)
    restore_covered(kept)
    item.retained_accounts = kept
    item.save(update_fields=['retained_accounts'])


def restore_covered(ids):
    from django.db.models import Q
    from operations.models import AccountWorker, TrialTerminalRelease
    done = TrialTerminalRelease.objects.filter(reason='downgrade', pk__in=ids).filter(
        Q(claimed_at=None) | Q(confirmed_at__isnull=False))
    AccountWorker.objects.filter(pk__in=done.filter(restore_observer=True).values('pk'),
        code='PACKAGE_ALLOWANCE_REDUCED').update(enabled=True,code='WAITING_FOR_CHECK')
    done.delete()


def expand_retention(sub):
    choices = PackageAccountChoice.objects.filter(account__owner_id=sub.owner_id)
    if not choices.filter(hosting_retained__isnull=False).exists():
        return
    kept = set(choices.filter(hosting_retained=True).values_list('pk',flat=True))
    remaining = sub.slots - len(kept)
    if remaining > 0:
        extras = list(candidates(sub).exclude(pk__in=kept).values_list('pk',flat=True)[:remaining])
        choices.filter(pk__in=extras).update(hosting_retained=True)
        kept.update(extras)
    restore_covered(kept)
