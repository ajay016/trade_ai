import uuid
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models.functions import Lower


class Country(models.Model):
    code = models.CharField(max_length=2, primary_key=True)
    name = models.CharField(max_length=120)

    class Meta:
        ordering = ('name',)


class User(AbstractUser):
    country = models.ForeignKey(Country, null=True, blank=True, on_delete=models.PROTECT)

    @property
    def workspace_name(self):
        return self.get_full_name() or self.email.partition('@')[0] or self.get_username()

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    email = models.EmailField(unique=True)
    timezone = models.CharField(max_length=64, default="UTC")
    ever_paid_at = models.DateTimeField(null=True, blank=True, editable=False)
    email_verified_at = models.DateTimeField(null=True, blank=True, editable=False)
    signup_pending = models.BooleanField(default=False, editable=False)

    class Meta:
        constraints = [models.UniqueConstraint(Lower("email"), name="user_email_case_insensitive")]


class CustomerNotice(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    author = models.ForeignKey(User, on_delete=models.PROTECT)
    subject = models.CharField(max_length=140)
    body = models.TextField(max_length=5000)
    # Keep old announcements readable and store the exact editable Quill operations for new ones.
    rich_body = models.JSONField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)


class NoticeDelivery(models.Model):
    class State(models.TextChoices):
        PENDING = "pending", "Queued"
        SENDING = "sending", "Sending"
        SENT = "sent", "Accepted"
        SKIPPED = "skipped", "Skipped"
        FAILED = "failed", "Failed"
        UNCERTAIN = "uncertain", "Check delivery"

    notice = models.ForeignKey(CustomerNotice, related_name="deliveries", on_delete=models.CASCADE)
    # Keep the snapshot independent of user deletion and never retain a former address.
    recipient = models.UUIDField()
    address_tag = models.CharField(max_length=64)
    state = models.CharField(max_length=10, choices=State, default=State.PENDING)
    attempts = models.PositiveSmallIntegerField(default=0)
    due_at = models.DateTimeField()
    attempted_at = models.DateTimeField(null=True)
    accepted_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=("notice", "recipient"), name="notice_recipient_once")]
        indexes = [models.Index(fields=("state", "due_at", "id"), name="notice_delivery_due")]


class LoginAttempt(models.Model):
    """Hashed username + client buckets; no passwords or raw login names in logs."""
    key = models.CharField(max_length=64, unique=True)
    failures = models.PositiveIntegerField(default=0)
    window_started_at = models.DateTimeField()


class IdentityMailer(models.Model):
    """Short, configuration-bound heartbeat from the communications worker."""
    checked_at = models.DateTimeField()
    signature = models.CharField(max_length=64, editable=False)


class IdentityDelivery(models.Model):
    """Durable, single-use delivery intent. Never store a token or a password."""
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    purpose = models.CharField(max_length=8, choices=(("verify", "Verify"), ("reset", "Reset")))
    signature = models.CharField(max_length=64, editable=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)


class EmailLoginCode(models.Model):
    user = models.OneToOneField(User, primary_key=True, on_delete=models.CASCADE)
    challenge_id = models.CharField(max_length=32)
    sent_at = models.DateTimeField()
    digest = models.CharField(max_length=64, editable=False)
    expires_at = models.DateTimeField()


class RootAuthenticator(models.Model):
    user = models.OneToOneField(User, on_delete=models.PROTECT)
    encrypted_secret = models.TextField(editable=False)
    version = models.UUIDField(default=uuid.uuid4, editable=False)
    confirmed = models.BooleanField(default=False)
    last_step = models.BigIntegerField(default=-1)
    failures = models.PositiveSmallIntegerField(default=0)
    locked_until = models.DateTimeField(null=True)


class AuthenticationAudit(models.Model):
    user = models.ForeignKey(User, on_delete=models.PROTECT)
    action = models.CharField(max_length=32)
    reason = models.CharField(max_length=300, blank=True)
    recorded_at = models.DateTimeField(auto_now_add=True)


class MfaRecoveryCode(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    device_version = models.UUIDField()
    digest = models.CharField(max_length=64, unique=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    used_at = models.DateTimeField(null=True, editable=False)
