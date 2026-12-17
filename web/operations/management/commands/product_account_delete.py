from uuid import UUID

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from trading.account_removal import confirm_removal, process_deletions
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
            confirm_removal(owner, account, options['confirm_label'], schedule=False)
            process_deletions(account_id=account.pk)
        except (users.DoesNotExist, TradingAccount.DoesNotExist) as exc:
            raise CommandError('Active owner and registered account required.') from exc
        except ValidationError as exc:
            raise CommandError(' '.join(exc.messages)) from exc
        from operations.models import AccountDeletion, AccountManifestCleanup, TerminalCleanup
        if AccountDeletion.objects.filter(pk=account.pk).exists():
            self.stdout.write('Deletion queued for retry.')
        elif AccountManifestCleanup.objects.filter(pk=account.pk).exists():
            self.stdout.write('Account removed. File cleanup pending.')
        elif TerminalCleanup.objects.filter(account_id=account.pk).exists():
            self.stdout.write('Account removed. Terminal cleanup pending.')
        else:
            self.stdout.write('Account deleted.')
