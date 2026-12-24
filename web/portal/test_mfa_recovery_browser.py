from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from django.db import close_old_connections
from cryptography.fernet import Fernet
import pyotp
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.test import override_settings
from playwright.sync_api import sync_playwright, expect
from accounts.models import User, RootAuthenticator
from accounts.mfa import enroll_user
from accounts.recovery import generate_codes


@override_settings(REQUIRE_ROOT_MFA=True, REQUIRE_VERIFIED_EMAIL=False, IDENTITY_EMAIL_ENABLED=False,
    MFA_ENCRYPTION_KEY=Fernet.generate_key().decode(), PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class RecoveryBrowserTests(StaticLiveServerTestCase):
    def test_owner_and_customer_recovery_with_responsive_security_page(self):
        output=Path(__file__).resolve().parents[2]/'data/product_platform/browser/mfa_recovery'
        output.mkdir(parents=True,exist_ok=True)
        fixtures=[]
        for owner in (False,True):
            user=User.objects.create_user('recover'+str(owner),'recover'+str(owner)+'@example.test','fixture-password',is_superuser=owner,is_staff=owner)
            secret=enroll_user(user)
            RootAuthenticator.objects.filter(user=user).update(confirmed=True)
            device=RootAuthenticator.objects.get(user=user)
            codes=generate_codes(user,'fixture-password',pyotp.TOTP(secret).now(),str(device.version))
            fixtures.append((owner,user,codes))
        with sync_playwright() as p:
            browser=p.chromium.launch()
            for owner,user,codes in fixtures:
                page=browser.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
                page.goto(self.live_server_url+'/login/')
                page.get_by_label('Email',exact=True).fill(user.email)
                page.get_by_label('Password',exact=True).fill('fixture-password')
                page.get_by_role('button',name='Sign in',exact=True).click()
                if not owner:
                    field = page.get_by_label('Authenticator code', exact=True)
                    expect(field).to_be_focused()
                    page.context.grant_permissions(['clipboard-read', 'clipboard-write'], origin=self.live_server_url)
                    expect(page.locator('.otp-slots > span')).to_have_count(6)
                    field.fill('919191')
                    page.evaluate("navigator.clipboard.writeText('012 345')")
                    field.press('Control+v')
                    expect(field).to_have_value('012345')
                    field.press('Backspace')
                    expect(field).to_have_value('01234')
                    # Reproducible preview of typing, using sample digits only.
                    field.fill('012')
                    expect(page.locator('.otp-slots > span').nth(3)).to_have_attribute('data-current', '')
                    for width, theme in ((390, 'light'), (1440, 'dark')):
                        page.set_viewport_size({'width': width, 'height': 900})
                        page.evaluate("theme => document.documentElement.dataset.theme = theme", theme)
                        if width == 1440:
                            expect(page.locator('.auth-story')).to_be_visible()
                        else:
                            expect(page.locator('.auth-story')).to_be_hidden()
                        expect(page.locator('.challenge-links')).to_be_in_viewport()
                        self.assertTrue(page.locator('.otp-entry').evaluate("""group => {
                            const bounds = group.getBoundingClientRect();
                            return [...group.querySelectorAll('.otp-slots > span')].every(slot => {
                                const box = slot.getBoundingClientRect();
                                return box.left >= bounds.left && box.right <= bounds.right;
                            });
                        }"""))
                        self.assertTrue(page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
                        page.screenshot(path=str(output/f'authenticator-split-{theme}-{width}.png'), animations='disabled')
                page.get_by_role('link',name='Use a backup code').click()
                if not owner:
                    for width in (390, 1440):
                        page.set_viewport_size({'width': width, 'height': 900})
                        expect(page.get_by_label('Backup code', exact=True)).to_be_visible()
                        self.assertTrue(page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
                        page.screenshot(path=str(output / f'backup-code-{width}.png'), full_page=True)
                page.get_by_label('Backup code',exact=True).fill('invalid')
                page.get_by_role('button',name='Recover authenticator').click()
                expect(page.get_by_role('alert')).to_contain_text('invalid or already used')
                page.get_by_label('Backup code',exact=True).fill(codes[0])
                page.get_by_role('button',name='Recover authenticator').click()
                page.get_by_text('Can’t scan? Enter a setup key').click()
                # The animated disclosure can be open before its key is painted.
                # Wait for the same visible setup key a customer would enter.
                page.wait_for_function("() => /^[A-Z2-7]{32}$/.test(document.querySelector('.auth-setup details[open] code')?.innerText || '')")
                new_secret=page.locator('.auth-setup code').inner_text()
                page.get_by_label('Authenticator code',exact=True).fill(pyotp.TOTP(new_secret).now())
                page.get_by_role('button',name='Verify and sign in',exact=True).click()
                expect(page.get_by_role('heading',name='Overview' if owner else 'Compare packages',exact=True)).to_be_visible()
                page.goto(self.live_server_url+'/profile/')
                page.get_by_role('link',name='Security, 2FA and backup codes').click()
                expect(page.get_by_role('heading',name='Two-factor authentication',exact=True)).to_be_visible()
                page.get_by_label('Password',exact=True).fill('wrong')
                page.get_by_label('Fresh authenticator code',exact=True).fill('000000')
                page.get_by_role('button',name='Generate backup codes').click()
                expect(page.get_by_role('alert')).to_contain_text('Check your password')
                # Reset only this test fixture's consumed step so browser generation
                # can use the same wall-clock step without sleeping for a new TOTP.
                def reset_step():
                    try:RootAuthenticator.objects.filter(user_id=user.pk).update(last_step=-1)
                    finally:close_old_connections()
                with ThreadPoolExecutor(max_workers=1) as pool:pool.submit(reset_step).result()
                page.get_by_label('Password',exact=True).fill('fixture-password')
                page.get_by_label('Fresh authenticator code',exact=True).fill(pyotp.TOTP(new_secret).now())
                page.get_by_role('button',name='Generate backup codes').click()
                expect(page.get_by_role('status').filter(has_text='New codes created')).to_be_visible()
                expect(page.locator('[aria-label="New backup codes"] li')).to_have_count(10)
                for width in (390,768,1440):
                    page.set_viewport_size({'width':width,'height':900})
                    if width < 768:
                        page.wait_for_function("document.querySelector('.sidebar').getBoundingClientRect().right <= 0")
                    else:
                        page.wait_for_function("document.querySelector('.sidebar').getBoundingClientRect().left >= 0")
                    self.assertTrue(page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
                    page.screenshot(path=str(output/f'{"owner" if owner else "customer"}-{width}.png'),full_page=True)
                page.goto(self.live_server_url+'/profile/security/')
                expect(page.locator('[aria-label="New backup codes"]')).to_have_count(0)
                self.assertEqual(errors,[]);page.close()
            browser.close()
