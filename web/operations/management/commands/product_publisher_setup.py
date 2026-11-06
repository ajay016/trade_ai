import json
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError, PermissionDenied
from django.core.management.base import BaseCommand, CommandError
from operations.publisher_setup import prepare


class Command(BaseCommand):
    help='Prepare and validate a publish-only Telegram transport identity; starts no collector or controller.'

    def add_arguments(self, parser):
        parser.add_argument('--owner',required=True)

    def handle(self,*args,**options):
        try:
            actor=get_user_model().objects.get(username=options['owner'])
            report=prepare(actor)
        except (ValidationError, PermissionDenied, get_user_model().DoesNotExist) as exc:
            raise CommandError(' '.join(exc.messages) if isinstance(exc,ValidationError) else 'Owner access required') from None
        self.stdout.write(json.dumps(report))
