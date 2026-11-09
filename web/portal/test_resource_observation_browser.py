from pathlib import Path
import re
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.test import override_settings
from playwright.sync_api import sync_playwright,expect
from operations.test_resource_observation import sample


@override_settings(REQUIRE_ROOT_MFA=False,REQUIRE_VERIFIED_EMAIL=False,
                   PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class ResourceObservationBrowserTests(StaticLiveServerTestCase):
    def test_start_progress_refresh_stop_finish_and_responsive_results(self):
        user=get_user_model().objects.create_superuser('owner','owner@example.test','fixture-password')
        output=Path(__file__).resolve().parents[2]/'data/product_platform/browser/resource_observation'
        output.mkdir(parents=True,exist_ok=True)
        with sync_playwright() as p,patch('operations.terminal_resources.measure',side_effect=sample):
            browser=p.chromium.launch();page=browser.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto(self.live_server_url+'/login/')
            page.get_by_label('Email',exact=True).fill(user.email);page.get_by_label('Password',exact=True).fill('fixture-password')
            page.get_by_role('button',name='Sign in',exact=True).click()
            page.goto(self.live_server_url+'/controllers/resources/')
            expect(page.get_by_role('heading',name='Observe CPU and memory over time',exact=True)).to_be_visible()
            expect(page.locator('#observation-stop')).to_be_hidden()
            navigations=[];page.on('framenavigated',lambda f:navigations.append(f.url) if f==page.main_frame else None)
            page.get_by_label('Observation duration',exact=True).select_option('30')
            page.get_by_label('Sample every',exact=True).select_option('10')
            page.get_by_role('button',name='Start observation',exact=True).click()
            expect(page.locator('#observation-status')).to_contain_text('1 of 3',timeout=10000)
            self.assertEqual(navigations,[])
            page.reload()
            expect(page.locator('#observation-status')).to_contain_text('Observing')
            navigations.clear()
            page.get_by_role('button',name='Stop observation',exact=True).click()
            expect(page.locator('#observation-status')).to_contain_text('Observation stopped')
            expect(page.locator('#observation-stop')).to_be_hidden()
            self.assertEqual(navigations,[])
            page.get_by_label('Observation duration',exact=True).select_option('30')
            page.get_by_label('Sample every',exact=True).select_option('10')
            page.get_by_role('button',name='Start observation',exact=True).click()
            expect(page.locator('#observation-status')).to_contain_text('Observation window ended',timeout=45000)
            expect(page.locator('#observation-status')).to_contain_text('3 of 3')
            expect(page.locator('#observation-stop')).to_be_hidden()
            expect(page.locator('#observation-results')).to_contain_text('Not approved by this observation')
            for width in (390,768,1440):
                page.set_viewport_size({'width':width,'height':900})
                page.wait_for_function("matchMedia('(max-width:767px)').matches ? document.querySelector('.sidebar').getBoundingClientRect().right <= 0 : document.querySelector('.sidebar').getBoundingClientRect().left >= 0")
                page.evaluate('window.scrollTo(0,0)')
                page.wait_for_function('window.scrollY === 0')
                self.assertTrue(page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
                page.screenshot(path=str(output/f'resources-{width}.png'),full_page=True)
            self.assertEqual(errors,[]);browser.close()
