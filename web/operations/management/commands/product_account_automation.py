import json
from django.contrib.auth import get_user_model
from django.core.exceptions import ObjectDoesNotExist,PermissionDenied,ValidationError
from django.core.management.base import BaseCommand,CommandError
from operations.automation import publish_preset,set_automation,resume_automation
from operations.models import AccountConfiguration


class Command(BaseCommand):
    help='Manage one demo account through the same services used by its panel buttons.'
    def add_arguments(self,parser):
        parser.add_argument('action',choices=['publish-preset','publish-base-server','publish-base-default','activate','disable','resume'])
        parser.add_argument('--request-id',help='Stable UUID for a resume request; reuse after an uncertain response')
        parser.add_argument('--renew-while-active',action='store_true')
        parser.add_argument('--user',required=True)
        parser.add_argument('--account',required=True)
    def handle(self,*args,**options):
        try:
            user=get_user_model().objects.get(username=options['user'])
            if options['action'].startswith('publish-'):
                row=AccountConfiguration.objects.get(account_id=options['account'],state='APPROVED')
                publish_preset(user,row,renew=options['renew_while_active'],scope={'publish-preset':'server','publish-base-server':'base-server','publish-base-default':'base-default'}[options['action']])
            elif options['action']=='resume':
                if not options['request_id']:raise CommandError('--request-id is required for resume')
                resume_automation(user,options['account'],options['request_id'],source='cli')
            else:
                set_automation(user,options['account'],options['action']=='activate')
        except (ObjectDoesNotExist,ValidationError,PermissionDenied,ValueError) as exc:
            raise CommandError(' '.join(exc.messages) if isinstance(exc,ValidationError) else 'Account unavailable or permission denied') from None
        self.stdout.write(json.dumps({'action':options['action'],'account':options['account'],'request_completed':True}))
