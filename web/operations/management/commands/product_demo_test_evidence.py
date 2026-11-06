import hashlib
import hmac
import re
from pathlib import Path
import subprocess
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand,CommandError
from operations.account_configuration import runtime_root
from operations.account_supervisor import private_env
from operations.services import _root
from trading.models import TradingAccount
import json


class Command(BaseCommand):
    help='Register reconciled, closed isolated test deals against the same product demo identity; never sends orders.'
    def add_arguments(self,p):
        p.add_argument('--owner',required=True)
        p.add_argument('--run',required=True)
    def handle(self,*args,**o):
        owner=get_user_model().objects.get(username=o['owner'])
        _root(owner)
        if not re.fullmatch(r'acceptance_demo_\d{8}_\d{6}_[a-f0-9]{6}',o['run']):
            raise CommandError('Select an isolated local demo acceptance run.')
        root=settings.BASE_DIR.parent
        source=root/'data/product_platform/acceptance'/o['run']/'runtime/workspaces'
        code=('import json,sys; from trading_app.p2.demo.test_deal_proof import register; '
              "s,t,k=json.load(sys.stdin); print(register(s,t,bytes.fromhex(k)))")
        for folder in source.iterdir():
            if not (folder/'binding.json').is_file():continue
            identity=json.loads((folder/'binding.json').read_text())['identity_fingerprint']
            account=TradingAccount.objects.get(owner=owner,identity_fingerprint=identity,environment='demo')
            target=runtime_root()/'workspaces'/str(account.pk)
            secret=hmac.new(settings.ACCOUNT_FINGERPRINT_KEY.encode(),str(account.pk).encode(),hashlib.sha256).hexdigest()
            result=subprocess.run([str(root/'venv/Scripts/python.exe'),'-c',code],env=private_env(),cwd=root,
                input=json.dumps([str(folder),str(target),secret]),capture_output=True,text=True,timeout=15)
            if result.returncode:raise CommandError('Closed test evidence could not be verified for '+account.broker)
            self.stdout.write(f'{account.broker}: {int(result.stdout)} closed test deal tickets registered.')
