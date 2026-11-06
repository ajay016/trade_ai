import json
from pathlib import Path
from django.contrib.auth import get_user_model
from django.core.exceptions import ObjectDoesNotExist,PermissionDenied,ValidationError
from django.core.management.base import BaseCommand,CommandError
from operations import account_configuration as service
from operations.models import AccountConfiguration
from operations.services import _root


class Command(BaseCommand):
    help='Review, prepare read-only, approve, export or revoke an exact account manifest. Never starts trading.'
    def add_arguments(self,p):
        p.add_argument('action',choices=['list','stage','prepare','approve','export','revoke','reconcile','routes','activate-terminal'])
        p.add_argument('--owner',required=True);p.add_argument('--account',required=True)
        p.add_argument('--configuration');p.add_argument('--file',type=Path);p.add_argument('--reviewed-digest')
    def handle(self,*args,**o):
        try:
            actor=get_user_model().objects.get(username=o['owner']);_root(actor)
            action=o['action'];account=o['account']
            if action=='list':
                result=list(AccountConfiguration.objects.filter(account_id=account).values('id','state','digest','code'))
            elif action=='stage':
                if not o['file']:raise ValidationError('CONFIGURATION_FILE_REQUIRED')
                with o['file'].open('rb') as stream:raw=stream.read(32769)
                row=service.stage(actor,account,raw);result=dict(configuration=str(row.pk),state=row.state,digest=row.digest,code=row.code)
            elif action=='activate-terminal':
                row=service.reconcile(actor,account,o['configuration'],activate_terminal=True)
                result=row.recovery_result
            elif action=='routes':result=service.routes(actor,account,o['configuration'],o['reviewed_digest'])
            elif action=='export':result=dict(path=str(service.export(actor,account,o['configuration'])))
            else:
                fn=getattr(service,action);args=[actor,account,o['configuration']]
                if action=='approve':args.append(o['reviewed_digest'])
                row=fn(*args);result=dict(configuration=str(row.pk),state=row.state,digest=row.digest,code=row.code)
        except (ObjectDoesNotExist,PermissionDenied,ValidationError,ValueError,TypeError,OSError) as error:
            code=error.messages[0] if isinstance(error,ValidationError) else 'ACCOUNT_CONFIGURATION_REQUEST_INVALID'
            raise CommandError(code) from None
        self.stdout.write(json.dumps(result,default=str))
