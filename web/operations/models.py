import uuid
from django.conf import settings
from django.db import models


class TradeGroupSettings(models.Model):
    id = models.PositiveSmallIntegerField(primary_key=True, default=1)
    trades_per_group = models.PositiveSmallIntegerField(default=2, choices=[(2, "2 trades"), (3, "3 trades")])

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(trades_per_group__in=(2, 3)), name="ops_valid_group_size")]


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
    purpose = models.CharField(max_length=12, default='runtime')
    # Display evidence only. It never extends a lease or grants permission.
    remote_status = models.JSONField(null=True, blank=True)
    close_command = models.ForeignKey('ExecutionCommand', null=True, on_delete=models.PROTECT, related_name='+')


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


class CloseAllPlan(models.Model):
    batch = models.OneToOneField(CommandBatch, on_delete=models.PROTECT, primary_key=True)
    stop_epoch = models.PositiveBigIntegerField()
    expires_at = models.DateTimeField()


class CloseAllGrant(models.Model):
    command = models.ForeignKey(ExecutionCommand, on_delete=models.PROTECT, related_name='close_grants')
    effect_id = models.UUIDField()
    request_digest = models.CharField(max_length=64)
    worker = models.UUIDField()
    epoch = models.PositiveBigIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['command','effect_id'], name='close_effect_once')]


class WorkerHost(models.Model):
    """Registered capacity; this release hosts observation workers only."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    registration_order = models.BigIntegerField(unique=True, editable=False, db_default=models.Func(
        models.Value('operations_host_fifo_seq'), function='nextval', output_field=models.BigIntegerField()))
    name = models.SlugField(unique=True)
    display_name = models.CharField(max_length=80,blank=True)
    draining = models.BooleanField(default=False)
    mode = models.CharField(max_length=16, choices=[('simulation', 'Simulation'), ('mt5_readonly', 'MT5 read only')])
    capacity = models.PositiveSmallIntegerField(default=1)
    concurrency = models.PositiveSmallIntegerField(default=1)
    enabled = models.BooleanField(default=True)
    heartbeat_at = models.DateTimeField(null=True)

    @property
    def label(self):
        return self.display_name or ('This Windows computer' if self.name=='local-pc' else self.name.replace('-',' ').title())

    def used_slots(self):
        return self.slots.filter(parked__isnull=True).count()

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(capacity__gte=1, capacity__lte=300), name='fleet_host_capacity_bounds'),
                       models.CheckConstraint(condition=models.Q(concurrency__gte=1, concurrency__lte=16), name='fleet_host_concurrency_bounds')]


class WindowsSeat(models.Model):
    """One promised installation. A bound physical terminal consumes the same seat."""
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    host = models.ForeignKey(WorkerHost, on_delete=models.PROTECT, related_name='bookings')
    account = models.OneToOneField('trading.TradingAccount', null=True, on_delete=models.SET_NULL)


class PendingAccountSetup(models.Model):
    """Durable work for a credential-bearing submission received while hosting is full."""
    account = models.OneToOneField('trading.TradingAccount', primary_key=True, on_delete=models.CASCADE)
    state = models.CharField(max_length=16, default='waiting', db_index=True)
    protected_details = models.BinaryField(editable=False)
    expires_at = models.DateTimeField()
    submitted_at = models.DateTimeField(auto_now_add=True)
    retry_at = models.DateTimeField(db_index=True)
    delivery_started_at = models.DateTimeField(null=True)
    attempts = models.PositiveIntegerField(default=0)
    completed_email_at = models.DateTimeField(null=True)

    @property
    def display_state(self):
        return {'waiting': 'Waiting for setup', 'verifying': 'Verifying MT5 login',
                'connected': 'Connected', 'attention': 'Action needed',
                'cancelled': 'Setup cancelled'}.get(self.state, self.state)


class WorkerReleaseReport(models.Model):
    transfer_protocol = models.PositiveSmallIntegerField(default=0,db_default=0)
    host = models.OneToOneField(WorkerHost, primary_key=True, on_delete=models.CASCADE)
    target = models.CharField(max_length=64)
    active = models.CharField(max_length=64, blank=True)
    outcome = models.CharField(max_length=12)
    reported_at = models.DateTimeField()


class ServerHealthCheck(models.Model):
    host = models.OneToOneField(WorkerHost, primary_key=True, on_delete=models.CASCADE)
    challenge = models.UUIDField(default=uuid.uuid4)
    requested_at = models.DateTimeField()
    reported_at = models.DateTimeField(null=True)
    facts = models.JSONField(default=dict)


class SetupPlacementEvent(models.Model):
    request = models.ForeignKey(PendingAccountSetup, on_delete=models.CASCADE, related_name='placements')
    host = models.ForeignKey(WorkerHost, on_delete=models.SET_NULL, null=True)
    recorded_at = models.DateTimeField(auto_now_add=True)
    reason = models.CharField(max_length=32)


class TerminalTransfer(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    account = models.ForeignKey('trading.TradingAccount', on_delete=models.CASCADE)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    source = models.ForeignKey(WorkerHost, on_delete=models.PROTECT, related_name='outgoing_transfers')
    destination = models.ForeignKey(WorkerHost, on_delete=models.PROTECT, related_name='incoming_transfers')
    source_slot = models.ForeignKey('TerminalSlot', null=True, on_delete=models.SET_NULL, related_name='+')
    destination_slot = models.ForeignKey('TerminalSlot', null=True, on_delete=models.SET_NULL, related_name='+')
    template = models.ForeignKey('BrokerTerminalTemplate', on_delete=models.PROTECT)
    config = models.ForeignKey('AccountConfiguration', null=True, on_delete=models.SET_NULL)
    version = models.UUIDField()
    source_agent = models.UUIDField(null=True)
    sealed_source_login = models.BinaryField(default=bytes,editable=False)
    destination_agent = models.UUIDField()
    phase = models.CharField(max_length=16, default='export',choices=[('export','Waiting for source shutdown and journals'),
        ('import','Verifying account on destination'),('clean_target','Releasing destination'),('return_source','Returning to source'),
        ('complete','Complete'),('cancelled','Rolled back')])
    created_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True)
    destination_claimed = models.BooleanField(default=False)
    archive_hash = models.CharField(max_length=64, blank=True)
    size = models.PositiveIntegerField(default=0)
    issue = models.CharField(max_length=80, blank=True)

    @property
    def issue_message(self):
        return {
            'TRANSFER_SOURCE_BUSY':'Waiting for the source worker to finish its current operation.',
            'TRANSFER_EXPORT_FAILED':'The source could not verify or copy its saved state. Check its worker log.',
            'TRANSFER_IMPORT_FAILED':'Destination verification failed. Check its worker log or roll back the transfer.',
            'TRANSFER_CLEANUP_FAILED':'Waiting for the destination to confirm cleanup.',
            'TRANSFER_BINDING_CHANGED':'Account permissions or server settings changed. Rollback is in progress.',
            'TRANSFER_ROLLBACK_REQUESTED':'The owner requested rollback.',
        }.get(self.issue,'Waiting for a worker report.')

    class Meta:
        constraints = [models.UniqueConstraint(fields=['account'], condition=models.Q(finished_at=None),
            name='one_unfinished_terminal_move')]


class TransferPart(models.Model):
    transfer = models.ForeignKey(TerminalTransfer, on_delete=models.CASCADE, related_name='parts')
    number = models.PositiveIntegerField()
    encrypted = models.BinaryField(editable=False)
    digest = models.CharField(max_length=64)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['transfer','number'],name='terminal_move_part_once')]


class TrialRequest(models.Model):
    host_layout = models.JSONField(default=dict, db_default={})
    owner = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='trial_request')
    package = models.ForeignKey('billing.PackageVersion', on_delete=models.PROTECT)
    slots = models.PositiveIntegerField()
    state = models.CharField(max_length=12, default='pending', db_index=True)
    submitted_at = models.DateTimeField(auto_now_add=True)
    decided_at = models.DateTimeField(null=True)
    decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name='+')
    host = models.ForeignKey('WorkerHost', null=True, on_delete=models.SET_NULL)
    host_label = models.CharField(max_length=100, blank=True)

    class Meta:
        indexes = [models.Index(fields=['state', 'submitted_at', 'id'], name='trial_queue_order')]


class TrialNotification(models.Model):
    request = models.ForeignKey(TrialRequest, null=True, on_delete=models.CASCADE)
    change = models.OneToOneField('billing.BillingAudit', null=True, on_delete=models.CASCADE)
    kind = models.CharField(max_length=15)
    destination = models.CharField(max_length=254)
    delivery_started_at = models.DateTimeField(null=True)
    attempts = models.PositiveIntegerField(default=0)
    retry_at = models.DateTimeField(db_index=True)
    sent_at = models.DateTimeField(null=True)
    issue = models.CharField(max_length=80, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['request', 'kind', 'destination'], name='trial_notification_once'),
            models.CheckConstraint(name='trial_notification_source', condition=(
                models.Q(kind='change', change__isnull=False, request__isnull=True) |
                (~models.Q(kind='change') & models.Q(change__isnull=True, request__isnull=False)))),
        ]


class TrialTerminalRelease(models.Model):
    reason = models.CharField(max_length=12, default='trial', db_default='trial')
    account = models.OneToOneField('trading.TradingAccount', primary_key=True, on_delete=models.CASCADE)
    deadline = models.DateTimeField()
    revision = models.UUIDField(default=uuid.uuid4)
    restore_observer = models.BooleanField(default=False)
    claimed_at = models.DateTimeField(null=True)
    confirmed_at = models.DateTimeField(null=True)


class CapacityNotice(models.Model):
    allocation = models.JSONField(default=dict, db_default={})
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    stage = models.CharField(max_length=20)
    required = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['owner', 'stage'], condition=models.Q(resolved_at=None),
                                                name='one_open_capacity_notice')]


class CapacityDelivery(models.Model):
    notice = models.ForeignKey(CapacityNotice, on_delete=models.CASCADE, related_name='deliveries')
    channel = models.CharField(max_length=12)
    destination = models.CharField(max_length=254)
    delivery_started_at = models.DateTimeField(null=True)
    attempts = models.PositiveIntegerField(default=0)
    retry_at = models.DateTimeField(db_index=True)
    sent_at = models.DateTimeField(null=True)
    issue = models.CharField(max_length=80, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['notice', 'channel', 'destination'], name='capacity_delivery_once')]


class CapacitySettings(models.Model):
    email_enabled = models.BooleanField(default=True, db_default=True)
    extra_emails = models.TextField(blank=True)
    telegram_enabled = models.BooleanField(default=False)
    telegram_chat = models.TextField(blank=True, help_text='One private Telegram user ID per line.')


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


class ParkedTerminal(models.Model):
    """Retain the private installation and its original binding while releasing host capacity."""
    slot = models.OneToOneField(TerminalSlot, primary_key=True, on_delete=models.CASCADE, related_name='parked')
    was_enabled = models.BooleanField()


class AccountDeletion(models.Model):
    """A confirmed request survives a web or capacity worker restart."""
    account = models.OneToOneField('trading.TradingAccount', primary_key=True, on_delete=models.CASCADE)
    retry_at = models.DateTimeField(db_index=True)
    retrying = models.BooleanField(default=False)


class AccountManifestCleanup(models.Model):
    """Central exports outlive the account row and are independent of Windows slots."""
    account_id = models.UUIDField(primary_key=True)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    label = models.CharField(max_length=100)
    retry_at = models.DateTimeField(db_index=True)
    issue = models.CharField(max_length=16, blank=True)


class TerminalCleanup(models.Model):
    """Survives removal of the trading registration and keeps its slot reserved."""
    # A transferred account can have a private installation on several hosts.
    account_id = models.UUIDField(db_index=True)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    label = models.CharField(max_length=100)
    slot = models.OneToOneField(TerminalSlot, primary_key=True, on_delete=models.PROTECT)
    runtime_only = models.BooleanField(default=False)
    retry_at = models.DateTimeField(db_index=True)
    issue = models.CharField(max_length=32, blank=True)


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
    local_ledger_origin = models.BooleanField(default=False,db_default=False)
    account = models.OneToOneField('trading.TradingAccount', primary_key=True, on_delete=models.PROTECT)
    host = models.ForeignKey(WorkerHost, on_delete=models.PROTECT)
    capabilities = models.JSONField(default=dict,blank=True)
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


class SignalStream(models.Model):
    """Durable arrival order, independent of any account's execution state."""
    name = models.SlugField(unique=True)
    sequence = models.PositiveBigIntegerField(default=0)
    live_sequence = models.PositiveBigIntegerField(default=0)


class LiveSignalRoute(models.Model):
    stream = models.ForeignKey(SignalStream,on_delete=models.PROTECT)
    account = models.ForeignKey('trading.TradingAccount',on_delete=models.PROTECT)
    enabled = models.BooleanField(default=False)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    class Meta:
        constraints=[models.UniqueConstraint(fields=['stream','account'],name='live_signal_route_once')]


class LiveSignalReceipt(models.Model):
    stream = models.ForeignKey(SignalStream,on_delete=models.PROTECT)
    sequence = models.PositiveBigIntegerField()
    event_key = models.UUIDField()
    publisher = models.UUIDField()
    provider = models.CharField(max_length=40,default='')
    chat_id = models.BigIntegerField(null=True)
    payload = models.JSONField()
    digest = models.CharField(max_length=64)
    received_at = models.DateTimeField(auto_now_add=True)
    def save(self,*args,**kwargs):
        from django.core.exceptions import ValidationError
        if not self._state.adding:raise ValidationError('Live receipts are append-only')
        return super().save(*args,**kwargs)
    def delete(self,*args,**kwargs):
        from django.core.exceptions import ValidationError
        raise ValidationError('Retain receipt evidence')
    class Meta:
        constraints=[models.UniqueConstraint(fields=['stream','event_key'],name='live_event_once'),
                     models.UniqueConstraint(fields=['stream','sequence'],name='live_arrival_once')]


class SignalFallbackReview(models.Model):
    receipt = models.OneToOneField(LiveSignalReceipt, on_delete=models.CASCADE, related_name="fallback_review")
    revision_key = models.CharField(max_length=64, db_index=True)
    state = models.CharField(max_length=40)
    model = models.CharField(max_length=100, blank=True)
    deadline = models.DateTimeField()
    proposal = models.JSONField(default=dict)
    elapsed_ms = models.PositiveIntegerField(null=True)

    @property
    def proposed_actions(self):
        names = {"close": "Close", "move_sl": "Move stop-loss", "move_sl_to_entry": "Move stop-loss to entry",
                 "move_tp": "Move take-profit", "hold": "Hold"}
        for action in self.proposal.get("actions", []):
            scope = {"trade_group":"trade group", "all_on_side":"all groups on this side", "all_gold":"all managed gold positions", "unclear":"unclear scope"}
            allocation = {"all_open":"all open legs", "tp1":"TP1", "tp2":"TP2"}
            details = [names[action["action"]], scope[action["scope"]], allocation[action["allocation"]]]
            if action["side"] != "unspecified":
                details.append(action["side"].upper())
            if action["price"]:
                details.append(action["price"])
            yield dict(label=" · ".join(details), evidence=action["evidence"], condition=action["condition"])

    @property
    def explanation(self):
        return {
            "local_parser": "Handled by the local parser",
            "gold_weekend_closed": "Skipped during the gold market weekend closure",
            "candidate": "Eligible for interpretation",
            "ineligible_source": "Source ineligible for interpretation",
            "ineligible_text": "Text skipped by local checks",
            "no_trade_instruction": "No actionable trade wording",
            "report": "Channel result report",
            "running": "Interpreting channel message",
            "proposal": "Model proposed an instruction",
            "unclear": "Model found the instruction unclear",
            "no_instruction": "Model found no instruction",
            "expired": "Interpretation window expired",
            "duplicate": "Revision already considered",
            "superseded": "A newer channel message arrived",
            "cooldown": "API calls temporarily paused after a failure",
            "timeout": "OpenAI did not respond in time",
            "quota_or_rate_limit": "OpenAI quota or rate limit reached",
            "insufficient_quota": "OpenAI reported insufficient API credit or quota",
            "missing_key": "OpenAI key missing",
            "invalid_key": "OpenAI rejected the key",
            "permission_denied": "OpenAI denied the request",
            "refusal": "Model declined to interpret the message",
            "incomplete": "OpenAI returned an incomplete response",
            "invalid_output": "Response failed validation",
            "unavailable": "Could not reach OpenAI",
            "service_error": "OpenAI service error",
            "internal_error": "Interpreter failed",
        }.get(self.state, "Interpretation unavailable")


class SignalFallbackService(models.Model):
    """Singleton used only by interpreter processes; never locked by trading workers."""
    failures = models.PositiveIntegerField(default=0)
    cooldown_until = models.DateTimeField(null=True)
    busy_until = models.DateTimeField(null=True)
    active_review = models.ForeignKey(SignalFallbackReview, null=True, on_delete=models.SET_NULL)


class LiveSignalDelivery(models.Model):
    receipt = models.ForeignKey(LiveSignalReceipt,on_delete=models.PROTECT)
    account = models.ForeignKey('trading.TradingAccount',on_delete=models.PROTECT)
    state = models.CharField(max_length=16,default='queued')
    token = models.UUIDField(null=True)
    worker = models.UUIDField(null=True)
    epoch = models.PositiveBigIntegerField(null=True)
    lease_until = models.DateTimeField(null=True)
    attempts = models.PositiveIntegerField(default=0)
    outcome = models.CharField(max_length=64,blank=True)
    decision = models.JSONField(default=dict,blank=True)
    completed_at = models.DateTimeField(null=True)
    class Meta:
        constraints=[models.UniqueConstraint(fields=['receipt','account'],name='live_delivery_once')]
        indexes=[models.Index(fields=['account','state'])]


class LiveSignalRouteChange(models.Model):
    route = models.ForeignKey(LiveSignalRoute,on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    enabled = models.BooleanField()
    recorded_at = models.DateTimeField(auto_now_add=True)


class SignalRoute(models.Model):
    stream = models.ForeignKey(SignalStream, on_delete=models.PROTECT)
    account = models.ForeignKey('trading.TradingAccount', on_delete=models.PROTECT)
    enabled = models.BooleanField(default=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['stream','account'],name='signal_route_once')]


class SignalEnvelope(models.Model):
    stream = models.ForeignKey(SignalStream, on_delete=models.PROTECT)
    sequence = models.PositiveBigIntegerField()
    event_key = models.UUIDField()
    provider_message_id = models.PositiveBigIntegerField()
    kind = models.CharField(max_length=8,choices=[(v,v) for v in ('new','edit','delete')])
    reply_to = models.PositiveBigIntegerField(null=True)
    text = models.TextField()
    published_at = models.DateTimeField()
    received_at = models.DateTimeField(auto_now_add=True)
    digest = models.CharField(max_length=64)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)

    def save(self,*args,**kwargs):
        from django.core.exceptions import ValidationError
        if not self._state.adding:raise ValidationError('Message evidence is append-only; record a new revision')
        return super().save(*args,**kwargs)

    def delete(self,*args,**kwargs):
        from django.core.exceptions import ValidationError
        raise ValidationError('Retain message evidence and record a deletion event')

    class Meta:
        constraints = [models.UniqueConstraint(fields=['stream','event_key'],name='signal_event_once'),
                       models.UniqueConstraint(fields=['stream','sequence'],name='signal_arrival_once')]


class SignalRouteChange(models.Model):
    route = models.ForeignKey(SignalRoute,on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    enabled = models.BooleanField()
    recorded_at = models.DateTimeField(auto_now_add=True)


class SignalDelivery(models.Model):
    envelope = models.ForeignKey(SignalEnvelope, on_delete=models.PROTECT)
    account = models.ForeignKey('trading.TradingAccount', on_delete=models.PROTECT)
    # This queue is deliberately replay-only until the real adapter has its own
    # order intents, reconciliation and risk gates. A receipt is never an order.
    state = models.CharField(max_length=16,default='replay_queued')
    token = models.UUIDField(null=True)
    lease_until = models.DateTimeField(null=True)
    attempts = models.PositiveIntegerField(default=0)
    completed_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['envelope','account'],name='signal_account_delivery_once')]
        indexes = [models.Index(fields=['account','state'])]


class InterpretationBinding(models.Model):
    stream = models.OneToOneField(SignalStream, on_delete=models.PROTECT)
    provider = models.CharField(max_length=40)
    chat_id = models.BigIntegerField()
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)


class AccountInterpretation(models.Model):
    """Private language context, never broker positions or execution consent."""
    account = models.ForeignKey('trading.TradingAccount', on_delete=models.PROTECT)
    binding = models.ForeignKey(InterpretationBinding, on_delete=models.PROTECT)
    sequence = models.PositiveBigIntegerField(default=0)
    grammar = models.CharField(max_length=80, blank=True)
    context = models.JSONField(default=dict)
    code = models.CharField(max_length=48, default='NOT_PROCESSED')
    failures = models.PositiveIntegerField(default=0)
    retry_at = models.DateTimeField(null=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['account','binding'], name='account_interpretation_once')]


class InterpretationResult(models.Model):
    interpretation = models.ForeignKey(AccountInterpretation, on_delete=models.PROTECT)
    delivery = models.OneToOneField(SignalDelivery, on_delete=models.PROTECT)
    grammar = models.CharField(max_length=80)
    result = models.JSONField()
    recorded_at = models.DateTimeField(auto_now_add=True)


class InterpretationAttempt(models.Model):
    interpretation = models.ForeignKey(AccountInterpretation, on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    sequence = models.PositiveBigIntegerField()
    code = models.CharField(max_length=48)
    recorded_at = models.DateTimeField(auto_now_add=True)


class AccountOrderIntent(models.Model):
    """Per-allocation submission contract. Rehearsal only until broker wiring."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    account = models.ForeignKey('trading.TradingAccount', on_delete=models.PROTECT)
    source = models.ForeignKey(InterpretationResult, on_delete=models.PROTECT)
    request_key = models.UUIDField()
    semantic_key = models.CharField(max_length=64)
    allocation = models.PositiveSmallIntegerField()
    operation = models.CharField(max_length=12)
    request = models.JSONField()
    digest = models.CharField(max_length=64)
    # Never let a rehearsal acknowledgement certify an actual broker action.
    rehearsal = models.BooleanField(default=True, editable=False)
    state = models.CharField(max_length=16, default='queued')
    attempt_token = models.UUIDField(null=True)
    worker = models.UUIDField(null=True)
    epoch = models.PositiveBigIntegerField(null=True)
    attempts = models.PositiveIntegerField(default=0)
    valid_until = models.DateTimeField()
    code = models.CharField(max_length=48, default='REHEARSAL_INTENT_RECORDED')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['account','request_key'],name='account_order_intent_once'),
                       models.UniqueConstraint(fields=['account','semantic_key'],name='account_order_effect_once'),
                       models.CheckConstraint(condition=models.Q(allocation__in=[1,2]),name='account_order_allocation')]


class OrderIntentEvent(models.Model):
    intent = models.ForeignKey(AccountOrderIntent, on_delete=models.PROTECT, related_name='events')
    state = models.CharField(max_length=16)
    code = models.CharField(max_length=48)
    attempt_token = models.UUIDField(null=True)
    evidence = models.JSONField(default=dict)
    recorded_at = models.DateTimeField(auto_now_add=True)


class AccountExecutionApproval(models.Model):
    """Exact account/policy binding; no approvals are inferred from enrollment."""
    account = models.OneToOneField('trading.TradingAccount', primary_key=True, on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    slot = models.ForeignKey(TerminalSlot, on_delete=models.PROTECT)
    terminal_path = models.CharField(max_length=500)
    enrollment_version = models.UUIDField()
    identity_fingerprint = models.CharField(max_length=64)
    account_key = models.CharField(max_length=64)
    settings_digest = models.CharField(max_length=64)
    manifest_digest = models.CharField(max_length=64, blank=True, default='')
    enabled = models.BooleanField(default=False)
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)


class NativeGrantEvent(models.Model):
    """Authorization evidence only; a grant is never evidence of a broker fill."""
    account = models.ForeignKey('trading.TradingAccount', on_delete=models.PROTECT)
    worker = models.UUIDField()
    epoch = models.PositiveBigIntegerField()
    operation = models.CharField(max_length=20)
    request_digest = models.CharField(max_length=64)
    code = models.CharField(max_length=48)
    expires_at = models.DateTimeField(null=True)
    recorded_at = models.DateTimeField(auto_now_add=True)


class AccountRuntimeControl(models.Model):
    account = models.OneToOneField('trading.TradingAccount', primary_key=True, on_delete=models.PROTECT)
    desired = models.CharField(max_length=12, default='stopped')
    close_command = models.ForeignKey(ExecutionCommand, null=True, on_delete=models.PROTECT, related_name='+')
    revision = models.PositiveBigIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)


class RuntimeControlEvent(models.Model):
    account = models.ForeignKey('trading.TradingAccount', on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    request_id = models.UUIDField()
    action = models.CharField(max_length=12)
    reason = models.CharField(max_length=300)
    source = models.CharField(max_length=8)
    revision = models.PositiveBigIntegerField()
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['actor','request_id'],name='runtime_control_once')]


class AccountProcess(models.Model):
    """Process evidence, never a claim that broker state is reconciled."""
    account = models.OneToOneField('trading.TradingAccount',primary_key=True,on_delete=models.PROTECT)
    host = models.ForeignKey(WorkerHost,on_delete=models.PROTECT)
    supervisor = models.UUIDField()
    revision = models.PositiveBigIntegerField()
    pid = models.PositiveIntegerField(null=True)
    state = models.CharField(max_length=16)
    mode = models.CharField(max_length=12, default='runtime')
    code = models.CharField(max_length=64)
    exit_code = models.IntegerField(null=True)
    observed_at = models.DateTimeField(auto_now=True)
    recovery_attempts = models.PositiveSmallIntegerField(default=0)
    next_recovery_at = models.DateTimeField(null=True)


class AccountRecoveryEvent(models.Model):
    account = models.ForeignKey('trading.TradingAccount',on_delete=models.PROTECT)
    revision = models.PositiveBigIntegerField()
    attempt = models.PositiveSmallIntegerField()
    code = models.CharField(max_length=64)
    recorded_at = models.DateTimeField(auto_now_add=True)


class ResourceObservation(models.Model):
    """Bounded OS-only observation; independent of trading lifecycle."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    request_id = models.UUIDField()
    machine = models.CharField(max_length=255)
    started_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    stopped_at = models.DateTimeField(null=True)
    interval_seconds = models.PositiveSmallIntegerField(default=15)
    state = models.CharField(max_length=12,default='ACTIVE')
    last_attempt_slot = models.IntegerField(default=-1)
    failures = models.PositiveSmallIntegerField(default=0)
    last_error = models.CharField(max_length=64,blank=True)

    class Meta:
        constraints=[models.UniqueConstraint(fields=['actor','request_id'],name='resource_observation_request_once'),
            models.UniqueConstraint(fields=['actor'],condition=models.Q(state='ACTIVE'),name='one_active_resource_observation')]


class TerminalResourceSample(models.Model):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    request_id = models.UUIDField()
    report = models.JSONField()
    recorded_at = models.DateTimeField(auto_now_add=True)
    observation = models.ForeignKey(ResourceObservation,null=True,on_delete=models.PROTECT,related_name='samples')
    observation_slot = models.PositiveSmallIntegerField(null=True)

    class Meta:
        constraints=[models.UniqueConstraint(fields=['actor','request_id'],name='terminal_resource_request_once'),
            models.UniqueConstraint(fields=['observation','observation_slot'],name='resource_observation_slot_once')]


class AccountConfiguration(models.Model):
    """Immutable settings proposal; preparation evidence is never order evidence."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    account = models.ForeignKey('trading.TradingAccount', on_delete=models.PROTECT)
    renewal_preset = models.ForeignKey('BrokerAutomationPreset',null=True,on_delete=models.SET_NULL)
    renewal_policy_digest = models.CharField(max_length=64,blank=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    manifest = models.JSONField()
    digest = models.CharField(max_length=64)
    enrollment_version = models.UUIDField()
    state = models.CharField(max_length=16, default='DRAFT')
    check_token = models.UUIDField(null=True)
    check_until = models.DateTimeField(null=True)
    prepared_at = models.DateTimeField(null=True)
    account_key = models.CharField(max_length=64, blank=True)
    recovery_result = models.JSONField(default=dict)
    code = models.CharField(max_length=64, default='CONFIGURATION_REVIEW_REQUIRED')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['account','digest'], name='account_configuration_once')]


class ConfigurationEvent(models.Model):
    configuration = models.ForeignKey(AccountConfiguration, on_delete=models.PROTECT, related_name='events')
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    action = models.CharField(max_length=16)
    code = models.CharField(max_length=64)
    recorded_at = models.DateTimeField(auto_now_add=True)

class BrokerAutomationPreset(models.Model):
    """Reviewed connection and trading policy shared by matching accounts on this host."""
    template = models.ForeignKey(BrokerTerminalTemplate,on_delete=models.PROTECT)
    server = models.CharField(max_length=120)
    renew_while_active = models.BooleanField(default=False)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    policy = models.JSONField()
    class Meta:
        constraints=[models.UniqueConstraint(fields=['template','server'],name='automation_template_server_once')]
