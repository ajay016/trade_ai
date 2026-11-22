import uuid
from decimal import Decimal
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, MaxValueValidator
from django.core.validators import RegexValidator
from django.db import models
from django.db.models import Q, F


class PackageVersion(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=80)
    version = models.PositiveIntegerField(default=1)
    mode = models.CharField(max_length=12, choices=[("per_account", "Per account"), ("bundle", "Repeating bundle"), ("fixed", "Fixed account limit")])
    billing_type = models.CharField(max_length=16, default='monthly', choices=[('monthly', 'Monthly'), ('profit_share', 'Profit sharing')])
    share_percent = models.DecimalField(max_digits=5, decimal_places=2, default=20, validators=[MinValueValidator(0), MaxValueValidator(100)])
    minimum_profit = models.DecimalField(max_digits=12, decimal_places=2, default=10, validators=[MinValueValidator(0)])
    price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    currency = models.CharField(max_length=4, default="USD", validators=[RegexValidator(r"^(?:[A-Z]{3}|USDT)$")])
    bundle_size = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1), MaxValueValidator(1000)])
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["name", "version"], name="package_named_version"),
                       models.CheckConstraint(condition=Q(price__gt=0) & Q(bundle_size__gte=1) & Q(bundle_size__lte=1000), name="package_positive_terms"),
                       models.CheckConstraint(condition=Q(mode__in=("bundle", "fixed")) | Q(mode="per_account",bundle_size=1), name="package_mode_size"),
                       models.UniqueConstraint(fields=['billing_type'], condition=Q(billing_type='profit_share', active=True), name='one_active_profit_package'),
                       models.CheckConstraint(condition=Q(share_percent__gte=0, share_percent__lte=100, minimum_profit__gte=0), name='profit_terms_range')]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            old = type(self).objects.get(pk=self.pk)
            if any(getattr(old,k) != getattr(self,k) for k in ["name","version","mode","price","currency","bundle_size","billing_type","share_percent","minimum_profit"]):
                raise ValidationError("Published terms are immutable; create a new package version.")
        self.full_clean()
        return super().save(*args, **kwargs)

    def cost(self, slots):
        if type(slots) is not int or not 1 <= slots <= 1000:
            raise ValueError("Slots must be an integer from1 to1000")
        if self.billing_type == 'profit_share':
            if slots > self.bundle_size:
                raise ValueError('This exceeds the profit-sharing account allowance')
            return self.price
        if self.mode == 'fixed':
            if slots > self.bundle_size:
                raise ValueError(f'This plan allows up to {self.bundle_size} accounts. Choose a larger package.')
            return self.price
        units = (slots + self.bundle_size - 1) // self.bundle_size
        return self.price * units

    def __str__(self):
        return f"{self.name} v{self.version}"


class SalesEnquiry(models.Model):
    customer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    accounts = models.PositiveIntegerField(validators=[MinValueValidator(1), MaxValueValidator(1000)])
    message = models.CharField(max_length=500)
    created_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['customer'], condition=Q(reviewed_at__isnull=True),
                                               name='one_open_sales_enquiry')]


class BillingPolicy(models.Model):
    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    trial_days = models.PositiveIntegerField(default=7)
    trial_enabled = models.BooleanField(default=True)
    automatic_grace_days = models.PositiveIntegerField(default=1)
    max_extension_days = models.PositiveIntegerField(default=15)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(id=1), name="single_billing_policy"),
                       models.CheckConstraint(condition=Q(max_extension_days__gte=F("automatic_grace_days")), name="grace_within_ceiling")]


class Subscription(models.Model):
    payment_hold = models.BooleanField(default=False)
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    package = models.ForeignKey(PackageVersion, on_delete=models.PROTECT)
    slots = models.PositiveIntegerField(default=1)
    billing_timezone = models.CharField(max_length=64, default="UTC")
    anchor_day = models.PositiveSmallIntegerField(default=1)
    anchor_time = models.TimeField(null=True,blank=True)
    paid_through = models.DateTimeField(null=True, blank=True)
    trial_start = models.DateTimeField(null=True, blank=True)
    trial_end = models.DateTimeField(null=True, blank=True)
    profit_started_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    share_percent_override = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(0), MaxValueValidator(100)])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(slots__gte=1) & Q(slots__lte=1000),name="subscription_slots_range"),
                       models.CheckConstraint(condition=Q(anchor_day__gte=1)&Q(anchor_day__lte=31),name="billing_anchor_range")]


class Invoice(models.Model):
    correction_day=models.ForeignKey('DailyProfit',on_delete=models.PROTECT,null=True,related_name='correction_invoices')
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    subscription = models.ForeignKey(Subscription, on_delete=models.PROTECT, related_name="invoices")
    kind = models.CharField(max_length=20, default='monthly', choices=[('monthly','Monthly subscription'),('joining','Lifetime joining fee'),('profit','Daily profit share'),('profit_adjustment','Daily profit correction'),('package_change','Package change')])
    due_at = models.DateTimeField(null=True, blank=True)
    period_start = models.DateTimeField()
    period_end = models.DateTimeField()
    access_end = models.DateTimeField()
    maximum_access_end = models.DateTimeField()
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=4)
    paid_at = models.DateTimeField(null=True, blank=True)
    service_end = models.DateTimeField(null=True, blank=True)
    # Exactly one payment allocation per invoice, independent of duplicate event IDs.
    payment_reference = models.CharField(max_length=160, unique=True, null=True, blank=True)
    review_required = models.BooleanField(default=False)
    review_reason = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["period_start"]
        constraints = [models.UniqueConstraint(fields=["subscription","kind","period_start"],name="subscription_charge_period_once"),
                       models.CheckConstraint(condition=Q(period_end__gt=F("period_start")),name="invoice_positive_period"),
                       models.CheckConstraint(condition=Q(access_end__lte=F("maximum_access_end")),name="invoice_access_ceiling")]


class BillingAudit(models.Model):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="billing_actions")
    subscription = models.ForeignKey(Subscription, on_delete=models.PROTECT, null=True)
    action = models.CharField(max_length=40)
    reason = models.CharField(max_length=300)
    recorded_at = models.DateTimeField(auto_now_add=True)
    before = models.JSONField(default=dict)
    after = models.JSONField(default=dict)


class AccessInterval(models.Model):
    """Actual grace intervals, so a later grant cannot erase a suspension gap."""
    invoice = models.ForeignKey(Invoice,on_delete=models.PROTECT,related_name="access_intervals")
    start = models.DateTimeField()
    end = models.DateTimeField()

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(end__gt=F("start")),name="positive_access_interval")]


class ExtensionRequest(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    subscription = models.ForeignKey(Subscription,on_delete=models.PROTECT)
    days = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    reason = models.CharField(max_length=300)
    status = models.CharField(max_length=12,default="pending",choices=[("pending","Pending"),("approved","Approved"),("declined","Declined")])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["subscription"],condition=Q(status="pending"),name="one_pending_extension_request")]


# Keep receipt models separate without introducing a second billing application.
from .payment_models import PaymentRoute, PaymentQuote, PaymentClaim  # noqa: E402,F401
from .gateway_models import CryptoCheckout, CryptoPayment, CryptoEvent  # noqa: E402,F401


class ManualPayment(models.Model):
    invoice = models.ForeignKey(Invoice, on_delete=models.PROTECT, related_name='manual_payments')
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    reference = models.CharField(max_length=120, unique=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    currency = models.CharField(max_length=4)
    method = models.CharField(max_length=20, choices=[('bank','Bank transfer'),('crypto','Crypto'),('cash','Cash'),('whop','Whop'),('other','Other')])
    paid_at = models.DateTimeField()
    recorded_at = models.DateTimeField(auto_now_add=True)
    note = models.CharField(max_length=300, blank=True)
    voided_at = models.DateTimeField(null=True, blank=True)
    voided_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, related_name='voided_billing_receipts')
    void_reason = models.CharField(max_length=300, blank=True)


class DailyProfit(models.Model):
    assessed_amount = models.DecimalField(max_digits=12,decimal_places=2,null=True)
    subscription = models.ForeignKey(Subscription, on_delete=models.PROTECT, related_name='profit_days')
    day = models.DateField()
    status = models.CharField(max_length=12, default='pending', choices=[('pending','Waiting for trade evidence'),('ready','Calculated')])
    net = models.DecimalField(max_digits=20, decimal_places=8, default=0)
    rate = models.DecimalField(max_digits=5, decimal_places=2)
    threshold = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=4)
    evidence = models.JSONField(default=list)
    explanation = models.CharField(max_length=300, blank=True)
    invoice = models.OneToOneField(Invoice, on_delete=models.PROTECT, null=True)
    calculated_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['subscription','day'], name='one_profit_day')]


class SignupSelection(models.Model):
    owner = models.OneToOneField(settings.AUTH_USER_MODEL,on_delete=models.CASCADE)
    package = models.ForeignKey(PackageVersion,on_delete=models.PROTECT)
    trial = models.BooleanField(default=True)
    fulfilled_at = models.DateTimeField(null=True)


class ShareRateChange(models.Model):
    subscription=models.ForeignKey(Subscription,on_delete=models.PROTECT,related_name='rate_changes')
    effective_day=models.DateField()
    rate=models.DecimalField(max_digits=5,decimal_places=2,null=True,blank=True,validators=[MinValueValidator(0),MaxValueValidator(100)])
    actor=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)

    class Meta:
        constraints=[models.UniqueConstraint(fields=['subscription','effective_day'],name='share_rate_day_once')]


class BillingProgress(models.Model):
    subscription=models.OneToOneField(Subscription,on_delete=models.PROTECT,related_name='billing_progress')
    next_day=models.DateField()
    checked_at=models.DateTimeField(null=True)


class BillingRun(models.Model):
    started_at=models.DateTimeField(auto_now_add=True)
    finished_at=models.DateTimeField(null=True)
    summary=models.JSONField(default=dict)


class BillingNotice(models.Model):
    invoice=models.ForeignKey(Invoice,on_delete=models.PROTECT,related_name='notices')
    kind=models.CharField(max_length=8)
    state=models.CharField(max_length=12,default='pending')
    detail=models.CharField(max_length=200,blank=True)
    attempted_at=models.DateTimeField(null=True)
    sent_at=models.DateTimeField(null=True)
    class Meta:
        constraints=[models.UniqueConstraint(fields=['invoice','kind'],name='invoice_notice_once')]


class ProfitReview(models.Model):
    day=models.OneToOneField(DailyProfit,on_delete=models.PROTECT,related_name='correction_review')
    proposed_net=models.DecimalField(max_digits=24,decimal_places=8,null=True)
    proposed_amount=models.DecimalField(max_digits=12,decimal_places=2,null=True)
    evidence=models.JSONField(default=list)
    reason=models.CharField(max_length=300)
    detected_at=models.DateTimeField(auto_now=True)
    resolved_at=models.DateTimeField(null=True)
    resolved_by=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,null=True)
    resolution=models.CharField(max_length=300,blank=True)


class PaymentAdjustment(models.Model):
    invoice=models.ForeignKey(Invoice,on_delete=models.PROTECT,related_name='adjustments')
    actor=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    amount=models.DecimalField(max_digits=12,decimal_places=2)
    reference=models.CharField(max_length=120,unique=True)
    reason=models.CharField(max_length=300)
    recorded_at=models.DateTimeField(auto_now_add=True)
    # Refunds are verified external evidence, never an automatic money transfer.
    refunded_at=models.DateTimeField()
    revoke_access=models.BooleanField(default=False)


class LifetimeMembership(models.Model):
    owner=models.OneToOneField(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    package=models.ForeignKey(PackageVersion,on_delete=models.PROTECT)
    paid_at=models.DateTimeField()
    invoice=models.OneToOneField(Invoice,on_delete=models.PROTECT)


class PackageChange(models.Model):
    subscription=models.ForeignKey(Subscription,on_delete=models.PROTECT,related_name='package_changes')
    target=models.ForeignKey(PackageVersion,on_delete=models.PROTECT)
    slots=models.PositiveIntegerField()
    requested_at=models.DateTimeField()
    explanation=models.CharField(max_length=300,blank=True)
    state=models.CharField(max_length=16,default='waiting')
    invoice=models.OneToOneField(Invoice,on_delete=models.PROTECT,null=True,related_name='package_change')
    completed_at=models.DateTimeField(null=True)
    class Meta:
        constraints=[models.UniqueConstraint(fields=['subscription'],condition=Q(state__in=['waiting','payment']),name='one_pending_package_change')]


class PackageAccountChoice(models.Model):
    """Customer trading slots. Open-position management has its own worker state."""
    account = models.OneToOneField('trading.TradingAccount', primary_key=True, on_delete=models.CASCADE)
    selected = models.BooleanField(default=False)
    retry_at = models.DateTimeField(null=True, db_index=True)
    generation = models.UUIDField(default=uuid.uuid4)
