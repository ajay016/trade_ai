from datetime import timedelta
from io import StringIO
from unittest.mock import patch
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from operations.test_provisioning import PreparationFixtures
from operations.models import AccountWorker, TerminalSlot
from .collection import collect_worker_tick
from .fleet_collection import tick
from .models import CollectionProgress


class FleetCollectionTests(PreparationFixtures,TestCase):
    @patch('reporting.collection._collect',return_value={'orders_sent':0})
    def test_real_account_report_is_due_and_uses_same_bound_collector(self,collect):
        self.a.environment='live';self.a.save()
        result=tick(self.root,self.h.pk)
        self.assertEqual(result['account'],str(self.a.pk))
        collect.assert_called_once()
        self.assertFalse(collect.call_args.kwargs['legacy'])
        self.assertEqual(collect.call_args.args[0].environment,'live')

    def test_missing_verified_identity_cannot_use_an_empty_slot_binding(self):
        self.a.identity_fingerprint=None;self.a.save()
        with patch('reporting.collection._collect') as collect:
            with self.assertRaises(ValidationError):collect_worker_tick(self.a,self.root)
            collect.assert_not_called()

    def test_status_database_outage_returns_instead_of_looping(self):
        from django.db import OperationalError
        from django.core.management import CommandError
        with patch('reporting.management.commands.product_fleet_reports.WorkerHost.objects.get',side_effect=OperationalError('unavailable')):
            with self.assertRaisesMessage(CommandError,'REPORTING_STORAGE_UNAVAILABLE'):
                call_command('product_fleet_reports','status',owner=self.root.username,host=self.h.name)

    def setUp(self):
        super().setUp()
        for index,a in enumerate((self.a,self.b)):
            slot=TerminalSlot.objects.create(host=self.h,name=f'bound-{index}',
                terminal_path=str(self.folder/str(index)/'terminal64.exe'),broker=a.broker,
                server=a.server,fingerprint=a.identity_fingerprint)
            AccountWorker.objects.filter(pk=a.pk).update(slot=slot)

    def test_invalid_first_account_does_not_starve_next(self):
        calls=[]
        def collect(account,*args,**kwargs):
            calls.append(account.pk)
            raise ValidationError('private error')
        first=tick(self.root,self.h.pk,collector=collect)
        second=tick(self.root,self.h.pk,collector=collect)
        self.assertEqual(calls,[self.a.pk,self.b.pk])
        self.assertNotIn('private',str(first))
        self.assertEqual(second['result']['status'],'WORKER_REPORT_BINDING_REJECTED')
        self.assertEqual(tick(self.root,self.h.pk,collector=collect)['status'],'NO_REPORTS_DUE')
        self.assertEqual(CollectionProgress.objects.count(),2)

    def test_due_accounts_and_disabled_workers(self):
        CollectionProgress.objects.create(account=self.a,next_due_at=timezone.now()+timedelta(minutes=1))
        with patch('reporting.fleet_collection.collect_worker_tick',return_value={'status':'CAUGHT_UP'}) as collect:
            result=tick(self.root,self.h.pk)
            self.assertEqual(result['account'],str(self.b.pk))
            collect.assert_called_once()
            AccountWorker.objects.filter(pk=self.b.pk).update(enabled=False)
            self.assertEqual(tick(self.root,self.h.pk)['status'],'NO_REPORTS_DUE')
        self.h.enabled=False;self.h.save()
        self.assertEqual(tick(self.root,self.h.pk)['status'],'HOST_DISABLED')
        with self.assertRaises(PermissionDenied):tick(self.user,self.h.pk)

    @patch('reporting.collection._collect',return_value={'orders_sent':0})
    def test_customer_collection_excludes_owner_workspace(self,collect):
        collect_worker_tick(self.a,self.root)
        self.assertFalse(collect.call_args.kwargs['legacy'])
        worker=AccountWorker.objects.get(pk=self.a.pk)
        worker.slot.fingerprint='0'*64;worker.slot.save()
        with self.assertRaises(ValidationError):collect_worker_tick(self.a,self.root)
        self.assertEqual(collect.call_count,1)

    def test_cli_status_and_owner_page(self):
        CollectionProgress.objects.create(account=self.a,status='WAITING_FOR_MT5')
        output=StringIO()
        call_command('product_fleet_reports','status',owner=self.root.username,host=self.h.name,stdout=output)
        self.assertIn('WAITING_FOR_MT5',output.getvalue())
        self.client.force_login(self.user)
        self.assertEqual(self.client.get('/controllers/report-collection/').status_code,403)
        self.client.force_login(self.root)
        response=self.client.get('/controllers/report-collection/')
        self.assertContains(response,'WAITING_FOR_MT5')
        with patch('reporting.fleet_collection.tick',return_value={'status':'NO_REPORTS_DUE','orders_sent':0}) as run:
            self.assertEqual(self.client.post('/controllers/report-collection/',{'host':self.h.pk}).status_code,302)
            run.assert_called_once_with(self.root,self.h.pk)
