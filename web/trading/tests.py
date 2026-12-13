from tests.partner_fixtures import eligible_partner_report
from django.test import override_settings
import uuid
from decimal import Decimal
from datetime import timedelta
from concurrent.futures import ThreadPoolExecutor
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import close_old_connections
from django.test import TestCase, TransactionTestCase, override_settings
from django.utils import timezone
from billing.models import PackageVersion, Subscription
from tests.trial_fixtures import legacy_trial as grant_trial
from .models import TradingAccount
from .services import create_draft_account

KEY="test-only-account-fingerprint-key-not-used-for-real-data"

def payload(login="12345678"):
    return {"label":"Test account","broker":"Exness","server":"Exness-Demo","login":login,
            "environment":"demo","request_id":str(uuid.uuid4())}


def paid_payload(login='12345678'):
    return dict(payload(login), environment='live', server='Exness-Real')


@override_settings(ACCOUNT_FINGERPRINT_KEY=KEY)
@override_settings(REQUIRE_ROOT_MFA=False)
@override_settings(REQUIRE_VERIFIED_EMAIL=False)
@eligible_partner_report
class CapacityTests(TestCase):
    def setUp(self):
        User=get_user_model()
        self.root=User.objects.create_superuser("root","root@example.test")
        self.owner=User.objects.create_user("owner","owner@example.test")
        self.other=User.objects.create_user("other","other@example.test")
        self.package=PackageVersion.objects.create(name="Four",mode="bundle",price=Decimal("100"),bundle_size=4)
        self.sub=grant_trial(self.root,self.owner,self.package,1)
        self.sub.slots=4;self.sub.paid_through=self.sub.trial_end;self.sub.save()
        other_sub=grant_trial(self.root,self.other,self.package,1)
        other_sub.slots=4;other_sub.paid_through=other_sub.trial_end;other_sub.save()

    def test_unpaid_four_account_quote_does_not_expand_current_trial(self):
        self.sub.paid_through = None
        self.sub.save()
        create_draft_account(self.owner, payload())
        with self.assertRaisesMessage(ValidationError, 'Free trial'):
            create_draft_account(self.owner, payload('3456789'))

    def test_active_trial_uses_configured_limit_independently_of_paid_allowance(self):
        from billing.commercial import configure_policy
        from billing.services import entitlement
        configure_policy(self.root, trial_account_limit=2)
        self.sub.paid_through = None
        self.sub.save()
        for login in ('12345678', '23456789'):
            create_draft_account(self.owner, payload(login))
        with self.assertRaisesMessage(ValidationError, 'Free trial covers 2 trading accounts'):
            create_draft_account(self.owner, payload('34567890'))
        self.assertEqual(entitlement(self.sub)['slots'], 2)
        self.assertEqual(entitlement(Subscription.objects.get(owner=self.other))['slots'], 4)

    def test_owner_can_register_without_a_subscription_or_slot_limit(self):
        from billing.models import Subscription
        for n in range(5):
            account,created=create_draft_account(self.root,paid_payload(str(200000+n)))
            self.assertTrue(created)
            self.assertEqual(account.owner,self.root)
        self.assertFalse(Subscription.objects.filter(owner=self.root).exists())
        type(self.root).objects.filter(pk=self.root.pk).update(is_superuser=False,is_staff=True)
        with self.assertRaisesMessage(ValidationError,'active subscription'):
            create_draft_account(self.root,paid_payload('300000'))
        type(self.root).objects.filter(pk=self.root.pk).update(is_superuser=True,is_active=False)
        with self.assertRaisesMessage(ValidationError,'inactive'):
            create_draft_account(self.root,paid_payload('300000'))

    def test_addition_has_no_execution_or_raw_login_storage(self):
        obj,created=create_draft_account(self.owner,paid_payload())
        self.assertTrue(created)
        self.assertEqual(obj.status,"not_connected")
        self.assertEqual(obj.masked_login,"***5678")
        self.assertNotIn("12345678",str(obj.__dict__))

    def test_duplicate_retry_returns_same_draft(self):
        data=paid_payload()
        first,_=create_draft_account(self.owner,data)
        again,created=create_draft_account(self.owner,data)
        self.assertEqual(first.pk,again.pk);self.assertFalse(created)
        self.assertEqual(TradingAccount.objects.count(),1)

    def test_short_account_number_is_not_exposed(self):
        obj,_=create_draft_account(self.owner,paid_payload("123"))
        self.assertEqual(obj.masked_login,"***")

    def test_same_request_with_changed_payload_rejected(self):
        data=paid_payload();create_draft_account(self.owner,data);data["label"]="Changed"
        with self.assertRaises(ValidationError):create_draft_account(self.owner,data)

    def test_cross_user_identity_duplicate_normalization(self):
        create_draft_account(self.owner,paid_payload())
        data=paid_payload("0012345678");data["broker"]="exness";data["server"]=" exness-real "
        with self.assertRaisesMessage(ValidationError,'already registered or being verified'):
            create_draft_account(self.other,data)
        first=TradingAccount.objects.get(owner=self.owner)
        self.assertIsNone(first.identity_fingerprint)
        TradingAccount.objects.filter(pk=first.pk).update(identity_fingerprint=first.pending_fingerprint,pending_fingerprint=None)
        data["request_id"]=str(uuid.uuid4())
        with self.assertRaises(ValidationError):create_draft_account(self.other,data)

    def test_paid_customer_cannot_register_demo_even_through_api(self):
        data = dict(paid_payload(), environment='demo', server='Exness-Demo')
        with self.assertRaisesMessage(ValidationError, 'real Exness MT5 accounts only'):
            create_draft_account(self.owner, data)
        self.client.force_login(self.owner)
        self.assertEqual(self.client.post('/api/v1/accounts/', data, content_type='application/json').status_code, 400)
        self.assertFalse(TradingAccount.objects.filter(owner=self.owner).exists())

    def test_trial_demo_cannot_be_newly_activated_after_payment(self):
        from .partner_verification import require_verified
        account = TradingAccount.objects.create(owner=self.owner, label='Previously added on trial',
                                               broker='Exness', environment='demo', server='Exness-Demo')
        with self.assertRaisesMessage(ValidationError, 'real Exness MT5 account'):
            require_verified(account)

    def test_fifth_account_denied(self):
        for n in range(4):create_draft_account(self.owner,paid_payload(str(100000+n)))
        with self.assertRaises(ValidationError):create_draft_account(self.owner,paid_payload("999999"))

    def test_expiry_exact_deadline_denies_new_account(self):
        with self.assertRaises(ValidationError):create_draft_account(self.owner,paid_payload(),at=self.sub.trial_end)
        create_draft_account(self.owner,paid_payload(),at=self.sub.trial_end-timedelta(seconds=1))

    def test_credentials_owner_and_bad_request_never_accepted(self):
        for field,value in [("password","secret"),("owner",self.other.pk),("risk_limit",999)]:
            data=paid_payload();data[field]=value
            with self.assertRaises(ValidationError):create_draft_account(self.owner,data)
        self.assertEqual(TradingAccount.objects.count(),0)

    def test_customer_api_creates_only_own_metadata(self):
        from .models import Broker
        Broker.objects.get_or_create(name='Exness')
        self.client.force_login(self.owner);data=paid_payload()
        first=self.client.post("/api/v1/accounts/",data,content_type="application/json")
        self.assertEqual(first.status_code,201);self.assertFalse(first.json()["execution_connected"])
        self.assertEqual(self.client.post("/api/v1/accounts/",data,content_type="application/json").status_code,200)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get("/api/v1/accounts/"+first.json()["account"]["id"]+"/").status_code,404)


@override_settings(ACCOUNT_FINGERPRINT_KEY=KEY)
@override_settings(REQUIRE_ROOT_MFA=False)
@override_settings(REQUIRE_VERIFIED_EMAIL=False)
@eligible_partner_report
class CapacityConcurrencyTests(TransactionTestCase):
    def test_five_simultaneous_requests_cannot_take_four_slots(self):
        User=get_user_model()
        root=User.objects.create_superuser("root","root@example.test")
        owner=User.objects.create_user("owner","owner@example.test")
        package=PackageVersion.objects.create(name="Four",mode="bundle",price=Decimal("100"),bundle_size=4)
        Subscription.objects.create(owner=owner,package=package,slots=4,paid_through=timezone.now()+timedelta(days=7))
        def add(n):
            close_old_connections()
            try:
                create_draft_account(owner,paid_payload(str(100000+n)))
                return "created"
            except ValidationError:
                return "denied"
            finally:close_old_connections()
        with ThreadPoolExecutor(max_workers=5) as pool:
            outcomes=list(pool.map(add,range(5)))
        self.assertEqual(outcomes.count("created"),4)
        self.assertEqual(outcomes.count("denied"),1)
        self.assertEqual(TradingAccount.objects.filter(owner=owner).count(),4)
