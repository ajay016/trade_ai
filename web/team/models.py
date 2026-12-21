"""A team role adds scoped permissions to a personal login, never Django staff privileges."""
import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


class Membership(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                related_name="team_membership")
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                              related_name="team_members")
    grants = models.JSONField(default=dict)
    revision = models.PositiveIntegerField(default=1)
    generation = models.UUIDField(default=uuid.uuid4, editable=False)
    invited_at = models.DateTimeField(auto_now_add=True)
    accepted_at = models.DateTimeField(null=True)
    suspended_at = models.DateTimeField(null=True)
    digest = models.CharField(max_length=64, blank=True, editable=False)
    expires = models.DateTimeField(null=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=~models.Q(user=models.F("owner")),
                                              name="team_separate_identity")]

    @property
    def state(self):
        if self.suspended_at:
            return "Suspended"
        return "Active" if self.accepted_at else "Invited"

    @property
    def invite_warning(self):
        if self.state == "Invited":
            if not self.digest:
                return "Invitation not delivered"
            if not self.expires or self.expires <= timezone.now():
                return "Invitation expired"
        return ""

    def level(self, key):
        return self.grants.get(key, "none")


class Event(models.Model):
    member = models.ForeignKey(Membership, on_delete=models.PROTECT, related_name="events")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    at = models.DateTimeField(auto_now_add=True)
    action = models.CharField(max_length=64)
    feature = models.CharField(max_length=64, blank=True)
    target = models.CharField(max_length=80, blank=True)
    changes = models.JSONField(default=dict)
    request_id = models.UUIDField(null=True, unique=True)

    class Meta:
        ordering = ["-at", "-pk"]
