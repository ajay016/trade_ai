from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management.base import BaseCommand, CommandError

from operations.telegram_channel import preview, repost


class Command(BaseCommand):
    help = 'Preview the public welcome. Supply --publish-revision with the preview revision to send once.'

    def add_arguments(self, parser):
        parser.add_argument('--owner-id', type=int, required=True)
        parser.add_argument('--publish-revision')

    def handle(self, *args, **options):
        users = get_user_model()
        try:
            actor = users.objects.get(pk=options['owner_id'])
            info = preview(actor)
            if options['publish_revision'] is None:
                self.stdout.write(f"@{info['channel']} · revision {info['revision']}")
                self.stdout.write(info['heading'] + '\n' + info['body'])
                if not info['configured']:
                    self.stdout.write('Channel bot is not configured.')
                if info['last']:
                    self.stdout.write('Last request · ' + info['last'].after['status'])
                return
            return repost(actor, revision=options['publish_revision'], confirmed=True)
        except (users.DoesNotExist, PermissionDenied):
            raise CommandError('Primary owner required.') from None
        except ValidationError as error:
            raise CommandError(error.messages[0]) from None
