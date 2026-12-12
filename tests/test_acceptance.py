"""A buyer says yes without the terms: "Ok sure, I will buy it".

(1) The reader recognises a decision to buy, in English / Hinglish / Hindi / Marathi / Gujarati, and never mistakes a
condition, a question, a refusal or haggling for it. (2) A bare yes is answered with the deal's last CONFIRMED quote,
restated to the artisan in their language (never a guess); with no such quote the artisan is told so. (3) The reply
goes through the normal draft, verification and floor guards.
"""

import asyncio
import os
import re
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

from app.buyer_accept import ACCEPT_PACKS, NEED_TERMS_EN, usable_last_quote  # noqa: E402
from app.buyer_intents import detect_buyer_intents  # noqa: E402
from app.engine import (  # noqa: E402
    SUPPORTED_LANGS,
    carried_for_verification,
    generate_b2b_draft,
    translate_buyer_message,
    verification_ignore_snippets,
)
from app.verify import verify_terms  # noqa: E402

try:
    from fastapi.testclient import TestClient
    import app.main as main_mod

    HAS_FASTAPI = True
except ImportError:
    HAS_FASTAPI = False

LATIN = re.compile(r"[A-Za-z]")
QUOTE = {
    "product": "banarasi saree", "quantity": "50 pieces", "price": "₹800", "currency_symbol": "₹", "currency_spoken": "rupaye",
    "price_scope": "unit", "price_basis_cue": "unit", "price_basis_confirmed": False, "timeline": "2 weeks",
    "timeline_hindi": "2 hafte", "specs": [],
}


def run(coro):
    [os.environ.pop(_k, None) for _k in ("OPENAI_API_KEY", "LLM_API_KEY", "ASR_API_KEY")]
    return asyncio.run(coro)


def read(message, lang="hi", last_quote=None):
    return run(translate_buyer_message(message, lang, last_quote=last_quote))


class TestWhatCountsAsYes(unittest.TestCase):
    YES = (
        # English
        "Ok sure , I will buy it", "Ok sure, I will buy it", "okay I'll take it", "Sure, we will order", "I will buy it", "I'll take them",
        "Alright, we'll buy these", "Let's do it", "Sounds good", "That works for us", "We have a deal", "Yes, I will buy it",
        "Okay, I will order 50 pieces at 800 rupees each",
        # Hindi / Hinglish
        "ठीक है, मैं ले लूँगा", "मैं ले लूंगा", "हम खरीद लेंगे", "ऑर्डर कर दूँगा", "thik hai, le lunga", "main kharid lunga", "order kar dunga",
        # Marathi
        "ठीक आहे, मी घेईन", "मी घेतो", "आम्ही खरेदी करू", "ok mi gheto",
        # Gujarati
        "હું લઈશ", "હું લઈ લઈશ", "હું ઓર્ડર આપીશ", "ખરીદીશ",
    )
    NOT_YES = (
        # a condition, a doubt, a refusal, a question
        "I will buy it if you reduce the price", "I will not buy it", "I won't buy this", "Will you sell it?", "maybe I will buy it",
        "I will think about it", "Ok sure, I will buy it but reduce the price", "thanks, will check and tell you",
        # haggling
        "Can you do 700? Then I will buy it", "Ok sure, I will buy it, give me a discount",
        # a first inquiry is not a decision
        "I want to buy 50 sarees", "We would like to order 50 pieces", "What is your price?", "Please send samples first",
        "Hello, do you make Banarasi sarees?", "ok",
        # Indic: condition, refusal, question, or just a need
        "अगर दाम कम करो तो ले लूँगा", "मैं नहीं लूँगा", "क्या मैं ले लूँगा?", "जर किंमत कमी केली तर मी घेईन", "મી घेतोय का?",
        "જો ભાવ ઓછો થાય તો લઈશ", "હું નહીં લઈશ", "agar kam karo to le lunga", "मला घ्यायचे आहे", "हमें 50 साड़ी चाहिए",
    )

    def test_a_decision_to_buy_is_a_yes(self):
        for text in self.YES:
            with self.subTest(text=text):
                self.assertTrue(detect_buyer_intents(text.lower())["agreed"], text)

    def test_conditions_questions_refusals_and_haggling_are_not(self):
        for text in self.NOT_YES:
            with self.subTest(text=text):
                self.assertFalse(detect_buyer_intents(text.lower())["agreed"], text)

    def test_the_reader_files_it_as_acceptance_not_as_an_inquiry(self):
        for text in ("Ok sure , I will buy it", "I'll take it", "Okay, I will order 50 pieces at 800 rupees each", "ठीक है, मैं ले लूँगा", "ok mi gheto", "હું લઈશ"):
            for lang in ("hi", "mr", "gu"):
                r = read(text, lang)
                self.assertEqual((r["buyer_intent"], r["buyer_intent_primary"]), ("acceptance", "accept"), (text, lang))
                self.assertTrue(r["buyer_entities"]["buyer_accepted"])
        for text in self.NOT_YES[:8] + ("Can you do 700? Then I will buy it",):
            self.assertNotEqual(read(text)["buyer_intent_primary"], "accept", text)
            self.assertFalse(read(text)["buyer_entities"]["buyer_accepted"], text)

    def test_the_words_that_already_worked_still_work(self):
        for text in ("Yes I am ready to buy 50 pieces at 800 rupees", "Ok deal", "We accept. Please confirm the order", "मंज़ूर है, ऑर्डर पक्का", "pakka, order confirm karo"):
            self.assertEqual(read(text)["buyer_intent_primary"], "accept", text)


class TestBareYesUsesTheLastConfirmedQuote(unittest.TestCase):
    def test_the_terms_are_restated_in_the_artisans_language_and_carried_into_the_reply_context(self):
        r = read("Ok sure , I will buy it", "hi", QUOTE)
        e = r["buyer_entities"]
        self.assertEqual((e["quantity"], e["price"], e["timeline"], e["product"]), ("50 pieces", "₹800", "2 weeks", "banarasi saree"))
        self.assertTrue(e["terms_from_last_quote"] and r["terms_from_last_quote"])
        self.assertIn("आपके पिछले पक्के भाव से ली गई हैं", r["translated_text"])
        for fact in ("बनारसी साड़ी", "50 पीस", "800 रुपये प्रति पीस", "2 हफ्ते"):
            self.assertIn(fact, r["translated_text"])
        self.assertTrue(r["translated_text"].endswith("जवाब देने के लिए नीचे माइक दबाएँ।"))
        self.assertNotIn("।।", r["translated_text"])

    def test_the_reply_restates_the_terms_and_passes_the_normal_verification(self):
        ctx = read("Ok sure , I will buy it", "hi", QUOTE)["buyer_entities"]
        said = "haan manzoor hai"
        d = run(generate_b2b_draft(said, "hi", buyer_context=ctx))
        e = d["entities"]
        self.assertFalse(d["needs_clarification"])
        self.assertEqual((e["stance"], e["quantity"], e["price"], e["timeline"]), ("accept", "50 pieces", "₹800", "2 weeks"))
        self.assertIn("accept these terms", d["english_draft"])
        self.assertIn("Estimated Order Total: ₹40,000", d["english_draft"])
        v = verify_terms(said, d["english_draft"], d["local_readback"], "hi", carried_terms=carried_for_verification(ctx, e),
                         ignore_snippets=verification_ignore_snippets(e, "hi"))
        self.assertTrue(v["verified"], v)

    def test_a_total_price_stays_a_total(self):
        total = {**QUOTE, "price": "₹40000", "price_scope": "total", "price_basis_cue": "total"}
        ctx = read("Ok sure , I will buy it", "hi", total)["buyer_entities"]
        self.assertEqual((ctx["price_scope"], ctx["price_basis_cue"]), ("total", "total"))
        d = run(generate_b2b_draft("haan manzoor hai", "hi", buyer_context=ctx))
        self.assertFalse(d["entities"]["needs_price_basis"])
        self.assertIn("Total Order Price: ₹40,000", d["english_draft"])
        self.assertNotIn("Unit Price", d["english_draft"])                                          # never turned into ₹40,000 per piece

    def test_the_buyers_own_terms_always_win_over_the_last_quote(self):
        r = read("Okay, I will order 30 pieces at 700 rupees each", "hi", QUOTE)
        e = r["buyer_entities"]
        self.assertEqual((r["buyer_intent_primary"], e["quantity"], e["price"]), ("accept", "30 pieces", "₹700"))
        self.assertFalse(e.get("terms_from_last_quote"))
        self.assertNotIn("पिछले पक्के भाव", r["translated_text"])
        sample = read("Yes, I will buy it, please send 10 samples", "hi", QUOTE)                 # not a bare yes: it asks for something
        self.assertFalse(sample["buyer_entities"].get("terms_from_last_quote"))

    def test_only_what_the_buyer_left_out_is_filled_in(self):
        partial = {"price": "₹800", "currency_symbol": "₹", "price_scope": "unit", "price_basis_cue": "unit"}      # a quote with no quantity or lead time
        e = read("ok I will buy it", "hi", partial)["buyer_entities"]
        self.assertEqual((e["price"], e["quantity"], e["timeline"]), ("₹800", None, None))

    def test_a_quote_that_is_not_a_complete_quote_is_never_used(self):
        for label, bad in (
            ("no price", {**QUOTE, "price": None}),
            ("price basis never answered", {**QUOTE, "needs_price_basis": True}),
            ("below the floor and never overridden", {**QUOTE, "floor_check": {"below": True, "needs_confirm": True}}),
            ("unknown currency", {**QUOTE, "price": "€800"}),
            ("not a quote at all", "banarasi saree"),
        ):
            with self.subTest(label):
                self.assertIsNone(usable_last_quote(bad))
                r = read("Ok sure , I will buy it", "hi", bad)
                self.assertFalse(r["terms_from_last_quote"])
                self.assertIsNone(r["buyer_entities"]["price"])
                self.assertIn("कोई पक्का भाव मेरे पास नहीं है", r["translated_text"])
        self.assertIsNotNone(usable_last_quote({**QUOTE, "price": "$12"}))                            # dollars are fine

    def test_with_no_earlier_quote_the_artisan_is_told_plainly(self):
        r = read("Ok sure , I will buy it", "hi")
        self.assertEqual(r["buyer_intent_primary"], "accept")
        self.assertIn("उन्होंने ऑर्डर पक्का कर दिया है। पर इस सौदे में आपका कोई पक्का भाव मेरे पास नहीं है", r["translated_text"])
        self.assertFalse(r["terms_from_last_quote"])
        d = run(generate_b2b_draft("haan manzoor hai", "hi", buyer_context=r["buyer_entities"]))
        self.assertTrue(d["needs_clarification"])
        self.assertEqual(d["local_readback"], ACCEPT_PACKS["hi"]["need_terms"])
        self.assertEqual(d["confidence_warning"], NEED_TERMS_EN)
        self.assertNotIn("couldn't understand", d["confidence_warning"])
        self.assertEqual(d["english_draft"], "")                                                 # nothing is drafted from nothing

    def test_the_artisan_can_still_state_the_terms_themselves(self):
        ctx = read("Ok sure , I will buy it", "hi")["buyer_entities"]
        said = "haan manzoor hai, 50 pieces 800 rupees each, 2 hafte mein delivery"
        d = run(generate_b2b_draft(said, "hi", buyer_context=ctx))
        self.assertFalse(d["needs_clarification"])
        self.assertEqual((d["entities"]["stance"], d["entities"]["quantity"], d["entities"]["price"]), ("accept", "50 pieces", "₹800"))

    def test_other_unclear_messages_still_get_the_generic_clarification(self):
        for ctx in (None, {}, read("Hello, do you make Banarasi sarees?")["buyer_entities"]):
            d = run(generate_b2b_draft("arre bhai woh wala maal chahiye", "hi", buyer_context=ctx))
            self.assertTrue(d["needs_clarification"])
            self.assertIn("couldn't understand", d["confidence_warning"])

    def test_the_text_written_by_an_llm_still_gets_the_note(self):
        fake = {"translated_text": "LLM SUMMARY", "buyer_summary_points": [], "mode": "openai_live"}
        # the model's summary is used only when LLM_REWORD is on (and it keeps every number): a key alone changes nothing
        with mock.patch("app.llm_config.reword_enabled", return_value=True), \
                mock.patch("app.engine._call_openai_buyer_translator", mock.AsyncMock(return_value=fake)):
            with_quote = read("Ok sure , I will buy it", "hi", QUOTE)
            without = read("Ok sure , I will buy it", "hi")
        self.assertTrue(with_quote["translated_text"].startswith("LLM SUMMARY ये शर्तें आपके पिछले पक्के भाव से ली गई हैं"))
        self.assertIn("कोई पक्का भाव मेरे पास नहीं है", without["translated_text"])
        self.assertEqual(with_quote["mode"], "openai_live")


class TestLanguages(unittest.TestCase):
    def test_every_language_has_the_same_complete_pack(self):
        self.assertEqual(set(ACCEPT_PACKS), set(SUPPORTED_LANGS))
        for lang, pack in ACCEPT_PACKS.items():
            self.assertEqual(set(pack), {"last_quote", "no_terms", "need_terms"}, lang)
            self.assertEqual(pack["last_quote"].count("{terms}"), 1, lang)
            self.assertNotIn("{", pack["no_terms"] + pack["need_terms"], lang)
            for key, text in pack.items():
                self.assertFalse(LATIN.search(text.replace("{terms}", "")), (lang, key, text))   # native script only
        self.assertIn("quantity, price and lead time", NEED_TERMS_EN)

    def test_both_notes_are_spoken_in_every_language_with_the_terms_in_that_language(self):
        for lang in SUPPORTED_LANGS:
            with self.subTest(lang=lang):
                a = read("Ok sure , I will buy it", lang, QUOTE)
                b = read("Ok sure , I will buy it", lang)
                self.assertIn(ACCEPT_PACKS[lang]["no_terms"], b["translated_text"])
                self.assertNotIn("{", a["translated_text"] + b["translated_text"])
                self.assertTrue(a["accept_note"] and b["accept_note"])
                self.assertFalse(LATIN.search(a["translated_text"]), a["translated_text"])
                self.assertFalse(LATIN.search(b["translated_text"]), b["translated_text"])
                self.assertIn("50", a["accept_note"])
                self.assertIn("800", a["accept_note"])
                d = run(generate_b2b_draft("haan", lang, buyer_context=b["buyer_entities"]))
                self.assertEqual(d["local_readback"], ACCEPT_PACKS[lang]["need_terms"])


@unittest.skipUnless(HAS_FASTAPI, "fastapi/testclient not installed")
class TestApiWithARealDeal(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        main_mod.DB_PATH = Path(self.tmp.name) / "test.db"
        main_mod._rate_buckets.clear()
        main_mod.init_db()
        self.client = TestClient(main_mod.app)
        self.h = {"X-Device-Id": "artisan-accept-1"}
        [os.environ.pop(_k, None) for _k in ("OPENAI_API_KEY", "LLM_API_KEY", "ASR_API_KEY")]

    def tearDown(self):
        main_mod._rate_buckets.clear()
        self.tmp.cleanup()

    def post(self, path, headers=None, **body):
        r = self.client.post(path, headers=headers or self.h, json=body)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def new_deal(self, headers=None):
        return self.post("/api/translate-buyer", headers, message="Hello, do you make Banarasi sarees? We need 50 pieces.", lang="hi")["deal_id"]

    def quote(self, deal_id, text="banarasi saree 50 pieces 800 rupees each 2 weeks", confirm=True, headers=None):
        d = self.post("/api/draft", headers, transcript=text, lang="hi", deal_id=deal_id)
        if confirm:
            self.post("/api/confirm", headers, draft_id=d["draft_id"], deal_id=deal_id)
        return d

    def yes(self, deal_id, message="Ok sure , I will buy it", lang="hi", headers=None):
        return self.post("/api/translate-buyer", headers, message=message, lang=lang, deal_id=deal_id)

    def test_the_whole_flow_buyer_says_yes_artisan_confirms_the_same_terms(self):
        deal = self.new_deal()
        self.quote(deal)
        r = self.yes(deal)
        self.assertEqual((r["buyer_intent"], r["buyer_intent_primary"], r["terms_from_last_quote"]), ("acceptance", "accept", True))
        self.assertEqual((r["buyer_entities"]["price"], r["buyer_entities"]["quantity"], r["buyer_entities"]["timeline"]), ("₹800", "50 pieces", "2 weeks"))
        self.assertIn("50 पीस", r["translated_text"])
        reply = self.post("/api/draft", transcript="haan manzoor hai", lang="hi", deal_id=deal, buyer_context=r["buyer_entities"], careful_mode=False)
        self.assertEqual((reply["entities"]["stance"], reply["entities"]["price"]), ("accept", "₹800"))
        self.assertTrue(reply["verification"]["verified"])
        self.assertIn("accept these terms", reply["english_draft"])
        self.assertEqual(reply["confirm_choices"], [])
        self.post("/api/confirm", draft_id=reply["draft_id"], deal_id=deal)               # the usual confirm gate, then send

    def test_the_latest_confirmed_quote_wins_and_a_draft_that_was_not_sent_is_ignored(self):
        deal = self.new_deal()
        self.quote(deal, "banarasi saree 50 pieces 800 rupees each 2 weeks")
        self.quote(deal, "banarasi saree 50 pieces 750 rupees each 10 days")
        self.quote(deal, "banarasi saree 50 pieces 500 rupees each 3 days", confirm=False)         # never sent
        e = self.yes(deal)["buyer_entities"]
        self.assertEqual((e["price"], e["timeline"]), ("₹750", "10 days"))

    def test_a_deal_with_no_confirmed_quote_says_so(self):
        deal = self.new_deal()
        self.quote(deal, confirm=False)
        r = self.yes(deal)
        self.assertFalse(r["terms_from_last_quote"])
        self.assertIn("कोई पक्का भाव मेरे पास नहीं है", r["translated_text"])
        self.assertIsNone(r["buyer_entities"]["price"])
        none = self.post("/api/translate-buyer", message="Ok sure , I will buy it", lang="hi")      # no deal at all
        self.assertFalse(none["terms_from_last_quote"])

    def test_a_quote_whose_price_basis_was_never_answered_is_not_used(self):
        deal = self.new_deal()
        self.quote(deal, "20 banarasi saree 40000 rupees 2 weeks")                                  # per piece or total? unanswered
        r = self.yes(deal)
        self.assertFalse(r["terms_from_last_quote"])
        self.assertIsNone(r["buyer_entities"]["price"])

    def test_another_device_cannot_borrow_a_quote(self):
        deal = self.new_deal()
        self.quote(deal)
        other = {"X-Device-Id": "artisan-accept-2"}
        r = self.yes(deal, headers=other)
        self.assertFalse(r["terms_from_last_quote"])
        self.assertIsNone(r["buyer_entities"]["price"])
        self.assertTrue(self.yes(deal)["terms_from_last_quote"])                                    # the owner still gets it

    def test_acceptance_never_bypasses_the_floor_guard(self):
        deal = self.new_deal()
        self.quote(deal)                                                                            # ₹800, confirmed before the floor existed
        self.post("/api/floors", product="banarasi saree", amount=1000, currency="INR")
        r = self.yes(deal)
        self.assertTrue(r["terms_from_last_quote"])
        reply = self.post("/api/draft", transcript="haan manzoor hai", lang="hi", deal_id=deal, buyer_context=r["buyer_entities"], careful_mode=False)
        self.assertEqual([c["kind"] for c in reply["confirm_choices"]], ["floor_guard"])            # ₹800 < ₹1000: it still has to be confirmed
        blocked = self.client.post("/api/confirm", headers=self.h, json={"draft_id": reply["draft_id"], "deal_id": deal})
        self.assertEqual(blocked.status_code, 409)

    def test_marathi_and_gujarati_artisans_get_the_terms_in_their_language(self):
        deal = self.new_deal()
        self.quote(deal)
        mr = self.yes(deal, "ok mi gheto", "mr")
        gu = self.yes(deal, "હું લઈશ", "gu")
        self.assertIn("या अटी तुमच्या मागील पक्क्या भावातून घेतल्या आहेत", mr["translated_text"])
        self.assertIn("આ શરતો તમારા છેલ્લા પાક્કા ભાવમાંથી લીધી છે", gu["translated_text"])
        self.assertIn("800 रुपये प्रति नग", mr["translated_text"])
        self.assertIn("800 રૂપિયા", gu["translated_text"])


if __name__ == "__main__":
    unittest.main()
