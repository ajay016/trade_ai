from dataclasses import replace
from datetime import UTC, datetime
from unittest import TestCase

from trading_app.p2.collection import read_allowed_batch
from trading_app.p2.schemas import CaptureMode, MessageEventKind, MessageObservation
from trading_app.p2.telegram_gateway.fake import FakeTelegramSource
from trading_app.services.p2_selftest import run_selftest


class P2ScaffoldTests(TestCase):
    def setUp(self) -> None:
        self.event = MessageObservation(
            transport="synthetic", chat_id=-1001, message_id=42,
            kind=MessageEventKind.NEW, capture_mode=CaptureMode.LIVE,
            observed_at=datetime(2026, 9, 6, 12, tzinfo=UTC), text="synthetic private text",
        )

    def test_allowlist_preserves_edits_deletes_and_arrival_order(self) -> None:
        edit = replace(self.event, kind=MessageEventKind.EDIT)
        delete = replace(self.event, kind=MessageEventKind.DELETE, text=None)
        source = FakeTelegramSource((self.event, replace(self.event, chat_id=-1002), edit, delete))
        self.assertEqual(
            read_allowed_batch(source, allowed_chat_ids=frozenset({-1001})),
            (self.event, edit, delete),
        )
        self.assertEqual(source.poll(), ())

    def test_empty_or_invalid_allowlist_rejects_before_consuming_source(self) -> None:
        source = FakeTelegramSource((self.event,))
        for ids in (frozenset(), frozenset({0}), frozenset({True})):
            with self.subTest(ids=ids), self.assertRaises(ValueError):
                read_allowed_batch(source, allowed_chat_ids=ids)
        self.assertEqual(source.poll(), (self.event,))

    def test_naive_timestamps_and_invalid_ids_are_rejected(self) -> None:
        for changes in (
            {"observed_at": datetime(2026, 9, 6)}, {"edited_at": datetime(2026, 9, 6)},
            {"chat_id": 0}, {"message_id": -1}, {"message_id": True},
            {"capture_mode": "LIVE_CAPTURE"}, {"text": 123},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                replace(self.event, **changes)

    def test_backfill_keeps_actual_observation_time(self) -> None:
        old = datetime(2026, 8, 1, tzinfo=UTC)
        event = replace(self.event, capture_mode=CaptureMode.BACKFILL, published_at=old)
        self.assertEqual(event.observed_at, self.event.observed_at)
        self.assertLess(event.published_at, event.observed_at)

    def test_identity_distinguishes_chats_and_transports_but_not_revisions(self) -> None:
        self.assertNotEqual(self.event.message_key, replace(self.event, chat_id=-1002).message_key)
        self.assertNotEqual(self.event.message_key, replace(self.event, transport="tdlib").message_key)
        self.assertEqual(
            self.event.message_key, replace(self.event, kind=MessageEventKind.EDIT).message_key,
        )

    def test_representation_does_not_print_message_content(self) -> None:
        event = replace(self.event, caption="synthetic private caption")
        self.assertNotIn("synthetic private", repr(event))

    def test_selftest_is_offline_and_reports_filtering(self) -> None:
        result = run_selftest()
        self.assertEqual(result["status"], "P2_SCAFFOLD_OK")
        self.assertEqual(result["allowed_events"], 3)
        self.assertEqual(result["filtered_events"], 1)
        for key in ("telegram_connected", "mt5_connected", "orders_enabled", "ml_training_performed"):
            self.assertIs(result[key], False)
