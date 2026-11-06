import json
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand,CommandError
from django.core.exceptions import ValidationError,PermissionDenied
from operations.terminal_resources import collect,history,baselines,dispatch_summary


class Command(BaseCommand):
    help='Read-only local MT5 process resource sample; no MT5 connection or capacity change.'
    def add_arguments(self,p):
        p.add_argument('action',choices=['sample','status','baseline','dispatch'])
        p.add_argument('--owner',required=True);p.add_argument('--request-id')
    def handle(self,*args,**o):
        try:
            actor=get_user_model().objects.get(username=o['owner'])
            if o['action']=='sample':
                result=collect(actor,o['request_id']).report
            elif o['action']=='dispatch':
                result=dispatch_summary(actor)
            elif o['action']=='baseline':
                result=baselines(history(actor))
            else:
                result=[dict(id=row.pk,recorded_at=row.recorded_at.isoformat(),report=row.report) for row in history(actor)]
        except (ValidationError,PermissionDenied,ValueError,TypeError,get_user_model().DoesNotExist) as error:
            raise CommandError(error.messages[0] if isinstance(error,ValidationError) else 'RESOURCE_REQUEST_INVALID') from None
        self.stdout.write(json.dumps(result,indent=2,default=str))
