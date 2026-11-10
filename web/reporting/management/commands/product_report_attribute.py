import json
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from trading.models import TradingAccount
from reporting.attribution import attribute_capture, attribute_product_capture, read_stable
from reporting.management.commands.product_report_import import unique_object
from pathlib import Path


class Command(BaseCommand):
    help='Verify account-bound deal links and rebuild TP1/TP2 and signal outcomes; no orders or controller calls.'
    def add_arguments(self, parser):
        parser.add_argument('--account',required=True)
        parser.add_argument('--owner',required=True)
        parser.add_argument('--file',required=True)
        parser.add_argument('--product-account',action='store_true',help='Use only this product account UUID workspace, never the legacy owner ledger')
    def handle(self,*args,**options):
        root=settings.BASE_DIR.parent
        try:
            owner=get_user_model().objects.get(username=options['owner'])
            account=TradingAccount.objects.get(pk=options['account'])
            source=Path(options['file']);source=source if source.is_absolute() else root/source
            capture=json.loads(read_stable(source),object_pairs_hook=unique_object)
            if options['product_account']:
                from operations.account_configuration import runtime_root
                folder=runtime_root()/'workspaces'/str(account.pk)
                paths=[folder/'binding.json',folder/'native.json']
                engine_path=folder/'engine.json'
                if engine_path.exists():paths.append(engine_path)
                if any(path.resolve()!=path.absolute() for path in paths):raise ValidationError('Redirected evidence')
                evidence=[json.loads(read_stable(path),object_pairs_hook=unique_object) for path in paths]
                binding,ledger=evidence[:2];engine=evidence[2] if len(evidence)==3 else None
                test_path=folder/'native.external-test.json'
                if test_path.exists() and test_path.resolve()!=test_path.absolute():raise ValidationError('Redirected test evidence')
                test_proof=json.loads(read_stable(test_path),object_pairs_hook=unique_object) if test_path.exists() else None
                result=attribute_product_capture(account,owner,capture,ledger,binding,settings.ACCOUNT_FINGERPRINT_KEY.encode(),engine=engine,test_proof=test_proof)
            else:
                ledger=json.loads(read_stable(root/'data/p2/demo/owner_demo/native.json'),object_pairs_hook=unique_object)
                secret=(root/'.secrets/p2/owner_demo.key').read_bytes()
                engine_path=root/'data/p2/demo/owner_demo/engine.json'
                engine=json.loads(read_stable(engine_path),object_pairs_hook=unique_object) if engine_path.exists() else None
                result=attribute_capture(account,owner,capture,ledger,secret,engine=engine)
        except (OSError,ValueError,TypeError,KeyError,AttributeError,ValidationError,
                get_user_model().DoesNotExist,TradingAccount.DoesNotExist):
            raise CommandError('ATTRIBUTION_NOT_APPLIED: verify owner/account, stable capture and bound ledger; no trading changes') from None
        self.stdout.write(json.dumps(result))
