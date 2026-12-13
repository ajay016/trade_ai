from tests.partner_fixtures import eligible_partner_report
from django.test import override_settings
"""Cross-module acceptance using synthetic billing and execution evidence only."""
import sys
import uuid
from datetime import timedelta
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from django.utils import timezone
from billing.models import PackageVersion
from billing.services import issue_invoice, settle_verified_invoice
from tests.trial_fixtures import legacy_trial as grant_trial
from trading.services import create_draft_account
from reporting.services import record_deal, record_observation
from operations.services import request_simulation, acquire_lease
from operations.fake import FakeBroker, run_fake


@override_settings(ACCOUNT_FINGERPRINT_KEY='synthetic-acceptance-fingerprint-key-never-a-real-secret')
@override_settings(REQUIRE_ROOT_MFA=False)
@override_settings(REQUIRE_VERIFIED_EMAIL=False)
@eligible_partner_report
class ProductAcceptanceTests(TestCase):
    def test_trial_account_report_payment_and_fake_operation_lifecycle(self):
        imported_before = set(sys.modules)
        User=get_user_model()
        root=User.objects.create_superuser('owner','owner@example.test')
        customer=User.objects.create_user('customer','customer@example.test')
        rival=User.objects.create_user('rival','rival@example.test')
        package=PackageVersion.objects.create(name='Four slots',mode='bundle',price=Decimal('100'),bundle_size=4)
        now=timezone.now()
        sub=grant_trial(root,customer,package,1,days=2,at=now)
        payload={'label':'Acceptance account','broker':'Exness','server':'Exness-Demo','login':'87654321','environment':'demo','request_id':str(uuid.uuid4())}
        account,_=create_draft_account(customer,payload,at=now)
        batch,_=request_simulation(root,uuid.uuid4(),'close_all','Synthetic system acceptance')
        command=batch.commands.get(account=account)
        worker=uuid.uuid4();lease=acquire_lease(account,worker)
        broker=FakeBroker(str(account.pk),positions={'one':{'origin':'bot'},'two':{'origin':'manual'}},pending={'limit':{}})
        self.assertEqual(run_fake(command.pk,worker,lease.epoch,broker).state,'acknowledged')
        record_deal(account,{'source_id':'fixture-close','occurred_at':now,'kind':'trade','origin':'bot','currency':'USD','symbol':'XAUUSD','side':'BUY','entry':'out','volume':'0.02','profit':'12','commission':'-1'})
        record_observation(account,{'source_id':'fixture-state','occurred_at':now,'status':'stopped','code':'STOPPED','operation':'close'})
        self.client.force_login(customer)
        self.assertEqual(Decimal(self.client.get('/api/v1/reports/').json()['totals'][0]['trading_net']),Decimal('11'))
        self.assertEqual(self.client.get('/api/v1/observations/').json()['states'][0]['status'],'stopped')
        self.assertEqual(self.client.get('/api/v1/root/commands/').status_code,403)
        self.client.force_login(rival)
        self.assertEqual(self.client.get('/api/v1/reports/',{'account':str(account.pk)}).status_code,404)
        expired=now+timedelta(days=2)
        with self.assertRaises(ValidationError):create_draft_account(customer,dict(payload,login='87654322',request_id=str(uuid.uuid4())),at=expired)
        # Synthetic payment evidence is passed internally, never via browser success.
        invoice=issue_invoice(sub.pk,at=expired)
        settle_verified_invoice(invoice.pk,'synthetic-payment',invoice.amount,invoice.currency,paid_at=expired)
        sub.refresh_from_db()
        self.assertGreater(sub.paid_through,expired)
        with self.assertRaisesMessage(ValidationError, 'real Exness MT5 accounts only'):
            create_draft_account(customer,dict(payload,login='87654322',request_id=str(uuid.uuid4())),at=expired)
        new_account,_=create_draft_account(customer,dict(payload,environment='live',server='Exness-Real',
            login='87654322',request_id=str(uuid.uuid4())),at=expired)
        self.assertNotEqual(new_account.pk,account.pk)
        with self.assertRaises(ValidationError):grant_trial(root,customer,package,4,at=expired)
        self.assertFalse(any(name=='trading_app' or name.startswith('trading_app.') for name in set(sys.modules) - imported_before))
