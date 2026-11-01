import json
from django.core.management.base import BaseCommand, CommandError
from billing.maintenance import renewals


class Command(BaseCommand):
    help="Create due product renewal invoices only; never charge or send orders."

    def add_arguments(self, parser):
        parser.add_argument("--limit",type=int,default=100)
        parser.add_argument("--ahead-hours",type=int,default=24)

    def handle(self, **options):
        try:
            result=renewals(limit=options["limit"],ahead_hours=options["ahead_hours"])
        except ValueError as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(json.dumps(result,sort_keys=True))
