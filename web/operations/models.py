import uuid
from django.conf import settings
from django.db import models


class PlatformControl(models.Model):
    id = models.PositiveSmallIntegerField(primary_key=True, default=1)
    entries_blocked = models.BooleanField(default=True)
    stop_epoch = models.PositiveBigIntegerField(default=0)


class CommandBatch(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    request_id = models.UUIDField()
    action = models.CharField(max_length=16, choices=[("close_all", "Close all"), ("reconcile", "Reconcile")])
    scope = models.CharField(max_length=36)
    reason = models.CharField(max_length=300)
    simulated = models.BooleanField(default=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["actor", "request_id"], name="ops_owner_request_once")]


class AccountLease(models.Model):
    account = models.OneToOneField("trading.TradingAccount", primary_key=True, on_delete=models.PROTECT)
    worker = models.UUIDField()
    epoch = models.PositiveBigIntegerField(default=1)
    expires_at = models.DateTimeField()


class ExecutionCommand(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    batch = models.ForeignKey(CommandBatch, on_delete=models.PROTECT, related_name="commands")
    account = models.ForeignKey("trading.TradingAccount", on_delete=models.PROTECT)
    state = models.CharField(max_length=16, default="queued", choices=[(v, v) for v in (
        "queued", "dispatching", "acknowledged", "failed", "uncertain")])
    lease_epoch = models.PositiveBigIntegerField(null=True)
    result_code = models.CharField(max_length=40, blank=True)
    result_snapshot = models.JSONField(default=dict, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["created_at", "id"]
        constraints = [models.UniqueConstraint(fields=["batch", "account"], name="ops_batch_account_once")]


class CommandTransition(models.Model):
    command = models.ForeignKey(ExecutionCommand, on_delete=models.PROTECT, related_name="transitions")
    state = models.CharField(max_length=16)
    code = models.CharField(max_length=40)
    recorded_at = models.DateTimeField(auto_now_add=True)


class WorkerHost(models.Model):
    """Registered capacity; this release hosts observation workers only."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.SlugField(unique=True)
    mode = models.CharField(max_length=16, choices=[('simulation', 'Simulation'), ('mt5_readonly', 'MT5 read only')])
    capacity = models.PositiveSmallIntegerField(default=1)
    concurrency = models.PositiveSmallIntegerField(default=1)
    enabled = models.BooleanField(default=True)
    heartbeat_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(capacity__gte=1, capacity__lte=300), name='fleet_host_capacity_bounds'),
                       models.CheckConstraint(condition=models.Q(concurrency__gte=1, concurrency__lte=16), name='fleet_host_concurrency_bounds')]


class TerminalSlot(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    host = models.ForeignKey(WorkerHost, on_delete=models.PROTECT, related_name='slots')
    name = models.SlugField()
    terminal_path = models.CharField(max_length=500)
    broker = models.CharField(max_length=80)
    server = models.CharField(max_length=120)
    # Preconfigured real terminals are bound to one fingerprint. Automatic login
    # provisioning is a separate gate, never inferred from a matching broker name.
    fingerprint = models.CharField(max_length=64, blank=True)
    enabled = models.BooleanField(default=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['host', 'name'], name='fleet_slot_name_once'),
                       models.UniqueConstraint(fields=['host', 'terminal_path'], name='fleet_terminal_path_once')]


class AccountWorker(models.Model):
    account = models.OneToOneField('trading.TradingAccount', on_delete=models.PROTECT, primary_key=True)
    mode = models.CharField(max_length=16, default='mt5_readonly')
    enabled = models.BooleanField(default=True)
    slot = models.OneToOneField(TerminalSlot, on_delete=models.PROTECT, null=True, related_name='assignment')
    state = models.CharField(max_length=24, default='waiting_capacity')
    code = models.CharField(max_length=48, default='WAITING_CAPACITY')
    generation = models.PositiveBigIntegerField(default=0)
    token = models.UUIDField(null=True)
    lease_until = models.DateTimeField(null=True)
    next_attempt_at = models.DateTimeField(null=True)
    last_success_at = models.DateTimeField(null=True)
    failures = models.PositiveIntegerField(default=0)
    snapshot = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


class WorkerEvent(models.Model):
    worker = models.ForeignKey(AccountWorker, on_delete=models.PROTECT, related_name='events')
    code = models.CharField(max_length=48)
    generation = models.PositiveBigIntegerField()
    recorded_at = models.DateTimeField(auto_now_add=True)


class WorkerControlRequest(models.Model):
    """Immutable operator receipt, distinct from later worker observations."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    worker = models.ForeignKey(AccountWorker, on_delete=models.PROTECT, related_name='control_requests')
    request_id = models.UUIDField()
    action = models.CharField(max_length=16)
    reason = models.CharField(max_length=300)
    source = models.CharField(max_length=8)
    result_code = models.CharField(max_length=48)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['actor', 'request_id'], name='fleet_control_request_once')]


class BrokerTerminalTemplate(models.Model):
    """Owner-approved executable snapshot, never a logged-in terminal profile."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    host = models.ForeignKey(WorkerHost, on_delete=models.PROTECT)
    broker = models.CharField(max_length=80)
    sha256 = models.CharField(max_length=64)
    size = models.PositiveBigIntegerField()
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['host', 'broker'], name='fleet_broker_template_once')]


class TerminalPreparation(models.Model):
    account = models.OneToOneField('trading.TradingAccount', primary_key=True, on_delete=models.PROTECT)
    template = models.ForeignKey(BrokerTerminalTemplate, on_delete=models.PROTECT)
    slot = models.OneToOneField(TerminalSlot, on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    code = models.CharField(max_length=48, default='PREPARATION_RESERVED')
    detail = models.CharField(max_length=240, blank=True)
    attempts = models.PositiveIntegerField(default=0)
    next_attempt_at = models.DateTimeField(null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


class PreparationEvent(models.Model):
    preparation = models.ForeignKey(TerminalPreparation, on_delete=models.PROTECT, related_name='events')
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    code = models.CharField(max_length=48)
    detail = models.CharField(max_length=240, blank=True)
    source = models.CharField(max_length=8)
    recorded_at = models.DateTimeField(auto_now_add=True)


class BrokerEnrollment(models.Model):
    account = models.OneToOneField('trading.TradingAccount', primary_key=True, on_delete=models.PROTECT)
    host = models.ForeignKey(WorkerHost, on_delete=models.PROTECT)
    version = models.UUIDField(default=uuid.uuid4)
    protected_secret = models.BinaryField(editable=False)
    enabled = models.BooleanField(default=True)
    code = models.CharField(max_length=48, default='CREDENTIALS_ENROLLED')
    token = models.UUIDField(null=True)
    lease_until = models.DateTimeField(null=True)
    next_attempt_at = models.DateTimeField(null=True)
    verified_at = models.DateTimeField(null=True)
    failures = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


class EnrollmentEvent(models.Model):
    enrollment = models.ForeignKey(BrokerEnrollment, on_delete=models.PROTECT, related_name='events')
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT)
    code = models.CharField(max_length=48)
    recorded_at = models.DateTimeField(auto_now_add=True)
