from datetime import timedelta
from io import StringIO
from uuid import uuid4
import hashlib,json
from django.test import TestCase,override_settings
from django.core.exceptions import ValidationError,PermissionDenied
from django.core.management import call_command
from .test_native_authorization import NativeAuthorizationFixtures
from .models import AccountLease,AccountRuntimeControl,CloseAllPlan,RuntimeControlEvent
from .runtime_controls import control
from .runtime_lease import renew
from . import close_all


@override_settings(NATIVE_GRANTS_ENABLED=True,LIVE_SIGNALS_ENABLED=False)
class CloseOnlyTests(NativeAuthorizationFixtures,TestCase):
    def setUp(self):
        super().setUp()
        from .legacy_close_fixture import historical_close
        self.batch,_=historical_close(self.root,uuid4(),'Closure fixture',confirmed=True,at=self.now)
        self.command=self.batch.commands.get(account=self.a)
        AccountRuntimeControl.objects.filter(pk=self.a.pk).update(desired='stopped')
        AccountLease.objects.filter(pk=self.a.pk).update(expires_at=self.now)

    def request(self):
        return control(self.root,self.a.pk,'close_only',uuid4(),'Close stopped account',source='cli')

    def lease(self,epoch=0,**changes):
        values=dict(account_id=self.a.pk,worker=self.worker,epoch=epoch,settings_digest='b'*64,
            account_key='a'*64,identity=self.a.identity_fingerprint,terminal_path=self.approval.terminal_path,
            close_command=str(self.command.pk),at=self.now)
        values.update(changes);return renew(**values)

    def test_closure_lease_never_authorizes_entries_management_or_signal_consumption(self):
        self.request();lease=self.lease();epoch=lease['epoch']
        self.assertEqual(AccountLease.objects.get(pk=self.a.pk).purpose,'close_all')
        self.assertEqual(self.lease(epoch)['epoch'],epoch)
        for operation in ('entry','management','cancel','replacement_close'):
            with self.assertRaises(ValidationError):self.grant(epoch=epoch,operation=operation)
        from .live_signals import claim
        with self.assertRaises(ValidationError):claim(self.a.pk,self.worker,epoch,at=self.now)
        job=close_all.claim(self.a.pk,self.worker,epoch,at=self.now)
        wire={'action':8,'order':123}
        digest=hashlib.sha256((json.dumps(wire,sort_keys=True,separators=(',',':'))+'\n').encode()).hexdigest()
        grant=close_all.grant(self.a.pk,self.worker,epoch,job['command_id'],uuid4(),digest,wire,'a'*64,'b'*64,
                             self.a.identity_fingerprint,self.approval.terminal_path,at=self.now)
        self.assertEqual(grant['command_id'],str(self.command.pk))

    def test_wrong_command_account_expiry_stop_and_revocation(self):
        self.request();epoch=self.lease()['epoch']
        self.assertEqual(self.lease(epoch,close_command=str(uuid4()))['status'],'RUNTIME_STOP_REQUESTED')
        self.assertEqual(self.lease(epoch,account_id=self.b.pk)['status'],'RUNTIME_STOP_REQUESTED')
        with self.assertRaises(ValidationError):self.lease(epoch,identity='f'*64)
        self.approval.enabled=False;self.approval.save()
        with self.assertRaises(ValidationError):self.lease(epoch)
        self.approval.enabled=True;self.approval.save()
        CloseAllPlan.objects.update(expires_at=self.now)
        with self.assertRaisesMessage(ValidationError,'CLOSE_ALL_EXPIRED'):self.lease(epoch)
        control(self.root,self.a.pk,'stop',uuid4(),'Stop closure',source='cli')
        self.assertEqual(self.lease(epoch)['status'],'RUNTIME_STOP_REQUESTED')

    def test_owner_only_existing_command_no_active_worker_and_idempotency(self):
        with self.assertRaises(PermissionDenied):control(self.user,self.a.pk,'close_only',uuid4(),'No',source='web')
        AccountLease.objects.filter(pk=self.a.pk).update(expires_at=self.now+timedelta(seconds=20))
        with self.assertRaisesMessage(ValidationError,'STOP_WORKER_BEFORE_CLOSE_ONLY'):self.request()
        AccountLease.objects.filter(pk=self.a.pk).update(expires_at=self.now)
        event=self.request()
        replay=control(self.root,self.a.pk,'close_only',event.request_id,event.reason,source='web')
        self.assertEqual(replay.pk,event.pk);self.assertEqual(RuntimeControlEvent.objects.count(),1)
        self.assertEqual(AccountRuntimeControl.objects.get(pk=self.a.pk).desired,'close_only')

    def test_cli_uses_same_service_and_flat_does_not_start_trading(self):
        call_command('product_account_runtime','close_only',owner=self.root.username,account=str(self.a.pk),
            request_id=str(uuid4()),reason='CLI fixture',stdout=StringIO())
        epoch=self.lease()['epoch'];job=close_all.claim(self.a.pk,self.worker,epoch,at=self.now)
        close_all.acknowledge(self.a.pk,self.worker,epoch,job['command_id'],
            dict(status='FLAT',positions=0,pending=0,unresolved=0,observed_at=self.now.isoformat()),at=self.now)
        self.assertEqual(AccountRuntimeControl.objects.get(pk=self.a.pk).desired,'close_only')
        with self.assertRaises(ValidationError):self.lease(epoch)
        self.assertEqual(close_all.claim(self.a.pk,self.worker,epoch,at=self.now),{'status':'EMPTY'})
