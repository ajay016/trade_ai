from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from urllib.parse import urlsplit
import re
import smtplib
import pyotp
from cryptography.fernet import Fernet
from django.core import mail
from django.db import close_old_connections
from django.utils import timezone
from datetime import timedelta
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.test import override_settings
from playwright.sync_api import sync_playwright, expect
from accounts.models import User, AuthenticationAudit
from accounts.mfa import enroll_user

PASSWORD='fixture-Customer-strong-password-8391'


@override_settings(DEBUG=True,REQUIRE_ROOT_MFA=True,REQUIRE_VERIFIED_EMAIL=True,
    IDENTITY_EMAIL_ENABLED=True,EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
    MFA_ENCRYPTION_KEY=Fernet.generate_key().decode(),PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class CustomerVerificationBrowserTests(StaticLiveServerTestCase):
    def test_signup_admin_resend_verification_and_customer_mfa(self):
        owner=User.objects.create_superuser('fixtureowner','owner@example.test',PASSWORD)
        secret=enroll_user(owner)
        from accounts.models import RootAuthenticator
        RootAuthenticator.objects.filter(user=owner).update(confirmed=True)
        output=Path(__file__).resolve().parents[2]/'data/product_platform/browser/customer_verification'
        output.mkdir(parents=True,exist_ok=True)
        with override_settings(PUBLIC_WEB_URL=self.live_server_url), sync_playwright() as p:
            browser=p.chromium.launch()
            customer=browser.new_page();admin=browser.new_page();errors=[]
            for page in (customer,admin):page.on('pageerror',lambda e:errors.append(str(e)))
            customer.goto(self.live_server_url+'/register/')
            customer.get_by_label('Email',exact=True).fill('signup@example.test')
            customer.get_by_label('Password',exact=True).fill(PASSWORD)
            customer.get_by_role('button',name='Create an account').click()
            expect(customer.get_by_role('status')).to_contain_text('email has been requested')
            self.assertEqual(len(mail.outbox),1)
            customer.get_by_label('Email',exact=True).fill('signup@example.test')
            customer.get_by_label('Password',exact=True).fill(PASSWORD)
            customer.get_by_role('button',name='Sign in',exact=True).click()
            expect(customer.get_by_role('alert')).to_contain_text('waiting for email verification')
            customer.screenshot(path=str(output/'pending-login.png'))
            admin.goto(self.live_server_url+'/login/')
            admin.get_by_label('Email',exact=True).fill(owner.email)
            admin.get_by_label('Password',exact=True).fill(PASSWORD)
            admin.get_by_role('button',name='Sign in',exact=True).click()
            admin.get_by_label('Authenticator code',exact=True).fill(pyotp.TOTP(secret).now())
            admin.get_by_role('button',name='Verify and sign in',exact=True).click()
            expect(admin.get_by_role('heading',name='Overview',exact=True)).to_be_visible()
            admin.goto(self.live_server_url+'/users/')
            expect(admin.get_by_text('Sent · awaiting verification',exact=True)).to_be_visible()
            for width in (1440,768,390):
                admin.set_viewport_size({'width':width,'height':950})
                admin.wait_for_timeout(400)  # Wait for the responsive sidebar transition before capture.
                self.assertFalse(admin.evaluate('document.documentElement.scrollWidth > innerWidth + 1'))
                button=admin.get_by_role('button',name='Resend verification email',exact=True)
                button.scroll_into_view_if_needed()
                box=button.bounding_box()
                self.assertGreaterEqual(box['x'],0)
                self.assertLessEqual(box['x']+box['width'],width)
                admin.screenshot(path=str(output/f'customers-{width}.png'),full_page=True)
            def age_events():
                try:AuthenticationAudit.objects.filter(user__email='signup@example.test').update(recorded_at=timezone.now()-timedelta(minutes=2))
                finally:close_old_connections()
            def age():
                with ThreadPoolExecutor(max_workers=1) as pool:pool.submit(age_events).result()
            age()
            navigations=[];admin.on('framenavigated',lambda frame:navigations.append(frame.url))
            with patch('accounts.identity.send_mail',side_effect=smtplib.SMTPException('test transport failure')):
                admin.get_by_role('button',name='Resend verification email',exact=True).click()
                expect(admin.locator('[data-verification-cell] [role="alert"]')).to_contain_text('could not be sent')
            expect(admin.get_by_text('Sending failed',exact=True)).to_be_visible()
            age()
            admin.set_viewport_size({'width':1440,'height':950})
            admin.get_by_role('button',name='Resend verification email',exact=True).click()
            expect(admin.locator('[data-verification-cell] [role="status"]')).to_contain_text('accepted by the email server')
            self.assertEqual(navigations,[])
            self.assertEqual(len(mail.outbox),2)
            link=re.search(r'https?://\S+',mail.outbox[-1].body).group()
            customer.goto(link)
            customer.get_by_label('Password',exact=True).fill('wrong')
            customer.get_by_role('button',name='Verify your email').click()
            expect(customer.get_by_role('alert')).to_contain_text('invalid, expired or already used')
            customer.get_by_label('Password',exact=True).fill(PASSWORD)
            customer.get_by_role('button',name='Verify your email').click()
            expect(customer.get_by_role('status')).to_contain_text('Email verified. Sign in')
            customer.get_by_label('Email',exact=True).fill('signup@example.test')
            customer.get_by_label('Password',exact=True).fill(PASSWORD)
            customer.get_by_role('button',name='Sign in',exact=True).click()
            customer.get_by_text('Can’t scan? Enter a setup key').click()
            setup=customer.locator('.auth-setup code').inner_text()
            customer.get_by_label('Authenticator code',exact=True).fill(pyotp.TOTP(setup).now())
            customer.get_by_role('button',name='Verify and sign in',exact=True).click()
            expect(customer.get_by_role('heading',name='Compare packages',exact=True)).to_be_visible()
            self.assertEqual(customer.get_by_role('link',name='Customers',exact=True).count(),0)
            admin.reload()
            expect(admin.get_by_text('Verified',exact=True)).to_be_visible()
            self.assertEqual(admin.get_by_role('button',name='Resend verification email',exact=True).count(),0)
            self.assertEqual(errors,[])
            browser.close()
