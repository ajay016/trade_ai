"""Product prerequisites checked afresh per entry/allocation, not a risk approval.

The legacy controller does not call this service. The future per-account adapter
must call it immediately before each send and also run its deterministic broker
risk checks. No cached dashboard result may authorize an order.
"""
from .account_mode import verified_code
from datetime import timedelta
from django.core.exceptions import ValidationError
from django.utils import timezone
from billing.models import Subscription
from billing.services import owner_plan_exempt
from trading.models import TradingAccount
from .models import AccountWorker, BrokerEnrollment, AccountLease, PlatformControl, AccountRuntimeControl


def now_checked(at):
    now=at or timezone.now()
    if timezone.is_naive(now): raise ValidationError('An aware timestamp is required')
    return now


def subscription_access(account, *, at=None):
    now=now_checked(at)
    if not account.owner.is_active:
        return {'eligible':False,'code':'CUSTOMER_DISABLED','state':'disabled','access_until':None,'slots':0}
    if owner_plan_exempt(account.owner):
        return {'eligible':True,'code':'OWNER_ACCESS_INCLUDED','state':'owner','access_until':None,'slots':None}
    from trading.partner_verification import original_payment_due
    if original_payment_due(account.owner_id, now):
        return {'eligible':False,'code':'ORIGINAL_PROFILE_RECOVERY','state':'blocked','access_until':None,'slots':0}
    sub=Subscription.objects.select_related('package').filter(owner_id=account.owner_id).first()
    from billing.customer_access import trading_access
    access = trading_access(account.owner, sub, now)
    if account.team_included:
        from team.allowance import eligible as team_eligible
        allowed = (account.environment == "live" and account.broker.casefold() == "exness"
                   and team_eligible(account.owner, sub, access))
        return {"eligible": allowed, "code": "SUBSCRIPTION_ACCESS_ACTIVE" if allowed else "SUBSCRIPTION_REQUIRED",
                "state": "complimentary" if allowed else "missing", "slots": int(allowed), "access_until": None}
    if access['state'] == 'complimentary':
        selected = access['selected_account']
        if selected is None and TradingAccount.objects.filter(owner_id=account.owner_id,team_included=False).count() == 1:
            selected = account.pk
        eligible = account.pk == selected and account.environment == 'live'
        return {'eligible':eligible, 'code':'SUBSCRIPTION_ACCESS_ACTIVE' if eligible else 'FREE_ACCOUNT_SELECTION_REQUIRED', **access}
    if sub is None:
        return {'eligible':False,'code':'SUBSCRIPTION_REQUIRED','state':'missing','access_until':None,'slots':0}
    if access['state'] not in {'paid','trial','grace'}:
        return {'eligible':False,'code':'SUBSCRIPTION_EXPIRED',**access}
    if access['state']=='trial':
        others=AccountRuntimeControl.objects.filter(account__owner_id=account.owner_id,account__team_included=False,desired='running').exclude(account_id=account.pk).count()
        if others >= access['slots']:
            return {'eligible':False,'code':'ACCOUNT_CAPACITY_REQUIRES_REVIEW',**access}
        return {'eligible':True,'code':'SUBSCRIPTION_ACCESS_ACTIVE',**access}
    from billing.models import PackageAccountChoice
    # Between the effective time and the billing tick, old selections must not
    # authorize a larger fleet than the newly paid package covers.
    boundary_changed = (sub.cancelled_at and sub.paid_through and now >= sub.paid_through) or access['slots'] < sub.slots
    if boundary_changed and TradingAccount.objects.filter(owner_id=account.owner_id,team_included=False).count() > access['slots']:
        return {'eligible':False,'code':'ACCOUNT_CAPACITY_REQUIRES_REVIEW',**access}
    choice = PackageAccountChoice.objects.filter(pk=account.pk).first()
    if choice:
        if account.environment != 'live' and not choice.selected:
            return {'eligible':False, 'code':'PAID_REAL_ACCOUNT_REQUIRED', **access}
        if not choice.selected:
            from billing.account_choices import occupied
            return {'eligible':False, 'code':'PACKAGE_ACCOUNT_NOT_SELECTED',
                    'remaining':max(0, access['slots'] - occupied(account.owner_id)), **access}
        return {'eligible':True, 'code':'SUBSCRIPTION_ACCESS_ACTIVE', **access}
    count=TradingAccount.objects.filter(owner_id=account.owner_id,team_included=False).count()
    if count>access['slots']:
        # Do not silently choose which customer's accounts survive a capacity
        # mismatch. Existing positions are managed separately, never liquidated.
        return {'eligible':False,'code':'ACCOUNT_CAPACITY_REQUIRES_REVIEW',**access}
    return {'eligible':True,'code':'SUBSCRIPTION_ACCESS_ACTIVE',**access}


def operational_issues(account, now, worker_id, epoch, *, current=False):
    """Shared connection/fencing checks; billing must not prevent protection."""
    issues=[]
    if account.environment not in ('demo','live'): issues.append('ACCOUNT_MODE_INVALID')
    reader=AccountWorker.objects.select_related('slot__host').filter(pk=account.pk).first()
    enrollment=BrokerEnrollment.objects.filter(pk=account.pk).first()
    if current:
        now=timezone.now()  # Check age after reading the concurrently refreshed host/observer records.
    if not enrollment or not enrollment.enabled or not enrollment.verified_at or enrollment.code!=verified_code(account):
        issues.append('MANAGED_LOGIN_UNVERIFIED')
    if (not reader or not reader.enabled or not reader.slot_id or not reader.slot.enabled or
        not reader.slot.host.enabled or reader.slot.fingerprint!=account.identity_fingerprint):
        issues.append('ACCOUNT_WORKER_UNAVAILABLE')
    else:
        if (reader.slot.broker.casefold()!=account.broker.casefold() or reader.slot.server.casefold()!=account.server.casefold()):
            issues.append('ACCOUNT_BROKER_BINDING_CHANGED')
        host_time=reader.slot.host.heartbeat_at
        observed=reader.last_success_at
        if not host_time or not timedelta(0)<=now-host_time<=timedelta(seconds=90):
            issues.append('HOST_HEARTBEAT_STALE')
        # A new observation in progress does not invalidate the last successful
        # observation for the same bound account. Its original expiry still applies.
        refreshing=(reader.code=='READ_ONLY_REFRESH' and reader.state=='checking'
                    and reader.token and reader.lease_until and reader.lease_until>now)
        if (reader.code!='READ_ONLY_READY' and not refreshing) or not observed or not timedelta(0)<=now-observed<=timedelta(seconds=90):
            issues.append('BROKER_OBSERVATION_STALE')
        if enrollment and enrollment.host_id!=reader.slot.host_id:
            issues.append('ACCOUNT_HOST_MISMATCH')
    lease=AccountLease.objects.filter(account_id=account.pk).first()
    if (not worker_id or type(epoch) is not int or not lease or str(lease.worker)!=str(worker_id) or
        lease.epoch!=epoch or lease.expires_at<=now):
        issues.append('EXECUTION_LEASE_REQUIRED')
    return issues


def dispatch_checks(account_id, *, operation='entry', worker_id=None, epoch=None, at=None):
    """Fresh prerequisites only, never an execution grant or ticket approval.

    Management/cancel still require an owned broker ticket in the native adapter.
    Owner close-all blocks entries but must allow its own protective closes.
    """
    if operation not in {'entry','management','cancel','replacement_close'}:
        raise ValidationError('Unsupported account operation')
    now=now_checked(at)
    account=TradingAccount.objects.select_related('owner').get(pk=account_id)
    access=subscription_access(account,at=now)
    issues=operational_issues(account,now,worker_id,epoch,current=at is None)
    if operation=='entry':
        if account.effective_partner_status not in ('', 'verified'):
            issues.append('PARTNER_VERIFICATION_REQUIRED')
        if not access['eligible']:issues.insert(0,access['code'])
        control=PlatformControl.objects.filter(pk=1).first()
        if control is None or control.entries_blocked:issues.append('OWNER_ENTRIES_STOPPED')
    return {'account':str(account_id),'operation':operation,'checked_at':now.isoformat(),'subscription':access,
            'prerequisites_passed':not issues,'issues':issues,'orders_enabled':False,
            'execution_adapter':'CHECK_ACCOUNT_RUNTIME','risk_checks':'REQUIRED_SEPARATELY',
            'ticket_ownership':'REQUIRED_AT_NATIVE_SEND' if operation!='entry' else 'NOT_APPLICABLE',
            'approval':'REQUIRED_SEPARATELY'}


def entry_checks(account_id, *, worker_id=None, epoch=None, at=None):
    return dispatch_checks(account_id,operation='entry',worker_id=worker_id,epoch=epoch,at=at)


def require_dispatch_checks(account_id, worker_id, epoch, operation, *, at=None):
    result=dispatch_checks(account_id,operation=operation,worker_id=worker_id,epoch=epoch,at=at)
    if result['issues']:raise ValidationError(result['issues'])
    return result


def require_entry_checks(account_id, worker_id, epoch, *, at=None):
    result=entry_checks(account_id,worker_id=worker_id,epoch=epoch,at=at)
    if result['issues']:
        raise ValidationError(result['issues'])
    return result
