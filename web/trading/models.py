import uuid
from django.conf import settings
from django.db import models
from django.db.models.functions import Lower


class Broker(models.Model):
    """Admin-managed broker names; customers supply their own MT5 server."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=80)
    active = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name', 'id']
        constraints = [models.UniqueConstraint(Lower('name'), name='broker_name_once')]

    def __str__(self):
        return self.name


class BrokerEvent(models.Model):
    broker = models.ForeignKey(Broker, on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    active = models.BooleanField()
    recorded_at = models.DateTimeField(auto_now_add=True)


class BrokerServer(models.Model):
    """Owner-managed registration choices, never proof of broker connectivity."""
    id=models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    broker=models.CharField(max_length=80)
    server=models.CharField(max_length=120)
    environment=models.CharField(max_length=8,choices=[('demo','Demo'),('live','Real')])
    active=models.BooleanField(default=True)
    updated_at=models.DateTimeField(auto_now=True)

    class Meta:
        ordering=['broker','server','environment','id']
        constraints=[models.UniqueConstraint(Lower('broker'),Lower('server'),'environment',name='broker_server_environment_once')]

    def __str__(self):return f'{self.broker} · {self.server} · {self.get_environment_display()}'


class BrokerCatalogueEvent(models.Model):
    entry=models.ForeignKey(BrokerServer,on_delete=models.PROTECT)
    actor=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    active=models.BooleanField()
    recorded_at=models.DateTimeField(auto_now_add=True)


class TradingAccount(models.Model):
    """Metadata only. No credentials, MT5 imports or broker execution in Phase 8.1."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    # A separate slot, never a paid subscription seat. Existing rows stay unchanged.
    team_included = models.BooleanField(default=False, editable=False)
    label = models.CharField(max_length=100)
    broker = models.CharField(max_length=80)
    server = models.CharField(max_length=120)
    masked_login = models.CharField(max_length=20)
    environment = models.CharField(max_length=8, choices=[("demo", "Demo"), ("live", "Live")], default="demo")
    status = models.CharField(max_length=16, default="not_connected", editable=False)
    identity_fingerprint = models.CharField(max_length=64,unique=True,null=True,editable=False)
    pending_fingerprint = models.CharField(max_length=64,null=True,editable=False)
    partner_status = models.CharField(max_length=16, blank=True, default='', editable=False)
    partner_checked_at = models.DateTimeField(null=True, editable=False)
    identity_claim_key = models.CharField(max_length=64,null=True,editable=False)

    @property
    def saved_type_error(self):
        from .catalogue import REGISTRATION_BROKER, server_type_error
        if self.identity_fingerprint or self.broker.casefold() != REGISTRATION_BROKER.casefold():
            return ''
        return server_type_error(self.server, self.environment)

    @property
    def effective_partner_status(self):
        # Older running accounts missed the original partner-status backfill.
        if (not self.partner_status and self.environment == 'live'
                and self.broker.strip().casefold() == 'exness' and not self.owner.is_superuser):
            return 'pending'
        return self.partner_status

    @property
    def partner_feedback(self):
        from .partner_verification import MESSAGES
        state = self.effective_partner_status
        if not state:
            return None
        # Admission is evidence of a report match only. Never promote it to
        # ownership proof or use this presentation state to authorize trading.
        if state == 'pending' and not self.identity_fingerprint and getattr(self, 'partneradmission', None):
            return {'state': 'affiliated', 'title': 'Exness partner affiliation confirmed',
                    'detail': 'Your account appeared in our Exness partner report when you added it. '
                              'We still need to verify your MT5 login before you can activate trading.'}
        title, detail = MESSAGES.get(state, MESSAGES['unavailable'])
        return {'state': state, 'title': title, 'detail': detail}

    @property
    def partner_message(self):
        from .partner_verification import MESSAGES
        return ' '.join(MESSAGES.get(self.effective_partner_status, ()))

    @property
    def enrollment_fingerprint(self):
        return self.identity_fingerprint or self.pending_fingerprint

    creation_request_id = models.UUIDField(null=True,editable=False)
    lot_overrides = models.JSONField(default=list, blank=True)
    lot_revision = models.PositiveIntegerField(default=0)
    channel_lot_increases = models.BooleanField(default=False)
    creation_digest = models.CharField(max_length=64,blank=True,editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
        constraints=[
            models.UniqueConstraint(fields=["owner","creation_request_id"],name="account_creation_once_per_owner"),
            models.UniqueConstraint(fields=["owner"], condition=models.Q(team_included=True),
                                    name="one_team_account_per_owner"),
            models.CheckConstraint(condition=models.Q(team_included=False) | models.Q(environment="live", broker__iexact="exness"),
                                   name="team_account_real_exness"),
        ]

    @classmethod
    def visible_to(cls, user):
        # Staff membership is not root permission; default scope is the owner.
        return cls.objects.all() if user.is_superuser else cls.objects.filter(owner=user)


class PartnerAdmission(models.Model):
    """Preflight evidence only. It must never authorize trading or bind a client."""
    account = models.OneToOneField(TradingAccount, primary_key=True, on_delete=models.CASCADE)
    client_uid = models.UUIDField(db_index=True)
    checked_at = models.DateTimeField()


class ExnessClientClaim(models.Model):
    # Persists when a trading account is removed so re-registration cannot reset attribution.
    client_uid = models.UUIDField(primary_key=True)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    conflicting_profiles = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name="conflicting_exness_claims", blank=True)


class AccountIdentityClaim(models.Model):
    key = models.CharField(max_length=64, primary_key=True)
    account = models.OneToOneField(TradingAccount, on_delete=models.CASCADE)
    expires_at = models.DateTimeField(null=True)
    verified = models.BooleanField(default=False)
