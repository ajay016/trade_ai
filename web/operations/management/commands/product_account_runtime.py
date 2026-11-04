import json
from django.contrib.auth import get_user_model
from django.core.exceptions import ObjectDoesNotExist,PermissionDenied,ValidationError
from django.core.management.base import BaseCommand,CommandError
from django.core.serializers.json import DjangoJSONEncoder
from operations.runtime_controls import control,status


class Command(BaseCommand):
    help='Owner runtime intent/status. No process launch, broker close or halt clearing.'
    def add_arguments(self,p):
        p.add_argument('action',choices=['status','start','stop','restart','close_only'])
        p.add_argument('--owner',required=True);p.add_argument('--account',required=True)
        p.add_argument('--request-id');p.add_argument('--reason')
    def handle(self,*args,**o):
        try:
            actor=get_user_model().objects.get(username=o['owner'])
            if o['action']!='status':
                control(actor,o['account'],o['action'],o['request_id'],o['reason'],source='cli')
            result=status(actor,o['account'])
        except (ObjectDoesNotExist,PermissionDenied,ValidationError,ValueError,TypeError) as error:
            code=error.messages[0] if isinstance(error,ValidationError) else 'OWNER_RUNTIME_REQUEST_INVALID'
            raise CommandError(code) from None
        self.stdout.write(json.dumps(result,cls=DjangoJSONEncoder))
