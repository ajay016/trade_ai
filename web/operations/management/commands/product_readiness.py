import json
from django.core.management.base import BaseCommand, CommandError
from operations.readiness import readiness_report


class Command(BaseCommand):
    help = "Print product release blockers without touching trading or ML"

    def add_arguments(self, parser):
        actions = parser.add_mutually_exclusive_group()
        actions.add_argument("--require-release", action="store_true")
        actions.add_argument("--check-exness", action="store_true", help="Check signed partner-report access from this host")
        actions.add_argument("--trading", action="store_true", help="Check the signal path without activating any account")
        parser.add_argument("--owner", help="Active owner username for the trading or Exness check")

    def handle(self, *args, **options):
        if options["check_exness"] or options["trading"]:
            from django.contrib.auth import get_user_model
            from operations.readiness import check_partner_report
            actor = get_user_model().objects.filter(username=options["owner"], is_active=True, is_superuser=True).first()
            if actor is None:
                raise CommandError("Specify an active owner with --owner.")
            if options["trading"]:
                from operations.readiness import trading_report
                self.stdout.write(json.dumps(trading_report(actor), indent=2))
                return
            result = check_partner_report(actor)
            if not result["ok"]:
                raise CommandError(result["detail"])
            self.stdout.write(result["detail"])
            return
        report = readiness_report()
        self.stdout.write(json.dumps(report, indent=2))
        if options["require_release"] and not report["release_ready"]:
            raise CommandError("Product release acceptance is incomplete")
