import json
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError, PermissionDenied, ObjectDoesNotExist
from django.core.management.base import BaseCommand, CommandError
from operations.models import WorkerHost, TerminalPreparation
from operations.provisioning import import_template, prepare, prepare_next, adopt_existing
from operations.services import _root


class Command(BaseCommand):
    help = 'Prepare isolated terminal files only. Never launches MT5 or sends orders.'

    def add_arguments(self, parser):
        parser.add_argument('action', choices=['template', 'prepare', 'adopt', 'tick', 'status'])
        parser.add_argument('--owner', required=True)
        parser.add_argument('--host')
        parser.add_argument('--broker')
        parser.add_argument('--terminal-path')
        parser.add_argument('--account')
        parser.add_argument('--template')

    def handle(self, *args, **options):
        try:
            actor = get_user_model().objects.get(username=options['owner'])
            _root(actor)
            action = options['action']
            required = {'template':['host','broker','terminal_path'], 'prepare':['account','template'],
                        'adopt':['account','template'],'tick':['host'], 'status':[]}[action]
            if any(not options[field] for field in required):
                raise ValidationError('Required: '+', '.join('--'+x.replace('_','-') for x in required))
            if action in ('template','tick'):
                host = WorkerHost.objects.get(name=options['host'])
            if action == 'template':
                row = import_template(actor, host.pk, options['broker'], options['terminal_path'])
                result = {'status':'TEMPLATE_PINNED', 'template':str(row.pk), 'sha256':row.sha256, 'orders_sent':0}
            elif action == 'prepare':
                result = prepare(actor, options['account'], options['template'])
            elif action == 'adopt':
                result = adopt_existing(actor,options['account'],options['template'])
            elif action == 'tick':
                result = prepare_next(actor, host.pk)
            else:
                rows = TerminalPreparation.objects.order_by('-updated_at')
                if options['account']:
                    rows = rows.filter(account_id=options['account'])
                result = {'results':list(rows.values('account_id','code','detail','attempts','next_attempt_at','slot__terminal_path')[:100]),
                          'orders_sent':0, 'trading_enabled':False}
        except (ValidationError, PermissionDenied, ObjectDoesNotExist, OSError, ValueError) as exc:
            raise CommandError(' '.join(exc.messages) if isinstance(exc, ValidationError) else
                               'Authorized owner, valid identifiers and accessible local files required') from None
        self.stdout.write(json.dumps(result, default=str))
        if result.get('status') == 'PREPARATION_FAILED_RETRYABLE':
            raise CommandError('Preparation failed; reservation retained. Check template bytes, disk and directory permissions.')
