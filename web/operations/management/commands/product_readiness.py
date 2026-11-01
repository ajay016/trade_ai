import json
from django.core.management.base import BaseCommand, CommandError
from operations.readiness import readiness_report


class Command(BaseCommand):
    help = "Print product release blockers without touching trading or ML"

    def add_arguments(self, parser):
        parser.add_argument("--require-release", action="store_true")

    def handle(self, *args, **options):
        report = readiness_report()
        self.stdout.write(json.dumps(report, indent=2))
        if options["require_release"] and not report["release_ready"]:
            raise CommandError("Product release acceptance is incomplete")
