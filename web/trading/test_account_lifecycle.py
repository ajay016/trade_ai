from django.core.exceptions import ValidationError, PermissionDenied
from django.test import TestCase
from django.utils import timezone
from datetime import timedelta
from django.contrib.auth import get_user_model
from operations.models import AccountRuntimeControl
from operations.runtime_controls import control
from uuid import uuid4
from .models import TradingAccount
from .lot_rules import save,rows
from .account_removal import remove


class LifecycleTests(TestCase):
    def setUp(self):
        users=get_user_model()
        self.owner=users.objects.create_superuser(username='admin', email='owner@example.test')
        self.customer=users.objects.create_user(username='customer', email='customer@example.test')
        self.a=TradingAccount.objects.create(owner=self.customer,label='First',broker='Exness')
        self.b=TradingAccount.objects.create(owner=self.owner,label='Other',broker='IC Markets')

    def test_account_only_overrides_reset_fallback_and_revision(self):
        with self.assertRaises(ValidationError):
            save(self.customer,self.a.pk,['20000'],['0.32'],0,False)
        save(self.customer,self.a.pk,['100','20000'],['0.03','0.32'],0,True)
        self.a.refresh_from_db()
        self.assertEqual(rows(self.a)[1]['lot'],'0.03')
        self.assertEqual(rows(self.b)[1]['lot'],'0.02')
        with self.assertRaises(ValidationError):
            save(self.customer,self.a.pk,[],[],0,True,reset=True)
        save(self.customer,self.a.pk,[],[],1,True,reset=True)
        self.a.refresh_from_db()
        self.assertEqual(rows(self.a)[1]['lot'],'0.02')
        self.assertEqual(rows(self.a)[-1]['floor'],'10000')

    def test_customer_cannot_change_or_stop_another_account(self):
        with self.assertRaises(TradingAccount.DoesNotExist):
            save(self.customer,self.b.pk,[],[],0,True,reset=True)
        with self.assertRaises(PermissionDenied):
            control(self.customer,self.b.pk,'stop',uuid4(),'not mine',source='web',own_account=True)
        with self.assertRaises(TradingAccount.DoesNotExist):
            remove(self.customer,self.b.pk,self.b.label)
        self.assertTrue(TradingAccount.objects.filter(pk=self.b.pk).exists())

    def test_running_account_cannot_be_deleted_or_resized(self):
        AccountRuntimeControl.objects.create(account=self.a,desired='running')
        with self.assertRaises(ValidationError):
            remove(self.customer,self.a.pk,self.a.label)
        with self.assertRaises(ValidationError):
            save(self.customer,self.a.pk,['100'],['0.03'],0,True)

    def test_confirmation_required(self):
        with self.assertRaises(ValidationError):remove(self.customer,self.a.pk,'wrong')
        remove(self.customer,self.a.pk,self.a.label)
        self.assertFalse(TradingAccount.objects.filter(pk=self.a.pk).exists())
        self.assertTrue(TradingAccount.objects.filter(pk=self.b.pk).exists())
