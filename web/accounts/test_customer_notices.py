import json
from datetime import timedelta
from email import policy
from email.parser import BytesParser
from io import StringIO
from pathlib import Path
from smtplib import SMTPRecipientsRefused
from unittest.mock import patch
from uuid import uuid4

from django.core import mail
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.templatetags.static import static
from django.urls import reverse
from django.utils import timezone

from billing.background import perform
from .customer_notices import audience, deliver_batch, queue, State
from .models import CustomerNotice, NoticeDelivery, User
from .notice_text import render_delta


@override_settings(REQUIRE_ROOT_MFA=False, BILLING_EMAIL_ENABLED=True)
class CustomerNoticeTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_superuser("owner", "owner@example.test")
        self.user = self.make(1)
        self.client.force_login(self.owner)
        self.url = reverse("customer-emails")
        self.data = {"subject": "Service update", "body": "Hello\n\nCheck <b>access</b>.", "action": "preview"}

    def make(self, n, **kw):
        return User.objects.create_user(f"user{n}", f"u{n}@example.test", email_verified_at=timezone.now(), **kw)

    def queue(self):
        return queue(self.owner, uuid4(), self.data["subject"], self.data["body"], audience().count())

    def test_review_edit_send_and_double_submit(self):
        page = self.client.get(self.url)
        self.assertContains(page, "Preview email")
        preview = self.client.post(self.url, self.data)
        self.assertContains(preview, "&lt;b&gt;access&lt;/b&gt;")
        draft = preview.context["draft"]
        self.assertContains(self.client.post(self.url, {"action":"edit", "draft":draft}), "Service update")
        self.assertFalse(CustomerNotice.objects.exists())
        send = {"action":"send", "draft":draft, "body":"tampered"}
        first = self.client.post(self.url, send)
        self.assertEqual(first.url, self.client.post(self.url, send).url)
        self.assertEqual(CustomerNotice.objects.get().body, self.data["body"])
        self.assertEqual(NoticeDelivery.objects.count(), 1)
        self.assertEqual(len(mail.outbox), 0)
        self.assertContains(self.client.get(first.url), "In progress")
        self.assertContains(self.client.get(self.url), "0 of 1 accepted")

    @override_settings(MAILERS={"default":{"BACKEND":"django.core.mail.backends.smtp.EmailBackend",
                                         "OPTIONS":{"host":"mail.example.test", "use_tls":False}}})
    def test_quill_preview_edit_history_and_exact_smtp_bytes(self):
        ops = [
            {"insert": "Hello & welcome,\n\n\nWe’ll "},
            {"insert": "extend", "attributes": {"bold": True}},
            {"insert": " your trial.\n"},
            {"insert": "Line two", "attributes": {"italic": True, "underline": True}},
            {"insert": "\n\n• Literal <em> & 💬\n"},
            {"insert": "Account", "attributes": {"link": "https://example.test/?a=1&b=2"}},
            {"insert": "\nThanks!\n"},
        ]
        body = "Hello & welcome,\n\n\nWe’ll extend your trial.\nLine two\n\n• Literal <em> & 💬\nAccount\nThanks!"
        preview = self.client.post(self.url, {**self.data, "rich_body": json.dumps(ops)})
        fragment = render_delta(ops)[1]
        self.assertContains(preview, fragment)
        self.assertEqual(fragment.count("<br>"), 3)
        self.assertEqual(fragment.count("<p "), 9)
        self.assertIn("<strong>extend</strong>", fragment)
        self.assertIn("<u><em>Line two</em></u>", fragment)
        self.assertIn("&lt;em&gt; &amp;", fragment)
        self.assertIn('href="https://example.test/?a=1&amp;b=2"', fragment)
        draft = preview.context["draft"]
        edit = self.client.post(self.url, {"action":"edit", "draft":draft})
        self.assertEqual(edit.context["rich_body"], ops)
        send = self.client.post(self.url, {"action":"send", "draft":draft, "rich_body":"[]"})
        notice = CustomerNotice.objects.get()
        self.assertEqual((notice.body, notice.rich_body), (body, ops))
        self.assertContains(self.client.get(send.url), fragment)
        with patch("smtplib.SMTP") as smtp:
            deliver_batch()
        address, wire = smtp.return_value.sendmail.call_args.args[1:]
        self.assertEqual(address, [self.user.email])
        message = BytesParser(policy=policy.default).parsebytes(wire)
        self.assertEqual(message.get_content_type(), "multipart/alternative")
        plain_part, related = message.iter_parts()
        self.assertEqual(plain_part.get_content_type(), "text/plain")
        self.assertEqual(related.get_content_type(), "multipart/related")
        html_part, image = related.iter_parts()
        self.assertEqual(html_part.get_content_type(), "text/html")
        self.assertEqual(image.get_content_type(), "image/png")
        self.assertEqual(image.get_content_disposition(), "inline")
        self.assertIsNone(image.get_filename())
        logo_path = "portal/public/tradehum-email-logo.png"
        expected = (Path(__file__).resolve().parents[1] / "portal/static" / logo_path).read_bytes()
        self.assertTrue(expected.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertEqual(image.get_content(), expected)
        plain, html = [part.get_content().replace("\r\n", "\n") for part in (plain_part, html_part)]
        cid = "cid:" + image["Content-ID"].strip("<>")
        self.assertIn(f'<img src="{cid}"', html)
        self.assertEqual(html.count("<img "), 1)
        self.assertIn('alt="TradeHum"', html)
        self.assertEqual(plain.rstrip("\n"), body + "\n\nTradeHum\nService update for your TradeHum account.")
        self.assertIn(fragment, html)
        letter = html[html.index('<div class="letter"'):html.index('</body>')].strip()
        letter = letter.replace(cid, static(logo_path))
        self.assertContains(preview, letter)
        self.assertContains(self.client.get(send.url), letter)
        with self.assertRaises(ValidationError):
            queue(self.owner, notice.pk, notice.subject, body, 1, rich_body=[{"insert":body+"\n"}])

    def test_quill_lists_and_cli(self):
        ops = [{"insert":"One"}, {"insert":"\n", "attributes":{"list":"ordered"}},
               {"insert":"Two"}, {"insert":"\n", "attributes":{"list":"ordered"}},
               {"insert":"A"}, {"insert":"\n", "attributes":{"list":"bullet"}},
               {"insert":"End\n"}]
        plain, html = render_delta(ops)
        self.assertEqual(plain, "1. One\n2. Two\n• A\nEnd")
        self.assertEqual(html.count("<ol "), 1)
        self.assertIn("</ol><ul ", html)
        self.assertIn("</ul><p ", html)
        with patch("sys.stdin", StringIO(json.dumps(ops))):
            result = call_command("customer_notice", "--owner-id", str(self.owner.pk), "--reference",
                                  str(uuid4()), "--subject", "Hello", "--quill", stdout=StringIO())
        self.assertIn(plain, result)
        self.assertFalse(CustomerNotice.objects.exists())

    def test_reject_invalid_quill_without_falling_back_to_hidden_text(self):
        for ops in (None, [], [{"insert":" \n"}], [{"insert":"missing terminator"}],
                    [{"insert":"x"*5001+"\n"}], [{"insert":{"image":"https://example.test/"}}],
                    [{"delete":1}], [{"insert":"x\n","attributes":{"link":"javascript:alert(1)"}}],
                    [{"insert":"x\n","attributes":{"bold":"bad"}}],
                    [{"insert":"x\n","attributes":{"style":"display:none"}}]):
            response = self.client.post(self.url, {**self.data, "rich_body":json.dumps(ops)})
            self.assertTrue(response.context["error"])
            self.assertNotIn("draft", response.context)
        self.assertEqual(render_delta([{"insert":"x"*5000+"\n"}])[0], "x"*5000)
        self.assertFalse(CustomerNotice.objects.exists())

    def test_owner_only(self):
        report = reverse("customer-email-report", args=[self.queue().pk])
        for other in [self.user, User.objects.create_superuser("other", "other@example.test")]:
            self.client.force_login(other)
            self.assertEqual(self.client.get(self.url).status_code, 403)
            self.assertEqual(self.client.post(self.url, self.data).status_code, 403)
            self.assertEqual(self.client.get(report).status_code, 403)
            with self.assertRaises(PermissionDenied):
                queue(other, uuid4(), "Greetings", "Hello", 1)

    def test_fail_closed(self):
        for subject in ("", "x\r\nBcc: victim@example.test", "x"*141):
            with self.assertRaises(ValidationError):
                queue(self.owner, uuid4(), subject, "text", 1)
        self.assertContains(self.client.post(self.url, {"action":"send", "draft":"bad"}), "expired")
        draft = self.client.post(self.url, self.data).context["draft"]
        self.make(2)
        self.assertContains(self.client.post(self.url, {"action":"send","draft":draft}), "audience changed")
        self.assertFalse(CustomerNotice.objects.exists())
        self.assertFalse(NoticeDelivery.objects.exists())

    def test_scoped_batched_private_delivery(self):
        User.objects.create_user("unverified", "pending@example.test")
        self.make(2, is_staff=True)
        self.make(3, is_active=False)
        self.make(4, signup_pending=True)
        for i in range(5, 26):
            self.make(i)
        notice = self.queue()
        self.assertEqual(notice.deliveries.count(), 22)
        self.make(27)
        with patch("billing.notifications.deliver", return_value={}) as invoices:
            perform("billing_mail", timezone.now(), 100, 0)
            invoices.assert_called_once()
        self.assertEqual(len(mail.outbox), 20)
        deliver_batch()
        deliver_batch()
        self.assertEqual(len(mail.outbox), 22)
        self.assertEqual(len({m.to[0] for m in mail.outbox}), 22)
        self.assertTrue(all(len(m.recipients()) == 1 and m.to == m.recipients() for m in mail.outbox))
        self.assertIn("&lt;b&gt;", mail.outbox[0].alternatives[0].content)
        self.assertEqual(notice.deliveries.filter(state=State.SENT).count(), 22)
        report = reverse("customer-email-report", args=[notice.pk])
        self.assertContains(self.client.get(report+"?page=2&status=sent"), "11. u14")
        self.assertContains(self.client.get(report+"?status=skipped"), "No recipients")
        self.assertEqual(self.client.get(report+"?status=other").status_code, 400)

    def test_snapshot_across_multiple_insert_batches(self):
        User.objects.bulk_create([User(username=f"many{n}", email=f"many{n}@example.test",
                                       email_verified_at=timezone.now()) for n in range(511)])
        notice = self.queue()
        self.assertEqual(notice.deliveries.count(), 512)
        deliver_batch(limit=999)
        self.assertEqual(notice.deliveries.filter(state=State.PENDING).count(), 492)
        self.assertEqual(len(mail.outbox), 20)

    @override_settings(MAILERS={"default":{"BACKEND":"django.core.mail.backends.smtp.EmailBackend",
                                         "OPTIONS":{"host":"mail.example.test", "use_tls":False}}})
    def test_smtp_envelopes_share_connection_but_not_addresses(self):
        self.make(2)
        notice = self.queue()
        with patch("smtplib.SMTP") as smtp:
            deliver_batch()
            smtp.assert_called_once()
            calls = smtp.return_value.sendmail.call_args_list
            self.assertEqual([call.args[1] for call in calls], [["u1@example.test"], ["u2@example.test"]])
            self.assertNotIn(b"u2@example.test", calls[0].args[2])
            self.assertNotIn(b"u1@example.test", calls[1].args[2])
            logos = [BytesParser(policy=policy.default).parsebytes(c.args[2]).get_body(
                preferencelist=("related",)).get_payload(1) for c in calls]
            self.assertNotEqual(logos[0]["Content-ID"], logos[1]["Content-ID"])
            self.assertEqual(logos[0].get_content(), logos[1].get_content())
        self.assertEqual(notice.deliveries.filter(state=State.SENT).count(), 2)

    def test_reference_cannot_change_content(self):
        notice = self.queue()
        with self.assertRaises(ValidationError):
            queue(self.owner, notice.pk, "New subject", notice.body, 1)
        self.assertEqual(NoticeDelivery.objects.count(), 1)

    def test_recheck_recipient(self):
        disabled, deleted = self.make(2), self.make(3)
        notice = self.queue()
        deleted.delete()
        User.objects.filter(pk=disabled.pk).update(is_active=False)
        User.objects.filter(pk=self.user.pk).update(email="other@example.test")
        deliver_batch()
        self.assertEqual(notice.deliveries.filter(state=State.SKIPPED).count(), 3)
        self.assertEqual(len(mail.outbox), 0)

    def test_no_replay_on_interruption(self):
        self.make(2)
        notice = self.queue()
        notice.deliveries.filter(recipient=self.user.public_id).update(
            state=State.SENDING, attempted_at=timezone.now()-timedelta(minutes=6))
        with patch("accounts.customer_notices.build_email", side_effect=TimeoutError):
            deliver_batch()
        deliver_batch()
        self.assertEqual(notice.deliveries.filter(state=State.UNCERTAIN).count(), 2)
        self.assertEqual(len(mail.outbox), 0)

    def test_explicit_refusal_retries_bounded(self):
        row = self.queue().deliveries.get()
        refused = SMTPRecipientsRefused({self.user.email:(450, b"Temporary")})
        with patch("accounts.customer_notices.build_email", side_effect=refused):
            for state in [State.PENDING, State.PENDING, State.FAILED]:
                NoticeDelivery.objects.update(due_at=timezone.now())
                deliver_batch()
                row.refresh_from_db()
                self.assertEqual(row.state, state)
        self.assertEqual(row.attempts, 3)

    def test_later_history_and_cli(self):
        for n in range(11):
            queue(self.owner, uuid4(), f"Message {n}", "text", 1)
        self.assertContains(self.client.get(self.url+"?page=2"), "Message 0")
        ref = str(uuid4())
        args = ["customer_notice", "--owner-id", str(self.owner.pk), "--reference", ref, "--subject", "Test"]
        with patch("sys.stdin", StringIO("Test text")):
            self.assertIn("Preview only", call_command(*args, stdout=StringIO()))
        for _ in range(2):
            with patch("sys.stdin", StringIO("Test text")):
                call_command(*args, "--confirm-count", "1", stdout=StringIO())
        self.assertIn("pending", call_command(*args, "--status", stdout=StringIO()))
        self.assertEqual(CustomerNotice.objects.count(), 12)

    @override_settings(BILLING_EMAIL_ENABLED=False)
    def test_disabled(self):
        with self.assertRaises(ValidationError):
            self.queue()
        self.assertContains(self.client.get(self.url), "Email delivery is disabled")
