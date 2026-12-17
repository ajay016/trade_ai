import uuid
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models


class Evidence(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    account = models.ForeignKey("trading.TradingAccount", on_delete=models.PROTECT)
    source_id = models.CharField(max_length=100)
    digest = models.CharField(max_length=64, editable=False)
    occurred_at = models.DateTimeField()
    received_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("Evidence is append-only; reconcile corrections separately")
        self.full_clean()
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Evidence cannot be deleted through the application")


class Deal(Evidence):
    """Individual broker accounting rows, not inferred winning/losing signals."""
    kind = models.CharField(max_length=8, choices=[("trade", "Trade"), ("cashflow", "Cash flow"), ("adjust", "Broker adjustment")])
    origin = models.CharField(max_length=8, choices=[("bot", "Bot"), ("manual", "Manual"), ("unknown", "Unknown")])
    currency = models.CharField(max_length=3, validators=[RegexValidator(r"^[A-Z]{3}$")])
    symbol = models.CharField(max_length=32, blank=True)
    side = models.CharField(max_length=4, choices=[("BUY", "Buy"), ("SELL", "Sell"), ("", "None")], blank=True)
    entry = models.CharField(max_length=8, choices=[("in", "Entry"), ("out", "Exit"), ("inout", "Reversal"), ("", "None")], blank=True)
    volume = models.DecimalField(max_digits=18, decimal_places=8, default=0)
    profit = models.DecimalField(max_digits=20, decimal_places=8, default=0)
    commission = models.DecimalField(max_digits=20, decimal_places=8, default=0)
    swap = models.DecimalField(max_digits=20, decimal_places=8, default=0)
    fee = models.DecimalField(max_digits=20, decimal_places=8, default=0)
    cashflow = models.DecimalField(max_digits=20, decimal_places=8, default=0)

    class Meta:
        ordering = ["-occurred_at", "-id"]
        constraints = [models.UniqueConstraint(fields=["account", "source_id"], name="report_deal_once")]
        indexes = [models.Index(fields=["account", "occurred_at"])]


class Observation(Evidence):
    status = models.CharField(max_length=8, choices=[(v, v) for v in ("running", "halted", "failed", "stopped", "unknown")])
    code = models.CharField(max_length=40, choices=[(v, v) for v in (
        "HEARTBEAT", "QUOTE_STALE", "BROKER_UNCONFIRMED", "MANAGEMENT_EXPIRED", "WORKER_EXCEPTION", "RECOVERED", "STOPPED")])
    operation = models.CharField(max_length=8, choices=[(v, v) for v in ("none", "read", "entry", "close", "modify")])
    retryable = models.BooleanField(default=False)
    attempt = models.PositiveIntegerField(default=0)
    broker_retcode = models.PositiveIntegerField(null=True, blank=True)
    correlation_id = models.UUIDField(null=True, blank=True)

    class Meta:
        ordering = ["-occurred_at", "-id"]
        constraints = [models.UniqueConstraint(fields=["account", "source_id"], name="report_observation_once")]
        indexes = [models.Index(fields=["account", "occurred_at"])]


class DealClockCorrection(models.Model):
    """Separate verified UTC interpretation; original broker row remains immutable."""
    deal = models.OneToOneField(Deal, on_delete=models.CASCADE, related_name='clock_correction')
    occurred_at = models.DateTimeField()
    source_clock = models.CharField(max_length=32)
    capture_digest = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError('Clock evidence is append-only')
        return super().save(*args, **kwargs)


class BrokerSnapshot(Evidence):
    """Complete allowlisted capture; a later failed/older import cannot erase it."""
    window_start = models.DateTimeField()
    source_clock = models.CharField(max_length=32, default='utc')
    window_end = models.DateTimeField()
    currency = models.CharField(max_length=3)
    balance = models.DecimalField(max_digits=20, decimal_places=8)
    equity = models.DecimalField(max_digits=20, decimal_places=8)
    floating_profit = models.DecimalField(max_digits=20, decimal_places=8)
    margin = models.DecimalField(max_digits=20, decimal_places=8)
    free_margin = models.DecimalField(max_digits=20, decimal_places=8)
    credit = models.DecimalField(max_digits=20, decimal_places=8)
    positions = models.JSONField(default=list, blank=True)
    deal_count = models.PositiveIntegerField()
    trading_net = models.DecimalField(max_digits=20, decimal_places=8)
    cashflow = models.DecimalField(max_digits=20, decimal_places=8)

    class Meta:
        ordering = ['-occurred_at', '-received_at']
        constraints = [models.UniqueConstraint(fields=['account', 'source_id'], name='broker_snapshot_once')]
        indexes = [models.Index(fields=['account', 'occurred_at'])]


class DealAttribution(models.Model):
    """Separate provenance preserves the original append-only broker evidence."""
    deal = models.OneToOneField(Deal, on_delete=models.PROTECT, related_name='attribution')
    signal_key = models.CharField(max_length=160)
    allocation = models.PositiveSmallIntegerField()
    position_id = models.PositiveBigIntegerField()
    ledger_digest = models.CharField(max_length=64)
    verified_at = models.DateTimeField(auto_now_add=True)


class DealTestEvidence(models.Model):
    """Signed, account-bound test provenance; never a channel signal outcome."""
    deal = models.OneToOneField(Deal, on_delete=models.PROTECT, related_name='test_evidence')
    source_account = models.UUIDField()
    position_id = models.PositiveBigIntegerField()
    proof_digest = models.CharField(max_length=64)
    verified_at = models.DateTimeField(auto_now_add=True)


class CollectionProgress(models.Model):
    """Reporting-only cursor: it never grants trading entitlement or readiness."""
    account = models.OneToOneField('trading.TradingAccount', on_delete=models.PROTECT)
    covered_from = models.DateTimeField(null=True)
    covered_until = models.DateTimeField(null=True)
    attempted_at = models.DateTimeField(null=True)
    succeeded_at = models.DateTimeField(null=True)
    next_due_at = models.DateTimeField(null=True)
    status = models.CharField(max_length=40, default='NOT_COLLECTED')
    controller_status = models.CharField(max_length=40, default='NOT_COLLECTED')
    failure_count = models.PositiveIntegerField(default=0)

    @staticmethod
    def overdue_before(now):
        # A scheduled capture may wait for one full remote login lease. A missed
        # deadline after that is a display warning, never a cursor or trading change.
        from datetime import timedelta
        return now - timedelta(seconds=150)


class AllocationOutcome(models.Model):
    """Read-only reporting projection, never an execution/recovery authority."""
    account = models.ForeignKey('trading.TradingAccount', on_delete=models.PROTECT)
    attempt_key = models.CharField(max_length=64)
    signal_key = models.CharField(max_length=160)
    allocation = models.PositiveSmallIntegerField()
    symbol = models.CharField(max_length=32)
    side = models.CharField(max_length=4)
    currency = models.CharField(max_length=3)
    state = models.CharField(max_length=20)
    reason = models.CharField(max_length=80)
    broker_status = models.CharField(max_length=20)
    position_id = models.PositiveBigIntegerField(null=True)
    requested_volume = models.DecimalField(max_digits=18, decimal_places=8)
    entry_volume = models.DecimalField(max_digits=20, decimal_places=8, default=0)
    exit_volume = models.DecimalField(max_digits=20, decimal_places=8, default=0)
    net = models.DecimalField(max_digits=20, decimal_places=8, null=True)
    costs = models.JSONField(default=dict)
    deal_sources = models.JSONField(default=list)
    opened_at = models.DateTimeField(null=True)
    closed_at = models.DateTimeField(null=True)
    activity_at = models.DateTimeField()
    observed_at = models.DateTimeField()
    ledger_digest = models.CharField(max_length=64)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['account','attempt_key'], name='outcome_attempt_once')]
        indexes = [models.Index(fields=['account','activity_at']), models.Index(fields=['account','signal_key'])]


class SignalOutcome(models.Model):
    """Known execution attempts for one signal/account; not all channel messages."""
    account = models.ForeignKey('trading.TradingAccount', on_delete=models.PROTECT)
    signal_key = models.CharField(max_length=160)
    state = models.CharField(max_length=20)
    reason = models.CharField(max_length=80)
    allocations = models.JSONField(default=dict)
    totals = models.JSONField(default=dict)
    activity_at = models.DateTimeField()
    observed_at = models.DateTimeField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=['account','signal_key'], name='outcome_signal_once')]
        indexes = [models.Index(fields=['account','activity_at'])]


class ControllerEvidence(models.Model):
    """Owner workspace evidence: legacy logs cannot establish customer ownership."""
    owner = models.ForeignKey('accounts.User', on_delete=models.PROTECT)
    source_id = models.CharField(max_length=64)
    kind = models.CharField(max_length=12, choices=[(v, v) for v in ('status', 'halt', 'recovery', 'diagnostic')])
    occurred_at = models.DateTimeField()
    received_at = models.DateTimeField(auto_now_add=True)
    payload = models.JSONField()

    class Meta:
        ordering = ['-occurred_at', '-id']
        constraints = [models.UniqueConstraint(fields=['owner', 'source_id'], name='controller_evidence_once')]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError('Controller evidence is append-only')
        self.full_clean()
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError('Controller evidence cannot be deleted through the application')
