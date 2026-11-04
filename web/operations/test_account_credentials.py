import json
from io import StringIO
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied,ValidationError
from django.core.management import call_command
from django.test import TestCase,override_settings
from django.utils import timezone
from trading.models import TradingAccount
from worker_gateway.models import Worker,Credential
from worker_gateway.security import issue_key,cipher
from .models import BrokerEnrollment,WorkerHost,AccountRuntimeControl,AccountExecutionApproval
from .account_credentials import create,rows,SCOPES


@override_settings(WORKER_ENCRYPTION_KEY='MDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDA=',
                   REQUIRE_ROOT_MFA=False,REQUIRE_VERIFIED_EMAIL=False)
class AccountCredentialTests(TestCase):
    def setUp(self):
        self.root=get_user_model().objects.create_superuser('key-owner','owner@example.test')
        self.customer=get_user_model().objects.create_user('key-customer','customer@example.test')
        self.account=TradingAccount.objects.create(owner=self.customer,label='Key account',broker='Fixture',server='Demo',masked_login='***')
        self.other=TradingAccount.objects.create(owner=self.customer,label='Other',broker='Fixture',server='Demo',masked_login='***')
        host=WorkerHost.objects.create(name='keys',mode='mt5_readonly',capacity=2,concurrency=1)
        BrokerEnrollment.objects.create(account=self.account,host=host,code='DEMO_LOGIN_VERIFIED',verified_at=timezone.now(),protected_secret=b'fixture')

    def test_idempotent_create_secret_never_returned_no_approval_or_process_start(self):
        result=create(self.root,self.account.pk);second=create(self.root,self.account.pk)
        self.assertEqual(result['key_id'],second['key_id']);self.assertEqual(Credential.objects.count(),1)
        key=Credential.objects.get();secret=cipher().decrypt(key.encrypted_secret.encode()).decode()
        self.assertEqual(set(key.scopes),SCOPES)
        self.assertEqual(list(key.worker.accounts.all()),[self.account]);self.assertFalse(key.worker.streams.exists())
        self.assertNotIn(secret,json.dumps(result));self.assertNotIn(secret,str(rows(self.root,self.account.pk)))
        self.assertFalse(AccountRuntimeControl.objects.exists());self.assertFalse(AccountExecutionApproval.objects.exists())
        output=StringIO();call_command('product_account_credential','create',owner=self.root.username,account=str(self.account.pk),stdout=output)
        self.assertIn('ACCOUNT_CREDENTIAL_REUSED',output.getvalue());self.assertNotIn(secret,output.getvalue())

    def test_shared_and_wrong_scope_keys_never_reused(self):
        worker=Worker.objects.create(label='shared');worker.accounts.set([self.account,self.other])
        key,_=issue_key(worker,SCOPES)
        result=create(self.root,self.account.pk)
        self.assertNotEqual(str(key.pk),result['key_id'])
        self.assertEqual(len(rows(self.root,self.account.pk)),1)
        self.assertEqual(rows(self.root,self.other.pk),[])

    def test_unverified_running_and_customer_cannot_create(self):
        with self.assertRaises(PermissionDenied):create(self.customer,self.account.pk)
        with self.assertRaises(ValidationError):create(self.root,self.other.pk)
        AccountRuntimeControl.objects.create(account=self.account,desired='running')
        with self.assertRaisesMessage(ValidationError,'ACCOUNT_MUST_BE_STOPPED'):create(self.root,self.account.pk)
        self.assertFalse(Credential.objects.exists())

    def test_owner_form_creates_but_customer_form_is_denied(self):
        self.client.force_login(self.root)
        path=f'/controllers/accounts/{self.account.pk}/configuration/'
        self.assertEqual(self.client.post(path,{'action':'credential'}).status_code,302)
        self.assertContains(self.client.get(path),'Account transport credential')
        self.client.force_login(self.customer)
        self.assertEqual(self.client.post(path,{'action':'credential'}).status_code,403)
        self.assertEqual(Credential.objects.count(),1)
