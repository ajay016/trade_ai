"""Small first-party aggregates. No click IDs, IP addresses or raw URLs."""
from django.conf import settings
from django.db import models


class Campaign(models.Model):
    SOURCES = (("telegram", "Telegram"), ("facebook", "Facebook"),
               ("instagram", "Instagram"), ("direct", "Direct / unknown"))
    source = models.CharField(max_length=12, choices=SOURCES)
    medium = models.CharField(max_length=24)
    name = models.CharField(max_length=48)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["source", "medium", "name"], name="marketing_campaign_key")]


class Placement(models.Model):
    campaign = models.ForeignKey(Campaign, on_delete=models.CASCADE)
    content = models.CharField(max_length=48)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["campaign", "content"], name="marketing_content_key")]


class Visit(models.Model):
    placement = models.ForeignKey(Placement, on_delete=models.CASCADE)
    day = models.DateField(db_index=True)
    count = models.PositiveBigIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["placement", "day"], name="marketing_visit_day")]


class Signup(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, primary_key=True)
    placement = models.ForeignKey(Placement, on_delete=models.PROTECT)
    day = models.DateField(db_index=True)
    # Leave previous registrations unmarked. Missing historical observations
    # are not evidence that somebody abandoned a page.
    journey_started_at = models.DateTimeField(null=True)
    packages_at = models.DateTimeField(null=True)
    trial_offered_at = models.DateTimeField(null=True)
    trial_visible_at = models.DateTimeField(null=True)
    trial_clicked_at = models.DateTimeField(null=True)
    trial_error_at = models.DateTimeField(null=True)
    account_added_at = models.DateTimeField(null=True)


class Spend(models.Model):
    """Versioned daily totals, never money movements."""
    UNITS = (("USD", "USD"), ("GRAM", "Gram"))
    campaign = models.ForeignKey(Campaign, on_delete=models.PROTECT, related_name="daily_costs")
    day = models.DateField(db_index=True)
    amount = models.DecimalField(max_digits=13, decimal_places=4)
    currency = models.CharField(max_length=4, choices=UNITS)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    recorded_at = models.DateTimeField(auto_now_add=True)
    current = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["campaign", "day"], condition=models.Q(current=True),
                                    name="marketing_current_spend"),
            models.CheckConstraint(condition=models.Q(amount__gte=0), name="marketing_positive_spend"),
        ]
