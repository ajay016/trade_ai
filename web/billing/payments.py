"""Root-verified USDT receipts; no Binance API, blockchain calls or withdrawals."""
import hashlib
import json
import re
from decimal import Decimal, InvalidOperation
from urllib.parse import urlsplit
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from .models import PaymentRoute, PaymentQuote, PaymentClaim, Subscription, PackageVersion, Invoice, BillingAudit
from .services import root_required, issue_invoice, settle_verified_invoice
from .commercial import payment_balance

NETWORKS={"BEP20":"BNB Smart Chain (BEP20)","TRC20":"TRON (TRC20)",
          "ERC20":"Ethereum (ERC20)","ARBITRUM":"Arbitrum One",
          "POLYGON":"Polygon PoS", "SOLANA":"Solana"}


def text(value,limit):
    if not isinstance(value,str) or not 1<=len(value.strip())<=limit or any(ord(c)<32 for c in value):
        raise ValidationError("A valid nonempty text value is required")
    return value.strip()


def money(value):
    try:
        if isinstance(value,(bool,float)):raise ValueError
        result=Decimal(value)
        if not result.is_finite() or not 0<result<Decimal('10000000000') or result!=result.quantize(Decimal('0.00000001')):
            raise ValueError
        return result.quantize(Decimal('0.00000001'))
    except (ValueError,TypeError,InvalidOperation):
        raise ValidationError("USDT amount must be positive with at most eight decimal places")


@transaction.atomic
def create_route(actor,body):
    root_required(actor)
    if set(body)!={"label","method","network","destination","qr_payload","receiving_verified"} or body["receiving_verified"] is not True:
        raise ValidationError("Confirm these receiving details in your Binance account first")
    if any(not isinstance(body[k],str) for k in ('method','network','qr_payload')):
        raise ValidationError("Receiving method, network and QR payload must be text")
    label=text(body['label'],80);destination=text(body['destination'],256)
    method,network=body['method'],body['network']
    if method=='wallet':
        if network not in NETWORKS:raise ValidationError("Choose a supported network preset")
        pattern=r'T[1-9A-HJ-NP-Za-km-z]{33}' if network=='TRC20' else r'[1-9A-HJ-NP-Za-km-z]{32,44}' if network=='SOLANA' else r'0x[0-9a-fA-F]{40}'
        if not re.fullmatch(pattern,destination):raise ValidationError("Address format does not match this network")
        if body['qr_payload'] not in ('',destination):raise ValidationError("Wallet QR must encode the displayed address exactly")
        qr=destination
    elif method=='binance_pay':
        if network or not re.fullmatch(r'[0-9]{4,30}',destination):raise ValidationError("Binance Pay requires a numeric receiving ID and no blockchain network")
        qr=text(body['qr_payload'],2048) if body['qr_payload'] else ''
        if qr:
            parsed=urlsplit(qr)
            if parsed.scheme!='https' or not parsed.hostname or not (parsed.hostname=='binance.com' or parsed.hostname.endswith('.binance.com')) or parsed.username or parsed.password or parsed.port not in (None,443):
                raise ValidationError("Use the original HTTPS Binance Pay receive/share link; do not invent a QR payload")
    else:raise ValidationError("Choose wallet or Binance Pay")
    route=PaymentRoute.objects.create(label=label,method=method,network=network,destination=destination,qr_payload=qr,created_by=actor)
    BillingAudit.objects.create(actor=actor,action='receiving_route_created',reason='Owner confirmed receiving instructions',after={'route_id':str(route.pk),'method':method,'network':network})
    return route


def invoice_customer(actor,owner_id,package_id,slots):
    root_required(actor)
    owner=get_user_model().objects.get(public_id=owner_id,is_active=True,is_superuser=False, team_membership__isnull=True)
    package=PackageVersion.objects.get(pk=package_id)
    package.cost(slots)
    existing=Subscription.objects.filter(owner=owner).values_list('pk',flat=True).first()
    with transaction.atomic():
        if existing:
            sub=Subscription.objects.select_for_update().get(pk=existing)
            if sub.package_id!=package.pk or sub.slots!=slots:
                raise ValidationError("Use the existing subscription's package and slots; plan changes need a separate workflow")
        else:
            # Lock the owner only for first creation. Existing subscriptions use
            # the settlement lock order, avoiding User->Subscription deadlocks.
            get_user_model().objects.select_for_update().get(pk=owner.pk)
            if Subscription.objects.filter(owner=owner).exists():
                raise ValidationError("Subscription was created concurrently; refresh and retry")
            if not PackageVersion.objects.select_for_update().filter(pk=package.pk,active=True).exists():
                raise ValidationError("This package is no longer available.")
            sub=Subscription.objects.create(owner=owner,package=package,slots=slots)
            from .commercial import audit
            audit(actor,sub,'package_assigned',package=str(package.pk))
        return issue_invoice(sub.pk)


@transaction.atomic
def quote_invoice(actor, invoice_id, route_id, amount, expires_at):
    root_required(actor)
    sub_id=Invoice.objects.values_list('subscription_id',flat=True).get(pk=invoice_id)
    Subscription.objects.select_for_update().get(pk=sub_id)
    invoice=Invoice.objects.select_for_update().get(pk=invoice_id)
    route=PaymentRoute.objects.select_for_update().get(pk=route_id,active=True)
    if invoice.review_required:
        raise ValidationError('This invoice is closed to payments.')
    if invoice.paid_at or timezone.is_naive(expires_at) or expires_at<=timezone.now():
        raise ValidationError("An unpaid invoice and future quote expiry are required")
    if invoice.upgrade_terms and (timezone.now() >= invoice.period_end or expires_at > invoice.period_end):
        raise ValidationError('The payment quote must finish within this upgrade cycle.')
    amount=money(amount)
    balance = payment_balance(invoice)
    if balance <= 0 or (invoice.currency == 'USDT' and amount != balance):
        raise ValidationError("Quote the remaining invoice balance. USDT invoices require an exact match.")
    old=invoice.payment_quotes.filter(active=True,route=route).first()
    if old and matches_balance(old, balance) and old.amount_usdt==amount and old.expires_at==expires_at:return old
    invoice.payment_quotes.filter(active=True,route=route).update(active=False)
    quote=PaymentQuote.objects.create(invoice=invoice,route=route,amount_usdt=amount,quoted_balance=balance,expires_at=expires_at,created_by=actor)
    BillingAudit.objects.create(actor=actor,subscription=invoice.subscription,action='usdt_quote_created',reason='Owner explicitly quoted USDT amount',after={'quote_id':str(quote.pk),'invoice_id':str(invoice.pk),'amount_usdt':str(amount)})
    return quote


def matches_balance(quote, balance):
    expected = quote.invoice.amount if quote.quoted_balance is None else quote.quoted_balance
    return balance > 0 and expected == balance


@transaction.atomic
def submit_claim(owner,quote_id,reference):
    quote=PaymentQuote.objects.select_for_update().select_related('invoice__subscription').get(pk=quote_id,invoice__subscription__owner=owner)
    if quote.invoice.paid_at:raise ValidationError("Invoice already paid")
    reference=text(reference,160)
    pending=quote.claims.filter(status='pending').first()
    if pending:
        if pending.reference!=reference:raise ValidationError("A different reference is already awaiting owner review")
        return pending
    # Expired/superseded quotes remain reviewable for transfers sent earlier.
    # Submission never extends access; receipt time is verified by the owner.
    return PaymentClaim.objects.create(quote=quote,reference=reference)


@transaction.atomic
def review_claim(actor,claim_id,*,approve,reason,verified_reference='',received_amount=None,received_at=None,credited_confirmed=False):
    root_required(actor)
    if type(approve) is not bool:raise ValidationError("Choose approve or reject")
    reason=text(reason,300)
    source=PaymentClaim.objects.select_related('quote__invoice').get(pk=claim_id)
    sub=Subscription.objects.select_for_update().get(pk=source.quote.invoice.subscription_id)
    invoice=Invoice.objects.select_for_update().get(pk=source.quote.invoice_id)
    claim=PaymentClaim.objects.select_for_update().select_related('quote__route').get(pk=claim_id)
    quote=claim.quote
    if approve:
        if credited_confirmed is not True:raise ValidationError("Independently verify the credited receipt in Binance first")
        verified_reference=text(verified_reference,160)
        amount=money(received_amount)
        if received_at is None or timezone.is_naive(received_at) or not quote.created_at<=received_at<=min(timezone.now(),quote.expires_at):
            raise ValidationError("Receipt time must be within the quote window and cannot be in the future")
        if amount<quote.amount_usdt:raise ValidationError("Credited USDT is less than the quoted amount")
    else:amount=None;received_at=None;verified_reference=''
    decision={'approve':approve,'reason':reason,'reference':verified_reference,'amount':str(amount) if amount is not None else None,'received_at':received_at.isoformat() if received_at else None}
    digest=hashlib.sha256(json.dumps(decision,sort_keys=True).encode()).hexdigest()
    if claim.status!='pending':
        if claim.decision_digest!=digest:raise ValidationError("This claim was already reviewed with different evidence")
        return claim
    if approve:
        if invoice.paid_at:raise ValidationError("Another receipt already settled this invoice")
        if not matches_balance(quote, payment_balance(invoice)):
            raise ValidationError("The invoice balance changed after this quote. Reconcile the receipt before granting access.")
        route=quote.route
        normalized=verified_reference.lower().removeprefix('0x') if route.method=='wallet' and route.network!='SOLANA' else verified_reference
        key=hashlib.sha256(f'{route.method}|{route.network}|{normalized}'.encode()).hexdigest()
        # DB uniqueness closes the cross-invoice race. A customer cannot reserve
        # a transaction ID by merely claiming it; only a verified receipt does.
        claim.receipt_key=key
        claim.received_at=received_at;claim.received_amount_usdt=amount
        claim.verified_reference=verified_reference
    claim.status='approved' if approve else 'rejected'
    claim.reviewed_by=actor;claim.reviewed_at=timezone.now();claim.reason=reason;claim.decision_digest=digest
    claim.save()
    if approve:
        # Both records commit together. The settlement service can now verify the
        # approved receipt against this invoice's remaining balance.
        settle_verified_invoice(invoice.pk,'manual-usdt:'+key,invoice.amount,invoice.currency,received_at)
    BillingAudit.objects.create(actor=actor,subscription=sub,action='manual_payment_'+claim.status,reason=reason,after={'claim_id':str(claim.pk),'invoice_id':str(invoice.pk),'quote_id':str(quote.pk)})
    return claim
