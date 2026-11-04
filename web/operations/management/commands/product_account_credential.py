import json
from django.contrib.auth import get_user_model
from django.core.exceptions import ObjectDoesNotExist,PermissionDenied,ValidationError,ImproperlyConfigured
from django.core.management.base import BaseCommand,CommandError
from django.core.serializers.json import DjangoJSONEncoder
from operations.account_credentials import create,rows


class Command(BaseCommand):
    help='Create/list a dedicated encrypted account worker credential without revealing its secret or starting trading.'
    def add_arguments(self,parser):
        parser.add_argument('action',choices=['create','list'])
        parser.add_argument('--owner',required=True)
        parser.add_argument('--account',required=True)
    def handle(self,*args,**options):
        try:
            actor=get_user_model().objects.get(username=options['owner'])
            result=(create if options['action']=='create' else rows)(actor,options['account'])
        except (ObjectDoesNotExist,PermissionDenied,ValidationError,ImproperlyConfigured,ValueError):
            raise CommandError('Verified stopped demo account, owner access and server encryption configuration required') from None
        self.stdout.write(json.dumps(result,cls=DjangoJSONEncoder))
