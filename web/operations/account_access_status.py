"""Customer-facing access explanations; never grants permission or starts a worker."""
from datetime import datetime, timedelta, timezone as utc_timezone
from django.conf import settings
from django.urls import reverse
from django.utils import timezone
from django.db.models import Q
from billing.models import Subscription
from .entry_access import subscription_access
from .models import AccountExecutionApproval, AccountRuntimeControl, BrokerEnrollment
from .mt5_permissions import PERMISSION_MESSAGES, permission_error
from .enrollment import verification_hold


def saved_permissions(account):
    return BrokerEnrollment.objects.filter(account=account, enabled=True).values_list('capabilities', flat=True).first()


def date_label(value):
    return value.astimezone(utc_timezone.utc).strftime('%d %b %Y at %H:%M UTC') if value else ''


def display_permissions(account, preloaded):
    if not preloaded:
        return saved_permissions(account)
    enrollment = getattr(account, 'brokerenrollment', None)
    return enrollment.capabilities if enrollment and enrollment.enabled else None


def access_status(account, *, at=None, viewer=None, preloaded=False):
    now = at or timezone.now()
    access = subscription_access(account, at=now)
    admin = bool(viewer and viewer.is_superuser)
    billing_url = f'/users/{account.owner.public_id}/billing/' if admin else '/billing/'
    result = dict(blocked=False, title='', message='', action='', action_url='', tone='neutral',
                  deadline='', resume_label='Resume trading', can_resume=True)

    def notice(title, message, action='', url='', *, deadline=None, blocked=True, tone='danger'):
        result.update(title=title, message=message, action=action, action_url=url,
                      deadline=date_label(deadline), blocked=blocked, tone=tone, can_resume=not blocked)
        return result

    def restricted(facts, *, pending=False):
        title, detail = PERMISSION_MESSAGES[permission_error(facts)]
        if pending:
            detail += ' We’ll check again automatically before activation.'
        else:
            detail += ' Automation is off. You can check permissions again without starting trading.'
        result.update(permission_restricted=True, pending_activation=pending, can_select=False)
        return notice(title, detail, 'Review MT5 permissions',
                      f'/accounts/{account.pk}/connection/#mt5-permissions', tone='warning')

    if access['code'] == 'ORIGINAL_PROFILE_RECOVERY':
        from trading.partner_verification import RECOVER_PROFILE
        return notice('Original profile recovery required', RECOVER_PROFILE)
    if access['code'] == 'CUSTOMER_DISABLED':
        return notice('Customer access disabled', 'New trades are blocked because this customer profile is inactive. '
                      'An administrator must review and restore customer access.',
                      'View customers' if admin else '', '/users/' if admin else '')
    if account.saved_type_error:
        result['server_type_conflict'] = True
        return notice('Account type and MT5 server do not match', account.saved_type_error,
                      'Correct account type', f'/accounts/{account.pk}/connection/')
    if access['code'] == 'PAID_REAL_ACCOUNT_REQUIRED':
        return notice('Real account required', 'Paid packages cover real Exness accounts. Your demo history is available.')
    if access['code'] == 'FREE_ACCOUNT_SELECTION_REQUIRED':
        return notice('Choose your free trading account', 'One real account can use the free allowance. Choose it on the subscription page.',
                      'Manage free account', billing_url)
    if access['eligible'] or (access['code'] == 'PACKAGE_ACCOUNT_NOT_SELECTED' and access['remaining']):
        enrollment = getattr(account, 'brokerenrollment', None)
        hold = verification_hold(account, enrollment, now)
        if hold:
            title, message = hold
            result.update(verification_required=True)
            if access['code'] == 'PACKAGE_ACCOUNT_NOT_SELECTED':
                result['unselected'] = True
            if enrollment.code == 'BROKER_LOGIN_REJECTED':
                return notice(title, message, 'Correct MT5 login', f'/accounts/{account.pk}/connection/#mt5-credentials')
            if not admin and enrollment.next_attempt_at and not enrollment.lease_until:
                from .enrollment import TRANSIENT
                if enrollment.enabled and enrollment.code in TRANSIENT:
                    title = 'MT5 connection retry scheduled'
                    message = 'We’ll retry the connection automatically. You don’t need to re-enter your details.'
            return notice(title, message, 'Review connection', f'/accounts/{account.pk}/connection/', tone='warning')
    if access['code'] == 'PACKAGE_ACCOUNT_NOT_SELECTED':
        remaining = access['remaining']
        if remaining:
            message = f"Choose which accounts will trade. Your package allows {access['slots']}. You can activate {remaining} more."
            facts = display_permissions(account, preloaded)
            if facts and facts.get('broker_trading_allowed') is False:
                result['unselected'] = True
                return restricted(facts)
            else:
                notice('Choose an account to activate', message, tone='warning')
        else:
            notice('Account limit reached', 'Disable trading on another account or choose a larger package.',
                   'Review packages', billing_url if admin else f"/billing/offers/?accounts={access['slots'] + 1}")
        result.update(unselected=True, can_select=bool(remaining), card_locked=not remaining)
        return result
    if access['code'] == 'ACCOUNT_CAPACITY_REQUIRES_REVIEW':
        limit = access['slots']
        return notice('Account allowance reached', f'Your current allowance is {limit} trading account{"s" if limit != 1 else ""}. '
                      'Review your active accounts or choose a larger package.', 'Review subscription', billing_url)
    if not access['eligible']:
        sub = Subscription.objects.select_related('package').filter(owner_id=account.owner_id).first()
        if not sub:
            return notice('Subscription required', 'Choose a trial or pay for a package before activating trading.',
                          'Manage billing' if admin else 'Choose a package', billing_url if admin else '/subscribe/')
        if sub.payment_hold:
            return notice('Payment needs review', 'New trades are blocked while a payment is being reviewed. '
                          'Contact the administrator or review the payment record.', 'Review billing', billing_url)
        due = Q(due_at__lte=now)
        # Monthly renewal invoices use access_end (including granted grace),
        # while daily profit-share invoices carry an explicit due_at.
        if sub.paid_through:
            due |= Q(kind='monthly',due_at__isnull=True,period_start=sub.paid_through,access_end__lte=now)
        overdue = sub.invoices.filter(due,paid_at__isnull=True, review_required=False).order_by('period_start').first()
        if overdue:
            return notice('Trading paused · Payment overdue', 'New trades are blocked until the outstanding payment is confirmed. '
                          'Pay from Billing, or ask the administrator to record a payment already made. '
                          'After payment, eligible accounts restart automatically if they fit the package. If you have more accounts, choose which ones will trade.',
                          'Review / record payment' if admin else 'Pay now', f'/billing/invoices/{overdue.pk}/',
                          deadline=overdue.due_at or overdue.access_end)
        if sub.trial_end and not sub.paid_through and not sub.profit_started_at:
            can_extend = admin and not account.owner.ever_paid_at
            return notice('Trial expired', 'The free trial has ended. Pay for a package or ask the administrator for a trial extension.',
                          'Extend trial' if can_extend else 'View subscription',
                          billing_url+'?extend=trial#trial-extension' if can_extend else billing_url, deadline=sub.trial_end)
        return notice('Subscription expired', 'Subscription access has ended. '
                      'Renew your subscription or settle your balance before resuming trading.', 'Review billing', billing_url,
                      deadline=sub.paid_through)
    partner_status = account.effective_partner_status
    if partner_status and partner_status != 'verified':
        from trading.partner_verification import MESSAGES
        if partner_status == 'pending' and account.creation_request_id and not getattr(account, 'brokerenrollment', None):
            from .models import TerminalPreparation
            if TerminalPreparation.objects.filter(pk=account.pk,code='PREPARED_AWAITING_VERIFIED_LOGIN').exists():
                return notice('Finish MT5 sign-in', 'Save your MT5 login and trading password, then verify your connection. We’ll check your Exness partner link after sign-in.',
                              'Finish connection', f'/accounts/{account.pk}/connection/#mt5-credentials', tone='warning')
        feedback = account.partner_feedback
        title, message = feedback['title'], feedback['detail']
        enrollment = getattr(account, 'brokerenrollment', None)
        if (partner_status in ('pending', 'not_listed', 'unavailable') and account.identity_fingerprint
                and enrollment and enrollment.enabled and enrollment.code == 'LIVE_LOGIN_VERIFIED' and enrollment.verified_at):
            result['can_recheck_partner'] = True
            result['partner_check_time'] = date_label(account.partner_checked_at)
        if partner_status == 'not_listed':
            return notice(title, message, 'How to link your Exness account', reverse('website-exness-partner'))
        return notice(title, message, tone='warning' if partner_status in ('pending', 'unavailable') else 'danger')
    approval = (account.display_approval if preloaded else
                AccountExecutionApproval.objects.select_related('actor').filter(pk=account.pk).first())
    if approval and (not approval.enabled or not approval.actor.is_active or not approval.actor.is_superuser):
        return notice('Trading permission withdrawn', 'An administrator must review the account’s trading permission before it can run.',
                      'Review trading permission' if admin else '',
                      f'/controllers/accounts/{account.pk}/configuration/' if admin else '')
    if approval and access['state'] != 'owner' and approval.expires_at <= now:
        activated = AccountRuntimeControl.objects.filter(pk=account.pk,desired='running').exists()
        guidance = ('Choose Renew permission & resume to check existing positions before listening again. Your approved risk settings stay unchanged.'
                    if activated else 'Automation is disabled. Choose Activate trading when you are ready to verify the account and renew its permission.')
        notice('Trading permission expired', 'The app’s trading permission has expired; your MT5 account has not expired. '+guidance,
               deadline=approval.expires_at)
        result.update(can_resume=True, resume_label='Renew permission & resume')
        return result
    pending = None
    if access['state'] == 'paid' or settings.LOCAL_COMPOSE_CONTAINER:
        from billing.models import PackageAccountChoice
        pending = PackageAccountChoice.objects.filter(pk=account.pk, selected=True, retry_at__isnull=False).first()
    facts = display_permissions(account, preloaded)
    needs_check = bool(pending or facts and facts.get('broker_trading_allowed') is False)
    stopped = needs_check and not AccountRuntimeControl.objects.filter(pk=account.pk, desired='running').exists()
    if stopped and pending and facts is None:
        notice('Connect this account', 'Save your MT5 login and trading password so we can verify your account before activation.',
               'Connect account', f'/accounts/{account.pk}/connection/', blocked=False, tone='warning')
        result.update(pending_activation=True, can_resume=False)
        return result
    if stopped and facts and facts.get('broker_trading_allowed') is False:
        return restricted(facts, pending=bool(pending))
    # A verified remote login proves read access only. Keep stop/cancel controls available.
    if (viewer and enrollment and enrollment.verified_at and getattr(enrollment.host, 'hostconnection', None)
            and not AccountRuntimeControl.objects.filter(pk=account.pk, desired='running').exists()):
        from .execution_readiness import remote_activation_issue
        issue = remote_activation_issue(account, owner=admin)
        if issue:
            if pending:
                result['pending_activation'] = True
            return notice(*issue, tone='warning')
    if stopped and pending:
        notice('Automatic activation pending', 'We’re checking your MT5 connection and trading permissions before activating your account.',
               'View connection', f'/accounts/{account.pk}/connection/', blocked=False, tone='warning')
        result.update(pending_activation=True, can_resume=False)
        return result
    if access['state'] == 'grace':
        return notice('Payment due · Grace period', 'Trading access remains available during the granted extension. '
                      'Settle the invoice before access ends.', 'Review billing', billing_url,
                      deadline=datetime.fromisoformat(access['access_until']), blocked=False, tone='warning')
    if approval and access['state'] != 'owner' and approval.expires_at <= now + timedelta(days=1):
        return notice('Trading permission expires soon', 'The app’s permission deadline is approaching. '
                      'If it expires, use Renew permission & resume on this card.', deadline=approval.expires_at,
                      blocked=False, tone='warning')
    return result
