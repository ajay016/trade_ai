from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from io import StringIO
import json
from threading import Barrier
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import close_old_connections
from django.test import Client, TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from operations.models import TrialNotification, WindowsSeat
from tests.trial_fixtures import active_trial, legacy_trial
from .models import BillingAudit, PackageVersion, Subscription
from .services import entitlement, subscription_revision, extend_trial
from .trial_notifications import deliver
from .trial_schedule import adjust


@override_settings(REQUIRE_ROOT_MFA=False, REQUIRE_VERIFIED_EMAIL=True)
class TrialScheduleTests(TestCase):
    def setUp(self):
        users = get_user_model().objects
        self.owner = users.create_superuser('root', 'owner@example.test')
        self.user = users.create_user('trial', 'trial@example.test', email_verified_at=timezone.now())
        self.package = PackageVersion.objects.create(name='Solo', mode='per_account', price=10)
        self.sub = legacy_trial(self.owner, self.user, self.package, days=4)
        self.url = reverse('customer-trial-schedule', args=[self.sub.pk])
        self.client.force_login(self.owner)
        self.start = self.sub.trial_start
        self.before = self.sub.trial_end
        self.change = {'action':'extend', 'expected_revision':subscription_revision(self.sub),
                       'reason':'Private operator note', 'end_at':self.deadline(2)}

    def deadline(self, days):
        return (self.before+timedelta(days=days)).strftime('%Y-%m-%dT17:35')

    def post(self, body):
        return self.client.post(self.url, body, content_type='application/json')

    def test_multiple_changes_one_private_audit_and_email_each(self):
        response = self.post(self.change)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.post(self.change).status_code, 409)
        shortened = self.post(dict(self.change, action='shorten', expected_revision=response.json()['revision'],
                                   end_at=self.deadline(-1)))
        self.assertEqual(shortened.status_code, 200)
        self.sub.refresh_from_db()
        self.assertEqual(self.sub.trial_start, self.start)
        end = (self.before-timedelta(days=1)).replace(hour=17,minute=35,second=0,microsecond=0)
        self.assertEqual(self.sub.trial_end, end)
        self.assertEqual(entitlement(self.sub,end-timedelta(microseconds=1))['state'], 'trial')
        self.assertEqual(entitlement(self.sub,end)['state'], 'expired')
        terminate = dict(action='end', confirmed=True, expected_revision=shortened.json()['revision'],
                         reason=self.change['reason'])
        self.assertEqual(self.post(terminate).status_code, 200)
        self.assertEqual(self.post(terminate).status_code, 409)
        self.sub.refresh_from_db()
        self.assertLessEqual(self.sub.trial_end, timezone.now())
        self.assertEqual(entitlement(self.sub)['state'],'expired')
        self.assertEqual(self.post(dict(terminate,expected_revision=subscription_revision(self.sub))).status_code,400)
        rows = TrialNotification.objects.order_by('pk')
        self.assertEqual([r.change.action for r in rows],['trial_extended','trial_shortened','trial_ended'])
        self.assertTrue(all(r.change.actor==self.owner and r.change.reason==self.change['reason'] for r in rows))
        self.assertEqual(rows[1].change.before['trial_end'], rows[0].change.after['trial_end'])
        self.assertEqual(rows[2].change.before['trial_end'], end.isoformat())
        self.assertFalse(mail.outbox)
        deliver(10)
        deliver(10)
        self.assertEqual(len(mail.outbox),3)
        for row, msg in zip(rows.all(),mail.outbox):
            self.assertEqual(msg.to,[self.user.email])
            self.assertIn(row.change.action.split('_')[1], msg.subject)
            self.assertIsNotNone(row.sent_at)
            for body in (msg.body, msg.alternatives[0].content):
                self.assertIn('Solo',body)
                self.assertIn(self.start.strftime('%d %b %Y at %H:%M UTC'),body)
                self.assertNotIn('Private operator note',body)
        self.assertIn((self.before+timedelta(days=2)).strftime('%d %b %Y at 17:35 UTC'),mail.outbox[0].body)
        self.assertIn(end.strftime('%d %b %Y at 17:35 UTC'),mail.outbox[1].body)

    def test_invalid_times_and_unconfirmed_end_do_not_write(self):
        for change in [{'action':'bogus'}, {'action':'shorten'}, {'reason':' '}, {'reason':'x'*301},
                       {'end_at':self.before.strftime('%Y-%m-%dT%H:%M')}, {'end_at':'2026-02-31T12:04'},
                       {'end_at':'2001-01-01T00:00'}, {'end_at':self.deadline(367)}, {'end_at':None},
                       {'end_at':self.deadline(1)+'Z'}, {'action':'end','confirmed':True}]:
            with self.subTest(change=change):
                self.assertEqual(self.post({**self.change,**change}).status_code,400)
        for flag in (False, 'true', 1):
            self.assertEqual(self.post(dict(action='end', confirmed=flag, reason='why',
                                            expected_revision=self.change['expected_revision'])).status_code,400)
        self.assertEqual(self.post([]).status_code,400)
        self.assertFalse(TrialNotification.objects.exists())
        self.sub.refresh_from_db()
        self.assertEqual(self.before,self.sub.trial_end)

    def test_customer_staff_csrf_and_paid_or_cancelled_trial(self):
        csrf = Client(enforce_csrf_checks=True)
        csrf.force_login(self.owner)
        self.assertEqual(csrf.post(self.url,self.change,content_type='application/json').status_code,403)
        self.assertEqual(self.client.get(self.url).status_code,405)
        self.client.force_login(self.user)
        self.assertNotContains(self.client.get('/billing/'),'data-trial-edit')
        self.assertEqual(self.post(self.change).status_code,403)
        self.user.is_staff=True
        self.user.save()
        self.assertEqual(self.post(self.change).status_code,403)
        self.client.force_login(self.owner)
        for field in ('paid_through','profit_started_at','cancelled_at','payment_hold'):
            setattr(self.sub,field, True if field=='payment_hold' else timezone.now())
            self.sub.save(update_fields=[field])
            self.assertEqual(self.post(dict(self.change,expected_revision=subscription_revision(self.sub))).status_code,400)
            setattr(self.sub,field, False if field=='payment_hold' else None)
            self.sub.save(update_fields=[field])
        self.user.ever_paid_at=timezone.now()
        self.user.save()
        self.assertEqual(self.post(self.change).status_code,400)
        self.assertFalse(TrialNotification.objects.exists())

    def test_email_failure_retry_and_destination_change(self):
        self.assertEqual(self.post(self.change).status_code,200)
        with patch('billing.trial_notifications.send_mail',side_effect=ConnectionRefusedError()):
            deliver(1)
        row=TrialNotification.objects.get()
        self.assertIsNone(row.sent_at)
        self.assertIn('Retry scheduled',row.issue)
        TrialNotification.objects.update(retry_at=timezone.now())
        deliver(1)
        self.assertEqual(len(mail.outbox),1)
        extend_trial(self.owner,self.sub.pk,1,'Approved request')
        self.user.email='new@example.test'
        self.user.save()
        deliver(10)
        self.assertEqual(len(mail.outbox),1)
        self.assertIn('no longer eligible',TrialNotification.objects.order_by('-pk').first().issue)

    def test_failed_queue_rolls_back_change(self):
        with patch('billing.trial_schedule.request_work',side_effect=RuntimeError('rollback')):
            with self.assertRaises(RuntimeError):
                adjust(self.owner,self.sub.pk,**self.change)
        self.sub.refresh_from_db()
        self.assertEqual(self.sub.trial_end,self.before)
        self.assertFalse(BillingAudit.objects.filter(action='trial_extended').exists())
        self.assertFalse(TrialNotification.objects.exists())

    def test_queue_shows_latest_delivery_and_does_not_repeat_earlier_email(self):
        from operations.models import TrialRequest
        TrialRequest.objects.create(owner=self.user,package=self.package,state='approved',slots=1)
        def queue():
            return self.client.get(reverse('trial-queue'), {'status':'active'})
        self.assertEqual(self.post(self.change).status_code,200)
        self.assertContains(queue(), 'Latest change email · Queued')
        deliver(10)
        self.assertContains(queue(), 'Latest change email · Accepted by mail server')
        self.sub.refresh_from_db()
        self.assertEqual(self.post({**self.change,'end_at':self.deadline(3),
                                    'expected_revision':subscription_revision(self.sub)}).status_code,200)
        self.assertContains(queue(), 'Latest change email · Queued')
        self.assertNotContains(queue(), 'Accepted by mail server')
        self.user.email_verified_at=None
        self.user.save()
        self.sub.refresh_from_db()
        self.assertEqual(self.post({**self.change,'end_at':self.deadline(4),
                                    'expected_revision':subscription_revision(self.sub)}).status_code,400)

    def test_cli_uses_same_revision_and_change(self):
        def run(command,**options):
            stream=StringIO()
            call_command('product_billing_operations','--owner','root','trial-schedule',command,
                         '--customer',self.user.email,stdout=stream,**options)
            return json.loads(stream.getvalue())
        current=run('show')
        changed=run('shorten',revision=current['revision'],end_at=self.deadline(-2),reason='Per request')
        self.assertEqual(changed['action'],'trial_shortened')
        self.assertEqual(TrialNotification.objects.get().change.action,'trial_shortened')


@override_settings(LOCAL_MT5_NODE='schedule-test', REQUIRE_VERIFIED_EMAIL=True)
class TrialChangeConcurrency(TransactionTestCase):
    def test_two_edits_same_revision_only_one_wins_and_termination_frees_seat(self):
        users=get_user_model().objects
        owner=users.create_superuser('owner','o@example.test')
        plan=PackageVersion.objects.create(name='Plan',mode='per_account',price=15)
        a=active_trial(users.create_user('a','a@example.test'),plan)
        b=active_trial(users.create_user('b','b@example.test'),plan)
        revision=subscription_revision(a)
        barrier=Barrier(2)
        def change(days):
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                adjust(owner,a.pk,action='extend',expected_revision=revision,reason='Test',
                       end_at=(a.trial_end+timedelta(days=days)).strftime('%Y-%m-%dT%H:%M'))
                return 'ok'
            except ValidationError as exc:
                return exc.code
            finally:
                close_old_connections()
        with ThreadPoolExecutor(2) as pool:
            self.assertCountEqual(list(pool.map(change,[1,2])),['ok','stale'])
        self.assertEqual(TrialNotification.objects.filter(kind='change').count(),1)
        a.refresh_from_db()
        self.assertTrue(WindowsSeat.objects.filter(owner=a.owner).exists())
        adjust(owner,a.pk,action='end',confirmed=True,expected_revision=subscription_revision(a),reason='By request')
        self.assertFalse(WindowsSeat.objects.filter(owner=a.owner).exists())
        self.assertTrue(WindowsSeat.objects.filter(owner=b.owner).exists())
        self.assertEqual(Subscription.objects.get(pk=b.pk).trial_end,b.trial_end)
