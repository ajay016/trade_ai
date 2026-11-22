"""Real Chromium journeys against Django's own test server, without Node/Vite."""
from pathlib import Path
from datetime import timedelta
import re
import uuid
import pyotp
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.contrib.auth import get_user_model
from django.test import override_settings
from django.utils import timezone
from django.core import mail
from playwright.sync_api import sync_playwright, expect
from billing.models import PackageVersion, Subscription, ExtensionRequest
from billing.services import grant_trial
from billing.maintenance import renewals
from trading.models import TradingAccount
from reporting.services import record_deal, record_observation
from operations.services import request_simulation
from accounts.mfa import enroll_root


@override_settings(DEBUG=True, REQUIRE_ROOT_MFA=False, REQUIRE_VERIFIED_EMAIL=False,
                   PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class TemplateBrowserTests(StaticLiveServerTestCase):
    def test_access_expiry_and_payment_cards_desktop_tablet_mobile(self):
        from operations.models import WorkerHost, TerminalSlot, AccountExecutionApproval, AccountRuntimeControl
        from billing.models import Invoice
        def setup_expired():
            host=WorkerHost.objects.create(name='expiry-fixture',mode='simulation')
            slot=TerminalSlot.objects.create(host=host,name='fixture',terminal_path='C:/fixture/terminal64.exe')
            AccountExecutionApproval.objects.create(account=self.account,actor=self.owner,slot=slot,
                enrollment_version=uuid.uuid4(),enabled=True,expires_at=timezone.now()-timedelta(hours=2))
            AccountRuntimeControl.objects.create(account=self.account,desired='running')
        self.db(setup_expired)
        folder=Path(__file__).resolve().parents[2]/'data/product_platform/browser/access-expiry'
        folder.mkdir(parents=True,exist_ok=True)
        for role in ('alice','owner'):
            self.page.set_viewport_size({'width':1440,'height':1000})
            self.login(role)
            url='/accounts/' if role=='alice' else f'/users/{self.a.public_id}/accounts/'
            for environment in ('demo','live'):
                self.db(lambda:TradingAccount.objects.filter(pk=self.account.pk).update(environment=environment))
                for width in (1440,820,390):
                    self.page.set_viewport_size({'width':width,'height':1000})
                    self.go(url)
                    notice=self.page.locator('[data-account-access]')
                    expect(notice.locator('[data-access-title]')).to_have_text('Trading permission expired')
                    expect(self.page.get_by_role('button',name='Renew permission & resume',exact=True)).to_be_visible()
                    expect(notice.locator('[data-access-deadline]')).to_contain_text('UTC')
                    self.page.evaluate('refreshAutomationCards()')
                    expect(notice).to_be_visible()
                    self.assertLessEqual(self.page.evaluate('document.documentElement.scrollWidth'),width+1)
                    notice.evaluate("el => el.scrollIntoView({block:'center'})")
                    self.page.screenshot(path=str(folder/f'{role}-{environment}-{width}.png'),animations='disabled')
            self.page.set_viewport_size({'width':1440,'height':1000})
            self.logout()
        def overdue():
            self.sub.paid_through=timezone.now()-timedelta(days=2);self.sub.save()
            now=timezone.now()
            return Invoice.objects.create(subscription=self.sub,amount=25,currency='USDT',
                due_at=now-timedelta(days=1),period_start=now-timedelta(days=2),period_end=now+timedelta(days=28),
                access_end=now-timedelta(hours=1),maximum_access_end=now+timedelta(days=15)).pk
        invoice=self.db(overdue)
        for role in ('alice','owner'):
            self.login(role)
            url='/accounts/' if role=='alice' else f'/users/{self.a.public_id}/accounts/'
            self.go(url)
            notice=self.page.locator('[data-account-access]')
            expect(notice.locator('[data-access-title]')).to_have_text('Trading paused · Payment overdue')
            expect(self.page.locator('[data-account-resume]')).to_be_hidden()
            expect(self.page.get_by_role('button',name='Disable automation',exact=True)).to_be_enabled()
            link=notice.locator('[data-access-action]')
            expected=f'/billing/invoices/{invoice}/'
            expect(link).to_have_attribute('href',expected)
            self.page.screenshot(path=str(folder/f'{role}-overdue.png'),full_page=True,animations='disabled')
            link.click();self.page.wait_for_url('**'+expected)
            self.assertNotIn('Not Found',self.page.title())
            self.logout()
        self.db(lambda:Invoice.objects.filter(pk=invoice).update(paid_at=timezone.now()))
        self.db(lambda:Subscription.objects.filter(pk=self.sub.pk).update(paid_through=timezone.now()+timedelta(days=30)))
        self.login('alice');self.go('/accounts/')
        expect(self.page.locator('[data-access-title]')).to_have_text('Trading permission expired')
        self.assertEqual(self.db(lambda:AccountRuntimeControl.objects.get(pk=self.account.pk).desired),'running')
        from unittest.mock import patch
        from django.core.exceptions import ValidationError
        self.page.evaluate('window.expiryPageMarker = 17')
        with patch('operations.automation.resume_automation',side_effect=ValidationError('ACCOUNT_CONFIG_BINDING_INVALID')) as resume:
            self.page.get_by_role('button',name='Renew permission & resume',exact=True).click()
            expect(self.page.locator('.automation-feedback')).to_contain_text('The saved connection no longer matches')
            resume.assert_called_once()
        self.assertEqual(self.page.evaluate('window.expiryPageMarker'),17)
        expect(self.page.locator('.automation-feedback')).not_to_contain_text('ACCOUNT_CONFIG_BINDING_INVALID')

    def test_verified_cooldown_feedback_demo_real_owner_customer(self):
        import tempfile
        from unittest.mock import patch
        from operations.fleet import register_host, enqueue
        from operations.provisioning import import_template, prepare
        from operations.models import BrokerEnrollment, AccountRuntimeControl
        with tempfile.TemporaryDirectory() as folder, override_settings(PROVISIONING_ROOT=Path(folder)/'private'):
            exe=Path(folder)/'terminal64.exe';exe.write_bytes(b'MZ'+b'fixture'*100)
            def setup():
                self.account.identity_fingerprint='a'*64;self.account.server='Demo';self.account.save()
                enqueue(self.account)
                host=register_host('feedback-node','mt5_readonly',1,1)
                template=import_template(self.owner,host.pk,'Fixture',exe)
                prepare(self.owner,self.account.pk,template.pk)
                BrokerEnrollment.objects.create(account=self.account,host=host,protected_secret=b'never-decrypted-fixture')
            self.db(setup)
            screenshots=Path(__file__).resolve().parents[2]/'data/product_platform/browser/verification-feedback'
            screenshots.mkdir(parents=True,exist_ok=True)
            for role in ('owner','alice'):
                self.login(role)
                for environment,code in (('demo','DEMO_LOGIN_VERIFIED'),('live','LIVE_LOGIN_VERIFIED')):
                    def verified():
                        TradingAccount.objects.filter(pk=self.account.pk).update(environment=environment)
                        BrokerEnrollment.objects.filter(pk=self.account.pk).update(code=code,failures=0,
                            verified_at=timezone.now(),next_attempt_at=timezone.now()+timedelta(minutes=5))
                    self.db(verified)
                    self.go(f'/accounts/{self.account.pk}/connection/')
                    self.page.evaluate('window.feedbackMarker=41')
                    with patch('operations.enrollment.run_connection') as probe:
                        self.page.locator('.connection-actions button[type=submit]').click()
                        feedback=self.page.locator('[data-setup-feedback]')
                        expect(feedback).to_contain_text('Already verified successfully')
                        expect(feedback).to_contain_text('No new verification was run')
                        expect(feedback.locator('[role=alert]')).to_have_count(0)
                        probe.assert_not_called()
                    self.assertEqual(self.page.evaluate('window.feedbackMarker'),41)
                    for width in (1440,768,390):
                        self.page.set_viewport_size({'width':width,'height':960})
                        expect(feedback).to_be_visible()
                        expect(self.page.locator('[data-account-resume]')).to_be_hidden()
                        if width==390:
                            expect(self.page.locator('.sidebar')).to_be_hidden()
                        self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'))
                        self.page.screenshot(path=str(screenshots/f'{role}-{environment}-{width}.png'),full_page=True,animations='disabled')
                    # A failed retry must stay an error even if an older success exists.
                    self.db(lambda:BrokerEnrollment.objects.filter(pk=self.account.pk).update(code='MT5_CONNECTION_FAILED',failures=1))
                    self.page.reload()
                    with patch('operations.enrollment.run_connection') as probe:
                        self.page.get_by_role('button',name='Retry verification').click()
                        expect(self.page.locator('[data-setup-feedback] [role=alert]')).to_contain_text('Verification did not start')
                        expect(self.page.locator('[data-setup-feedback]')).not_to_contain_text('Already verified successfully')
                        probe.assert_not_called()
                    self.assertFalse(self.db(lambda:AccountRuntimeControl.objects.filter(pk=self.account.pk).exists()))
                self.logout()

    def test_resume_visibility_tracks_activation_demo_real(self):
        import json
        from unittest.mock import patch
        state={'state':'Disabled','activated':False,'message':''}
        self.page.route('**/accounts/activity/?*',lambda route:route.fulfill(content_type='application/json',body=json.dumps({str(self.account.pk):state})))
        for role in ('alice','owner'):
            self.login(role)
            for environment in ('demo','live'):
                self.db(lambda:TradingAccount.objects.filter(pk=self.account.pk).update(environment=environment))
                paths=[f'/accounts/{self.account.pk}/',f'/accounts/{self.account.pk}/connection/']
                if role=='alice':paths.insert(0,'/accounts/')
                for path in paths:
                    self.go(path)
                    resume=self.page.locator('[data-account-resume]')
                    for width in (1440,768,390):
                        self.page.set_viewport_size({'width':width,'height':960})
                        expect(resume).to_be_hidden()
                        expect(resume.locator('button')).to_be_disabled()
                        expect(self.page.get_by_role('button',name='Activate trading',exact=True)).to_be_visible()
                    self.page.evaluate('window.activationMarker=42')
                    def set_activation(actor,account_id,enabled):
                        self.assertEqual(account_id,self.account.pk)
                        state.update(activated=enabled,state='Needs attention' if enabled else 'Disabled')
                    # Only disposable UI fixtures: no host, worker or broker can be started.
                    with patch('operations.automation.set_automation',side_effect=set_activation):
                        self.page.get_by_role('button',name='Activate trading',exact=True).click()
                        expect(resume).to_be_visible();expect(resume.locator('button')).to_be_enabled()
                        self.page.get_by_role('button',name='Disable automation',exact=True).click()
                        expect(resume).to_be_hidden();expect(resume.locator('button')).to_be_disabled()
                    self.assertEqual(self.page.evaluate('window.activationMarker'),42)
            self.logout()

    def test_readable_activity_and_signal_history_for_customer_and_owner(self):
        from operations.models import SignalStream, LiveSignalReceipt, LiveSignalDelivery
        def seed():
            stream=SignalStream.objects.create(name='copy-fixture')
            for n in range(12):
                receipt=LiveSignalReceipt.objects.create(stream=stream,sequence=n+1,event_key=uuid.uuid4(),
                    publisher=uuid.uuid4(),payload={'message_id':n+1,'kind':'new'},digest='a'*64)
                LiveSignalDelivery.objects.create(account=self.account,receipt=receipt,state='done',decision={
                    'outcome':'MANAGEMENT_PARTIAL_OR_BLOCKED','reason':'', 'legs':[],
                    'management':['UNRESOLVED_SOURCE_REFERENCE']})
        self.db(seed)
        self.page.emulate_media(reduced_motion='reduce')
        self.login('alice');self.go(f'/accounts/{self.account.pk}/signals/')
        expect(self.page.locator('tbody tr')).to_have_count(10)
        expect(self.page.locator('tbody tr').first).to_contain_text('Could not identify which signal')
        self.assertNotIn('UNRESOLVED_SOURCE_REFERENCE',self.page.content())
        self.assertNotIn('MANAGEMENT_PARTIAL_OR_BLOCKED',self.page.content())
        self.page.get_by_label('Telegram message number').fill('12')
        self.page.get_by_role('button',name='Apply filters').click()
        expect(self.page.locator('tbody tr')).to_have_count(1)
        self.assertEqual(self.go(f'/accounts/{self.other.pk}/signals/').status,404)
        folder=Path(__file__).resolve().parents[2]/'data/product_platform/browser/activity-copy'
        folder.mkdir(parents=True,exist_ok=True)
        for path,label in [(f'/accounts/{self.account.pk}/signals/','signals'),('/notifications/','notifications')]:
            self.go(path)
            if label=='notifications':
                self.page.get_by_text('Alice account · The broker result needs verification',exact=True).click()
                expect(self.page.get_by_role('link',name='Open account',exact=False)).to_be_visible()
                self.assertNotIn('BROKER_UNCONFIRMED',self.page.content())
                self.assertNotIn('Technical details',self.page.content())
            for width in (1440,768,390):
                self.page.set_viewport_size({'width':width,'height':960})
                self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'))
                self.page.evaluate('window.scrollTo(0,0); document.activeElement.blur()')
                self.page.screenshot(path=str(folder/f'{label}-{width}.png'),full_page=True,animations='disabled')
        self.logout();self.login('owner');self.go('/incidents/')
        self.page.get_by_text('Alice account · The broker result needs verification',exact=True).click()
        self.page.get_by_text('Technical details',exact=True).first.click()
        expect(self.page.get_by_text('BROKER_UNCONFIRMED',exact=True)).to_be_visible()
        for width in (1440,768,390):
            self.page.set_viewport_size({'width':width,'height':960})
            self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'))
            self.page.evaluate('window.scrollTo(0,0); document.activeElement.blur()')
            self.page.screenshot(path=str(folder/f'owner-incidents-{width}.png'),full_page=True,animations='disabled')

    def test_maintenance_add_user_has_required_email_and_visible_duplicate_error(self):
        self.login('owner');self.go('/admin/accounts/user/add/')
        email=self.page.locator('#id_email')
        expect(email).to_be_visible();expect(email).to_have_attribute('required','')
        for width in (1440,768,390):
            self.page.set_viewport_size({'width':width,'height':960})
            self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'))
        self.page.locator('#id_username').fill('browsercreated')
        email.fill('ALICE@example.test')
        self.page.locator('#id_password1').fill('Strong-fixture-password-9981')
        self.page.locator('#id_password2').fill('Strong-fixture-password-9981')
        self.page.locator('input[name=_save]').click()
        expect(self.page.locator('.field-email .errorlist')).to_contain_text('already exists')
        self.page.locator('#id_email').fill('browsercreated@example.test')
        self.page.locator('#id_password1').fill('Strong-fixture-password-9981')
        self.page.locator('#id_password2').fill('Strong-fixture-password-9981')
        self.page.locator('input[name=_save]').click()
        expect(self.page.locator('.success')).to_contain_text('added successfully')
        self.assertTrue(self.db(lambda:get_user_model().objects.filter(email='browsercreated@example.test',is_superuser=False).exists()))

    def test_owner_personal_accounts_and_explicit_customer_workspace(self):
        self.db(lambda:TradingAccount.objects.create(owner=self.owner,label='Owner personal',broker='Fixture'))
        self.login('owner');self.go('/accounts/')
        expect(self.page.locator('.broker-card')).to_contain_text('Owner personal')
        expect(self.page.locator('.broker-card').filter(has_text='Alice account')).to_have_count(0)
        self.go('/users/')
        folder=Path(__file__).resolve().parents[2]/'data/product_platform/browser/customer-workspaces'
        folder.mkdir(parents=True,exist_ok=True)
        for width in (1440,768,390):
            self.page.set_viewport_size({'width':width,'height':900})
            expect(self.page.get_by_role('heading',name='Customers',exact=True)).to_be_visible()
            self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'))
            self.page.screenshot(path=str(folder/f'customer-directory-{width}.png'),animations='disabled')
        self.page.set_viewport_size({'width':1440,'height':900})
        row=self.page.locator('tbody tr').filter(has_text='alice@example.test')
        row.get_by_role('link',name='View accounts (1)').click()
        expect(self.page.locator('h1')).to_have_text('Customer accounts')
        expect(self.page.locator('.broker-card')).to_contain_text('Alice account')
        expect(self.page.locator('.broker-card').filter(has_text='Owner personal')).to_have_count(0)
        expect(self.page.get_by_role('link',name='Add account',exact=True)).to_have_count(0)
        for width in (1440,768,390):
            self.page.set_viewport_size({'width':width,'height':900})
            identity=self.page.locator('.customer-account-identity').bounding_box()
            controls=self.page.locator('.broker-card .account-automation').bounding_box()
            if width==1440:
                self.assertGreaterEqual(controls['x'], identity['x']+identity['width']-1)
            else:
                self.assertGreaterEqual(controls['y'], identity['y']+identity['height']-1)
            self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'))
            self.page.screenshot(path=str(folder/f'customer-accounts-{width}.png'),animations='disabled')
        self.page.locator('.broker-card').get_by_role('link',name='Reports',exact=False).click()
        expect(self.page.get_by_role('heading',name='Trades for alice@example.test')).to_be_visible()
        expect(self.page.locator('tbody')).to_contain_text('Alice account')
        expect(self.page.locator('tbody')).not_to_contain_text('Bob private')
        export=self.page.get_by_role('link',name='Export CSV')
        response=self.context.request.get(self.live_server_url+export.get_attribute('href'))
        self.assertEqual(response.status,200)
        self.assertIn('Alice account',response.text());self.assertNotIn('Bob private',response.text())
        self.page.locator('[name=account]').locator('xpath=following-sibling::span').click()
        self.page.locator('.select2-search__field').last.fill('Bob')
        expect(self.page.get_by_role('option',name='Bob private')).to_have_count(0)
        self.page.keyboard.press('Escape')
        self.page.get_by_role('button',name='Apply filters').click()
        expect(self.page.get_by_role('heading',name='Trades for alice@example.test')).to_be_visible()

    def test_real_account_activation_uses_same_customer_controls_without_orders(self):
        from unittest.mock import patch
        self.db(lambda:TradingAccount.objects.filter(pk=self.account.pk).update(environment='live'))
        self.login('alice')
        self.go('/accounts/')
        card=self.page.locator('.broker-card').filter(has_text='Alice account')
        expect(card.locator('.type-chip')).to_have_text('Real')
        for width in (1440,768,390):
            self.page.set_viewport_size({'width':width,'height':900})
            expect(card.get_by_role('button',name='Activate trading')).to_be_visible()
            self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'))
        with patch('operations.automation.set_automation') as action:
            card.get_by_role('button',name='Activate trading').click()
            expect(card.get_by_text('Activation requested.',exact=False)).to_be_visible()
            self.assertEqual(action.call_args.args[1],self.account.pk)
            self.assertTrue(action.call_args.args[2])
            card.get_by_role('button',name='Disable automation').click()
            expect(card.get_by_text('Automation disabled.',exact=False)).to_be_visible()
            self.assertFalse(action.call_args.args[2])
        self.go(f'/accounts/{self.account.pk}/')
        expect(self.page.get_by_role('button',name='Activate trading')).to_be_visible()
        self.assertNotIn('manage.py',self.page.content())

    def test_activation_readiness_failure_demo_real(self):
        from unittest.mock import patch
        from django.core.exceptions import ValidationError
        self.login('alice')
        for environment in ('demo','live'):
            self.db(lambda:TradingAccount.objects.filter(pk=self.account.pk).update(environment=environment))
            for path in ('/accounts/',f'/accounts/{self.account.pk}/'):
                self.go(path)
                self.page.evaluate('window.activationMarker=42')
                with patch('operations.automation.set_automation',side_effect=ValidationError('P2_DEMO_ACCOUNT_OR_TERMINAL_INVALID')):
                    self.page.get_by_role('button',name='Activate trading',exact=True).click()
                    expect(self.page.get_by_text('Activation did not complete.',exact=False)).to_be_visible()
                self.assertNotIn('P2_DEMO_ACCOUNT_OR_TERMINAL_INVALID',self.page.content())
                expect(self.page.locator('[data-account-resume]')).to_be_hidden()
                expect(self.page.get_by_role('button',name='Activate trading',exact=True)).to_be_enabled()
                self.assertEqual(self.page.evaluate('window.activationMarker'),42)

    def test_customer_account_cards_lot_rules_and_delete(self):
        from unittest.mock import patch
        self.login('alice')
        self.go('/accounts/')
        card=self.page.locator('.broker-card').filter(has_text='Alice account')
        expect(card.get_by_role('button',name='Activate trading')).to_be_visible()
        with patch('operations.automation.set_automation') as action:
            card.get_by_role('button',name='Activate trading').click()
            expect(card.get_by_text('Activation requested.',exact=False)).to_be_visible()
            card.get_by_role('button',name='Disable automation').click()
            expect(card.get_by_text('Automation disabled.',exact=False)).to_be_visible()
            self.assertEqual(action.call_count,2)
        card.get_by_role('link',name='Lot rules').click()
        increase=self.page.get_by_label('Allow conditional double / triple lots for this account')
        expect(increase).not_to_be_checked()
        self.page.get_by_label('Help about channel lot increases').click()
        expect(self.page.get_by_text('5 price units means',exact=False)).to_be_visible()
        screenshots=Path(__file__).resolve().parents[2]/'data/product_platform/browser/channel-sizing'
        screenshots.mkdir(parents=True,exist_ok=True)
        for width in (1440,768,390):
            self.page.set_viewport_size({'width':width,'height':900})
            overflow=self.page.evaluate("Array.from(document.querySelectorAll('main *')).filter(e=>e.getBoundingClientRect().right>innerWidth+1).map(e=>[e.tagName,e.className,Math.round(e.getBoundingClientRect().right)]).slice(0,6)")
            self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),(width,overflow))
            if width>=768:
                self.assertGreater(self.page.locator('.lot-table').bounding_box()['width'],self.page.locator('[data-lot-rules]').bounding_box()['width']*.95)
            self.assertLess(self.page.get_by_role('button',name='Remove',exact=True).first.bounding_box()['height'],65)
            self.page.evaluate('window.scrollTo(0,0); document.activeElement.blur()')
            self.page.screenshot(path=str(screenshots/f'lots-{width}.png'),full_page=True,animations='disabled')
        self.page.get_by_role('button',name='Add row').click()
        self.page.get_by_label('Equity floor').last.fill('15000')
        self.page.get_by_label('Lots per target').last.fill('0.30')
        increase.check()
        self.page.get_by_label('I confirm the sizing change',exact=False).check()
        self.page.get_by_role('button',name='Save rules').click()
        expect(self.page.get_by_label('Lots per target').last).to_have_value('0.30')
        expect(increase).to_be_checked()
        self.page.get_by_label('I confirm the sizing change',exact=False).check()
        self.page.once('dialog',lambda dialog:dialog.accept())
        self.page.get_by_role('button',name='Reset defaults').click()
        expect(self.page.get_by_label('Lots per target').last).to_have_value('0.25')
        expect(increase).not_to_be_checked()
        self.go(f'/accounts/{self.account.pk}/connection/')
        self.assertNotIn('manage.py',self.page.content())
        self.go(f'/accounts/{self.account.pk}/')
        self.page.get_by_role('link',name='Delete account').click()
        self.page.get_by_label('Type Alice account to confirm').fill('Alice account')
        self.page.get_by_role('button',name='Permanently delete account').click()
        expect(self.page.get_by_text('Account deleted.',exact=True)).to_be_visible()
        self.assertFalse(self.db(lambda:TradingAccount.objects.filter(pk=self.account.pk).exists()))
        self.assertTrue(self.db(lambda:TradingAccount.objects.filter(pk=self.other.pk).exists()))

    def test_account_actions_have_distinct_visible_targets_at_each_width(self):
        self.login('alice')
        self.go('/accounts/')
        card=self.page.locator('.broker-card').filter(has_text='Alice account')
        actions=card.get_by_role('navigation',name='Manage Alice account')
        folder=Path(__file__).resolve().parents[2]/'data/product_platform/browser/account-actions'
        folder.mkdir(parents=True,exist_ok=True)
        for width in (1440,768,390):
            self.page.set_viewport_size({'width':width,'height':950})
            colors=[]
            for name in ('Lot rules','Signal history','Delete account'):
                link=actions.get_by_role('link',name=name,exact=True)
                expect(link).to_be_visible()
                box=link.bounding_box()
                self.assertGreaterEqual(box['height'],42)
                self.assertLessEqual(box['x']+box['width'],width)
                self.assertTrue(link.evaluate("""e => {
                    e.scrollIntoView({block:'center'});
                    const r=e.getBoundingClientRect();
                    return e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));
                }"""))
                colors.append(link.evaluate('e => getComputedStyle(e).backgroundColor'))
            self.assertNotIn('rgba(0, 0, 0, 0)',colors)
            self.assertNotEqual(colors[0],colors[2])
            card.screenshot(path=str(folder/f'card-{width}.png'),animations='disabled')
        actions.get_by_role('link',name='Delete account').click()
        expect(self.page.get_by_label('Type Alice account to confirm')).to_be_visible()

    def test_billing_trial_extension_inline_is_owner_only_and_retry_safe(self):
        self.db(lambda:Subscription.objects.filter(pk=self.sub.pk).update(trial_end=timezone.now()-timedelta(hours=1)))
        self.login('alice')
        self.go('/billing/')
        expect(self.page.get_by_text('Extend trial',exact=True)).to_have_count(0)
        self.logout()
        self.login('owner')
        self.go(f'/users/{self.a.public_id}/accounts/')
        self.page.get_by_role('link',name='Extend trial',exact=True).click()
        form=self.form('Grant extension')
        for width in (1440,768,390):
            self.page.set_viewport_size({'width':width,'height':950})
            submit=form.get_by_role('button',name='Grant extension')
            expect(submit).to_be_visible()
            self.assertLessEqual(submit.bounding_box()['x']+submit.bounding_box()['width'],width)
        revision=form.locator('[name=expected_revision]').input_value()
        before=self.db(lambda:Subscription.objects.get(pk=self.sub.pk).trial_end)
        form.get_by_label('Extension days').fill('3')
        form.get_by_label('Extension reason').fill('Browser fixture extension')
        self.page.evaluate('window.billingMarker=1')
        form.get_by_role('button',name='Grant extension').click()
        expect(self.page.locator('[data-billing-feedback]')).to_contain_text('Trial extended through')
        self.assertEqual(self.page.evaluate('window.billingMarker'),1)
        form.locator('[name=expected_revision]').evaluate('(e, v) => e.value=v', revision)
        form.get_by_label('Extension days').fill('3')
        form.get_by_label('Extension reason').fill('Repeat request')
        form.get_by_role('button',name='Grant extension').click()
        expect(self.page.locator('[data-billing-workspace] .error')).to_contain_text('trial changed')
        self.assertEqual(self.db(lambda:Subscription.objects.get(pk=self.sub.pk).trial_end),before+timedelta(days=3))

    def test_original_controller_console_owner_browser(self):
        from unittest.mock import patch
        from datetime import UTC, datetime
        state={'state':'STOPPED','exclusive_lock':False,'halt':False,'decision':{},'started':None,'mode':'READY_TO_START'}
        calls=[]
        def stand_in(action,*args):
            if action=='status':
                if state['exclusive_lock']:
                    state.update(heartbeat=datetime.now(UTC).isoformat(),age=0,telegram_seen=True)
                return state.copy()
            if action=='coverage':
                return {'days':[dict(day='2026-10-30',messages=3,live=2,entry_evidence=1,decisions=2,management=0,timed_entries=0)],'previous_days':[]}
            if action=='evidence':
                return {'total':1,'page':1,'pages':1,'retention_days':10,'items':[dict(id=7,text='Fixture OPEN',outcome='MISSING_DECISION')]}
            calls.append(action)
            if action in ('start','restart'):
                state.update(state='CONNECTED_IDLE',exclusive_lock=True,started=datetime.now(UTC).isoformat())
            elif action=='stop':state.update(state='STOPPED',exclusive_lock=False)
            return {'result': 'P2_DEMO_RESTART_CHECK_PASSED' if action=='resume' else 'REQUEST_ACCEPTED'}
        with patch('portal.legacy_console.gateway',side_effect=stand_in):
            self.login('owner');self.go('/controllers/')
            self.page.get_by_role('link',name='Exness Telegram demo controller').click()
            for width in (1440,768,390):
                self.page.set_viewport_size({'width':width,'height':900})
                self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'))
                folder=Path(__file__).resolve().parents[2]/'data/product_platform/browser/demo-console'
                folder.mkdir(parents=True,exist_ok=True)
                self.page.screenshot(path=str(folder/f'owner-console-{width}.png'),animations='disabled')
            self.page.get_by_role('button',name='Start demo trading',exact=True).click()
            expect(self.page.locator('[data-controller-result]')).to_contain_text('REQUEST ACCEPTED')
            self.page.get_by_role('link',name='Refresh status').click()
            expect(self.page.locator('[data-session-state]')).to_have_text('Listening for signals',timeout=12000)
            self.page.get_by_role('button',name='Restart demo trading').click()
            expect(self.page.locator('[data-controller-result]')).to_contain_text('REQUEST ACCEPTED')
            self.page.get_by_role('button',name='Stop controller').click()
            expect(self.page.locator('[data-session-state]')).to_have_text('STOPPED')
            self.page.get_by_role('button',name='Check recovery').click()
            expect(self.page.locator('[data-controller-result]')).to_contain_text('Recovery passed')
            self.assertEqual(calls,['start','restart','stop','resume'])
            self.page.get_by_role('link',name='Messages & outcomes').click()
            self.page.get_by_text('#7',exact=False).first.click()
            expect(self.page.get_by_text('Fixture OPEN')).to_be_visible()
            self.page.get_by_role('link',name='Day coverage').click()
            expect(self.page.get_by_text('2026-10-30',exact=True)).to_be_visible()
            with patch('portal.legacy_console.collect',return_value=([('diagnostic',timezone.now(),{'error_type':'FixtureError'})],[],0)):
                self.page.get_by_role('link',name='Incident log').click()
                expect(self.page.locator('summary').filter(has_text='FixtureError')).to_be_visible()
            self.go('/overview/');self.logout();self.login('alice')
            self.assertEqual(self.go('/controllers/demo-session/').status,403)

    def test_owner_telegram_login_through_panel(self):
        from unittest.mock import patch
        self.login('owner')
        self.go('/controllers/')
        self.page.get_by_role('link', name='Telegram connection', exact=True).click()
        panel_navigations = []
        self.page.on('framenavigated', lambda frame: panel_navigations.append(frame.url))
        with patch('portal.telegram_login.run_step', side_effect=['wait', 'code', 'disconnected', 'invalid_code', 'password', 'connected', 'connected']) as worker:
            self.page.get_by_label('Telegram phone number').fill('+12345678910')
            self.page.get_by_role('button', name='Send login code').click()
            expect(self.page.get_by_role('status')).to_contain_text('limiting code requests')
            expect(self.page.get_by_label('Telegram phone number')).to_have_value('+12345678910')
            self.page.get_by_role('button', name='Send login code').click()
            self.page.get_by_label('Telegram login code').fill('54321')
            self.page.get_by_role('button', name='Check connection').click()
            expect(self.page.get_by_role('status')).to_contain_text('Enter the login code')
            expect(self.page.get_by_label('Telegram login code')).to_have_value('54321')
            self.page.get_by_role('button', name='Verify code').click()
            expect(self.page.get_by_role('status')).to_contain_text('rejected that code')
            self.page.get_by_label('Telegram login code').fill('54322')
            self.page.get_by_role('button', name='Verify code').click()
            self.page.get_by_label('Telegram two-step password').fill('fixture-secret')
            self.page.get_by_role('button', name='Verify password').click()
            expect(self.page.get_by_role('status')).to_contain_text('connection verified')
            self.assertNotIn('fixture-secret', self.page.content())
            self.page.get_by_role('button', name='Check connection').click()
            expect(self.page.get_by_role('status')).to_contain_text('connection verified')
            self.assertEqual([c.args[0] for c in worker.call_args_list], ['send','send','check','code','code','password','check'])
            with patch('operations.publisher_setup.prepare', return_value={'account_routes':2}):
                self.page.get_by_role('button',name='Prepare publisher transport').click()
                expect(self.page.locator('[data-publisher-result]')).to_contain_text('2 account routes')
            self.assertEqual(panel_navigations, [])
            for width in (390, 768, 1440):
                self.page.set_viewport_size({'width':width,'height':900})
                self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
            self.logout(); self.login('alice')
            self.assertEqual(self.go('/controllers/telegram/').status, 403)
            self.assertEqual(worker.call_count, 7)

    def test_maintenance_user_fields_and_group_transfer_responsive(self):
        from django.contrib.auth.models import Group
        self.db(lambda:Group.objects.create(name='Browser reviewers'))
        self.login('owner')
        for width in (1440,768,390):
            self.page.set_viewport_size({'width':width,'height':960})
            self.go(f'/admin/accounts/user/{self.a.pk}/change/')
            self.page.locator('#id_groups_from').select_option(label='Browser reviewers')
            self.page.locator('#id_groups_add').click()
            expect(self.page.locator('#id_groups_to option')).to_have_text(['Browser reviewers'])
            self.page.locator('#id_groups_to').select_option(label='Browser reviewers')
            self.page.locator('#id_groups_remove').click()
            expect(self.page.locator('#id_groups_to option')).to_have_count(0)
            self.assertEqual(self.page.locator('#id_groups_to_title label').evaluate('e=>getComputedStyle(e).color'),
                             self.page.locator('.brand').evaluate('e=>getComputedStyle(e).color'))
            self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth<=innerWidth'))
            field=self.page.locator('#id_email')
            self.assertTrue(field.evaluate('e=>e.getBoundingClientRect().right<=e.closest(".form-row").getBoundingClientRect().right'))
            folder=Path(__file__).resolve().parents[2]/'data/product_platform/browser/full-ui-audit'
            folder.mkdir(parents=True,exist_ok=True)
            self.page.evaluate('window.scrollTo(0,0)')
            self.page.screenshot(path=str(folder/f'maintenance-controls-final-{width}.png'),full_page=True,animations='disabled')

    @override_settings(ACCOUNT_FINGERPRINT_KEY='f'*40)
    def test_populated_page_inventory_visual_audit(self):
        """All product screen families, with synthetic data and no worker/MT5 calls."""
        import json
        from .tests_ui_fixtures import seed_audit
        from .views import PAGES, OWNER_PAGES, AUTH
        admin_paths=self.db(lambda:seed_audit(self))
        account=str(self.account.pk)
        owner_paths=[f'/{name}/' for name in PAGES]+[
            '/controllers/setup/','/controllers/report-collection/','/controllers/close-all/',
            '/controllers/resources/','/controllers/message-inbox/','/controllers/email-check/','/controllers/telegram/','/accounts/new/','/packages/?tab=invoices','/packages/?tab=methods','/packages/?tab=receipts',
            '/controllers/provisioning/','/controllers/brokers/','/controllers/hosts/',
            f'/accounts/{account}/',f'/accounts/{account}/connection/',
            f'/controllers/accounts/{account}/',f'/controllers/accounts/{account}/runtime/',
            f'/controllers/accounts/{account}/configuration/',f'/controllers/accounts/{account}/order-intents/',
        ]+admin_paths
        customer_paths=[f'/{name}/' for name in PAGES if name not in OWNER_PAGES]+['/accounts/new/',f'/accounts/{account}/',f'/accounts/{account}/connection/']
        folder=Path(__file__).resolve().parents[2]/'data/product_platform/browser/full-ui-audit'
        folder.mkdir(parents=True,exist_ok=True)
        manifest=[];issues=[];height_checks=[]
        for role,paths in [('owner',owner_paths),('alice',customer_paths),('public',['/']+[f'/{name}/' for name in AUTH])]:
            if role!='public':self.login(role)
            for width in (1440,768,390):
                self.page.set_viewport_size({'width':width,'height':960})
                for index,path in enumerate(paths):
                    response=self.go(path)
                    if response.status!=200:issues.append((role,width,path,'HTTP',response.status))
                    self.page.locator('details:not(.appearance-menu)').evaluate_all('(nodes)=>nodes.forEach(n=>n.open=true)')
                    self.page.wait_for_timeout(80)
                    if not self.page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'):
                        issues.append((role,width,path,'viewport overflow'))
                    if role!='public':
                        expect(self.page.locator('.sidebar')).to_have_count(1)
                        detached=self.page.locator('.panel form>label[for]').evaluate_all('(nodes)=>nodes.filter(n=>{const c=document.getElementById(n.htmlFor);return c&&!n.contains(c)}).map(n=>n.htmlFor)')
                        if detached:issues.append((role,width,path,'detached grid labels',detached))
                    unnamed = self.page.locator("input:not([type=hidden]), select, textarea, button").evaluate_all('''controls=>controls.filter(el=>{
                        if (!el.getClientRects().length || el.closest('[aria-hidden=true]') || el.getAttribute('aria-hidden')==='true') return false;
                        const labelled = (el.getAttribute('aria-labelledby') || '').split(' ').some(id=>document.getElementById(id)?.textContent.trim());
                        const label = [...(el.labels || [])].some(l=>l.textContent.trim() || l.getAttribute('aria-label')?.trim() || l.querySelector('img[alt]:not([alt=""])'));
                        return !(labelled || label || el.getAttribute('aria-label')?.trim() || el.title.trim() ||
                            (el.tagName==='BUTTON' && el.textContent.trim()) ||
                            (['submit','reset','button'].includes(el.type) && el.value));
                    }).map(el=>el.tagName+':'+(el.name||el.className||el.id))''')
                    if unnamed:issues.append((role,width,path,'unlabelled controls',unnamed))
                    clipped=self.page.locator('input,select,textarea').evaluate_all('''nodes=>nodes.filter(e=>{
                        const r=e.getBoundingClientRect();if(r.width<5||r.height<5)return false;
                        for(let p=e.parentElement;p;p=p.parentElement){const s=getComputedStyle(p),b=p.getBoundingClientRect();
                            if(['hidden','clip'].includes(s.overflowX)&&(r.right>b.right+2||r.left<b.left-2))return true;
                        }return false;
                    }).map(e=>e.id||e.name)''')
                    if clipped:issues.append((role,width,path,'clipped controls',clipped))
                    if path=='/admin/' and width==768:
                        main=self.page.locator('#content-main').bounding_box()
                        recent=self.page.locator('#content-related').bounding_box()
                        if recent['y']<main['y']+main['height']:
                            issues.append((role,width,path,'tablet dashboard columns compressed'))
                    if path=='/controllers/':
                        tools=self.page.get_by_role('navigation',name='Operations tools')
                        expect(tools.get_by_role('link')).to_have_count(6)
                        actions=self.page.locator('.ops-top > section').first.bounding_box()
                        hosts=self.page.locator('.ops-hosts').bounding_box()
                        if width==1440:
                            self.assertAlmostEqual(actions['y'],hosts['y'],delta=2)
                            self.assertAlmostEqual(actions['height'],hosts['height'],delta=1)
                            self.assertGreater(hosts['x'],actions['x']+actions['width'])
                        else:
                            self.assertGreaterEqual(hosts['y'],actions['y']+actions['height'])
                    if path in ('/trades/','/overview/','/accounts/'):
                        expect(self.page.locator('link[href*="operations.css"], link[href*="page_layouts.css"]')).to_have_count(0)
                    # Compare actual neighbours, including the last, incomplete row.
                    # A stacked card gets its own height; only side-by-side edges must match.
                    rows=self.page.locator('[data-card-row], .maintenance #changelist.filtered').evaluate_all('''groups=>groups.map(group=>{
                        const cards=[...group.children].map(el=>el.getBoundingClientRect()).filter(r=>r.width&&r.height);
                        let pairs=0, mismatch=0;
                        for(let i=0;i<cards.length;i++)for(const b of cards.slice(i+1)){
                            const a=cards[i];if(a.right<=b.left+1 && Math.min(a.bottom,b.bottom)>Math.max(a.top,b.top)+1){
                                pairs++;mismatch=Math.max(mismatch,Math.abs(a.top-b.top),Math.abs(a.bottom-b.bottom));
                            }
                        }
                        return {group:group.className,cards:cards.length,pairs,mismatch};
                    })''')
                    for row in rows:
                        height_checks.append(dict(role=role,path=path,width=width,**row))
                        if row['mismatch']>1:issues.append((role,width,path,'unaligned card edges',row))
                    if width==1440 and path in ('/users/','/subscription/','/profile/','/incidents/','/controllers/hosts/','/controllers/close-all/','/controllers/telegram/'):
                        self.assertTrue(any(row['pairs'] for row in rows), (role,path,'expected paired cards'))
                    for href in self.page.locator('.section-links a').evaluate_all('nodes=>nodes.map(n=>n.hash)'):
                        expect(self.page.locator(href)).to_have_count(1)
                    if path=='/packages/?tab=receipts' and width==390:
                        review=self.page.locator('.review-table tbody tr').first
                        expect(review.get_by_role('link',name='Review receipt')).to_be_visible()
                        self.assertEqual(review.locator('td').last.evaluate('e=>getComputedStyle(e).borderRightWidth'),'0px')
                    # Browser diagnostics and screenshots survive an assertion failure.
                    slug=f'{role}-{index:02}-{width}'
                    self.page.screenshot(path=str(folder/(slug+'.png')),full_page=True,animations='disabled')
                    manifest.append({'role':role,'path':path,'width':width,'image':slug+'.png','title':self.page.title()})
            if role!='public':self.logout()
        (folder/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
        (folder/'issues.json').write_text(json.dumps(issues,indent=2),encoding='utf-8')
        (folder/'card-rows.json').write_text(json.dumps(height_checks,indent=2),encoding='utf-8')
        self.assertEqual(issues,[])

    def test_report_filters_full_width_and_multiselect_without_nested_input(self):
        self.login('owner')
        folder=Path(__file__).resolve().parents[2]/'data/product_platform/browser/report-filters'
        folder.mkdir(parents=True,exist_ok=True)
        for width in (1920,1440,768,390):
            self.page.set_viewport_size({'width':width,'height':1080})
            self.go('/trades/?scope=fleet')
            filters=self.page.locator('form.table-filters')
            geometry=filters.evaluate('e=>{const p=e.parentElement,s=getComputedStyle(p);return {width:e.getBoundingClientRect().width,available:p.clientWidth-parseFloat(s.paddingLeft)-parseFloat(s.paddingRight)}}')
            self.assertAlmostEqual(geometry['width'],geometry['available'],delta=2)
            search=filters.locator('.select2-search__field')
            style=search.evaluate('e=>{const s=getComputedStyle(e);return {border:s.borderTopWidth,background:s.backgroundColor,shadow:s.boxShadow}}')
            self.assertEqual(style,{'border':'0px','background':'rgba(0, 0, 0, 0)','shadow':'none'})
            expect(self.page.locator('.data-table tbody')).to_contain_text('XAUUSD')
            self.page.screenshot(path=str(folder/f'empty-selection-{width}.png'),full_page=True,animations='disabled')
            for name in ('Alice account','Bob private'):
                search.fill(name)
                self.page.get_by_role('option',name=name+' · Fixture',exact=True).click()
            expect(filters.locator('.select2-selection__choice')).to_have_count(2)
            # Chips wrap inside the control, including when there are several accounts.
            self.assertTrue(filters.locator('.select2-selection--multiple').evaluate('e=>e.scrollWidth<=e.clientWidth+1'))
            self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth<=innerWidth'))
            self.page.screenshot(path=str(folder/f'selected-accounts-{width}.png'),full_page=True,animations='disabled')
            filters.get_by_role('button',name='Apply filters',exact=True).click()
            expect(self.page.locator('.select2-selection__choice')).to_have_count(2)
            expect(self.page.locator('.data-table tbody')).to_contain_text('XAUUSD')
            self.page.locator('.select2-selection__choice__remove').first.click()
            self.page.keyboard.press('Escape')
            expect(self.page.locator('.select2-selection__choice')).to_have_count(1)

    def test_studio_redesign_compact_forms_serials_and_responsive_screens(self):
        def seed():
            TradingAccount.objects.bulk_create([TradingAccount(owner=self.owner,label=f'Studio {i:02}',broker='Fixture',masked_login='***') for i in range(25)])
        self.db(seed);self.login('owner')
        folder=Path(__file__).resolve().parents[2]/'data/product_platform/browser/reference-panel'
        folder.mkdir(parents=True,exist_ok=True)
        paths=['/overview/','/accounts/','/trades/','/users/','/packages/','/controllers/',
            '/controllers/hosts/','/controllers/brokers/','/controllers/setup/','/admin/','/admin/accounts/user/',
            '/controllers/provisioning/','/controllers/resources/','/controllers/message-inbox/',
            '/controllers/report-collection/','/controllers/email-check/','/incidents/','/help/',
            f'/accounts/{self.account.pk}/connection/',
            f'/controllers/accounts/{self.account.pk}/configuration/',
            f'/controllers/accounts/{self.account.pk}/runtime/']
        for width in (1440,768,390):
            self.page.set_viewport_size({'width':width,'height':960})
            for path in paths:
                self.assertEqual(self.go(path).status,200)
                self.page.wait_for_timeout(300)
                self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth <= innerWidth'),(width,path))
                # Mixed-content sections must retain their surface even with a table inside.
                sections=self.page.locator('.app .panel').evaluate_all('(nodes)=>nodes.map(n=>({background:getComputedStyle(n).backgroundColor,border:getComputedStyle(n).borderTopWidth,padding:getComputedStyle(n).paddingTop}))')
                self.assertTrue(all(s['background']!='rgba(0, 0, 0, 0)' and float(s['border'][:-2])>0 and float(s['padding'][:-2])>0 for s in sections),(width,path,sections))
                if width==1440:
                    expect(self.page.get_by_role('navigation',name='Workspace',exact=True)).to_be_visible()
                    widths=self.page.locator('main input:not([type=hidden]):not([type=checkbox]):not([type=radio])').evaluate_all('(nodes)=>nodes.map(n=>n.getBoundingClientRect().width)')
                    self.assertTrue(all(value<=361 for value in widths),(path,widths))
                name=path.strip('/').replace('/','-') or 'home'
                self.page.screenshot(path=str(folder/f'{name}-{width}.png'),full_page=True,animations='disabled')
        self.page.set_viewport_size({'width':1440,'height':960});self.go('/accounts/?page=2')
        cards = self.page.locator('.broker-cards')
        expect(cards.locator('.card-serial')).to_have_text([f'#{i}' for i in range(11,21)])
        expect(self.page.get_by_label('Rows per page',exact=True)).to_have_value('10')
        self.page.get_by_role('button',name='25 rows per page',exact=True).click()
        expect(cards.locator('.broker-card')).to_have_count(25)
        self.page.get_by_label('Appearance',exact=True).click()
        self.page.get_by_role('button',name='Reference lime',exact=True).click()
        self.assertEqual(self.page.locator('html').get_attribute('data-panel-theme'),'reference')
        self.assertEqual(self.page.locator('.sidebar').evaluate('(e)=>getComputedStyle(e).backgroundColor'),'rgb(47, 51, 55)')
        self.go('/overview/')
        self.assertEqual(self.page.locator('html').get_attribute('data-panel-theme'),'reference')
        self.page.screenshot(path=str(folder/'reference-overview-1440.png'),full_page=True,animations='disabled')
        self.go('/accounts/')
        self.page.screenshot(path=str(folder/'reference-accounts-1440.png'),full_page=True,animations='disabled')
        self.page.get_by_label('Appearance',exact=True).click()
        self.page.get_by_role('button',name='Ivory jade',exact=True).click()
        self.assertEqual(self.page.locator('.sidebar').evaluate('(e)=>getComputedStyle(e).backgroundColor'),'rgb(37, 46, 43)')
        self.page.set_viewport_size({'width':1920,'height':1080})
        self.page.evaluate('window.scrollTo(0, 0)')
        self.page.screenshot(path=str(folder/'jade-accounts-desktop.png'),animations='disabled')
        self.page.get_by_label('Appearance',exact=True).click()
        self.page.get_by_role('button',name='Reference lime',exact=True).click()
        self.page.screenshot(path=str(folder/'reference-accounts-desktop.png'),animations='disabled')



    @override_settings(WORKER_ENCRYPTION_KEY='MDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDA=')
    def test_local_gateway_certificate_screen_and_no_execution(self):
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from operations.models import AccountRuntimeControl
        with TemporaryDirectory() as tmp,patch('operations.gateway_tls.directory',return_value=Path(tmp)/'tls'):
            self.login('owner');self.go('/controllers/hosts/')
            self.page.get_by_role('button',name='Create local HTTPS certificate',exact=True).click()
            expect(self.page.get_by_text('Certificate configured until',exact=False)).to_be_visible()
            self.page.get_by_text('Gateway commands',exact=True).click()
            expect(self.page.get_by_text('product_gateway_tls serve',exact=False)).to_be_visible()
            self.assertEqual(self.db(lambda:AccountRuntimeControl.objects.filter(desired='running').count()),0)
            self.logout();self.login();self.assertEqual(self.go('/controllers/hosts/').status,403)

    def test_setup_centre_navigation_and_responsive_account_steps(self):
        self.login('owner');self.go('/controllers/')
        self.page.get_by_role('link',name='Account setup centre',exact=True).click()
        expect(self.page.get_by_role('heading',name='Account setup centre',exact=True)).to_be_visible()
        row=self.page.locator('tbody tr').filter(has_text='Alice account')
        row.get_by_role('link',name='Demo connection verified').click()
        expect(self.page.get_by_role('navigation',name='Workspace',exact=True)).to_be_visible()
        self.go('/controllers/setup/')
        folder=Path(__file__).resolve().parents[2]/'data/product_platform/browser'
        folder.mkdir(parents=True,exist_ok=True)
        for width in (390,768,1440):
            self.page.set_viewport_size({'width':width,'height':900})
            self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
            if width==390:
                self.page.wait_for_function("document.querySelector('.sidebar').getBoundingClientRect().right <= 0")
                self.assertTrue(self.page.locator('.sidebar').evaluate('(node)=>node.inert'))
                self.page.get_by_role('button',name='Open navigation').click()
                expect(self.page.get_by_role('navigation',name='Workspace',exact=True)).to_be_in_viewport()
                self.page.keyboard.press('Escape')
                self.page.wait_for_function("document.querySelector('.sidebar').getBoundingClientRect().right <= 0")
            self.page.screenshot(path=str(folder/f'setup-centre-{width}.png'),full_page=True,animations='disabled')
        self.logout();self.login()
        self.assertEqual(self.go('/controllers/setup/').status,403)

    def test_adopt_existing_observer_from_setup_screen(self):
        import tempfile
        from unittest.mock import patch
        from operations.fleet import register_host,enqueue
        from operations.provisioning import import_template
        from operations.models import TerminalSlot,AccountWorker,TerminalPreparation
        with tempfile.TemporaryDirectory() as folder, override_settings(PROVISIONING_ROOT=Path(folder)/'private'):
            exe=Path(folder)/'terminal64.exe';exe.write_bytes(b'MZ'+b'fixture'*100)
            def setup():
                self.account.identity_fingerprint='a'*64;self.account.server='demo';self.account.save()
                host=register_host('adopt-browser','mt5_readonly',1,1);enqueue(self.account)
                template=import_template(self.owner,host.pk,'Fixture',exe)
                slot=TerminalSlot.objects.create(host=host,name='existing',terminal_path=str(exe).casefold(),broker='fixture',server='demo',fingerprint='a'*64)
                AccountWorker.objects.filter(pk=self.account.pk).update(slot=slot)
                return template.pk
            self.db(setup);self.login('owner');self.go('/controllers/provisioning/')
            self.page.get_by_role('button',name='Use existing terminal',exact=True).click()
            expect(self.page.get_by_role('status')).to_contain_text('EXISTING_OBSERVER_PREPARED')
            self.go('/accounts/'+str(self.account.pk)+'/connection/')
            expect(self.page.get_by_role('button',name='Save protected credentials',exact=True)).to_be_visible()
            self.assertEqual(self.db(lambda:TerminalPreparation.objects.count()),1)

    def test_signal_history_filters_and_shows_account_evidence_across_screen_sizes(self):
        from operations.models import SignalStream, LiveSignalReceipt, LiveSignalDelivery
        def populate():
            stream=SignalStream.objects.create(name='history-browser')
            for n in range(1,13):
                receipt=LiveSignalReceipt.objects.create(stream=stream,sequence=n,event_key=uuid.uuid4(),
                    publisher=uuid.uuid4(),payload={'message_id':n,'kind':'new'},digest='a'*64)
                LiveSignalDelivery.objects.create(receipt=receipt,account=self.account,state='done',decision={
                    'outcome':'ENTRY_BLOCKED','reason':'QUOTE_STALE','legs':[],'management':[]})
        self.db(populate)
        self.login()
        self.go('/accounts/')
        self.page.locator('.broker-card').filter(has_text='Alice account').get_by_role('link',name='Signal history').click()
        expect(self.page.locator('tbody tr')).to_have_count(10)
        for width in (390,768,1440):
            self.page.set_viewport_size({'width':width,'height':900})
            self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),width)
        self.page.get_by_label('Telegram message number').fill('4')
        self.page.get_by_role('button',name='Apply filters').click()
        expect(self.page.locator('tbody tr')).to_have_count(1)
        expect(self.page.locator('tbody')).to_contain_text('The latest price was too old')

    def test_owner_registers_shared_mt5_base_from_panel(self):
        from tempfile import TemporaryDirectory
        from django.test import override_settings
        from operations.models import BrokerTerminalTemplate
        from operations.fleet import register_host
        self.db(lambda:register_host('shared-browser','mt5_readonly',3,2))
        with TemporaryDirectory() as folder, override_settings(PROVISIONING_ROOT=Path(folder)/'private'):
            exe=Path(folder)/'terminal64.exe'
            exe.write_bytes(b'MZ'+b'synthetic binary'*20)
            self.login('owner');self.go('/controllers/provisioning/')
            self.page.get_by_label('Template host').select_option(label='Shared Browser')
            self.page.get_by_label('Use as shared MT5 base').check()
            self.page.get_by_label('Trusted terminal executable').fill(str(exe))
            self.page.get_by_role('button',name='Save broker template',exact=True).click()
            expect(self.page.get_by_role('status')).to_contain_text('TEMPLATE_PINNED')
            self.assertTrue(self.db(lambda:BrokerTerminalTemplate.objects.filter(host__name='shared-browser',broker='*').exists()))

    def test_broker_catalogue_owner_edit_and_customer_search(self):
        self.db(lambda:Subscription.objects.filter(pk=self.sub.pk).update(slots=2,paid_through=timezone.now()+timedelta(days=7),trial_end=None))
        from unittest.mock import patch
        from trading.models import Broker
        self.login('owner');self.go('/accounts/')
        url=self.page.url
        self.page.get_by_role('link',name='Add / manage brokers',exact=True).click()
        modal=self.page.get_by_role('dialog',name='Manage brokers')
        expect(modal).to_be_visible()
        expect(modal.get_by_label('Broker name',exact=True)).to_be_visible()
        self.assertEqual(self.page.url,url)
        for width in (1440,768,390):
            self.page.set_viewport_size({'width':width,'height':900})
            self.assertTrue(modal.evaluate('e=>e.scrollWidth<=e.clientWidth+1'))
            folder=Path(__file__).resolve().parents[2]/'data/product_platform/browser/account-onboarding'
            folder.mkdir(parents=True,exist_ok=True)
            self.page.screenshot(path=str(folder/f'broker-names-{width}.png'),animations='disabled')
        modal.get_by_label('Broker name',exact=True).fill('Browser Broker')
        modal.get_by_role('button',name='Save broker',exact=True).click()
        expect(modal.locator('tbody')).to_contain_text('Browser Broker')
        expect(modal.locator('.broker-feedback')).to_contain_text('Broker saved')
        self.assertEqual(self.page.url,url)
        self.page.keyboard.press('Escape')
        self.logout();self.login();self.go('/accounts/')
        expect(self.page.get_by_role('link',name='Add / manage brokers')).to_have_count(0)
        self.page.get_by_role('link',name='Add account').click()
        modal=self.page.get_by_role('dialog',name='Add an MT5 account')
        control=modal.locator('input[name="broker_id"]')
        broker=modal.get_by_role('textbox',name='Broker',exact=True)
        expect(broker).to_have_value('Exness')
        expect(broker).not_to_be_editable()
        expect(modal.get_by_role('combobox')).to_have_count(0)
        modal.get_by_text('Real',exact=True).click()
        expect(control).to_have_value(str(self.db(lambda:Broker.objects.get(name='Exness').pk)))
        expect(modal.get_by_role('radio',name='Demo')).to_have_count(0)
        self.assertNotIn('Enter my server',modal.inner_text())
        modal.get_by_label('MT5 server',exact=True).fill('Exness-UserSuppliedServer')
        modal.get_by_label('Account label',exact=True).fill('Catalogue account')
        modal.get_by_label('MT5 login',exact=True).fill('123456')
        modal.get_by_label('MT5 password',exact=True).fill('browser-fixture-password')
        url=self.page.url
        with patch('operations.account_onboarding.connect_registered',return_value={'status':'LIVE_LOGIN_VERIFIED'}) as connect, patch('trading.partner_verification.check',return_value='verified'):
            modal.get_by_role('button',name='Connect account',exact=True).click()
            expect(modal.get_by_role('link',name='View connected account')).to_be_visible()
            self.assertEqual(connect.call_count,1)
        self.assertEqual(self.page.url,url)
        self.assertEqual(self.db(lambda:TradingAccount.objects.get(label='Catalogue account').server),'Exness-UserSuppliedServer')
        expect(modal.locator('[name=password]')).to_have_value('')
        self.assertEqual(self.go('/controllers/brokers/').status,403)

    def test_owner_checks_exness_report_access_inline(self):
        from unittest.mock import patch
        from trading.exness_report import ReportUnavailable
        self.login('owner')
        self.go('/help/')
        form = self.page.locator('#exness-access-check')
        button = form.get_by_role('button', name='Check Exness connection')
        with patch('trading.exness_report.read_page', side_effect=[ReportUnavailable('access'),
                   {'totals': {'count': 0}, 'data': []}]) as read:
            button.click()
            expect(form.get_by_role('status')).to_contain_text('Check the report permission')
            button.click()
            expect(form.get_by_role('status')).to_contain_text('has no accounts')
            self.assertEqual(read.call_count, 2)
        self.assertTrue(self.page.url.endswith('/help/'))

    def test_duplicate_debt_is_visible_on_first_registration_submit(self):
        from unittest.mock import patch
        from billing.models import Invoice
        from operations.models import BrokerEnrollment, WorkerHost
        from trading.models import ExnessClientClaim

        def prepare():
            now = timezone.now()
            Subscription.objects.filter(pk=self.sub.pk).update(slots=2, paid_through=now+timedelta(days=7), trial_end=None)
            original = grant_trial(self.owner, self.b, self.package)
            Invoice.objects.create(subscription=original, kind='profit', amount=150, currency='USD',
                period_start=now-timedelta(days=1), period_end=now, due_at=now, access_end=now, maximum_access_end=now)
            return ExnessClientClaim.objects.create(client_uid=uuid.uuid4(), owner=self.b), WorkerHost.objects.create(name='visual-qa')

        claim, host = self.db(prepare)
        def authenticate(actor, account_id, login, password):
            account = TradingAccount.objects.get(pk=account_id)
            account.identity_fingerprint = account.pending_fingerprint
            account.save(update_fields=['identity_fingerprint'])
            BrokerEnrollment.objects.create(account=account, host=host, code='LIVE_LOGIN_VERIFIED',
                verified_at=timezone.now(), protected_secret=b'fixture')
            return {'status':'LIVE_LOGIN_VERIFIED'}

        folder = Path(__file__).resolve().parents[2]/'data/product_platform/browser/account-onboarding'
        folder.mkdir(parents=True, exist_ok=True)
        self.login()
        for width, height in [(1440,900),(768,900),(390,844)]:
            self.db(lambda: claim.conflicting_profiles.remove(self.a))
            self.page.set_viewport_size({'width':width,'height':height})
            self.go('/accounts/')
            self.page.get_by_role('link',name='Add account').click()
            modal = self.page.get_by_role('dialog',name='Add an MT5 account')
            modal.get_by_text('Real',exact=True).click()
            expect(modal.get_by_label('Broker',exact=True)).to_have_value('Exness')
            for label,value in [('Account label','Second Exness account'),('MT5 server','Exness-Real'),
                                ('MT5 login','123456'),('MT5 password','fixture')]:
                modal.get_by_label(label,exact=True).fill(value)
            self.page.evaluate('window.registrationPageMarker = 1')
            with patch('operations.account_onboarding.connect_registered',side_effect=authenticate), \
                    patch('trading.exness_report.lookup',return_value=claim.client_uid):
                modal.get_by_role('button',name='Connect account').click()
                alert = modal.get_by_role('alert')
                expect(alert).to_contain_text('Account registration blocked.')
                expect(alert).to_contain_text('outstanding payment')
                self.page.screenshot(path=str(folder/f'debt-block-{width}.png'),animations='disabled')
                expect(alert).to_be_in_viewport(ratio=1)
            self.assertEqual(self.page.evaluate('window.registrationPageMarker'),1)
            expect(modal.get_by_label('MT5 password',exact=True)).to_have_value('')
            expect(modal.get_by_role('link',name='Open connection details')).to_have_count(0)
            self.assertEqual(self.db(lambda: TradingAccount.objects.filter(owner=self.a).count()),1)

    def test_registration_modal_explains_missing_partner_on_submit(self):
        from operations.models import BrokerEnrollment, WorkerHost
        from unittest.mock import patch

        def prepare():
            Subscription.objects.filter(pk=self.sub.pk).update(slots=2, paid_through=timezone.now()+timedelta(days=7), trial_end=None)
            return WorkerHost.objects.create(name='registration-partner')
        host = self.db(prepare)

        def login_succeeded(actor, account_id, login, password):
            account = TradingAccount.objects.get(pk=account_id)
            account.identity_fingerprint = account.pending_fingerprint
            account.save(update_fields=['identity_fingerprint'])
            BrokerEnrollment.objects.create(account=account, host=host, code='LIVE_LOGIN_VERIFIED', verified_at=timezone.now())
            return {'status':'LIVE_LOGIN_VERIFIED'}

        self.login()
        self.page.set_viewport_size({'width':390,'height':844})
        self.go('/accounts/')
        self.page.get_by_role('link', name='Add account').click()
        modal = self.page.get_by_role('dialog', name='Add an MT5 account')
        modal.get_by_text('Real', exact=True).click()
        expect(modal.get_by_label('Broker',exact=True)).to_have_value('Exness')
        for label, value in [('Account label','Partner report test'), ('MT5 server','Exness-Real'),
                             ('MT5 login','223',), ('MT5 password','fixture')]:
            modal.get_by_label(label, exact=True).fill(value)
        with patch('operations.account_onboarding.connect_registered', side_effect=login_succeeded), \
                patch('trading.exness_report.lookup', return_value=None) as lookup:
            modal.get_by_role('button', name='Connect account').click()
            alert = modal.get_by_role('alert')
            expect(alert).to_contain_text('Account not listed under our Exness partner')
            expect(alert).to_contain_text('Trading is blocked')
            lookup.assert_called_once()
        expect(modal.get_by_role('button', name='Connect account')).to_have_count(0)
        modal.get_by_role('link', name='Open connection details').click()
        expect(self.page.locator('#partner-check')).to_contain_text('Confirm the partner link')
        expect(self.page.get_by_role('button', name='Activate trading')).to_be_disabled()

    def test_customer_partner_check_unlocks_activation_on_same_page(self):
        from uuid import uuid4
        from unittest.mock import patch
        from operations.models import WorkerHost, BrokerEnrollment
        def prepare():
            TradingAccount.objects.filter(pk=self.account.pk).update(broker='Exness', server='Exness-Real',
                environment='live', identity_fingerprint='4'*64, partner_status='pending')
            host=WorkerHost.objects.create(name='fixture-partner')
            BrokerEnrollment.objects.create(account=self.account, host=host, code='LIVE_LOGIN_VERIFIED',
                verified_at=timezone.now(), protected_secret=b'fixture')
        self.db(prepare)
        self.login(); self.go('/accounts/')
        card=self.page.locator('.broker-card').filter(has_text=self.account.label)
        expect(card.get_by_role('button', name='Activate trading')).to_be_disabled()
        expect(card.get_by_role('link', name='Review partner verification')).to_have_count(0)
        card.get_by_role('link', name='View connection').click()
        expect(self.page.get_by_role('button', name='Retry partner check')).to_have_count(0)
        from trading.partner_verification import retry_due_partner_check
        def retry():
            retry_due_partner_check(WorkerHost.objects.get(name='fixture-partner'))
        with patch('trading.exness_report.lookup', return_value=None):
            self.db(retry)
        self.page.evaluate('refreshAutomationCards()')
        for width in (390, 768, 1440):
            self.page.set_viewport_size({'width':width,'height':900})
            expect(self.page.locator('#partner-check')).to_contain_text('Account not listed under our Exness partner')
            expect(self.page.get_by_role('button', name='Activate trading')).to_be_disabled()
            self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
        self.db(lambda: TradingAccount.objects.filter(pk=self.account.pk).update(partner_checked_at=None))
        with patch('trading.exness_report.lookup', return_value=uuid4()):
            self.db(retry)
            self.page.evaluate('refreshAutomationCards()')
            expect(self.page.locator('#partner-check')).to_contain_text('Exness partner verified')
        expect(self.page.get_by_role('button', name='Activate trading')).to_be_enabled()

    def test_windows_host_setup_browser_and_unchanged_limits(self):
        from operations.models import WorkerHost
        self.login('owner');self.go('/controllers/')
        self.page.get_by_role('link',name='Manage Windows hosting',exact=True).click()
        self.page.get_by_label('Machine identifier',exact=True).fill('test-node')
        self.page.get_by_label('Display name',exact=True).fill('Test Windows computer')
        self.page.get_by_role('button',name='Register machine',exact=True).click()
        expect(self.page.locator('tbody')).to_contain_text('Test Windows computer')
        self.page.get_by_text('Edit display name',exact=True).click()
        self.page.get_by_label('Machine display name',exact=True).fill('Renamed computer')
        self.page.get_by_role('button',name='Save machine name',exact=True).click()
        expect(self.page.locator('tbody')).to_contain_text('Renamed computer')
        self.assertEqual(self.db(lambda:WorkerHost.objects.get(name='test-node').capacity),1)
        for width in (390,768,1440):
            self.page.set_viewport_size({'width':width,'height':900})
            self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
        self.logout();self.login();self.assertEqual(self.go('/controllers/hosts/').status,403)

    def test_shared_navigation_on_operational_panels(self):
        self.login('owner')
        for path in ['/controllers/provisioning/','/controllers/email-check/','/controllers/resources/',
                     '/controllers/close-all/','/accounts/'+str(self.account.pk)+'/connection/']:
            self.assertEqual(self.go(path).status,200)
            expect(self.page.get_by_role('navigation',name='Workspace',exact=True)).to_be_visible()
            expect(self.page.get_by_role('button',name='Sign out',exact=True)).to_have_count(1)
        folder=Path(__file__).resolve().parents[2]/'data/product_platform/browser'
        folder.mkdir(parents=True,exist_ok=True)
        for width in (390,768,1440):
            self.page.set_viewport_size({'width':width,'height':900})
            self.go('/controllers/provisioning/')
            self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
            if width==390:
                self.page.get_by_role('button',name='Open navigation').click()
                expect(self.page.get_by_role('navigation',name='Workspace',exact=True)).to_be_in_viewport()
                self.page.keyboard.press('Escape')
            self.page.screenshot(path=str(folder/f'panel-shell-{width}.png'),full_page=True)

    def test_numbered_tables_select_search_and_custom_calendar(self):
        def seed():
            TradingAccount.objects.bulk_create([TradingAccount(owner=self.a,label=f'Browser account {i:03}',broker='Fixture',masked_login='***') for i in range(70)])
        self.db(seed)
        self.login();self.go('/accounts/')
        pager=self.page.get_by_role('navigation',name='Table pagination',exact=True)
        expect(pager).to_be_visible()
        pager.get_by_role('link',name='Next page',exact=True).click()
        expect(pager.locator('[aria-current="page"]')).to_contain_text('2')
        self.page.get_by_label('Search accounts',exact=True).fill('069')
        self.page.get_by_role('button',name='Apply filters',exact=True).click()
        expect(self.page.locator('.broker-cards')).to_contain_text('Browser account 069')
        expect(self.page.locator('.broker-card')).to_have_count(1)
        self.go('/trades/')
        select=self.page.locator('select[name="account"]')
        select.locator('xpath=following-sibling::span').click()
        self.page.locator('.select2-search__field').last.fill('069')
        self.page.get_by_role('option',name='Browser account 069 · Fixture',exact=True).click()
        self.assertEqual(len(select.input_value()),36)
        self.page.get_by_label('Start date (UTC)',exact=True).click()
        calendar=self.page.get_by_role('dialog',name='Choose date')
        expect(calendar).to_be_visible()
        calendar.get_by_role('button',name='Next month',exact=True).click()
        calendar.locator('.calendar-grid button').first.click()
        calendar.get_by_role('button',name='Apply date',exact=True).click()
        expect(calendar).to_have_count(0)
        for width in (390,768,1440):
            self.page.set_viewport_size({'width':width,'height':900})
            self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth <= innerWidth'))

    def test_resource_sample_owner_navigation_and_mobile_tablet_layout(self):
        from unittest.mock import patch
        report=dict(machine='Local test computer',terminal_count=1,logical_processors=8,elapsed_seconds=2,
            physical_bytes=16000000000,available_bytes=8000000000,terminals=[dict(pid=321,
            rss_bytes=200000000,private_bytes=180000000,handles=140,machine_cpu_percent=2.5,
            matching_slots=[dict(host='Windows node',slot='Account terminal')])])
        self.login('owner');self.go('/controllers/')
        self.page.get_by_role('link',name='Measure local MT5 resources',exact=True).click()
        with patch('operations.terminal_resources.measure',return_value=report):
            self.page.get_by_role('button',name='Measure local terminals',exact=True).click()
            expect(self.page.get_by_role('status')).to_contain_text('Resource sample saved')
        expect(self.page.get_by_text('Terminal process 321',exact=True)).to_be_visible()
        expect(self.page.get_by_text('Capacity acceptance: pending.',exact=False)).to_be_visible()
        with patch('operations.terminal_resources.dispatch_summary',return_value=dict(
                scan_limit=1000,scan_capped=True,scanned_deliveries=1000,deliveries=990,
                samples=20,p50_ms=125,p95_ms=350,unfinished=10,missing_timing=958,clock_exclusions=2)):
            self.go('/controllers/resources/')
        expect(self.page.get_by_text('Sample limit reached.',exact=False)).to_be_visible()
        expect(self.page.get_by_text('958 processed without an entry timestamp',exact=False)).to_be_visible()
        for width in (390,768,1440):
            self.page.set_viewport_size({'width':width,'height':900})
            if width<768:
                self.page.wait_for_function("document.querySelector('.sidebar').getBoundingClientRect().right <= 0")
            self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'))
            folder=Path(__file__).resolve().parents[2]/'data/product_platform/browser'
            folder.mkdir(parents=True,exist_ok=True)
            self.page.screenshot(path=str(folder/f'terminal_resources_{width}.png'),full_page=True,animations='disabled')
        self.go('/overview/');self.logout();self.login('alice')
        self.assertEqual(self.go('/controllers/resources/').status,403)

    @override_settings(NATIVE_GRANTS_ENABLED=True)
    def test_owner_close_all_screen_scope_confirmation_and_responsive_results(self):
        self.login('owner');self.go('/controllers/')
        self.page.get_by_role('link',name='Close all account exposure',exact=True).click()
        expect(self.page.get_by_role('heading',name='Close all account exposure',exact=True)).to_be_visible()
        self.page.get_by_label('Reason',exact=True).fill('Browser fixture closure')
        self.page.get_by_role('checkbox').check()
        self.page.get_by_role('button',name='Request Close all account exposure',exact=True).click()
        expect(self.page.get_by_text('Close request recorded.',exact=False)).to_be_visible()
        expect(self.page.get_by_text('CLOSE_ALL_WAITING_WORKER',exact=False).first).to_be_visible()
        for width in (390,768,1440):
            self.page.set_viewport_size({'width':width,'height':900})
            self.page.evaluate("Promise.all(document.getAnimations().filter(a=>a.effect?.getTiming().iterations!==Infinity).map(a=>a.finished.catch(()=>{})))")
            self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'))
            folder=Path(__file__).resolve().parents[2]/'data/product_platform/browser'
            folder.mkdir(parents=True,exist_ok=True)
            self.page.screenshot(path=str(folder/f'owner_close_all_{width}.png'),full_page=True)
        self.logout();self.login('alice')
        self.assertEqual(self.go('/controllers/close-all/').status,403)

    @override_settings(ACCOUNT_FINGERPRINT_KEY='f'*40)
    def test_customer_verified_product_trade_report_filters_and_isolation(self):
        def load_evidence():
            import hashlib,hmac
            from reporting.test_broker_import import fixture_report
            from reporting.broker_import import import_capture,fingerprint
            from reporting.attribution import attribute_product_capture
            capture=fixture_report();identity=capture['account']
            self.account.server=identity['server']
            self.account.identity_fingerprint=fingerprint('Fixture',identity['server'],identity['login']);self.account.save()
            import_capture(self.account,capture)
            secret=hmac.new(b'f'*40,str(self.account.pk).encode(),hashlib.sha256).digest()
            binding=dict(version=1,account_id=str(self.account.pk),identity_fingerprint=self.account.identity_fingerprint,settings_digest='a'*64)
            ledger=dict(version=1,scope='product_demo:'+str(self.account.pk),settings_digest='a'*64,
                binding=hmac.new(secret,str([identity['login'],identity['server']]).encode(),hashlib.sha256).hexdigest(),
                attempts={'a':dict(status='CLOSED',request=dict(signal_key='browser-channel-signal',allocation=1,symbol='XAUUSD',side='BUY',volume='.02'),
                    evidence=dict(history_verified=True,position_id=99,deal_tickets=[100]))})
            attribute_product_capture(self.account,self.owner,capture,ledger,binding,b'f'*40)
        self.db(load_evidence)
        self.login('alice');self.go('/trades/')
        self.page.get_by_label('Origin',exact=True).select_option('bot')
        self.page.get_by_role('button',name='Apply filters',exact=True).click()
        expect(self.page.get_by_text('· browser-channel-signal',exact=False)).to_be_visible()
        self.page.get_by_label('Origin',exact=True).select_option('unknown')
        self.page.get_by_role('button',name='Apply filters',exact=True).click()
        expect(self.page.get_by_text('· browser-channel-signal',exact=False)).to_have_count(0)
        self.go('/overview/');self.logout();self.login('bob');self.go('/trades/?origin=bot')
        expect(self.page.get_by_text('· browser-channel-signal',exact=False)).to_have_count(0)

    @override_settings(WORKER_ENCRYPTION_KEY='MDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDA=')
    def test_account_credential_browser_never_displays_secret_or_starts_worker(self):
        from operations.models import WorkerHost,BrokerEnrollment,AccountRuntimeControl
        from worker_gateway.models import Credential
        def setup():
            host=WorkerHost.objects.create(name='browser-key-host',mode='mt5_readonly',capacity=2,concurrency=1)
            BrokerEnrollment.objects.create(account=self.account,host=host,code='DEMO_LOGIN_VERIFIED',verified_at=timezone.now(),protected_secret=b'fixture')
        self.db(setup);self.login('owner');self.go(f'/controllers/accounts/{self.account.pk}/configuration/')
        button=self.page.get_by_role('button',name='Create or reuse account credential',exact=True)
        button.click();expect(self.page.get_by_role('status')).to_contain_text('ACCOUNT_CREDENTIAL_CREATED')
        button.click();expect(self.page.get_by_role('status')).to_contain_text('ACCOUNT_CREDENTIAL_REUSED')
        self.assertEqual(self.db(lambda:Credential.objects.count()),1)
        self.assertFalse(self.db(lambda:AccountRuntimeControl.objects.exists()))
        self.assertNotIn('SHARED_SECRET',self.page.content())

    def test_account_configuration_navigation_upload_errors_and_scope(self):
        self.login('owner');self.go(f'/controllers/accounts/{self.account.pk}/runtime/')
        self.page.get_by_role('link',name='Review account configuration',exact=True).click()
        expect(self.page.get_by_role('heading',name='Account configuration',exact=True)).to_be_visible()
        self.page.get_by_label('Account manifest JSON',exact=True).set_input_files(
            {'name':'invalid.json','mimeType':'application/json','buffer':b'{"version":1,"version":2}'})
        self.page.get_by_role('button',name='Stage configuration',exact=True).click()
        expect(self.page.get_by_role('alert')).to_contain_text('ACCOUNT_CONFIG_INVALID')
        from operations.models import AccountConfiguration
        row=self.db(lambda:AccountConfiguration.objects.create(account=self.account,actor=self.owner,manifest={'settings':{'lot':'0.02'}},
            digest='a'*64,enrollment_version=uuid.uuid4(),state='APPROVED'))
        self.page.reload()
        self.page.get_by_role('button',name='Check recovery — no orders',exact=True).click()
        expect(self.page.locator('[data-recovery-result]')).to_contain_text('The saved account configuration could not be verified.')
        self.page.get_by_role('button',name='Revoke configuration',exact=True).click()
        expect(self.page.get_by_role('status')).to_contain_text('CONFIGURATION_REVOKED')
        self.db(row.refresh_from_db);self.assertEqual(row.state,'REVOKED')
        expect(self.page.get_by_role('heading',name='Equivalent server commands',exact=True)).to_be_visible()
        for width in (390,768,1440):
            self.page.set_viewport_size({'width':width,'height':900})
            self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'))
        self.go('/overview/');self.logout();self.login('alice')
        self.assertEqual(self.go(f'/controllers/accounts/{self.account.pk}/configuration/').status,403)

    def test_account_runtime_requests_and_commands(self):
        self.login('owner');self.go(f'/controllers/accounts/{self.account.pk}/order-intents/')
        self.page.get_by_role('link',name='Account trading worker →',exact=True).click()
        expect(self.page.get_by_role('heading',name='Account trading worker',exact=True)).to_be_visible()
        self.page.get_by_label('Reason',exact=True).fill('Browser stop test')
        self.page.get_by_role('button',name='Request stop',exact=True).click()
        expect(self.page.get_by_role('status')).to_contain_text('Runtime request recorded')
        expect(self.page.get_by_text('Browser stop test',exact=False)).to_be_visible()
        self.page.get_by_label('Reason',exact=True).fill('Cannot activate unapproved account')
        self.page.get_by_role('button',name='Request start',exact=True).click()
        expect(self.page.get_by_role('alert')).to_contain_text('PRODUCT_RUNTIME_NOT_ACTIVATED')
        expect(self.page.get_by_role('heading',name='Close positions while trading is stopped')).to_be_visible()
        self.page.get_by_label('Closure reason',exact=True).fill('Blocked unapproved emergency fixture')
        self.page.get_by_role('button',name='Request closure-only worker',exact=True).click()
        expect(self.page.get_by_role('alert')).to_contain_text('PRODUCT_RUNTIME_NOT_ACTIVATED')
        expect(self.page.get_by_text('product_account_runtime close_only',exact=False)).to_be_visible()
        for width in (390,768,1440):
            self.page.set_viewport_size({'width':width,'height':900})
            self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'))
        self.go('/overview/');self.logout();self.login('alice')
        self.assertEqual(self.go(f'/controllers/accounts/{self.account.pk}/runtime/').status,403)

    def test_message_replay_routing_import_receipt_and_customer_denial(self):
        import json
        from operations.test_signal_inbox import message
        self.login('owner');self.go('/controllers/')
        self.page.get_by_role('link',name='Message delivery rehearsal',exact=True).click()
        expect(self.page.get_by_role('heading',name='Connect the product Telegram collector',exact=True)).to_be_visible()
        expect(self.page.get_by_role('link',name='Open Telegram connection')).to_have_attribute('href','/controllers/telegram/')
        self.page.get_by_label('Stream name',exact=True).fill('browser-replay')
        self.page.get_by_label('Account',exact=True).select_option(str(self.account.pk))
        self.page.get_by_role('button',name='Save replay route',exact=True).click()
        expect(self.page.get_by_role('status')).to_contain_text('REPLAY_ROUTE_SAVED')
        self.page.get_by_label('Import stream').select_option('browser-replay')
        self.page.get_by_label('Replay JSON file').set_input_files({'name':'replay.json','mimeType':'application/json','buffer':json.dumps([message()]).encode()})
        self.page.get_by_role('button',name='Import replay sequence',exact=True).click()
        expect(self.page.get_by_role('status')).to_contain_text('REPLAY_BATCH_RECORDED')
        self.page.get_by_role('button',name='Record next replay receipt',exact=True).click()
        expect(self.page.get_by_role('status')).to_contain_text('REPLAY_RECEIPT_RECORDED')
        self.page.get_by_label('Interpretation stream').select_option('browser-replay')
        self.page.get_by_label('Channel ID',exact=True).fill('-100123')
        self.page.get_by_role('button',name='Bind interpreter',exact=True).click()
        expect(self.page.get_by_role('status')).to_contain_text('INTERPRETER_BOUND')
        self.page.get_by_label('Stream to interpret').select_option('browser-replay')
        self.page.get_by_label('Account to interpret').select_option(str(self.account.pk))
        self.page.get_by_role('button',name='Interpret next message',exact=True).click()
        expect(self.page.get_by_role('status')).to_contain_text('INTERPRETATION_RECORDED')
        expect(self.page.get_by_text('CONTEXT_ONLY_NO_ORDER',exact=False)).to_be_visible()
        for width in (390,768,1440):
            self.page.set_viewport_size({'width':width,'height':900})
            self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'))
            folder=Path(__file__).resolve().parents[2]/'data/product_platform/browser'
            folder.mkdir(parents=True,exist_ok=True)
            self.page.screenshot(path=str(folder/f'message-inbox-{width}.png'),full_page=True)
        self.go('/overview/');self.logout();self.login('alice')
        self.assertEqual(self.go('/controllers/message-inbox/').status,403)

    def test_email_connection_screen_uses_no_send_check(self):
        from unittest.mock import patch
        self.login('owner');self.go('/controllers/')
        self.page.get_by_role('link',name='Email connection check',exact=True).click()
        with patch('accounts.mail_check.check',return_value={'status':'SMTP_CONNECTION_FAILED','emails_sent':0}):
            self.page.get_by_role('button',name='Check email connection').click()
            expect(self.page.get_by_role('status')).to_contain_text('SMTP_CONNECTION_FAILED')
        for width in (390,768,1440):
            self.page.set_viewport_size({'width':width,'height':900})
            self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'))

    def test_submission_recovery_record_navigation(self):
        self.login('owner');self.go('/controllers/message-inbox/')
        self.page.get_by_role('link',name='Alice account · Submission recovery records →',exact=True).click()
        expect(self.page.get_by_role('heading',name='Submission recovery records',exact=True)).to_be_visible()
        expect(self.page.get_by_text('No rehearsal submission records for this account.',exact=True)).to_be_visible()
        expect(self.page.get_by_role('heading',name='Native account authorization',exact=True)).to_be_visible()
        expect(self.page.get_by_text('No native authorization events.',exact=True)).to_be_visible()
        expect(self.page.get_by_role('heading',name='Live message delivery',exact=True)).to_be_visible()
        self.page.get_by_text('Equivalent live-message status command',exact=True).click()
        expect(self.page.get_by_text('product_live_signals status',exact=False)).to_be_visible()
        self.page.get_by_text('Equivalent authorization status command',exact=True).click()
        expect(self.page.get_by_text('product_native_authorization status',exact=False)).to_be_visible()
        for width in (390,768,1440):
            self.page.set_viewport_size({'width':width,'height':900})
            self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'))
        self.go('/overview/');self.logout();self.login('alice')
        self.assertEqual(self.go(f'/controllers/accounts/{self.account.pk}/order-intents/').status,403)

    def test_owner_report_collection_navigation(self):
        from operations.models import WorkerHost
        from unittest.mock import patch
        host_id=self.db(lambda: WorkerHost.objects.create(name='report-node',mode='mt5_readonly').pk)
        self.login('owner')
        self.go('/controllers/')
        self.page.get_by_role('link',name='Account report collection',exact=True).click()
        expect(self.page.get_by_role('heading',name='Account report collection',exact=True)).to_be_visible()
        self.page.get_by_label('Worker host').select_option(str(host_id))
        with patch('reporting.fleet_collection.tick',return_value={'status':'NO_REPORTS_DUE','orders_sent':0}):
            self.page.get_by_role('button',name='Collect next account').click()
            expect(self.page.get_by_role('status')).to_contain_text('NO_REPORTS_DUE')
        for width in (390,768,1440):
            self.page.set_viewport_size({'width':width,'height':900})
            self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'))
        self.go('/overview/');self.logout();self.login('alice')
        self.assertEqual(self.go('/controllers/report-collection/').status,403)

    def setUp(self):
        U=get_user_model()
        self.a=U.objects.create_user('alice','alice@example.test','fixture-password')
        self.b=U.objects.create_user('bob','bob@example.test','fixture-password')
        self.owner=U.objects.create_superuser('owner','owner@example.test','fixture-password')
        from trading.models import Broker
        Broker.objects.create(name='Exness')
        self.package=PackageVersion.objects.create(name='Starter',mode='per_account',price='25',currency='USDT')
        self.sub=grant_trial(self.owner,self.a,self.package,1)
        self.account=TradingAccount.objects.create(owner=self.a,label='Alice account',broker='Fixture',masked_login='***01')
        self.other=TradingAccount.objects.create(owner=self.b,label='Bob private',broker='Fixture',masked_login='***02')
        record_deal(self.account,dict(source_id='fixture-deal',occurred_at=timezone.now(),kind='trade',origin='bot',currency='USD',symbol='XAUUSD',side='SELL',entry='out',volume='0.02',profit='10',commission='-1'))
        record_observation(self.account,dict(source_id='fixture-event',occurred_at=timezone.now()-timedelta(minutes=5),status='halted',code='BROKER_UNCONFIRMED',operation='modify',attempt=2,retryable=True))
        request_simulation(self.owner,uuid.uuid4(),'close_all','Synthetic template browser fixture')
        self.p=sync_playwright().start();self.browser=self.p.chromium.launch()
        self.context=self.browser.new_context();self.page=self.context.new_page()
        self.page.set_default_timeout(8000)
        self.errors=[];self.page.on('pageerror',lambda e:self.errors.append(str(e)))

    def tearDown(self):
        folder=Path(__file__).resolve().parents[2]/'data/product_platform/browser'
        folder.mkdir(parents=True,exist_ok=True)
        self.page.screenshot(path=str(folder/(self._testMethodName+'.png')),full_page=True)
        self.context.close();self.browser.close();self.p.stop()
        self.assertEqual(self.errors,[])

    def db(self, fn):
        from concurrent.futures import ThreadPoolExecutor
        from django.db import connections
        def run():
            try:return fn()
            finally:connections.close_all()
        with ThreadPoolExecutor(max_workers=1) as pool:return pool.submit(run).result()

    def go(self,path):return self.page.goto(self.live_server_url+path)
    def login(self,user='alice',password='fixture-password',otp=None):
        email=user if '@' in user else self.db(lambda:get_user_model().objects.get(username=user).email)
        self.go('/login/');self.page.get_by_label('Email',exact=True).fill(email)
        self.page.get_by_label('Password',exact=True).fill(password)
        self.page.get_by_role('button',name='Sign in',exact=True).click()
        if otp:
            self.page.get_by_label('Authenticator code',exact=True).fill(otp)
            self.page.get_by_role('button',name='Verify and sign in',exact=True).click()
        import re
        self.page.wait_for_url(re.compile(r'/(overview|billing/offers)/$'))
        if self.page.url.endswith('/billing/offers/'):
            self.go('/overview/')
        expect(self.page.get_by_role('heading',name='Overview',exact=True)).to_be_visible()
    def logout(self):self.page.get_by_role('button',name='Sign out',exact=True).click()

    def test_secure_demo_enrollment_customer_and_owner_flow(self):
        import tempfile, hashlib, hmac, json
        from unittest.mock import patch
        from django.conf import settings
        from operations.fleet import register_host, enqueue
        from operations.provisioning import import_template, prepare
        from operations.models import BrokerEnrollment, AccountWorker
        key='browser-enrollment-fingerprint-key-12345678'
        with tempfile.TemporaryDirectory() as folder, override_settings(PROVISIONING_ROOT=Path(folder)/'private',ACCOUNT_FINGERPRINT_KEY=key):
            exe=Path(folder)/'terminal64.exe';exe.write_bytes(b'MZ'+b'fixture'*100)
            def setup():
                self.account.identity_fingerprint=hmac.new(key.encode(),json.dumps(['fixture','demo','123']).encode(),hashlib.sha256).hexdigest()
                self.account.server='Demo';self.account.save()
                enqueue(self.account)
                node=register_host('credential-node','mt5_readonly',1,1)
                template=import_template(self.owner,node.pk,'Fixture',exe)
                prepare(self.owner,self.account.pk,template.pk)
            self.db(setup)
            self.login('alice');self.go(f'/accounts/{self.account.pk}/')
            self.page.get_by_role('link',name='Connect account',exact=True).click()
            expect(self.page.locator('[data-password-state]')).to_have_text('Not saved yet')
            self.page.get_by_label('MT5 login',exact=True).fill('123')
            self.page.get_by_label('MT5 password',exact=True).fill('browser-synthetic-password')
            self.page.get_by_role('button',name='Save protected credentials',exact=True).click()
            feedback = self.page.locator('[data-setup-feedback]')
            expect(feedback).to_contain_text('Credentials saved. Verify your MT5 login')
            self.page.reload()
            expect(feedback).to_contain_text('Credentials saved. Verify your MT5 login')
            self.assertNotIn('CREDENTIALS_ENROLLED', self.page.locator('main').inner_text())
            self.assertNotIn('browser-synthetic-password',self.page.content())
            expect(self.page.locator('[data-password-state]')).to_have_text('Saved securely')
            self.page.get_by_text('Replace saved credentials',exact=True).click()
            expect(self.page.get_by_label('Confirm MT5 login',exact=True)).to_be_visible()
            expect(self.page.get_by_label('New MT5 password',exact=True)).to_have_value('')
            self.page.get_by_text('Replace saved credentials',exact=True).click()
            expect(self.page.get_by_role('button',name='Connect and verify demo account')).to_be_visible()
            with patch('operations.enrollment.run_connection',return_value={
                    'status':'DEMO_LOGIN_VERIFIED','snapshot':{'positions':0,'pending':0},'orders_sent':0}) as probe:
                self.page.get_by_role('button',name='Connect and verify demo account').click()
                expect(self.page.get_by_role('heading',name='Demo login verified')).to_be_visible()
                probe.assert_called_once()
            # Start a fresh verification for the owner-facing timeout/retry exercise.
            self.db(lambda:BrokerEnrollment.objects.filter(pk=self.account.pk).update(
                code='CREDENTIALS_ENROLLED',next_attempt_at=None,verified_at=None))
            self.go('/overview/');self.logout();self.login('owner')
            self.go(f'/accounts/{self.account.pk}/connection/')
            navigations=[]
            self.page.on('framenavigated',lambda frame:navigations.append(frame.url))
            from threading import Event
            release=Event()
            def slow_probe(job):
                release.wait(5)
                return {'status':'ENROLLMENT_TIMEOUT','orders_sent':0}
            with patch('operations.enrollment.run_connection',side_effect=slow_probe) as probe:
                self.page.get_by_role('button',name='Connect and verify demo account').click()
                try:
                    expect(self.page.locator('[data-setup-feedback]')).to_contain_text('Verifying the MT5 login')
                    expect(self.page.get_by_role('button',name='Connect and verify demo account')).to_be_disabled()
                finally:
                    release.set()
                expect(self.page.get_by_role('alert')).to_contain_text('terminal took too long')
                self.assertEqual(probe.call_count,1)
            # Reopen the saved terminal-connection failure seen in the owner's screenshot.
            self.db(lambda:BrokerEnrollment.objects.filter(pk=self.account.pk).update(code='MT5_CONNECTION_FAILED'))
            self.page.reload()
            navigations.clear()
            folder=Path(__file__).resolve().parents[2]/'data/product_platform/browser/account-onboarding'
            folder.mkdir(parents=True,exist_ok=True)
            for width in (1920,1440,768,390):
                self.page.set_viewport_size({'width':width,'height':920})
                expect(feedback.get_by_role('alert')).to_contain_text('could not connect to the MT5 terminal')
                expect(self.page.get_by_role('button',name='Retry verification')).to_be_in_viewport()
                expect(self.page.get_by_text('MT5 server',exact=True)).to_be_visible()
                task=self.page.locator('.connection-task').bounding_box()
                identity=self.page.locator('.connection-identity').bounding_box()
                if width>=1440:
                    self.assertLessEqual(self.page.locator('main.connect-desk').bounding_box()['width'],1160)
                    self.assertAlmostEqual(task['y'],identity['y'],delta=1)
                    self.assertAlmostEqual(task['height'],identity['height'],delta=1)
                else:
                    self.assertGreaterEqual(identity['y'],task['y']+task['height'])
                self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'))
                self.page.screenshot(path=str(folder/f'connection-failure-{width}.png'),animations='disabled')
            self.page.set_viewport_size({'width':1440,'height':900})
            self.db(lambda:BrokerEnrollment.objects.filter(pk=self.account.pk).update(next_attempt_at=None))
            with patch('operations.enrollment.run_connection',return_value={'status':'BROKER_LOGIN_REJECTED','orders_sent':0}):
                self.page.get_by_role('button',name='Retry verification').click()
                expect(self.page.get_by_role('alert')).to_contain_text('Check your MT5 login, MT5 password and MT5 server')
                expect(self.page.locator('[data-password-state]')).to_have_text('Saved securely')
                self.page.get_by_label('Confirm MT5 login',exact=True).fill('123')
                self.page.get_by_label('New MT5 password',exact=True).fill('synthetic-replacement')
                self.page.get_by_role('button',name='Save replacement credentials').click()
                expect(feedback).to_contain_text('Credentials saved. Verify your MT5 login')
            with patch('operations.enrollment.run_connection',return_value={'status':'DEMO_LOGIN_VERIFIED','orders_sent':0,'snapshot':{'positions':0,'pending':0}}):
                self.page.get_by_role('button',name='Connect and verify demo account').click()
                expect(feedback).to_contain_text('Demo login verified')
            self.assertTrue(self.db(lambda:AccountWorker.objects.get(pk=self.account.pk).slot.enabled))
            self.page.get_by_role('button',name='Verify again').click()
            expect(self.page.locator('[data-setup-feedback]')).to_contain_text('Already verified successfully')
            expect(self.page.locator('[data-setup-feedback] [role=alert]')).to_have_count(0)
            self.page.get_by_role('link',name='Refresh connection status').click()
            expect(self.page.locator('[data-setup-feedback]')).to_contain_text('status refreshed')
            expect(feedback).to_contain_text('Demo login verified')
            self.assertEqual(navigations,[])
            expect(self.page.get_by_role('heading',name='Demo login verified')).to_be_visible()
            expect(self.page.get_by_label('New MT5 password',exact=True)).to_be_hidden()
            expect(self.page.get_by_role('link',name='Review entry checks')).to_be_visible()
            folder=Path(__file__).resolve().parents[2]/'data/product_platform/browser/account-onboarding'
            folder.mkdir(parents=True,exist_ok=True)
            for width in (1440,768,390):
                self.page.set_viewport_size({'width':width,'height':900})
                self.page.evaluate('window.scrollTo(0,0)')
                self.page.screenshot(path=str(folder/f'verified-{width}.png'),animations='disabled')
                self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth<=innerWidth'))
            self.page.get_by_role('link',name='Add account').click()
            expect(self.page.get_by_label('Account label',exact=True)).to_be_visible()
            self.go('/accounts/'+str(self.account.pk)+'/connection/')
            expect(self.page.get_by_role('heading',name='Existing-trade management prerequisites',exact=True)).to_be_visible()
            self.page.get_by_text('Equivalent management check',exact=True).click()
            expect(self.page.get_by_text('product_dispatch_access',exact=False)).to_be_visible()
            for width in (390,768,1440):
                self.page.set_viewport_size({'width':width,'height':900})
                self.assertFalse(self.page.evaluate('document.documentElement.scrollWidth>window.innerWidth'))
            self.go('/overview/');self.logout();self.login('bob')
            self.assertEqual(self.go(f'/accounts/{self.account.pk}/connection/').status,403)

    def test_owner_terminal_preparation_and_customer_isolation(self):
        import tempfile
        from operations.fleet import register_host, enqueue
        from operations.models import TerminalPreparation, TerminalSlot
        def setup():
            self.account.identity_fingerprint = 'b'*64
            self.account.server = 'Demo'; self.account.save()
            enqueue(self.account)
            return register_host('preparation-node', 'mt5_readonly', 2, 1)
        node = self.db(setup)
        with tempfile.TemporaryDirectory() as folder, override_settings(PROVISIONING_ROOT=Path(folder)/'private'):
            exe = Path(folder)/'terminal64.exe'; exe.write_bytes(b'MZ'+b'fixture'*100)
            self.login('owner'); self.go('/controllers/')
            self.page.get_by_role('link',name='Prepare account terminals').click()
            self.page.get_by_label('Template host', exact=True).select_option(str(node.pk))
            self.page.get_by_label('Broker name', exact=True).fill('Fixture')
            self.page.get_by_label('Trusted terminal executable', exact=True).fill(str(exe))
            self.page.get_by_role('button', name='Save broker template', exact=True).click()
            expect(self.page.get_by_text('TEMPLATE_PINNED:', exact=False)).to_be_visible()
            self.page.get_by_role('button', name='Prepare terminal files', exact=True).click()
            expect(self.page.get_by_text('PREPARED_AWAITING_VERIFIED_LOGIN', exact=True).first).to_be_visible()
            self.page.get_by_role('button', name='Prepare terminal files', exact=True).click()
            self.assertEqual(self.db(lambda:TerminalSlot.objects.filter(host=node).count()), 1)
            row = self.db(lambda:TerminalPreparation.objects.get(pk=self.account.pk))
            self.assertEqual(row.attempts,2)
            for width in (390,768,1440):
                self.page.set_viewport_size({'width':width,'height':900})
                self.assertFalse(self.page.evaluate('document.documentElement.scrollWidth > window.innerWidth'))
                images=Path(__file__).resolve().parents[2]/'data/product_platform/browser'
                images.mkdir(parents=True,exist_ok=True)
                self.page.evaluate('window.scrollTo(0,0)')
                self.page.screenshot(path=str(images/f'terminal_preparation_{width}.png'),full_page=True)
            self.page.get_by_role('button', name='Prepare next queued account', exact=True).click()
            expect(self.page.get_by_text('NO_PENDING_PREPARATION', exact=True)).to_be_visible()
            self.go('/overview/'); self.logout(); self.login('alice')
            self.assertEqual(self.go('/controllers/provisioning/').status,403)
    def browser_datetime(self,value):
        # datetime-local normalizes zero seconds away; use its canonical value
        # so Playwright's fill verification also works exactly on the minute.
        return value.replace(tzinfo=None).isoformat(timespec='seconds' if value.second else 'minutes')
    def form(self,button):return self.page.locator('form').filter(has=self.page.get_by_role('button',name=button,exact=True))
    def saved(self):
        expect(self.page.get_by_role('status').filter(has_text='Saved successfully')).to_be_visible()

    def test_customer_navigation_mobile_tablet_desktop(self):
        self.login()
        for width,height in [(360,800),(390,844),(768,1024),(1024,768),(1440,900),(844,390)]:
            self.page.set_viewport_size(dict(width=width,height=height))
            for path in ['overview','accounts','subscription','notifications','profile','help','more']:
                self.go('/'+path+'/')
                self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth <= innerWidth'),(width,path))
            self.go('/accounts/');self.page.get_by_role('link',name=re.compile('Alice account')).click()
            expect(self.page.get_by_role('heading',name='Alice account',level=2)).to_be_visible()
        self.assertNotIn('Bob private',self.page.content())
        self.page.go_back();self.page.reload()

    def test_trial_customer_corrects_mt5_type_before_connecting(self):
        self.login()
        self.go('/accounts/')
        self.page.get_by_role('link', name='Add account').click()
        modal = self.page.get_by_role('dialog', name='Add an MT5 account')
        server = modal.get_by_label('MT5 server', exact=True)
        alert = modal.locator('#server-type-error')
        for width in (390, 768, 1440):
            self.page.set_viewport_size({'width': width, 'height': 900})
            modal.get_by_text('Demo', exact=True).click()
            server.fill('Exness-MT5Real7')
            expect(alert).to_contain_text('You selected Demo, but Exness-MT5Real7 is a Real server.')
            self.assertFalse(server.evaluate('e => e.validity.valid'))
            modal.get_by_text('Real', exact=True).click()
            expect(alert).to_be_hidden()
            self.assertTrue(server.evaluate('e => e.validity.valid'))
            server.fill('Exness-MT5Trial14')
            expect(alert).to_contain_text('Choose Demo')
            server.fill('Exness-Other')
            expect(alert).to_be_hidden()
        self.assertEqual(self.db(lambda:TradingAccount.objects.filter(owner=self.a).count()),1)

    def test_saved_wrong_type_registration_can_be_corrected_from_card(self):
        def failed_draft():
            return TradingAccount.objects.create(owner=self.a,label='Failed registration',
                broker='Exness', server='Exness-MT5Real7', environment='demo', masked_login='***0001')
        draft = self.db(failed_draft)
        self.login()
        self.go('/accounts/')
        card = self.page.locator('.broker-card').filter(has_text='Failed registration')
        expect(card.locator('[data-account-access]')).to_contain_text('Choose Real')
        expect(card.get_by_role('link', name='Correct account type')).to_be_visible()
        expect(card.get_by_role('button',name='Activate trading')).to_be_disabled()
        self.go(f'/accounts/{draft.pk}/connection/')
        expect(self.page.get_by_role('alert').first).to_contain_text('Choose Real')
        self.page.get_by_role('button',name='Change to Real').click()
        expect(self.page.locator('[data-setup-feedback]')).to_contain_text('Account type corrected')
        latest = self.db(lambda: TradingAccount.objects.get(pk=draft.pk))
        self.assertEqual((latest.environment,latest.partner_status,latest.identity_fingerprint),('live','pending',None))
        self.assertTrue(self.db(lambda:Subscription.objects.filter(pk=self.sub.pk).exists()))

    def test_customer_register_account_and_capacity_failure(self):
        self.db(lambda:Subscription.objects.filter(pk=self.sub.pk).update(slots=2,paid_through=timezone.now()+timedelta(days=7),trial_end=None))
        self.login();self.go('/accounts/')
        for width in (1440,768,390):
            self.page.set_viewport_size({'width':width,'height':900})
            add=self.page.get_by_role('link',name='Add account')
            expect(add).to_be_in_viewport()
            self.assertNotEqual(add.evaluate('e=>getComputedStyle(e).backgroundColor'),'rgb(255, 255, 255)')
            expect(self.page.locator('#add-account')).to_be_hidden()
            folder=Path(__file__).resolve().parents[2]/'data/product_platform/browser/account-onboarding'
            folder.mkdir(parents=True,exist_ok=True)
            self.page.screenshot(path=str(folder/f'directory-{width}.png'),animations='disabled')
            card = self.page.locator('.broker-card').first
            self.assertEqual(card.evaluate('e=>getComputedStyle(e).borderTopWidth'), '1px')
            url = self.page.url
            add.click()
            modal = self.page.get_by_role('dialog',name='Add an MT5 account')
            expect(modal.get_by_label('MT5 login',exact=True)).to_be_visible()
            modal.get_by_text('Real',exact=True).click()
            expect(modal.locator('.real-note')).to_be_visible()
            self.assertEqual(self.page.url, url)
            self.assertTrue(modal.evaluate('e=>e.scrollWidth<=e.clientWidth+1'))
            self.page.screenshot(path=str(folder/f'register-dialog-{width}.png'),animations='disabled')
            self.page.keyboard.press('Escape')
            expect(modal).to_have_count(0)
            expect(add).to_be_focused()
        self.page.get_by_role('link',name='Add account').click()
        from unittest.mock import patch
        def fill_registration(label, login):
            f=self.form('Connect account')
            expect(f.get_by_label('Broker',exact=True)).to_have_value('Exness')
            for name,value in [('Account label',label),('MT5 server','Exness-Demo'),('MT5 login',login),('MT5 password','fixture-password')]:
                f.get_by_label(name,exact=True).fill(value)
            return f
        f=fill_registration('Added account','123456')
        typed_password = ' Fixture+&=Password! '
        f.get_by_label('MT5 password', exact=True).fill(typed_password)
        with patch('operations.account_onboarding.connect_registered',return_value={'status':'BROKER_LOGIN_REJECTED'}) as connect:
            f.get_by_role('button',name='Connect account').click()
            expect(self.page.get_by_role('alert')).to_contain_text('No account was added')
            expect(self.page.get_by_role('alert')).to_contain_text('password field was cleared after the attempt')
            self.assertEqual(connect.call_args.args[-1], typed_password)
            expect(f.get_by_label('MT5 password', exact=True)).to_have_value('')
            expect(self.page.get_by_role('link',name='Open connection details')).to_have_count(0)
            self.assertEqual(self.db(lambda:TradingAccount.objects.filter(owner=self.a).count()),1)
        expect(f.get_by_label('MT5 password',exact=True)).to_be_visible()
        f.get_by_label('MT5 password',exact=True).fill('corrected-fixture-password')
        with patch('operations.account_onboarding.connect_registered',return_value={'status':'DEMO_LOGIN_VERIFIED'}):
            f.get_by_role('button',name='Connect account').click()
            expect(self.page.get_by_role('link',name='View connected account')).to_be_visible()
        self.assertEqual(self.db(lambda:TradingAccount.objects.filter(owner=self.a).count()),2)
        self.go('/accounts/')
        self.page.get_by_role('link',name='Add account').click()
        f=fill_registration('Over capacity','123457')
        f.get_by_role('button',name='Connect account').click()
        expect(self.page.get_by_role('alert')).to_contain_text('account slots')
        self.assertEqual(self.db(lambda:TradingAccount.objects.filter(owner=self.a).count()),2)

    def test_owner_replacement_terminal_verifies_before_rebinding(self):
        from unittest.mock import patch
        from operations.fleet import enqueue, register_host, register_slot, place
        from operations.models import AccountWorker, WorkerHost
        def setup():
            self.account.identity_fingerprint='a'*64; self.account.server='demo'; self.account.save()
            enqueue(self.account)
            host=register_host('replacement-node','mt5_readonly',1,1)
            WorkerHost.objects.filter(pk=host.pk).update(heartbeat_at=timezone.now())
            register_slot(host,'one','C:/old/terminal64.exe','Fixture','demo','a'*64)
            place(host.pk)
        self.db(setup)
        self.login('owner'); self.go(f'/controllers/accounts/{self.account.pk}/')
        self.page.get_by_label('New terminal64.exe path').fill('E:/new/terminal64.exe')
        with patch('operations.fleet_runtime.run_probe', return_value={'status':'IDENTITY_MISMATCH','orders_sent':0}):
            self.page.get_by_role('button',name='Verify replacement terminal').click()
            expect(self.page.get_by_role('alert')).to_contain_text('binding unchanged')
        self.assertEqual(self.db(lambda:AccountWorker.objects.get(pk=self.account.pk).slot.terminal_path),'c:\\old\\terminal64.exe')
        self.page.get_by_label('New terminal64.exe path').fill('E:/new/terminal64.exe')
        with patch('operations.fleet_runtime.run_probe', return_value={'status':'READ_ONLY_READY','snapshot':{'positions':0,'pending':0},'orders_sent':0}):
            self.page.get_by_role('button',name='Verify replacement terminal').click()
            expect(self.page.get_by_role('status')).to_contain_text('TERMINAL_BOUND_IDENTITY_VERIFIED')
        self.assertEqual(self.db(lambda:AccountWorker.objects.get(pk=self.account.pk).slot.terminal_path),'e:\\new\\terminal64.exe')

    def test_owner_account_operations_and_matching_server_commands(self):
        from operations.fleet import enqueue
        from operations.models import AccountWorker, WorkerControlRequest
        def setup():
            self.account.identity_fingerprint='a'*64; self.account.save()
            enqueue(self.account, 'simulation')
        self.db(setup)
        self.login('owner'); self.go('/controllers/')
        self.page.get_by_role('link', name='Status, controls & server commands →').click()
        expect(self.page.get_by_role('heading', name='Alice account', exact=True)).to_be_visible()
        for width, height in [(390,844),(768,1024),(1440,900)]:
            self.page.set_viewport_size(dict(width=width,height=height))
            self.page.locator('summary').filter(has_text='Equivalent server status command').click()
            expect(self.page.locator('code').first).to_contain_text('product_account_control status')
            self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
            folder=Path(__file__).resolve().parents[2]/'data/product_platform/browser'
            folder.mkdir(parents=True,exist_ok=True)
            self.page.evaluate('window.scrollTo(0,0)')
            self.page.screenshot(path=str(folder/f'account_operations_{width}.png'),full_page=True)
            self.page.locator('summary').filter(has_text='Equivalent server status command').click()
        self.page.get_by_role('button',name='Stop observer',exact=True).click()
        expect(self.page.get_by_role('status')).to_contain_text('OBSERVER_STOPPED')
        self.assertFalse(self.db(lambda:AccountWorker.objects.get(pk=self.account.pk).enabled))
        self.page.reload()
        self.assertEqual(self.db(lambda:WorkerControlRequest.objects.count()),1)
        self.page.get_by_role('button',name='Resume observer',exact=True).click()
        expect(self.page.get_by_role('status')).to_contain_text('OBSERVER_WAITING_CAPACITY')
        self.assertTrue(self.db(lambda:AccountWorker.objects.get(pk=self.account.pk).enabled))
        expect(self.page.get_by_role('heading', name='Trading controls',exact=True)).to_be_visible()
        self.go('/controllers/'); self.logout(); self.login('alice')
        response=self.go(f'/controllers/accounts/{self.account.pk}/')
        self.assertEqual(response.status,403)

    def test_owner_fleet_retry_and_recovery_visible_on_phone_and_desktop(self):
        from operations.fleet import enqueue, register_host, register_slot
        from operations.fleet_runtime import tick
        from operations.models import AccountWorker
        def setup():
            self.account.identity_fingerprint='a'*64;self.account.server='demo';self.account.save()
            enqueue(self.account, 'simulation')
            h=register_host('browser-node','simulation',1,1)
            register_slot(h,'one','C:/fixture/browser/terminal64.exe','Fixture','demo')
            tick(h.pk,runner=lambda job:{'status':'WORKER_CRASH','orders_sent':0})
            return h.pk
        host_id=self.db(setup)
        self.login('owner');self.go('/controllers/')
        expect(self.page.get_by_role('heading',name='Windows account workers')).to_be_visible()
        expect(self.page.get_by_text('WORKER_CRASH',exact=True)).to_be_visible()
        import json
        evidence=Path(__file__).resolve().parents[2]/'data/product_platform/browser/operations'
        evidence.mkdir(parents=True,exist_ok=True)
        measures={}
        for width in (390,768,1440,1920):
            self.page.set_viewport_size({'width':width,'height':900})
            self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
            cards=self.page.locator('.ops-top > section').evaluate_all('nodes => nodes.map(n => {const {top,height,bottom}=n.getBoundingClientRect();return {top,height,bottom}})')
            self.assertEqual(len(cards),2)
            if width >= 1100:
                self.assertAlmostEqual(cards[0]['bottom'],cards[1]['bottom'],delta=1)
                self.assertAlmostEqual(cards[0]['height'],cards[1]['height'],delta=1)
            else:
                self.assertGreater(cards[1]['top'],cards[0]['bottom'])
            measures[width]=cards
            self.page.screenshot(path=str(evidence/f'operations-{width}.png'),animations='disabled')
        (evidence/'card-heights.json').write_text(json.dumps(measures,indent=2),encoding='utf-8')
        def recover():
            AccountWorker.objects.update(next_attempt_at=timezone.now())
            tick(host_id,runner=lambda job:{'status':'READ_ONLY_READY','orders_sent':0,'snapshot':{'positions':0,'pending':0}})
        self.db(recover);self.page.reload()
        expect(self.page.get_by_text('READ_ONLY_READY',exact=True)).to_be_visible()
        self.assertNotIn('terminal64.exe',self.page.content())
        self.logout();self.login('alice');self.go('/controllers/')
        expect(self.page.get_by_text('Owner access required')).to_be_visible()

    def test_reports_filters_csv_and_private_targets(self):
        self.login();self.go('/trades/')
        expect(self.page.get_by_text(re.compile(r'USD · Trading net 9\.0+ · Cashflow 0'))).to_be_visible()
        with self.page.expect_download() as d:self.page.get_by_role('link',name='Export CSV').click()
        self.assertIn('Alice account',Path(d.value.path()).read_text())
        self.page.get_by_label('Origin',exact=True).select_option('manual');self.page.get_by_role('button',name='Apply filters').click()
        expect(self.page.get_by_text('No records in this period.')).to_be_visible()
        self.assertEqual(self.go('/accounts/'+str(self.other.pk)+'/').status,404)
        self.assertEqual(self.go('/users/').status,403)

    def test_package_catalogue_and_editors_at_each_width(self):
        self.login('owner')
        folder=Path(__file__).resolve().parents[2]/'data/product_platform/browser/billing'
        folder.mkdir(parents=True,exist_ok=True)
        self.db(lambda:PackageVersion.objects.create(name='Local demo acceptance only',mode='bundle',
            bundle_size=1,price=1,active=False))
        self.db(lambda:PackageVersion.objects.create(name='Portfolio profit sharing',mode='bundle',
            billing_type='profit_share',bundle_size=10,price=18))
        for width in (1472,1440,768,390,320):
            self.page.set_viewport_size({'width':width,'height':900})
            self.go('/packages/')
            expect(self.page.get_by_role('table',name='Subscription plans')).to_be_visible()
            for label in ('Free trial settings','Monthly plans','Profit sharing'):
                expect(self.page.get_by_role('link',name=label)).to_be_in_viewport()
            self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth <= innerWidth'),
                (width,self.page.evaluate("Array.from(document.querySelectorAll('main *')).filter(e=>e.getBoundingClientRect().right > innerWidth+1).slice(0,12).map(e=>[e.tagName,e.className,e.getBoundingClientRect().right])")))
            self.assertAlmostEqual(self.page.locator('.catalogue-filter').bounding_box()['width'],
                                   self.page.locator('.plan-register').bounding_box()['width'],delta=1)
            headers=self.page.locator('.plan-columns th')
            rows=self.page.locator('.plan-record')
            expect(rows).to_have_count(3)
            for row in rows.all():
                buttons=row.locator('[data-plan-action]')
                expect(buttons).to_have_count(2)
                first,second=[button.bounding_box() for button in buttons.all()]
                self.assertAlmostEqual(first['y'],second['y'],delta=1)
                self.assertLessEqual(first['x']+first['width'],second['x'])
                if width>=1440:
                    for head,cell in zip(headers.all(),row.locator(':scope > *').all(),strict=True):
                        self.assertAlmostEqual(head.bounding_box()['x'],cell.bounding_box()['x'],delta=1)
                    self.assertLessEqual(row.bounding_box()['height'],90)
                else:
                    expect(row.get_by_text('Account allowance',exact=True)).to_be_visible()
                    self.assertGreater(first['y'],row.locator('.plan-price').bounding_box()['y'])
            self.page.screenshot(path=str(folder/f'plans-{width}.png'),animations='disabled')
            self.page.get_by_role('link',name='Create monthly plan').click()
            dialog=self.page.get_by_role('dialog',name='Create plan version')
            expect(dialog).to_be_in_viewport()
            self.assertTrue(dialog.evaluate('d=>d.scrollWidth<=d.clientWidth+1'))
            mode=dialog.get_by_label('Billing mode')
            mode.select_option('fixed')
            expect(dialog.get_by_label('Maximum accounts on this plan')).to_have_value('4')
            mode.select_option('per_account')
            expect(dialog.get_by_label('Accounts per bundle')).to_have_value('1')
            self.assertTrue(dialog.get_by_label('Accounts per bundle').evaluate('e=>e.readOnly'))
            mode.select_option('bundle')
            expect(dialog.get_by_label('Accounts per bundle')).to_have_value('4')
            self.page.screenshot(path=str(folder/f'create-plan-{width}.png'),animations='disabled')
            self.page.keyboard.press('Escape')
            expect(self.page.get_by_role('link',name='Create monthly plan')).to_be_focused()

    def test_owner_package_controls_and_profit_signup_form(self):
        self.login('owner')
        self.go('/packages/')
        self.page.get_by_role('link',name='Free trial settings').click()
        expect(self.page.get_by_role('heading',name='Trial availability')).to_be_visible()
        self.go('/packages/')
        self.page.get_by_role('link',name='Profit sharing',exact=True).click()
        expect(self.page.get_by_label('Package type')).to_have_count(0)
        expect(self.page.get_by_label('Daily profit share (%)')).to_be_visible()
        self.go('/packages/')
        row=self.page.get_by_role('row').filter(has_text='Starter')
        dialog=self.page.get_by_role('dialog')
        row.get_by_role('link',name='Delete').click()
        dialog.get_by_role('button',name='Cancel').click()
        row.get_by_role('link',name='Delete').click()
        dialog.get_by_role('button',name='Delete package').click()
        expect(dialog.get_by_role('alert')).to_contain_text('customer')
        self.page.keyboard.press('Escape')
        for verb, status in [('Deactivate','Inactive'),('Activate','Active')]:
            row.get_by_role('link',name=verb,exact=True).click()
            dialog.get_by_role('button',name=verb+' package').click()
            expect(row.locator('.plan-badge')).to_have_text(status)
        self.db(lambda:PackageVersion.objects.create(name='Unused fixture',mode='bundle',price=18))
        self.go('/packages/')
        unused=self.page.get_by_role('row').filter(has_text='Unused fixture')
        unused.get_by_role('link',name='Delete').click()
        dialog.get_by_role('button',name='Delete package').click()
        expect(unused).to_have_count(0)
        expect(self.page.locator('.plan-feedback')).to_contain_text('deleted')

    def test_separate_owner_plan_screens_and_keyboard_switch(self):
        self.login('owner')
        def assert_centered(selector):
            main = self.page.locator('main.billing-workspace').bounding_box()
            box = self.page.locator(selector).bounding_box()
            left = box['x'] - main['x']
            right = main['width'] - box['width'] - left
            self.assertAlmostEqual(left, right, delta=2, msg=(width, page, selector))

        folder=Path(__file__).resolve().parents[2]/'data/product_platform/browser/billing'
        folder.mkdir(parents=True,exist_ok=True)
        for width in (1440,768,390):
            self.page.set_viewport_size({'width':width,'height':900})
            for page,title in [('free-trial','Free trial settings'),('monthly','Monthly plans'),('profit-sharing','Profit sharing')]:
                self.go('/packages/')
                self.page.get_by_role('link',name=title,exact=True).click()
                expect(self.page.get_by_role('heading',name=title,exact=True)).to_be_visible()
                assert_centered('.policy-header')
                assert_centered('.policy-layout')
                self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
                self.page.screenshot(path=str(folder/f'{page}-{width}.png'),animations='disabled',full_page=True)
                if page=='free-trial':
                    switch=self.page.get_by_role('switch',name='Offer a free trial',exact=False)
                    switch.focus()
                    before=switch.is_checked()
                    self.page.keyboard.press('Space')
                    self.assertNotEqual(switch.is_checked(),before)
                    self.page.get_by_role('button',name='Save trial settings').click()
                    expect(self.page.locator('[data-billing-feedback]')).to_have_text('Trial settings saved.')
                    assert_centered('[data-billing-feedback]')
                    self.page.reload()
                    self.assertNotEqual(switch.is_checked(),before)
                    expect(self.page.get_by_label('One-time joining fee')).to_have_count(0)
                elif page=='monthly':
                    expect(self.page.get_by_label('Monthly automatic grace days')).to_be_visible()
                    self.page.get_by_role('link',name='Create monthly plan').click()
                    expect(self.page.get_by_role('dialog')).to_be_visible()
                else:
                    expect(self.page.get_by_label('One-time joining fee')).to_be_visible()
                    expect(self.page.get_by_role('switch')).to_have_count(0)

    def test_owner_navigation_package_creation_and_trial(self):
        self.login('owner')
        for width in [390,768,1440]:
            self.page.set_viewport_size(dict(width=width,height=900))
            for path in ['users','packages','incidents','controllers','help']:
                self.go('/'+path+'/');self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth <= innerWidth'),(width,path))
        self.go('/packages/');self.page.get_by_role('link',name='Create monthly plan').click();f=self.form('Publish plan')
        f.get_by_label('Plan name').fill('Four accounts');f.get_by_label('Monthly price',exact=True).fill('100')
        f.get_by_role('button').click();self.saved()
        self.assertTrue(self.db(lambda:PackageVersion.objects.filter(name='Four accounts').exists()))
        self.page.get_by_label('Find a plan').fill('Four accounts')
        self.page.get_by_role('button',name='Filter',exact=True).click()
        expect(self.page.locator('.plan-record')).to_have_count(1)
        self.page.get_by_role('link',name='Create monthly plan').click()
        f=self.form('Publish plan')
        f.get_by_label('Plan name').fill('Four accounts');f.get_by_label('Monthly price',exact=True).fill('100')
        f.get_by_role('button').click()
        expect(self.page.get_by_role('alert')).to_contain_text('unique name/version')
        expect(f.get_by_label('Plan name')).to_have_value('Four accounts')
        self.page.keyboard.press('Escape')
        expect(self.page.get_by_role('dialog')).to_have_count(0)
        self.go('/users/');f=self.form('Grant trial')
        f.get_by_label('Customer',exact=True).select_option(str(self.b.public_id));f.get_by_label('Package',exact=True).select_option(str(self.package.pk))
        f.get_by_role('button').click();self.saved()
        self.assertTrue(self.db(lambda:Subscription.objects.filter(owner=self.b).exists()))

    def test_extension_request_owner_decision_and_direct_extension(self):
        self.login();self.go('/subscription/');f=self.form('Request extension')
        f.get_by_label('Total extra days requested').fill('2');f.get_by_label('Reason',exact=True).fill('Fixture request')
        f.get_by_role('button').click();self.saved();self.logout();self.login('owner');self.go('/users/')
        f=self.form('Save decision');f.get_by_label('Decision',exact=True).select_option('true');f.get_by_label('Decision reason').fill('Fixture review');f.get_by_role('button').click();self.saved()
        self.assertEqual(self.db(lambda:ExtensionRequest.objects.get().status),'approved')
        self.page.get_by_role('button',name='Grant an extension').click()
        modal=self.page.get_by_role('dialog',name='Grant an extension')
        modal.get_by_label('Extension days').fill('1');modal.get_by_label('Extension reason').fill('Fixture direct grant')
        modal.get_by_role('button',name='Grant extension',exact=True).click()
        expect(modal).to_be_hidden()
        expect(self.page.locator('.customer-directory [data-extension-result]').filter(has_text='Extension saved through')).to_be_visible()

    def test_extension_modal_motion_focus_scope_and_save(self):
        other=self.db(lambda:grant_trial(self.owner,self.b,self.package,1))
        self.login('owner')
        self.go('/users/?page_size=10')
        self.page.evaluate('window.directoryMarker=17')
        row=self.page.get_by_role('row').filter(has_text=self.a.email)
        button=row.get_by_role('button',name='Grant an extension')
        modal=self.page.get_by_role('dialog',name='Grant an extension')
        folder=Path(__file__).resolve().parents[2]/'data/product_platform/browser/customer-extension'
        folder.mkdir(parents=True,exist_ok=True)
        for width,motion in ((1440,'no-preference'),(768,'no-preference'),(390,'reduce')):
            self.page.set_viewport_size({'width':width,'height':850})
            self.page.emulate_media(reduced_motion=motion)
            button.focus()
            self.page.keyboard.press('Enter')
            expect(modal).to_contain_text(self.a.email)
            expect(modal.get_by_label('Extension days')).to_be_focused()
            self.assertEqual(modal.evaluate('e=>getComputedStyle(e).animationName'),
                             'none' if motion=='reduce' else 'extension-in')
            self.assertTrue(modal.evaluate('e=>e.matches(":modal") && e.getBoundingClientRect().right<=innerWidth'))
            self.page.screenshot(path=str(folder/f'modal-{width}.png'),animations='disabled')
            self.page.keyboard.press('Escape')
            expect(modal).to_be_hidden()
            expect(button).to_be_focused()
        button.click()
        modal.get_by_label('Extension days').fill('9')
        modal.get_by_role('button',name='Cancel').click()
        other_row=self.page.get_by_role('row').filter(has_text=self.b.email)
        other_button=other_row.get_by_role('button',name='Grant an extension')
        initial_revision=other_button.get_attribute('data-revision')
        other_button.click()
        expect(modal.get_by_label('Extension days')).to_have_value('')
        expect(modal).to_contain_text(self.b.email)
        self.page.mouse.click(2,2)
        expect(modal).to_be_hidden()
        other_button.click()
        modal.get_by_label('Extension days').fill('2')
        modal.get_by_label('Extension reason').fill('Additional evaluation')
        modal.get_by_role('button',name='Grant extension',exact=True).click()
        expect(other_row.get_by_role('status')).to_contain_text('Extension saved through')
        expect(modal).to_be_hidden()
        self.assertEqual(self.page.evaluate('window.directoryMarker'),17)
        self.assertEqual(self.db(lambda:Subscription.objects.get(pk=other.pk).trial_end),other.trial_end+timedelta(days=2))
        self.assertEqual(self.db(lambda:Subscription.objects.get(pk=self.sub.pk).trial_end),self.sub.trial_end)
        self.assertNotEqual(other_button.get_attribute('data-revision'),initial_revision)
        other_button.evaluate('(button, stale) => button.dataset.revision=stale',initial_revision)
        other_button.click()
        modal.get_by_label('Extension days').fill('2')
        modal.get_by_label('Extension reason').fill('Stale duplicate')
        modal.get_by_role('button',name='Grant extension',exact=True).click()
        expect(modal.get_by_role('alert')).to_contain_text('Refresh before granting')
        expect(modal.get_by_label('Extension reason')).to_have_value('Stale duplicate')
        self.assertEqual(self.db(lambda:Subscription.objects.get(pk=other.pk).trial_end),other.trial_end+timedelta(days=2))

    def test_extension_modal_paid_deadline_and_ceiling(self):
        from billing.models import Invoice
        paid_end=timezone.now()-timedelta(hours=1)
        self.db(lambda:Subscription.objects.filter(pk=self.sub.pk).update(paid_through=paid_end,trial_end=None))
        self.login('owner')
        self.go('/users/')
        row=self.page.get_by_role('row').filter(has_text=self.a.email)
        row.get_by_role('button',name='Grant an extension').click()
        modal=self.page.get_by_role('dialog',name='Grant an extension')
        expect(modal).to_contain_text('total days beyond the paid deadline')
        modal.get_by_label('Extension days').fill('366')
        modal.get_by_label('Extension reason').fill('Review extension ceiling')
        grant=modal.get_by_role('button',name='Grant extension',exact=True)
        grant.click()
        expect(modal.get_by_role('alert')).to_contain_text('ceiling')
        modal.get_by_label('Extension days').fill('4')
        grant.click()
        expect(modal).to_be_hidden()
        expect(row.get_by_role('status')).to_contain_text('Extension saved through')
        self.assertEqual(self.db(lambda:Invoice.objects.get(subscription=self.sub).access_end),paid_end+timedelta(days=4))

    def test_payment_setup_customer_claim_and_owner_receipt(self):
        self.login('owner');self.go('/packages/')
        self.page.get_by_role('link',name='Receiving methods',exact=True).click()
        self.page.get_by_role('link',name='Wallet address').click()
        f=self.form('Save USDT wallet receiving instructions')
        f.get_by_label('Route name').fill('Fixture BEP20');f.get_by_label('Receiving wallet address').fill('0x'+'1'*40)
        f.get_by_label('I verified these receiving details in my Binance account.').check();f.get_by_role('button').click();self.saved()
        self.page.get_by_role('link',name='Add Binance Pay').click()
        f=self.form('Save Binance Pay receiving instructions');f.get_by_label('Route name').fill('Fixture Pay');f.get_by_label('Binance receiving UID / Pay ID').fill('12345678')
        f.get_by_label('Original Binance Pay receive/share link').fill('https://pay.binance.com/fixture-only');f.get_by_label('I verified these receiving details in my Binance account.').check();f.get_by_role('button').click();self.saved()
        self.page.get_by_role('link',name='Invoices & quotes').click()
        self.page.get_by_role('link',name='Create invoice').click()
        f=self.form('Create invoice');f.get_by_label('Invoice customer').select_option(str(self.b.public_id));f.get_by_label('Invoice package').select_option(str(self.package.pk));f.get_by_role('button').click();self.saved()
        self.page.get_by_role('link',name='Publish quote').click()
        f=self.form('Publish USDT quote');f.get_by_label('Quote receiving route').select_option(label='Fixture BEP20 · BNB Smart Chain (BEP20)');f.get_by_label('Quoted USDT amount').fill('25')
        f.get_by_label('Quote expires (UTC)').fill(self.browser_datetime((timezone.now()+timedelta(hours=1)).replace(second=0)));f.get_by_role('button').click();self.saved()
        self.logout();self.login('bob');self.page.set_viewport_size(dict(width=390,height=844));self.go('/subscription/')
        expect(self.page.get_by_role('img',name='Payment QR for Fixture BEP20')).to_be_visible()
        self.page.get_by_label('Transaction reference / Binance payment ID').fill('synthetic-receipt');self.page.get_by_role('button',name='Submit payment reference').click();self.saved()
        self.assertIsNone(self.db(lambda:get_user_model().objects.get(pk=self.b.pk).ever_paid_at))
        self.logout();self.login('owner');self.go('/packages/');self.page.get_by_role('link',name='Receipt reviews').click();self.page.get_by_role('link',name='Review receipt').click();f=self.form('Save receipt decision')
        f.get_by_label('Receipt decision').select_option('true');f.get_by_label('Receipt time (UTC)').fill(self.browser_datetime(timezone.now()))
        f.get_by_label(re.compile('I checked the credited receipt')).check();f.get_by_label('Review reason').fill('Verified synthetic fixture');f.get_by_role('button').click();self.saved()
        self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
        self.logout();self.login('bob');self.go('/subscription/');expect(self.page.get_by_text('Invoice settled. No further payment is required.')).to_be_visible()

    def test_incidents_unknown_heartbeat_and_simulated_history(self):
        self.login('owner');self.go('/incidents/');expect(self.page.locator('section').filter(has=self.page.get_by_role('heading',name='Account status',exact=True)).get_by_text('Current status unknown',exact=True)).to_have_count(2)
        self.page.get_by_text('Alice account · The broker result needs verification',exact=True).click()
        expect(self.page.get_by_text('Update trade protection',exact=True)).to_be_visible()
        self.go('/controllers/');expect(self.page.get_by_role('heading',name='Operation history',exact=True)).to_be_visible()
        expect(self.page.get_by_text(re.compile('Alice account · close_all'))).to_be_visible()

    def test_expired_session_and_owner_mfa(self):
        secret=self.db(lambda:enroll_root(self.owner))
        with override_settings(REQUIRE_ROOT_MFA=True):
            self.login('owner',otp=pyotp.TOTP(secret).now())
            self.go('/packages/');expect(self.page.get_by_role('heading',name='Plans & payments',exact=True)).to_be_visible()
            self.context.clear_cookies();self.go('/packages/');expect(self.page.get_by_role('heading',name='Welcome back.',exact=True)).to_be_visible()

    def test_identity_signup_verify_and_password_recovery(self):
        password='Strong-fixture-password-492!'
        with override_settings(REQUIRE_VERIFIED_EMAIL=True,IDENTITY_EMAIL_ENABLED=True,EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',PUBLIC_WEB_URL=self.live_server_url):
            self.go('/register/');self.page.get_by_label('Email',exact=True).fill('new@example.test');self.page.get_by_label('Password',exact=True).fill(password);self.page.get_by_role('button',name='Create an account',exact=True).click()
            self.assertEqual(len(mail.outbox),1)
            link=re.search(r'http[^\s]+',mail.outbox[-1].body).group();self.page.goto(link);self.page.get_by_label('Password',exact=True).fill(password);self.page.get_by_role('button',name='Verify your email',exact=True).click()
            self.login('new@example.test',password);self.logout();self.go('/forgot-password/');self.page.get_by_label('Email',exact=True).fill('new@example.test');self.page.get_by_role('button',name='Reset your password',exact=True).click()
            link=re.search(r'http[^\s]+',mail.outbox[-1].body).group();self.page.goto(link);self.page.get_by_label('Password',exact=True).fill(password+'new');self.page.get_by_role('button',name='Choose a new password',exact=True).click();self.login('new@example.test',password+'new')

    def test_renewal_grace_invoice_visible(self):
        now=timezone.now();self.db(lambda:Subscription.objects.filter(pk=self.sub.pk).update(paid_through=now-timedelta(minutes=1),trial_end=None,anchor_day=now.day))
        self.db(lambda:renewals(at=now));self.login();self.go('/subscription/')
        expect(self.page.get_by_text('grace',exact=True)).to_be_visible();expect(self.page.get_by_text('Unpaid',exact=True)).to_have_count(1)

    @override_settings(ACCOUNT_FINGERPRINT_KEY='f'*40)
    def test_broker_capture_readonly_reports_responsive_and_private(self):
        from reporting.test_broker_import import fixture_report
        from reporting.broker_import import fingerprint, import_capture
        from reporting.models import BrokerSnapshot
        def seed():
            data=fixture_report()
            self.account.server=data['account']['server']
            self.account.identity_fingerprint=fingerprint('Fixture',self.account.server,data['account']['login'])
            self.account.save()
            import_capture(self.account,data)
            BrokerSnapshot.objects.filter(account=self.account).update(occurred_at=timezone.now()-timedelta(minutes=5))
        self.db(seed)
        self.login()
        folder=Path(__file__).resolve().parents[2]/'data/product_platform/browser/section-repair'
        folder.mkdir(parents=True,exist_ok=True)
        for width in (390,768,1440):
            self.page.set_viewport_size({'width':width,'height':900})
            self.go('/overview/')
            expect(self.page.get_by_role('heading',name='Broker account reports',exact=True)).to_be_visible()
            expect(self.page.get_by_text('Stale capture',exact=True)).to_be_visible()
            expect(self.page.get_by_text('XAUUSD BUY',exact=True)).to_be_visible()
            expect(self.page.get_by_text('USD 1,010.00',exact=True)).to_be_visible()
            self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
            self.assertNotIn('Bob private',self.page.content())
            report=self.page.locator('.broker-report').first
            self.assertEqual(report.evaluate('(e)=>getComputedStyle(e).backgroundColor'),'rgb(255, 255, 255)')
            expect(report.locator('.report-section')).to_have_count(3)
            self.assertNotIn('0E-8',report.inner_text())
            self.assertNotIn('+00:00',report.inner_text())
            self.page.screenshot(path=str(folder/f'overview-{width}.png'),full_page=True,animations='disabled')
            self.go('/accounts/')
            self.page.get_by_role('link',name='Alice account',exact=True).click()
            expect(self.page.get_by_role('heading',name='Account summary',exact=False)).to_be_visible()
            self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
            self.page.screenshot(path=str(folder/f'accounts-{width}.png'),full_page=True,animations='disabled')
            if width==1440:
                self.page.locator('.broker-report').first.screenshot(path=str(folder/'broker-report-desktop.png'),animations='disabled')
        self.page.get_by_role('link',name='View stored deal report →').click()
        expect(self.page.get_by_role('heading',name='My trade history',exact=True)).to_be_visible()
        expect(self.page.get_by_text('unknown',exact=True).first).to_be_visible()
        self.go('/accounts/'+str(self.account.pk)+'/')
        expect(self.page.get_by_role('heading',name='Open positions at capture',exact=True)).to_be_visible()

    @override_settings(ACCOUNT_FINGERPRINT_KEY='f'*40)
    def test_verified_allocation_visible_in_report_and_filtered_csv(self):
        from reporting.test_broker_import import fixture_report
        from reporting.broker_import import fingerprint, import_capture
        from reporting.models import Deal, DealAttribution
        def seed():
            data=fixture_report()
            self.account.server=data['account']['server']
            self.account.identity_fingerprint=fingerprint('Fixture',self.account.server,data['account']['login'])
            self.account.save();import_capture(self.account,data)
            DealAttribution.objects.create(deal=Deal.objects.get(account=self.account,source_id='mt5:100'),
                signal_key='fixture-signal',allocation=2,position_id=99,ledger_digest='a'*64)
        self.db(seed)
        self.login();self.go('/trades/?origin=bot')
        expect(self.page.get_by_text('fixture-signal',exact=False)).to_be_visible()
        expect(self.page.locator('tbody')).to_contain_text('TP2')
        expect(self.page.locator('tbody')).to_contain_text('bot')
        response=self.page.request.get(self.live_server_url+'/api/v1/reports/export/?origin=bot')
        self.assertEqual(response.status,200)
        self.assertIn('fixture-signal',response.text())
        self.assertIn('allocation',response.text())
        self.page.get_by_label('Origin',exact=True).select_option('unknown')
        self.page.get_by_role('button',name='Apply filters').click()
        self.assertNotIn('fixture-signal',self.page.content())

    def test_saved_controller_evidence_owner_navigation_and_stale_status(self):
        from tempfile import TemporaryDirectory
        from reporting.test_controller_import import fixture
        from reporting.controller_import import import_workspace
        from reporting.models import CollectionProgress
        self.db(lambda:CollectionProgress.objects.create(account=TradingAccount.objects.create(
            owner=self.owner,label='Owner automatic reports',broker='Fixture',masked_login='***03'),
            status='WAITING_FOR_MT5',controller_status='IMPORTED',failure_count=1))
        with TemporaryDirectory() as directory:
            root=Path(directory)
            fixture(root,timezone.now()-timedelta(days=1))
            self.db(lambda:import_workspace(self.owner,root))
        self.login('owner')
        for width,height in [(390,844),(768,1024),(1440,900)]:
            self.page.set_viewport_size(dict(width=width,height=height))
            self.go('/controllers/')
            section=self.page.get_by_role('region',name='Saved controller evidence')
            expect(section.get_by_role('heading',name='Saved controller evidence')).to_be_visible()
            expect(section).to_contain_text('Current controller state is unknown')
            expect(section).to_contain_text('Trade-update instruction expired')
            expect(section).to_contain_text('Historical evidence only')
            expect(section.get_by_role('heading',name='Automatic report collection')).to_be_visible()
            expect(section).to_contain_text('Waiting for the MT5 connection')
            diagnostic=section.locator('details.incident').filter(has=self.page.locator('summary',has_text='Diagnostic event'))
            diagnostic.locator('summary').first.click()
            diagnostic.get_by_text('Technical details',exact=True).click()
            expect(section.get_by_text('trading_app/p2/demo/controller.py:123',exact=True)).to_be_visible()
            self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth <= innerWidth'),width)
            self.go('/incidents/')
            expect(self.page.get_by_role('heading',name='Saved controller evidence')).to_be_visible()
        self.assertNotIn('NEVER_COPY',self.page.content())
        self.logout();self.login('alice');self.go('/notifications/')
        self.assertNotIn('Saved controller evidence',self.page.content())
        self.assertNotIn('P2_MANAGEMENT_EXPIRED',self.page.content())

    def test_recovery_inline_feedback_navigation_and_responsive_layout(self):
        from operations.models import AccountConfiguration
        from unittest.mock import patch
        from types import SimpleNamespace
        import time
        self.db(lambda:AccountConfiguration.objects.create(account=self.account,actor=self.owner,manifest={'settings':{}},
            digest='b'*64,enrollment_version=uuid.uuid4(),state='APPROVED'))
        self.login('owner');self.go(f'/controllers/accounts/{self.account.pk}/runtime/')
        self.page.get_by_role('link',name='Check recovery',exact=True).click()
        expect(self.page.get_by_role('heading',name='Check recovery',exact=True)).to_be_visible()
        self.page.evaluate('window.recoveryMarker = 123')
        button=self.page.get_by_role('button',name='Check recovery — no orders',exact=True)
        def failure(*args,**kwargs):
            time.sleep(.8)
            return SimpleNamespace(code='PRODUCT_GRANT_UNAVAILABLE',recovery_result={})
        with patch('operations.account_configuration.reconcile',side_effect=failure) as check:
            button.click();expect(self.page.get_by_role('button',name='Checking account…',exact=True)).to_be_disabled()
            expect(self.page.locator('[data-recovery-result]')).to_contain_text('The trading service could not be reached.')
            self.assertEqual(check.call_count,1)
        self.assertEqual(self.page.evaluate('window.recoveryMarker'),123)
        for width in (390,768,1440):
            self.page.set_viewport_size({'width':width,'height':900})
            self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth<=innerWidth'))
            expect(self.page.get_by_role('link',name='Back to trading controls',exact=True)).to_be_visible()
        with patch('operations.account_configuration.reconcile',return_value=SimpleNamespace(code='ACCOUNT_RECONCILED_START_SEPARATELY',recovery_result={})):
            button.click();expect(self.page.locator('[data-recovery-result]')).to_contain_text('Recovery check passed.')
        self.assertEqual(self.page.evaluate('window.recoveryMarker'),123)
        self.page.get_by_role('link',name='Back to trading controls',exact=True).click()
        expect(self.page.get_by_role('heading',name='Account trading worker',exact=True)).to_be_visible()
        self.page.get_by_role('link',name='Check recovery',exact=True).click()
        self.page.context.clear_cookies()
        self.page.get_by_role('button',name='Check recovery — no orders',exact=True).click()
        expect(self.page.locator('[data-recovery-result]')).to_contain_text('Your session may have expired.')

    def test_account_card_readable_recovery_status_desktop_tablet_mobile(self):
        import json
        self.login('alice')
        state={'state':'Needs attention','activated':True,'last_error':'PRODUCT_GRANT_UNAVAILABLE',
               'worker_reason':'ACCOUNT_PORTABLE_START_NOT_CONFIRMED',
               'message':'MT5 startup has not been confirmed. The connection needs recovery.'}
        self.page.route('**/accounts/activity/?*',lambda route:route.fulfill(content_type='application/json',body=json.dumps({str(self.account.pk):state})))
        self.go('/accounts/')
        badge=self.page.locator('[data-account-heartbeat]')
        expect(badge).to_contain_text('MT5 startup has not been confirmed.')
        expect(badge).not_to_contain_text('PRODUCT_GRANT_UNAVAILABLE')
        expect(badge).not_to_contain_text('ACCOUNT_PORTABLE')
        folder=Path(__file__).resolve().parents[2]/'data/product_platform/browser/recovery-status'
        folder.mkdir(parents=True,exist_ok=True)
        for width in (1440,768,390):
            self.page.set_viewport_size({'width':width,'height':900})
            self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'))
            self.page.screenshot(path=str(folder/f'account-status-{width}.png'),animations='disabled',full_page=True)

    def test_customer_resumes_from_card_without_configuration_or_reload(self):
        import json
        from unittest.mock import patch
        self.login('alice')
        state={'state':'Needs attention','activated':True,'message':'The connection needs recovery.'}
        self.page.route('**/accounts/activity/?*',lambda route:route.fulfill(content_type='application/json',body=json.dumps({str(self.account.pk):state})))
        self.go('/accounts/')
        self.page.evaluate('window.resumeMarker=42')
        with patch('operations.automation.resume_automation',return_value='Resume requested. Checking existing trades.') as resume:
            self.page.get_by_role('button',name='Resume trading',exact=True).click()
            expect(self.page.locator('.automation-feedback')).to_contain_text('Resume requested')
            self.assertEqual(resume.call_count,1)
            self.assertEqual(resume.call_args.args[1],self.account.pk)
        self.assertEqual(self.page.evaluate('window.resumeMarker'),42)
        self.assertNotIn('Equivalent server commands',self.page.content())
        response=self.context.request.get(f'{self.live_server_url}/controllers/accounts/{self.account.pk}/configuration/')
        self.assertEqual(response.status,403)
        state.update(state='Recovering connection',message='Checking existing trades.')
        self.page.evaluate('refreshAutomationCards()')
        expect(self.page.locator('.automation-feedback')).to_have_text('Checking existing trades.')
        expect(self.page.get_by_role('button',name='Recovering…',exact=True)).to_be_disabled()
        state.update(state='Needs attention',message='Recovery failed. Review the account connection.')
        self.page.evaluate('refreshAutomationCards()')
        expect(self.page.locator('.automation-feedback')).to_have_text('Recovery failed. Review the account connection.')
        expect(self.page.get_by_role('button',name='Resume trading',exact=True)).to_be_enabled()
        state.update(state='Listening for signals',message='')
        self.page.evaluate('refreshAutomationCards()')
        expect(self.page.locator('.automation-feedback')).to_contain_text('Recovery complete.')
        expect(self.page.locator('[data-account-resume] button')).to_be_disabled()

    def test_failed_recovery_card_explains_action_for_owner_and_customer(self):
        import json
        from operations.account_messages import health_message
        state={'state':'Needs attention','activated':True,
               'message':health_message('Needs attention','ACCOUNT_AUTOMATIC_RECOVERY_BLOCKED',None,False)}
        self.page.route('**/accounts/activity/?*',lambda route:route.fulfill(
            content_type='application/json',body=json.dumps({str(self.account.pk):state})))
        folder=Path(__file__).resolve().parents[2]/'data/product_platform/browser/recovery-explanation'
        folder.mkdir(parents=True,exist_ok=True)
        for role in ('alice','owner'):
            self.page.set_viewport_size({'width':1440,'height':1000})
            self.login(role)
            url='/accounts/' if role=='alice' else f'/users/{self.a.public_id}/accounts/'
            for environment in ('demo','live'):
                self.db(lambda:TradingAccount.objects.filter(pk=self.account.pk).update(environment=environment))
                self.go(url)
                badge=self.page.locator('[data-account-heartbeat]')
                alert=self.page.locator('[data-account-health]')
                expect(alert).to_have_attribute('data-tone','danger')
                expect(alert.locator('[data-health-title]')).to_have_text('Trading needs attention')
                expect(badge).to_contain_text('Trading is stopped because automatic recovery failed.')
                expect(badge).to_contain_text('Choose Resume trading')
                expect(badge).to_contain_text('only after the checks pass')
                expect(self.page.get_by_role('button',name='Resume trading',exact=True)).to_be_visible()
                self.assertNotIn('ACCOUNT_AUTOMATIC_RECOVERY_BLOCKED',self.page.content())
                if role=='alice':self.assertNotIn('Equivalent server commands',self.page.content())
                for width in (1440,768,390):
                    self.page.set_viewport_size({'width':width,'height':1000})
                    self.assertLessEqual(self.page.evaluate('document.documentElement.scrollWidth'),width+1)
                    alert.evaluate("el => el.scrollIntoView({block:'center',behavior:'instant'})")
                    self.page.screenshot(path=str(folder/f'{role}-{environment}-{width}.png'),animations='disabled')
                self.page.set_viewport_size({'width':1440,'height':1000})
            self.logout()

    def test_owner_service_reload_confirmation_and_feedback_without_navigation(self):
        from operations.models import WorkerHost
        from unittest.mock import patch
        from django.core.exceptions import ValidationError
        self.db(lambda:WorkerHost.objects.create(name='local-pc',display_name='This computer',mode='simulation'))
        self.login('owner');self.go('/controllers/hosts/')
        self.page.evaluate('window.reloadMarker=42')
        self.page.get_by_role('button',name='Reload trading services · This computer',exact=True).click()
        dialog=self.page.locator('#host-reload-dialog')
        expect(dialog).to_be_visible()
        expect(dialog).to_contain_text('all active accounts on this machine')
        with patch('operations.host_reload.reload_services') as reload:
            dialog.get_by_role('button',name='Confirm service reload',exact=True).click()
            reload.assert_not_called()
        dialog.get_by_role('checkbox').check()
        with patch('operations.host_reload.reload_services',side_effect=ValidationError('Fixture reload could not be confirmed.')):
            dialog.get_by_role('button',name='Confirm service reload',exact=True).click()
            expect(dialog.locator('[data-reload-feedback]')).to_contain_text('could not be confirmed')
        folder=Path(__file__).resolve().parents[2]/'data/product_platform/browser/host-reload'
        folder.mkdir(parents=True,exist_ok=True)
        for width in (1440,768,390):
            self.page.set_viewport_size({'width':width,'height':1000})
            self.assertLessEqual(self.page.evaluate('document.documentElement.scrollWidth'),width+1)
            expect(dialog.get_by_role('button',name='Confirm service reload',exact=True)).to_be_visible()
            self.page.screenshot(path=str(folder/f'confirmation-{width}.png'),animations='disabled')
        with patch('operations.host_reload.reload_services',return_value='Service restart requested. Check Accounts.') as reload:
            dialog.get_by_role('button',name='Confirm service reload',exact=True).click()
            expect(dialog).not_to_be_visible()
            expect(self.page.locator('[data-host-reload-result]')).to_contain_text('Service restart requested')
            self.assertEqual(reload.call_count,1)
            self.assertTrue(reload.call_args.kwargs['confirmed'])
        self.assertEqual(self.page.evaluate('window.reloadMarker'),42)
        self.page.set_viewport_size({'width':1440,'height':1000})
        self.logout();self.login('alice')
        self.assertEqual(self.go('/controllers/hosts/').status,403)
