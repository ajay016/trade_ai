import sys
from datetime import UTC, datetime, timedelta
from unittest.mock import Mock, patch
from django.conf import settings
from django.test import TestCase, TransactionTestCase, override_settings
from django.utils import timezone

sys.path.insert(0, str(settings.BASE_DIR.parent / "src"))
from .fallback_api import FallbackFailure
from .fallback_service import process_once, reserve
from .live_signals import claim, ingest
from .models import SignalFallbackReview, SignalFallbackService
from .test_live_signals import LiveFixtures, payload


TEXT = "Square those longs here"
RESULT = {"outcome":"proposal","actions":[dict(action="close",scope="all_on_side",side="buy",
          allocation="all_open",price=None,condition=None,evidence=TEXT)]}

class OpenSessionFixtures(LiveFixtures):
    def setUp(self):
        # These tests run on weekends too. Put the simulated collector and
        # database receipt timestamps on the same open-session clock.
        self.clock = self.enterContext(patch("django.utils.timezone.now",
                                             return_value=datetime(2026, 12, 3, 12, tzinfo=UTC)))
        super().setUp()


@override_settings(REQUIRE_ROOT_MFA=False, REQUIRE_VERIFIED_EMAIL=False, SIGNAL_FALLBACK_MODE="observe")
class FallbackServiceTests(OpenSessionFixtures, TestCase):
    def setUp(self):
        super().setUp()
        self.start = timezone.now()
        self.api = Mock(return_value=RESULT)

    def publish(self, mid, **changes):
        ingest(self.stream.pk, self.publisher, payload(mid, **changes))

    def observe(self):
        return process_once(self.start, request=self.api)

    def take(self):
        return claim(self.a.pk, self.worker, self.lease.epoch)

    def test_weekend_message_never_reaches_http_or_replays_on_reopen(self):
        self.clock.return_value = datetime(2026, 12, 6, 23, 4, 59, tzinfo=UTC)
        self.publish(1, text="Come join the challenge")
        self.assertEqual(self.observe(), "gold_weekend_closed")
        self.clock.return_value += timedelta(seconds=1)
        self.assertEqual(self.observe(), "idle")
        self.api.assert_not_called()
        self.publish(2, text="Are you taking the $50,000 prize of FXCup home?")
        self.api.return_value = {"outcome":"no_instruction", "actions":[]}
        self.assertEqual(self.observe(), "no_instruction")
        self.api.assert_called_once()

    def test_session_closes_between_reservation_and_dispatch(self):
        self.clock.return_value = datetime(2026, 12, 4, 21, 57, 59, tzinfo=UTC)
        self.publish(1, text=TEXT)
        from . import fallback_service
        def close_after_reserve(*args):
            result = reserve(*args)
            self.clock.return_value += timedelta(seconds=1)
            return result
        with patch.object(fallback_service, "reserve", side_effect=close_after_reserve):
            self.assertEqual(self.observe(), "gold_weekend_closed")
        self.api.assert_not_called()

    def test_one_review_per_revision_and_owner_visibility(self):
        p = payload(text=TEXT)
        ingest(self.stream.pk, self.publisher, p)
        self.assertEqual(self.observe(), "proposal")
        import uuid
        ingest(self.stream.pk, self.publisher, dict(p,event_key=str(uuid.uuid4())))
        self.assertEqual(self.observe(), "duplicate")
        self.api.assert_called_once()
        self.assertNotIn("fallback_proposal", self.take())
        url = f"/accounts/{self.a.pk}/signals/"
        self.client.force_login(self.root)
        self.assertContains(self.client.get(url), "Square those longs here")
        self.client.force_login(self.a.owner)
        self.assertNotContains(self.client.get(url), "Channel interpretation")

    def test_declined_proposal_is_visible_only_to_the_owner(self):
        from .models import LiveSignalDelivery
        self.publish(1, text=TEXT)
        self.assertEqual(self.observe(), "proposal")
        LiveSignalDelivery.objects.filter(account=self.a).update(
            state="done", decision={"outcome": "NOT_PARSED_INITIAL_SIGNAL", "reason": "MISSING_SIGNAL_ENVELOPE"})
        url = f"/accounts/{self.a.pk}/signals/"
        self.client.force_login(self.root)
        self.assertContains(self.client.get(url), "AI suggested a trade update")
        self.client.force_login(self.a.owner)
        self.assertNotContains(self.client.get(url), "AI suggested a trade update")

    def test_no_http_in_claim_and_newer_receipt_invalidates_running_result(self):
        self.publish(1,text=TEXT)
        def receiving(*args):
            self.assertEqual(reserve(self.start, timezone.now())[0], "busy")
            self.assertEqual(self.take()["payload"]["text"], TEXT)
            self.publish(2,text="Close TP1 here")
            return RESULT
        self.api.side_effect = receiving
        self.assertEqual(self.observe(), "superseded")
        self.assertFalse(SignalFallbackReview.objects.get().proposal)
        self.assertEqual(self.observe(), "local_parser")

    def test_quota_breaker_and_no_replay(self):
        self.api.side_effect = FallbackFailure("quota_or_rate_limit")
        self.publish(1,text=TEXT)
        self.assertEqual(self.observe(), "quota_or_rate_limit")
        self.publish(2,text=TEXT)
        self.assertEqual(self.observe(), "cooldown")
        SignalFallbackService.objects.update(cooldown_until=self.start)
        self.assertEqual(self.observe(), "idle")
        self.publish(3,text="Close TP1 now")
        self.assertEqual(self.observe(), "local_parser")
        self.api.assert_called_once()

    def test_crashed_request_expires_without_a_second_call(self):
        self.publish(1,text=TEXT)
        self.assertEqual(reserve(self.start, timezone.now())[0], "running")
        self.assertEqual(reserve(self.start, timezone.now()+timedelta(seconds=12))[0], "idle")
        self.assertEqual(SignalFallbackReview.objects.get().state, "expired")

    def test_old_and_deleted_receipts_never_called(self):
        self.publish(1,text=TEXT,published_at=(self.start-timedelta(seconds=20)).isoformat())
        self.assertEqual(self.observe(),"expired")
        self.publish(1,text="",kind="delete",published_at=None)
        self.assertEqual(self.observe(),"ineligible_source")
        self.api.assert_not_called()

    def test_demo_delivery_requires_enrollment_and_local_model_agreement(self):
        self.publish(1,text=TEXT)
        with override_settings(SIGNAL_FALLBACK_MODE="demo",SIGNAL_FALLBACK_DEMO_ACCOUNTS={str(self.a.pk)}):
            self.assertEqual(self.take()["status"], "EMPTY")
            self.assertEqual(self.observe(),"proposal")
            self.assertEqual(self.take()["demo_fallback"],RESULT)

    def test_even_enrolled_real_account_gets_only_original_receipt(self):
        self.a.environment="live"
        self.a.save()
        self.publish(1,text=TEXT)
        self.observe()
        with override_settings(SIGNAL_FALLBACK_MODE="demo",SIGNAL_FALLBACK_DEMO_ACCOUNTS={str(self.a.pk)}):
            job = self.take()
            self.assertNotIn("demo_fallback", job)
            self.assertNotIn("fallback_proposal", job)

    def test_enrolled_demo_and_real_accounts_receive_same_proposal(self):
        from .live_signals import configure_route
        from .models import AccountRuntimeControl
        from .services import acquire_lease
        self.b.environment = "live"
        self.b.save(update_fields=["environment"])
        AccountRuntimeControl.objects.create(account=self.b,desired="running")
        configure_route(self.root,self.stream.pk,self.b.pk,True)
        real_lease = acquire_lease(self.b,self.worker,seconds=120)
        self.publish(1,text=TEXT)
        with override_settings(SIGNAL_FALLBACK_MODE="execute",SIGNAL_FALLBACK_ACCOUNTS={str(self.a.pk),str(self.b.pk)}):
            self.assertEqual(self.take()["status"], "EMPTY")
            self.assertEqual(claim(self.b.pk,self.worker,real_lease.epoch)["status"], "EMPTY")
            self.assertEqual(self.observe(), "proposal")
            for job in (self.take(), claim(self.b.pk,self.worker,real_lease.epoch)):
                self.assertEqual(job["fallback_proposal"], RESULT)
            self.api.assert_called_once()

    def test_execute_without_enrollment_delivers_only_original(self):
        self.publish(1,text=TEXT)
        self.observe()
        with override_settings(SIGNAL_FALLBACK_MODE="execute", SIGNAL_FALLBACK_ACCOUNTS=set()):
            self.assertNotIn("fallback_proposal", self.take())

    @override_settings(SIGNAL_FALLBACK_MODE="execute", SIGNAL_FALLBACK_ACCOUNTS={"*"})
    def test_multiline_stop_and_hold_have_to_agree_with_the_complete_source(self):
        stop, hold = "Shift your stop back to entry.", "Ride it out risk free."
        text = f"Running + 30 pips profit!\n\n{stop}\n\n{hold}"
        actions = [dict(RESULT['actions'][0], action=kind, scope="trade_group",
                        side="unspecified", evidence=line)
                   for kind, line in (("move_sl_to_entry", stop), ("hold", hold))]
        self.api.return_value = dict(outcome="proposal", actions=actions)
        self.publish(1, text=text)
        self.assertEqual(self.observe(), "proposal")
        self.assertEqual(self.take()["fallback_proposal"], self.api.return_value)

    @override_settings(SIGNAL_FALLBACK_MODE="execute", SIGNAL_FALLBACK_ACCOUNTS={"*"})
    def test_stop_and_changed_price_edit_do_not_wait_for_the_model(self):
        original = 'Move SL to 3595 for wicks.'
        self.publish(1, text=original, published_at=self.start.isoformat())
        self.assertEqual(self.take()['payload']['text'], original)
        self.assertEqual(self.observe(), 'local_parser')
        for text, expected in ((original, 'duplicate'), ('Move SL to 3596 for wicks.', 'local_parser')):
            self.publish(1, kind='edit', text=text, published_at=self.start.isoformat(),
                         edited_at=timezone.now().isoformat())
            self.assertEqual(self.observe(), expected)
        self.api.assert_not_called()

    @override_settings(SIGNAL_FALLBACK_MODE="execute", SIGNAL_FALLBACK_ACCOUNTS={"*"})
    def test_gold_exit_with_rationale_routes_immediately_without_model(self):
        text = ("Close gold sells now around entry.\n\nLet’s wait patiently for gold to move. "
                "I don’t like how it’s moving now.\n\nDon’t wanna take a big risk here.")
        self.publish(1, text=text)
        job = self.take()
        self.assertEqual(job["status"], "CLAIMED")
        self.assertEqual(job["payload"]["text"], text)
        self.assertNotIn("fallback_proposal", job)
        self.assertEqual(self.observe(), "local_parser")
        self.api.assert_not_called()

    @override_settings(SIGNAL_FALLBACK_MODE="execute", SIGNAL_FALLBACK_ACCOUNTS={"*"})
    def test_ai_side_exit_requires_the_original_entry_condition(self):
        text = "Unwind gold sells now around entry.\n\nLet’s wait patiently for gold to move."
        self.api.return_value = dict(outcome="proposal", actions=[
            dict(RESULT["actions"][0], side="sell", condition="around entry", evidence=text)])
        self.publish(1, text=text)
        self.assertEqual(self.take()["status"], "EMPTY")
        self.assertEqual(self.observe(), "proposal")
        self.assertEqual(self.take()["fallback_proposal"], self.api.return_value)

    @override_settings(SIGNAL_FALLBACK_MODE="execute", SIGNAL_FALLBACK_ACCOUNTS={"*"})
    def test_recognized_stop_with_partial_clause_does_not_wait_for_ai(self):
        self.publish(1, text="Running + 30 pips profit!\n\nTake some profits here.\n\n"
                             "Move SL back to entry.\n\nRide it out risk free.")
        self.assertEqual(self.take()["status"], "CLAIMED")
        self.assertEqual(self.observe(), "local_parser")
        self.api.assert_not_called()

    def test_all_active_routes_can_act_even_with_duplicate_capture(self):
        import uuid
        first = payload(1,text=TEXT)
        ingest(self.stream.pk,self.publisher,first)
        ingest(self.stream.pk,self.publisher,dict(first,event_key=str(uuid.uuid4()),observed_at=timezone.now().isoformat()))
        with override_settings(SIGNAL_FALLBACK_MODE="execute",SIGNAL_FALLBACK_ACCOUNTS={"*"}):
            self.assertEqual(self.observe(),"proposal")
            self.assertEqual(self.observe(),"duplicate")
            self.assertEqual(self.take()["fallback_proposal"],RESULT)
            self.api.assert_called_once()

    def test_optional_demo_lookup_failure_preserves_normal_delivery(self):
        from unittest.mock import patch
        from django.db import DatabaseError
        self.publish(1,text=TEXT)
        with override_settings(SIGNAL_FALLBACK_MODE="demo",SIGNAL_FALLBACK_DEMO_ACCOUNTS={str(self.a.pk)}):
            with patch("operations.fallback_service.fallback_delivery",side_effect=DatabaseError("fixture")):
                self.assertEqual(self.take()["payload"]["text"], TEXT)

    def test_three_timeouts_pause_paid_calls_but_local_routing_continues(self):
        self.api.side_effect = FallbackFailure("timeout")
        for mid in range(1,4):
            self.publish(mid,text=TEXT)
            self.assertEqual(self.observe(),"timeout")
        self.publish(4,text=TEXT)
        self.assertEqual(self.observe(),"cooldown")
        self.publish(5,text="TP1 hit")
        self.assertEqual(self.observe(),"local_parser")
        self.assertEqual(self.api.call_count,3)

    def test_transport_uses_remaining_source_time_and_never_retries_a_timed_out_revision(self):
        from .fallback_service import fallback_delivery
        self.publish(1, text=TEXT, published_at=(self.start-timedelta(seconds=1.4)).isoformat())
        self.clock.return_value += timedelta(seconds=0.2)
        self.api.side_effect = FallbackFailure("timeout")
        self.assertEqual(self.observe(), "timeout")
        self.assertAlmostEqual(self.api.call_args.args[4], 8.4)
        review = SignalFallbackReview.objects.get()
        self.assertFalse(review.proposal)
        self.assertEqual(fallback_delivery(review.receipt, timezone.now()), {})
        self.assertIsNone(SignalFallbackService.objects.get().active_review_id)
        self.assertEqual(self.observe(), "idle")
        self.api.assert_called_once()
        self.api.side_effect = None
        self.publish(2, text=TEXT)
        self.assertEqual(self.observe(), "proposal")
        self.assertEqual(self.api.call_args.args[4], 9)
        self.assertEqual(self.api.call_count, 2)

    def test_interpreter_reuses_session_after_timeout_and_closes_at_shutdown(self):
        from django.core.management import call_command
        from .management.commands import product_signal_fallback
        from unittest.mock import MagicMock
        session = MagicMock()
        session.__enter__.return_value = self.api
        self.api.side_effect = [FallbackFailure("timeout"), RESULT]
        self.publish(1, text=TEXT)
        def on_idle(seconds):
            if self.api.call_count == 1:
                self.publish(2, text=TEXT)
            else:
                raise KeyboardInterrupt
        with patch("operations.fallback_api.proposal_session", return_value=session) as make_session, \
                patch.object(product_signal_fallback, "close_old_connections"), \
                patch.object(product_signal_fallback, "time") as clock:
            clock.sleep.side_effect = on_idle
            with self.assertRaises(KeyboardInterrupt):
                call_command("product_signal_fallback")
        make_session.assert_called_once()
        session.__exit__.assert_called_once()
        self.assertEqual(list(SignalFallbackReview.objects.order_by("pk").values_list("state", flat=True)),
                         ["timeout", "proposal"])

    def test_expiry_between_http_and_commit_discards_the_proposal(self):
        self.publish(1, text=TEXT)
        def late(*args):
            self.clock.return_value += timedelta(seconds=10)
            return RESULT
        self.api.side_effect = late
        self.assertEqual(self.observe(), "expired")
        self.assertFalse(SignalFallbackReview.objects.get().proposal)
        self.assertEqual(self.observe(), "idle")
        self.api.assert_called_once()

    def test_new_known_message_ends_demo_wait(self):
        self.publish(1,text=TEXT)
        with override_settings(SIGNAL_FALLBACK_MODE="demo",SIGNAL_FALLBACK_DEMO_ACCOUNTS={str(self.a.pk)}):
            self.assertEqual(self.take()["status"],"EMPTY")
            self.publish(2,text="Close TP1 now")
            self.assertEqual(self.take()["status"],"CLAIMED")

    def test_reply_context_requires_prior_known_entry_in_same_channel(self):
        parent = "NEW TRADE IDEA\nXAUUSD BUY 3641\nTP 1 3645\nTP 2 3646\nTP 3 3665\nSL @ 3625\nTrade accordingly and only trade with money you can afford to LOSE."
        self.publish(1, text=parent)
        self.assertEqual(self.observe(), "local_parser")
        self.publish(2, text="Trim it", reply_to=1, reply_to_chat_id=-999)
        self.assertNotEqual(self.observe(), "proposal")
        self.publish(3, text="Trim it", reply_to=1)
        self.assertEqual(self.observe(), "proposal")
        self.assertEqual(self.api.call_args.args[1], {"trade_entry_side":"BUY"})

    def test_identical_edit_during_request_preserves_delivery_to_original(self):
        self.publish(1, text=TEXT)
        def cosmetic_edit(*args):
            self.publish(1, kind="edit", text=TEXT, edited_at=self.start.isoformat())
            return RESULT
        self.api.side_effect = cosmetic_edit
        self.assertEqual(self.observe(), "proposal")
        self.assertEqual(self.observe(), "duplicate")
        self.api.assert_called_once()
        with override_settings(SIGNAL_FALLBACK_MODE="execute",SIGNAL_FALLBACK_ACCOUNTS={str(self.a.pk)}):
            delivery = self.take()
            self.assertEqual(delivery["payload"]["kind"], "new")
            self.assertEqual(delivery["fallback_proposal"], RESULT)

    def test_edit_or_delete_while_model_is_running(self):
        for mid, kind in enumerate(("edit", "delete"), 20):
            self.publish(mid,text=TEXT)
            def replace(*args):
                self.publish(mid,kind=kind,text="" if kind=="delete" else "TP1 hit",
                             edited_at=timezone.now().isoformat() if kind=="edit" else None,
                             published_at=self.start.isoformat())
                return RESULT
            self.api.side_effect = replace
            self.assertEqual(self.observe(), "superseded")
            self.observe()


@override_settings(REQUIRE_ROOT_MFA=False, REQUIRE_VERIFIED_EMAIL=False, SIGNAL_FALLBACK_MODE="observe")
class FallbackIsolationTests(OpenSessionFixtures, TransactionTestCase):
    def test_outstanding_http_does_not_lock_ingest_lease_or_worker_ack(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Event
        from django.db import connections
        from .live_signals import acknowledge
        from .services import acquire_lease
        entered, release = Event(), Event()
        started = timezone.now()
        ingest(self.stream.pk,self.publisher,payload(1,text=TEXT))
        def slow(*args):
            entered.set()
            if not release.wait(8):
                raise AssertionError("Worker blocked by inference")
            raise FallbackFailure("quota_or_rate_limit")
        def interpret():
            try:
                return process_once(started,request=slow)
            finally:
                connections.close_all()
        with ThreadPoolExecutor(1) as pool:
            pending = pool.submit(interpret)
            try:
                self.assertTrue(entered.wait(4))
                self.assertEqual(process_once(started,request=slow), "busy")
                lease = acquire_lease(self.a,self.worker,seconds=120)
                self.assertEqual(lease.epoch,self.lease.epoch)
                ingest(self.stream.pk,self.publisher,payload(2,text="Close TP1 now"))
                for mid in (1,2):
                    job = claim(self.a.pk,self.worker,lease.epoch)
                    self.assertEqual(job["payload"]["message_id"],mid)
                    acknowledge(self.a.pk,self.worker,lease.epoch,job["delivery"],job["token"],"RECORDED")
            finally:
                release.set()
            self.assertEqual(pending.result(timeout=4),"quota_or_rate_limit")
