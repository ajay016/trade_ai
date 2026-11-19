from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction, close_old_connections
from django.test import TransactionTestCase, override_settings
from django.utils import timezone
from .models import TradingAccount, AccountIdentityClaim
from .services import create_draft_account
from .identity_claims import verify, lock_server
from .tests import KEY, payload


@override_settings(ACCOUNT_FINGERPRINT_KEY=KEY, PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class IdentityClaimTests(TransactionTestCase):
    def setUp(self):
        User=get_user_model()
        self.one=User.objects.create_superuser('one','one@example.test')
        self.two=User.objects.create_superuser('two','two@example.test')

    def test_concurrent_cross_owner_modes_have_one_reservation(self):
        def add(owner):
            close_old_connections()
            try:
                data=payload('0012345678')
                if owner.pk==self.two.pk:data.update(broker='EXNESS',environment='live',server=' exness-demo ')
                create_draft_account(owner,data)
                return 'created'
            except ValidationError:return 'blocked'
            finally:close_old_connections()
        with ThreadPoolExecutor(max_workers=2) as pool:result=list(pool.map(add,[self.one,self.two]))
        self.assertCountEqual(result,['created','blocked'])
        self.assertEqual(AccountIdentityClaim.objects.count(),1)
        self.assertEqual(TradingAccount.objects.count(),1)

    def test_expiry_allows_new_claim_but_proven_account_wins(self):
        now=timezone.now();first,_=create_draft_account(self.one,payload(),at=now)
        with self.assertRaises(ValidationError):create_draft_account(self.two,payload(),at=now+timedelta(minutes=14))
        second,_=create_draft_account(self.two,payload(),at=now+timedelta(minutes=15))
        self.assertEqual(AccountIdentityClaim.objects.get().account,second)
        with transaction.atomic():verify(first)
        claim=AccountIdentityClaim.objects.get();self.assertTrue(claim.verified);self.assertEqual(claim.account,first)
        with transaction.atomic(),self.assertRaises(ValidationError):verify(second)
        third=get_user_model().objects.create_superuser('third','third@example.test')
        with self.assertRaises(ValidationError):create_draft_account(third,payload(),at=now+timedelta(days=5))

    def test_legacy_verified_alias_blocks_registration(self):
        first,_=create_draft_account(self.one,payload())
        AccountIdentityClaim.objects.all().delete()
        TradingAccount.objects.filter(pk=first.pk).update(identity_fingerprint=first.pending_fingerprint,pending_fingerprint=None)
        # A historical broker label can differ from the one allowed at registration today.
        import hashlib, hmac, json
        legacy = json.dumps(['renamed broker', 'exness-demo', '12345678']).encode()
        TradingAccount.objects.filter(pk=first.pk).update(broker='Renamed broker',
            identity_fingerprint=hmac.new(KEY.encode(), legacy, hashlib.sha256).hexdigest())
        with self.assertRaisesMessage(ValidationError, 'already registered'):
            create_draft_account(self.two, payload())

    def test_other_server_allowed_and_idempotent_retry_does_not_extend_claim(self):
        data=payload();first,_=create_draft_account(self.one,data)
        before=AccountIdentityClaim.objects.get().expires_at
        repeated,created=create_draft_account(self.one,data,at=timezone.now()+timedelta(minutes=5))
        self.assertFalse(created);self.assertEqual(first.pk,repeated.pk)
        self.assertEqual(AccountIdentityClaim.objects.get().expires_at,before)
        other=payload();other['server']='Exness-AnotherServer'
        second,_=create_draft_account(self.two,other)
        self.assertNotEqual(first.identity_claim_key,second.identity_claim_key)
