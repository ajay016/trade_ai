"""One operator command for read-only capture followed by verified product import."""
import json
import os
from pathlib import Path
import subprocess
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from trading.models import TradingAccount


class Command(BaseCommand):
    help = 'Read an already running MT5 account and import its report; never starts trading.'

    def add_arguments(self,parser):
        parser.add_argument('--terminal-path',required=True)
        parser.add_argument('--days',type=int,default=1)
        parser.add_argument('--start')
        parser.add_argument('--end')
        target=parser.add_mutually_exclusive_group(required=True)
        target.add_argument('--account')
        target.add_argument('--register-owner-account',action='store_true')
        parser.add_argument('--owner')
        parser.add_argument('--broker')

    def handle(self,*args,**options):
        if not 1 <= options['days'] <= 31:
            raise CommandError('--days must be 1–31')
        if bool(options['start']) != bool(options['end']):
            raise CommandError('--start and --end must be supplied together')
        if options['register_owner_account']:
            if not options['broker'] or not get_user_model().objects.filter(username=options['owner'],is_superuser=True,is_active=True).exists():
                raise CommandError('Create the owner login first; provide --owner USERNAME and --broker BROKER')
        else:
            try:
                if not TradingAccount.objects.filter(pk=options['account']).exists():raise ValueError
            except (ValueError,ValidationError):
                raise CommandError('Use an existing product account UUID') from None
        root=settings.BASE_DIR.parent
        source_clock='utc'
        terminal_options=[]
        if options['account']:
            from operations.models import AccountConfiguration,TerminalPreparation
            prepared=TerminalPreparation.objects.filter(account_id=options['account']).values_list('slot__terminal_path','code').first()
            if prepared and prepared[0]:
                # Compare normalized paths. A caller's alternate path spelling
                # must not silently turn a managed account into a default-profile read.
                if Path(prepared[0]).resolve()!=Path(options['terminal_path']).resolve():
                    raise CommandError('TERMINAL_PATH_MISMATCH; no capture or orders; controller unchanged')
                if prepared[1]!='EXISTING_OBSERVER_PREPARED':terminal_options=['--portable']
            configuration=AccountConfiguration.objects.filter(account_id=options['account'],state='APPROVED').order_by('-created_at').first()
            if configuration:
                source_clock=configuration.manifest.get('source_clock','utc')
                if source_clock not in ('utc','icmarkets-server'):
                    raise CommandError('INVALID_HISTORY_CLOCK; controller unchanged')
        python=root/'venv/Scripts/python.exe'
        if not python.is_file():
            raise CommandError('The existing Windows MT5 virtual environment was not found; standalone capture is Windows-only')
        try:
            window = ['--start',options['start'],'--end',options['end']] if options['start'] else ['--days',str(options['days'])]
            result=subprocess.run([str(python),str(settings.BASE_DIR/'reporting/mt5_source.py'),
                '--terminal-path',options['terminal_path'],'--source-clock',source_clock,*terminal_options,*window],
                capture_output=True,text=True,timeout=60,cwd=root,
                env={k:v for k,v in os.environ.items() if not k.startswith('WEB_')},
                creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            payload=json.loads(result.stdout)
            if not isinstance(payload,dict):
                raise ValueError
        except (OSError,ValueError,subprocess.SubprocessError):
            raise CommandError('CAPTURE_UNAVAILABLE: no report imported; controller unchanged') from None
        if result.returncode or payload.get('status') != 'READ_ONLY_CAPTURED':
            code=payload.get('status')
            allowed={'WAITING_FOR_MT5','MT5_DISCONNECTED','MT5_READ_FAILED','MT5_CONNECTION_FAILED',
                     'ACCOUNT_CHANGED_DURING_CAPTURE','CAPTURE_TOO_LARGE_USE_SHORTER_WINDOW','CAPTURE_UNAVAILABLE',
                     'TERMINAL_CHECK_FAILED','UNSUPPORTED_ACCOUNT_MODE','INVALID_CAPTURE_WINDOW','ACCOUNT_HISTORY_CLOCK_AMBIGUOUS','TERMINAL_PATH_MISMATCH'}
            raise CommandError((code if code in allowed else 'CAPTURE_UNAVAILABLE')+'; no import or orders; controller unchanged')
        if not isinstance(payload.get('file'),str):
            raise CommandError('Unexpected capture destination; import refused')
        path=Path(payload['file']).resolve()
        if path.parent != (root/'data/product_platform/broker_reports').resolve() or path.suffix != '.json':
            raise CommandError('Unexpected capture destination; import refused')
        # Pass only the selected target: Django treats an explicitly supplied None
        # as a provided option when rebuilding mutually-exclusive CLI arguments.
        target = {'account':options['account']} if options['account'] else {
            'register_owner_account':True,'owner':options['owner'],'broker':options['broker']}
        call_command('product_report_import',file=str(path),stdout=self.stdout,**target)
