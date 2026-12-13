import json
import os
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from billing.jobs import tick
from billing.maintenance import RENEWAL_AHEAD_HOURS


class Command(BaseCommand):
    help="Catch up monthly and completed daily profit invoices; never charge or send orders."

    def add_arguments(self, parser):
        parser.add_argument("--limit",type=int,default=100)
        parser.add_argument("--ahead-hours",type=int,default=RENEWAL_AHEAD_HOURS)

    def handle(self, **options):
        try:
            result=tick(limit=options["limit"],ahead_hours=options["ahead_hours"])
        except ValueError as exc:
            raise CommandError(str(exc)) from exc
        if os.name == "nt" and settings.LOCAL_COMPOSE:
            from billing.background import status
            from operations.pending_setup import process_pending, verify_native_setups
            if any(row.name == "capacity" and row.backend == "celery" for row in status()):
                process_pending(limit=min(20, options["limit"]), notifications=False, native_only=True)
            verify_native_setups(limit=min(20, options["limit"]))
        self.stdout.write(json.dumps(result,sort_keys=True))
