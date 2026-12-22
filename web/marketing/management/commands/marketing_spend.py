from django.core.exceptions import PermissionDenied
from django.core.management.base import BaseCommand, CommandError

from accounts.models import User
from marketing.models import Campaign, Spend
from marketing.services import SpendForm, record_spend


class Command(BaseCommand):
    help = "Record a marketing campaign's daily spend. This never sends money."

    def add_arguments(self, parser):
        parser.add_argument("--owner-id", type=int, required=True)
        parser.add_argument("--campaign-id", type=int, required=True)
        parser.add_argument("--day", required=True)
        parser.add_argument("--amount", required=True)
        parser.add_argument("--currency", choices=dict(Spend.UNITS), required=True)
        parser.add_argument("--replace", action="store_true")

    def handle(self, owner_id, campaign_id, **options):
        form = SpendForm(options)
        try:
            row = record_spend(User.objects.get(pk=owner_id), campaign_id, form)
        except (User.DoesNotExist, Campaign.DoesNotExist, PermissionDenied):
            raise CommandError("Check owner and campaign IDs.") from None
        if not row:
            raise CommandError(form.errors.as_text())
        return f"Recorded {row.amount} {row.currency} for campaign {row.campaign_id} on {row.day}."
