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
    mode = models.CharField(max_length=12, choices=[("per_account", "Per account"), ("bundle", "Bundle")])
    price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    currency = models.CharField(max_length=4, default="USD", validators=[RegexValidator(r"^(?:[A-Z]{3}|USDT)$")])
    bundle_size = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1), MaxValueValidator(1000)])
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["name", "version"], name="package_named_version"),
                       models.CheckConstraint(condition=Q(price__gt=0) & Q(bundle_size__gte=1) & Q(bundle_size__lte=1000), name="package_positive_terms"),
                       models.CheckConstraint(condition=Q(mode="bundle") | Q(mode="per_account",bundle_size=1), name="package_mode_size")]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            old = type(self).objects.get(pk=self.pk)
            if any(getattr(old,k) != getattr(self,k) for k in ["name","version","mode","price","currency","bundle_size"]):
                raise ValidationError("Published terms are immutable; create a new package version.")
        self.full_clean()
        return super().save(*args, **kwargs)

    def cost(self, slots):
        if type(slots) is not int or not 1 <= slots <= 1000:
            raise ValueError("Slots must be an integer from1 to1000")
        units = (slots + self.bundle_size - 1) // self.bundle_size
        return self.price * units

    def __str__(self):
        return f"{self.name} v{self.version}"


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
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(slots__gte=1) & Q(slots__lte=1000),name="subscription_slots_range"),
                       models.CheckConstraint(condition=Q(anchor_day__gte=1)&Q(anchor_day__lte=31),name="billing_anchor_range")]


class Invoice(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    subscription = models.ForeignKey(Subscription, on_delete=models.PROTECT, related_name="invoices")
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

    class Meta:
        ordering = ["period_start"]
        constraints = [models.UniqueConstraint(fields=["subscription","period_start"],name="subscription_period_once"),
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
