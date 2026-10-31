import uuid
from django.conf import settings
from django.db import models


class TradingAccount(models.Model):
    """Metadata only. No credentials, MT5 imports or broker execution in Phase 8.1."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    label = models.CharField(max_length=100)
    broker = models.CharField(max_length=80)
    server = models.CharField(max_length=120)
    masked_login = models.CharField(max_length=20)
    environment = models.CharField(max_length=8, choices=[("demo", "Demo"), ("live", "Live")], default="demo")
    status = models.CharField(max_length=16, default="not_connected", editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]

    @classmethod
    def visible_to(cls, user):
        # Staff membership is not root permission; default scope is the owner.
        return cls.objects.all() if user.is_superuser else cls.objects.filter(owner=user)
