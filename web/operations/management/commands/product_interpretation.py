import json
from django.contrib.auth import get_user_model
from django.core.exceptions import ObjectDoesNotExist,PermissionDenied,ValidationError
from django.core.management.base import BaseCommand,CommandError
from operations.interpretation import bind,process_once,retry,tick
from operations.models import AccountInterpretation
from operations.services import _root


class Command(BaseCommand):
    help='Interpret routed replay messages privately per account; never sends orders.'

    def add_arguments(self,p):
        p.add_argument('action',choices=['bind','step','retry','status','tick'])
        p.add_argument('--owner',required=True);p.add_argument('--stream',required=True)
        p.add_argument('--account');p.add_argument('--provider',choices=['fxtradingvision','fxtradingvision_vip'])
        p.add_argument('--chat-id',type=int)

    def handle(self,*args,**o):
        try:
            actor=get_user_model().objects.get(username=o['owner']);_root(actor)
            if o['action']=='bind':
                row=bind(actor,o['stream'],o['provider'],o['chat_id'])
                result={'status':'INTERPRETER_BOUND','provider':row.provider,'orders_sent':0}
            elif o['action']=='step':result=process_once(actor,o['account'],o['stream'])
            elif o['action']=='retry':result=retry(actor,o['account'],o['stream'])
            elif o['action']=='tick':result=tick(actor,o['stream'])
            else:
                rows=AccountInterpretation.objects.filter(binding__stream__name=o['stream'])
                if o['account']:rows=rows.filter(account_id=o['account'])
                result={'states':list(rows.values('account_id','sequence','grammar','code','failures','retry_at')),
                        'orders_enabled':False}
            self.stdout.write(json.dumps(result,default=str))
        except (ObjectDoesNotExist,PermissionDenied,ValidationError,ValueError):
            raise CommandError('Interpretation configuration rejected; no broker actions') from None
