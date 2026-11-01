import json
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from reporting.controller_import import import_workspace


class Command(BaseCommand):
    help = 'Import saved owner controller evidence only; no trading process or broker calls.'

    def add_arguments(self, parser):
        parser.add_argument('--owner', required=True)

    def handle(self, *args, **options):
        try:
            owner = get_user_model().objects.get(username=options['owner'])
            result = import_workspace(owner, settings.BASE_DIR.parent/'data/p2')
        except get_user_model().DoesNotExist:
            raise CommandError('Owner login not found') from None
        except ValidationError as exc:
            raise CommandError('; '.join(exc.messages)) from None
        except OSError:
            raise CommandError('Controller source unavailable; no import performed') from None
        self.stdout.write(json.dumps(result))
