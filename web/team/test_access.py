from datetime import timedelta
from io import StringIO
from unittest.mock import patch

import pyotp
from cryptography.fernet import Fernet
from django.core import mail
from django.core.management import call_command, CommandError
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import User, RootAuthenticator
from billing.models import (BillingPolicy, CustomerAccessGrant, SalesEnquiry, PackageVersion,
                            Subscription, Invoice, PaymentAdjustment, HelpPublication, WebsitePolicy)
from operations.models import WorkerHost, PlatformControl, CapacitySettings, TrialRequest, AccountDeletion
from trading.models import Broker, TradingAccount
from . import services
from .models import Membership
from .policy import FEATURES

TEST_SETTINGS = dict(DEBUG=True, REQUIRE_ROOT_MFA=False, REQUIRE_VERIFIED_EMAIL=False,
                     IDENTITY_EMAIL_ENABLED=True, IDENTITY_PUBLIC_URL="https://tradehum.invalid",
                     MFA_ENCRYPTION_KEY=Fernet.generate_key().decode(),
                     MAILERS={"default": {"BACKEND":"django.core.mail.backends.locmem.EmailBackend"}})


def url(view, *args):
    return reverse("team:" + view, args=args)


def enter(client, member):
    device, _ = RootAuthenticator.objects.get_or_create(user=member.user, defaults=dict(confirmed=True))
    client.force_login(member.user, backend="accounts.backends.EmailBackend")
    session = client.session
    session["root_mfa_version"] = str(device.version)
    session.save()


def editor_data(m, **overrides):
    fields = {"level-" + k:overrides.get(k, m.level(k)) for k in FEATURES}
    return dict(fields, revision=m.revision, confirm_sensitive="yes")


@override_settings(**TEST_SETTINGS)
class TeamAccess(TestCase):
    def setUp(self):
        self.owner = User.objects.create_superuser("owner", "owner@example.test")
        self.customer = User.objects.create_user("customer", "customer@example.test")
        self.client.force_login(self.owner)
        self.staff = Client()
        staff = User.objects.create_user("admin", "team@example.test", first_name="Team")
        self.m = Membership.objects.create(owner=self.owner, user=staff, accepted_at=timezone.now())
        enter(self.staff, self.m)
        self.edit = url("permissions", self.m.pk)

    def grant(self, **levels):
        self.m, _ = services.change(self.owner, self.m.pk, self.m.revision, "permissions", levels)

    def submit(self, key, obj, verb, **kwargs):
        path = url("command", key, obj.pk, verb)
        preview = self.staff.get(path)
        self.assertEqual(preview.status_code, 200)
        return self.staff.post(path, {"ticket":preview.context["ticket"],"acknowledge":"on",**kwargs})

    def test_invitation_single_use_and_real_authenticator(self):
        response = self.client.post(url("invite"), {"name":"New admin", "email":"New@example.test"})
        member = Membership.objects.get(user__email="new@example.test")
        self.assertRedirects(response, url("permissions", member.pk))
        self.assertFalse(member.user.is_active)
        self.assertFalse(member.user.has_usable_password())
        self.assertFalse(member.grants)
        link = url("accept", member.pk)
        body = mail.outbox[0].body
        self.assertIn("https://tradehum.invalid" + link, body)
        code = body.split("code is ")[1].split()[0]
        self.assertNotIn(code, member.digest)
        c = Client()
        self.assertContains(c.get(link), "Join TradeHum")
        password = "Login_" + Fernet.generate_key().decode()
        data = dict(code=code, password=password, repeat=password)
        self.assertContains(c.post(link, data), "Your login is ready")
        self.assertContains(c.post(link, data), "invalid or expired")
        self.assertRedirects(c.post("/login/", {"email":member.user.email, "password":password}),
                             "/login/verify/", fetch_redirect_response=False)
        verify = c.get("/login/verify/")
        self.assertFalse(verify.context["can_email"])
        otp = pyotp.TOTP(verify.context["setup_secret"]).now()
        self.assertRedirects(c.post("/login/verify/", {"otp":otp}), url("home"))
        self.assertContains(c.get(url("home")), "No features assigned")
        self.assertContains(c.get("/accounts/"), "1 included team account")
        self.assertFalse(member.user.is_superuser)

    def test_delivery_failure_expiry_resend_and_identity_conflict(self):
        with self.assertRaises(ValidationError):
            services.invite(self.owner, self.customer.email.upper(), "Duplicate")
        with self.settings(IDENTITY_EMAIL_ENABLED=False):
            m, sent = services.invite(self.owner, "invited@example.test", "New")
        self.assertFalse(sent)
        m.refresh_from_db()
        self.assertFalse(m.digest)
        self.assertContains(self.client.get(url("permissions",m.pk)),"Invitation not delivered")
        m, sent = services.change(self.owner, m.pk, m.revision, "resend")
        self.assertTrue(sent)
        code = mail.outbox[-1].body.split("code is ")[1].split()[0]
        m.expires = timezone.now() - timedelta(seconds=1)
        m.save()
        self.assertContains(self.client.get(url("directory")),"Invitation expired")
        with self.assertRaises(ValidationError):
            services.accept(m.pk, code, "pass", "pass")
        m, _ = services.change(self.owner, m.pk, m.revision, "resend")
        with self.assertRaises(ValidationError):
            services.accept(m.pk, code, "pass", "pass")
        self.assertFalse(m.user.is_active)

    def test_primary_owner_only_and_customer_separation(self):
        from accounts.views import user_data
        self.assertEqual(user_data(self.m.user)["role"],"team")
        other = User.objects.create_superuser("other", "other@example.test")
        for actor in (other, self.customer, self.m.user):
            self.client.force_login(actor)
            self.assertIn(self.client.get(url("directory")).status_code, (302,403))
            with self.assertRaises(PermissionDenied):
                services.change(actor, self.m.pk, 1, "permissions", {"entries":"write"})
        self.assertEqual(self.staff.get(self.edit).status_code, 403)
        self.assertEqual(self.staff.get("/api/v1/session/").status_code, 403)
        self.assertEqual(self.staff.get("/admin/").status_code, 403)
        self.assertEqual(self.staff.get("/profile/security/").status_code, 200)
        self.client.force_login(self.owner)
        self.assertContains(self.client.get(url("directory")), self.m.user.email)
        from billing.customer_access_views import registered_customers
        self.assertFalse(registered_customers().filter(pk=self.m.user.pk).exists())
        from billing.customer_access import set_membership
        with self.assertRaises(ValidationError):
            set_membership(self.owner, "sandbox", self.m.user.email, add=True)
        self.grant(customers="write")
        listing = self.staff.get(url("feature","customers"))
        self.assertContains(listing, self.customer.email)
        self.assertNotContains(listing, "Team management")
        self.assertNotContains(listing, self.owner.email)
        for user in (self.owner, self.m.user, other):
            self.assertEqual(self.staff.get(url("command","customers",user.pk,"edit-name")).status_code,404)
        self.assertEqual(self.staff.post(url("command","customers",self.customer.pk,"delete-user")).status_code,403)

    def test_every_permission_and_denied_writes(self):
        listing = self.client.get(self.edit)
        self.assertEqual(listing.status_code, 200)
        for key in FEATURES:
            self.assertEqual(self.staff.get(url("feature",key)).status_code,403)
            self.assertContains(listing, f'name="level-{key}"')
        self.grant(**{k:"read" for k in FEATURES})
        for key, rule in FEATURES.items():
            with self.subTest(key=key):
                response = self.staff.get(url("feature",key))
                self.assertEqual(response.status_code,200)
                self.assertContains(response, "Read only")
                self.assertIn("no-store",response["Cache-Control"])
                for verb in rule.actions:
                    path = url("command",key,"1",verb)
                    self.assertEqual(self.staff.get(path).status_code,403)
                    self.assertEqual(self.staff.post(path,{"acknowledge":"on"}).status_code,403)
        self.assertFalse(PlatformControl.objects.exists())
        for grants in ({"no-such-feature":"write"},{"customers":"root"},{"reports":"write"}):
            with self.assertRaises(ValidationError):
                self.grant(**grants)

    def test_both_directions_stale_editor_and_forged_actions(self):
        host = WorkerHost.objects.create(name="host-east", mode="mt5_readonly",capacity=3)
        path = url("command", "limits", host.pk, "resize")
        self.grant(limits="read")
        self.assertEqual(self.staff.post(path).status_code,403)
        previous = editor_data(self.m, limits="write")
        self.client.post(self.edit, {**previous,"confirm_sensitive":""})
        self.m.refresh_from_db()
        self.assertEqual(self.m.level("limits"), "read")
        self.client.post(self.edit, previous)
        self.m.refresh_from_db()
        self.assertEqual(self.m.level("limits"), "write")
        self.assertEqual(self.staff.get(url("version")).json()["revision"],self.m.revision)
        self.client.post(self.edit, {**previous, "level-entries":"write"})
        self.m.refresh_from_db()
        self.assertEqual(self.m.level("entries"), "none")
        ticket = self.staff.get(path).context["ticket"]
        fields = dict(ticket=ticket, acknowledge="on", capacity=2)
        self.staff.post(url("command","limits",host.pk,"rename"),{**fields, "name":"Forged"})
        self.staff.post(path,fields)
        host.refresh_from_db()
        self.assertEqual((host.display_name, host.capacity), ("",2))
        self.assertEqual(self.m.events.get(action="Edit limit").actor,self.m.user)
        self.assertEqual(self.staff.post(url("command","servers",host.pk,"drain")).status_code,403)
        stale = self.staff.get(path).context["ticket"]
        self.client.post(self.edit, editor_data(self.m,limits="read"))
        self.assertEqual(self.staff.post(path,{**fields, "ticket":stale,"capacity":1}).status_code,403)
        self.m.refresh_from_db()
        self.grant(limits="write")
        self.staff.post(path, {**fields,"ticket":stale,"capacity":1})
        host.refresh_from_db()
        self.assertEqual(host.capacity,2)
        self.grant()
        self.assertEqual(self.staff.get(url("feature","limits")).status_code,403)
        self.assertContains(self.client.get(url("history",self.m.pk)), "Edit limit")

    def test_suspend_restore_invalidates_old_session(self):
        self.grant(enquiries="write")
        for action in ("suspend","resume"):
            path = url("manage",self.m.pk,action)
            self.assertEqual(self.client.get(path).status_code,200)
            self.client.post(path,{"revision":self.m.revision})
            self.m.refresh_from_db()
        self.assertRedirects(self.staff.get(url("home")), "/login/", fetch_redirect_response=False)
        enter(self.staff,self.m)
        self.assertEqual(self.staff.get(url("home")).status_code,200)
        self.staff.force_login(self.m.user)
        session = self.staff.session
        session.pop("root_mfa_version", None)
        session.save()
        self.assertEqual(self.staff.get(url("home")).status_code,302)

    def test_customer_and_broker_changes_cannot_be_replayed(self):
        self.grant(customers="write",access="write",enquiries="write",brokers="write")
        self.submit("customers", self.customer, "edit-name", first_name="Changed", is_superuser="1")
        self.customer.refresh_from_db()
        self.assertFalse(self.customer.is_superuser)
        self.assertEqual(self.customer.first_name,"Changed")
        self.submit("access",self.customer,"sandbox")
        self.assertTrue(CustomerAccessGrant.objects.filter(tester=self.customer).exists())
        enquiry = SalesEnquiry.objects.create(customer=self.customer,accounts=2,message="More accounts")
        self.submit("enquiries",enquiry,"review")
        enquiry.refresh_from_db()
        self.assertIsNotNone(enquiry.reviewed_at)
        broker = Broker.objects.create(name="Example")
        path = url("command","brokers",broker.pk,"broker")
        fields = dict(acknowledge="on", ticket=self.staff.get(path).context["ticket"])
        self.staff.post(path,fields)
        self.staff.post(path,fields)
        broker.refresh_from_db()
        self.assertFalse(broker.active)

    def test_sensitive_controls_separate_confirmed_scope(self):
        self.grant(entries="write")
        self.assertEqual(self.staff.post(url("command","close",1,"close")).status_code,403)
        self.submit("entries",PlatformControl(pk=1),"entries",phrase="wrong")
        self.assertFalse(PlatformControl.objects.exists())
        self.submit("entries",PlatformControl(pk=1),"entries",phrase="CHANGE ENTRIES")
        self.assertFalse(PlatformControl.objects.get().entries_blocked)
        self.grant(close="write")
        with patch("operations.close_all.request") as close:
            self.submit("close",PlatformControl(pk=1),"close",reason="Test",phrase="wrong")
            close.assert_not_called()
            self.submit("close",PlatformControl(pk=1),"close",reason="Test",phrase="CLOSE ALL")
            close.assert_called_once()
            self.assertEqual(close.call_args.kwargs,dict(confirmed=True,include_real=True))

    def test_remove_unused_customer_and_protect_linked_records(self):
        self.grant(**{"delete-customers":"write","remove-accounts":"write"})
        fresh = User.objects.create_user("unused","unused@example.test")
        self.submit("delete-customers",fresh,"delete-user",phrase=fresh.email)
        self.assertFalse(User.objects.filter(pk=fresh.pk).exists())
        account = TradingAccount.objects.create(owner=self.customer,label="Account")
        self.submit("delete-customers",self.customer,"delete-user",phrase=self.customer.email)
        self.assertTrue(User.objects.filter(pk=self.customer.pk).exists())
        self.submit("remove-accounts",account,"delete-account",phrase="Wrong name")
        self.assertFalse(AccountDeletion.objects.filter(account=account).exists())
        # TestCase rolls back the on-commit wake-up. No remote cleanup runs here.
        self.submit("remove-accounts",account,"delete-account",phrase=account.label)
        self.assertTrue(AccountDeletion.objects.filter(account=account).exists())

    def test_page_two_filtered_team_and_feature_history(self):
        for i in range(12):
            user = User.objects.create_user(f"p{i}",f"p{i}@example.test",first_name="Review")
            Membership.objects.create(user=user,owner=self.owner)
            services.event(self.m, self.owner, "Logged change")
            User.objects.create_user(f"client{i}",f"client{i}@example.test")
        for path, query in ((url("directory"),"Review"),(url("history",self.m.pk),"Logged change")):
            response = self.client.get(path,{"page":2,"q":query})
            self.assertEqual(response.context["paging"]["start"],11)
            self.assertEqual(len(response.context["rows"]),2)
        self.grant(customers="read")
        response = self.staff.get(url("feature","customers"),{"page":2,"q":"client"})
        self.assertEqual(response.context["paging"]["start"],11)
        self.assertEqual(len(response.context["rows"]),2)
        self.assertEqual(self.staff.get(url("feature","customers"),{"page_size":10000}).status_code,400)

    def test_real_owner_cli_uses_same_revision_and_audit(self):
        log = StringIO()
        def run(action, *args):
            call_command("team_access", action, "--owner", self.owner.email,
                         "--member", str(self.m.pk), *args, stdout=log)
        run("features")
        run("list")
        run("set","--revision","1","--grant","limits=read")
        with self.assertRaises(CommandError):
            run("set","--revision","1","--grant","limits=none")
        with self.assertRaises(CommandError):
            run("set","--revision","2","--grant","entries=write")
        run("set","--revision","2","--grant","limits=write","--confirm-sensitive")
        run("show")
        run("history")
        self.assertIn("limits=write",log.getvalue())
        self.assertIn("Permissions changed",log.getvalue())
        self.assertNotIn("digest",log.getvalue())
        with self.assertRaises(CommandError):
            call_command("team_access","list","--owner",self.m.user.email, stdout=log)

    def test_policy_publication_and_notification_recipient_separation(self):
        from portal.guides import BY_SLUG
        self.grant(**{"pages":"write","help":"write","notifications":"write",
                      "monthly":"write","trial-settings":"write"})
        policy, _ = WebsitePolicy.objects.get_or_create(slug="terms", defaults={"body":"Terms"})
        self.submit("pages",policy,"publish",body="<script>unsafe()</script><p>New policy</p>")
        policy.refresh_from_db()
        self.assertIn("New policy",policy.body)
        self.assertNotIn("<script>",policy.body)
        publication = HelpPublication(pk=1)
        self.submit("help",publication,"help",revision=0,telegram="@example_team", **{s:"" for s in BY_SLUG})
        self.assertEqual(HelpPublication.objects.get(pk=1).telegram,"example_team")
        billing = BillingPolicy(pk=1)
        self.submit("monthly",billing,"monthly",automatic_grace_days=2,max_extension_days=10)
        self.submit("trial-settings",billing,"trial-settings",trial_enabled="on",trial_days=5,trial_account_limit=2)
        saved = BillingPolicy.objects.get(pk=1)
        self.assertEqual((saved.automatic_grace_days,saved.trial_days),(2,5))
        self.submit("notifications",CapacitySettings(pk=1),"notifications",email_enabled="on",
                    extra_emails="private@example.test",telegram_chat="")
        self.assertEqual(CapacitySettings.objects.get(pk=1).extra_emails,"private@example.test")
        self.grant(notifications="read")
        response = self.staff.get(url("feature","notifications"))
        self.assertNotContains(response,"private@example.test")
        self.assertNotContains(response,"Invoice history")
        self.assertNotContains(response,"Trading history")

    def test_packages_and_recording_external_refund(self):
        self.grant(plans="write", refunds="write")
        plan = PackageVersion.objects.create(name="Package A", mode="fixed", price=10)
        self.submit("plans",plan,"availability")
        plan.refresh_from_db()
        self.assertFalse(plan.active)
        self.submit("plans",plan,"terms",name="Package A",mode="fixed",price="14.00",currency="USD",bundle_size=2)
        plan.refresh_from_db()
        self.assertEqual(plan.price,14)
        now = timezone.now()
        start = now - timedelta(days=2)
        end = start + timedelta(days=30)
        sub = Subscription.objects.create(owner=self.customer,package=plan)
        invoice = Invoice.objects.create(subscription=sub, period_start=start,period_end=end,
                                         access_end=end,maximum_access_end=end,amount=14,currency="USD",paid_at=start)
        self.submit("refunds",invoice,"refund",amount="2.00",reason="Recorded correction",reference="fixture-ref",
                    refunded_at=(now-timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M"))
        self.assertEqual(PaymentAdjustment.objects.get(invoice=invoice).amount,2)
        self.assertFalse(mail.outbox)

    def test_trial_decisions_and_admissions(self):
        from tests.trial_fixtures import trial_host
        self.grant(trials="write",servers="write",limits="write")
        _,host = trial_host(self.owner)
        self.submit("limits",host,"rename",name="Test host")
        self.submit("servers",host,"drain")
        host.refresh_from_db()
        self.assertTrue(host.draining)
        self.assertEqual(host.display_name,"Test host")
        plan = PackageVersion.objects.create(name="Test", mode="fixed", price=10)
        trial = TrialRequest.objects.create(owner=self.customer,package=plan,slots=1)
        self.submit("trials",trial,"approve")
        trial.refresh_from_db()
        self.assertEqual(trial.state,"pending")
        self.submit("servers",host,"resume")
        self.submit("trials",trial,"approve")
        trial.refresh_from_db()
        self.assertEqual(trial.state,"approved")
        other = User.objects.create_user("other","other@example.test")
        second = TrialRequest.objects.create(owner=other,package=plan,slots=1)
        self.submit("trials",second,"decline")
        second.refresh_from_db()
        self.assertEqual(second.state,"declined")
        self.assertFalse(mail.outbox)

    def test_csrf_raw_urls_and_fail_closed_account_state(self):
        locked = Client(enforce_csrf_checks=True)
        enter(locked,self.m)
        self.grant(**{k:"write" if r.actions else "read" for k,r in FEATURES.items()})
        for path in ("/users/","/billing/","/accounts/","/controllers/","/admin/","/api/v1/accounts/",
                     url("invite"), url("directory"), self.edit, url("manage", self.m.pk, "suspend")):
            self.assertEqual(self.staff.get(path).status_code,403)
            self.assertEqual(self.staff.post(path).status_code,403)
        path = url("command","entries","1","entries")
        ticket = locked.get(path).context["ticket"]
        self.assertEqual(locked.post(path,dict(ticket=ticket,acknowledge="on",phrase="CHANGE ENTRIES")).status_code,403)
        self.assertFalse(PlatformControl.objects.exists())
        self.owner.is_active=False
        self.owner.save(update_fields=["is_active"])
        self.assertEqual(self.staff.get(url("home")).status_code,302)

    def test_unrelated_permission_edit_stale_ticket_and_hidden_row(self):
        self.grant(customers="write",servers="read")
        path = url("command","customers",self.customer.pk,"edit-name")
        ticket = self.staff.get(path).context["ticket"]
        self.client.post(self.edit,editor_data(self.m,servers="none"))
        self.staff.post(path,dict(ticket=ticket,acknowledge="on",first_name="Stale"))
        self.customer.refresh_from_db()
        self.assertEqual(self.customer.first_name,"")
        self.assertFalse(self.m.events.filter(action="Edit name").exists())
        self.assertNotContains(self.staff.get(url("home")), "Server assignments")
        self.assertEqual(self.staff.get(url("feature","servers")).status_code,403)

    def test_pending_invitation_suspension_and_recovery(self):
        member, _ = services.invite(self.owner,"before@example.test","Pending")
        code = mail.outbox[-1].body.split("code is ")[1].split()[0]
        password = Fernet.generate_key().decode()
        member, _ = services.change(self.owner,member.pk,member.revision,"suspend")
        with self.assertRaises(ValidationError):
            services.accept(member.pk,code,password,password)
        member, _ = services.change(self.owner,member.pk,member.revision,"resume")
        self.assertFalse(member.user.is_active)
        with self.assertRaises(ValidationError):
            services.accept(member.pk,code,password,password)
        replacement = mail.outbox[-1].body.split("code is ")[1].split()[0]
        services.accept(member.pk,replacement,password,password)
        member.refresh_from_db()
        self.assertEqual(member.state,"Active")
        self.assertFalse(member.digest)
        self.assertNotContains(self.client.get(url("history",member.pk)), replacement)
