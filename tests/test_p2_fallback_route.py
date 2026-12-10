from datetime import datetime, timedelta
import unittest

from trading_app.p2.signals.fallback import gold_weekend_closed, model_text, observation, route


PROVIDER = "fxtradingvision_vip"


def event(text, stamp="2026-12-04T14:00:00+00:00", **changes):
    payload = dict(kind="new", capture_mode="LIVE_CAPTURE", message_id=19, text=text,
                   published_at=stamp, observed_at=stamp, reply_to=None, reply_to_chat_id=None)
    return observation(dict(payload, **changes), -123)


class Routing(unittest.TestCase):
    def test_known_text_stays_local(self):
        for text in ("TP1 hit", "Close TP1 now", "CLOSE NOW\nDON’T WANNA RISK", "Close here around entry",
                     "Move SL to 3670\n&\nOpen extra gold sells."):
            self.assertEqual(route(event(text), PROVIDER), "local_parser")

    def test_every_unrecognized_wording_is_eligible(self):
        for text in ("Nice work team", "Gold shorts closed at target",
                     "Are you taking the $50,000 prize of FXCup home?", "Trim it",
                     "Join our challenge!\nSlide the stop on the runner to 3640", "A" * 3000):
            with self.subTest(text=text[:50]):
                self.assertEqual(route(event(text), PROVIDER), "candidate")

    def test_source_and_privacy(self):
        self.assertEqual(route(event("Nice work", capture_mode="HISTORICAL_BACKFILL"), PROVIDER), "ineligible_source")
        self.assertEqual(route(event("my password is private"), PROVIDER), "ineligible_text")
        text = "Join at https://example.com/?key=private or contact person@example.org"
        self.assertEqual(route(event(text), PROVIDER), "candidate")
        self.assertEqual(model_text(text), "Join at [redacted] or contact [redacted]")

    def test_regular_and_dst_change_weekends(self):
        for close, reopen in (("2026-12-04T21:58", "2026-12-06T23:05"),
                              ("2026-07-03T20:58", "2026-07-05T22:05"),
                              ("2026-03-06T21:58", "2026-03-08T22:05"),
                              ("2026-10-30T20:58", "2026-11-01T23:05")):
            end, start = (datetime.fromisoformat(s + "+00:00") for s in (close, reopen))
            self.assertFalse(gold_weekend_closed(end - timedelta(microseconds=1)))
            self.assertTrue(gold_weekend_closed(end))
            self.assertTrue(gold_weekend_closed(start - timedelta(microseconds=1)))
            self.assertFalse(gold_weekend_closed(start))

    def test_receipt_and_dispatch_must_both_be_outside_weekend(self):
        sat = "2026-12-05T12:00:00+00:00"
        mon = datetime.fromisoformat("2026-12-07T06:00:00+00:00")
        self.assertEqual(route(event("Trim it", sat), PROVIDER, now=mon), "gold_weekend_closed")
        self.assertEqual(route(event("Trim it", kind="edit", edited_at=sat), PROVIDER, now=mon), "gold_weekend_closed")
        self.assertEqual(route(event("Trim it"), PROVIDER, now=datetime.fromisoformat(sat)), "gold_weekend_closed")
