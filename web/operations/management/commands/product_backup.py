import json
from django.core.management.base import BaseCommand, CommandError
from operations.backup import create_backup, verify_backup


class Command(BaseCommand):
    help = "Create or verify a backup of only the isolated local product database"

    def add_arguments(self, parser):
        parser.add_argument("action", choices=["create", "verify"])
        parser.add_argument("--bin", required=True)
        parser.add_argument("--archive")

    def handle(self, *args, **options):
        if options["action"] == "verify" and not options["archive"]:
            raise CommandError("verify requires --archive from the create output")
        result = create_backup(options["bin"]) if options["action"] == "create" else verify_backup(options["bin"], options["archive"])
        self.stdout.write(json.dumps(result, indent=2))
