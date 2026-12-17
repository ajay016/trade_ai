import asyncio
import json
from time import monotonic
import unittest
import httpx
from .fallback_api import propose, proposal_session, validate, FallbackFailure


class ResponsesTests(unittest.TestCase):
    def test_total_deadline_cancels_slow_headers_once_and_next_call_works(self):
        requests = []

        async def send(request):
            requests.append("sent")
            if len(requests) == 1:
                try:
                    await asyncio.sleep(2)
                finally:
                    requests.append("cancelled")
            return httpx.Response(200, json={"status":"completed", "output":[{"type":"message",
                "content":[{"type":"output_text","text":'{"outcome":"no_instruction","actions":[]}'}]}]})

        with proposal_session(transport=httpx.MockTransport(send)) as check:
            start = monotonic()
            with self.assertRaisesRegex(FallbackFailure, "^timeout$"):
                check("Timeout fixture", None, "fixture", "fixture-model", 0.15)
            self.assertLess(monotonic() - start, 1.0)
            self.assertEqual(requests, ["sent", "cancelled"])
            self.assertEqual(check("Next", None, "fixture", "fixture-model", 1)["outcome"], "no_instruction")
        self.assertEqual(requests, ["sent", "cancelled", "sent"])

    def test_headers_and_body_share_one_deadline_and_stream_is_closed(self):
        events = []

        class Drip(httpx.AsyncByteStream):
            async def __aiter__(self):
                events.append("body")
                yield b"{"
                await asyncio.sleep(0.25)
                events.append("too late")
                yield b"}"

            async def aclose(self):
                events.append("closed")

        async def send(request):
            await asyncio.sleep(0.20)
            return httpx.Response(200, stream=Drip())

        with proposal_session(transport=httpx.MockTransport(send)) as check:
            with self.assertRaisesRegex(FallbackFailure, "^timeout$"):
                check("Stream fixture", None, "fixture", "fixture-model", 0.35)
        self.assertEqual(events, ["body", "closed"])

    def test_expired_budget_sends_nothing(self):
        with proposal_session(transport=httpx.MockTransport(lambda request: self.fail("sent"))) as check:
            with self.assertRaisesRegex(FallbackFailure, "^timeout$"):
                check("Expired", None, "fixture", "fixture-model", 0)

    def test_reasoning_effort_for_pilot_models(self):
        for model in ("gpt-6-luna", "gpt-6.1-terra", "gpt-4.1-mini"):
            with self.subTest(model=model):
                def inspect(request):
                    body = json.loads(request.content)
                    self.assertEqual(body["model"], model)
                    if model == "gpt-4.1-mini":
                        self.assertNotIn("reasoning", body)
                    else:
                        self.assertEqual(body["reasoning"], {"effort":"medium"})
                    return httpx.Response(200, json={"status":"completed", "output":[{"type":"message",
                        "content":[{"type":"output_text","text":'{"outcome":"no_instruction","actions":[]}'}]}]})
                propose("Target hit", None, "fixture", model, 1, transport=httpx.MockTransport(inspect))

    def request(self, fn):
        return propose("Square those longs here", None, "fixture-key", "fixture-model", 1,
                       transport=httpx.MockTransport(fn))

    def test_one_scoped_structured_request(self):
        def send(request):
            body = json.loads(request.content)
            self.assertFalse(body["store"])
            self.assertTrue(body["text"]["format"]["strict"])
            self.assertEqual(json.loads(body["input"]), {"message": "Square those longs here", "reply_context": None})
            return httpx.Response(200, json={"status": "completed", "output": [{"type": "message", "content": [
                {"type": "output_text", "text": '{"outcome":"unclear","actions":[]}'}]}]})
        self.assertEqual(self.request(send)["outcome"], "unclear")

    def test_failures_are_typed(self):
        with self.assertRaisesRegex(FallbackFailure, "insufficient_quota"):
            self.request(lambda r: httpx.Response(429,json={"error":{"code":"insufficient_quota"}}))
        for code, reason in ((401,"invalid_key"), (403,"permission_denied"), (429,"quota_or_rate_limit"),
                             (503,"service_error"), (302,"service_error"), (200,"invalid_output")):
            with self.subTest(code=code), self.assertRaisesRegex(FallbackFailure, reason):
                self.request(lambda r: httpx.Response(code, content=b""))

    def test_usage_is_retained_even_for_an_incomplete_answer(self):
        measured = []
        usage = {"input_tokens": 440, "output_tokens": 850}
        response = httpx.Response(200, json={"status":"incomplete", "usage":usage})
        with self.assertRaisesRegex(FallbackFailure, "incomplete"):
            propose("Unrecognized", None, "fixture", "fixture-model", 1, record_usage=measured.append,
                    transport=httpx.MockTransport(lambda request: response))
        self.assertEqual(measured, [usage])

    def test_refusal_and_timeout(self):
        def timeout(request):
            raise httpx.ReadTimeout("synthetic")
        with self.assertRaisesRegex(FallbackFailure, "timeout"):
            self.request(timeout)
        with self.assertRaisesRegex(FallbackFailure, "refusal"):
            self.request(lambda r: httpx.Response(200, json={"status":"completed","output":[
                {"type":"message","content":[{"type":"refusal"}]}]}))

    def test_source_prices_conditions_and_evidence_must_be_present(self):
        text = "Shift the stop to 3640"
        item = dict(action="move_sl", side="unspecified", scope="trade_group", allocation="all_open",
                    price="3640", condition=None, evidence=text)
        for changes in ({"price":"364"}, {"price":None}, {"evidence":"other trade"}, {"scope":"all_on_side"},
                        {"condition":"once TP1 closes"}, {"scope":"all_gold", "side":"sell"},
                        {"scope":"all_gold", "allocation":"tp2"}, {"action":"close"}, {"price":"-3"}, {"ticket":19}):
            with self.subTest(changes=changes), self.assertRaises(FallbackFailure):
                validate(dict(outcome="proposal", actions=[dict(item, **changes)]), text)
