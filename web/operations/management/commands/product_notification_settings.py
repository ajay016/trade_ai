import json

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management.base import BaseCommand, CommandError
from operations import notifications


class Command(BaseCommand):
    help = 'Inspect, replace or test the saved owner alert destinations.'

    def add_arguments(self, parser):
        parser.add_argument('--owner', required=True)
        parser.add_argument('action', choices=['show','save','email','telegram'])
        parser.add_argument('--recipient', action='append', default=[])
        parser.add_argument('--chat', action='append', default=[], help='Private user ID. Repeat for each Telegram recipient.')
        parser.add_argument('--enable-email', action='store_true')
        parser.add_argument('--enable-telegram', action='store_true')
        parser.add_argument('--confirm-removal', action='store_true')
        parser.add_argument('--revision')

    def handle(self, **options):
        try:
            actor = get_user_model().objects.get(username=options['owner'])
            config = notifications.current(actor)
            action = options['action']
            if action == 'save':
                chats = options['chat']
                config = notifications.save(actor, dict(email_enabled=options['enable_email'],
                    extra_emails='\n'.join(options['recipient']), telegram_enabled=options['enable_telegram'],
                    telegram_chat=chats if isinstance(chats, str) else '\n'.join(chats)),
                    options['revision'], confirmed=options['confirm_removal'])
            elif action != 'show':
                return notifications.test_channel(actor, action, options['revision'])
            return json.dumps(dict(**notifications.summary(config), revision=notifications.revision(config),
                                   recipients=config.extra_emails.split(), chat=config.telegram_chat,
                                   chats=config.telegram_chat.splitlines()))
        except (get_user_model().DoesNotExist, PermissionDenied):
            raise CommandError('An active owner is required.') from None
        except ValidationError as exc:
            raise CommandError(' '.join(exc.messages)) from None
