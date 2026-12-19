import uuid
from decimal import Decimal, ROUND_HALF_UP
from datetime import timezone as utc
from django.utils import timezone
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, MaxValueValidator
from django.core.validators import RegexValidator
from django.db import models
from django.db.models import Q, F


class PackageVersion(models.Model):
    EVENTS = [('halloween','Halloween'), ('christmas','Christmas'), ('new_year','New Year'),
              ('black_friday','Black Friday'), ('anniversary','Anniversary'), ('other','Other')]
    DISCOUNT_FIELDS = ('discount_percent', 'discount_reason', 'discount_end')
    discount_percent = models.DecimalField('Discount (%)', max_digits=5, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(Decimal('0.01')), MaxValueValidator(100)])
    discount_reason = models.CharField('Discount occasion', max_length=16, choices=EVENTS, blank=True)
    discount_end = models.DateField('Last discount day (UTC)', null=True, blank=True)
    description = models.TextField(blank=True, default='', max_length=24000)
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
    catalogue_key = models.UUIDField(null=True, blank=True, editable=False, db_index=True)
    historical_terms = models.BooleanField(default=False, editable=False)
    removed_at = models.DateTimeField(null=True, blank=True, editable=False)

    @classmethod
    def catalogue_record(cls, identifier, *, lock=False):
        rows = cls.objects.select_for_update() if lock else cls.objects.all()
        requested = rows.get(pk=identifier)
        if requested.historical_terms:
            return rows.get(catalogue_key=requested.catalogue_key, historical_terms=False)
        return requested
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["name", "version"], condition=Q(historical_terms=False), name="package_current_named_version"),
                       models.UniqueConstraint(fields=["catalogue_key"], condition=Q(historical_terms=False), name="package_one_catalogue_record"),
                       models.CheckConstraint(condition=Q(historical_terms=False) | Q(active=False), name="package_history_inactive"),
                       models.CheckConstraint(condition=Q(removed_at__isnull=True) | Q(active=False), name="removed_package_inactive"),
                       models.CheckConstraint(condition=(
                           Q(discount_percent__isnull=True, discount_reason='', discount_end__isnull=True) |
                           (Q(discount_percent__isnull=False, discount_percent__gt=0, discount_percent__lte=100,
                              discount_end__isnull=False) & ~Q(discount_reason=''))), name='package_complete_discount'),
                       models.CheckConstraint(condition=Q(price__gt=0) & Q(bundle_size__gte=1) & Q(bundle_size__lte=1000), name="package_positive_terms"),
                       models.CheckConstraint(condition=Q(mode__in=("bundle", "fixed")) | Q(mode="per_account",bundle_size=1), name="package_mode_size"),
                       models.UniqueConstraint(fields=['billing_type'], condition=Q(billing_type='profit_share', active=True), name='one_active_profit_package'),
                       models.CheckConstraint(condition=Q(share_percent__gte=0, share_percent__lte=100, minimum_profit__gte=0), name='profit_terms_range')]

    def save(self, *args, **kwargs):
        from .rich_text import clean_card
        self.description = clean_card(self.description)
        if not self._state.adding:
            old = type(self).objects.get(pk=self.pk)
            if any(getattr(old,k) != getattr(self,k) for k in ["name","version","mode","price","currency","bundle_size","billing_type","share_percent","minimum_profit"]):
                raise ValidationError("Use the package editor to update published terms.")
        self.full_clean()
        return super().save(*args, **kwargs)

    def clean(self):
        super().clean()
        supplied = (self.discount_percent is not None, bool(self.discount_reason), self.discount_end is not None)
        if any(supplied) and not all(supplied):
            raise ValidationError('Set the discount percentage, occasion and last day together, or clear all three.')
        # Field validation also calls clean() on invalid input. Only perform
        # currency arithmetic once both numbers fit the supported ranges.
        valid_price = isinstance(self.price, Decimal) and self.price.is_finite() and 0 < self.price < 100000000
        percent = self.discount_percent
        if valid_price and isinstance(percent, Decimal) and percent.is_finite() and 0 < percent < 100:
            unit = self.discounted_unit()
            if unit >= self.price:
                raise ValidationError('Choose a percentage that reduces the unit price by at least one cent.')
            if unit == 0:
                raise ValidationError('This price rounds to zero. Choose 100% to waive the fee, or leave at least one cent due.')

    def discounted_unit(self):
        return (self.price * (100 - self.discount_percent) / 100).quantize(Decimal('.01'), ROUND_HALF_UP)

    def discount(self, slots=1, at=None):
        """Freeze the unit price first so the displayed unit times the quantity reconciles."""
        if not self.discount_percent or (at or timezone.now()).astimezone(utc.utc).date() > self.discount_end:
            return None
        units = self.billable_units(slots)
        original = self.price * units
        unit = self.discounted_unit()
        total = unit * units
        return dict(event=self.discount_reason, reason=self.get_discount_reason_display(),
                    percent=format(self.discount_percent.normalize(), 'f'), ends=self.discount_end.isoformat(),
                    unit=f'{unit:.2f}', original_unit=f'{self.price:.2f}', original=f'{original:.2f}',
                    saving=f'{original-total:.2f}', total=f'{total:.2f}')

    @property
    def effective_price(self):
        return self.cost(1)

    def cost(self, slots, at=None):
        promotion = self.discount(slots, at)
        return Decimal(promotion['total']) if promotion else self.list_cost(slots)

    def list_cost(self, slots):
        return self.price * self.billable_units(slots)

    def billable_units(self, slots):
        if type(slots) is not int or not 1 <= slots <= 1000:
            raise ValueError("Slots must be an integer from1 to1000")
        if self.billing_type == 'profit_share':
            if slots > self.bundle_size:
                raise ValueError('This exceeds the profit-sharing account allowance')
            return 1
        if self.mode == 'fixed':
            if slots > self.bundle_size:
                raise ValueError(f'This plan allows up to {self.bundle_size} accounts. Choose a larger package.')
            return 1
        return (slots + self.bundle_size - 1) // self.bundle_size

    def __str__(self):
        return self.name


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
    trial_description = models.TextField(blank=True, default='', max_length=24000)
    enterprise_description = models.TextField(blank=True, default='', max_length=24000)
    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    trial_days = models.PositiveIntegerField(default=7)
    trial_account_limit = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1), MaxValueValidator(1000)])
    trial_enabled = models.BooleanField(default=True)
    automatic_grace_days = models.PositiveIntegerField(default=1)
    max_extension_days = models.PositiveIntegerField(default=15)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(id=1), name="single_billing_policy"),
                       models.CheckConstraint(condition=Q(trial_account_limit__range=(1, 1000)), name="trial_account_limit_range"),
                       models.CheckConstraint(condition=Q(max_extension_days__gte=F("automatic_grace_days")), name="grace_within_ceiling")]


class CustomerAccessGrant(models.Model):
    SANDBOX = 'sandbox'
    FREE = 'free'
    KINDS = ((SANDBOX, 'Sandbox subscription testers'), (FREE, 'One free account'))
    email = models.EmailField()
    kind = models.CharField(max_length=12, choices=KINDS)
    tester = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, editable=False,
                               on_delete=models.CASCADE, related_name='sandbox_memberships')
    created_at = models.DateTimeField(auto_now_add=True)
    ended_at = models.DateTimeField(null=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    ended_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT, related_name='+')
    selected_account = models.ForeignKey('trading.TradingAccount', null=True, on_delete=models.SET_NULL, related_name='+')

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['email','kind'], condition=Q(ended_at__isnull=True),
                                    name='one_active_customer_email_grant'),
            models.CheckConstraint(condition=~Q(kind='sandbox') | Q(tester__isnull=False) | Q(ended_at__isnull=False),
                                   name='active_sandbox_requires_customer'),
            models.UniqueConstraint(fields=['tester'], condition=Q(kind='sandbox', ended_at=None),
                                    name='one_active_sandbox_per_customer'),
        ]


class Subscription(models.Model):
    RENEWAL_NOTICE_DAYS = 10

    def active_catalogue_key(self, at=None):
        """Paid coverage follows the package family even after a catalogue revision."""
        package = self.active_package(at)
        return (package.catalogue_key or package.pk) if package else None

    def active_package(self, at=None):
        """Use the same effective package for the heading and the disabled card."""
        now = at or timezone.now()
        package = self.package
        if package.billing_type == 'monthly':
            if not self.paid_through:
                return None
            # A prepaid switch becomes effective at its boundary, even before the next billing tick.
            effective = self.package_changes.filter(
                state__in=('prepaid_return', 'scheduled', 'prepaid_switch'),
                invoice__paid_at__isnull=False, invoice__review_required=False,
                invoice__period_start__lte=now, invoice__service_end__gt=now,
            ).select_related('target').first()
            if effective:
                package = effective.target
            elif now >= self.paid_through:
                return None
        elif not self.profit_started_at or self.profit_started_at > now or self.cancelled_at:
            return None
        return package

    payment_hold = models.BooleanField(default=False)
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    package = models.ForeignKey(PackageVersion, on_delete=models.PROTECT)
    slots = models.PositiveIntegerField(default=1)
    billing_timezone = models.CharField(max_length=64, default="UTC")
    anchor_day = models.PositiveSmallIntegerField(default=1)
    anchor_time = models.TimeField(null=True,blank=True)
    paid_through = models.DateTimeField(null=True, blank=True)
    approved_trial_slots = models.PositiveIntegerField(null=True, blank=True)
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
    REPLACED = 'Superseded by the requested package change. Do not pay this invoice.'
    CANCELLED_RENEWAL = 'Renewal cancelled before the next billing period. No payment is due.'
    WITHDRAWN_REASONS = (REPLACED, CANCELLED_RENEWAL)

    @property
    def test_settlement(self):
        return (self.payment_reference or '').startswith('sandbox:')

    @property
    def promotion_covered(self):
        return bool(self.paid_at and self.discount_terms and self.amount == 0)

    @property
    def withdrawn(self):
        return self.review_required and self.review_reason in self.WITHDRAWN_REASONS

    upgrade_terms = models.JSONField(null=True, editable=False)
    discount_terms = models.JSONField(null=True, editable=False)
    billed_package = models.ForeignKey(PackageVersion, null=True, editable=False, on_delete=models.PROTECT)
    billed_slots = models.PositiveIntegerField(null=True, editable=False)

    @property
    def billed_units(self):
        if self.billed_package_id and self.billed_slots:
            size = self.billed_package.bundle_size
            return (self.billed_slots + size - 1) // size

    issued_at = models.DateTimeField(null=True, blank=True)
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
        constraints = [models.UniqueConstraint(fields=["subscription","kind","period_start"],name="subscription_charge_period_once",
                       condition=~Q(review_required=True, review_reason__in=('Superseded by the requested package change. Do not pay this invoice.', 'Renewal cancelled before the next billing period. No payment is due.'))),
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
    started_at=models.DateTimeField(default=timezone.now)
    finished_at=models.DateTimeField(null=True)
    summary=models.JSONField(default=dict)


class BackgroundJob(models.Model):
    """One durable schedule per job family, shared by every scheduler process."""
    name = models.CharField(primary_key=True, max_length=32)
    backend = models.CharField(max_length=8, default="legacy")
    due_at = models.DateTimeField(default=timezone.now)
    requested_at = models.DateTimeField(null=True)
    polled_at = models.DateTimeField(null=True)
    started_at = models.DateTimeField(null=True)
    succeeded_at = models.DateTimeField(null=True)
    failures = models.PositiveIntegerField(default=0)
    issue = models.CharField(max_length=100, blank=True)
    summary = models.JSONField(default=dict)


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
    retained_accounts = models.JSONField(default=list, db_default=[], blank=True)
    subscription=models.ForeignKey(Subscription,on_delete=models.PROTECT,related_name='package_changes')
    target=models.ForeignKey(PackageVersion,on_delete=models.PROTECT)
    slots=models.PositiveIntegerField()
    requested_at=models.DateTimeField()
    explanation=models.CharField(max_length=300,blank=True)
    state=models.CharField(max_length=16,default='waiting')
    invoice=models.OneToOneField(Invoice,on_delete=models.PROTECT,null=True,related_name='package_change')
    completed_at=models.DateTimeField(null=True)
    class Meta:
        constraints=[models.UniqueConstraint(fields=['subscription'],condition=Q(state__in=['waiting','payment','scheduled']),name='one_pending_package_change')]


class PackageAccountChoice(models.Model):
    """Customer trading slots. Open-position management has its own worker state."""
    hosting_retained = models.BooleanField(null=True)
    account = models.OneToOneField('trading.TradingAccount', primary_key=True, on_delete=models.CASCADE)
    selected = models.BooleanField(default=False)
    retry_at = models.DateTimeField(null=True, db_index=True)
    generation = models.UUIDField(default=uuid.uuid4)


class WebsitePolicy(models.Model):
    slug = models.SlugField(primary_key=True)
    body = models.TextField()
    revision = models.PositiveIntegerField(default=1)
    updated_at = models.DateTimeField(auto_now=True)


class WebsiteOperator(models.Model):
    name = models.CharField(max_length=180)
    country = models.CharField(max_length=100)
    email = models.EmailField()


class HelpPublication(models.Model):
    video_ids = models.JSONField(default=dict)
    telegram = models.CharField(max_length=32, blank=True)
    revision = models.PositiveIntegerField(default=0)
