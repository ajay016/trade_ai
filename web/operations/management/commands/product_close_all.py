import json
from django.contrib.auth import get_user_model
from django.core.exceptions import ObjectDoesNotExist, PermissionDenied, ValidationError
from django.core.management.base import BaseCommand, CommandError
from operations import close_all


class Command(BaseCommand):
    help='Close positions or cancel pending limit orders, or inspect progress.'
    def add_arguments(self,p):
        p.add_argument('action',choices=['request','status'])
        p.add_argument('--owner',required=True)
        p.add_argument('--request-id');p.add_argument('--reason')
        p.add_argument('--target',choices=['positions','limits'])
        p.add_argument('--confirm-all-demo-exposure',action='store_true')
        p.add_argument('--confirm-all-account-exposure',action='store_true')
    def handle(self,*args,**o):
        try:
            actor=get_user_model().objects.get(username=o['owner'])
            if o['action']=='request':
                if not o['target']:raise CommandError('Specify --target positions or --target limits.')
                close_all.request(actor,o['request_id'],o['reason'],confirmed=o['confirm_all_demo_exposure'] or o['confirm_all_account_exposure'],include_real=o['confirm_all_account_exposure'],target=o['target'])
            result=[dict(command_id=str(c.pk),account_id=str(c.account_id),label=c.account.label,
                state=c.state,code=c.result_code,snapshot=c.result_snapshot) for c in close_all.status(actor)]
        except (ObjectDoesNotExist,PermissionDenied,ValidationError,ValueError,TypeError) as error:
            raise CommandError(error.messages[0] if isinstance(error,ValidationError) else 'OWNER_CLOSE_REQUEST_INVALID') from None
        self.stdout.write(json.dumps(result))
