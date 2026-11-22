from uuid import UUID

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from trading.account_removal import confirm_removal
from trading.models import TradingAccount


class Command(BaseCommand):
    help = 'Delete one confirmed broker account using the same checks as the owner panel.'

    def add_arguments(self, parser):
        parser.add_argument('--owner', required=True)
        parser.add_argument('--account', type=UUID, required=True)
        parser.add_argument('--confirm-label', required=True)

    def handle(self, **options):
        users = get_user_model()
        try:
            owner = users.objects.get(username=options['owner'], is_active=True, is_superuser=True)
            account = TradingAccount.visible_to(owner).get(pk=options['account'])
            pending = confirm_removal(owner, account, options['confirm_label'])
        except (users.DoesNotExist, TradingAccount.DoesNotExist) as exc:
            raise CommandError('Active owner and registered account required.') from exc
        except ValidationError as exc:
            raise CommandError(' '.join(exc.messages)) from exc
        self.stdout.write('Account removed. Terminal cleanup pending.' if pending else 'Account deleted.')
