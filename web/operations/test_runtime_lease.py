from datetime import timedelta
from uuid import uuid4
from django.test import TestCase
from django.core.exceptions import ValidationError
from .test_native_authorization import NativeAuthorizationFixtures
from .models import AccountLease,AccountWorker
from .runtime_lease import renew


class RuntimeLeaseTests(NativeAuthorizationFixtures,TestCase):
    def lease(self,**changes):
        values=dict(account_id=self.a.pk,worker=self.worker,epoch=3,settings_digest='b'*64,
            account_key='a'*64,identity=self.a.identity_fingerprint,
            terminal_path=self.approval.terminal_path,at=self.now)
        values.update(changes);return renew(**values)

    def test_renew_and_fresh_acquire_with_existing_approval(self):
        self.assertEqual(self.lease()['epoch'],3)
        AccountLease.objects.filter(pk=self.a.pk).delete()
        self.assertEqual(self.lease(epoch=0)['epoch'],1)

    def test_expired_epoch_cannot_resurrect_or_steal_lease(self):
        for values in (dict(epoch=2),dict(worker=uuid4()),dict(at=self.now+timedelta(seconds=31))):
            with self.subTest(values=values),self.assertRaises(ValidationError):self.lease(**values)
        self.assertEqual(AccountLease.objects.get(pk=self.a.pk).epoch,3)

    def test_missing_approval_and_binding_drift_rejected(self):
        for changes in (dict(settings_digest='f'*64),dict(identity='f'*64),dict(epoch=True)):
            with self.assertRaises(ValidationError):self.lease(**changes)
        self.approval.enabled=False;self.approval.save()
        with self.assertRaises(ValidationError):self.lease()

    def test_health_failure_rolls_back_renewal_and_approval_bounds_expiry(self):
        previous=AccountLease.objects.get(pk=self.a.pk).expires_at
        AccountWorker.objects.filter(pk=self.a.pk).update(code='FAILED')
        with self.assertRaises(ValidationError):self.lease(at=self.now+timedelta(seconds=1))
        self.assertEqual(AccountLease.objects.get(pk=self.a.pk).expires_at,previous)
        AccountWorker.objects.filter(pk=self.a.pk).update(code='READ_ONLY_READY')
        self.approval.expires_at=self.now+timedelta(seconds=2);self.approval.save()
        self.assertEqual(self.lease()['expires_at'],self.approval.expires_at.isoformat())

    def test_expired_subscription_can_keep_protective_worker_alive(self):
        self.sub.trial_end=self.now;self.sub.save()
        self.assertEqual(self.lease()['status'],'RUNTIME_LEASE_GRANTED')
        with self.assertRaisesMessage(ValidationError,'SUBSCRIPTION_EXPIRED'):self.grant()
