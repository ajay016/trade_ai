"""Private pipe used by deploy/transfer_trading.py. Never accept secrets on argv."""
import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from operations.trading_transfer import TransferError, export_reviewed, import_reviewed


class Command(BaseCommand):
    help = 'Transfer reviewed broker settings over a private deployment pipe, without account access.'

    def add_arguments(self, parser):
        parser.add_argument('action', choices=('export', 'check', 'apply'))
        parser.add_argument('--broker', required=True)
        parser.add_argument('--owner')
        parser.add_argument('--worker')

    def handle(self, *args, **options):
        sys.path.insert(0, str(settings.BASE_DIR.parent / 'src'))
        try:
            broker = options['broker'].casefold()
            if options['action'] == 'export':
                if self.stdout.isatty() or not settings.DEBUG or os.getenv('WEB_LOCAL_COMPOSE') != '1':
                    raise TransferError('Export requires the local Compose project and a private pipe.')
                result = export_reviewed(broker)
            else:
                import grp
                if not options['owner'] or not options['worker'] or sys.stdin.isatty() or os.geteuid() != 0:
                    raise TransferError('Use the Linux deployment pipe with an owner and destination worker.')
                owner = get_user_model().objects.get(username=options['owner'], is_active=True, is_superuser=True)
                # The root operator must not create the service user's account workspace.
                original = settings.ACCOUNT_RUNTIME_ROOT
                with TemporaryDirectory() as folder:
                    try:
                        settings.ACCOUNT_RUNTIME_ROOT = Path(folder)
                        result = import_reviewed(owner, options['worker'], broker, sys.stdin.buffer.read(32769),
                                                 apply=options['action'] == 'apply', gid=grp.getgrnam('tradehum').gr_gid)
                    finally:
                        settings.ACCOUNT_RUNTIME_ROOT = original
            self.stdout.write(json.dumps(result, sort_keys=True))
        except TransferError as exc:
            raise CommandError(str(exc)) from None
        except Exception as exc:
            # Malformed data and database errors can contain sensitive values.
            raise CommandError(f'Trading transfer failed ({type(exc).__name__}). Check the source and target.') from None
