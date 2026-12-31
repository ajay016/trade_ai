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
from tests.trial_fixtures import legacy_trial as grant_trial
from billing.maintenance import renewals
from trading.models import TradingAccount
from reporting.services import record_deal, record_observation
from operations.services import request_simulation
from accounts.mfa import enroll_root


@override_settings(DEBUG=True, REQUIRE_ROOT_MFA=False, REQUIRE_VERIFIED_EMAIL=False,
                   PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class TemplateBrowserTests(StaticLiveServerTestCase):
    @override_settings(BILLING_EMAIL_ENABLED=True)
    def test_customer_email_composer(self):
        self.db(lambda: get_user_model().objects.filter(pk=self.a.pk).update(email_verified_at=timezone.now()))
        self.login('owner')
        self.page.locator('#panel-navigation summary').filter(has_text='Customer management').click()
        self.page.locator('#panel-navigation').get_by_role('link', name='Customer emails').click()
        area = self.page.locator('main.notice-page')
        def check_width():
            for width in (1440, 390, 320):
                self.page.set_viewport_size({'width':width,'height':850})
                self.assertTrue(area.evaluate('e=>e.scrollWidth<=e.clientWidth+1'),width)
        editor = area.get_by_role('textbox', name='Message', exact=True)
        expect(area.locator('.ql-toolbar')).to_be_visible()
        expect(editor).to_be_visible()
        check_width()
        self.page.set_viewport_size({'width':1440,'height':900})
        area.get_by_label('Subject').fill('Service update')
        area.get_by_role('button',name='Preview email').click()
        expect(editor).to_have_attribute("aria-invalid", "true")
        # Pasting a Windows draft must preserve the author's explicit empty lines.
        editor.evaluate("""(el, value) => {
            const clipboardData = new DataTransfer();
            clipboardData.setData('text/plain', value);
            el.dispatchEvent(new ClipboardEvent('paste', {bubbles:true, cancelable:true, clipboardData}));
        }""", "Hi,\r\n\r\n• Trial dates\r\n\r\n\r\nThanks!")
        expect(area.locator('#notice-body')).to_have_value("Hi,\n\n• Trial dates\n\n\nThanks!")
        editor.press('Control+a')
        editor.press('Backspace')
        editor.press('Control+b')
        self.page.keyboard.insert_text('Service reminder')
        editor.press('Control+b')
        editor.press('Enter')
        editor.press('Enter')
        self.page.keyboard.insert_text('A change to your service.')
        editor.press('Enter')
        self.page.keyboard.insert_text('Thank you.')
        expect(editor.locator('strong')).to_have_text('Service reminder')
        expect(editor.locator('p')).to_have_count(4)
        self.page.screenshot(path=str(Path(__file__).resolve().parents[2] / 'data/product_platform/browser/customer-emails.png'),
                             full_page=True, animations="disabled")
        area.get_by_role('button',name='Preview email').click()
        expect(area.locator('.letter')).to_contain_text('Thank you.')
        logo = area.locator('.letter').get_by_role('img', name='TradeHum')
        expect(logo).to_be_visible()
        self.assertEqual(logo.evaluate('async img=>{await img.decode();return img.naturalWidth}'), 510)
        expect(area.locator('.letter div p')).to_have_count(4)
        expect(area.locator('.letter div strong')).to_have_text('Service reminder')
        expect(area.locator('.letter div p br')).to_have_count(1)
        area.get_by_role('button',name='Edit message').click()
        expect(area.get_by_label('Subject')).to_have_value('Service update')
        expect(editor.locator('strong')).to_have_text('Service reminder')
        expect(editor.locator('p')).to_have_count(4)
        area.get_by_role('button',name='Preview email').click()
        check_width()
        area.get_by_role('button',name='Send to 1 customer',exact=True).click()
        expect(area.get_by_role('heading',name='Email delivery')).to_be_visible()
        expect(area.locator('.notice-item')).to_contain_text('Queued')
        area.locator('details summary').click()
        expect(area.locator('details img[alt="TradeHum"]')).to_be_visible()
        expect(area.locator('details strong')).to_have_text('Service reminder')
        expect(area.locator('details p')).to_have_count(4)
        check_width()
        self.page.set_viewport_size({'width':1440,'height':850})

    @override_settings(TELEGRAM_CHANNEL_BOT_TOKEN='channel-fixture')
    def test_telegram_welcome_review(self):
        from unittest.mock import patch
        self.login('owner')
        self.page.locator('#panel-navigation summary').filter(has_text='Connections & delivery').click()
        self.page.locator('#panel-navigation').get_by_role('link', name='Telegram channel').click()
        area = self.page.locator('main.channel-page')
        expect(area.get_by_text('Welcome to TradeHum', exact=True)).to_be_visible()
        with patch('operations.telegram_channel._send', return_value={'status':'published','message_id':42}) as send:
            for width in (1440, 390, 320):
                self.page.set_viewport_size({'width':width,'height':850})
                self.assertTrue(area.evaluate('e=>e.scrollWidth<=e.clientWidth+1'), width)
                area.get_by_role('button', name='Repost welcome message').click()
                dialog = self.page.get_by_role('dialog')
                expect(dialog).to_contain_text('@TradeHumOfficial')
                dialog.get_by_role('button', name='Cancel').click()
                expect(dialog).to_have_count(0)
            send.assert_not_called()
            area.get_by_role('button', name='Repost welcome message').click()
            self.page.get_by_role('button', name='Publish now').click()
            expect(area.get_by_role('status')).to_contain_text('Welcome message published')
            expect(area.get_by_role('link', name='Published · View post')).to_have_attribute(
                'href', 'https://t.me/TradeHumOfficial/42')
            send.assert_called_once()
        self.page.set_viewport_size({'width':1440,'height':850})

    @override_settings(TELEGRAM_CHANNEL_BOT_TOKEN='')
    def test_telegram_welcome_draft_on_mobile(self):
        self.login('owner')
        self.page.set_viewport_size({'width':360,'height':820})
        self.go('/controllers/telegram-channel/')
        area = self.page.locator('main.channel-page')
        expect(area.get_by_role('link', name='Open draft in Telegram')).to_have_attribute(
            'href', re.compile(r'^https://t\.me/TradeHumOfficial\?text=Welcome'))
        expect(area.locator('form')).to_have_count(0)
        area.locator('summary').click()
        expect(area.locator('code')).to_have_text('WEB_TELEGRAM_CHANNEL_BOT_TOKEN')
        self.assertTrue(area.evaluate('e=>e.scrollWidth<=e.clientWidth+1'))

    @override_settings(GUIDE_LINUX_IP='192.0.2.4', GUIDE_LINUX_HOST='ubuntu-example',
                       GUIDE_LINUX_HOST_KEY='SHA256:' + 'A'*43, GUIDE_WINDOWS_IP='192.0.2.5',
                       GUIDE_WINDOWS_HOST='win-example', GUIDE_WINDOWS_THUMBPRINT='a'*40)
    def test_server_access_copy_navigation_and_mobile_layout(self):
        self.login('owner')
        self.page.locator('#panel-navigation summary').filter(has_text='Windows hosting').click()
        self.page.locator('#panel-navigation').get_by_role('link', name='Server access').click()
        area = self.page.locator('main.hosting-guide')
        expect(area.get_by_role('heading', name='Server access')).to_be_visible()
        self.context.grant_permissions(['clipboard-read', 'clipboard-write'])
        first = area.locator('#linux').get_by_role('button', name='Copy command').first
        first.click()
        expect(area.locator('#linux [role=status]').first).to_have_text('Copied')
        copied = self.page.evaluate('navigator.clipboard.readText()')
        self.assertEqual(copied, area.locator('#linux pre').first.inner_text())
        area.locator('.guide-intro a[href="#windows"]').click()
        expect(area.locator('#windows h2')).to_be_in_viewport()
        expect(area.locator('.guide-index [aria-current=step]')).to_have_attribute('href', '#windows')
        self.context.clear_permissions()
        self.page.evaluate("Object.defineProperty(navigator, 'clipboard', {value:undefined})")
        area.locator('#windows button').click()
        expect(area.locator('#windows [role=status]')).to_contain_text('Ctrl+C')
        self.assertEqual(self.page.evaluate('window.getSelection().toString()'), 'mstsc /v:192.0.2.5 /prompt')
        for width in (1440, 1024, 390, 320):
            self.page.set_viewport_size({'width':width,'height':870})
            self.assertTrue(area.evaluate("e=>e.scrollWidth<=e.clientWidth+1"), width)
        area.locator('.guide-intro a[href="#checks"]').click()
        expect(area.locator('#checks h2')).to_be_in_viewport()
        expect(self.page.locator('#panel-navigation')).to_be_hidden()
        expect(area.locator('#checks button')).to_be_visible()

    @override_settings(LOCAL_COMPOSE_CONTAINER=True, NOWPAYMENTS_ENABLED=True, NOWPAYMENTS_ENVIRONMENT='sandbox',
                       REMOTE_WORKER_ORIGIN='https://gateway.example.test:18445')
    def test_connection_guide_owner_lookup_and_mobile_navigation(self):
        from operations.fleet import register_host
        from worker_gateway.models import HostConnection, Worker
        from operations.models import BrokerTerminalTemplate
        def seed():
            host = register_host('pc2', 'mt5_readonly', 1, 1)
            host.heartbeat_at = timezone.now()
            host.save(update_fields=['heartbeat_at'])
            HostConnection.objects.create(host=host, worker=Worker.objects.create(label=host.name))
            BrokerTerminalTemplate.objects.create(host=host, actor=self.owner, broker='*', size=10, sha256='a'*64)
        self.db(seed)
        self.login('owner')
        self.go('/controllers/hosting/')
        self.page.locator('main').get_by_role('link', name='Connection guide').click()
        area = self.page.locator('main.hosting-guide')
        expect(area.locator('section')).to_have_count(10)
        self.page.set_viewport_size({'width':1600,'height':900})
        self.assertGreater(area.bounding_box()['width'], 1200)
        active = area.locator('.guide-index strong.is-active')
        expect(active).to_have_text('Customer setup')
        self.assertNotEqual(active.evaluate('e=>getComputedStyle(e).backgroundColor'),'rgba(0, 0, 0, 0)')
        self.assertTrue(area.evaluate("e=>[...e.querySelectorAll('a[href^=\"#\"]')].every(a=>document.getElementById(a.hash.slice(1)))"))
        area.locator('a[href="#server-check"]').first.click()
        expect(area.locator('#server-check h2')).to_be_in_viewport()
        expect(active).to_have_text('Windows server')
        expect(area.locator('.guide-index [aria-current="step"]')).to_have_attribute('href','#server-check')
        area.get_by_label('Machine ID').fill('PC2')
        area.get_by_role('button', name='Check saved status').click()
        expect(area.locator('.guide-result')).to_contain_text('Online')
        expect(area.locator('.guide-result')).to_contain_text('0/1 in use')
        folder=Path(__file__).resolve().parents[2]/'data/product_platform/browser'
        folder.mkdir(parents=True,exist_ok=True)
        self.page.set_viewport_size({'width':1440,'height':900})
        self.page.evaluate("window.scrollTo({top:0,behavior:'instant'})")
        expect(active).to_have_text('Customer setup')
        self.page.screenshot(path=str(folder/'guide-desktop.png'),animations='disabled')
        area.locator('details').last.locator('summary').click()
        for width in (1440, 1024, 390, 320):
            self.page.set_viewport_size({'width':width,'height':870})
            self.assertTrue(area.evaluate("e=>e.scrollWidth<=e.clientWidth+1"), width)
            if width==390:
                area.locator('.guide-result').evaluate("e=>e.scrollIntoView({block:'center',behavior:'instant'})")
                self.page.screenshot(path=str(folder/'guide-mobile.png'),animations='disabled')
        area.locator('.guide-result a[href="#verify"]').click()
        expect(area.locator('#verify h2')).to_be_in_viewport()
        expect(active).to_have_text('Final checks')

    def test_verified_account_with_restriction_rechecks_without_activation(self):
        from operations.fleet import register_host
        from operations.models import BrokerEnrollment, AccountRuntimeControl
        def seed():
            host = register_host('login-check', 'mt5_readonly', 1, 1)
            BrokerEnrollment.objects.create(account=self.account, host=host, protected_secret=b'fixture',
                verified_at=timezone.now(), code='DEMO_LOGIN_VERIFIED', capabilities={
                    'trade_allowed':False, 'trade_expert':True, 'broker_trading_allowed':False})
        self.db(seed)
        self.login()
        self.go('/accounts/')
        card = self.page.locator('.broker-card').filter(has_text='Alice account')
        expect(card.locator('[data-login-status]')).to_contain_text('Demo login verified')
        expect(card.locator('[data-account-health]')).to_be_hidden()
        expect(card.locator('[data-account-automation] button')).to_be_hidden()
        expect(card.locator('[data-account-automation] button')).to_be_disabled()
        card.get_by_role('link',name='Review MT5 permissions').click()
        expect(self.page.locator('#mt5-permissions')).to_contain_text('Account trading · Disabled')
        expect(self.page.locator('#mt5-permissions')).to_contain_text('Expert Advisors · Allowed')
        expect(self.page.get_by_role('button',name='Check permissions again')).to_be_visible()
        self.page.evaluate('window.samePage=true')
        self.db(lambda: BrokerEnrollment.objects.filter(pk=self.account.pk).update(verified_at=timezone.now(),
            capabilities={'trade_allowed':True, 'trade_expert':True, 'broker_trading_allowed':True}))
        self.page.evaluate('refreshAutomationCards()')
        expect(self.page.get_by_role('button',name='Activate trading')).to_be_enabled()
        expect(self.page.locator('[data-account-access]')).to_be_hidden()
        expect(self.page.locator('main')).not_to_contain_text('Account trading · Disabled')
        expect(self.page.locator('#mt5-permissions')).to_contain_text('Account trading · Allowed')
        self.assertTrue(self.page.evaluate('window.samePage'))
        self.assertFalse(self.db(lambda:AccountRuntimeControl.objects.filter(pk=self.account.pk).exists()))

    def test_stale_activate_click_defers_to_the_next_permission_result(self):
        from unittest.mock import patch
        from django.core.exceptions import ValidationError
        from operations.fleet import register_host
        from operations.models import BrokerEnrollment
        def seed():
            host = register_host('delayed-check', 'mt5_readonly', 1, 1)
            BrokerEnrollment.objects.create(account=self.account, host=host, protected_secret=b'fixture',
                verified_at=timezone.now(), code='DEMO_LOGIN_VERIFIED', capabilities={
                    'trade_allowed':True, 'trade_expert':True, 'broker_trading_allowed':True})
        def pending(*args):
            BrokerEnrollment.objects.filter(pk=self.account.pk).update(verified_at=timezone.now(),
                capabilities={'trade_allowed':False, 'trade_expert':True, 'broker_trading_allowed':False})
            raise ValidationError('MT5 login verification is queued. Trading remains off.', code='verification_pending')
        self.db(seed)
        self.login()
        self.go('/accounts/')
        card = self.page.locator('.broker-card').filter(has_text='Alice account')
        with patch('operations.automation.set_automation',side_effect=pending):
            card.get_by_role('button',name='Activate trading').click()
            expect(card.locator('[data-account-access]')).to_contain_text('Account trading is disabled')
            expect(card.locator('[data-account-automation]')).to_be_hidden()
            expect(card.locator('[data-account-health]')).to_be_hidden()
            expect(card.locator('.automation-feedback')).to_be_empty()
            expect(card.locator('.automation-feedback.error')).to_have_count(0)

    def test_live_connection_check_preserves_unsaved_login(self):
        from operations.fleet import register_host
        from operations.models import BrokerEnrollment, PendingAccountSetup
        def seed():
            host = register_host('test-machine', 'mt5_readonly', 1, 1)
            BrokerEnrollment.objects.create(account=self.account, host=host, protected_secret=b'fixture')
            PendingAccountSetup.objects.create(account=self.account, state='waiting', protected_details=b'fixture',
                expires_at=timezone.now()+timedelta(days=1), retry_at=timezone.now())
        self.db(seed)
        self.login()
        self.go(f'/accounts/{self.account.pk}/connection/')
        self.page.get_by_text('Update MT5 credentials', exact=True).click()
        login = self.page.locator('.credential-editor [name=login]')
        expect(login).to_have_attribute('type', 'text')
        password = self.page.locator('.credential-editor [name=password]')
        expect(password).to_have_attribute('type', 'password')
        password.fill('synthetic*')
        self.page.get_by_role('button', name='Show MT5 password').click()
        expect(password).to_have_attribute('type', 'text')
        self.page.get_by_role('button', name='Hide MT5 password').blur()
        self.db(lambda: PendingAccountSetup.objects.filter(pk=self.account.pk).update(state='verifying'))
        self.page.evaluate('refreshAutomationCards()')
        expect(password).to_have_value('synthetic*')
        self.page.get_by_role('button', name='Hide MT5 password').click()
        expect(password).to_have_attribute('type', 'password')
        password.fill('')
        login.fill('123456')
        login.blur()
        self.page.evaluate('refreshAutomationCards()')
        expect(login).to_have_value('123456')
        login.fill('')
        login.blur()
        expect(self.page.locator('[data-account-fields]')).to_contain_text('MT5 connection verification in progress', timeout=8000)

    def test_returning_to_account_recovers_from_temporary_status_failure(self):
        self.login()
        reads=[]
        def activity(route):
            reads.append(1)
            if len(reads)==1:
                return route.fulfill(status=503)
            return route.continue_()
        self.page.route('**/accounts/activity/?*', activity)
        self.go('/accounts/')
        title=self.page.locator('[data-health-title]')
        expect(title).to_have_text('Status could not be checked')
        expect(title).to_have_text('Automation is off', timeout=8000)
        with self.page.expect_response('**/accounts/activity/?*', timeout=3000):
            self.page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        self.assertGreaterEqual(len(reads), 3)

    def test_setup_to_listening_without_reloading_accounts(self):
        from unittest.mock import patch
        from operations.fleet import register_host
        from operations.models import AccountLease, BrokerEnrollment, PendingAccountSetup

        def seed():
            host = register_host('test-machine', 'mt5_readonly', 1, 1)
            account = TradingAccount.objects.create(owner=self.owner, label='New real', environment='live',
                broker='Exness', server='Exness-MT5Real24', masked_login='***1234')
            BrokerEnrollment.objects.create(account=account, host=host, protected_secret=b'fixture',
                code='LIVE_LOGIN_CHECKING', token=uuid.uuid4(), lease_until=timezone.now()+timedelta(minutes=2))
            PendingAccountSetup.objects.create(account=account, state='verifying', protected_details=b'',
                expires_at=timezone.now()+timedelta(days=1), retry_at=timezone.now())
            return account.pk

        pk = self.db(seed)
        self.login('owner')
        self.go('/accounts/')
        self.page.evaluate('window.accountMarker=42')
        card = self.page.locator('.broker-card').filter(has_text='New real')
        expect(card.locator('[data-login-status]')).to_have_text('Verifying MT5 login')
        expect(card.locator('.account-automation')).to_be_hidden()
        # Let the notification job lag behind the actual broker result.
        self.db(lambda: BrokerEnrollment.objects.filter(pk=pk).update(token=None, lease_until=None,
            verified_at=timezone.now(), code='LIVE_LOGIN_VERIFIED'))
        expect(card.locator('[data-login-status]')).to_have_text('Real MT5 login verified', timeout=8000)
        expect(card.locator('[data-health-title]')).to_have_text('Automation is off')
        with patch('operations.automation.set_automation', side_effect=self.record_fixture_automation):
            card.get_by_role('button', name='Activate trading', exact=True).click()
            expect(card.locator('[data-health-title]')).to_have_text('Starting trading')
        expect(card).not_to_contain_text(re.compile(r'worker|heartbeat|windows|gateway|host\b', re.I))
        self.db(lambda: AccountLease.objects.create(account_id=pk, worker=uuid.uuid4(), epoch=1,
            expires_at=timezone.now()+timedelta(minutes=2)))

        def evidence(path):
            stamp = timezone.now().isoformat()
            if path.name == 'outbox.status.json':
                return dict(heartbeat_at=stamp, state='COLLECTING', routes={'test':1})
            if path.name == 'runtime.json':
                return dict(account_id=str(pk), epoch=1, heartbeat_at=stamp, state='RUNNING')
            return {}
        with patch('operations.account_activity.read_private', side_effect=evidence), \
                patch('operations.publisher_setup.reviewed_routes', return_value=({}, {pk:{1}}, set(), [])):
            expect(card.locator('[data-health-title]')).to_have_text('Listening for signals', timeout=8000)
            expect(card.locator('.automation-feedback')).to_be_empty()
            self.assertEqual(self.page.evaluate('window.accountMarker'), 42)

    def test_customer_connection_and_details_follow_login_without_reload(self):
        from operations.fleet import register_host
        from operations.models import BrokerEnrollment, PendingAccountSetup
        def seed():
            host = register_host('test-machine', 'mt5_readonly', 1, 1)
            BrokerEnrollment.objects.create(account=self.account, host=host, protected_secret=b'fixture')
            PendingAccountSetup.objects.create(account=self.account, state='verifying', protected_details=b'',
                expires_at=timezone.now()+timedelta(days=1), retry_at=timezone.now())
        self.db(seed)
        self.login()
        self.page.set_viewport_size({'width':390,'height':850})
        for suffix in ('', 'connection/'):
            self.db(lambda: BrokerEnrollment.objects.filter(pk=self.account.pk).update(
                code='DEMO_LOGIN_CHECKING', token=uuid.uuid4(), lease_until=timezone.now()+timedelta(minutes=1)))
            self.go(f'/accounts/{self.account.pk}/{suffix}')
            self.page.evaluate('window.accountMarker=42')
            expect(self.page.locator('.account-automation')).to_be_hidden()
            self.db(lambda: BrokerEnrollment.objects.filter(pk=self.account.pk).update(token=None,
                lease_until=None, verified_at=timezone.now(), code='DEMO_LOGIN_VERIFIED'))
            selector = '.verified-heading' if suffix else '[data-login-status]'
            expect(self.page.locator(selector)).to_have_text('Demo login verified', timeout=8000)
            expect(self.page.locator('.account-automation')).to_be_visible()
            expect(self.page.locator('main')).not_to_contain_text(re.compile(
                r'\b(workers?|hosts?|windows|machines?|gateway|heartbeat|terminals?|leases?)\b|Verifying MT5 login', re.I))
            if suffix:
                from operations.models import AccountLease
                from unittest.mock import patch
                checks=self.page.locator('.prerequisite-pair')
                expect(checks).to_contain_text('Waiting for confirmation that trade management is active')
                self.db(lambda: AccountLease.objects.create(account=self.account,worker=uuid.uuid4(),epoch=1,
                    expires_at=timezone.now()+timedelta(minutes=1)))
                with patch('operations.automation.set_automation',side_effect=self.record_fixture_automation):
                    self.page.get_by_role('button',name='Activate trading',exact=True).click()
                    expect(checks).not_to_contain_text('Waiting for confirmation that trade management is active')
            self.assertEqual(self.page.evaluate('window.accountMarker'), 42)

    def seed_trial_review(self, count):
        from billing.trials import request_trial
        from operations.test_group_placement import add_host
        def seed():
            for i in range(count):
                add_host(self.owner, f'worker-{i:02}', 7, display_name=f'Office {i:02}')
            customer = get_user_model().objects.create_user('trialist', 'trialist@example.test',
                                                           email_verified_at=timezone.now())
            return request_trial(customer, self.package.pk, requested_slots=1)
        trial = self.db(seed)
        self.login('owner')
        self.go('/users/free-trials/')
        return trial

    @override_settings(CAPACITY_HOSTLESS_FIXTURE=False)
    def test_trial_server_picker_fits_dialog(self):
        from operations.models import WindowsSeat
        trial = self.seed_trial_review(1)
        modal = self.page.locator('#trial-review')
        for width, height in [(1440,900), (390,844), (320,568)]:
            self.page.set_viewport_size({'width':width,'height':height})
            self.page.locator('button[data-review]').click()
            expect(modal.locator('[data-host-code]')).to_have_text('worker-00')
            expect(modal.locator('[data-free]')).to_have_text('7 slots free')
            expect(modal.locator('[data-plan-summary]')).to_contain_text('1 slot requested')
            expect(modal.locator('[data-host-search]')).to_have_count(0)
            modal.locator('.select2-selection').click()
            option = modal.locator('.select2-results__option').filter(has_text='worker-00')
            expect(option).to_be_visible()
            self.assertTrue(modal.evaluate("""el => {
                const bounds = el.getBoundingClientRect();
                const option = el.querySelector('.select2-results__option:last-child').getBoundingClientRect();
                const actions = el.querySelector('.actions').getBoundingClientRect();
                return el.scrollWidth <= el.clientWidth + 1 && option.bottom <= bounds.bottom &&
                    option.top >= bounds.top && option.bottom <= actions.top + 1 &&
                    actions.bottom <= bounds.bottom + 1;
            }"""), width)
            option.click()
            expect(modal.locator('[data-assignment]')).to_have_text('Selected Windows server')
            expect(modal.get_by_role('button',name='Approve on selected server')).to_be_enabled()
            modal.get_by_role('button',name='Close',exact=True).click()
        self.db(trial.refresh_from_db)
        self.assertEqual(trial.state, 'pending')
        self.assertFalse(self.db(lambda: WindowsSeat.objects.filter(owner_id=trial.owner_id).exists()))

    @override_settings(CAPACITY_HOSTLESS_FIXTURE=False)
    def test_trial_review_no_capacity_keeps_request_pending(self):
        trial = self.seed_trial_review(0)
        self.page.locator('button[data-review]').click()
        modal = self.page.locator('#trial-review')
        expect(modal.locator('[data-result]')).to_contain_text('still pending')
        expect(modal.locator('button[value=approve]')).to_be_disabled()
        expect(modal.locator('button[value=decline]')).to_be_enabled()
        self.db(trial.refresh_from_db)
        self.assertEqual(trial.state, 'pending')

    @override_settings(CAPACITY_HOSTLESS_FIXTURE=False)
    def test_trial_server_picker_searches_all_pages_and_submits_selection(self):
        trial = self.seed_trial_review(28)
        self.page.set_viewport_size({'width':1280,'height':720})
        modal = self.page.locator('#trial-review')
        self.page.locator('button[data-review]').click()
        modal.locator('.select2-selection').click()
        expect(modal.locator('.select2-results__option').filter(has_text='worker-00')).to_be_visible()
        self.assertTrue(modal.evaluate('el => el.scrollHeight <= el.clientHeight + 1'))
        modal.locator('.select2-search__field').fill('Office 27')
        modal.locator('.select2-results__option').filter(has_text='worker-27').click()
        expect(modal.locator('[data-host-code]')).to_have_text('worker-27')
        modal.get_by_role('button',name='Approve on selected server').click()
        expect(modal.locator('[data-result]')).to_contain_text('1 slot reserved on worker-27')
        self.db(trial.refresh_from_db)
        self.assertEqual(self.db(lambda:trial.host.name), 'worker-27')
        self.go('/users/free-trials/?status=active')
        expect(self.page.locator('#trial-results')).to_contain_text('worker-27')

    @override_settings(CAPACITY_HOSTLESS_FIXTURE=False)
    def test_owner_reviews_distribution_desktop_and_mobile(self):
        from billing.models import BillingPolicy
        from billing.trials import request_trial
        from billing.services import issue_invoice, settle_verified_invoice
        from operations.models import WindowsSeat
        from operations.test_group_placement import add_host
        def seed():
            for i in range(4):
                add_host(self.owner, f'group-{i}', 1)
            buyer = get_user_model().objects.create_user('buyer', 'buyer@example.test')
            sub = Subscription.objects.create(owner=buyer, package=self.package, slots=2)
            invoice = issue_invoice(sub.pk)
            settle_verified_invoice(invoice.pk, 'fixture-group', invoice.amount, invoice.currency, timezone.now())
            BillingPolicy.objects.update_or_create(pk=1,defaults={'trial_account_limit':2})
            trial = get_user_model().objects.create_user('trialist', 'trialist@example.test')
            request_trial(trial, self.package.pk)
        self.db(seed)
        self.login('owner')
        self.go('/controllers/hosting/')
        self.page.get_by_role('link', name='Review allocation').click()
        action = self.page.get_by_role('button', name='Allocate across multiple servers')
        for width in (1440,390):
            self.page.set_viewport_size({'width':width, 'height':850})
            expect(action).to_be_visible()
            expect(self.page.locator('main tbody')).to_contain_text('group-0')
            expect(self.page.locator('main tbody')).to_contain_text('group-1')
            self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'))
        action.click()
        expect(self.page.locator('#waiting-customers')).to_contain_text('No waiting customers')
        self.go('/users/free-trials/')
        self.page.locator('button[data-review]').click()
        modal = self.page.locator('#trial-review')
        expect(modal.locator('[data-layout]')).to_contain_text('group-2')
        expect(modal.locator('[data-layout]')).to_contain_text('group-3')
        modal.get_by_role('button',name='Approve across multiple servers').click()
        expect(modal.locator('[data-result]')).to_contain_text('Trial approved')
        self.assertEqual(self.db(lambda: WindowsSeat.objects.count()), 4)

    def test_partner_admission_and_retry_are_distinct_from_login_proof(self):
        from operations.fleet import register_host
        from operations.models import BrokerEnrollment, PendingAccountSetup
        from trading.models import PartnerAdmission
        def seed():
            h=register_host('remote','mt5_readonly',1,1)
            TradingAccount.objects.filter(pk=self.account.pk).update(environment='live',broker='Exness',
                server='Exness-MT5Real38',partner_status='pending',pending_fingerprint='a'*64)
            PartnerAdmission.objects.create(account=self.account,client_uid=uuid.uuid4(),checked_at=timezone.now())
            PendingAccountSetup.objects.create(account=self.account,state='waiting',protected_details=b'fixture',
                expires_at=timezone.now()+timedelta(days=1),retry_at=timezone.now())
            BrokerEnrollment.objects.create(account=self.account,host=h,protected_secret=b'fixture',
                failures=2,next_attempt_at=timezone.now()+timedelta(minutes=1),code='DIRECTORY_WIZARD_TIMEOUT')
        self.db(seed)
        self.login()
        self.go('/accounts/')
        expect(self.page.locator('[data-affiliation-verified]')).to_have_text('Exness partner affiliation confirmed')
        self.go(f'/accounts/{self.account.pk}/connection/')
        fields=self.page.locator('[data-account-fields]')
        expect(fields.locator('.setup-milestones')).to_contain_text('Exness partner affiliation confirmed')
        expect(fields).to_contain_text('MT5 login verification pending')
        expect(fields).not_to_contain_text('Last verification failed')
        self.db(lambda: PendingAccountSetup.objects.filter(pk=self.account.pk).update(state='verifying'))
        self.page.evaluate('refreshAutomationCards()')
        expect(fields.locator('.setup-milestones')).to_have_count(0, timeout=8000)
        expect(fields).to_contain_text('Exness partner affiliation confirmed')
        expect(fields).to_contain_text('MT5 connection retry scheduled')
        expect(fields).not_to_contain_text(re.compile('Pending partner verification|Last verification failed|DIRECTORY_|search window'))
        self.assertFalse(self.page.locator('#trading-controls').is_visible())
        self.db(lambda:BrokerEnrollment.objects.filter(pk=self.account.pk).update(code='INITIAL_CONNECTION_REFRESH'))
        self.page.evaluate('refreshAutomationCards()')
        expect(fields).to_contain_text('Preparing a fresh MT5 connection')
        expect(fields).not_to_contain_text('Verification failed')
        self.db(lambda:BrokerEnrollment.objects.filter(pk=self.account.pk).update(code='REMOTE_VERIFICATION_PENDING'))
        self.page.evaluate('refreshAutomationCards()')
        expect(fields).to_contain_text('MT5 connection verification in progress')
        expect(fields).not_to_contain_text('Last verification failed')
        self.db(lambda:BrokerEnrollment.objects.filter(pk=self.account.pk).update(
            code='LIVE_LOGIN_CHECKING',lease_until=timezone.now()+timedelta(minutes=1)))
        self.page.evaluate('refreshAutomationCards()')
        expect(fields).to_contain_text('MT5 connection verification in progress')
        expect(fields).not_to_contain_text('retry scheduled')
        self.db(lambda:PartnerAdmission.objects.filter(account=self.account).delete())
        self.page.evaluate('refreshAutomationCards()')
        expect(fields).not_to_contain_text('Exness partner affiliation confirmed')

    @override_settings(REMOTE_WORKER_ORIGIN='https://worker.test',WORKER_RELEASE_CA='')
    def test_update_command_and_new_agent_are_confirmed_in_place(self):
        from tempfile import TemporaryDirectory
        from django.urls import reverse
        from operations.fleet import register_host
        from operations.models import ServerHealthCheck, BrokerTerminalTemplate, WorkerReleaseReport
        from worker_gateway.models import HostConnection, Worker
        def seed():
            host=register_host('update-worker','mt5_readonly',1,1)
            host.draining=True
            host.save(update_fields=['draining'])
            HostConnection.objects.create(host=host,worker=Worker.objects.create(label=host.name))
            BrokerTerminalTemplate.objects.create(host=host,actor=self.owner,broker='*',size=10,sha256='a'*64)
            return host.pk
        pk=self.db(seed)
        digest='b'*64
        with TemporaryDirectory() as folder, override_settings(WORKER_RELEASE_DIR=folder):
            (Path(folder)/'current.sha256').write_text(digest)
            (Path(folder)/(digest+'.zip')).write_bytes(b'fixture')
            self.login('owner')
            self.go(reverse('hosting-server',args=[pk]))
            self.page.set_viewport_size({'width':390,'height':840})
            self.page.evaluate('window.sameDocument = true')
            self.page.get_by_role('button',name='Get update command').click()
            area=self.page.locator('#worker-software')
            expect(area.get_by_role('button',name='Copy command')).to_be_visible()
            line=area.get_by_label('Windows installation command').input_value()
            self.assertIn('-Update', line)
            self.assertEqual(len(line.splitlines()),1)
            self.assertTrue(area.evaluate('el=>el.scrollWidth <= el.clientWidth+1'))
            self.db(lambda:WorkerReleaseReport.objects.create(host_id=pk,active=digest,target=digest,
                outcome='running',reported_at=timezone.now()))
            result=self.page.locator('[data-worker-check]')
            expect(result).to_have_attribute('data-state','pending',timeout=12500)
            self.db(lambda:ServerHealthCheck.objects.filter(pk=pk).update(reported_at=timezone.now(),
                facts=dict(template_sha256='a'*64,python='3.13.17',agent='1.2',open_accounts=[])))
            expect(result).to_have_attribute('data-state','success')
            expect(result).to_contain_text('1.2')
            expect(area).to_contain_text('Up to date')
            expect(area.get_by_label('Windows installation command')).to_have_count(0)
            expect(area.get_by_role('button',name='Get update command')).to_have_count(0)
            expect(area.get_by_role('status')).to_contain_text('Update confirmed')
            self.assertTrue(self.page.evaluate('window.sameDocument'))

    def test_worker_check_reports_in_place_and_handles_expiry(self):
        from django.urls import reverse
        from operations.fleet import register_host
        from operations.models import ServerHealthCheck,BrokerTerminalTemplate
        from worker_gateway.models import HostConnection,Worker
        def seed():
            host=register_host('check-worker','mt5_readonly',1,1)
            HostConnection.objects.create(host=host,worker=Worker.objects.create(label=host.name))
            BrokerTerminalTemplate.objects.create(host=host,actor=self.owner,broker='*',size=10,sha256='a'*64)
            return host.pk
        pk=self.db(seed)
        self.login('owner')
        self.go(reverse('hosting-server',args=[pk]))
        self.page.evaluate('window.sameDocument = true')
        button=self.page.locator('[data-check-worker] button')
        result=self.page.locator('[data-worker-check]')
        button.click()
        expect(result).to_have_attribute('data-state','pending')
        expect(button).to_be_disabled()
        self.db(lambda:ServerHealthCheck.objects.filter(pk=pk).update(reported_at=timezone.now(),
            facts=dict(template_sha256='a'*64,python='3.13.17',agent='1.1',open_accounts=[])))
        expect(result).to_have_attribute('data-state','success')
        expect(result).to_contain_text('Matches approved template')
        expect(result).to_contain_text('3.13.17')
        for width in (1440,390):
            self.page.set_viewport_size({'width':width,'height':800})
            self.assertTrue(result.evaluate('el => el.scrollWidth <= el.clientWidth+1'))
        button.click()
        expect(result).to_have_attribute('data-state','pending')
        expect(result).not_to_contain_text('Worker responded')
        self.db(lambda:ServerHealthCheck.objects.filter(pk=pk).update(requested_at=timezone.now()-timedelta(minutes=3)))
        expect(result).to_have_attribute('data-state','expired')
        expect(button).to_be_enabled()
        self.assertTrue(self.page.evaluate('window.sameDocument'))

    def test_process_status_refreshes_without_a_click_or_navigation(self):
        from django.urls import reverse
        from operations.models import ServerHealthCheck
        from .test_process_monitor import monitored_server, respond

        host = self.db(lambda: monitored_server('process-monitor', self.account))
        self.login('owner')
        self.go(reverse('hosting-server', args=[host.pk]) + '?q=Alice')
        self.page.evaluate('window.sameDocument = true')
        cell = self.page.locator('[data-process-cell]')
        expect(cell).to_have_text('Checking…')
        search = self.page.locator('input[name="q"]')
        search.fill('unfinished search')
        self.db(lambda: respond(host, [str(self.account.pk)]))
        expect(cell).to_contain_text('Open at ', timeout=10000)
        expect(self.page.locator('[data-worker-check]')).to_contain_text('Worker responded')
        old = timezone.now() - timedelta(minutes=5)
        self.db(lambda: ServerHealthCheck.objects.filter(host=host).update(requested_at=old, reported_at=old))
        expect(cell).to_have_text('Checking…', timeout=18000)
        self.db(lambda: respond(host, []))
        expect(cell).to_contain_text('Closed at ', timeout=10000)
        expect(search).to_have_value('unfinished search')
        self.assertTrue(self.page.evaluate('window.sameDocument'))

        # A manual recheck still updates the table as soon as the reply arrives.
        self.page.locator('[data-check-worker] button').click()
        expect(self.page.locator('[data-worker-check]')).to_have_attribute('data-state', 'pending')
        self.db(lambda: respond(host, [str(self.account.pk)]))
        expect(cell).to_contain_text('Open at ', timeout=10000)
        self.assertTrue(self.page.evaluate('window.sameDocument'))

        self.go(reverse('host-terminals') + '?machine=process-monitor')
        expect(cell).to_contain_text('Open at ')
        self.page.route('**/controllers/**', lambda route: route.abort())
        self.page.evaluate("window.dispatchEvent(new Event('online'))")
        expect(cell).to_have_text('Unknown')
        expect(self.page.locator('[data-process-monitor]')).to_contain_text('Retrying automatically')
        self.page.unroute('**/controllers/**')
        self.page.evaluate("window.dispatchEvent(new Event('online'))")
        expect(cell).to_contain_text('Open at ')

    def test_owner_retry_can_be_paused_edited_resumed_and_removed(self):
        from operations.fleet import register_host, enqueue
        from operations.models import BrokerEnrollment, BrokerTerminalTemplate
        from operations.provisioning import prepare
        from worker_gateway.models import HostConnection, Worker
        def seed():
            host = register_host('test-remote', 'mt5_readonly', 1, 1)
            host.heartbeat_at = timezone.now()
            host.save(update_fields=['heartbeat_at'])
            HostConnection.objects.create(host=host, worker=Worker.objects.create(label=host.name))
            template = BrokerTerminalTemplate.objects.create(host=host, actor=self.owner, broker='exness',
                                                              size=10, sha256='a'*64)
            account = TradingAccount.objects.create(owner=self.owner, label='Second demo', environment='demo',
                broker='Exness', server='Exness-MT5Trial17', masked_login='***1234', pending_fingerprint='b'*64)
            enqueue(account)
            prepare(self.owner, account.pk, template.pk)
            BrokerEnrollment.objects.create(account=account, host=host, protected_secret=b'fixture', failures=2,
                next_attempt_at=timezone.now()+timedelta(minutes=2), code='PORTABLE_START_EXITED')
            return account.pk
        pk = self.db(seed)
        self.login('owner')
        self.go(f'/accounts/{pk}/connection/')
        expect(self.page.get_by_text('MT5 closed during startup, before', exact=False)).to_be_visible()
        self.page.get_by_role('button', name='Stop automatic checks').click()
        self.page.get_by_role('button', name='Resume verification').wait_for()
        self.page.locator('.credential-replacement summary').click()
        self.page.locator('#mt5-credentials input[name="login"]').fill('1234')
        expect(self.page.get_by_role('button',name='Save replacement credentials')).to_be_visible()
        self.page.get_by_role('button', name='Resume verification').click()
        expect(self.page.get_by_role('button', name='Stop automatic checks')).to_be_visible()
        self.page.locator('[data-account-fields]').get_by_role('link',name='Delete account').click()
        self.page.get_by_label('Type Second demo to confirm').fill('Second demo')
        expect(self.page.locator('[data-name-match]')).to_contain_text('Name matches')
        expect(self.page.get_by_role('button', name='Permanently delete account')).to_be_enabled()

    @override_settings(WORKER_GATEWAY_ENABLED=True, NATIVE_GRANTS_ENABLED=True, LIVE_SIGNALS_ENABLED=True)
    def test_remote_lookup_failure_and_success_refresh_without_activation(self):
        from operations.fleet import register_host
        from operations.models import (AccountRuntimeControl, BrokerAutomationPreset, BrokerEnrollment,
                                       BrokerTerminalTemplate, TerminalPreparation, TerminalSlot)
        from worker_gateway.models import HostConnection, Worker
        def seed():
            host=register_host('pc2','mt5_readonly',1,1)
            host.heartbeat_at=timezone.now()
            host.save(update_fields=['heartbeat_at'])
            HostConnection.objects.create(host=host,worker=Worker.objects.create(label=host.name))
            account=TradingAccount.objects.create(owner=self.owner,label='Remote real',environment='live',
                broker='Exness',server='Exness-MT5Real24',masked_login='***1234')
            template=BrokerTerminalTemplate.objects.create(host=host,broker='exness',actor=self.owner,
                                                           size=100,sha256='a'*64)
            slot=TerminalSlot.objects.create(host=host,name='remote',terminal_path='C:/fixture/terminal64.exe',
                                             broker=account.broker,server=account.server)
            TerminalPreparation.objects.create(account=account,template=template,slot=slot,
                actor=self.owner,code='PREPARED_AWAITING_VERIFIED_LOGIN')
            BrokerEnrollment.objects.create(account=account,host=host,protected_secret=b'fixture',
                failures=3,next_attempt_at=timezone.now()+timedelta(minutes=3),code='PORTABLE_DIRECTORY_UNAVAILABLE')
            return account.pk, template.pk, account.server.lower()
        pk,template_id,server=self.db(seed)
        self.login('owner')
        self.go('/accounts/')
        card=self.page.locator('.broker-card').filter(has_text='Remote real')
        button=card.get_by_role('button',name='Activate trading')
        for width in (1440,390):
            self.page.set_viewport_size({'width':width,'height':850})
            expect(card.locator('[data-access-title]')).to_have_text('Broker server lookup failed')
            expect(card.locator('[data-access-message]')).to_contain_text('Next automatic attempt')
            expect(card.locator('[data-login-status]')).to_have_text('MT5 connection retry scheduled')
            expect(card.locator('[data-account-health]')).to_be_hidden()
            expect(button).to_be_disabled()
            self.assertTrue(card.evaluate('el=>el.scrollWidth<=el.clientWidth+1'))
        # A verified login clears the lookup error, independently of activation prerequisites.
        with self.settings(NATIVE_GRANTS_ENABLED=False):
            self.db(lambda:BrokerEnrollment.objects.filter(pk=pk).update(code='LIVE_LOGIN_VERIFIED',
                    verified_at=timezone.now(),failures=0,next_attempt_at=None))
            self.page.evaluate('refreshAutomationCards()')
            expect(card.locator('[data-login-status]')).to_have_text('Real MT5 login verified')
            expect(card.locator('[data-access-title]')).to_have_text('Trading activation is disabled')
            expect(button).to_be_disabled()
        self.page.evaluate('refreshAutomationCards()')
        expect(card.locator('[data-access-title]')).to_have_text('Trading setup is incomplete')
        expect(button).to_be_disabled()
        self.db(lambda:BrokerAutomationPreset.objects.create(template_id=template_id,actor=self.owner,
                                                              server=server,policy={}))
        self.page.evaluate('refreshAutomationCards()')
        expect(card.locator('[data-login-status]')).to_have_text('Real MT5 login verified')
        expect(card.locator('[data-account-access]')).to_be_hidden()
        expect(card.get_by_text('Automation is off',exact=True)).to_be_visible()
        expect(button).to_be_enabled()
        self.assertFalse(self.db(lambda:AccountRuntimeControl.objects.filter(account_id=pk,desired='running').exists()))

    def test_smaller_package_account_preferences_across_pages(self):
        from billing.models import PackageChange
        def seed():
            target = PackageVersion.objects.create(name='Two retained',mode='fixed',bundle_size=2,price=50)
            self.sub.slots = 4
            self.sub.save(update_fields=['slots'])
            change = PackageChange.objects.create(subscription=self.sub,target=target,slots=2,
                requested_at=timezone.now(), state='waiting')
            accounts = TradingAccount.objects.bulk_create([TradingAccount(owner=self.a,label=f'Choice-{i:02}',
                broker='Exness',environment='live',masked_login='***') for i in range(14)])
            return change.pk, [str(a.pk) for a in accounts]
        pk, ids = self.db(seed)
        self.login('alice')
        url = self.live_server_url+f'/billing/subscriptions/{self.sub.pk}/change/'
        for width,page,target in [(1280,1,ids[0]), (390,2,ids[12])]:
            self.page.set_viewport_size({'width':width,'height':850})
            self.page.goto(url+f'?account_page={page}')
            options = self.page.locator('#retain-accounts input[type=checkbox]')
            self.assertLessEqual(options.count(),10)
            self.page.locator(f'input[value="{target}"]').check()
            self.page.get_by_role('button',name='Save account selection').click()
            expect(self.page.locator(f'input[value="{target}"]')).to_be_checked()
        self.assertEqual(set(self.db(lambda: PackageChange.objects.get(pk=pk).retained_accounts)),{ids[0],ids[12]})

    def test_setup_request_directory_paginates_and_filters_on_desktop_and_mobile(self):
        from operations.models import PendingAccountSetup
        def seed():
            accounts = TradingAccount.objects.bulk_create([TradingAccount(owner=self.a, label=f'Queued-{n:02d}',
                broker='Exness', masked_login='***') for n in range(14)])
            now = timezone.now()
            PendingAccountSetup.objects.bulk_create([PendingAccountSetup(account=a, protected_details=b'',
                expires_at=now+timedelta(days=1), retry_at=now) for a in accounts])
        self.db(seed)
        self.login('owner')
        for width in (1280, 390):
            self.page.set_viewport_size({'width':width, 'height':800})
            self.page.goto(self.live_server_url+'/controllers/hosting/requests/?page=2')
            rows = self.page.locator('tbody tr')
            expect(rows).to_have_count(4)
            expect(rows.first.locator('td').first).to_have_text('11')
            self.page.get_by_label('Customer email or account name').fill('Queued-11')
            self.page.get_by_role('button', name='Apply filters').click()
            expect(rows).to_have_count(1)
            expect(rows.first).to_contain_text('Queued-11')
            expect(rows.first).to_contain_text('Awaiting allocation')

    def test_owner_can_find_transfer_destinations_on_desktop_and_mobile(self):
        from django.urls import reverse
        from operations.fleet import register_host
        from operations.models import BrokerTerminalTemplate, TerminalPreparation, TerminalSlot, WorkerReleaseReport
        from worker_gateway.models import HostConnection, Worker
        def seed():
            source=register_host('source','mt5_readonly',2,1)
            template=BrokerTerminalTemplate.objects.create(host=source,broker='fixture',actor=self.owner,size=100)
            slot=TerminalSlot.objects.create(host=source,name='source-account',terminal_path='C:/fixture/terminal64.exe')
            TerminalPreparation.objects.create(account=self.account,template=template,slot=slot,
                actor=self.owner,code='PREPARED_AWAITING_VERIFIED_LOGIN')
            for n in range(12):
                host=register_host(f'target-{n:02}','mt5_readonly',2,1)
                host.heartbeat_at=timezone.now()
                host.save()
                HostConnection.objects.create(host=host,worker=Worker.objects.create(label=host.name))
                WorkerReleaseReport.objects.create(host=host,transfer_protocol=1,reported_at=host.heartbeat_at)
                BrokerTerminalTemplate.objects.create(host=host,broker=template.broker,actor=self.owner,size=100)
            return source.pk
        source=self.db(seed)
        self.login('owner')
        for width in (1440,390):
            self.page.set_viewport_size({'width':width,'height':900})
            self.go(reverse('hosting-server',args=[source]))
            self.page.get_by_role('link',name='Move terminal').click()
            expect(self.page.get_by_role('heading',name='Move Alice account')).to_be_visible()
            self.page.get_by_role('link',name='Next page').click()
            expect(self.page.get_by_role('cell',name='11',exact=True)).to_be_visible()
            expect(self.page.get_by_role('button',name='Move to this server').first).to_be_disabled()
            self.assertLessEqual(self.page.evaluate('document.documentElement.scrollWidth'),width+1)

    def test_owner_sidebar_scrollbar_on_windows_hosting(self):
        self.login('owner')
        # Headless Chromium normally suppresses the native scrollbar in screenshots.
        browser = self.p.chromium.launch(ignore_default_args=['--hide-scrollbars'])
        try:
            page = browser.new_page(storage_state=self.context.storage_state(), viewport={'width':1895,'height':920})
            page.goto(self.live_server_url + '/controllers/hosts/')
            sidebar = page.locator('#panel-navigation')
            nav = sidebar.get_by_role('navigation', name='Workspace')
            self.assertEqual(nav.evaluate("el => getComputedStyle(el,'::-webkit-scrollbar').width"), '7px')
            self.assertEqual(nav.evaluate("el => getComputedStyle(el,'::-webkit-scrollbar-track').backgroundColor"),
                             'rgba(0, 0, 0, 0)')
            self.assertEqual(nav.evaluate("el => getComputedStyle(el,'::-webkit-scrollbar-button').display"), 'none')
            folder = Path(__file__).resolve().parents[2] / 'data/product_platform/browser'
            folder.mkdir(parents=True, exist_ok=True)
            sidebar.screenshot(path=str(folder / 'windows-hosting-sidebar.png'))
            page.set_viewport_size({'width': 1280, 'height': 580})
            self.assertGreater(nav.evaluate('el => el.scrollHeight - el.clientHeight'), 0)
            nav.hover()
            page.mouse.wheel(0, 400)
            page.wait_for_function("document.querySelector('.side-nav').scrollTop > 0")
            last = nav.get_by_role('link').last
            last.focus()
            expect(last).to_be_in_viewport()
            expect(sidebar.locator('.sidebar-foot')).to_be_in_viewport()
            page.set_viewport_size({'width':884, 'height':744})
            page.get_by_role('button', name='Find a page').click()
            finder = page.get_by_role('dialog', name='Find a page')
            results = finder.locator('.finder-results')
            self.assertEqual(results.evaluate("el => getComputedStyle(el,'::-webkit-scrollbar').width"), '7px')
            self.assertEqual(results.evaluate("el => getComputedStyle(el,'::-webkit-scrollbar-button').display"), 'none')
            page.screenshot(path=str(folder / 'page-finder-scrollbar.png'), animations='disabled')
            finder.get_by_role('link', name='Windows terminal limits').click()
            expect(finder).to_be_hidden()
            expect(page).to_have_url(self.live_server_url + '/controllers/hosts/#section-machines')
        finally:
            browser.close()

    def test_owner_hosting_shortcuts_on_desktop_and_mobile(self):
        self.login('owner')
        nav = self.page.get_by_role('navigation', name='Workspace', exact=True)
        for width in (1440, 1140, 390):
            self.page.set_viewport_size({'width':width, 'height':900})
            self.go('/overview/')
            if width == 390:
                self.page.get_by_role('button', name='Menu', exact=True).click()
            nav.locator('summary').filter(has_text='Windows hosting').click()
            nav.get_by_role('link', name='Windows terminal limits').click()
            expect(self.page).to_have_url(self.live_server_url + '/controllers/hosts/#section-machines')
            expect(self.page.get_by_role('heading', name='Your machines')).to_be_in_viewport()
            if width == 390:
                self.page.get_by_role('button', name='Menu', exact=True).click()
            expect(nav.locator('[aria-current="page"]')).to_have_text('Windows terminal limits')
            if width == 390:
                nav.get_by_role('link', name='Windows terminal limits').click()
                expect(self.page.get_by_role('button', name='Menu', exact=True)).to_have_attribute('aria-expanded','false')
                self.page.get_by_role('button', name='Menu', exact=True).click()
            nav.get_by_role('link', name='Capacity alerts & reservations').click()
            expect(self.page.get_by_role('heading', name='Terminal capacity')).to_be_visible()
            expect(self.page.get_by_role('heading', name='MT5 accounts by customer')).to_be_visible()
            expect(self.page.get_by_text('Can add now',exact=True)).to_be_attached()
            expect(self.page.get_by_text('Available to anyone', exact=True)).to_be_visible()
            self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
        self.page.set_viewport_size({'width':1440, 'height':900})
        self.logout()
        self.login('alice')
        expect(nav.get_by_role('link', name='Windows terminal limits')).to_have_count(0)
        expect(nav.get_by_role('link', name='Capacity alerts & reservations')).to_have_count(0)

    def test_sidebar_reveals_current_submenu_without_scrolling_the_page(self):
        self.login('owner')
        nav = self.page.locator('.side-nav')
        for width in (1280, 390):
            self.page.set_viewport_size({'width':width, 'height':500})
            self.go('/workspace/policies/')
            if width == 390:
                self.page.get_by_role('button', name='Menu', exact=True).click()
            expect(nav.locator('details[open] summary')).to_have_text('Workspace settings')
            current = nav.locator('[aria-current="page"]')
            expect(current).to_have_text('Website pages')
            marker = "el => getComputedStyle(el, '::before')"
            for link in nav.locator('details[open] a').all():
                self.assertEqual(link.evaluate(marker + ".height"), '4px')
                self.assertEqual(link.evaluate(marker + ".borderTopWidth"), '0px')
                selected = link.get_attribute('aria-current') == 'page'
                dot_color = 'rgb(205, 242, 43)' if selected else 'rgb(255, 90, 31)'
                self.assertEqual(link.evaluate(marker + ".backgroundColor"), dot_color)
                self.assertIn(dot_color, link.evaluate(marker + ".boxShadow"))
                self.assertNotEqual(link.evaluate(marker + ".boxShadow"), 'none')
            expect(current).to_have_css('background-color', 'rgb(255, 90, 31)')
            expect(current).to_have_css('box-shadow', 'none')
            expect(current).to_have_css('border-left-width', '0px')
            self.assertNotEqual(current.evaluate(marker + ".boxShadow"),
                                nav.locator('details[open] a:not(.active)').first.evaluate(marker + ".boxShadow"))
            expect(current).to_be_in_viewport(ratio=1)
            self.assertGreater(nav.evaluate('el => el.scrollTop'), 0)
            self.assertEqual(self.page.evaluate('window.scrollY'), 0)
            toggle = nav.locator('summary').filter(has_text='Windows hosting')
            toggle.focus()
            toggle.press('Enter')
            opened = nav.locator('details[open] summary')
            expect(opened).to_have_text('Windows hosting', use_inner_text=True)
            badge = opened.locator('[data-queue-count=hosting]')
            expect(badge).to_have_count(1)
            expect(badge).to_be_hidden()
            toggle.press('Enter')
            expect(nav.locator('details[open]')).to_have_count(0)

    def test_machine_table_filters_pages_and_independent_overview(self):
        from operations.models import TerminalSlot, WorkerHost

        def seed():
            hosts = WorkerHost.objects.bulk_create([
                WorkerHost(name=f'west-{i:03}', mode='mt5_readonly', capacity=3) for i in range(37)])
            for i in range(3):
                TerminalSlot.objects.create(host=hosts[26], name=f'used-{i}',
                                            terminal_path=f'C:/fixture/{i}/terminal64.exe')
        self.db(seed)
        self.login('owner')
        for width in (1440, 390):
            self.page.set_viewport_size({'width':width,'height':900})
            self.go('/controllers/hosts/?server=west&state=offline&sort=-name&page=2')
            table = self.page.locator('.fleet-list')
            expect(table.locator('tbody tr')).to_have_count(10)
            expect(table.locator('.serial-cell').first).to_have_text('11')
            expect(table.locator('[data-machine-label]').first).to_contain_text('West 026')
            expect(table.locator('[data-machine-limit]').first).to_have_text('3')
            expect(table.locator('.machine-capacity').first).to_have_text('3/3')
            expect(table.locator('.page-size-control .select2-container')).to_have_count(0)
            self.page.screenshot(path=str(Path(__file__).resolve().parents[2] /
                f'data/product_platform/browser/limits-{width}.png'), animations='disabled')
            table.get_by_role('button', name='25 rows per page').click()
            expect(table.locator('tbody tr')).to_have_count(25)
            self.assertLessEqual(self.page.evaluate('document.documentElement.scrollWidth'), width+1)
            self.go('/controllers/hosting/?server=west&server_page=2&server_page_size=25&queue_page_size=50')
            expect(self.page.locator('#servers tbody tr')).to_have_count(12)
            expect(self.page.locator('#servers .serial-cell').first).to_have_text('26')
            # A short developer database name can hide overflow on a fresh installation.
            self.page.locator('main.fleet-overview .page-heading strong').evaluate(
                "el => el.textContent = 'test_' + 'w'.repeat(58)")
            self.assertLessEqual(self.page.evaluate('document.documentElement.scrollWidth'),width+1)
            self.page.screenshot(path=str(Path(__file__).resolve().parents[2] /
                f'data/product_platform/browser/overview-{width}.png'), animations='disabled')

    @override_settings(CAPACITY_TELEGRAM_BOT_TOKEN='fixture')
    def test_owner_can_configure_capacity_alerts_on_desktop_and_mobile(self):
        self.login('owner')
        for width in (1440, 390):
            self.page.set_viewport_size({'width': width, 'height': 900})
            self.go('/controllers/capacity/')
            expect(self.page.get_by_role('heading', name='Terminal capacity')).to_be_visible()
            self.page.locator('main').get_by_role('link', name='Edit notification settings').click()
            editor = self.page.locator('[data-alert-settings]')
            expect(editor).to_be_visible()
            self.page.screenshot(path=str(Path(__file__).resolve().parents[2] /
                f'data/product_platform/browser/notifications-{width}.png'), animations='disabled')
            self.page.evaluate('window.noReload = 1')
            recipient_box = editor.get_by_label('Additional email recipients')
            private_ids = editor.get_by_label('Private Telegram user IDs')
            if width == 390:
                expect(recipient_box).to_have_value('hosting@example.test')
                expect(private_ids).to_have_value('123456\n789012')
            recipient_box.fill('bad@')
            editor.get_by_role('button', name='Save settings').click()
            expect(self.page.get_by_role('dialog', name='Could not confirm changes')).to_be_visible()
            self.page.keyboard.press('Escape')
            expect(recipient_box).to_be_focused()
            expect(recipient_box).to_have_attribute('aria-invalid','true')
            recipient_box.fill('hosting@example.test')
            private_ids.fill('123456\n-1001234567890')
            editor.get_by_label('Send Telegram alerts').check()
            editor.get_by_role('button', name='Save settings').click()
            expect(self.page.get_by_role('dialog', name='Could not confirm changes')).to_contain_text(
                'Groups, channels and usernames are not allowed')
            self.page.keyboard.press('Escape')
            expect(private_ids).to_be_focused()
            private_ids.fill('123456\n789012')
            editor.get_by_role('button', name='Save settings').click()
            dialog = self.page.get_by_role('dialog', name='Settings updated')
            expect(dialog).to_contain_text('Notification settings saved.')
            dialog.get_by_role('button', name='Close').click()
            editor.get_by_label('Additional email recipients').fill('')
            editor.get_by_role('button', name='Save settings').click()
            self.page.get_by_role('dialog', name='Change alert delivery?').get_by_role('button', name='Cancel').click()
            self.assertEqual(self.page.evaluate('window.noReload'), 1)
            self.assertLessEqual(self.page.evaluate('document.documentElement.scrollWidth'), width + 1)

    def test_owner_account_has_no_permission_countdown_on_load_or_poll(self):
        from operations.models import AccountExecutionApproval, TerminalSlot, WorkerHost
        def setup():
            host=WorkerHost.objects.create(name='owner-permission',mode='simulation')
            slot=TerminalSlot.objects.create(host=host,name='test',terminal_path='C:/fixture/terminal64.exe')
            TradingAccount.objects.filter(pk=self.account.pk).update(owner=self.owner)
            AccountExecutionApproval.objects.create(account=self.account,actor=self.owner,slot=slot,
                enrollment_version=uuid.uuid4(),enabled=True,expires_at=timezone.now()+timedelta(hours=2))
        self.db(setup)
        self.login('owner')
        for width in (1440,390):
            self.page.set_viewport_size({'width':width,'height':900})
            self.go('/accounts/')
            card=self.page.locator('.broker-card').filter(has_text='Alice account')
            expect(card).to_be_visible()
            expect(card.get_by_text('Trading permission expires soon')).to_be_hidden()
            self.page.evaluate('refreshAutomationCards()')
            expect(card.get_by_text('Trading permission expires soon')).to_be_hidden()
            expect(card.get_by_role('button',name='Renew permission & resume')).to_be_hidden()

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
            if role == 'alice':
                self.page.set_viewport_size({'width': 390, 'height': 900})
                banner = self.page.locator('.billing-access-banner')
                expect(banner.locator('.billing-notice-facts')).to_contain_text('25')
                renew = banner.get_by_role('link', name='Renew package')
                expect(renew).to_have_attribute('href', '/billing/')
                expect(renew).to_be_in_viewport()
                self.assertLess(renew.bounding_box()['y'], banner.locator('p').first.bounding_box()['y'])
            expect(notice.locator('[data-access-title]')).to_have_text('Trading paused · Payment overdue')
            expect(notice).to_have_css('background-color', 'rgba(240, 43, 31, 0.1)')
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

    @override_settings(LOCAL_MT5_NODE='feedback-node')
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
                host.heartbeat_at = timezone.now()
                host.save(update_fields=['heartbeat_at'])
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

    def test_owner_can_read_channel_proposal_separately_from_broker_evidence(self):
        from django.utils import timezone
        from operations.models import SignalStream, LiveSignalReceipt, LiveSignalDelivery, SignalFallbackReview
        def seed():
            stream = SignalStream.objects.create(name="observer-history")
            receipt = LiveSignalReceipt.objects.create(stream=stream,sequence=1,event_key=uuid.uuid4(),
                publisher=uuid.uuid4(),payload={"message_id":42,"kind":"new"},digest="a"*64)
            LiveSignalDelivery.objects.create(account=self.account,receipt=receipt,state="done")
            SignalFallbackReview.objects.create(receipt=receipt,revision_key="b"*64,state="proposal",
                model="fixture-model",deadline=timezone.now(),elapsed_ms=740,proposal={"outcome":"proposal",
                "actions":[dict(action="close",scope="all_on_side",side="buy",allocation="all_open",
                                price=None,condition=None,evidence="Square those longs here")]})
        self.db(seed)
        self.login("owner")
        self.go(f"/accounts/{self.account.pk}/signals/")
        self.page.get_by_text("Channel interpretation · Model proposed an instruction",exact=True).click()
        for width in (1440,390):
            self.page.set_viewport_size({"width":width,"height":900})
            expect(self.page.get_by_text("Close · all groups on this side · all open legs · BUY")).to_be_visible()
            expect(self.page.get_by_text("No broker evidence recorded",exact=True)).to_be_visible()
            self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"))

    def test_readable_activity_and_signal_history_for_customer_and_owner(self):
        from operations.models import SignalStream, LiveSignalReceipt, LiveSignalDelivery
        def seed():
            stream=SignalStream.objects.create(name='copy-fixture')
            for n in range(12):
                receipt=LiveSignalReceipt.objects.create(stream=stream,sequence=n+1,event_key=uuid.uuid4(),
                    publisher=uuid.uuid4(),payload={'message_id':n+1,'kind':'new'},digest='a'*64)
                LiveSignalDelivery.objects.create(account=self.account,receipt=receipt,state='done',decision={
                    'outcome':'MANAGEMENT_PARTIAL_OR_BLOCKED','reason':'', 'legs':[],
                    'management':['UNRESOLVED_SOURCE_REFERENCE', 'GROUP_42_TP3_AMEND_SL_CONFIRMED']})
        self.db(seed)
        self.page.emulate_media(reduced_motion='reduce')
        self.login('alice');self.go(f'/accounts/{self.account.pk}/signals/')
        expect(self.page.locator('tbody tr')).to_have_count(10)
        expect(self.page.locator('tbody tr').first).to_contain_text('Could not identify which signal')
        expect(self.page.locator('tbody tr').first).to_contain_text('Signal 42 · TP3 · Change stop-loss · Broker action confirmed')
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

    def test_add_account_waits_for_form_without_empty_dialog(self):
        from billing.commercial import configure_policy
        self.db(lambda: configure_policy(self.owner, trial_account_limit=2))
        self.login()
        self.go('/accounts/')
        page = self.page
        add = page.locator('.account-add')
        modal = page.locator('dialog.account-modal[open]')
        pending = []
        page.route('**/accounts/new/', lambda route: pending.append(route))
        keys = []
        for width in (1440, 390):
            page.set_viewport_size({'width':width, 'height':900})
            with page.expect_request('**/accounts/new/'):
                add.click()
            expect(add).to_have_attribute('aria-busy', 'true')
            expect(modal).to_have_count(0)
            self.assertEqual(add.evaluate("a => getComputedStyle(a,'::before').borderTopStyle"), 'solid')
            add.evaluate('a => a.click()')
            self.assertEqual(len(pending), 1)
            pending.pop().continue_()
            expect(modal.get_by_label('MT5 login', exact=True)).to_be_visible()
            keys.append(modal.locator('[name=request_id]').input_value())
            self.assertIsNone(add.get_attribute('aria-busy'))
            page.keyboard.press('Escape')
            expect(modal).to_have_count(0)
            expect(add).to_be_focused()
        self.assertNotEqual(*keys)
        with page.expect_request('**/accounts/new/'):
            add.click()
        pending.pop().fulfill(status=503)
        expect(modal.get_by_role('link', name='Open registration page')).to_be_visible()
        modal.get_by_role('button', name='Close', exact=True).click()
        expect(add).to_be_focused()
        with page.expect_request('**/accounts/new/'):
            add.click()
        page.keyboard.press('Escape')
        expect(page.locator('.account-add[aria-busy]')).to_have_count(0)
        pending.pop().abort()
        expect(modal).to_have_count(0)

    def test_empty_accounts_first_registration_and_filter_reset(self):
        from unittest.mock import patch
        folder = Path(__file__).resolve().parents[2] / 'data/product_platform/browser/accounts-empty'
        folder.mkdir(parents=True, exist_ok=True)
        self.login('owner')
        self.go('/accounts/')
        directory = self.page.locator('#account-directory')
        add = self.page.get_by_role('link', name='Add account', exact=True)
        expect(directory.locator('.table-filters, .card-sorts, .new-account-tile, .count-pill')).to_have_count(0)
        expect(directory.locator('.account-shortcuts a')).to_have_count(3)
        for width in (1903, 768, 390):
            self.page.set_viewport_size({'width':width, 'height':900})
            expect(add).to_be_in_viewport()
            self.assertLessEqual(self.page.evaluate('document.documentElement.scrollWidth'), width)
            self.page.screenshot(path=str(folder / f'owner-{width}.png'), animations='disabled')
        add.click()
        form = self.form('Connect account')
        for name, value in [('Account label','First demo'), ('MT5 server','Exness-Demo'),
                            ('MT5 login','123456'), ('MT5 password','fixture-password')]:
            form.get_by_label(name, exact=True).fill(value)
        with patch('operations.account_onboarding.connect_registered', return_value={'status':'DEMO_LOGIN_VERIFIED'}):
            form.get_by_role('button', name='Connect account').click()
            expect(self.page.get_by_role('link', name='View connected account')).to_be_visible()
            expect(directory.locator('.broker-card')).to_contain_text('First demo')
        self.page.keyboard.press('Escape')
        expect(add).to_be_focused()
        expect(directory.locator('.account-welcome')).to_have_count(0)
        expect(directory.get_by_role('button', name='10 rows per page')).to_be_visible()
        for width in (390, 1440):
            self.page.set_viewport_size({'width':width, 'height':900})
            directory.get_by_label('Search accounts').fill('unmatched')
            directory.get_by_role('button', name='Apply filters').click()
            expect(directory.get_by_role('heading', name='No matching accounts')).to_be_visible()
            expect(directory.locator('.new-account-tile, .card-sorts, .account-welcome')).to_have_count(0)
            self.assertLessEqual(self.page.evaluate('document.documentElement.scrollWidth'), width)
            directory.get_by_role('link', name='Reset').click()
            expect(directory.locator('.broker-card')).to_contain_text('First demo')
            self.assertLessEqual(self.page.evaluate('document.documentElement.scrollWidth'), width)
        self.db(lambda: TradingAccount.objects.bulk_create([
            TradingAccount(owner=self.owner, label=f'Extra demo {n:02d}', broker='Fixture') for n in range(10)
        ]))
        directory.get_by_role('button', name='10 rows per page').click()
        directory.get_by_role('link', name='Next page').click()
        expect(directory.locator('.card-serial')).to_have_text(['#11'])
        expect(directory.locator('.broker-card')).to_contain_text('First demo')

    def test_empty_personal_customer_directory(self):
        self.db(lambda: TradingAccount.objects.filter(owner=self.b).update(owner=self.a))
        self.db(lambda: grant_trial(self.owner, self.b, self.package, 1))
        self.login('bob')
        self.go('/accounts/')
        expect(self.page.locator('[data-account-usage] dd')).to_have_text(['0', '1'])
        expect(self.page.locator('.account-shortcuts, .table-filters, .new-account-tile')).to_have_count(0)
        for width in (1440, 390):
            self.page.set_viewport_size({'width':width, 'height':900})
            expect(self.page.get_by_role('link', name='Add account', exact=True)).to_be_in_viewport()
            self.assertLessEqual(self.page.evaluate('document.documentElement.scrollWidth'), width)

    def test_customer_directory_filters(self):
        self.login('owner')
        self.go('/users/')
        area = self.page.locator('.customer-directory')
        rows = area.locator('tbody tr')
        expect(rows.first).to_contain_text(self.b.email)
        expect(area.locator('[name=sort]')).to_have_value('-joined')
        folder = Path(__file__).resolve().parents[2]/'data/product_platform/browser'
        folder.mkdir(parents=True, exist_ok=True)
        for width in (1440, 1024, 768, 390, 320):
            self.page.set_viewport_size({'width':width,'height':900})
            self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'), width)
            self.assertTrue(area.locator('form.directory-filters').evaluate('e=>e.scrollWidth<=e.clientWidth+1'), width)
            if width in (1440, 390):
                self.page.screenshot(path=str(folder/f'filters-{width}.png'), animations='disabled')
        def select(name, label):
            area.locator(f'select[name="{name}"] + .select2').click()
            if name == 'package':
                self.page.locator('.select2-dropdown input').fill('Start')
            self.page.get_by_role('option', name=label, exact=True).click()
        self.page.set_viewport_size({'width':390,'height':850})
        select('package', 'Starter')
        select('trial', 'Active trial')
        select('sort', 'Name (A–Z)')
        area.get_by_text('More filters', exact=True).click()
        select('accounts', 'Has MT5 accounts')
        area.get_by_role('button', name='Apply filters').click()
        expect(rows).to_have_count(1)
        expect(rows.first).to_contain_text(self.a.email)
        expect(area.locator('[name=package]')).to_have_value('Starter')
        expect(area.locator('[name=sort]')).to_have_value('name')
        expect(area.locator('.directory-extra')).to_have_attribute('open', '')
        self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'))
        area.get_by_role('link', name='Reset', exact=True).click()
        expect(rows).to_have_count(2)
        expect(rows.first).to_contain_text(self.b.email)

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
        with patch('operations.automation.set_automation',side_effect=self.record_fixture_automation) as action:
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

    def test_interrupted_activation_checks_status_without_reposting(self):
        from operations.models import AccountConfiguration
        self.login('alice')
        self.go('/accounts/')
        card=self.page.locator('.broker-card').filter(has_text='Alice account')
        button=card.locator('[data-account-automation] button')
        feedback=card.locator('.automation-feedback')
        posts=[]
        def interrupt(route):
            posts.append(route.request.method)
            # A real in-flight check only exists after submission. Creating it
            # before the click lets a status poll correctly disable the button.
            if len(posts) == 1:
                self.db(lambda:AccountConfiguration.objects.create(account=self.account, actor=self.account.owner,
                    manifest={}, enrollment_version=uuid.uuid4(), check_token=uuid.uuid4(),
                    check_until=timezone.now()+timedelta(seconds=90)))
            route.fulfill(status=504, content_type='text/html', body='<html><h1>Gateway timeout</h1></html>')
        self.page.route('**/automation/', interrupt)
        self.page.evaluate('window.activationMarker=42')
        button.click()
        expect(feedback).to_contain_text('MT5 check is still in progress')
        expect(button).to_be_disabled()
        self.db(lambda:AccountConfiguration.objects.filter(account=self.account).update(check_until=None,check_token=None))
        expect(feedback).to_contain_text('Automation is off',timeout=10000)
        expect(button).to_be_enabled()
        self.assertEqual(posts, ['POST'])
        self.assertEqual(self.page.evaluate('window.activationMarker'),42)
        self.page.unroute('**/automation/', interrupt)
        self.page.route('**/automation/', lambda route: route.fulfill(status=200,
            content_type='application/json', body='<html>not JSON</html>'))
        button.click()
        expect(feedback).to_contain_text('Activation was not confirmed')
        expect(button).to_be_enabled()
        self.assertNotIn('Unexpected token', self.page.content())

    def test_activation_readiness_failure_demo_real(self):
        from unittest.mock import patch
        from django.core.exceptions import ValidationError
        self.login('alice')
        for environment in ('demo','live'):
            self.db(lambda:TradingAccount.objects.filter(pk=self.account.pk).update(environment=environment))
            for path in ('/accounts/',f'/accounts/{self.account.pk}/'):
                self.go(path)
                self.page.evaluate('window.activationMarker=42')
                code = 'ACCOUNT_MT5_TRADE_DISABLED' if environment == 'live' else 'P2_DEMO_ACCOUNT_OR_TERMINAL_INVALID'
                with patch('operations.automation.set_automation',side_effect=ValidationError(code)):
                    self.page.get_by_role('button',name='Activate trading',exact=True).click()
                    expect(self.page.get_by_text('Activation did not complete.',exact=False)).to_be_visible()
                    expect(self.page.locator('.automation-feedback.error')).to_be_visible()
                    if environment == 'live':
                        expect(self.page.locator('.automation-feedback.error')).to_contain_text('Expert Advisor permission is on')
                self.assertNotIn(code,self.page.content())
                expect(self.page.locator('[data-account-resume]')).to_be_hidden()
                expect(self.page.get_by_role('button',name='Activate trading',exact=True)).to_be_enabled()
                self.assertEqual(self.page.evaluate('window.activationMarker'),42)

    @staticmethod
    def record_fixture_automation(actor,account_id,enabled):
        from operations.models import AccountRuntimeControl
        AccountRuntimeControl.objects.update_or_create(account_id=account_id,
            defaults={'desired':'running' if enabled else 'stopped'})

    def test_customer_account_cards_lot_rules_and_delete(self):
        from unittest.mock import patch
        self.login('alice')
        self.go('/accounts/')
        expect(self.page.locator('[data-account-usage] dd')).to_have_text(['1', '0'])
        card=self.page.locator('.broker-card').filter(has_text='Alice account')
        expect(card.get_by_role('button',name='Activate trading')).to_be_visible()
        # The card polls the recorded state after each action. Mocking the command
        # without recording the new state makes the fixture contradict its own receipt.
        with patch('operations.automation.set_automation',side_effect=self.record_fixture_automation) as action:
            card.get_by_role('button',name='Activate trading').click()
            expect(card.get_by_text('Activation requested.',exact=False)).to_be_visible()
            self.page.evaluate('refreshAutomationCards()')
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
        for width in (1440,1101,1100,836,768,390,320):
            self.page.set_viewport_size({'width':width,'height':900})
            self.assertTrue(self.page.locator('[data-remove]').evaluate_all('''buttons => buttons.length && buttons.every(button => {
                const range = document.createRange();
                range.selectNodeContents(button);
                const lines = [...range.getClientRects()];
                const cell = button.closest('td').getBoundingClientRect();
                const box = button.getBoundingClientRect();
                return lines.length === 1 && lines[0].left >= box.left && lines[0].right <= box.right &&
                    box.left >= cell.left - 1 && box.right <= cell.right + 1;
            })'''), f'Remove label must fit on one line at {width}px')
            if width in (1440,390):
                row = self.page.locator('.lot-table tbody tr').first
                row.evaluate("el => el.scrollIntoView({block:'center', behavior:'instant'})")
                expect(row.get_by_role('button',name='Remove')).to_be_in_viewport()
                row.screenshot(path=str(screenshots/f'lot-row-{width}.png'), animations='disabled')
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
        self.page.evaluate("window.originalRemovalPage = true")
        self.page.get_by_role('button',name='Permanently delete account').click()
        expect(self.page.get_by_text('Account deleted.',exact=True)).to_be_visible(timeout=15000)
        self.assertTrue(self.page.evaluate("window.originalRemovalPage"))
        expect(self.page.locator('[data-delete-form]')).to_be_hidden()
        self.page.locator('main a[href="/accounts/"]').first.click()
        expect(self.page.locator('[data-account-usage] dd')).to_have_text(['0', '1'])
        self.assertFalse(self.db(lambda:TradingAccount.objects.filter(pk=self.account.pk).exists()))
        self.assertTrue(self.db(lambda:TradingAccount.objects.filter(pk=self.other.pk).exists()))

    def test_queued_deletion_never_reloads_or_posts_twice(self):
        from billing.background import execute
        from billing.models import BackgroundJob
        self.db(lambda: BackgroundJob.objects.update_or_create(name='capacity', defaults={
            'backend': 'celery', 'requested_at': None, 'due_at': timezone.now()+timedelta(hours=1)}))
        self.login()
        self.go(f'/accounts/{self.account.pk}/delete/')
        self.page.evaluate("window.originalRemovalPage = true")
        requests = []
        self.page.on('request', lambda request: requests.append((request.method,request.resource_type,request.url)))
        self.page.get_by_label('Type Alice account to confirm').fill('Alice account')
        self.page.get_by_role('button',name='Permanently delete account').click()
        expect(self.page.locator('[data-delete-status]')).to_have_attribute('data-state', 'removing')
        expect(self.page.locator('[data-delete-form]')).to_be_hidden()
        self.assertIsNotNone(self.db(lambda: BackgroundJob.objects.get(name='capacity').requested_at))
        # Hold the capacity task across the old refresh interval, including a second tab.
        directory = self.context.new_page()
        directory.goto(self.live_server_url + '/accounts/')
        directory.evaluate("window.originalDirectory = true")
        expect(directory.locator('[data-terminal-cleanup]')).to_be_visible()
        expect(directory.locator('.broker-card button, .broker-card a')).to_have_count(0)
        directory.wait_for_timeout(5300)
        self.assertTrue(directory.evaluate("window.originalDirectory"))
        self.assertIsNotNone(self.db(lambda: execute('capacity', 'celery')))
        expect(directory.locator('.broker-card')).to_have_count(0, timeout=20000)
        self.assertTrue(directory.evaluate("window.originalDirectory"))
        directory.close()
        self.page.bring_to_front()
        expect(self.page.locator('[data-delete-status]')).to_have_attribute('data-state','removed', timeout=25000)
        self.assertEqual(sum(method == 'POST' for method, _, _ in requests), 1)
        self.assertFalse(any(kind == 'document' for _, kind, _ in requests))
        self.assertFalse(any(url.endswith('/delete/') and method == 'GET' for method, _, url in requests))
        self.assertTrue(self.page.evaluate("window.originalRemovalPage"))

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

    def test_account_tool_colors_on_cards_and_details(self):
        self.login('alice')
        for path in ('/accounts/', f'/accounts/{self.account.pk}/'):
            self.go(path)
            actions = self.page.get_by_role('navigation', name='Manage Alice account')
            for theme, background, label in (
                ('jade', 'rgb(18, 20, 23)', 'rgb(241, 238, 219)'),
                ('reference', 'rgb(47, 51, 55)', 'rgb(246, 247, 244)'),
            ):
                self.page.evaluate('theme => document.documentElement.dataset.panelTheme = theme', theme)
                for name in ('Lot rules', 'Signal history'):
                    link = actions.get_by_role('link', name=name, exact=True)
                    self.page.mouse.move(0, 0)
                    expect(link).to_have_css('background-color', background)
                    expect(link).to_have_css('color', label)
                    expect(link.locator('svg')).to_have_css('stroke', 'rgb(205, 242, 43)')
                    link.hover()
                    expect(link).to_have_css('background-color', 'rgb(205, 242, 43)')
                    self.page.mouse.move(0, 0)
                    link.focus()
                    self.page.keyboard.press('Tab')
                    self.page.keyboard.press('Shift+Tab')
                    expect(link).to_be_focused()
                    expect(link).to_have_css('background-color', 'rgb(205, 242, 43)')
                    expect(link).to_have_css('outline-style', 'solid')
                    link.evaluate('el => el.blur()')

    def checkbox_alignment_issues(self):
        # A correct control size alone cannot prove the text sits beside it.
        return self.page.locator('input[type=checkbox]:visible').evaluate_all(r'''boxes => {
            const issues = [];
            for (const box of boxes) {
                if (box.closest('.switch, .switch-control')) continue;
                const bounds = box.getBoundingClientRect();
                for (const label of box.labels) {
                    const walker = document.createTreeWalker(label, NodeFilter.SHOW_TEXT);
                    while (walker.nextNode()) {
                        const node = walker.currentNode;
                        const word = /\S+/.exec(node.textContent);
                        if (!word) continue;
                        const range = document.createRange();
                        range.setStart(node, word.index);
                        range.setEnd(node, word.index + word[0].length);
                        const line = range.getClientRects()[0];
                        if (!line || !line.width || !line.height) continue;
                        const offset = line.top + line.height / 2 - bounds.top - bounds.height / 2;
                        if (Math.abs(offset) > 2 || line.left < bounds.right)
                            issues.push({field: box.name, text: label.textContent.trim(), offset});
                        break;
                    }
                }
            }
            return issues;
        }''')

    def test_shared_checkbox_appearance_and_interaction(self):
        from django.contrib.auth.models import Group

        self.go('/')
        switch = self.page.locator('.switch').first
        expect(switch).to_have_css('cursor', 'pointer')
        choice = switch.locator('input')
        before = choice.is_checked()
        switch.click()
        self.assertNotEqual(before, choice.is_checked())
        expect(self.page.locator('.switch:has(input:disabled)')).to_have_css('cursor', 'not-allowed')

        self.login('alice')
        self.go(f'/accounts/{self.account.pk}/lots/')
        label = self.page.locator('label:has([name=channel_lot_increases])')
        box = label.locator('input')
        for width in (390, 1440):
            self.page.set_viewport_size({'width': width, 'height': 900})
            self.assertEqual(self.checkbox_alignment_issues(), [], f'Lot rules at {width}px')
            expect(box).to_have_css('width', '24px')
            expect(box).to_have_css('appearance', 'none')
            expect(box).to_have_css('cursor', 'pointer')
            expect(label).to_have_css('cursor', 'pointer')
            label.click()
            expect(box).to_be_checked()
            self.page.wait_for_function("""() => getComputedStyle(
                document.querySelector('[name=channel_lot_increases]'), '::before').opacity === '1'""")
            preview = Path(__file__).resolve().parents[2] / 'data/product_platform/browser/checkboxes'
            preview.mkdir(parents=True, exist_ok=True)
            self.page.locator('[data-lot-rules] fieldset').screenshot(
                path=str(preview / f'lot-rules-{width}.png'), animations='disabled')
            confirmation = self.page.locator('[data-lot-rules] label:has(input[name=confirm])')
            confirmation.evaluate("el => el.scrollIntoView({block:'center', behavior:'instant'})")
            confirmation.screenshot(path=str(preview / f'sizing-confirmation-{width}.png'), animations='disabled')
            box.press('Space')
            expect(box).not_to_be_checked()
            expect(box).to_have_css('outline-style', 'solid')
        self.page.emulate_media(forced_colors='active')
        expect(box).to_have_css('appearance', 'auto')
        self.page.emulate_media(forced_colors='none')

        self.logout()
        self.login('owner')
        self.go('/packages/free-trial/')
        expect(self.page.get_by_role('switch')).to_have_css('opacity', '0')
        expect(self.page.locator('.policy-toggle')).to_have_css('cursor', 'pointer')
        self.go('/controllers/close-all/')
        expect(self.page.locator('[name=confirmed]').first).to_have_css('width', '24px')
        self.db(lambda: Group.objects.create(name='Checkbox layout fixture'))
        self.go('/admin/auth/group/')
        all_rows = self.page.locator('#action-toggle')
        expect(all_rows).to_have_css('width', '24px')
        all_rows.check()
        expect(self.page.locator('.action-select').first).to_be_checked()
        all_rows.evaluate('el => {el.indeterminate = true}')
        self.assertIn('inset', all_rows.evaluate("el => getComputedStyle(el, '::before').clipPath"))
        all_rows.evaluate('el => {el.disabled = true}')
        expect(all_rows).to_have_css('cursor', 'not-allowed')
        self.go(f'/admin/accounts/user/{self.a.pk}/change/')
        expect(self.page.locator('.checkbox-row #id_is_active')).to_be_visible()
        for kind in ('Date', 'Time'):
            expect(self.page.get_by_role('button', name=f'Choose a {kind}', exact=True)).to_have_count(2)
        for width in (390,768,1440):
            self.page.set_viewport_size({'width':width,'height':900})
            self.assertEqual(self.checkbox_alignment_issues(), [], f'User permissions at {width}px')

    def test_billing_task_header_and_confirmation_alignment(self):
        self.login('owner')
        self.go(f'/packages/{self.package.pk}/deactivate/')
        for width in (1440, 768, 390):
            self.page.set_viewport_size({'width': width, 'height': 960})
            header = self.page.locator('.billing-title').bounding_box()
            card = self.page.locator('.billing-compact').bounding_box()
            self.assertAlmostEqual(header['x'], card['x'], delta=1)
            self.assertAlmostEqual(header['width'], card['width'], delta=1)
            actions = self.page.locator('.billing-compact form.actions')
            self.assertAlmostEqual(actions.locator('a').bounding_box()['y'],
                                   actions.locator('button').bounding_box()['y'], delta=2)

    def test_delete_confirmation_and_validation_use_translucent_scarlet(self):
        self.login('alice')
        self.go(f'/accounts/{self.account.pk}/lots/')
        expect(self.page.locator('[data-remove]').first).to_have_css('background-color', 'rgba(240, 43, 31, 0.1)')
        self.go(f'/accounts/{self.account.pk}/delete/')
        submit = self.page.get_by_role('button', name='Permanently delete account')
        expect(self.page.locator('#delete-name')).to_have_text('Alice account')
        expect(submit).to_be_disabled()
        self.page.get_by_label('Type Alice account to confirm').fill('Wrong label')
        expect(submit).to_be_disabled()
        alert = self.page.get_by_role('alert')
        for theme in ('reference', 'jade'):
            self.page.get_by_label('Type Alice account to confirm').fill('Wrong label')
            self.page.evaluate('theme => document.documentElement.dataset.panelTheme = theme', theme)
            self.page.mouse.move(0, 0)
            expect(alert).to_be_visible()
            expect(alert).to_have_css('background-color', 'rgba(240, 43, 31, 0.1)')
            expect(alert).to_have_css('color', 'rgb(133, 26, 21)')
            self.page.get_by_label('Type Alice account to confirm').fill('Alice account')
            expect(submit).to_be_enabled()
            expect(alert).to_be_hidden()
            expect(submit).to_have_css('background-color', 'rgba(240, 43, 31, 0.1)')
            expect(submit).to_have_css('color', 'rgb(133, 26, 21)')
            expect(submit).to_have_css('opacity', '1')
            submit.hover()
            expect(submit).to_have_css('background-color', 'rgba(240, 43, 31, 0.18)')
            self.page.mouse.move(0, 0)
            self.page.get_by_label('Type Alice account to confirm').focus()
            self.page.keyboard.press('Tab')
            expect(submit).to_be_focused()
            expect(submit).to_have_css('outline-style', 'solid')
            expect(submit).to_have_css('background-color', 'rgba(240, 43, 31, 0.18)')
            self.page.keyboard.press('Tab')
        folder = Path(__file__).resolve().parents[2]/'data/product_platform/browser/account-actions'
        folder.mkdir(parents=True, exist_ok=True)
        self.page.locator('.focused-task').screenshot(path=str(folder/'delete-validation.png'), animations='disabled')
        self.page.route('**/delete/', lambda route: route.fulfill(status=202, json={'state':'accepted'}))
        submit.click()
        submitted = self.page.locator('[data-delete-form] button[type=submit]')
        expect(submitted).to_be_disabled()
        expect(submitted).to_be_hidden()
        expect(self.page.locator('[data-delete-status]')).to_contain_text('Deletion in progress')
        self.assertTrue(self.db(lambda: TradingAccount.objects.filter(pk=self.account.pk).exists()))

    def test_signin_error_tint_in_light_and_dark(self):
        self.go('/login/')
        self.page.get_by_label('Email', exact=True).fill('absent@example.test')
        self.page.locator('input[name=password]').fill('synthetic-invalid-password')
        self.page.locator('button.auth-submit').click()
        alert = self.page.locator('.auth-form-panel .error')
        for theme, ink in (('light','rgb(133, 26, 21)'), ('dark','rgb(255, 174, 167)')):
            self.page.evaluate('theme => document.documentElement.dataset.theme = theme', theme)
            expect(alert).to_be_visible()
            expect(alert).to_have_css('background-color', 'rgba(240, 43, 31, 0.1)')
            expect(alert).to_have_css('color', ink)

    def test_billing_trial_extension_inline_is_owner_only_and_retry_safe(self):
        self.db(lambda:Subscription.objects.filter(pk=self.sub.pk).update(trial_end=timezone.now()-timedelta(hours=1)))
        self.login('alice')
        self.go('/billing/')
        expect(self.page.get_by_text('Extend trial',exact=True)).to_have_count(0)
        self.logout()
        self.login('owner')
        self.go(f'/users/{self.a.public_id}/accounts/')
        self.page.get_by_role('link',name='Extend trial',exact=True).click()
        modal = self.page.get_by_role('dialog',name='Manage trial')
        expect(modal).to_be_visible()
        expect(modal.get_by_text('End trial now')).to_be_hidden()
        self.assertEqual(modal.get_by_label('Internal reason').count(), 1)
        button = self.page.locator('#trial-extension')
        revision = button.get_attribute('data-revision')
        modal.get_by_text('+2 days').click()
        modal.get_by_label('Internal reason').fill('Browser fixture extension')
        self.page.evaluate('window.billingMarker=1')
        modal.get_by_role('button',name='Extend trial',exact=True).click()
        expect(self.page.locator('[data-billing-feedback]')).to_contain_text('Trial extended')
        self.assertEqual(self.page.evaluate('window.billingMarker'),1)
        saved = self.db(lambda:Subscription.objects.get(pk=self.sub.pk).trial_end)
        self.assertGreater(saved, timezone.now()+timedelta(days=1))
        button.evaluate('(e,v)=>e.dataset.revision=v',revision)
        button.click()
        modal.get_by_text('+1 day').click()
        modal.get_by_label('Internal reason').fill('Repeat request')
        modal.get_by_role('button',name='Extend trial',exact=True).click()
        expect(modal.get_by_role('alert')).to_contain_text('trial changed')
        self.assertEqual(self.db(lambda:Subscription.objects.get(pk=self.sub.pk).trial_end),saved)

    @override_settings(NATIVE_GRANTS_ENABLED=False, WORKER_GATEWAY_ENABLED=False)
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
            expect(self.page.locator('.legacy-console .check-feedback.is-open')).to_be_visible()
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
        self.page.locator('main').get_by_role('link', name='Telegram connection', exact=True).click()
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
            # The form heading follows the maintenance surface's palette.
            label = self.page.locator('#id_groups_to_title label')
            color, token = label.evaluate("""el => {
                const style = getComputedStyle(el);
                const ctx = document.createElement('canvas').getContext('2d');
                ctx.fillStyle = style.color;
                return [ctx.fillStyle, style.getPropertyValue('--desk-on-sidebar').trim()];
            }""")
            self.assertEqual(color, token)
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
        from billing.test_website_policies import seed as seed_website_pages
        from .views import PAGES, OWNER_PAGES, AUTH
        admin_paths=self.db(lambda:seed_audit(self))
        self.db(seed_website_pages)
        account=str(self.account.pk)
        owner_paths=[f'/{name}/' for name in PAGES]+[
            '/controllers/setup/','/controllers/report-collection/','/controllers/close-all/',
            '/controllers/resources/','/controllers/message-inbox/','/controllers/email-check/','/controllers/telegram/','/accounts/new/','/packages/?tab=invoices','/packages/?tab=methods','/packages/?tab=receipts',
            '/controllers/provisioning/','/controllers/brokers/','/controllers/hosts/',
            '/controllers/hosts/terminals/','/controllers/hosts/pairing/','/controllers/hosts/register/',
            '/controllers/hosts/gateway/','/controllers/hosts/recovery/',
            f'/accounts/{account}/',f'/accounts/{account}/connection/',
            f'/controllers/accounts/{account}/',f'/controllers/accounts/{account}/runtime/',
            f'/controllers/accounts/{account}/configuration/',f'/controllers/accounts/{account}/order-intents/',
        ]+admin_paths
        customer_paths=[f'/{name}/' for name in PAGES if name not in OWNER_PAGES]+['/accounts/new/',f'/accounts/{account}/',f'/accounts/{account}/connection/']
        bill = self.db(lambda: self.sub.invoices.first().pk)
        from billing.models import DailyProfit
        day = self.db(lambda: DailyProfit.objects.create(subscription=self.sub,day=timezone.localdate(),
                      rate=20,threshold=10,currency='USD').pk)
        shared = ['/billing/', '/billing/offers/', '/billing/sales/', '/profile/security/',
                  f'/billing/invoices/{bill}/', f'/billing/subscriptions/{self.sub.pk}/change/',
                  f'/accounts/{account}/lots/', f'/accounts/{account}/signals/',
                  f'/billing/invoices/{bill}/crypto/', '/trades/?view=allocations', '/trades/?view=signals',
                  f'/billing/days/{day}/', f'/accounts/{account}/delete/', '/subscribe/']
        owner_paths += shared + ['/packages/free-trial/', '/packages/monthly/', '/packages/profit-sharing/',
            '/billing/processing/', f'/packages/{self.package.pk}/edit/', f'/packages/{self.package.pk}/deactivate/',
            f'/packages/{self.package.pk}/activate/', f'/packages/{self.package.pk}/delete/',
            f'/users/{self.a.public_id}/billing/', f'/users/{self.a.public_id}/accounts/',
            f'/trades/?customer={self.a.public_id}&kind=trade', f'/billing/invoices/{bill}/payment/',
            f'/billing/invoices/{bill}/refund/', f'/billing/invoices/{bill}/activate/', '/controllers/demo-session/']
        customer_paths += shared
        document_paths = ['/about/', '/terms/', '/privacy/', '/refunds/', '/exness-partner/']
        owner_paths += ['/admin/password_change/done/', '/workspace/policies/', '/workspace/team/',
                        '/workspace/team/invite/'] + ['/workspace/policies' + path for path in document_paths]
        folder=Path(__file__).resolve().parents[2]/'data/product_platform/browser/full-ui-audit'
        folder.mkdir(parents=True,exist_ok=True)
        manifest=[];issues=[];height_checks=[]
        script_errors=[]
        self.page.on('pageerror',lambda error:script_errors.append(str(error)))
        for role,paths in [('owner',owner_paths),('alice',customer_paths),('public',['/','/pricing/']+document_paths+[f'/{name}/' for name in AUTH])]:
            if role!='public':self.login(role)
            for width in (1440,768,390):
                self.page.set_viewport_size({'width':width,'height':960})
                for index,path in enumerate(paths):
                    script_errors.clear()
                    response=self.go(path)
                    if response.status!=200:issues.append((role,width,path,'HTTP',response.status))
                    slug=f'{role}-{index:02}-{width}'
                    self.page.screenshot(path=str(folder/(slug+'.png')),full_page=True,animations='disabled')
                    for trigger in self.page.locator('button.edit-trigger:visible').all():
                        row = trigger.locator('xpath=ancestor::tr[1]')
                        before = row.bounding_box()['height'] if row.count() else None
                        trigger.click()
                        editor = self.page.locator('dialog.panel-edit-dialog[open]')
                        expect(editor).to_be_visible()
                        alignment = self.checkbox_alignment_issues()
                        if alignment:issues.append((role,width,path,'open editor checkbox alignment',alignment))
                        bounds = editor.bounding_box()
                        if bounds['x'] < -1 or bounds['x'] + bounds['width'] > width + 1:
                            issues.append((role,width,path,'dialog overflows viewport'))
                        if before and abs(row.bounding_box()['height']-before)>1:
                            issues.append((role,width,path,'opening editor resizes row'))
                        self.page.keyboard.press('Escape')
                        expect(trigger).to_be_focused()
                    self.page.locator('details:not(.appearance-menu)').evaluate_all('(nodes)=>nodes.forEach(n=>n.open=true)')
                    self.page.wait_for_timeout(80)
                    if not self.page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'):
                        issues.append((role,width,path,'viewport overflow'))
                    standalone = path.startswith('/billing/invoices/') and path.endswith('/crypto/')
                    if role!='public':
                        if standalone:
                            # Checkout is deliberately outside the workspace. Assert
                            # its own navigation contract for both account types.
                            back = '/packages/' if role == 'owner' else '/billing/offers/'
                            if (self.page.locator('.sidebar,.topbar,.bottom-nav').count()
                                    or self.page.locator('.payment-page #crypto-checkout').count() != 1
                                    or self.page.locator(f'.document-tools a[href="{back}"]').count() != 1):
                                issues.append((role, width, path, 'incorrect standalone checkout navigation'))
                        elif self.page.locator('.sidebar').count() != 1:
                            issues.append((role, width, path, 'missing shared navigation', self.page.url))
                        detached=self.page.locator('.panel form>label[for]').evaluate_all('(nodes)=>nodes.filter(n=>{const c=document.getElementById(n.htmlFor);return c&&!n.contains(c)}).map(n=>n.htmlFor)')
                        if detached:issues.append((role,width,path,'detached grid labels',detached))
                    alignment = self.checkbox_alignment_issues()
                    if alignment:issues.append((role,width,path,'checkbox label alignment',alignment))
                    broken_words = self.page.locator("button:visible, a.button:visible, a.panel-action:visible").evaluate_all(r'''buttons => {
                        const split = new Set();
                        for (const button of buttons) {
                            const walker = document.createTreeWalker(button, NodeFilter.SHOW_TEXT);
                            while (walker.nextNode()) {
                                const node = walker.currentNode;
                                for (const match of node.textContent.matchAll(/[A-Za-z]{2,}/g)) {
                                    const range = document.createRange();
                                    range.setStart(node, match.index);
                                    range.setEnd(node, match.index + match[0].length);
                                    const lines = [...range.getClientRects()].filter(r => r.width && r.height);
                                    if (lines.some(r => Math.abs(r.top - lines[0].top) > 1)) split.add(match[0]);
                                }
                            }
                        }
                        return [...split];
                    }''')
                    if broken_words:issues.append((role,width,path,'button label splits inside a word',broken_words))
                    controls = self.page.locator("input:not([type=hidden]), select, textarea, button")
                    candidates = controls.evaluate_all('''controls=>controls.filter(el=>{
                        if (!el.getClientRects().length || el.closest('[aria-hidden=true]') || el.getAttribute('aria-hidden')==='true') return false;
                        const labelled = (el.getAttribute('aria-labelledby') || '').split(' ').some(id=>document.getElementById(id)?.textContent.trim());
                        const label = [...(el.labels || [])].some(l=>l.textContent.trim() || l.getAttribute('aria-label')?.trim() || l.querySelector('img[alt]:not([alt=""])'));
                        return !(labelled || label || el.getAttribute('aria-label')?.trim() || el.title.trim() ||
                            (el.tagName==='BUTTON' && el.textContent.trim()) ||
                            (['submit','reset','button'].includes(el.type) && el.value));
                    }).map(el=>[controls.indexOf(el),el.tagName+':'+(el.name||el.className||el.id)])''')
                    # Django's picker buttons reference an icon title via aria-labelledby.
                    # Check the computed accessible name before reporting a missing label.
                    unnamed = []
                    for index, description in candidates:
                        try:
                            expect(controls.nth(index)).to_have_accessible_name(re.compile(r'\S'), timeout=1000)
                        except AssertionError:
                            unnamed.append(description)
                    if unnamed:issues.append((role,width,path,'unlabelled controls',unnamed))
                    if role != 'public' and not standalone:
                        palette_issues = self.page.evaluate(r"""() => {
                            const root = document.documentElement;
                            const original = root.getAttribute('data-panel-theme');
                            const style = document.createElement('style');
                            style.textContent = '.app * {transition:none!important}';
                            document.head.append(style);
                            const issues = new Set();
                            const actions = 'a,button,summary,input[type=submit],input[type=button],input[type=reset],[role=button]';
                            const candidates = document.querySelectorAll('.app :is(' + actions + ',.panel,.metric,article,[class$="-card"],.account-card,.broker-card,.button,.module,.topbar,dialog,[role=alert],[data-tone],.error,.connection-error,.bill-status,.SELL)');
                            const context = document.createElement('canvas').getContext('2d');
                            const normalize = value => {context.fillStyle=value; return context.fillStyle};
                            try {
                                for (const theme of ['jade','reference']) {
                                    root.dataset.panelTheme = theme;
                                    const tokens = getComputedStyle(root);
                                    const token = name => normalize(tokens.getPropertyValue(name).trim());
                                    if (token('--desk-danger-bg') !== normalize('rgba(240,43,31,.10)'))
                                        issues.add(theme + ' error surfaces must use translucent scarlet');
                                    const allowed = new Set(Array.from(tokens)
                                        .filter(key => key.startsWith('--desk-'))
                                        .map(key => tokens.getPropertyValue(key).trim())
                                        .filter(value => CSS.supports('color', value))
                                        .map(normalize));
                                    for (const el of candidates) {
                                        if (!el.checkVisibility() || !el.getBoundingClientRect().width) continue;
                                        const css = getComputedStyle(el);
                                        const colors = [css.backgroundColor, ...(css.backgroundImage.match(/rgba?\([^)]*\)/g) || [])];
                                        for (const color of colors) {
                                            const [r,g,b,a=1] = color.match(/[0-9.]+/g).map(Number);
                                            if (a > 0.6 && Math.min(r,g,b) >= 238 && Math.max(r,g,b)-Math.min(r,g,b) <= 15)
                                                issues.add(theme + ' ' + el.tagName + '.' + el.className + ' ' + color);
                                            if (a > 0.6 && r >= 175 && g >= 125 && r-g >= 8 && b >= g-18 && b <= r)
                                                issues.add(theme + ' pink or peach fill ' + el.className + ' ' + color);
                                            if (a > 0 && el.matches(actions) && !allowed.has(normalize(color)) && !allowed.has(normalize('rgb('+[r,g,b].join(',')+')')))
                                                issues.add(theme + ' action ' + el.tagName + '.' + el.className + ' ' + color);
                                        }
                                        if (el.matches('.danger,.deletelink,.destructive') && el.matches(actions) &&
                                            ![token('--desk-danger-bg'),token('--desk-danger-hover')].includes(normalize(css.backgroundColor)))
                                            issues.add(theme + ' delete or danger action lacks its scarlet tint: ' + el.className);
                                    }
                                }
                            } finally {
                                if (original === null) root.removeAttribute('data-panel-theme');
                                else root.setAttribute('data-panel-theme',original);
                                style.remove();
                            }
                            return [...issues];
                        }""")
                        if palette_issues:issues.append((role,width,path,'panel palette',palette_issues))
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
                    if width==1440 and path in ('/users/','/subscription/','/profile/','/incidents/','/controllers/close-all/','/controllers/telegram/'):
                        self.assertTrue(any(row['pairs'] for row in rows), (role,path,'expected paired cards'))
                    for href in self.page.locator('.section-links a').evaluate_all('nodes=>nodes.map(n=>n.hash)'):
                        expect(self.page.locator(href)).to_have_count(1)
                    if path=='/packages/?tab=receipts' and width==390:
                        review=self.page.locator('.review-table tbody tr').first
                        expect(review.get_by_role('link',name='Review receipt')).to_be_visible()
                        self.assertEqual(review.locator('td').last.evaluate('e=>getComputedStyle(e).borderRightWidth'),'0px')
                    if script_errors:issues.append((role,width,path,'page script error',list(script_errors)))
                    manifest.append({'role':role,'path':path,'width':width,'image':slug+'.png','title':self.page.title()})
            if role!='public':self.logout()
        (folder/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
        (folder/'issues.json').write_text(json.dumps(issues,indent=2),encoding='utf-8')
        (folder/'card-rows.json').write_text(json.dumps(height_checks,indent=2),encoding='utf-8')
        self.write_screenshot_index(folder,manifest)
        self.assertEqual(issues,[])

    @staticmethod
    def write_screenshot_index(folder,manifest):
        from html import escape
        screens={}
        for shot in manifest:
            screens.setdefault((shot['role'],shot['path']),[]).append(shot)
        roles={'owner':'Owner','alice':'Customer','public':'Public'}
        sizes={1440:'Desktop',768:'Tablet',390:'Mobile'}
        parts=['<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
               '<title>Panel screenshot index</title><style>body{font:1rem/1.5 system-ui;color:#20332c;max-width:80rem;margin:auto;padding:1.5rem}',
               'section{display:grid;gap:1rem;grid-template-columns:repeat(auto-fit,minmax(min(100%,18rem),1fr))}',
               'article{border:1px solid #ccd8d2;border-radius:.8rem;padding:.8rem;min-width:0}img{width:100%;height:9rem;object-fit:cover;object-position:top}',
               'h3{overflow-wrap:anywhere;font-size:1rem;margin:.4rem 0}a{color:#12684f}small{overflow-wrap:anywhere;display:block}</style>',
               '<main><h1>Panel screenshot index</h1><p>Populated test database. Open a screenshot to inspect the full page.</p>']
        for role,label in roles.items():
            parts.append(f'<h2>{label}</h2><section>')
            for (viewer,path),shots in screens.items():
                if viewer!=role:continue
                image=shots[0]
                title=escape(image['title'])
                links=' · '.join(f'<a href="{s["image"]}">{sizes[s["width"]]} ({s["width"]} px)</a>' for s in shots)
                parts.append(f'<article><img loading="lazy" alt="" src="{image["image"]}"><h3>{title}</h3><small>{escape(path)}</small>{links}</article>')
            parts.append('</section>')
        (folder/'index.html').write_text(''.join(parts)+'</main></html>',encoding='utf-8')

    def test_directory_package_edit_and_customer_records_navigation(self):
        from billing.services import issue_invoice, settle_verified_invoice
        def pay():
            invoice = issue_invoice(self.sub.pk)
            settle_verified_invoice(invoice.pk, 'isolated-panel-check', invoice.amount,
                                    invoice.currency, timezone.now())
        self.db(pay)
        self.login('owner')
        self.go('/users/')
        manage = self.page.get_by_role('link', name='Manage packages', exact=True)
        for theme in ('reference', 'jade'):
            self.page.evaluate('theme => document.documentElement.dataset.panelTheme = theme', theme)
            self.page.mouse.move(0, 0)
            expect(manage).to_have_css('background-color', 'rgb(205, 242, 43)')
            manage.hover()
            expect(manage).to_have_css('background-color', 'rgb(222, 251, 112)')
            self.page.mouse.move(0, 0)
            manage.focus()
            self.page.keyboard.press('Shift+Tab')
            self.page.keyboard.press('Tab')
            expect(manage).to_be_focused()
            expect(manage).to_have_css('background-color', 'rgb(222, 251, 112)')
            self.page.keyboard.press('Tab')
        row = self.page.locator('tr').filter(has_text=self.a.email)
        expect(row.get_by_text('Starter', exact=True)).to_be_visible()
        row.get_by_role('link', name='Billing & payments').click()
        expect(self.page.get_by_role('heading', name='Starter', exact=True)).to_be_visible()
        self.assertNotEqual(self.page.locator('.customer-identity h2').evaluate('e=>getComputedStyle(e).color'),
                            self.page.locator('.customer-identity').evaluate('e=>getComputedStyle(e).backgroundColor'))
        self.page.get_by_text('Edit account allowance', exact=True).click()
        self.page.get_by_label('Trading accounts allowed').fill('2')
        self.page.get_by_label('Reason for change').fill('Synthetic second seat')
        self.page.get_by_role('button', name='Save allowance').click()
        expect(self.page.get_by_role('status').filter(has_text='Account allowance saved')).to_be_visible()
        expect(self.page.locator('.customer-identity')).to_contain_text('USDT 50.00 / month')
        expect(self.page.locator('#service-history')).to_contain_text('Account allowance updated')
        self.page.get_by_role('link', name='Trading history', exact=True).click()
        expect(self.page.get_by_role('heading', name='Trades for '+self.a.email)).to_be_visible()
        self.page.get_by_role('button',name='Find a page').click()
        finder = self.page.get_by_role('dialog',name='Find a page')
        finder.get_by_label('Search the panel').fill('Plans & payments')
        finder.get_by_role('link',name='Plans & payments').click()
        self.page.get_by_role('link',name='Edit package').first.click()
        self.page.get_by_label('Monthly price').fill('35')
        self.page.get_by_role('button',name='Save revised package').click()
        row = self.page.locator('.plan-record').filter(has_text='Starter')
        expect(row).to_have_count(1)
        expect(row).to_contain_text('USD 35.00')
        expect(row.get_by_role('link', name='Edit package')).to_have_attribute('href', f'/packages/{self.package.pk}/edit/')

    def test_report_navigation_spacing(self):
        self.login('alice')
        self.go('/trades/')
        nav = self.page.get_by_role('navigation', name='Report type')
        links = nav.get_by_role('link')
        expect(links).to_have_count(3)
        for width in (1440, 768, 390, 320):
            self.page.set_viewport_size({'width': width, 'height': 900})
            for index in range(3):
                links.nth(index).click()
                expect(links.nth(index)).to_have_attribute('aria-current', 'page')
                # Hover lifts the link, so measure its resting layout.
                self.page.mouse.move(0, 0)
                nav.evaluate("el => Promise.all(el.getAnimations({subtree:true}).map(a => a.finished.catch(() => {})))")
                boxes = [link.bounding_box() for link in links.all()]
                for left, right in zip(boxes, boxes[1:]):
                    if abs(left['y'] - right['y']) < 1:
                        gap = right['x'] - left['x'] - left['width']
                    else:
                        gap = right['y'] - left['y'] - left['height']
                    self.assertGreaterEqual(gap, 8, (width, index, 'gap between buttons'))
                # The report guide now sits between the tabs and the first report panel.
                expect(self.page.get_by_role('link', name='How to read a trade report')).to_be_visible()
                panel = self.page.locator('nav[aria-label="Report type"] ~ section.panel').first.bounding_box()
                bottom = max(box['y'] + box['height'] for box in boxes)
                self.assertGreaterEqual(panel['y'] - bottom, 16, (width, index, 'gap before report panel'))
                if index == 0 and width in (1440, 390):
                    folder = Path(__file__).resolve().parents[2] / 'data/product_platform/browser/report-filters'
                    folder.mkdir(parents=True, exist_ok=True)
                    bounds = nav.bounding_box()
                    self.page.screenshot(path=str(folder / f'report-navigation-{width}.png'), clip={
                        'x': bounds['x'], 'y': bounds['y'] - 4, 'width': min(bounds['width'], 640),
                        'height': panel['y'] - bounds['y'] + 68,
                    }, animations='disabled')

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
                expect(self.page.locator('.select2-dropdown:visible')).to_have_css('background-color','rgb(222, 223, 202)')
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
        self.page.get_by_role('button',name='Ivory & gunmetal',exact=True).click()
        self.assertEqual(self.page.locator('.sidebar').evaluate('(e)=>getComputedStyle(e).backgroundColor'),'rgb(18, 20, 23)')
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
            self.login('owner');self.go('/controllers/hosts/gateway/')
            self.page.get_by_role('button',name='Create local HTTPS certificate',exact=True).click()
            expect(self.page.get_by_text('Certificate configured until',exact=False)).to_be_visible()
            self.page.get_by_text('Gateway commands',exact=True).click()
            expect(self.page.get_by_text('product_gateway_tls serve',exact=False)).to_be_visible()
            self.assertEqual(self.db(lambda:AccountRuntimeControl.objects.filter(desired='running').count()),0)
            self.logout();self.login();self.assertEqual(self.go('/controllers/hosts/').status,403)

    def test_setup_centre_navigation_and_responsive_account_steps(self):
        self.login('owner');self.go('/controllers/')
        self.page.locator('main').get_by_role('link',name='Account setup centre',exact=True).click()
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
        expect(modal.get_by_role('button',name='Add broker',exact=True)).to_be_visible()
        self.assertEqual(self.page.url,url)
        for width in (1440,768,390):
            self.page.set_viewport_size({'width':width,'height':900})
            self.assertTrue(modal.evaluate('e=>e.scrollWidth<=e.clientWidth+1'))
            folder=Path(__file__).resolve().parents[2]/'data/product_platform/browser/account-onboarding'
            folder.mkdir(parents=True,exist_ok=True)
            self.page.screenshot(path=str(folder/f'broker-names-{width}.png'),animations='disabled')
        modal.get_by_role('button',name='Add broker',exact=True).click()
        editor=self.page.get_by_role('dialog',name='Add broker',exact=True)
        editor.get_by_label('Broker name',exact=True).fill('Browser Broker')
        editor.get_by_role('button',name='Save broker',exact=True).click()
        expect(modal.locator('tbody')).to_contain_text('Browser Broker')
        expect(modal.locator('.broker-feedback')).to_contain_text('Broker saved')
        broker_row=modal.get_by_role('row').filter(has_text='Browser Broker')
        broker_row.get_by_role('button',name='Edit availability').click()
        availability=self.page.get_by_role('dialog',name='Edit broker availability')
        expect(availability.get_by_label('Broker name',exact=True)).not_to_be_editable()
        availability.get_by_label('Active in catalogue').uncheck()
        availability.get_by_role('button',name='Save broker').click()
        expect(availability).to_be_hidden()
        self.assertFalse(self.db(lambda:Broker.objects.get(name='Browser Broker').active))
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
        with patch('trading.exness_report.lookup_fingerprint', return_value=uuid.uuid4()), \
                patch('operations.account_onboarding.connect_registered',return_value={'status':'LIVE_LOGIN_VERIFIED'}) as connect, \
                patch('trading.partner_verification.check',return_value='verified'):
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
            expect(form.get_by_role('alert')).to_contain_text('Check the report permission')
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
            if width == 390:
                from trading.exness_report import ReportUnavailable
                # Before MT5 proves ownership, a conflict must not disclose another
                # customer's debts. Closing the dialog allows a corrected retry.
                for report, title in ((claim.client_uid, 'Exness profile already registered'),
                                      (ReportUnavailable(), 'Verification could not be completed')):
                    with patch('trading.exness_report.lookup_fingerprint', side_effect=[report]), \
                            patch('operations.account_onboarding.connect_registered') as connect:
                        with self.page.expect_response('**/accounts/new/', timeout=30000):
                            modal.get_by_role('button', name='Connect account').click()
                        refusal = self.page.get_by_role('dialog', name=title)
                        expect(refusal).to_contain_text('No account was added')
                        expect(refusal).not_to_contain_text('outstanding payment')
                        if report == claim.client_uid:
                            expect(refusal.locator('strong')).to_contain_text('already linked')
                            expect(refusal.get_by_role('link', name='Recover access')).to_have_attribute('href', '/forgot-password/')
                            self.page.screenshot(path=str(folder/'registration-profile.png'), animations='disabled')
                        connect.assert_not_called()
                        refusal.get_by_role('button', name='Close').click()
                        expect(modal.get_by_label('MT5 password',exact=True)).to_have_value('')
                        self.assertEqual(self.db(lambda: TradingAccount.objects.filter(owner=self.a).count()), 1)
                        modal.get_by_label('MT5 password',exact=True).fill('fixture')
            with patch('operations.account_onboarding.connect_registered',side_effect=authenticate), \
                    patch('trading.exness_report.lookup_fingerprint',return_value=uuid.uuid4()), \
                    patch('trading.exness_report.lookup',return_value=claim.client_uid):
                modal.get_by_role('button',name='Connect account').click()
                alert = modal.get_by_role('alert')
                feedback = self.page.locator('dialog.th-feedback')
                expect(feedback).to_contain_text('outstanding payment')
                feedback.get_by_role('button', name='Close').click()
                expect(alert).to_contain_text('Account registration blocked.')
                expect(alert).to_contain_text('outstanding payment')
                self.page.screenshot(path=str(folder/f'debt-block-{width}.png'),animations='disabled')
                expect(alert).to_be_in_viewport(ratio=1)
            self.assertEqual(self.page.evaluate('window.registrationPageMarker'),1)
            expect(modal.get_by_label('MT5 password',exact=True)).to_have_value('')
            expect(modal.get_by_role('link',name='Open connection details')).to_have_count(0)
            self.assertEqual(self.db(lambda: TradingAccount.objects.filter(owner=self.a).count()),1)

    def test_remote_registration_follows_login_and_partner_until_closed(self):
        from unittest.mock import patch
        from operations.models import BrokerEnrollment, WorkerHost
        from worker_gateway.models import HostConnection, Worker

        def prepare():
            Subscription.objects.filter(pk=self.sub.pk).update(slots=2,
                paid_through=timezone.now()+timedelta(days=7), trial_end=None)
            host = WorkerHost.objects.create(name='registration-pc2', mode='mt5_readonly', heartbeat_at=timezone.now())
            HostConnection.objects.create(host=host, worker=Worker.objects.create(label=host.name))
            return host
        host = self.db(prepare)

        def deferred(actor, account_id, login, password):
            # Immediate assignment has no PendingAccountSetup. The remote check
            # starts after the registration response and may need a retry.
            BrokerEnrollment.objects.create(account_id=account_id, host=host, protected_secret=b'fixture')
            return {'status':'REMOTE_VERIFICATION_PENDING'}

        self.login()
        self.go('/accounts/')
        self.page.evaluate('window.accountMarker=42')
        self.page.get_by_role('link', name='Add account').click()
        modal = self.page.get_by_role('dialog', name='Add an MT5 account')
        modal.get_by_text('Real', exact=True).click()
        for label, value in [('Account label','Remote account'), ('MT5 server','Exness-Real'),
                             ('MT5 login','223'), ('MT5 password','fixture')]:
            modal.get_by_label(label, exact=True).fill(value)
        with patch('trading.exness_report.lookup_fingerprint', return_value=uuid.uuid4()), \
                patch('operations.account_onboarding.connect_registered', side_effect=deferred) as connect:
            modal.get_by_role('button', name='Connect account').click()
            receipt = modal.locator('[data-registration-feedback]')
            card = self.page.locator('.broker-card').filter(has_text='Remote account')

            def same_status(label):
                expect(receipt.locator('h3')).to_have_text(label, timeout=10000)
                expect(card.locator('[data-login-status]')).to_have_text(label, timeout=10000)
                expect(receipt).not_to_contain_text('MT5 login unverified')

            same_status('MT5 login verification pending')
            pk = self.db(lambda: BrokerEnrollment.objects.get(host=host).pk)
            self.db(lambda: BrokerEnrollment.objects.filter(pk=pk).update(code='LIVE_LOGIN_CHECKING',
                token=uuid.uuid4(), lease_until=timezone.now()+timedelta(minutes=1)))
            same_status('Verifying MT5 login')
            self.db(lambda: BrokerEnrollment.objects.filter(pk=pk).update(code='ENROLLMENT_CHECK_FAILED',
                token=None, lease_until=None, next_attempt_at=timezone.now()+timedelta(seconds=10)))
            same_status('MT5 connection retry scheduled')

            def verified():
                account = TradingAccount.objects.get(pk=pk)
                account.identity_fingerprint = account.pending_fingerprint
                account.save(update_fields=['identity_fingerprint'])
                BrokerEnrollment.objects.filter(pk=pk).update(code='LIVE_LOGIN_VERIFIED',
                    verified_at=timezone.now(), next_attempt_at=None,
                    capabilities={'broker_trading_allowed':False, 'trade_allowed':False, 'trade_expert':True})
            self.db(verified)
            same_status('Real MT5 login verified')
            expect(receipt).to_contain_text('Pending partner verification')
            self.db(lambda: TradingAccount.objects.filter(pk=pk).update(partner_status='verified',
                partner_checked_at=timezone.now()))
            expect(receipt).to_contain_text('Exness partner verified', timeout=10000)
            expect(card).to_contain_text('Exness partner verified')
            expect(receipt).to_contain_text('Account trading is disabled in MT5')
            expect(card.locator('[data-account-automation] button')).to_be_hidden()
            expect(receipt.get_by_role('link', name='View connected account')).to_be_visible()
            same_status('Real MT5 login verified')
            connect.assert_called_once()
        self.assertEqual(self.page.evaluate('window.accountMarker'), 42)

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
        guide = modal.get_by_role('link', name='How to link your Exness account')
        for width in (390, 1440):
            self.page.set_viewport_size({'width':width,'height':900})
            expect(guide).to_be_visible()
            expect(guide).to_have_attribute('href', '/exness-partner/')
            expect(guide).to_have_css('background-color', 'rgb(205, 242, 43)')
            expect(guide.locator('..')).to_have_css('background-color', 'rgb(32, 35, 38)')
            self.assertLessEqual(guide.bounding_box()['y'] + guide.bounding_box()['height'],
                                 modal.get_by_label('MT5 password',exact=True).bounding_box()['y'])
        self.page.set_viewport_size({'width':390,'height':844})
        for label, value in [('Account label','Partner report test'), ('MT5 server','Exness-Real'),
                             ('MT5 login','223',), ('MT5 password','fixture')]:
            modal.get_by_label(label, exact=True).fill(value)
        with patch('trading.exness_report.lookup_fingerprint', return_value=None), \
                patch('operations.account_onboarding.connect_registered') as connect:
            modal.get_by_role('button', name='Connect account').click()
            rejection = self.page.get_by_role('dialog', name='Exness partner affiliation required')
            expect(rejection.locator('strong')).to_contain_text('does not appear')
            self.page.screenshot(path=str(Path(__file__).resolve().parents[2] /
                'data/product_platform/browser/registration-refused.png'), animations='disabled')
            expect(rejection.get_by_role('link')).to_have_attribute('href', '/exness-partner/')
            connect.assert_not_called()
            rejection.get_by_role('button', name='Close').click()
            expect(modal.get_by_label('MT5 password', exact=True)).to_have_value('')
            modal.get_by_label('MT5 password', exact=True).fill('fixture')
        with patch('trading.exness_report.lookup_fingerprint', return_value=uuid.uuid4()), \
                patch('operations.account_onboarding.connect_registered', side_effect=login_succeeded), \
                patch('trading.exness_report.lookup', return_value=None) as lookup:
            with self.page.expect_response('**/accounts/new/', timeout=30000) as registration:
                modal.get_by_role('button', name='Connect account').click()
            self.assertTrue(registration.value.ok)
            alert = modal.get_by_role('alert')
            expect(alert).to_contain_text('Exness partner link required')
            expect(alert).to_contain_text('Trading is blocked')
            expect(alert.get_by_role('link', name='Link my Exness account')).to_have_attribute('href', '/exness-partner/')
            lookup.assert_called_once()
        expect(self.page.locator('[data-account-usage] dd')).to_have_text(['2', '0'])
        expect(modal.get_by_role('button', name='Connect account')).to_have_count(0)
        title = alert.get_by_role('heading', name='Exness partner link required')
        detail = alert.locator('p')
        guide = alert.get_by_role('link', name='Link my Exness account')
        connection = alert.get_by_role('link', name='Open connection details')
        expect(guide).to_be_focused()
        for width in (320, 390, 1440):
            self.page.set_viewport_size({'width': width, 'height': 850})
            heading_box, body_box, guide_box, connection_box = [
                element.bounding_box() for element in (title, detail, guide, connection)]
            self.assertGreaterEqual(body_box['y'], heading_box['y'] + heading_box['height'])
            content_width = alert.evaluate("""el => {
                const style = getComputedStyle(el);
                return el.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
            }""")
            self.assertAlmostEqual(body_box['width'], content_width, delta=1)
            self.assertGreaterEqual(guide_box['y'], body_box['y'] + body_box['height'])
            self.assertGreaterEqual(connection_box['y'], body_box['y'] + body_box['height'])
            if width <= 390:
                self.assertGreaterEqual(connection_box['y'], guide_box['y'] + guide_box['height'])
            for link in (guide, connection):
                lines = link.evaluate("""el => {
                    const text = document.createRange();
                    text.selectNodeContents(el);
                    return new Set(Array.from(text.getClientRects(), rect => Math.round(rect.top))).size;
                }""")
                self.assertEqual(lines, 1)
        modal.get_by_role('link', name='Open connection details').click()
        expect(self.page.locator('#partner-check')).to_contain_text('We will check again automatically')
        expect(self.page.get_by_role('button', name='Activate trading')).to_be_disabled()
        from uuid import uuid4
        with patch('trading.exness_report.lookup', return_value=uuid4()) as lookup:
            form = self.page.locator('#partner-check [data-partner-recheck]')
            self.page.evaluate('window.sameCheckPage = true')
            button = form.get_by_role('button', name='Recheck Exness affiliation')
            button.click()
            expect(form.locator('.check-feedback.is-open')).to_contain_text('Exness partner link required')
            expect(form.locator('.check-feedback-body')).to_have_css('background-color', 'rgba(240, 43, 31, 0.1)')
            self.assertTrue(button.evaluate("el => el.previousElementSibling.matches('.check-feedback.is-open')"))
            for width in (390, 1440):
                self.page.set_viewport_size({'width': width, 'height': 900})
                expect(form.locator('.check-feedback')).to_have_css('opacity', '1')
                self.assertTrue(button.evaluate("""el => {
                    const box = el.previousElementSibling.getBoundingClientRect();
                    const button = el.getBoundingClientRect();
                    return box.height > 0 && box.bottom <= button.top + 1 && box.left <= button.left + 1;
                }"""))
            self.assertTrue(self.page.evaluate('window.sameCheckPage'))
            form.get_by_role('button', name='Dismiss check result').click()
            expect(form.locator('.check-feedback')).to_have_css('opacity', '0')
            lookup.assert_not_called()  # The initial submission just fetched the report.
            self.db(lambda: TradingAccount.objects.filter(label='Partner report test').update(
                partner_checked_at=timezone.now()-timedelta(minutes=1)))
            self.go('/accounts/')
            card = self.page.locator('.broker-card').filter(has_text='Partner report test')
            card.get_by_role('button', name='Recheck Exness affiliation').click()
            expect(card.locator('.check-feedback.is-open')).to_contain_text('Exness partner verified')
            expect(card.locator('[data-affiliation-verified]')).to_be_visible()
            expect(card.get_by_role('button', name='Activate trading')).to_be_enabled()
            lookup.assert_called_once()

    @override_settings(LOCAL_MT5_NODE='fixture-partner')
    def test_customer_partner_check_unlocks_activation_on_same_page(self):
        from uuid import uuid4
        from unittest.mock import patch
        from operations.models import WorkerHost, BrokerEnrollment
        import tempfile
        from operations.fleet import enqueue, register_host
        from operations.provisioning import import_template, prepare as prepare_terminal
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(override_settings(PROVISIONING_ROOT=Path(folder)/'private'))
        terminal = Path(folder)/'terminal64.exe'
        terminal.write_bytes(b'MZ' + b'fixture'*100)
        def prepare():
            TradingAccount.objects.filter(pk=self.account.pk).update(broker='Exness', server='Exness-Real',
                environment='live', identity_fingerprint='4'*64, partner_status='pending')
            self.account.refresh_from_db()
            enqueue(self.account)
            host = register_host('fixture-partner', 'mt5_readonly', 1, 1)
            host.heartbeat_at = timezone.now()
            host.save(update_fields=['heartbeat_at'])
            template = import_template(self.owner, host.pk, self.account.broker, terminal)
            prepare_terminal(self.owner, self.account.pk, template.pk)
            BrokerEnrollment.objects.create(account=self.account, host=host, code='LIVE_LOGIN_VERIFIED',
                verified_at=timezone.now(), protected_secret=b'fixture',
                capabilities={'currency':'USD', 'hedging':True, 'tradable_gold_symbols':['XAUUSDm']})
        self.db(prepare)
        self.login(); self.go('/accounts/')
        card=self.page.locator('.broker-card').filter(has_text=self.account.label)
        expect(card.get_by_role('button', name='Activate trading')).to_be_disabled()
        expect(card.get_by_role('link', name='Review partner verification')).to_have_count(0)
        # Hold the first real status snapshot while partner verification completes.
        # The next requested refresh must fetch the new decision.
        self.page.add_init_script("""{
            const fetchOriginal=window.fetch.bind(window);
            let first=true;
            window.fetch=async (...args) => {
                const result=await fetchOriginal(...args);
                if(first && new URL(result.url).pathname==='/accounts/activity/') {
                    first=false;
                    await new Promise(resolve=>{window.releasePartnerRead=resolve;});
                }
                return result;
            };
        }""")
        card.get_by_role('link', name='View connection').click()
        self.page.wait_for_function("typeof window.releasePartnerRead === 'function'")
        expect(self.page.get_by_role('button', name='Retry partner check')).to_have_count(0)
        from trading.partner_verification import retry_due_partner_check
        def retry():
            retry_due_partner_check(WorkerHost.objects.get(name='fixture-partner'))
        with patch('trading.exness_report.lookup', return_value=None):
            self.db(retry)
        self.page.evaluate("""() => {
            const next=refreshAutomationCards();
            window.releasePartnerRead();
            return next;
        }""")
        for width in (390, 768, 1440):
            self.page.set_viewport_size({'width':width,'height':900})
            expect(self.page.locator('#partner-check')).to_contain_text('Exness partner link required')
            expect(self.page.get_by_role('button', name='Activate trading')).to_be_disabled()
            self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
            blocker = self.page.locator('#partner-check')
            expect(blocker.get_by_role('link', name='How to link your Exness account')).to_be_visible()
            expect(self.page.get_by_role('heading', name='Real MT5 login verified')).to_have_count(1)
            self.assertLessEqual(blocker.bounding_box()['y'] + blocker.bounding_box()['height'],
                                 self.page.locator('.connection-task').bounding_box()['y'])
            folder = Path(__file__).resolve().parents[2]/'data/product_platform/browser/account-onboarding'
            folder.mkdir(parents=True, exist_ok=True)
            self.page.evaluate('window.scrollTo(0, 0)')
            self.page.screenshot(path=str(folder/f'partner-connection-{width}.png'), animations='disabled')

        capabilities = self.page.locator('.contract-specs')
        expect(capabilities.locator('dl')).to_be_hidden()
        capabilities.locator('summary').click()
        expect(capabilities.locator('dl')).to_contain_text('XAUUSDm')
        self.db(lambda: TradingAccount.objects.filter(pk=self.account.pk).update(partner_checked_at=None))
        with patch('trading.exness_report.lookup', return_value=uuid4()):
            self.db(retry)
            self.page.evaluate('refreshAutomationCards()')
            expect(self.page.locator('#partner-check')).to_contain_text('Exness partner verified')
        expect(self.page.get_by_role('button', name='Activate trading')).to_be_enabled()

    def test_remote_worker_invitation_and_revocation_stay_in_machine_form(self):
        from operations.models import WorkerHost
        self.db(lambda:WorkerHost.objects.create(name='remote-browser-check',display_name='Remote worker test',
                                                mode='mt5_readonly',capacity=1,concurrency=1))
        self.login('owner')
        self.go('/controllers/hosts/pairing/')
        worker=self.page.locator('#remote-workers section').filter(has_text='Remote worker test')
        worker.get_by_text('Manual invitation and access controls').click()
        form=worker.locator('form').filter(has_text='Create enrollment invitation')
        self.page.evaluate('window.remoteHostPage=true')
        form.get_by_role('button',name='Create enrollment invitation').click()
        expect(form.get_by_role('status')).to_contain_text('within 10 minutes')
        expect(form.get_by_label('One-time worker invitation')).to_be_visible()
        self.page.once('dialog',lambda dialog:dialog.accept())
        form.get_by_role('button',name='Revoke worker access').click()
        expect(form.get_by_role('status')).to_contain_text('access revoked')
        expect(form.get_by_label('One-time worker invitation')).to_have_count(0)
        self.assertTrue(self.page.evaluate('window.remoteHostPage'))

    def test_cleanup_hold_and_automatic_release_on_terminal_limits(self):
        from django.urls import reverse
        from operations.fleet import register_host
        from operations.models import BrokerTerminalTemplate, TerminalCleanup, TerminalSlot
        from operations.provisioning import account_path
        from operations.remote_hosts import sync
        from worker_gateway.models import HostConnection, Worker
        import json

        account = uuid.uuid4()
        def seed():
            host = register_host('pc2','mt5_readonly',1,1)
            worker = Worker.objects.create(label=host.name)
            HostConnection.objects.create(host=host,worker=worker)
            host.heartbeat_at = timezone.now()
            host.save(update_fields=['heartbeat_at'])
            BrokerTerminalTemplate.objects.create(host=host,broker='*',size=120,actor=self.owner)
            slot = TerminalSlot.objects.create(host=host, name='account-'+str(account), enabled=False,
                                               terminal_path=str(account_path(host.pk,account)))
            TerminalCleanup.objects.create(account_id=account, slot=slot, owner=self.owner,
                label='Removed real account', retry_at=timezone.now()-timedelta(minutes=3))
            return host.pk, worker.pk, str(slot.pk)
        host, worker, slot = self.db(seed)
        def post(action, **data):
            return self.db(lambda: sync(host, worker, json.dumps(dict(
                action=action,account=str(account),slot=slot,**data)).encode()))

        self.login('owner')
        limits = reverse('host-setup')+'?machine=pc2'
        self.go(limits)
        row = self.page.locator('tr[data-machine="pc2"]')
        for width in (1440,390):
            self.page.set_viewport_size({'width':width,'height':900})
            expect(row.locator('.machine-capacity')).to_have_text('0/1')
            expect(row.locator('[data-machine-limit]')).to_have_text('1')
            expect(row.locator('[data-label="Reserved"]')).to_have_text('0')
            expect(row.locator('[data-slot-count="available"]')).to_have_text('0')
            expect(row.locator('[data-bookings-unavailable]')).to_be_hidden()
            expect(row.locator('[data-cleanup-overdue]')).to_be_visible()
            expect(row.locator('.slot-meter')).to_have_attribute('value','0')
        row.get_by_role('link',name='1 awaiting cleanup').click()
        expect(self.page.locator('.page-heading')).to_contain_text('No free slots · awaiting cleanup')
        expect(self.page.locator('#terminal-cleanup')).to_contain_text('hasn’t reported its version')
        self.page.get_by_role('link',name='View affected terminals').click()
        expect(self.page.locator('#terminal-slots')).to_contain_text('Removed real account')
        expect(self.page.locator('#terminal-slots')).to_contain_text('Waiting for the worker to start cleanup')
        self.go(reverse('hosting-server',args=[host])+'?q=Removed')
        expect(self.page.locator('tbody')).to_contain_text('Removed real account')
        claim = post('claim_cleanup')['claim']
        self.go(limits)
        expect(row.locator('[data-cleanup-overdue]')).to_be_hidden()
        self.page.evaluate('window.sameDocument = true')
        row.get_by_text('Edit terminal limit', exact=True).click()
        editor = self.page.get_by_role('dialog')
        editor.get_by_label('Maximum terminal slots').fill('4')
        self.assertEqual(post('confirm_cleanup',claim=claim)['status'], 'REMOVED')
        expect(row.locator('[data-cleanup-hold]')).to_be_hidden(timeout=12000)
        expect(row.locator('[data-slot-count="available"]')).to_have_text('1')
        expect(row.locator('.machine-capacity')).to_have_text('0/1')
        expect(editor.get_by_label('Maximum terminal slots')).to_have_value('4')
        self.assertTrue(self.page.evaluate('window.sameDocument'))

    def test_windows_host_setup_browser_and_unchanged_limits(self):
        from operations.models import WorkerHost
        from django.urls import reverse
        self.login('owner');self.go('/controllers/')
        self.go(reverse('host-setup'))
        for width in (1440,390):
            self.page.set_viewport_size({'width':width,'height':900})
            gap = self.page.locator('.hosting-shortcuts').evaluate('el=>el.parentElement.querySelector("section.panel").getBoundingClientRect().top-el.getBoundingClientRect().bottom')
            self.assertGreaterEqual(gap,16)
        self.page.set_viewport_size({'width':1440,'height':900})
        self.go('/controllers/')
        self.page.get_by_role('link',name='Manage Windows hosting',exact=True).click()
        self.go('/accounts/')
        self.page.locator('main').get_by_role('link',name='Windows terminal slots',exact=True).click()
        expect(self.page.locator('#terminal-slots')).to_contain_text('Windows process')
        self.go('/controllers/hosts/register/')
        machines = self.page.get_by_role('table').filter(has_text='Concurrent checks')
        self.page.get_by_label('Machine identifier',exact=True).fill('test-node')
        self.page.get_by_label('Display name',exact=True).fill('Test Windows computer')
        self.page.get_by_role('button',name='Register machine',exact=True).click()
        expect(machines).to_contain_text('Test Windows computer')
        machine_row=machines.get_by_role('row').filter(has_text='Test Windows computer')
        self.page.evaluate('window.machineEditorMarker=true')
        for width in (1440,768,390):
            self.page.set_viewport_size({'width':width,'height':900})
            height=machine_row.bounding_box()['height']
            trigger=machine_row.get_by_role('button',name='Edit terminal limit')
            self.assertTrue(machines.evaluate('table => {const box=table.closest(".table-scroll");return box.scrollWidth<=box.clientWidth+1}'))
            trigger.click()
            editor=self.page.get_by_role('dialog',name='Edit terminal limit')
            expect(editor).to_be_visible()
            expect(editor.get_by_label('Maximum terminal slots')).to_be_focused()
            self.assertAlmostEqual(machine_row.bounding_box()['height'],height,delta=1)
            folder=Path(__file__).resolve().parents[2]/'data/product_platform/browser'
            folder.mkdir(parents=True,exist_ok=True)
            self.page.screenshot(path=str(folder/f'windows-slot-editor-{width}.png'),animations='disabled')
            self.page.keyboard.press('Escape')
            expect(trigger).to_be_focused()
        self.page.get_by_role('button',name='Edit display name',exact=True).click()
        self.page.get_by_label('Machine display name',exact=True).fill('Renamed computer')
        self.page.get_by_role('button',name='Save machine name',exact=True).click()
        expect(machines).to_contain_text('Renamed computer')
        self.assertTrue(self.page.evaluate('window.machineEditorMarker'))
        self.assertEqual(self.db(lambda:WorkerHost.objects.get(name='test-node').capacity),1)
        self.page.get_by_text('Edit terminal limit',exact=True).click()
        editor=self.page.get_by_role('dialog',name='Edit terminal limit')
        previous=editor.locator('input[name=previous]')
        previous.evaluate("field => field.value='2'")
        editor.get_by_label('Maximum terminal slots').fill('6')
        editor.get_by_role('button',name='Save terminal limit').click()
        expect(editor.get_by_role('alert')).to_contain_text('Refresh before saving')
        expect(machines.locator('.machine-capacity')).to_have_text('0/1')
        self.assertEqual(self.db(lambda:WorkerHost.objects.get(name='test-node').capacity),1)
        previous.evaluate("field => field.value='1'")
        editor.get_by_role('button',name='Save terminal limit').click()
        expect(self.page.get_by_role('status').filter(has_text='6 terminal slots')).to_be_visible()
        expect(machines.locator('[data-machine-limit]')).to_have_text('6')
        expect(machines.locator('.machine-capacity')).to_have_text('0/6')
        expect(machines.locator('.slot-meter')).to_have_attribute('max', '6')
        self.assertTrue(self.page.evaluate('window.machineEditorMarker'))
        self.assertEqual(self.db(lambda:WorkerHost.objects.get(name='test-node').capacity),6)
        from operations.models import ParkedTerminal, TerminalSlot
        def add_released_slot():
            slot = TerminalSlot.objects.create(host=WorkerHost.objects.get(name='test-node'),name='qa-private',
                                              terminal_path='C:/fixture/terminal64.exe',enabled=False)
            ParkedTerminal.objects.create(slot=slot,was_enabled=True)
        self.db(add_released_slot)
        self.page.get_by_role('link',name='View terminal inventory',exact=True).click()
        expect(self.page.locator('#terminal-slots')).to_contain_text('Released')
        for width in (390,768,1440):
            self.page.set_viewport_size({'width':width,'height':900})
            self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
        self.logout();self.login();self.assertEqual(self.go('/controllers/hosts/').status,403)

    def test_navigation_feedback_respects_browser_controls(self):
        self.login('owner')
        self.go('/overview/')
        progress = self.page.locator('.navigation-progress')
        expect(progress).to_be_hidden()
        expect(self.page.locator('script[src*="select2.full"]')).to_have_count(0)
        self.page.locator('main').evaluate("""node => {
            node.insertAdjacentHTML('afterbegin', '<a id="anchor" href="#content">Jump</a>');
        }""")
        self.page.locator('#anchor').click()
        expect(progress).to_be_hidden()
        # Observe feedback during the click, before the next document commits.
        self.page.evaluate("""() => {
            window.addEventListener('click', () => {
                sessionStorage.setItem('showed-progress',
                    String(!document.querySelector('.navigation-progress').hidden));
            }, {once:true});
        }""")
        self.page.locator('#panel-navigation a[href="/accounts/"]').first.click()
        expect(self.page).to_have_url(self.live_server_url+'/accounts/')
        self.assertEqual(self.page.evaluate("sessionStorage.getItem('showed-progress')"), 'true')
        expect(progress).to_be_hidden()
        self.page.go_back()
        expect(progress).to_be_hidden()

    def test_page_finder_layout_and_keyboard_navigation(self):
        self.login('owner')
        self.go('/controllers/hosts/')
        launch = self.page.get_by_role('button', name='Find a page')
        finder = self.page.get_by_role('dialog', name='Find a page')
        search = finder.get_by_label('Search the panel')
        results = finder.locator('.finder-results')
        folder = Path(__file__).resolve().parents[2] / 'data/product_platform/browser'
        folder.mkdir(parents=True, exist_ok=True)
        for width, height in ((1440, 900), (390, 780), (720, 350)):
            self.page.set_viewport_size({'width':width, 'height':height})
            launch.click()
            expect(search).to_be_focused()
            expect(search).to_have_value('')
            expect(finder.get_by_role('button', name='Your machines')).to_be_in_viewport()
            expect(finder.locator('[aria-current="page"]')).to_contain_text('Windows terminal limits')
            self.page.screenshot(path=str(folder / f'page-finder-{width}.png'), animations='disabled')
            self.assertTrue(finder.evaluate('el => el.scrollWidth === el.clientWidth && el.scrollHeight === el.clientHeight'))
            self.assertTrue(results.evaluate('el => el.scrollWidth === el.clientWidth && el.scrollHeight > el.clientHeight'))
            top = search.bounding_box()['y']
            search.press('ArrowUp')
            last = finder.get_by_role('link', name='Trading history')
            expect(last).to_be_focused()
            expect(last).to_be_in_viewport()
            self.assertGreater(results.evaluate('el => el.scrollTop'), 0)
            last.press('ArrowDown')
            expect(search).to_be_focused()
            search.fill('no such destination')
            expect(finder.get_by_role('status')).to_contain_text('No matching pages')
            expect(finder.get_by_role('heading', level=3)).to_have_count(0)
            self.assertAlmostEqual(search.bounding_box()['y'], top, delta=1)
            search.fill('terminal')
            expect(finder.get_by_role('heading', name='Windows hosting')).to_be_visible()
            expect(finder.get_by_role('heading', name='On this page')).to_have_count(0)
            search.press('ArrowDown')
            expect(finder.get_by_role('link', name='Windows terminal limits')).to_be_focused()
            self.page.keyboard.press('Escape')
            expect(launch).to_be_focused()
        launch.click()
        search.fill('Your machines')
        search.press('Enter')
        expect(self.page.get_by_role('heading', name='Your machines')).to_be_focused()
        expect(finder).to_be_hidden()
        self.page.set_viewport_size({'width':1280, 'height':800})
        self.go('/admin/')
        launch.click()
        search.fill('Windows hosting')
        expect(finder.get_by_role('link', name='Worker pairing')).to_be_visible()
        expect(finder.get_by_role('link', name='Accounts', exact=True)).to_have_count(0)
        search.press('Escape')
        expect(finder).to_be_hidden()

    def test_page_finder_customer_destinations_and_appearance(self):
        self.login('alice')
        self.page.get_by_label('Appearance', exact=True).click()
        self.page.get_by_role('button', name='Reference lime').click()
        launch = self.page.get_by_role('button', name='Find a page')
        finder = self.page.get_by_role('dialog', name='Find a page')
        launch.click()
        expect(finder.locator('header')).to_have_css('background-color', 'rgb(47, 51, 55)')
        expect(finder.get_by_role('link', name='Sign-in security')).to_have_attribute('href', '/profile/security/')
        expect(finder.locator('a[href^="/controllers/"]')).to_have_count(0)
        expect(finder.get_by_role('link', name='Package catalogue')).to_have_count(0)
        finder.get_by_role('button', name='Close page finder').click()
        expect(launch).to_be_focused()
        launch.click()
        search = finder.get_by_label('Search the panel')
        search.fill('trading history')
        search.press('Enter')
        expect(self.page).to_have_url(self.live_server_url + '/trades/?kind=trade')

    def test_owner_dialog_and_actions_animate_without_a_motion_setting(self):
        self.login('owner')
        self.page.emulate_media(reduced_motion='reduce')
        self.go('/overview/')
        self.page.get_by_label('Appearance', exact=True).click()
        expect(self.page.get_by_label('Always use smooth transitions')).to_have_count(0)
        self.page.get_by_label('Appearance', exact=True).click()
        action = self.page.locator('.overview-primary')
        action.hover()
        self.assertIn('box-shadow', action.evaluate('el => getComputedStyle(el).transitionProperty'))
        self.page.locator('[data-find-pages]').click()
        finder = self.page.locator('#page-finder')
        expect(finder).to_be_visible()
        expect(finder).to_have_css('opacity', '1')
        self.assertIn('opacity', finder.evaluate("el => getComputedStyle(el).transitionProperty"))
        self.page.keyboard.press('Escape')
        expect(finder).to_be_hidden()

    def test_tradehum_favicon_across_public_panel_and_maintenance(self):
        icon_path = '/static/portal/public/tradehum-favicon.svg'
        for role, paths in (
            ('owner', ('/', '/overview/', '/admin/', f'/admin/accounts/user/{self.a.pk}/change/')),
            ('alice', ('/accounts/', '/billing/offers/')),
        ):
            self.login(role)
            for path in paths:
                with self.subTest(role=role, path=path):
                    response = self.go(path)
                    self.assertEqual(response.status, 200)
                    self.assertEqual(self.page.url, self.live_server_url + path)
                    self.assertIn('TradeHum', self.page.title())
                    self.assertNotIn('SignalDesk', self.page.title())
                    expect(self.page.locator('body')).not_to_contain_text('SignalDesk')
                    icon = self.page.locator('head link[rel~="icon"]')
                    expect(icon).to_have_count(1)
                    expect(icon).to_have_attribute('href', icon_path)
            self.logout()
        asset = self.page.request.get(self.live_server_url + icon_path)
        self.assertEqual(asset.status, 200)
        self.assertEqual(asset.headers['content-type'].split(';')[0], 'image/svg+xml')

    def test_shared_tradehum_navigation_brand_and_type(self):
        for role in ('owner', 'alice'):
            self.login(role)
            for path in ('/overview/', '/billing/offers/', '/accounts/'):
                self.assertEqual(self.go(path).status, 200)
                if path == '/overview/':
                    hero = self.page.locator('.overview-hero')
                    expect(hero.get_by_role('heading', name='Overview')).to_be_visible()
                    expect(hero.get_by_role('link', name='Manage accounts')).to_have_attribute('href', '/accounts/')
                    expect(self.page.locator('main')).not_to_contain_text('SIGNALDESK / CONTROL ROOM')
                    if role == 'owner':
                        folder = Path(__file__).resolve().parents[2] / 'data/product_platform/browser/reference-panel'
                        folder.mkdir(parents=True, exist_ok=True)
                        for width in (390, 1440):
                            self.page.set_viewport_size({'width':width, 'height':900})
                            self.assertLessEqual(self.page.evaluate('document.documentElement.scrollWidth'), width)
                            self.page.screenshot(path=str(folder / f'owner-overview-preview-{width}.png'), animations='disabled')
                sidebar = self.page.locator('.sidebar')
                expect(sidebar.get_by_role('img', name='TradeHum')).to_be_visible()
                expect(sidebar).to_have_css('background-color', 'rgb(18, 20, 23)')
                expect(self.page.locator('.topbar')).to_have_css('background-color', 'rgb(222, 223, 202)')
                expect(self.page.locator('.finder-launch')).to_have_css('background-color', 'rgb(213, 214, 194)')
                expect(sidebar.locator('.side-nav a:not(.active)').first).to_have_css('font-weight', '400')
                if path == '/accounts/':
                    expect(sidebar.locator('a[aria-current="page"]')).to_have_css('font-weight', '500')
                    add = self.page.get_by_role('link', name='Add account', exact=True)
                    expect(add).to_have_css('background-color', 'rgb(205, 242, 43)')
                    expect(add).to_have_css('color', 'rgb(18, 20, 23)')
                    self.page.keyboard.press('Tab')
                    add.focus()
                    expect(add).to_have_css('outline-style', 'solid')
                    expect(add).to_have_css('outline-color', 'rgb(205, 242, 43)')
                    # The empty directory adds a dark focus ring. Test hover without keyboard focus.
                    if role == 'owner':
                        expect(add).not_to_have_css('box-shadow', 'none')
                    self.page.get_by_role('button', name='Find a page').focus()
                    expect(add).to_have_css('box-shadow', 'none')
                    add.hover()
                    expect(add).to_have_css('background-color', 'rgb(18, 20, 23)')
                    expect(add).to_have_css('color', 'rgb(205, 242, 43)')
                    expect(add).not_to_have_css('box-shadow', 'none')
                    sidebar.locator('a[aria-current="page"]').hover()
                    expect(add).to_have_css('background-color', 'rgb(205, 242, 43)')
                    expect(add).to_have_css('box-shadow', 'none')
            self.logout()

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
        expect(self.page.locator('.pagination-bar')).to_have_count(0)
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
        expect(self.page.get_by_text('1. Terminal process 321',exact=True)).to_be_visible()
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
    def test_owner_saves_global_group_size_inline(self):
        self.login('owner')
        self.go('/controllers/close-all/')
        form = self.page.locator('[data-group-size]')
        self.page.evaluate('window.groupSettingsDocument = true')
        for size in (3, 2):
            form.locator('select').select_option(str(size), force=True)
            form.get_by_role('button',name='Save group size').click()
            expect(form.locator('output')).to_contain_text(f'{size}-trade rule')
            self.assertTrue(self.page.evaluate('window.groupSettingsDocument'))
            self.page.reload()
            expect(form.locator('select')).to_have_value(str(size))
            self.page.evaluate('window.groupSettingsDocument = true')

    @override_settings(NATIVE_GRANTS_ENABLED=True)
    def test_owner_close_all_screen_scope_confirmation_and_responsive_results(self):
        self.login('owner');self.go('/controllers/')
        self.page.get_by_role('link',name='Manage trades and entry permissions',exact=True).click()
        expect(self.page.get_by_role('heading',name='Trade controls',exact=True)).to_be_visible()
        self.page.evaluate('window.testDocument = true')
        permission=self.page.locator('form[data-entry-permission]')
        notice = permission.locator('.trade-notice')
        folder = Path(__file__).resolve().parents[2] / 'data/product_platform/browser'
        folder.mkdir(parents=True, exist_ok=True)
        for _ in range(2):
            stopped=self.page.locator('[data-entry-status]').inner_text()=='Stopped'
            permission.get_by_role('checkbox').check()
            permission.get_by_role('button',name='Resume new entries' if stopped else 'Stop all new entries').click()
            expect(self.page.locator('[data-entry-status]')).to_have_text('Allowed' if stopped else 'Stopped')
            expect(permission.locator('output')).to_contain_text('New entries')
            expect(notice).to_have_attribute('data-tone', 'success')
            if stopped:
                permission.screenshot(path=str(folder / 'trade_feedback_resumed.png'), animations='disabled')
            notice.get_by_role('button', name='Dismiss message').click()
            expect(notice).to_be_hidden()
            expect(permission.locator('[type="submit"]')).to_be_focused()
            self.assertTrue(self.page.evaluate('window.testDocument'))
        permission.locator('[name="stop_epoch"]').evaluate('(input) => { input.value = "-1"; }')
        permission.get_by_role('checkbox').check()
        permission.locator('[type="submit"]').click()
        expect(notice).to_have_attribute('data-tone', 'error')
        expect(notice.locator('output')).to_contain_text('changed in another session')
        permission.screenshot(path=str(folder / 'trade_feedback_error.png'), animations='disabled')
        for title in ('Close all open trades','Cancel pending limit orders'):
            form=self.page.locator('form[data-trade-control]').filter(has=self.page.get_by_role('button',name=title,exact=True))
            form.get_by_label('Reason',exact=True).fill('Browser fixture')
            form.get_by_role('checkbox').check()
            form.get_by_role('button',name=title,exact=True).click()
            expect(form.locator('output')).to_contain_text('Waiting for account results')
            expect(form.locator('.trade-notice')).to_have_attribute('data-tone', 'pending')
            expect(form.get_by_role('button', name='Dismiss message')).to_be_hidden()
            self.assertTrue(self.page.evaluate('window.testDocument'))
        for width in (390,768,1440):
            self.page.set_viewport_size({'width':width,'height':900})
            self.page.evaluate("Promise.all(document.getAnimations().filter(a=>a.effect?.getTiming().iterations!==Infinity).map(a=>a.finished.catch(()=>{})))")
            self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'))
            folder=Path(__file__).resolve().parents[2]/'data/product_platform/browser'
            folder.mkdir(parents=True,exist_ok=True)
            self.page.evaluate("window.scrollTo({ top: 0, behavior: 'instant' })")
            self.page.screenshot(path=str(folder/f'owner_close_all_{width}.png'),full_page=True)
        # Supply broker outcomes to the next status poll on the disposable server.
        from urllib.parse import parse_qs, urlsplit
        from operations.models import CommandBatch
        targets = self.db(lambda: {
            str(batch.pk): batch.scope for batch in CommandBatch.objects.filter(action='close_all')
        })
        def settled_result(route):
            batch = parse_qs(urlsplit(route.request.url).query)['batch'][0]
            positions = targets[batch] == 'positions_all_accounts'
            counts = dict(affected=int(positions), partial=int(not positions), failed=0,
                          pending=0, empty=0, already_gone=0)
            route.fulfill(json=dict(batch=batch, counts=counts, effects=2 if positions else 1))
        self.page.route('**/controllers/close-all/?batch=*', settled_result)
        positions = self.page.locator('form[data-trade-control]').filter(has=self.page.get_by_role('button', name='Close all open trades', exact=True))
        limits = self.page.locator('form[data-trade-control]').filter(has=self.page.get_by_role('button', name='Cancel pending limit orders', exact=True))
        expect(positions.locator('.trade-notice')).to_have_attribute('data-tone', 'success', timeout=8000)
        expect(positions.locator('output')).to_have_text('Trades closed: 2.')
        expect(limits.locator('.trade-notice')).to_have_attribute('data-tone', 'error', timeout=8000)
        expect(limits.locator('output')).to_contain_text('Some accounts need attention')
        self.assertTrue(self.page.evaluate('window.testDocument'))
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

    @override_settings(NATIVE_GRANTS_ENABLED=False, WORKER_GATEWAY_ENABLED=False)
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
            expect(self.page.get_by_role('alert')).to_contain_text('could not connect to the email server')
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
        self.page.get_by_role('navigation',name='Operations tools').get_by_role('link',name='Account report collection',exact=True).click()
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
        # Always leave the synchronous Playwright event loop, even when a
        # diagnostic screenshot times out. Otherwise the next ORM call fails.
        self.p=sync_playwright().start()
        self.addCleanup(self.p.stop)
        self.browser=self.p.chromium.launch()
        self.addCleanup(self.browser.close)
        self.context=self.browser.new_context()
        self.addCleanup(self.context.close)
        self.page=self.context.new_page()
        self.page.set_default_timeout(8000)
        # Cold static-file requests under parallel Windows test runs can exceed
        # the interaction timeout. Keep assertions and clicks on the short limit.
        self.page.set_default_navigation_timeout(30000)
        self.errors=[];self.page.on('pageerror',lambda e:self.errors.append(str(e)))

    def tearDown(self):
        folder=Path(__file__).resolve().parents[2]/'data/product_platform/browser'
        folder.mkdir(parents=True,exist_ok=True)
        self.page.screenshot(path=str(folder/(self._testMethodName+'.png')),full_page=True, timeout=30000)
        self.assertEqual(self.errors,[])

    def db(self, fn):
        from concurrent.futures import ThreadPoolExecutor
        from django.db import connections
        def run():
            try:return fn()
            finally:connections.close_all()
        with ThreadPoolExecutor(max_workers=1) as pool:return pool.submit(run).result()

    def go(self,path):return self.page.goto(self.live_server_url+path)
    def login(self,user='alice',password='fixture-password',otp=None, *, awaiting_payment=False):
        email=user if '@' in user else self.db(lambda:get_user_model().objects.get(username=user).email)
        self.go('/login/');self.page.get_by_label('Email',exact=True).fill(email)
        self.page.get_by_label('Password',exact=True).fill(password)
        # Playwright's submit click also waits for the destination page load.
        # Use the same navigation budget as go(), including the cold offers page.
        self.page.get_by_role('button',name='Sign in',exact=True).click(timeout=30000)
        if otp:
            self.page.get_by_label('Authenticator code',exact=True).fill(otp)
            self.page.get_by_role('button',name='Verify and sign in',exact=True).click()
        if awaiting_payment:
            expect(self.page).to_have_url(self.live_server_url + '/billing/')
            expect(self.page.get_by_role('heading', name='My billing', exact=True)).to_be_visible()
            return
        import re
        self.page.wait_for_url(re.compile(r'/(overview|billing/offers)/$'))
        if self.page.url.endswith('/billing/offers/'):
            self.go('/overview/')
        expect(self.page.get_by_role('heading',name='Overview',exact=True)).to_be_visible()
    def logout(self):self.page.get_by_role('button',name='Sign out',exact=True).click()

    @override_settings(LOCAL_MT5_NODE='credential-node')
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
                node.heartbeat_at = timezone.now()
                node.save(update_fields=['heartbeat_at'])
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
            self.page.get_by_role('button',name='Replace saved credentials',exact=True).click()
            expect(self.page.get_by_label('Confirm MT5 login',exact=True)).to_be_visible()
            expect(self.page.get_by_label('New MT5 password',exact=True)).to_have_value('')
            self.page.get_by_role('button',name='Close editor',exact=True).click()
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
                expect(self.page.get_by_role('alert')).to_contain_text('MT5 took too long to respond')
                self.assertEqual(probe.call_count,1)
            # Reopen the saved terminal-connection failure seen in the owner's screenshot.
            self.db(lambda:BrokerEnrollment.objects.filter(pk=self.account.pk).update(code='MT5_CONNECTION_FAILED'))
            self.page.reload()
            navigations.clear()
            folder=Path(__file__).resolve().parents[2]/'data/product_platform/browser/account-onboarding'
            folder.mkdir(parents=True,exist_ok=True)
            for width in (1920,1440,768,390):
                self.page.set_viewport_size({'width':width,'height':920})
                expect(feedback.get_by_role('alert')).to_contain_text('TradeHum could not connect to MT5')
                expect(self.page.get_by_role('button',name='Retry verification')).to_be_in_viewport()
                expect(self.page.get_by_text('MT5 server',exact=True)).to_be_visible()
                task=self.page.locator('.connection-task').bounding_box()
                identity=self.page.locator('.connection-identity').bounding_box()
                if width>=1440:
                    self.assertLessEqual(self.page.locator('main.connect-desk').bounding_box()['width'],1160)
                    self.assertAlmostEqual(task['y'],identity['y'],delta=1)
                    self.assertLess(identity['height'], task['height'])  # The summary ends after its own content.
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

    @override_settings(LOCAL_MT5_NODE='preparation-node')
    def test_owner_terminal_preparation_and_customer_isolation(self):
        import tempfile
        from operations.fleet import register_host, enqueue
        from operations.models import TerminalPreparation, TerminalSlot
        def setup():
            self.account.identity_fingerprint = 'b'*64
            self.account.server = 'Demo'; self.account.save()
            enqueue(self.account)
            node = register_host('preparation-node', 'mt5_readonly', 2, 1)
            node.heartbeat_at = timezone.now()
            node.save(update_fields=['heartbeat_at'])
            return node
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
            expect(self.page.get_by_role('heading',name='Alice account',level=1)).to_be_visible()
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
                broker='Exness', server='Exness-MT5Real7', environment='demo', masked_login='***0001', pending_fingerprint='a'*64)
        draft = self.db(failed_draft)
        self.login()
        self.go('/accounts/')
        card = self.page.locator('.broker-card').filter(has_text='Failed registration')
        expect(card.locator('[data-account-access]')).to_contain_text('Choose Real')
        expect(card.get_by_role('link', name='Correct account type')).to_be_visible()
        expect(card.get_by_role('button',name='Activate trading')).to_be_disabled()
        self.go(f'/accounts/{draft.pk}/connection/')
        expect(self.page.get_by_role('alert').first).to_contain_text('Choose Real')
        from unittest.mock import patch
        with patch('trading.exness_report.lookup_fingerprint', return_value=uuid.uuid4()):
            self.page.get_by_role('button',name='Change to Real').click()
            expect(self.page.locator('[data-setup-feedback]')).to_contain_text('Account type corrected')
        latest = self.db(lambda: TradingAccount.objects.get(pk=draft.pk))
        self.assertEqual((latest.environment,latest.partner_status,latest.identity_fingerprint),('live','pending',None))
        self.assertTrue(self.db(lambda:Subscription.objects.filter(pk=self.sub.pk).exists()))

    @override_settings(LOCAL_MT5_NODE='full-node')
    def test_customer_register_account_and_capacity_failure(self):
        from billing.commercial import configure_policy
        self.db(lambda: configure_policy(self.owner, trial_account_limit=2))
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
            expect(modal.get_by_label('MT5 login',exact=True)).to_have_attribute('type','text')
            password=modal.get_by_label('MT5 password',exact=True)
            expect(password).to_have_attribute('type','password')
            password.fill('fixture*')
            modal.get_by_role('button',name='Show MT5 password').click()
            expect(password).to_have_attribute('type','text')
            expect(password).to_have_value('fixture*')
            modal.get_by_role('button',name='Hide MT5 password').click()
            expect(password).to_have_attribute('type','password')
            password.fill('')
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
        from operations.models import WorkerHost, TerminalSlot, BrokerTerminalTemplate
        from operations.host_setup import resize_host
        def fill_host():
            host=WorkerHost.objects.create(name='full-node',mode='mt5_readonly',capacity=1)
            host.heartbeat_at = timezone.now()
            host.save(update_fields=['heartbeat_at'])
            BrokerTerminalTemplate.objects.create(host=host,broker='*',actor=self.owner,sha256='a'*64,size=1)
            TerminalSlot.objects.create(host=host,name='reserved',terminal_path='C:/fixture/terminal64.exe')
        self.db(fill_host)
        f.get_by_role('button',name='Connect account').click()
        expect(f.locator('[data-registration-feedback]:has(+ .register-actions)')).to_have_text('Please wait while we prepare access for your MT5 account. Thank you for your patience.')
        self.assertEqual(self.db(lambda:TradingAccount.objects.filter(owner=self.a).count()),1)
        self.page.locator('dialog.th-feedback').get_by_role('button', name='Close').click()
        self.db(lambda:resize_host(self.owner,'full-node',2,1))
        typed_password = ' Fixture+&=Password! '
        f.get_by_label('MT5 password', exact=True).fill(typed_password)
        with patch('operations.account_onboarding.connect_registered',return_value={'status':'BROKER_LOGIN_REJECTED'}) as connect:
            f.get_by_role('button',name='Connect account').click()
            self.page.locator('dialog.th-feedback').get_by_role('button', name='Close').click()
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
        expect(self.page.locator('dialog.th-feedback strong')).to_contain_text('Free trial covers 2 trading accounts')
        self.assertEqual(self.db(lambda:TradingAccount.objects.filter(owner=self.a).count()),2)

    def test_registration_recovers_saved_account_after_lost_response(self):
        from unittest.mock import patch
        from billing.commercial import configure_policy

        self.db(lambda: configure_policy(self.owner, trial_account_limit=3))
        self.login()
        self.go('/accounts/')
        page_url = self.page.url
        for index, failure in enumerate(('server-error', 'dropped')):
            with self.subTest(failure=failure):
                self.page.get_by_role('link', name='Add account').click()
                form = self.form('Connect account')
                label = f'Saved fixture {index}'
                for field, value in [('Account label', label), ('MT5 server', 'Exness-Demo'),
                                     ('MT5 login', f'12345{index}'), ('MT5 password', 'fixture-password')]:
                    form.get_by_label(field, exact=True).fill(value)
                submissions = []
                def lose_reply(route):
                    if route.request.method != 'POST':
                        route.continue_()
                        return
                    recorded = route.fetch()
                    submissions.append(recorded.status)
                    if failure == 'server-error':
                        route.fulfill(status=500, content_type='text/html', body='Service unavailable')
                    else:
                        route.abort('connectionreset')

                self.page.route('**/accounts/new/', lose_reply)
                if failure == 'dropped':
                    self.page.route('**/accounts/new/status/*/', lambda route: route.abort(), times=1)
                with patch('operations.account_onboarding.connect_registered',
                           return_value={'status':'DEMO_LOGIN_VERIFIED'}) as connect:
                    form.get_by_role('button', name='Connect account').click()
                    if failure == 'dropped':
                        check = self.page.get_by_role('button', name='Check registration again')
                        expect(check).to_be_visible()
                        expect(form.get_by_label('MT5 password', exact=True)).to_have_value('')
                        form.get_by_label('Account label', exact=True).fill('Edited after submit')
                        check.click()
                    expect(self.page.locator('[data-registration-feedback]')).to_contain_text('Account saved as ' + label)
                    expect(self.page.get_by_role('link', name='Open connection details')).to_be_visible()
                    connect.assert_called_once()
                self.assertEqual(submissions, [200])
                self.assertEqual(self.page.url, page_url)
                self.assertEqual(self.db(lambda: TradingAccount.objects.filter(owner=self.a, label=label).count()), 1)
                self.page.unroute('**/accounts/new/', lose_reply)
                self.page.keyboard.press('Escape')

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
        self.page.get_by_role('button',name='Change terminal path').click()
        self.page.get_by_label('New terminal64.exe path').fill('E:/new/terminal64.exe')
        with patch('operations.fleet_runtime.run_probe', return_value={'status':'IDENTITY_MISMATCH','orders_sent':0}):
            self.page.get_by_role('button',name='Verify replacement terminal').click()
            expect(self.page.get_by_role('alert')).to_contain_text('binding unchanged')
        self.assertEqual(self.db(lambda:AccountWorker.objects.get(pk=self.account.pk).slot.terminal_path),'c:\\old\\terminal64.exe')
        expect(self.page.get_by_role('dialog').get_by_label('New terminal64.exe path')).to_have_value('E:/new/terminal64.exe')
        with patch('operations.fleet_runtime.run_probe', return_value={'status':'READ_ONLY_READY','snapshot':{'positions':0,'pending':0},'orders_sent':0}):
            self.page.get_by_role('button',name='Verify replacement terminal').click()
            expect(self.page.get_by_role('status')).to_contain_text('Replacement terminal verified.')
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
                expect(self.page.get_by_role('main').get_by_role('link',name=label,exact=True)).to_be_in_viewport()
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
            dialog=self.page.get_by_role('dialog',name='Create monthly package')
            expect(dialog).to_be_in_viewport()
            self.assertTrue(dialog.evaluate('d=>d.scrollWidth<=d.clientWidth+1'))
            mode=dialog.locator('select[name=mode]')
            mode.select_option('fixed')
            expect(dialog.get_by_label('Maximum accounts on this plan')).to_have_value('4')
            mode.select_option('per_account')
            expect(dialog.get_by_label('Accounts per pricing unit')).to_have_value('1')
            self.assertTrue(dialog.get_by_label('Accounts per pricing unit').evaluate('e=>e.readOnly'))
            mode.select_option('bundle')
            expect(dialog.get_by_label('Accounts per bundle')).to_have_value('4')
            self.page.screenshot(path=str(folder/f'create-plan-{width}.png'),animations='disabled')
            self.page.keyboard.press('Escape')
            expect(self.page.get_by_role('link',name='Create monthly plan')).to_be_focused()

    def test_owner_package_controls_and_profit_signup_form(self):
        from billing.commercial import revise_package
        self.db(lambda: revise_package(self.owner, self.package.pk, {'currency':'USD'}))
        self.login('owner')
        self.go('/packages/')
        self.page.locator('main').get_by_role('link',name='Free trial settings').click()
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
        for verb, status in [('Deactivate','Inactive'),('Activate','Active')]:
            row.get_by_role('link',name=verb,exact=True).click()
            dialog.get_by_role('button',name=verb+' package').click()
            expect(row.locator('.plan-badge')).to_have_text(status)
        row.get_by_role('link',name='Delete').click()
        expect(dialog.get_by_role('heading')).to_contain_text('Starter')
        dialog.get_by_role('button',name='Delete package').click()
        expect(row).to_have_count(0)
        expect(self.page.locator('.plan-feedback')).to_contain_text('history is preserved')
        self.go('/packages/?plan_state=removed')
        expect(row.locator('.plan-badge')).to_have_text('Removed')
        expect(row.get_by_role('link',name='Activate')).to_have_count(0)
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
                self.page.get_by_role('main').get_by_role('link',name=title,exact=True).click()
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
        f.get_by_role('button',name='Publish plan',exact=True).click();self.saved()
        self.assertTrue(self.db(lambda:PackageVersion.objects.filter(name='Four accounts').exists()))
        self.page.get_by_label('Find a plan').fill('Four accounts')
        self.page.get_by_role('button',name='Filter',exact=True).click()
        expect(self.page.locator('.plan-record')).to_have_count(1)
        self.page.get_by_role('link',name='Create monthly plan').click()
        f=self.form('Publish plan')
        f.get_by_label('Plan name').fill('Four accounts');f.get_by_label('Monthly price',exact=True).fill('100')
        f.get_by_role('button',name='Publish plan',exact=True).click()
        expect(self.page.get_by_role('alert')).to_contain_text('already uses that name')
        expect(f.get_by_label('Plan name')).to_have_value('Four accounts')
        self.page.keyboard.press('Escape')
        expect(self.page.get_by_role('dialog')).to_have_count(0)
        from tests.trial_fixtures import trial_host
        self.db(lambda: trial_host(self.owner))
        self.go('/users/');self.page.get_by_role('button',name='Set trial access').click();f=self.form('Grant trial')
        f.get_by_label('Customer',exact=True).select_option(str(self.b.public_id));f.get_by_label('Package',exact=True).select_option(str(self.package.pk))
        f.get_by_role('button').click();self.saved()
        self.assertTrue(self.db(lambda:Subscription.objects.filter(owner=self.b).exists()))

    def test_extension_request_owner_decision_and_direct_extension(self):
        self.login();self.go('/subscription/');self.page.get_by_role('button',name='Request more time').click();f=self.form('Request extension')
        f.get_by_label('Total extra days requested').fill('2');f.get_by_label('Reason',exact=True).fill('Fixture request')
        f.get_by_role('button').click();self.saved();self.logout();self.login('owner');self.go('/users/')
        self.page.get_by_role('button',name='Review extension request').click();f=self.form('Save decision');f.get_by_label('Decision',exact=True).select_option('true');f.get_by_label('Decision reason').fill('Fixture review');f.get_by_role('button').click();self.saved()
        self.assertEqual(self.db(lambda:ExtensionRequest.objects.get().status),'approved')
        self.page.get_by_role('button',name='Manage trial').click()
        modal=self.page.get_by_role('dialog',name='Manage trial')
        modal.get_by_text('+1 day').click()
        modal.get_by_label('Internal reason').fill('Fixture direct grant')
        modal.get_by_role('button',name='Extend trial',exact=True).click()
        expect(modal).to_be_hidden()
        expect(self.page.locator('[data-trial-result]').filter(has_text='Trial extended')).to_be_visible()

    def test_extension_modal_motion_focus_scope_and_save(self):
        other=self.db(lambda:grant_trial(self.owner,self.b,self.package,1))
        self.login('owner')
        self.go('/users/?trial=active')
        self.page.evaluate('window.directoryMarker=17')
        row=self.page.get_by_role('row').filter(has_text=self.a.email)
        button=row.get_by_role('button',name='Manage trial')
        modal=self.page.get_by_role('dialog',name='Manage trial')
        folder=Path(__file__).resolve().parents[2]/'data/product_platform/browser/trial-editor'
        folder.mkdir(parents=True,exist_ok=True)
        for width,motion in ((1440,'no-preference'),(768,'no-preference'),(390,'reduce'),(320,'reduce')):
            self.page.set_viewport_size({'width':width,'height':850})
            self.page.emulate_media(reduced_motion=motion)
            button.focus()
            self.page.keyboard.press('Enter')
            expect(modal).to_contain_text(self.a.email)
            expect(modal.locator('[data-start]')).to_contain_text(self.sub.trial_start.strftime('%d %b %Y, %H:%M').lstrip('0').replace(' Sep ', ' Sept '))
            expect(modal.locator('[data-end]')).to_contain_text(self.sub.trial_end.strftime('%d %b %Y, %H:%M').lstrip('0').replace(' Sep ', ' Sept '))
            expect(modal.locator('[aria-pressed=true]')).to_be_focused()
            self.assertEqual(modal.evaluate('e=>getComputedStyle(e).animationName'),
                             'none' if motion=='reduce' else 'te-show')
            self.assertTrue(modal.evaluate('e=>e.matches(":modal") && e.getBoundingClientRect().right<=innerWidth && e.scrollWidth<=e.clientWidth+1'))
            self.page.screenshot(path=str(folder/f'modal-{width}.png'),animations='disabled')
            self.page.keyboard.press('Escape')
            expect(modal).to_be_hidden()
            expect(button).to_be_focused()
        button.click()
        modal.get_by_label('Internal reason').fill('Discard this')
        modal.get_by_role('button',name='Cancel').click()
        other_row=self.page.get_by_role('row').filter(has_text=self.b.email)
        other_button=other_row.get_by_role('button',name='Manage trial')
        initial_revision=other_button.get_attribute('data-revision')
        other_button.click()
        expect(modal.get_by_label('Internal reason')).to_have_value('')
        expect(modal).to_contain_text(self.b.email)
        self.page.mouse.click(2,2)
        expect(modal).to_be_hidden()
        other_button.click()
        modal.get_by_text('+2 days').click()
        modal.locator('[name=time]').fill('17:45')
        modal.get_by_label('Internal reason').fill('Additional evaluation')
        modal.get_by_role('button',name='Extend trial',exact=True).click()
        expect(other_row.get_by_role('status')).to_contain_text('Trial extended')
        expect(modal).to_be_hidden()
        self.assertEqual(self.page.evaluate('window.directoryMarker'),17)
        deadline=(other.trial_end+timedelta(days=2)).replace(hour=17, minute=45, second=0, microsecond=0)
        self.assertEqual(self.db(lambda:Subscription.objects.get(pk=other.pk).trial_end),deadline)
        self.assertEqual(self.db(lambda:Subscription.objects.get(pk=self.sub.pk).trial_end),self.sub.trial_end)
        self.assertNotEqual(other_button.get_attribute('data-revision'),initial_revision)
        other_button.evaluate('(button, stale) => button.dataset.revision=stale',initial_revision)
        other_button.click()
        modal.get_by_text('+2 days').click()
        modal.get_by_label('Internal reason').fill('Stale duplicate')
        modal.get_by_role('button',name='Extend trial',exact=True).click()
        expect(modal.get_by_role('alert')).to_contain_text('trial changed')
        expect(modal.get_by_label('Internal reason')).to_have_value('Stale duplicate')
        self.assertEqual(self.db(lambda:Subscription.objects.get(pk=other.pk).trial_end),deadline)

    def test_active_trial_queue_shorten_then_end(self):
        from operations.models import TrialRequest, TrialNotification
        self.db(lambda:TrialRequest.objects.create(owner=self.a, package=self.package, slots=1, state='approved'))
        self.login('owner')
        self.go('/users/free-trials/?status=active')
        modal=self.page.get_by_role('dialog',name='Manage trial')
        self.page.get_by_role('button', name='Manage trial').click()
        self.page.keyboard.press('ArrowLeft')
        modal.get_by_label('Internal reason').fill('Shorter evaluation')
        modal.get_by_role('button',name='Shorten trial').click()
        expect(modal).to_be_hidden()
        expect(self.page.locator('[data-trial-result]')).to_contain_text('Trial shortened')
        self.page.get_by_role('button', name='Manage trial').click()
        modal.get_by_role('button',name='End trial now').click()
        modal.get_by_text('Keep editing').click()
        expect(modal.get_by_text('New end date')).to_be_visible()
        self.assertEqual(self.db(lambda:TrialNotification.objects.filter(kind='change').count()),1)
        modal.get_by_role('button',name='End trial now').click()
        modal.get_by_label('Internal reason').fill('Requested cancellation')
        modal.get_by_role('button',name='Confirm end now').click()
        expect(self.page.get_by_text('No requests match these filters.')).to_be_visible()
        expect(self.page.get_by_text('Trial ended',exact=False)).to_be_visible()
        self.assertEqual(self.db(lambda:TrialNotification.objects.filter(kind='change').count()),2)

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

    def test_receiving_method_retirement_modal_preserves_failed_input(self):
        from billing.models import PaymentRoute
        route=self.db(lambda:PaymentRoute.objects.create(label='QA receiving method',method='wallet',
            network='BEP20',destination='0x'+'1'*40,qr_payload='0x'+'1'*40,created_by=self.owner))
        self.login('owner');self.go('/packages/?tab=methods')
        self.page.get_by_role('button',name='Retire receiving instructions').click()
        editor=self.page.get_by_role('dialog',name='Retire receiving instructions')
        reason=editor.get_by_label('Retirement reason')
        reason.fill('Replaced fixture wallet')
        self.page.route('**/actions/retire/',lambda call:call.fulfill(status=409,json={'error':'Review the current receiving method.'}),times=1)
        editor.get_by_role('button',name='Retire QA receiving method').click()
        expect(editor.get_by_role('alert')).to_contain_text('Review the current receiving method')
        expect(reason).to_have_value('Replaced fixture wallet')
        editor.get_by_role('button',name='Retire QA receiving method').click()
        self.saved()
        self.assertFalse(self.db(lambda:PaymentRoute.objects.get(pk=route.pk).active))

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
        self.logout();self.login('bob', awaiting_payment=True);self.page.set_viewport_size(dict(width=390,height=844));self.go('/subscription/')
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

    def test_public_site_reflects_panel_session_and_signout_across_tabs(self):
        for role,email in [('alice',self.a.email),('owner',self.owner.email)]:
            self.login(role)
            destination='/overview/' if role=='owner' else '/billing/offers/'
            for path in ('/','/pricing/'):
                response=self.go(path)
                self.assertIn('no-store',response.headers['cache-control'])
                expect(self.page.get_by_text(email,exact=True)).to_have_count(0)
                expect(self.page.locator('a[href="/login/"],a[href="/register/"]')).to_have_count(0)
                expect(self.page.get_by_role('link',name='Open workspace',exact=True)).to_have_attribute('href',destination)
                expect(self.page.get_by_role('button',name='Sign out')).to_be_visible()
                for width in (390,768,1440):
                    self.page.set_viewport_size({'width':width,'height':900})
                    self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'))
            for path in ('/login/','/register/'):
                self.go(path)
                self.assertEqual(self.page.url,self.live_server_url+destination)
            other=self.context.new_page()
            other.goto(self.live_server_url+'/accounts/')
            expect(other.get_by_role('button',name='Sign out')).to_be_visible()
            self.go('/')
            self.logout()
            other.reload()
            expect(other).to_have_url(self.live_server_url+'/login/')
            other.close()
            self.assertEqual(self.context.request.get(self.live_server_url+'/api/v1/accounts/').status,401)
            for path in ('/','/pricing/'):
                self.go(path)
                nav=self.page.get_by_role('navigation',name='Public navigation')
                expect(nav.get_by_role('link',name='Sign in')).to_be_visible()
                # The redesigned header offers the trial when one is published, otherwise account creation.
                expect(nav.get_by_role('link',name=re.compile(r'^(Start \d+-day trial|Create account)$'))).to_be_visible()
                expect(self.page.get_by_text(email,exact=True)).to_have_count(0)

    def test_session_cookie_survives_tab_close_and_expires_on_normal_browser_exit(self):
        from tempfile import TemporaryDirectory
        from django.conf import settings
        import time
        profile_dir = TemporaryDirectory()
        profile = profile_dir.name

        def release_profile():
            # Windows can keep Chromium's debug log open briefly after context.close().
            deadline = time.monotonic() + 5
            while True:
                try:
                    profile_dir.cleanup()
                    return
                except PermissionError as exc:
                    if getattr(exc, 'winerror', None) != 32 or time.monotonic() >= deadline:
                        raise
                    time.sleep(0.1)

        self.addCleanup(release_profile)
        context=self.p.chromium.launch_persistent_context(profile)
        try:
            login_page=context.new_page()
            login_page.goto(self.live_server_url+'/login/')
            login_page.get_by_label('Email',exact=True).fill(self.a.email)
            login_page.get_by_label('Password',exact=True).fill('fixture-password')
            login_page.get_by_role('button',name='Sign in',exact=True).click()
            login_page.wait_for_url(self.live_server_url+'/billing/offers/')
            cookie=next(c for c in context.cookies() if c['name']==settings.SESSION_COOKIE_NAME)
            self.assertEqual(cookie['expires'],-1)
            login_page.close()
            other=context.new_page()
            other.goto(self.live_server_url+'/accounts/')
            expect(other.get_by_role('button',name='Sign out')).to_be_visible()
        finally:
            context.close()
        with self.p.chromium.launch_persistent_context(profile) as restarted:
            tab=restarted.new_page()
            tab.goto(self.live_server_url+'/accounts/')
            expect(tab).to_have_url(self.live_server_url+'/login/')

    def test_expired_session_and_owner_mfa(self):
        from django.conf import settings
        from django.contrib.sessions.models import Session
        secret=self.db(lambda:enroll_root(self.owner))
        with override_settings(REQUIRE_ROOT_MFA=True):
            self.go('/login/')
            self.page.get_by_label('Email',exact=True).fill(self.owner.email)
            self.page.get_by_label('Password',exact=True).fill('fixture-password')
            self.page.get_by_role('button',name='Sign in',exact=True).click()
            expect(self.page).to_have_url(self.live_server_url+'/login/verify/')
            self.go('/')
            expect(self.page.get_by_text(self.owner.email,exact=True)).to_have_count(0)
            self.go('/packages/')
            expect(self.page).to_have_url(self.live_server_url+'/login/')
            self.login('owner',otp=pyotp.TOTP(secret).now())
            self.go('/packages/');expect(self.page.get_by_role('heading',name='Plans & payments',exact=True)).to_be_visible()
            cookie=next(c for c in self.context.cookies() if c['name']==settings.SESSION_COOKIE_NAME)
            self.db(lambda:Session.objects.filter(session_key=cookie['value']).update(expire_date=timezone.now()-timedelta(seconds=1)))
            self.go('/packages/');expect(self.page.get_by_role('heading',name='Welcome back.',exact=True)).to_be_visible()

    def test_identity_signup_verify_and_password_recovery(self):
        password='Strong-fixture-password-492!'
        with override_settings(REQUIRE_VERIFIED_EMAIL=True,IDENTITY_EMAIL_ENABLED=True,
                               IDENTITY_PUBLIC_URL=self.live_server_url,PUBLIC_WEB_URL=self.live_server_url):
            from accounts.models import Country
            self.db(lambda: Country.objects.get_or_create(code='BD', defaults={'name':'Bangladesh'}))
            self.go('/register/')
            self.page.get_by_label('First name', exact=True).fill('Rina')
            self.page.get_by_role('combobox').click()
            self.page.get_by_role('option',name='Bangladesh',exact=True).click()
            self.page.get_by_label('Email',exact=True).fill('new@example.test');self.page.get_by_label('Password',exact=True).fill(password);self.page.get_by_label('Confirm password',exact=True).fill(password);self.page.get_by_role('button',name='Create an account',exact=True).click()
            self.assertEqual(len(mail.outbox),1)
            link=re.search(r'http[^\s]+',mail.outbox[-1].body).group();self.page.goto(link);self.page.get_by_role('button',name='Verify your email',exact=True).click()
            expect(self.page.get_by_role('heading',name='Compare packages',exact=True)).to_be_visible();self.logout();self.go('/forgot-password/');self.page.get_by_label('Email',exact=True).fill('new@example.test');self.page.get_by_role('button',name='Reset your password',exact=True).click()
            link=re.search(r'http[^\s]+',mail.outbox[-1].body).group();self.page.goto(link);self.page.get_by_label('Password',exact=True).fill(password+'new');self.page.get_by_label('Confirm password',exact=True).fill(password+'new');self.page.get_by_role('button',name='Choose a new password',exact=True).click();self.login('new@example.test',password+'new')

    def test_renewal_grace_invoice_visible(self):
        now=timezone.now();self.db(lambda:Subscription.objects.filter(pk=self.sub.pk).update(paid_through=now-timedelta(minutes=1),trial_end=None,anchor_day=now.day))
        self.db(lambda:renewals(at=now));self.login();self.go('/subscription/')
        expect(self.page.get_by_text('Grace', exact=True)).to_be_visible()
        expect(self.page.get_by_text('Awaiting payment', exact=True)).to_be_visible()
        expect(self.page.get_by_role('link', name='Review and pay')).to_be_visible()
        self.assertTrue(self.db(lambda: self.sub.invoices.filter(kind='monthly', paid_at__isnull=True).exists()))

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
            self.assertEqual(report.evaluate('(e)=>getComputedStyle(e).backgroundColor'),'rgb(222, 223, 202)')
            expect(report.locator('.report-section')).to_have_count(3)
            self.assertNotIn('0E-8',report.inner_text())
            self.assertNotIn('+00:00',report.inner_text())
            self.page.screenshot(path=str(folder/f'overview-{width}.png'),full_page=True,animations='disabled')
            self.go('/accounts/')
            self.page.get_by_role('link',name='Alice account',exact=True).click()
            expect(self.page.locator('main h1')).to_have_text('Alice account')
            expect(self.page.locator('main')).not_to_contain_text('not_connected')
            self.page.evaluate("Promise.all([document.fonts.ready, ...document.getAnimations().filter(a => a.effect?.getTiming().iterations !== Infinity).map(a => a.finished.catch(() => {}))])")
            automation=self.page.get_by_role('region',name='Trading automation').bounding_box()
            identity=self.page.get_by_role('region',name='MT5 connection').bounding_box()
            if width==1440:
                self.assertAlmostEqual(automation['y'],identity['y'],delta=1)
                self.assertGreater(identity['x'],automation['x']+automation['width'])
            else:
                self.assertGreaterEqual(identity['y'],automation['y']+automation['height'])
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
            def accept_resume(*args):
                state['resume_pending']=True
                return 'Resume requested. Checking existing trades.'
            resume.side_effect=accept_resume
            self.page.get_by_role('button',name='Resume trading',exact=True).click()
            expect(self.page.locator('.automation-feedback')).to_contain_text('requested')
            expect(self.page.locator('[data-account-resume] button').first).to_be_disabled()
            self.assertEqual(resume.call_count,1)
            self.assertEqual(resume.call_args.args[1],self.account.pk)
        self.assertEqual(self.page.evaluate('window.resumeMarker'),42)
        self.assertNotIn('Equivalent server commands',self.page.content())
        response=self.context.request.get(f'{self.live_server_url}/controllers/accounts/{self.account.pk}/configuration/')
        self.assertEqual(response.status,403)
        state.update(state='Recovering connection',resume_pending=False,message='Checking existing trades.')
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
        state.update(state='Needs attention',resume_pending=True)
        self.page.reload()
        expect(self.page.get_by_role('button',name='Recovering…',exact=True)).to_be_disabled()
        state.update(state='Waiting for Telegram publisher',resume_pending=False,message='The shared signal feed is unavailable.')
        self.page.evaluate('refreshAutomationCards()')
        expect(self.page.locator('[data-health-title]').first).to_have_text('Waiting for signal feed')
        expect(self.page.get_by_role('button',name='Waiting for signal feed',exact=True)).to_be_disabled()
        state.update(state='Listening for signals',message='')
        self.page.evaluate('refreshAutomationCards()')
        expect(self.page.locator('[data-health-title]').first).to_have_text('Listening for signals')

    def test_packages_sidebar_icon_and_empty_customer_accounts(self):
        self.login('alice')
        self.page.set_viewport_size({'width':1440,'height':900})
        self.go('/accounts/')
        nav=self.page.get_by_role('navigation',name='Workspace',exact=True)
        link=nav.get_by_role('link',name='Packages',exact=True)
        expect(link).to_be_visible()
        self.assertGreater(link.locator('use').evaluate('icon => icon.getBBox().width'),0)
        link.click()
        expect(link).to_have_attribute('aria-current','page')
        self.page.set_viewport_size({'width':390,'height':844})
        self.page.get_by_role('button',name='Open navigation').click()
        expect(link).to_be_in_viewport()
        self.assertGreater(link.locator('use').evaluate('icon => icon.getBBox().height'),0)
        self.page.keyboard.press('Escape')
        self.page.set_viewport_size({'width':1440,'height':900})
        self.logout()
        empty=self.db(lambda:get_user_model().objects.create_user('empty-directory','empty@example.test').public_id)
        self.login('owner')
        self.go(f'/users/{empty}/accounts/')
        expect(self.page.get_by_text('This customer has no trading accounts yet.')).to_be_visible()
        expect(self.page.locator('.broker-card, .pagination-bar')).to_have_count(0)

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
        from django.conf import settings
        # The recovery screen targets the configured local host on each Windows deployment.
        self.db(lambda: WorkerHost.objects.create(name=settings.LOCAL_MT5_NODE,
            display_name='This computer', mode='simulation'))
        self.login('owner')
        self.assertEqual(self.go('/controllers/hosts/recovery/').status, 200)
        self.page.evaluate('window.reloadMarker=42')
        self.page.get_by_role('button',name='Reload trading services · This computer',exact=True).click()
        dialog=self.page.locator('#host-reload-dialog')
        expect(dialog).to_be_visible()
        for width in (390,1440):
            self.page.set_viewport_size({'width':width,'height':900})
            self.assertEqual(self.checkbox_alignment_issues(), [], f'Host reload confirmation at {width}px')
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
