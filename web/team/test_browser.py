from pathlib import Path

from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.test import Client, override_settings
from django.utils import timezone
from playwright.sync_api import sync_playwright, expect

from accounts.models import User
from operations.models import WorkerHost
from .models import Membership
from .test_access import enter, url, TEST_SETTINGS


@override_settings(**TEST_SETTINGS)
class TeamBrowser(StaticLiveServerTestCase):
    def test_owner_edits_and_member_refreshes(self):
        folder = Path(__file__).resolve().parents[2] / "data/product_platform/browser/team"
        folder.mkdir(parents=True, exist_ok=True)
        owner = User.objects.create_superuser("owner", "owner@example.test", first_name="Owner")
        user = User.objects.create_user("manager", "alex@example.test", first_name="Alex Morgan")
        m = Membership.objects.create(user=user, owner=owner, accepted_at=timezone.now(), grants={"limits":"read"})
        WorkerHost.objects.create(name="london", display_name="London", capacity=4, mode="mt5_readonly")
        self.client.force_login(owner)
        staff = Client()
        enter(staff, m)
        customer = User.objects.create_user("customer", "taylor@example.test", first_name="Taylor",
                                            email_verified_at=timezone.now())
        errors = []
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            def tab(client):
                tab = browser.new_page(viewport={"width":1440,"height":930})
                tab.context.add_cookies([dict(name="sessionid",value=client.cookies["sessionid"].value,url=self.live_server_url)])
                tab.on("pageerror", lambda e: errors.append(str(e)))
                tab.set_default_timeout(8000)
                return tab
            a, b = tab(self.client), tab(staff)
            a.goto(self.live_server_url + url("directory"))
            a.screenshot(path=str(folder/"directory.png"))
            a.set_viewport_size({"width":390, "height":844})
            a.screenshot(path=str(folder/"directory-mobile.png"),animations="disabled",full_page=True)
            self.assertTrue(a.locator(".tm-scroll").evaluate("el => el.scrollWidth <= el.clientWidth+1"))
            a.set_viewport_size({"width":1440, "height":930})
            a.locator(".tm-table").get_by_text("Permissions").click()
            expect(a.locator(".tm-switch").first).to_be_visible()
            for width in (1897, 1440, 390, 320):
                with self.subTest(width=width):
                    a.set_viewport_size({"width":width, "height":930})
                    workspace = a.locator(".workspace").bounding_box()
                    header = a.locator(".tm > .tm-head").bounding_box()
                    left = header["x"] - workspace["x"]
                    right = workspace["width"] - left - header["width"]
                    self.assertAlmostEqual(left, right, delta=1)
                    for selector in (".tm-tabs", ".tm-layout", ".tm-save"):
                        box = a.locator(selector).bounding_box()
                        self.assertAlmostEqual(box["x"], header["x"], delta=1, msg=selector)
                        self.assertAlmostEqual(box["width"], header["width"], delta=1, msg=selector)
                    if width == 1897:
                        a.screenshot(path=str(folder/"permissions-wide.png"), animations="disabled")
            a.set_viewport_size({"width":1440, "height":930})
            a.screenshot(path=str(folder/"permissions.png"))
            b.goto(self.live_server_url + url("home"))
            b.locator(".tm-grid").get_by_text("Windows terminal limits", exact=False).click()
            expect(b.locator("main")).to_contain_text("London")
            expect(b.locator("main")).not_to_contain_text("Edit limit")
            a.locator("[data-find]").fill("Windows terminal limits")
            a.locator("[data-permission=limits]").get_by_text("Read & write").click()
            expect(a.locator(".tm-risk")).to_be_visible()
            a.locator(".tm-risk input").check()
            a.get_by_role("button",name="Save changes").click()
            expect(a.locator(".tm-feedback")).to_contain_text("Permissions saved")
            b.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
            expect(b.locator(".tm-grid")).to_contain_text("Read & write")
            b.locator(".tm-grid a").click()
            b.locator(".tm-table").get_by_text("Edit limit").click()
            b.locator("#id_capacity").fill("3")
            b.locator("#id_acknowledge").check()
            b.locator("button[type=submit].tm-btn.primary").click()
            expect(b.locator(".tm-feedback")).to_contain_text("Changes saved")
            b.screenshot(path=str(folder/"limits.png"))
            for width in (390,320):
                a.set_viewport_size({"width":width,"height":844})
                a.screenshot(path=str(folder/f"phone-{width}.png"),animations="disabled")
                self.assertTrue(a.evaluate("document.documentElement.scrollWidth <= window.innerWidth+1"),
                    a.evaluate("""[...document.querySelectorAll('body *')].filter(e => e.getBoundingClientRect().right > window.innerWidth + 1)
                    .slice(0,12).map(e=>[e.tagName,e.className,e.getBoundingClientRect().right])"""))
            a.locator("[data-permission=limits]").get_by_text("Read only").click()
            a.get_by_role("button",name="Save changes").click()
            expect(a.locator(".tm-feedback")).to_contain_text("Permissions saved")
            b.reload()
            expect(b.locator("main")).not_to_contain_text("Edit limit")
            a.get_by_text("Activity history",exact=True).first.click()
            expect(a.locator(".tm-log").first).to_contain_text("Permissions changed")
            a.goto(self.live_server_url + url("directory"))
            a.get_by_role("link", name="Add existing customer").click()
            a.locator(".tm-picker .select2-selection").click()
            a.locator(".select2-container--open .select2-search__field").fill("taylor")
            result = a.locator(".select2-results__option").filter(has_text=customer.email)
            expect(result).to_be_visible()
            expect(a.locator(".select2-container--open .loading-results")).to_have_count(0)
            a.screenshot(path=str(folder/"picker-mobile.png"), animations="disabled")
            result.click()
            self.assertTrue(a.evaluate("document.documentElement.scrollWidth <= window.innerWidth+1"))
            a.set_viewport_size({"width":1440,"height":930})
            a.locator(".tm-picker [name=confirm]").check()
            a.screenshot(path=str(folder/"picker.png"))
            a.get_by_role("button", name="Add to team").click()
            expect(a.locator(".tm-feedback")).to_contain_text("Customer added")
            self.assertEqual(errors, [])
            browser.close()
        self.assertTrue(Membership.objects.filter(user=customer, accepted_at__isnull=False).exists())
        self.assertEqual(WorkerHost.objects.get(name="london").capacity,3)
