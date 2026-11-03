import json
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError, PermissionDenied
from django.core.management.base import BaseCommand, CommandError
from operations.controls import relocate_observer
from operations.models import AccountWorker


class Command(BaseCommand):
    help = 'Read-only identity verification before replacing an existing observer terminal path.'

    def add_arguments(self, parser):
        parser.add_argument('--owner', required=True)
        parser.add_argument('--account', required=True)
        parser.add_argument('--terminal-path', required=True)

    def handle(self, *args, **options):
        try:
            actor = get_user_model().objects.get(username=options['owner'])
            result = relocate_observer(actor, options['account'], options['terminal_path'])
        except (ValidationError, PermissionDenied, AccountWorker.DoesNotExist, get_user_model().DoesNotExist) as exc:
            raise CommandError(' '.join(exc.messages) if isinstance(exc,ValidationError) else 'Authorized owner and existing worker required') from None
        self.stdout.write(json.dumps(result))
