import json
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from trading.models import TradingAccount
from reporting.attribution import attribute_capture, read_stable
from reporting.management.commands.product_report_import import unique_object
from pathlib import Path


class Command(BaseCommand):
    help='Verify owner-demo broker deals against the saved native ledger; no orders or controller calls.'
    def add_arguments(self, parser):
        parser.add_argument('--account',required=True)
        parser.add_argument('--owner',required=True)
        parser.add_argument('--file',required=True)
    def handle(self,*args,**options):
        root=settings.BASE_DIR.parent
        try:
            owner=get_user_model().objects.get(username=options['owner'])
            account=TradingAccount.objects.get(pk=options['account'])
            source=Path(options['file']);source=source if source.is_absolute() else root/source
            capture=json.loads(read_stable(source),object_pairs_hook=unique_object)
            ledger=json.loads(read_stable(root/'data/p2/demo/owner_demo/native.json'),object_pairs_hook=unique_object)
            secret=(root/'.secrets/p2/owner_demo.key').read_bytes()
            result=attribute_capture(account,owner,capture,ledger,secret)
        except (OSError,ValueError,TypeError,KeyError,AttributeError,ValidationError,
                get_user_model().DoesNotExist,TradingAccount.DoesNotExist):
            raise CommandError('ATTRIBUTION_NOT_APPLIED: verify owner/account, stable capture and bound ledger; no trading changes') from None
        self.stdout.write(json.dumps(result))
