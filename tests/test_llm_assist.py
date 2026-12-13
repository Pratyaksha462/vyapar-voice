"""U1: validated LLM assist and validated reword. Every test uses a fake HTTP client: nothing here touches a network or a key.

What must hold:
* A suggestion is believed only if what was SAID backs every part of it (numbers, currency, an explicit per-piece / total cue).
  Any mismatch discards the whole suggestion.
* It is NEVER applied: the route returns the rules' own reading plus `assist_suggestion`; only a confirmed sentence is drafted.
* 3 s timeout, a cache, a circuit breaker (3 failures -> off for 60 s), the existing `llm` rate-limit bucket.
* Only the spoken text goes out (no phone, e-mail, link, id, name field, profile or device id).
* The model may reword a quote only if the numbers, currencies and months are the deterministic draft's and no promise appears.
* Both features are OFF unless their flag is set.
"""

import asyncio
import json
import os
import re
import sqlite3
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

try:
    import httpx  # noqa: F401
except ImportError:
    sys.modules["httpx"] = types.ModuleType("httpx")

from app import engine, llm_assist, llm_config  # noqa: E402

try:
    from fastapi.testclient import TestClient
    import app.main as main_mod

    HAS_FASTAPI = True
except ImportError:
    HAS_FASTAPI = False

KEY = "fake-assist-key-for-tests"
ENV_NAMES = ("LLM_API_KEY", "LLM_BASE_URL", "LLM_MODEL", "OPENAI_API_KEY", "OPENAI_BASE_URL", "OPENAI_MODEL", "ASR_API_KEY",
             "LLM_ASSIST", "LLM_REWORD", "LLM_ASSIST_EXAMPLES", "VYAPAR_TODAY")
LATIN = re.compile(r"[A-Za-z]")


def slots(**over):
    base = {"quantity": None, "unit": None, "price": None, "currency": None, "price_basis": "unknown", "lead_days": None,
            "product": None, "intent": "unknown"}
    base.update(over)
    return base


GOOD = dict(quantity=50, unit="piece", price=1200, currency="INR", price_basis="unit", lead_days=14, intent="quote")


def run(coro):
    return asyncio.new_event_loop().run_until_complete(coro)


class _Resp:
    def __init__(self, payload, status=200):
        self.payload, self.status_code = payload, status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")

    def json(self):
        return self.payload


class FakeLLM:
    """A stand-in for the HTTP client. Records every request; answers with `reply` (a dict) unless told to be slow or to fail."""

    def __init__(self, reply=None, *, delay=0.0, exc=None, status=200, content=None):
        self.reply, self.delay, self.exc, self.status, self.content = reply, delay, exc, status, content
        self.calls = []

    async def post(self, url, headers=None, json=None):
        self.calls.append({"url": url, "headers": dict(headers or {}), "json": json})
        if self.delay:
            await asyncio.sleep(self.delay)
        if self.exc:
            raise self.exc
        body = self.content if self.content is not None else __import__("json").dumps(self.reply)
        return _Resp({"choices": [{"message": {"content": body}}]}, self.status)

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False


class Clock:
    def __init__(self, t=1000.0):
        self.t = t

    def __call__(self):
        return self.t


class EnvCase(unittest.TestCase):
    def setUp(self):
        self._saved = {k: os.environ.get(k) for k in ENV_NAMES}
        for k in ENV_NAMES:
            os.environ.pop(k, None)
        os.environ.update({"LLM_API_KEY": KEY, "LLM_BASE_URL": "https://llm.example/v1", "LLM_MODEL": "test-model", "LLM_ASSIST": "1",
                           "VYAPAR_TODAY": "2026-12-11"})
        llm_assist.reset()
        self.addCleanup(self._restore)

    def _restore(self):
        for k, v in self._saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        llm_assist.reset()


# ---------------------------------------------------------------------------
# The validator
# ---------------------------------------------------------------------------
class TestWhenTheModelIsAsked(EnvCase):
    def asked(self, text, lang="hi"):
        os.environ.pop("VYAPAR_TODAY", None)
        result = run(engine.generate_b2b_draft(text, lang))
        return llm_assist.has_unplaced_numbers(text, result["entities"]), result

    def test_a_number_the_rules_could_not_place_triggers_it(self):
        self.assertTrue(self.asked("tu 1200 bol aur 50 bhej")[0])
        self.assertTrue(self.asked("40 pieces 500 rupees each 7")[0])
        self.assertTrue(self.asked("ek piece ka daam 800 rupees, 20 pieces, 10 din")[0], "the rules read '1 piece' and left the 20: a real misread")

    def test_clean_phrases_never_trigger_it_including_one_piece_prices(self):
        for text in ("50 pieces 1200 rupees each 2 weeks", "अच्छा, एक पीस का दाम पंद्रह हज़ार रुपये, चार साड़ियां, 2 हफ्ते में डिलीवरी",
                     "20 pieces 800 rupees each 10 din", "1 piece 500 rupees", "कुल मिलाकर चालीस हज़ार रुपये में तीन पीस."):
            self.assertFalse(self.asked(text)[0], text)

    def test_the_whole_clean_gold_set_costs_no_model_call(self):
        os.environ.pop("VYAPAR_TODAY", None)
        rows = [json.loads(l) for l in (ROOT / "dataset" / "negotiation_gold.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
        scripts = {"hi-deva": "hi", "hi-latn": "hi", "en": "hi", "mr-deva": "mr", "gu-gujr": "gu"}
        triggered = [r["id"] for r in rows if llm_assist.has_unplaced_numbers(
            r["utterance"], run(engine.generate_b2b_draft(r["utterance"], scripts.get(r["script"], "hi")))["entities"])]
        self.assertEqual(triggered, [], "the rules read these correctly: the model is never asked about them")


class TestWhatTheTranscriptMustBack(EnvCase):
    def check(self, transcript, **over):
        return llm_assist.validate_slots(slots(**{**GOOD, **over}), transcript)

    def test_every_number_may_be_ascii_native_digits_or_number_words(self):
        for transcript in (
            "50 pieces 1200 rupees each 2 weeks",
            "पचास पीस बारह सौ रुपये प्रति पीस दो हफ्ते",
            "५० नग १२०० रुपये प्रति नग २ आठवडे",
            "૫૦ પીસ ૧૨૦૦ રૂપિયા દરેક ૧૪ દિવસ",
            "fifty pieces twelve hundred rupees each fourteen days",
        ):
            ok, why, clean = self.check(transcript)
            self.assertTrue(ok, (transcript, why))
            self.assertEqual((clean["quantity"], clean["price"], clean["lead_days"]), (50, 1200, 14))

    def test_a_number_that_was_not_said_discards_the_whole_suggestion(self):
        for key, bad in (("price", 1500), ("quantity", 60), ("lead_days", 21)):
            ok, why, clean = self.check("50 pieces 1200 rupees each 2 weeks", **{key: bad})
            self.assertFalse(ok)
            self.assertIsNone(clean)
            self.assertTrue(any(r.startswith(f"number_not_in_transcript:{key}") for r in why), why)

    def test_scale_words_dozens_weeks_and_months_are_understood(self):
        self.assertTrue(self.check("do lakh rupaye total 40 piece teen mahine", price=200000, price_basis="total", lead_days=90, quantity=40)[0])
        self.assertTrue(self.check("2 dozen sarees 500 rupees each", quantity=24, price=500, lead_days=None)[0])
        self.assertTrue(self.check("50 pieces 800 rupees each ready in a week", price=800, lead_days=7)[0])
        self.assertFalse(self.check("50 pieces 800 rupees each ready in a week", price=800, lead_days=10)[0])

    def test_a_lead_time_needs_a_day_week_or_month_word_not_just_a_number(self):
        ok, why, _ = self.check("40 pieces 500 rupees each 7", quantity=40, price=500, lead_days=7)
        self.assertFalse(ok)
        self.assertIn("lead_time_unit_not_said", why)
        self.assertTrue(self.check("40 pieces 500 rupees each 7 days", quantity=40, price=500, lead_days=7)[0])
        self.assertTrue(self.check("40 pieces 500 rupees each 7 din", quantity=40, price=500, lead_days=7)[0])
        for other in ("50 件 1200 14 天", "necesito 50 a 1200 en 14 días", "50 pièces 1200 en 14 jours", "50 Stück 1200 in 14 Tagen"):
            self.assertTrue(self.check(other, quantity=50, price=1200, lead_days=14, currency=None, price_basis="unknown", unit=None)[0], other)
        self.assertTrue(self.check("40 pieces 500 rupees each 1 month", quantity=40, price=500, lead_days=30)[0])
        self.assertTrue(self.check("40 pieces 500 rupees each", quantity=40, price=500, lead_days=None)[0], "no lead time claimed, nothing to back")

    def test_a_currency_must_be_named(self):
        said = "50 pieces 1200 rupees each"
        self.assertTrue(self.check(said, lead_days=None)[0])
        ok, why, _ = self.check(said, currency="USD", lead_days=None)
        self.assertFalse(ok)
        self.assertIn("currency_not_named:USD", why)
        self.assertFalse(self.check("50 pieces 1200 each", lead_days=None)[0], "INR was never said")
        self.assertTrue(self.check("50 pieces 1200 each", lead_days=None, currency=None)[0])
        self.assertTrue(self.check("50 pieces 15 dollars each", price=15, currency="USD", lead_days=None)[0])
        self.assertTrue(self.check("50 pieces $15 each", price=15, currency="USD", lead_days=None)[0])
        self.assertFalse(self.check("50 pieces 1200 rupees each", currency="XYZ", lead_days=None)[0])

    def test_a_per_piece_or_total_basis_must_be_said_out_loud_or_stay_unknown(self):
        self.assertTrue(self.check("50 pieces 1200 rupees each", lead_days=None)[0])
        ok, why, _ = self.check("50 pieces 1200 rupees", price_basis="unit", lead_days=None)
        self.assertFalse(ok)
        self.assertIn("basis_not_said:unit", why)
        self.assertTrue(self.check("50 pieces 1200 rupees", price_basis="unknown", lead_days=None)[0])
        self.assertFalse(self.check("50 pieces 1200 rupees each", price_basis="total", lead_days=None)[0], "'each' is not 'total'")
        self.assertTrue(self.check("50 pieces total 60000 rupees", price=60000, price_basis="total", lead_days=None)[0])
        self.assertTrue(self.check("पचास पीस कुल साठ हज़ार रुपये", price=60000, price_basis="total", lead_days=None)[0])
        self.assertFalse(self.check("50 pieces 1200 rupees", price_basis="total", lead_days=None)[0], "a guess from the magnitude is not a cue")

    def test_the_schema_is_strict(self):
        text = "50 pieces 1200 rupees each 2 weeks"
        good = slots(**GOOD)
        self.assertTrue(llm_assist.validate_slots(good, text)[0])
        broken = [
            {k: v for k, v in good.items() if k != "intent"},
            {**good, "extra": 1},
            {**good, "price": "1200"},
            {**good, "quantity": True},
            {**good, "quantity": -5},
            {**good, "quantity": 50.5},
            {**good, "unit": "bananas"},
            {**good, "intent": "buy"},
            {**good, "price_basis": "per piece"},
            {**good, "product": 7},
            slots(),                                   # nothing extracted
            ["quantity", 50],
            None,
        ]
        for candidate in broken:
            self.assertFalse(llm_assist.validate_slots(candidate, text)[0], candidate)

    def test_aliases_are_tidied_and_the_product_must_be_plain_text(self):
        ok, why, clean = self.check("50 pieces 1200 rupees each", unit="pcs", lead_days=None, product="silk saree")
        self.assertTrue(ok, why)
        self.assertEqual((clean["unit"], clean["product"]), ("piece", "silk saree"))
        for bad in ("silk saree 5000", "see https://x.example", "a@b", "free shipping saree", "x" * 61):
            self.assertFalse(self.check("50 pieces 1200 rupees each", lead_days=None, product=bad)[0], bad)

    def test_a_validated_suggestion_is_plain_json_numbers(self):
        _, _, clean = self.check("50 pieces 1200 rupees each 2 weeks")
        self.assertEqual(json.loads(json.dumps(clean)), clean)
        self.assertEqual(set(clean), set(llm_assist.SLOT_KEYS))
        self.assertIsInstance(clean["quantity"], int)


# ---------------------------------------------------------------------------
# Calling the model: strict JSON, timeout, cache, breaker, privacy
# ---------------------------------------------------------------------------
class TestExtraction(EnvCase):
    SAID = "50 pieces 1200 rupees each 2 weeks"

    def extract(self, fake, transcript=None, lang="hi", **kw):
        return run(llm_assist.extract_slots_detailed(transcript or self.SAID, lang, client=fake, **kw))

    def test_a_valid_suggestion(self):
        fake = FakeLLM(slots(**GOOD))
        out = self.extract(fake)
        self.assertEqual((out.status, out.reasons), ("ok", []))
        self.assertEqual((out.slots["quantity"], out.slots["price"], out.slots["lead_days"], out.slots["price_basis"]), (50, 1200, 14, "unit"))
        (call,) = fake.calls
        self.assertEqual(call["url"], "https://llm.example/v1/chat/completions")
        self.assertEqual(call["headers"], {"Authorization": f"Bearer {KEY}"})
        body = call["json"]
        self.assertEqual((body["temperature"], body["model"], body["response_format"]), (0, "test-model", {"type": "json_object"}))
        self.assertEqual(llm_assist.TIMEOUT_S, 3.0)
        self.assertEqual(json.loads(body["messages"][1]["content"]), {"language": "hi", "utterance": self.SAID})
        self.assertEqual(run(llm_assist.extract_slots(self.SAID, "hi", client=FakeLLM(slots(**GOOD)))), out.slots)

    def test_a_hallucinated_number_is_rejected_and_nothing_is_returned(self):
        out = self.extract(FakeLLM(slots(**{**GOOD, "price": 1500})))
        self.assertEqual(out.status, "rejected")
        self.assertIsNone(out.slots)
        self.assertIn("number_not_in_transcript:price=1500", out.reasons)
        self.assertEqual(out.raw["price"], 1500, "the raw answer is kept for the developer's comparison tools, never shown")
        self.assertIsNone(run(llm_assist.extract_slots(self.SAID, "hi", client=FakeLLM(slots(**{**GOOD, "price": 1500})))))

    def test_a_slow_model_times_out_and_the_caller_gets_nothing(self):
        with mock.patch.object(llm_assist, "TIMEOUT_S", 0.05):
            out = self.extract(FakeLLM(slots(**GOOD), delay=0.5))
        self.assertEqual((out.status, out.slots), ("timeout", None))

    def test_errors_and_garbage_are_failures_not_suggestions(self):
        for fake, status in ((FakeLLM(exc=RuntimeError("down")), "http_error"), (FakeLLM(slots(**GOOD), status=500), "http_error"),
                             (FakeLLM(content="sure! here you go"), "bad_json"), (FakeLLM(content="[1, 2]"), "bad_json")):
            llm_assist.reset()
            out = self.extract(fake)
            self.assertEqual((out.status, out.slots), (status, None))

    def test_json_in_a_code_fence_is_accepted(self):
        out = self.extract(FakeLLM(content="```json\n" + json.dumps(slots(**GOOD)) + "\n```"))
        self.assertEqual(out.status, "ok")

    def test_three_failures_switch_it_off_for_sixty_seconds(self):
        clock, bad = Clock(), FakeLLM(exc=RuntimeError("down"))
        for i in range(3):
            self.assertEqual(self.extract(bad, f"{50 + i} pieces 1200 rupees each", now=clock).status, "http_error")
        self.assertEqual(len(bad.calls), 3)
        out = self.extract(bad, "55 pieces 1200 rupees each", now=clock)
        self.assertEqual((out.status, len(bad.calls)), ("circuit_open", 3), "no request while the breaker is open")
        clock.t += 59
        self.assertEqual(self.extract(bad, "56 pieces 1200 rupees each", now=clock).status, "circuit_open")
        clock.t += 2                                       # 61 s after it opened
        good = FakeLLM(slots(**{**GOOD, "quantity": 57, "lead_days": None}))
        self.assertEqual(self.extract(good, "57 pieces 1200 rupees each", now=clock).status, "ok")
        self.assertEqual(self.extract(good, "58 pieces 1200 rupees each", now=clock).status, "rejected", "closed again: it asks the model")
        self.assertEqual(len(good.calls), 2)

    def test_a_failure_while_testing_the_water_reopens_it_at_once(self):
        clock, bad = Clock(), FakeLLM(exc=RuntimeError("down"))
        for i in range(3):
            self.extract(bad, f"{60 + i} pieces 1200 rupees each", now=clock)
        clock.t += 61
        self.assertEqual(self.extract(bad, "70 pieces 1200 rupees each", now=clock).status, "http_error")
        self.assertEqual(self.extract(bad, "71 pieces 1200 rupees each", now=clock).status, "circuit_open")

    def test_a_good_answer_resets_the_failure_count(self):
        clock = Clock()
        for i in range(2):
            self.extract(FakeLLM(exc=RuntimeError("down")), f"{80 + i} pieces 1200 rupees each", now=clock)
        self.extract(FakeLLM(slots(**{**GOOD, "quantity": 85, "lead_days": None})), "85 pieces 1200 rupees each", now=clock)
        for i in range(2):
            self.extract(FakeLLM(exc=RuntimeError("down")), f"{90 + i} pieces 1200 rupees each", now=clock)
        self.assertEqual(self.extract(FakeLLM(slots(**GOOD)), self.SAID, now=clock).status, "ok", "four failures, but never three in a row")

    def test_the_same_words_are_answered_from_the_cache_and_still_checked(self):
        fake = FakeLLM(slots(**GOOD))
        first, second = self.extract(fake), self.extract(fake)
        self.assertEqual((first.cached, second.cached, len(fake.calls)), (False, True, 1))
        self.assertEqual(second.slots, first.slots)
        self.assertEqual(self.extract(fake, "  50 PIECES   1200 rupees each 2 weeks ").cached, True, "spacing and case do not matter")
        self.extract(fake, lang="mr")
        self.assertEqual(len(fake.calls), 2, "another language is another question")
        bad = FakeLLM(slots(**{**GOOD, "price": 999}))
        llm_assist.reset()
        self.extract(bad)
        self.assertEqual(self.extract(bad).status, "rejected", "a cached answer is validated again, it is never trusted")
        self.assertEqual(len(bad.calls), 1)

    def test_the_cache_is_served_even_while_the_breaker_is_open(self):
        clock, fake = Clock(), FakeLLM(slots(**GOOD))
        self.extract(fake, now=clock)
        bad = FakeLLM(exc=RuntimeError("down"))
        for i in range(3):
            self.extract(bad, f"{20 + i} pieces 1200 rupees each", now=clock)
        self.assertEqual(self.extract(fake, now=clock).status, "ok")

    def test_off_by_default_and_without_a_key(self):
        os.environ.pop("LLM_ASSIST")
        fake = FakeLLM(slots(**GOOD))
        self.assertEqual(self.extract(fake).status, "disabled")
        self.assertEqual(fake.calls, [])
        self.assertEqual(self.extract(fake, force=True).status, "ok", "the evaluation and the developer tools may force it")
        os.environ["LLM_ASSIST"] = "1"
        os.environ.pop("LLM_API_KEY")
        self.assertEqual(run(llm_assist.extract_slots_detailed(self.SAID, "hi")).status, "no_key")

    def test_only_the_spoken_text_leaves_the_server(self):
        said = ("Test Person ne bola 9876543210 par call karo, mail test.person@example.com, GSTIN 09ABCDE1234F1Z5, "
                "UPI person@okbank, site https://shop.example/x, order 7f3a9c1e2b8d; 50 pieces 1200 rupees each")
        fake = FakeLLM(slots(**{**GOOD, "lead_days": None}))
        out = self.extract(fake, said)
        self.assertEqual(out.status, "ok")
        sent = json.dumps({"json": fake.calls[0]["json"], "headers": fake.calls[0]["headers"]}, ensure_ascii=False)     # the endpoint's own URL is not data
        for secret in ("9876543210", "test.person@example.com", "@", "09ABCDE1234F1Z5", "okbank", "https://", "shop.example", "7f3a9c1e2b8d"):
            self.assertNotIn(secret, sent, secret)
        self.assertIn("50 pieces 1200 rupees each", sent, "the words that matter are still there")
        self.assertEqual(set(fake.calls[0]["json"]), {"model", "temperature", "max_tokens", "response_format", "messages"})
        self.assertEqual(set(fake.calls[0]["headers"]), {"Authorization"})
        for forbidden in ("device", "deal", "profile", "owner", "x-device"):
            self.assertNotIn(forbidden, sent.lower().replace("authorization", ""), forbidden)

    def test_scrub_keeps_prices_and_quantities_and_removes_phone_numbers(self):
        self.assertEqual(llm_assist.scrub_for_provider("50 pieces 1500000 rupees"), "50 pieces 1500000 rupees")
        self.assertEqual(llm_assist.scrub_for_provider("call +91 98765 43210 now"), "call now")
        self.assertEqual(llm_assist.scrub_for_provider("x" * 700), "x" * llm_assist.MAX_TRANSCRIPT_CHARS)


# ---------------------------------------------------------------------------
# The reword check
# ---------------------------------------------------------------------------
DRAFT_EN = ("Hello,\n\nThank you for your inquiry. We can supply 50 pieces at ₹1200 per piece, delivery in 14 days.\n\n"
            "• Quantity: 50 pieces\n• Unit Price: ₹1200 per piece\n• Estimated Order Total: ₹60,000\n• Buyer's Requested Delivery: by 25 January 2027")


class TestWhatARewordMayChange(unittest.TestCase):
    def test_new_words_with_the_same_numbers_are_fine(self):
        reworded = ("Hello, thanks for asking. We can make 50 pieces for ₹1200 each and deliver within 14 days. "
                    "Order total: ₹60,000. You asked for delivery by 25 January 2027.")
        self.assertEqual(llm_assist.validate_reword(DRAFT_EN, reworded), (True, []))
        # a line may be dropped or repeated: it is the SET of numbers that must be the same, not their order or how often they appear
        self.assertTrue(llm_assist.validate_reword(DRAFT_EN, DRAFT_EN.replace("• Quantity: 50 pieces\n", ""))[0])

    def test_a_changed_added_or_dropped_number_is_refused(self):
        for candidate in (DRAFT_EN.replace("1200", "1300"), DRAFT_EN.replace("14 days", "10 days"), DRAFT_EN + "\nSamples: 3 pieces",
                          DRAFT_EN.replace("delivery in 14 days", "delivery soon")):
            ok, why = llm_assist.validate_reword(DRAFT_EN, candidate)
            self.assertFalse(ok, candidate)
            self.assertTrue(any(w.startswith("numbers_differ") for w in why), why)

    def test_a_changed_currency_or_month_is_refused(self):
        ok, why = llm_assist.validate_reword(DRAFT_EN, DRAFT_EN.replace("₹", "$"))
        self.assertFalse(ok)
        self.assertTrue(any(w.startswith("currency_differs") for w in why), why)
        ok, why = llm_assist.validate_reword(DRAFT_EN, DRAFT_EN.replace("January", "March"))
        self.assertFalse(ok)
        self.assertTrue(any(w.startswith("dates_differ") for w in why), why)

    def test_a_promise_that_was_not_in_the_draft_is_refused_in_every_language(self):
        for added in ("We offer free shipping.", "Free shipping included.", "We give a 5-year guarantee.", "A discount is possible.",
                      "Payment terms: advance of half.", "Cash on delivery is available.", "Full refund if unhappy.",
                      "मुफ़्त शिपिंग मिलेगी।", "हम गारंटी देते हैं।", "डिस्काउंट मिलेगा।", "अग्रिम भुगतान लगेगा।",
                      "मोफत डिलिव्हरी मिळेल.", "हमी आहे.", "आगाऊ रक्कम द्यावी.", "સવલત નહીં, મફત શિપિંગ.", "ગેરંટી છે.", "એડવાન્સ ચુકવણી."):
            ok, why = llm_assist.validate_reword(DRAFT_EN, DRAFT_EN + "\n" + added)
            self.assertFalse(ok, added)
            self.assertTrue(any(w.startswith("commitment_words") for w in why), (added, why))

    def test_a_promise_the_draft_already_made_is_not_the_models_doing(self):
        draft = DRAFT_EN + "\nThe payment terms are advance 50 percent."
        draft = draft.replace("50 percent", "fifty percent")
        ok, _ = llm_assist.validate_reword(draft, draft.replace("Hello,", "Dear buyer,"))
        self.assertTrue(ok)

    def test_a_blank_runaway_or_non_text_answer_is_refused(self):
        for bad in ("", "   ", None, 7, ["x"], DRAFT_EN * 5):
            self.assertFalse(llm_assist.validate_reword(DRAFT_EN, bad)[0], repr(bad)[:30])

    def test_a_local_readback_is_checked_the_same_way(self):
        det = "मात्रा 50 पीस है। कीमत 1200 रुपये प्रति पीस है। तैयार होने में 2 हफ्ते लगेंगे।"
        self.assertTrue(llm_assist.validate_reword(det, "आपकी मात्रा 50 पीस है, कीमत 1200 रुपये प्रति पीस, और 2 हफ्ते में तैयार।")[0])
        self.assertFalse(llm_assist.validate_reword(det, det.replace("1200", "१३००"))[0])
        self.assertFalse(llm_assist.validate_reword(det, det + " शिपिंग मुफ़्त है।")[0])


class TestTheExistingOverwritePathUsesTheSameCheck(EnvCase):
    TEXT = "50 pieces 1200 rupees each 2 weeks"

    def draft(self, llm_data):
        os.environ["LLM_REWORD"] = "1"
        with mock.patch.object(engine, "_call_openai_llm", mock.AsyncMock(return_value=llm_data)) as called:
            result = run(engine.generate_b2b_draft(self.TEXT, "hi"))
        return result, called

    def deterministic(self):
        os.environ.pop("LLM_REWORD", None)
        return run(engine.generate_b2b_draft(self.TEXT, "hi"))

    def test_a_clean_reword_replaces_the_text(self):
        base = self.deterministic()
        result, called = self.draft({"english_draft": base["english_draft"].replace("Hello,", "Dear buyer,"), "local_readback": base["local_readback"]})
        called.assert_awaited_once()
        self.assertTrue(result["english_draft"].startswith("Dear buyer,"))
        self.assertEqual(result["llm_reword"], {"applied": True, "rejected": []})
        self.assertEqual(result["mode"], "openai_live")

    def test_free_shipping_added_by_the_model_is_refused_and_the_deterministic_draft_stays(self):
        base = self.deterministic()
        result, _ = self.draft({"english_draft": base["english_draft"] + "\nWe offer free shipping.", "local_readback": base["local_readback"]})
        self.assertEqual(result["english_draft"], base["english_draft"])
        self.assertEqual(result["local_readback"], base["local_readback"])
        self.assertFalse(result["llm_reword"]["applied"])
        self.assertTrue(any("commitment_words" in r for r in result["llm_reword"]["rejected"]), result["llm_reword"])
        self.assertEqual(result["mode"], "local_fallback")

    def test_a_changed_number_is_refused_in_the_english_draft_or_the_readback(self):
        base = self.deterministic()
        bad_en, _ = self.draft({"english_draft": base["english_draft"].replace("1200", "1300"), "local_readback": base["local_readback"]})
        bad_rb, _ = self.draft({"english_draft": base["english_draft"], "local_readback": base["local_readback"].replace("1200", "1300")})
        for result, field in ((bad_en, "english_draft"), (bad_rb, "local_readback")):
            self.assertEqual((result["english_draft"], result["local_readback"]), (base["english_draft"], base["local_readback"]))
            self.assertTrue(any(r.startswith(field) and "numbers_differ" in r for r in result["llm_reword"]["rejected"]), result["llm_reword"])

    def test_one_bad_field_keeps_both_fields_deterministic(self):
        base = self.deterministic()
        result, _ = self.draft({"english_draft": base["english_draft"].replace("Hello,", "Dear buyer,"),
                                "local_readback": base["local_readback"].replace("1200", "9999")})
        self.assertEqual(result["english_draft"], base["english_draft"], "all or nothing")

    def test_the_models_highlights_and_warning_are_never_used(self):
        base = self.deterministic()
        result, _ = self.draft({"english_draft": base["english_draft"], "local_readback": base["local_readback"],
                                "highlights": ["a promise nobody made"], "confidence_warning": "trust me"})
        self.assertEqual(result["highlights"], base["highlights"])
        self.assertEqual(result["confidence_warning"], base["confidence_warning"])

    def test_without_the_flag_the_model_is_not_even_asked(self):
        os.environ.pop("LLM_REWORD", None)
        with mock.patch.object(engine, "_call_openai_llm", mock.AsyncMock(side_effect=AssertionError("asked the model"))):
            result = run(engine.generate_b2b_draft(self.TEXT, "hi"))
            run(engine.apply_voice_edit("price 1300", result["entities"], result["english_draft"], "hi"))
        self.assertEqual(result["mode"], "local_fallback")

    def test_a_model_that_says_please_repeat_is_still_obeyed(self):
        result, _ = self.draft({"needs_clarification": True})
        self.assertTrue(result["needs_clarification"])


# ---------------------------------------------------------------------------
# The spoken question and the sentence a "yes" sends
# ---------------------------------------------------------------------------
class TestTheQuestionAndTheConfirmedSentence(unittest.TestCase):
    def test_the_spoken_question_is_in_the_artisans_language_and_script(self):
        suggestion = llm_assist.build_suggestion(slots(**GOOD), "hi")
        self.assertRegex(suggestion["spoken_confirmation"], r"[\u0900-\u097F]")
        scripts = {"hi": r"[\u0900-\u097F]", "mr": r"[\u0900-\u097F]", "hr": r"[\u0900-\u097F]", "gu": r"[\u0A80-\u0AFF]"}
        for lang, script in scripts.items():
            spoken = llm_assist.spoken_confirmation(slots(**GOOD), lang)
            self.assertRegex(spoken, script, lang)
            self.assertNotRegex(re.sub(r"\d+", "", spoken), r"[A-Za-z]", f"{lang}: only digits are Latin")
            for number in ("50", "1200", "14"):
                self.assertIn(number, spoken, (lang, number))
            self.assertNotIn("{", spoken)
        self.assertEqual(llm_assist.spoken_confirmation(slots(**GOOD), "ta"), None, "the beta languages get the written card, not a guessed voice")
        self.assertIn("50 pieces", llm_assist.summary_text(slots(**GOOD), "en"))

    def test_every_language_pack_is_complete(self):
        keys = set(llm_assist.ASSIST_PACKS["en"])
        for lang, pack in llm_assist.ASSIST_PACKS.items():
            self.assertEqual(set(pack), keys, lang)
            self.assertEqual(set(pack["units"]), set(llm_assist.UNITS), lang)
            self.assertEqual(set(pack["cur"]), set(llm_assist.CURRENCIES), lang)

    def test_the_sentence_sent_after_a_yes_is_read_back_by_the_rules_as_confirmed(self):
        os.environ.pop("VYAPAR_TODAY", None)
        for terms in (GOOD, dict(quantity=10, unit="saree", price=4500, currency="INR", price_basis="total", lead_days=21, intent="quote"),
                      dict(quantity=100, unit="piece", price=2, currency="USD", price_basis="unit", lead_days=None, intent="quote"),
                      dict(quantity=50, unit="piece", price=800, currency=None, price_basis="unknown", lead_days=7, intent="quote")):
            s = slots(**terms)
            text = llm_assist.canonical_transcript(s)
            rules = llm_assist.rules_slots(text)
            for key in ("quantity", "price", "lead_days"):
                self.assertEqual(rules[key], s[key], (text, key, rules))
            if s["price_basis"] != "unknown":
                self.assertEqual(rules["price_basis"], s["price_basis"], text)
            else:
                self.assertEqual(rules["price_basis"], "unknown", f"{text}: the per piece or total question is still asked")

    def test_the_buyer_sentence_keeps_its_shape(self):
        text = llm_assist.canonical_buyer_message(slots(**GOOD))
        self.assertEqual(text, "Hello, we would like 50 pieces. Our budget is ₹1200 per piece. We need delivery in 14 days.")

    def test_a_suggestion_says_it_is_not_applied_yet(self):
        suggestion = llm_assist.build_suggestion(slots(**GOOD), "gu")
        self.assertEqual((suggestion["source"], suggestion["validated"], suggestion["never_applied_until"]), ("llm_assist", True, "confirmed"))
        self.assertIn("Is this right?", suggestion["question_en"])


# ---------------------------------------------------------------------------
# The routes: never applied, the rate-limit bucket, the buyer side, the badge flags
# ---------------------------------------------------------------------------
@unittest.skipUnless(HAS_FASTAPI, "fastapi/testclient not installed")
class RouteCase(EnvCase):
    def setUp(self):
        super().setUp()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        old = main_mod.DB_PATH
        self.addCleanup(setattr, main_mod, "DB_PATH", old)
        main_mod.DB_PATH = Path(self.tmp.name) / "test.db"
        main_mod._rate_buckets.clear()
        main_mod.init_db()
        self.client = TestClient(main_mod.app)
        self.h = {"X-Device-Id": "assist-device"}

    def with_model(self, fake):
        patcher = mock.patch.object(llm_assist.httpx, "AsyncClient", lambda *a, **k: fake, create=True)
        patcher.start()
        self.addCleanup(patcher.stop)
        return fake

    def draft(self, text, **extra):
        r = self.client.post("/api/draft", headers=self.h, json={"transcript": text, "lang": "hi", **extra})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def rows(self, table):
        with sqlite3.connect(main_mod.DB_PATH) as conn:
            return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


class TestTheBuyerSecondOpinion(RouteCase):
    """Gemini as a second reader of the BUYER's message. When it differs, the reading is pending on the deal and every reply to
    that buyer is locked (`buyer_second_opinion` hold, 409 on /api/confirm) until the artisan keeps one reading or the other."""
    BUYER = "We need 40 lanterns, budget 90000 total, delivery in 3 weeks"     # the buyer reader misses the 40
    MODEL = slots(quantity=40, unit="piece", price=90000, price_basis="total", lead_days=21, intent="quote")
    REPLY = "2250 rupaye ek piece ka, 3 hafte"

    def translate(self, message, **extra):
        r = self.client.post("/api/translate-buyer", headers=self.h, json={"message": message, "lang": "hi", **extra})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def reply(self, buyer):
        return self.draft(self.REPLY, deal_id=buyer["deal_id"], buyer_context=buyer["buyer_entities"])

    def turns(self):
        return self.rows("deal_turns") if self._has("deal_turns") else None

    def _has(self, table):
        with sqlite3.connect(main_mod.DB_PATH) as conn:
            return conn.execute("SELECT 1 FROM sqlite_master WHERE name = ?", (table,)).fetchone() is not None

    def test_a_differing_reading_locks_the_reply_until_the_artisan_keeps_one(self):
        self.with_model(FakeLLM(self.MODEL))
        buyer = self.translate(self.BUYER)
        self.assertEqual(buyer["buyer_second_opinion"], "differs")
        self.assertTrue(buyer["assist_suggestion"]["second_opinion"])
        self.assertIsNone(buyer["buyer_entities"]["quantity"], "the buyer reader's own reading is not changed")
        pending = buyer["buyer_entities"]["second_opinion"]
        self.assertEqual(pending["message"], self.BUYER)
        self.assertIn("40", pending["canonical_text"])

        data = self.reply(buyer)
        choice = data["confirm_choices"][0]
        self.assertEqual(choice["sanity_kind"], "buyer_second_opinion")
        self.assertEqual([o["value"] for o in choice["options"]], ["use_assist", "keep_rules"])
        self.assertEqual(choice["buyer_message"], self.BUYER)
        self.assertFalse(data["verification"]["verified"])
        self.assertEqual(self.client.post("/api/confirm", headers=self.h, json={"draft_id": data["draft_id"]}).status_code, 409)
        # the lock is the deal's, not the phone's: a reply without the buyer context is locked too
        bare = self.draft(self.REPLY, deal_id=buyer["deal_id"])
        self.assertEqual(bare["confirm_choices"][0]["sanity_kind"], "buyer_second_opinion")

        # "keep the app's reading": the buyer's own words are read again with the model not asked; no duplicate turn
        before = self.turns()
        kept = self.translate(self.BUYER, assist_confirmed=True, deal_id=buyer["deal_id"])
        self.assertIsNone(kept["buyer_second_opinion"])
        self.assertNotIn("second_opinion", kept["buyer_entities"])
        self.assertEqual(self.turns(), before)
        again = self.reply(kept)
        self.assertFalse(any(c.get("sanity_kind") == "buyer_second_opinion" for c in again["confirm_choices"]))

    def test_use_the_second_reading_reads_the_buyer_from_its_sentence(self):
        self.with_model(FakeLLM(self.MODEL))
        buyer = self.translate(self.BUYER)
        canonical = buyer["buyer_entities"]["second_opinion"]["canonical_text"]
        fake = self.with_model(FakeLLM(exc=AssertionError("the model must not be asked again")))
        used = self.translate(canonical, assist_confirmed=True, deal_id=buyer["deal_id"])
        self.assertEqual(fake.calls, [])
        self.assertTrue(str(used["buyer_entities"]["quantity"]).startswith("40"))
        self.assertNotIn("second_opinion", used["buyer_entities"])
        self.assertFalse(any(c.get("sanity_kind") == "buyer_second_opinion" for c in self.reply(used)["confirm_choices"]))

    def test_an_agreeing_reading_locks_nothing(self):
        self.with_model(FakeLLM(slots(quantity=None, price=90000, price_basis="total", lead_days=21, intent="quote")))
        buyer = self.translate(self.BUYER)
        self.assertEqual(buyer["buyer_second_opinion"], "agrees")
        self.assertIsNone(buyer["assist_suggestion"])
        self.assertNotIn("second_opinion", buyer["buyer_entities"])

    def test_never_asked_when_the_reader_asks_the_buyer_or_the_flag_is_off(self):
        fake = self.with_model(FakeLLM(self.MODEL))
        self.assertIsNone(self.translate("150 for 3")["buyer_second_opinion"])     # "which number is the price" is the BUYER's question
        self.assertEqual(fake.calls, [])
        os.environ["LLM_ASSIST"] = "0"
        self.assertIsNone(self.translate(self.BUYER)["buyer_second_opinion"])
        self.assertEqual(fake.calls, [])


class TestTheDraftRoute(RouteCase):
    MISREAD = "tu 1200 bol aur 50 bhej"            # the rules read 1200 pieces and no price: a number they could not place
    SUGGESTION = slots(quantity=50, unit="piece", price=1200, price_basis="unknown", intent="quote")

    def test_a_disagreeing_second_opinion_locks_the_quote_and_is_never_applied(self):
        fake = self.with_model(FakeLLM(self.SUGGESTION))
        data = self.draft(self.MISREAD)
        # the second opinion is no longer a side card: it is a forced question, and the quote is locked until it is answered
        self.assertIsNone(data["assist_suggestion"])
        choice = data["confirm_choices"][0]
        self.assertEqual((choice["term"], choice["sanity_kind"]), ("sanity", "second_opinion"))
        self.assertEqual([o["value"] for o in choice["options"]], ["use_assist", "keep_rules"])
        self.assertEqual(choice["canonical_text"], "50 pieces 1200 rupees")
        self.assertRegex(choice["spoken_question"], r"[\u0900-\u097F]")
        self.assertFalse(data["verification"]["verified"])
        self.assertEqual(data["verification"]["second_opinion"], "differs")
        # the draft is exactly what the rules made of it: the second opinion changed nothing
        self.assertEqual(data["entities"]["quantity"], "1200 pieces")
        self.assertIsNone(data["entities"]["price"])
        self.assertEqual(self.rows("drafts"), 1)
        with sqlite3.connect(main_mod.DB_PATH) as conn:
            self.assertEqual(conn.execute("SELECT transcript, confirmed FROM drafts").fetchone(), (self.MISREAD, 0))
        self.assertEqual(len(fake.calls), 1)
        # the server refuses to send it too, until the artisan picks a reading
        self.assertEqual(self.client.post("/api/confirm", headers=self.h, json={"draft_id": data["draft_id"]}).status_code, 409)
        kept = self.client.post("/api/resolve-choice", headers=self.h, json={
            "draft_id": data["draft_id"], "entities": data["entities"], "chosen_term": "sanity", "chosen_option": "keep_rules", "lang": "hi"}).json()
        self.assertNotEqual((kept["entities"].get("sanity_check") or {}).get("kind"), "second_opinion")
        self.assertIsNone(kept["entities"].get("second_opinion"))

    def test_a_yes_sends_the_confirmed_sentence_through_every_normal_check(self):
        self.with_model(FakeLLM(self.SUGGESTION))
        canonical = self.draft(self.MISREAD)["confirm_choices"][0]["canonical_text"]
        fake = self.with_model(FakeLLM(exc=AssertionError("the assist must not be asked again")))
        data = self.draft(canonical, assist_confirmed=True)
        self.assertEqual(fake.calls, [])
        self.assertIsNone(data["assist_suggestion"])
        self.assertEqual((data["entities"]["quantity"], data["entities"]["price"]), ("50 pieces", "₹1200"))
        self.assertTrue(data["verification"]["verified"])
        self.assertTrue(data["entities"]["needs_price_basis"], "per piece or total is still asked: the confirmed sentence said neither")
        self.assertTrue(any(c["term"] == "quantity" for c in data["confirm_choices"]), "the forced choice (fifty or fifteen?) is still asked")
        self.assertIsNotNone(data["draft_id"])

    def test_a_suggestion_that_agrees_with_the_rules_is_not_shown(self):
        self.with_model(FakeLLM(slots(**{**GOOD, "lead_days": None, "price_basis": "unit"})))
        self.assertIsNone(self.draft("50 pieces 1200 rupees each 99")["assist_suggestion"], "99 is unplaced, but the model read nothing new")

    def test_a_hallucination_a_timeout_and_a_failure_leave_the_normal_draft(self):
        for fake in (FakeLLM(slots(quantity=50, price=1500, price_basis="unknown", intent="quote")), FakeLLM(exc=RuntimeError("down")),
                     FakeLLM(content="not json")):
            llm_assist.reset()
            self.with_model(fake)
            data = self.draft(self.MISREAD)
            self.assertIsNone(data["assist_suggestion"])
            self.assertEqual(data["entities"]["quantity"], "1200 pieces")
        llm_assist.reset()
        self.with_model(FakeLLM(self.SUGGESTION, delay=0.5))
        with mock.patch.object(llm_assist, "TIMEOUT_S", 0.05):
            self.assertIsNone(self.draft(self.MISREAD)["assist_suggestion"])

    def test_words_the_rules_could_not_read_and_that_hold_no_number_never_leave_the_server(self):
        fake = self.with_model(FakeLLM(self.SUGGESTION))
        data = self.draft("mera maal bahut accha hai ji")
        self.assertTrue(data["needs_clarification"])
        self.assertIsNone(data["assist_suggestion"])
        self.assertEqual(fake.calls, [], "nothing to check a suggestion against, so nothing is sent")

    def test_a_clean_reading_is_still_checked_and_an_agreeing_second_opinion_is_shown(self):
        fake = self.with_model(FakeLLM(slots(**{**GOOD, "price_basis": "unit"})))
        data = self.draft("50 pieces 1200 rupees each 2 weeks")
        self.assertEqual(len(fake.calls), 1, "a second opinion is asked on every quote with a number")
        self.assertEqual(data["verification"]["second_opinion"], "agrees")
        self.assertTrue(data["verification"]["verified"])
        self.assertFalse(any(c.get("sanity_kind") == "second_opinion" for c in data["confirm_choices"]))

    def test_flags_off_and_a_confirmation_never_ask_the_model(self):
        fake = self.with_model(FakeLLM(self.SUGGESTION))
        self.assertIsNone(self.draft(self.MISREAD, assist_confirmed=True)["assist_suggestion"])
        os.environ.pop("LLM_ASSIST")
        self.assertIsNone(self.draft(self.MISREAD)["assist_suggestion"])
        os.environ["LLM_ASSIST"] = "1"
        os.environ.pop("LLM_API_KEY")
        self.assertIsNone(self.draft(self.MISREAD)["assist_suggestion"])
        self.assertEqual(fake.calls, [])

    def test_no_personal_field_reaches_the_model_from_the_route(self):
        self.client.put("/api/profile", headers=self.h, json={"shop_name": "Kashi Handloom Works", "owner_name": "Test Owner",
                                                              "city": "Varanasi", "upi_id": "kashi@okbank", "gstin": "09ABCDE1234F1Z5"})
        fake = self.with_model(FakeLLM(self.SUGGESTION))
        self.draft(self.MISREAD)
        sent = json.dumps(fake.calls[0], ensure_ascii=False)
        for secret in ("Kashi", "Test Owner", "Varanasi", "okbank", "09ABCDE1234F1Z5", "assist-device"):
            self.assertNotIn(secret, sent)

    def test_the_existing_llm_rate_limit_bucket_covers_it(self):
        fake = self.with_model(FakeLLM(self.SUGGESTION))
        with mock.patch.dict(main_mod.RATE_LIMITS, {"llm": (2, 60)}):
            statuses = [self.client.post("/api/draft", headers=self.h, json={"transcript": f"tu {1200 + i} bol aur 50 bhej", "lang": "hi"}).status_code
                        for i in range(3)]
        self.assertEqual(statuses, [200, 200, 429])
        self.assertLessEqual(len(fake.calls), 2)

    def test_the_badge_flags_are_in_health(self):
        os.environ.pop("LLM_ASSIST")
        self.assertEqual(self.client.get("/api/health").json()["llm"]["assist"], False)
        os.environ["LLM_ASSIST"] = "1"
        self.assertEqual(self.client.get("/api/health").json()["llm"]["assist"], True)


class TestTheBuyerSide(RouteCase):
    UNREADABLE = "我们需要 50 件, 价格 1200, 14 天"

    def translate(self, message, **extra):
        r = self.client.post("/api/translate-buyer", headers=self.h, json={"message": message, "lang": "hi", "record": False, **extra})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def test_a_message_the_reader_cannot_read_gets_a_checked_suggestion(self):
        self.with_model(FakeLLM(slots(quantity=50, unit="piece", price=1200, price_basis="unknown", lead_days=14, intent="inquiry")))
        data = self.translate(self.UNREADABLE)
        self.assertEqual(data["buyer_intent_primary"], "unreadable")
        s = data["assist_suggestion"]
        self.assertEqual((s["kind"], s["slots"]["quantity"], s["slots"]["lead_days"]), ("buyer", 50, 14))
        self.assertEqual(s["canonical_text"], "Hello, we would like 50 pieces. Our budget is ₹1200. We need delivery in 14 days.")

    def test_the_doubt_about_which_number_is_the_price_stays_a_question_for_the_buyer(self):
        fake = self.with_model(FakeLLM(slots(quantity=3, price=150, price_basis="unknown", intent="inquiry")))
        data = self.translate("150 for 3")
        self.assertTrue(data["clarify_question_en"])
        self.assertIsNone(data["assist_suggestion"])
        self.assertEqual(fake.calls, [], "a guess confirmed by the artisan would skip the question to the buyer")

    def test_a_confirmed_message_and_the_flag_off_do_not_ask(self):
        fake = self.with_model(FakeLLM(slots(quantity=50, price=1200, intent="inquiry")))
        self.assertIsNone(self.translate(self.UNREADABLE, assist_confirmed=True)["assist_suggestion"])
        os.environ.pop("LLM_ASSIST")
        self.assertIsNone(self.translate(self.UNREADABLE)["assist_suggestion"])
        self.assertEqual(fake.calls, [])


# ---------------------------------------------------------------------------
# The screen
# ---------------------------------------------------------------------------
APP_JS = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
INDEX = (ROOT / "static" / "index.html").read_text(encoding="utf-8")


class TestTheScreen(unittest.TestCase):
    def test_the_badge_and_the_card_are_in_the_page_and_the_card_is_hidden_by_default(self):
        self.assertIn('id="assistBadge" class="badge badge-assist"', INDEX)
        self.assertIn("LLM assist: OFF", INDEX)
        self.assertRegex(INDEX, r'<section id="assistCard" class="card assist-card hidden" role="alertdialog"')
        for element in ("assistTitle", "assistSummary", "assistEnglish", "assistYesBtn", "assistNoBtn", "assistNote"):
            self.assertIn(f'id="{element}"', INDEX)
        self.assertLess(INDEX.index('id="assistCard"'), INDEX.index('id="transcriptCard"'))

    def test_the_badge_follows_the_server_and_nothing_is_applied_without_a_yes(self):
        self.assertIn("`LLM assist: ${on ? \"ON\" : \"OFF\"}`", APP_JS.replace("'", '"'))
        self.assertIn("health.llm.assist", APP_JS)
        body = APP_JS[APP_JS.index("function renderAssist("):APP_JS.index("function confirmAssist()")]
        self.assertNotIn("processTranscript(", body, "showing a suggestion never sends anything")
        confirm = APP_JS[APP_JS.index("function confirmAssist()"):APP_JS.index("function dismissAssist()")]
        self.assertIn("assistConfirmed: true", confirm)
        self.assertIn("canonical_text", confirm)
        self.assertNotIn("suggestion.slots", APP_JS[APP_JS.index("// --- LLM assist"):APP_JS.index("function updateActiveDealBadge")],
                         "the screen sends the confirmed SENTENCE, never the model's fields")
        self.assertIn("...(assistConfirmed ? { assist_confirmed: true } : {})", APP_JS)

    def test_the_answer_may_be_tapped_or_spoken_and_the_question_is_spoken(self):
        render = APP_JS[APP_JS.index("function renderAssist("):APP_JS.index("async function listenForAssistAnswer")]
        self.assertIn("speakLocal(spoken", render)
        listen = APP_JS[APP_JS.index("async function listenForAssistAnswer"):APP_JS.index("function confirmAssist()")]
        self.assertIn("spokenYesNo(heard)", listen)
        self.assertIn('"assistYesBtn"', APP_JS)
        self.assertIn('"assistNoBtn"', APP_JS)

    @unittest.skipUnless(__import__("shutil").which("node"), "node is not installed")
    def test_every_string_exists_in_five_languages_and_is_in_the_right_script(self):
        import subprocess

        start = APP_JS.index("const ASSIST_UI = {")
        end = APP_JS.index("};\nfunction assistText()") + 2
        out = subprocess.run(["node", "-e", f"{APP_JS[start:end]}\nconsole.log(JSON.stringify(ASSIST_UI))"], capture_output=True, text=True,
                             check=True, env={**os.environ, "NODE_NO_WARNINGS": "1"}).stdout
        packs = json.loads(out)
        self.assertEqual(set(packs), {"en", "hi", "mr", "hr", "gu"})
        keys = set(packs["en"])
        self.assertEqual(keys, {"title", "yes", "no", "note", "applied", "dismissed", "badgeTip"})
        for lang, pack in packs.items():
            self.assertEqual(set(pack), keys, lang)
            self.assertTrue(all(v.strip() for v in pack.values()), lang)
        for lang, script in (("hi", r"[\u0900-\u097F]"), ("mr", r"[\u0900-\u097F]"), ("hr", r"[\u0900-\u097F]"), ("gu", r"[\u0A80-\u0AFF]")):
            for key, text in packs[lang].items():
                self.assertRegex(text, script, (lang, key))
                self.assertNotRegex(re.sub(r"[🤖✅❌…]", "", text), r"[A-Za-z]", (lang, key))


if __name__ == "__main__":
    unittest.main()
