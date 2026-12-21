"""Read-only billing projections shared by cards, navigation and invoices."""
from math import ceil
from decimal import Decimal
from datetime import timedelta
import re
from django.db.models import Case, DecimalField, F, OuterRef, Q, Subquery, Sum, Value, When
from django.db.models.functions import Coalesce, Greatest
from django.utils import timezone
from django.urls import reverse
from .models import Invoice, ManualPayment, Subscription, CryptoPayment
from .services import owner_plan_exempt


def confirmed_receipts(invoice):
    manual = invoice.manual_payments.filter(voided_at__isnull=True).order_by('-paid_at', '-pk')[:10]
    gateway = CryptoPayment.objects.filter(checkout__invoice=invoice, credited=True).order_by('-verified_at', '-pk')[:10]
    rows = [
        {'at': payment.paid_at, 'amount': payment.amount, 'method': payment.get_method_display()}
        for payment in manual
    ]
    for payment in gateway:
        rows.append({'at': payment.verified_at, 'amount': payment.amount,
                     'method': f'{payment.provider} · {payment.payment_id}'})
    return sorted(rows, key=lambda row: row['at'], reverse=True)[:10]


def with_payment_deadline(query):
    # Access starts after the first payment. Its inactive-until-paid timestamp
    # is not a collection deadline. Renewals still use their grace deadline.
    pay_before_start = (Q(kind='joining') |
                        Q(kind='monthly', subscription__paid_through__isnull=True, access_end=F('period_start')) |
                        Q(kind='package_change', access_end__lte=F('issued_at')))
    # One hosted invoice can have several transfer attempts. A refresh of an
    # unrelated failed reference must not hide money in flight or a refund.
    latest = CryptoPayment.objects.filter(checkout__invoice_id=OuterRef('pk')).order_by(
        Case(When(provider_status='refunded', credited=True, then=Value(0)),
             When(checkout__state='review', provider_status='finished', then=Value(1)),
             When(provider_status__in=CryptoPayment.IN_FLIGHT, then=Value(2)), default=Value(3)),
        '-verified_at', '-pk')
    return query.annotate(checkout_state=F('crypto_checkout__state'), checkout_environment=F('crypto_checkout__environment'),
        receipt_status=Subquery(latest.values('provider_status')[:1]),
        receipt_received=Subquery(latest.values('evidence__actually_paid')[:1]), deadline=Case(
        When(pay_before_start & Q(due_at__isnull=True), then=Value(None)),
        default=Coalesce('due_at', 'access_end')))


def invoice_rows(query):
    # Separate aggregates prevent multiple manual/provider receipts multiplying
    # one another through a joined query. Unverified receipts grant no credit.
    paid = ManualPayment.objects.filter(invoice_id=OuterRef('pk'),voided_at__isnull=True).values('invoice_id').annotate(total=Sum('amount')).values('total')
    crypto = CryptoPayment.objects.filter(checkout__invoice_id=OuterRef('pk'),credited=True).values('checkout__invoice_id').annotate(total=Sum('amount')).values('total')
    money=DecimalField(max_digits=20,decimal_places=2)
    open_balance = Greatest(F('amount')-Coalesce(Subquery(paid,output_field=money),Value(Decimal(0)))-
                            Coalesce(Subquery(crypto,output_field=money),Value(Decimal(0))), Value(Decimal(0)),output_field=money)
    closed = Q(paid_at__isnull=False) | Q(review_required=True, review_reason__in=Invoice.WITHDRAWN_REASONS)
    return with_payment_deadline(query).annotate(remaining=Case(When(closed, then=Value(Decimal(0))), default=open_balance, output_field=money))


def checkout_status(invoice):
    """Describe verified provider progress without crediting anything to the invoice."""
    status = invoice.receipt_status
    if invoice.checkout_state == 'review':
        if status == 'refunded':
            return 'Refund under review'
        if invoice.checkout_environment == 'sandbox' and status == 'finished' and re.fullmatch(r'0+(?:\.0+)?', str(invoice.receipt_received)):
            return 'Sandbox payment unfunded'
        return 'Payment under review'
    if invoice.checkout_state == 'sandbox_verified':
        return 'Sandbox receipt verified'
    if invoice.checkout_state == 'uncertain':
        return 'Checkout needs verification'
    if invoice.checkout_state == 'pending' or (invoice.checkout_state == 'ready' and status in CryptoPayment.IN_FLIGHT):
        return {'waiting':'Awaiting transfer', 'confirming':'Confirming payment', 'confirmed':'Payment confirmed by network',
                'sending':'Processing payment', 'partially_paid':'Partial transfer received'}.get(status, 'Payment pending')
    if invoice.checkout_state == 'ready':
        return {'expired':'Payment attempt expired', 'failed':'Payment attempt failed'}.get(status)
    return None


def payment_outcome(invoice, *, cancelled=False):
    """Return links can describe leaving checkout. Only recorded evidence describes a payment."""
    progress = checkout_status(invoice)
    tone, watch = 'pending', False
    if invoice.withdrawn:
        title, detail = 'Invoice withdrawn', 'This invoice is closed. Open your subscription for the current bill.'
    elif invoice.review_required or progress == 'Refund under review':
        title = 'Refund under review' if progress == 'Refund under review' else 'Invoice under review'
        detail = 'Billing is reviewing this invoice. Keep the invoice reference for your records.'
        tone = 'review'
    elif invoice.paid_at:
        tone = 'success'
        if invoice.test_settlement:
            title, detail = 'Sandbox payment successful', 'Your test payment has been applied to this invoice. No money was collected.'
        elif invoice.promotion_covered:
            title, detail = 'Invoice covered', 'Your discount or credit covered this invoice in full.'
        else:
            title, detail = 'Payment successful', 'Your payment has been confirmed and applied to this invoice.'
    elif progress == 'Sandbox payment unfunded':
        title, detail = progress, 'NOWPayments reported zero received. This invoice is still unpaid.'
        tone, watch = 'review', True
    elif progress in ('Payment attempt failed', 'Payment attempt expired'):
        title = 'Payment failed' if progress == 'Payment attempt failed' else 'Payment attempt expired'
        detail = 'This invoice still has a balance. If you sent funds, check the payment status before trying again.'
        tone = 'error'
    elif progress in ('Payment under review', 'Checkout needs verification', 'Sandbox receipt verified'):
        title, detail = progress, invoice.crypto_checkout.explanation or 'This receipt has not been credited to the invoice.'
        tone, watch = 'review', True
    elif (progress and not (cancelled and progress == 'Awaiting transfer')) or invoice.remaining < invoice.amount:
        title = progress or 'Partially paid'
        detail = ('Part of the payment has been recorded. Check the remaining balance on the invoice.'
                  if title in ('Partially paid', 'Partial transfer received') else
                  'We’re waiting for payment confirmation. This page will update automatically.')
        watch = True
    elif cancelled:
        title, detail = 'Checkout cancelled', 'You left checkout before payment was confirmed. If you sent funds, wait for confirmation before trying again.'
        watch = True
    else:
        title, detail = 'Awaiting payment confirmation', 'We have not received a confirmed payment for this invoice yet. This page updates automatically.'
        watch = True
    return dict(title=title, detail=detail, tone=tone, watch=watch)


def can_open_hosted_checkout(invoice):
    if invoice.checkout_state == 'ready':
        return invoice.receipt_status not in CryptoPayment.IN_FLIGHT
    return invoice.checkout_state == 'pending' and invoice.receipt_status == 'waiting'


def invoice_state(invoice, *, at=None):
    now=at or timezone.now()
    if invoice.withdrawn:return 'withdrawn','Withdrawn'
    if invoice.review_required:return 'review','Under review'
    if invoice.promotion_covered:return 'paid','No payment required'
    progress = checkout_status(invoice)
    if progress == 'Refund under review':return 'review', progress
    if invoice.paid_at:return 'paid','Test payment' if invoice.test_settlement else 'Paid'
    if invoice.checkout_state == 'review':return 'review', progress
    if invoice.deadline is not None and invoice.deadline<=now:return 'overdue','Overdue'
    remaining=getattr(invoice,'remaining',invoice.amount)
    if remaining<invoice.amount:return 'partial','Partially paid'
    if progress:return 'pending', progress
    if invoice.kind == 'monthly' and invoice.issued_at and invoice.issued_at < invoice.period_start and now < invoice.period_start:
        return 'upcoming','Upcoming renewal'
    return 'due','Awaiting payment'


def first_payment_invoice(sub):
    if not sub or sub.paid_through or sub.profit_started_at:
        return None
    # A switch before the first payment withdraws the original bill and marks the
    # subscription cancelled while its replacement invoice waits for settlement.
    if sub.cancelled_at:
        rows = sub.invoices.filter(kind='package_change', package_change__state='payment',
                                   package_change__subscription=sub)
    else:
        rows = sub.invoices.filter(kind__in=('monthly', 'joining'))
    rows = rows.filter(paid_at__isnull=True).exclude(
        review_required=True, review_reason__in=Invoice.WITHDRAWN_REASONS)
    return with_payment_deadline(rows.select_related('billed_package')).order_by('period_start', 'pk').first()


def current_receipt(sub, package):
    """Keep the last applicable invoice separate from the next renewal quote."""
    if not package:
        return None
    return sub.invoices.filter(
        billed_package=package, kind__in=('monthly', 'joining', 'package_change'),
        paid_at__isnull=False, review_required=False, period_start__lte=timezone.now(),
    ).exclude(crypto_checkout__state='review').order_by('-paid_at', '-pk').first()


def payment_progress(invoice):
    if invoice.withdrawn:
        return 'Withdrawn'
    if invoice.review_required:
        return 'Under review'
    if invoice.paid_at:
        return 'Paid'
    return checkout_status(invoice) or 'Awaiting payment'


def subscription_display(sub, access, invoice):
    # The trading access gate uses expired for both a lapsed term and an unactivated purchase.
    awaiting = bool(invoice and not sub.trial_start and access['state'] == 'expired' and not access.get('reason'))
    label = access['state'].capitalize()
    if awaiting:
        label = ('Payment under review' if sub.payment_hold or invoice.review_required
                 else checkout_status(invoice) or 'Awaiting first payment')
    display = {'subscription_label':label, 'awaiting_activation':awaiting}
    if awaiting:
        plan = invoice.billed_package or sub.package
        display.update(pending_package_name=plan.name, pending_package_type=plan.get_billing_type_display(),
                       pending_slots=invoice.billed_slots or sub.slots)
    return display


def billing_summary(owner, *, viewer=None, at=None):
    """No GET creates invoices, confirms a payment or changes account intent."""
    now=at or timezone.now()
    admin=bool(viewer and viewer.is_superuser)
    url=f'/users/{owner.public_id}/billing/' if admin and viewer.pk!=owner.pk else '/billing/'
    result=dict(visible=False,blocked=False,title='',message='',tone='neutral',url=url,pay_url=url,
                action='View billing',outstanding=[],invoice_count=0,account_count=0,deadline=None,subscription=None,can_prepare_renewal=False)
    if owner_plan_exempt(owner):return result
    sub=Subscription.objects.select_related('package').filter(owner=owner).first()
    result['subscription']=sub
    from .customer_access import trading_access
    access = trading_access(owner, sub, now)
    if not sub and getattr(owner, "_team_login", False):
        from team.allowance import eligible
        if eligible(owner, sub, access):
            return result
    if access['state'] == 'complimentary':
        result.update(visible=True,title='One free trading account',message='Use one eligible real Exness account. You can also buy a package.',
                      action='Manage account allowance',pay_url=url,complimentary=True,free_selected=access['selected_account'])
        if not sub:
            return result
    if not sub:
        result.update(visible=True,title='Choose your subscription',message='Start a trial or choose a paid package to activate trading.',
                      action='Choose a package',pay_url='/subscribe/' if not admin else url)
        return result
    result['show_offers'] = bool(sub.trial_start and not sub.paid_through and not sub.profit_started_at)
    next_change = sub.package_changes.select_related('target', 'invoice').filter(
        state__in=('waiting','payment','scheduled')).first() if sub.cancelled_at else None
    prepaid_switch = sub.package_changes.filter(state='prepaid_switch').select_related('target','invoice').first() if sub.cancelled_at else None
    next_change = next_change or prepaid_switch
    result['next_change'] = next_change
    result['current_package'] = sub.package
    blocked=access['state'] not in ('paid','trial','grace','complimentary')
    pending=invoice_rows(Invoice.objects.filter(subscription=sub,paid_at__isnull=True,review_required=False))
    future_period = Q(kind='monthly', issued_at__lt=F('period_start'), period_start__gt=now)
    pending = pending.annotate(is_future=Case(When(future_period, then=Value(True)), default=Value(False)))
    first=pending.order_by('is_future','deadline','period_start','pk').first()
    if access.get('reason') == 'overdue_profit':
        first = pending.filter(kind__in=('profit','profit_adjustment'), due_at__lte=now,
                               remaining__gt=0).order_by('due_at','pk').first() or first
    totals = pending.values('currency','is_future').annotate(amount=Sum('remaining')).order_by('currency')
    grouped = {False: [], True: []}
    for row in totals:
        grouped[row['is_future']].append({'currency':row['currency'], 'amount':row['amount']})
    result.update(blocked=blocked,invoice_count=pending.count(),
                  outstanding=grouped[False], upcoming=grouped[True],
                  payment_label='Pay renewal early' if first and first.is_future else 'Pay now',
                  deadline=first.deadline if first else access['access_until'])
    renewable = bool(sub.package.billing_type == 'monthly' and sub.paid_through and not sub.cancelled_at)
    monthly_window = renewable and sub.paid_through <= now + timedelta(days=Subscription.RENEWAL_NOTICE_DAYS)
    result['can_prepare_renewal'] = (renewable and not sub.payment_hold
                                     and not sub.invoices.filter(paid_at__isnull=True).exclude(
                                         review_required=True, review_reason__in=Invoice.WITHDRAWN_REASONS).exists())
    result['show_monthly_choices'] = monthly_window and not admin
    result['renewal_reminder'] = monthly_window
    if monthly_window:
        days = ceil((sub.paid_through - now) / timedelta(days=1))
        when = f'in {days} day{"s" if days != 1 else ""}' if days > 0 else ''
        result['renewal_message'] = (
            f'{sub.package.name} expires {when} on {sub.paid_through:%d %b %Y at %H:%M} UTC.'
            if days > 0 else f'The paid period for {sub.package.name} ended on {sub.paid_through:%d %b %Y at %H:%M} UTC.'
        )
    result['renew_via_subscription'] = bool(renewable and (
        (monthly_window and first is None) or (first and first.kind == 'monthly')))
    if monthly_window and first and first.kind == 'monthly' and first.is_future:
        result['payment_label'] = 'Renew package'
    from trading.models import TradingAccount
    result['account_count']=TradingAccount.objects.filter(owner=owner,team_included=False).count()
    if first:
        route = 'billing-invoice' if admin else 'invoice-checkout'
        result.update(pay_url=reverse(route, args=[first.pk]), action='Review bill' if admin else 'Pay now')
    progress = checkout_status(first) if first else None
    result['watch_invoice'] = first
    result['watch_status'] = payment_progress(first) if first else None
    result['track_checkout'] = bool(progress and not sub.payment_hold)
    result['checkout_review'] = bool(first and first.checkout_state == 'review' and not sub.payment_hold)
    if result['track_checkout']:
        result.update(action='View payment status', pay_url=reverse('invoice-checkout', args=[first.pk]))
    if sub.payment_hold:
        title='Payment needs review';message='New trading is paused across your accounts while the payment record is reviewed.'
    elif access.get('reason') == 'overdue_profit':
        title='Daily profit payment overdue';message='New trading is paused across all your accounts until every overdue daily bill is paid.'
    elif access['state']=='complimentary' and not first:
        title='One free trading account';message='Use one eligible real Exness account or choose a paid package.'
    elif blocked and sub.cancelled_at:
        title='Subscription cancelled';message='New trading is inactive. Settle any remaining bills and choose a package to return.'
    elif blocked and sub.paid_through:
        title='Monthly subscription expired';message='New trading is paused across all your accounts. Pay the renewal bill to restore subscription access.'
    elif blocked and sub.trial_end and not sub.profit_started_at:
        title='Trial expired';message='Your trial has ended. Continue with a paid package or ask the administrator for an extension.'
    elif blocked:
        title='Payment required';message='Confirm the package payment before activating trading on your accounts.'
    elif access['state']=='grace':
        title='Renewal due · Grace period';message='Your accounts still have access during the granted extension. Pay before its deadline to avoid suspension.'
    elif first:
        title='Daily profit bill ready' if first.kind in ('profit','profit_adjustment') else 'Your payment bill is ready'
        message='Review the amount and deadline below. Your current trading access has not been paused for this bill.'
        if invoice_state(first, at=now)[0] == 'upcoming':
            title = 'Upcoming monthly renewal'
            message = f'This invoice covers the next billing period starting {first.period_start:%d %b %Y} UTC. You can pay it early.'
    elif next_change and next_change.state in ('scheduled','prepaid_switch'):
        if now < next_change.invoice.period_start:
            title='Next package paid'
            message=next_change.explanation
        else:
            title='New billing period'
            message=f'Your prepaid {next_change.target.name} period has started.'
            result['current_package'] = next_change.target
    elif next_change and next_change.state == 'waiting':
        title='Package change pending'
        message=next_change.explanation
    elif sub.cancelled_at:
        title='Monthly renewal cancelled'
        message='Access continues through the paid end date. Choose a package to subscribe again.'
        result['deadline'] = sub.paid_through
    elif monthly_window:
        title='Monthly subscription ending soon'
        message='Renew your current package or choose another one before your paid period ends.'
        result['deadline'] = sub.paid_through
    else:
        title='Subscription active';message='No outstanding payment is blocking new trading.'
    if result['track_checkout'] and not access.get('reason'):
        title = progress
        checkout = first.crypto_checkout
        message = checkout.explanation or 'Open the payment status for details.'
        if progress == 'Sandbox payment unfunded':
            message = 'NOWPayments sandbox reported zero received. This invoice is still unpaid.'
            message += ' The owner can check eligibility for a simulated payment in Customer access.'
    scheduled = next_change is not None and next_change.state in ('scheduled','prepaid_switch')
    result.update(visible=blocked or first is not None or scheduled or bool(sub.cancelled_at) or monthly_window or access['state']=='grace',title=title,message=message,
                  tone='danger' if blocked else 'warning' if first or monthly_window else 'success')
    if sub.payment_hold:result.update(action='Review billing',pay_url=url)
    return result
