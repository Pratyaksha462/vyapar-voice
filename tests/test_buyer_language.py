"""J1: the buyer's language is first-class.

* the buyer's language/script is detected (en, hi-deva, hi-latn, mr, gu, ...) and returned as buyer_lang
* haggling / accept / sample request / question / inquiry are understood in English, Hindi, Hinglish,
  Marathi and Gujarati (a Hindi buyer's "700 में हो जाएगा?" is a counter-offer at 700, not an acceptance of 800)
* a non-English message is never described as "asked in English"
* Reply language ("Same as buyer" by default): the buyer gets the quote in their language and the English copy
  stays; highlights and verification work for both
"""

import asyncio
import os
import re
import sys
import tempfile
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

try:
    import httpx  # noqa: F401
except ImportError:
    sys.modules["httpx"] = types.ModuleType("httpx")

from app.buyer_intents import detect_buyer_intents, detect_buyer_language, price_mentions, proposed_price  # noqa: E402
from app.engine import SUPPORTED_LANGS, generate_b2b_draft, translate_buyer_message  # noqa: E402
from app.languages import BUYER_PACKS  # noqa: E402
from app.reply import REPLY_PACKS, compose_reply, resolve_reply_lang  # noqa: E402
from app.verify import verify_terms  # noqa: E402

try:
    from fastapi.testclient import TestClient
    import app.main as main_mod

    HAS_FASTAPI = True
except ImportError:
    HAS_FASTAPI = False

_LATIN = re.compile(r"[A-Za-z]")
TODAY = "2026-12-10"


def _run(coro):
    return asyncio.run(coro)


class Pinned(unittest.TestCase):
    def setUp(self):
        self._old = os.environ.get("VYAPAR_TODAY")
        os.environ["VYAPAR_TODAY"] = TODAY
        [os.environ.pop(_k, None) for _k in ("OPENAI_API_KEY", "LLM_API_KEY", "ASR_API_KEY")]

    def tearDown(self):
        if self._old is None:
            os.environ.pop("VYAPAR_TODAY", None)
        else:
            os.environ["VYAPAR_TODAY"] = self._old

    def buyer(self, text, lang="hi"):
        return _run(translate_buyer_message(text, lang))


class TestTheCasesFromTheBrief(Pinned):
    def test_hindi_haggling_at_700(self):
        r = self.buyer("दाम थोड़ा ज़्यादा है, 700 में हो जाएगा?")
        self.assertEqual(r["buyer_intent_primary"], "haggling")
        self.assertEqual(r["buyer_intent"], "counter_offer")
        self.assertEqual(r["buyer_entities"]["price"], "₹700")
        self.assertEqual(r["buyer_lang"], "hi-deva")

    def test_theek_hai_but_reduce_is_haggling_not_agreement(self):
        r = self.buyer("ठीक है, पर दाम कम करो")
        self.assertEqual(r["buyer_intent_primary"], "haggling")
        self.assertNotEqual(r["buyer_intent"], "acceptance")
        self.assertNotIn("accept", r["buyer_intents"])

    def test_gujarati_haggling(self):
        r = self.buyer("ભાવ થોડો ઓછો કરો")
        self.assertEqual((r["buyer_lang"], r["buyer_intent_primary"]), ("gu", "haggling"))

    def test_roman_marathi_inquiry_with_a_price_question(self):
        r = self.buyer("Mala 100 saadya havya aahet, kiti bhav lagel?")
        self.assertEqual((r["buyer_lang"], r["buyer_intent_primary"]), ("mr", "inquiry"))
        self.assertIn("price_question", r["buyer_intents"])
        self.assertEqual(r["buyer_entities"]["quantity"], "100 pieces")

    def test_kal_keeps_its_ambiguity_confirmation(self):
        r = self.buyer("भाई 50 पीस चाहिए, कल तक")
        need = r["buyer_entities"]["buyer_need"]
        self.assertTrue(need["confirm"])
        self.assertIn("kal", need["note"])
        self.assertEqual(need["iso"], "2026-12-11")
        self.assertTrue(any("kal" in w for w in r["buyer_warnings"]), r["buyer_warnings"])

    def test_english_cases_are_unchanged(self):
        r = self.buyer("Price is a bit high. Can you do ₹3,500 per piece if we order 100 pieces with delivery in 10 days?")
        self.assertEqual((r["buyer_intent"], r["buyer_lang"]), ("counter_offer", "en"))
        self.assertEqual(r["buyer_entities"]["price"], "₹3500")
        r = self.buyer("Hi, we love your Banarasi silk sarees. What is your MOQ, price per piece in rupees, and delivery time for 50 pieces?")
        self.assertEqual((r["buyer_intent"], r["buyer_lang"]), ("inquiry", "en"))
        r = self.buyer("Yes, we agree. Please deliver 20 sarees at 1200 rupees in 2 weeks")
        self.assertEqual(r["buyer_intent"], "acceptance")
        self.assertEqual(r["buyer_intent_primary"], "accept")


class TestIntentMatrix(Pinned):
    CASES = [
        # (message, primary intent, language, a tag that must be present)
        ("What is your MOQ and price?", "question", "en", "moq_question"),
        ("Hello, can you send 5 samples of zari fabric? Please share cost.", "sample_request", "en", "sample_request"),
        ("Yes, deal. We confirm the order.", "accept", "en", None),
        ("मुझे 5 सैंपल चाहिए", "sample_request", "hi-deva", None),
        ("हम 50 साड़ी लेंगे, कब तक मिलेगी?", "inquiry", "hi-deva", "delivery_question"),
        ("मंज़ूर है, ऑर्डर पक्का", "accept", "hi-deva", None),
        ("Rate thoda zyada hai, 700 mein ho jayega?", "haggling", "hi-latn", None),
        ("hume 50 saree chahiye, kya rate hai?", "inquiry", "hi-latn", "price_question"),
        ("pakka, order confirm karo", "accept", "hi-latn", None),
        ("आम्हाला 50 साड्या हव्यात, किंमत किती?", "inquiry", "mr", "price_question"),
        ("किंमत जास्त आहे, थोडी कमी करा", "haggling", "mr", None),
        ("मला 5 नमुने पाहिजेत", "sample_request", "mr", None),
        ("kimmat thodi jast aahe, 700 madhye jamel ka?", "haggling", "mr", None),
        ("અમને 50 સાડી જોઈએ છે, ભાવ શું છે?", "inquiry", "gu", "price_question"),
        ("ભાવ વધારે છે, 700 માં થશે?", "haggling", "gu", None),
        ("મંજૂર છે, ઓર્ડર કન્ફર્મ", "accept", "gu", None),
    ]

    def test_matrix(self):
        for text, primary, lang, tag in self.CASES:
            r = self.buyer(text)
            self.assertEqual(r["buyer_intent_primary"], primary, text)
            self.assertEqual(r["buyer_lang"], lang, text)
            self.assertEqual(r["buyer_intents"][0], primary, text)
            if tag:
                self.assertIn(tag, r["buyer_intents"], text)

    def test_every_message_has_a_summary_in_the_artisans_language(self):
        for lang in SUPPORTED_LANGS:
            for text, *_ in self.CASES:
                out = self.buyer(text, lang)["translated_text"]
                self.assertFalse(_LATIN.search(out), (lang, text, out))


class TestNeverSaysAskedInEnglish(Pinned):
    ENGLISH_WORDS = ("इंग्लिश", "इंग्रजी", "અંગ્રેજી", "ஆங்கில", "ఇంగ్లీష్", "ইংরেজি", "ಇಂಗ್ಲಿಷ್", "ഇംഗ്ലീഷ")

    def test_no_pack_prefix_mentions_english(self):
        for lang, pack in BUYER_PACKS.items():
            for key in ("prefix", "prefix_counter", "prefix_agreed"):
                for w in self.ENGLISH_WORDS:
                    self.assertNotIn(w, pack[key], (lang, key))

    def test_non_english_messages_in_every_artisan_language(self):
        for text in ("नमस्ते, हमें 50 साड़ी चाहिए, 800 रुपये", "hume 50 saree chahiye, 800 rupees", "आम्हाला 50 साड्या हव्यात", "અમને 50 સાડી જોઈએ છે"):
            for lang in SUPPORTED_LANGS:
                out = self.buyer(text, lang)["translated_text"]
                for w in self.ENGLISH_WORDS:
                    self.assertNotIn(w, out, (lang, text))


class TestCounterOfferPrice(Pinned):
    def test_the_lower_amount_is_the_offer_whatever_the_language(self):
        for text, offer, was in (
            ("नमस्ते, हमें 50 साड़ी चाहिए, 800 रुपये प्रति पीस। दाम थोड़ा ज़्यादा है, 700 में हो जाएगा?", "₹700", "₹800"),
            ("hume 50 saree chahiye, 800 rupees per piece. Rate thoda zyada hai, 700 mein ho jayega?", "₹700", "₹800"),
            ("Hi, we need 50 sarees at 800 rupees per piece. Price is a bit high, can you do 700?", "₹700", "₹800"),
            ("Can you reduce it to $12 each? We saw $15 on your site", "$12", "$15"),
        ):
            e = self.buyer(text)["buyer_entities"]
            self.assertEqual((e["price"], e.get("previous_price")), (offer, was), text)

    def test_a_lone_offer_is_still_the_offer(self):
        self.assertEqual(self.buyer("We need 20 sarees. How about 650?")["buyer_entities"]["price"], "₹650")

    def test_without_haggling_nothing_changes(self):
        e = self.buyer("We can do 50 sarees at 800 rupees per piece, 2 weeks")["buyer_entities"]
        self.assertEqual((e["price"], e.get("previous_price")), ("₹800", None))

    def test_helpers(self):
        self.assertEqual(proposed_price("800 rupees, can you do 700?", True)[1], 700.0)
        self.assertIsNone(proposed_price("800 rupees and 700 rupees", False))
        self.assertEqual([a for _, _, a in price_mentions("₹3,500 each")], [3500.0])


class TestLanguageDetection(unittest.TestCase):
    def test_labels(self):
        for text, lang in (
            ("Hi, we need 50 sarees by 1 January. What is your price?", "en"),
            ("हमें 50 साड़ी चाहिए, 800 रुपये प्रति पीस", "hi-deva"),
            ("Namaste, hume 50 saree chahiye, 800 rupees per piece, 2 hafte mein delivery", "hi-latn"),
            ("आम्हाला 50 साड्या हव्यात, किंमत किती?", "mr"),
            ("Mala 100 saadya havya aahet, kiti bhav lagel?", "mr"),
            ("અમને 50 સાડી જોઈએ છે", "gu"),
            ("amne 50 saadi joiye chhe, ketla ma thase?", "gu"),
            ("வணக்கம், 50 சேலை வேண்டும்", "ta"),
            ("ਸਾਨੂੰ 50 ਸਾੜ੍ਹੀਆਂ ਚਾਹੀਦੀਆਂ ਹਨ", "other"),
            ("800", "en"),
        ):
            self.assertEqual(detect_buyer_language(text)["lang"], lang, text)

    def test_codes(self):
        self.assertEqual(detect_buyer_language("hume 50 saree chahiye kya rate hai")["code"], "hi")
        self.assertEqual(detect_buyer_language("हमें 50 साड़ी चाहिए")["code"], "hi")

    def test_unreadable_scripts_are_not_guessed(self):
        r = _run(translate_buyer_message("ਸਾਨੂੰ 50 ਸਾੜ੍ਹੀਆਂ ਚਾਹੀਦੀਆਂ ਹਨ, 800 ਰੁਪਏ", "hi"))
        self.assertEqual((r["buyer_lang"], r["buyer_intent_primary"]), ("other", "unreadable"))
        self.assertIn("50", r["translated_text"])
        self.assertIn("800", r["translated_text"])
        self.assertTrue(r["buyer_warnings"])


class TestReplyLanguageResolution(unittest.TestCase):
    def test_same_as_buyer(self):
        for tag, code, expect in (("en", "en", "en"), ("hi-deva", "hi", "hi"), ("mr", "mr", "mr"), ("gu", "gu", "gu"),
                                  ("hi-latn", "hi", "en"), ("ta", "ta", "en"), ("other", "other", "en")):
            got, _ = resolve_reply_lang("buyer", {"buyer_lang": tag, "buyer_lang_code": code})
            self.assertEqual(got, expect, tag)

    def test_default_and_explicit_choices(self):
        self.assertEqual(resolve_reply_lang(None, {"buyer_lang": "mr", "buyer_lang_code": "mr"})[0], "mr")
        self.assertEqual(resolve_reply_lang("buyer", None)[0], "en")                      # no buyer message: English
        self.assertEqual(resolve_reply_lang("hi", {"buyer_lang_code": "mr"})[0], "hi")    # the artisan's choice wins
        self.assertEqual(resolve_reply_lang("hr", {})[0], "hi")
        self.assertEqual(resolve_reply_lang("zz", {})[0], "en")

    def test_the_artisan_is_told_when_it_falls_back(self):
        self.assertIn("Tamil", resolve_reply_lang("buyer", {"buyer_lang": "ta", "buyer_lang_code": "ta"})[1])
        self.assertIn("Roman", resolve_reply_lang("buyer", {"buyer_lang": "hi-latn", "buyer_lang_code": "hi"})[1])


class TestComposeReply(Pinned):
    def entities(self, text, lang="mr", **kw):
        return _run(generate_b2b_draft(text, lang, **kw))["entities"]

    def test_hindi_reply_content(self):
        rep = compose_reply(self.entities("12 sarees 1500 rupees each 2 weeks, 1 Jan tak chahiye"), "hi")
        t = rep["text"]
        for want in ("उत्पाद: साड़ी", "मात्रा: 12 साड़ियाँ", "प्रति पीस कीमत: 1500 रुपये", "अनुमानित कुल ऑर्डर कीमत: 18000 रुपये",
                     "अनुमानित निर्माण समय: 2 हफ्ते", "डिलीवरी की तारीख: 1 जनवरी 2027"):
            self.assertIn(want, t)
        self.assertIn("12 साड़ियाँ", rep["highlights"])
        self.assertIn("1500 रुपये", rep["highlights"])
        self.assertFalse(_LATIN.search(t), t)

    def test_marathi_and_gujarati(self):
        mr = compose_reply(self.entities("12 sarees 1500 rupees each 2 weeks"), "mr")["text"]
        self.assertIn("संख्या: 12 साड्या", mr)
        self.assertIn("प्रति नग किंमत: 1500 रुपये", mr)
        self.assertIn("अंदाजे उत्पादन वेळ: 2 आठवडे", mr)
        gu = compose_reply(self.entities("12 sarees 1500 rupees each 2 weeks"), "gu")["text"]
        self.assertIn("જથ્થો: 12 સાડીઓ", gu)
        self.assertIn("પ્રતિ પીસ ભાવ: 1500 રૂપિયા", gu)
        self.assertIn("અંદાજિત ઉત્પાદન સમય: 2 અઠવાડિયા", gu)
        for t in (mr, gu):
            self.assertFalse(_LATIN.search(t), t)
        kn = compose_reply(self.entities("12 sarees 1500 rupees each 2 weeks"), "kn")["text"]
        self.assertIn("ಪ್ರಮಾಣ: 12 ಸೀರೆಗಳು", kn)
        self.assertIn("ಪ್ರತಿ ಪೀಸ್ ಬೆಲೆ: 1500 ರೂಪಾಯಿ", kn)
        self.assertIn("ಅಂದಾಜು ತಯಾರಿಕೆ ಸಮಯ: 2 ವಾರಗಳು", kn)
        self.assertFalse(_LATIN.search(kn), kn)

    def test_a_total_quote_says_total(self):
        t = compose_reply(self.entities("3 sarees total price 40000"), "hi")["text"]
        self.assertIn("कुल ऑर्डर कीमत: 40000 रुपये", t)
        self.assertNotIn("प्रति पीस कीमत", t)

    def test_an_unanswered_price_basis_is_not_claimed_either_way(self):
        t = compose_reply(self.entities("3 sarees 40000 rupees"), "hi")["text"]
        self.assertIn("प्रति पीस या कुल: पुष्टि बाकी", t)
        self.assertNotIn("कुल ऑर्डर कीमत", t)

    def test_buyers_own_dates_are_lines_verification_can_ignore(self):
        buyer = self.buyer_ctx("Hello, we need 20 sarees by 1 January. Price?")
        res = _run(generate_b2b_draft("1500 rupees each, 4 weeks", "mr", buyer_context=buyer))
        rep = compose_reply(res["entities"], "hi")
        self.assertIn("आपकी मांगी गई डिलीवरी: 1 जनवरी 2027", rep["text"])
        self.assertEqual(len(rep["ignore"]), 2)
        from app.engine import carried_for_verification, verification_ignore_snippets
        v = verify_terms("1500 rupees each, 4 weeks", rep["text"], res["local_readback"], "mr",
                         carried_terms=carried_for_verification(buyer, res["entities"]),
                         ignore_snippets=verification_ignore_snippets(res["entities"], "mr") + rep["ignore"])
        self.assertTrue(v["verified"], v["summary"])

    def buyer_ctx(self, text):
        return _run(translate_buyer_message(text, "mr"))["buyer_entities"]

    def test_gst_and_payment_wording(self):
        e = self.entities("12 sarees 1500 rupees each bank details")
        rep = compose_reply(e, "hi", {"gst_percent": 5, "upi_id": "kashi@okicici", "gstin": "09ABCDE1234F1Z5", "shop_name": "Kashi Looms", "city": "Varanasi"})
        self.assertIn("5% जीएसटी", rep["text"])
        self.assertIn("kashi@okicici", rep["text"])
        self.assertIn("Kashi Looms (Varanasi)", rep["text"])

    def test_english_has_no_pack_and_every_pack_is_complete(self):
        self.assertIsNone(compose_reply({}, "en"))
        keys = set(REPLY_PACKS["hi"])
        for lang, pack in REPLY_PACKS.items():
            self.assertEqual(set(pack), keys, lang)
            self.assertEqual(set(pack["greeting"]), set(REPLY_PACKS["hi"]["greeting"]), lang)
            self.assertEqual(set(pack["closing"]), set(REPLY_PACKS["hi"]["closing"]), lang)


@unittest.skipUnless(HAS_FASTAPI, "fastapi/testclient not installed")
class TestApiReply(Pinned):
    def setUp(self):
        super().setUp()
        self.tmp = tempfile.TemporaryDirectory()
        main_mod.DB_PATH = Path(self.tmp.name) / "test.db"
        main_mod._rate_buckets.clear()
        main_mod.init_db()
        self.client = TestClient(main_mod.app)
        self.h = {"X-Device-Id": "reply-lang-dev"}

    def tearDown(self):
        main_mod._rate_buckets.clear()
        self.tmp.cleanup()
        super().tearDown()

    def post(self, path, **body):
        r = self.client.post(path, headers=self.h, json=body)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def hindi_buyer(self):
        return self.post("/api/translate-buyer", message="नमस्ते, हमें 12 साड़ी चाहिए, 1 जनवरी तक। रेट क्या है?", lang="mr")

    def test_default_is_same_as_buyer_with_the_english_copy_kept(self):
        b = self.hindi_buyer()
        self.assertEqual(b["buyer_lang"], "hi-deva")
        d = self.post("/api/draft", transcript="१५०० रुपये प्रति नग, २ आठवडे", lang="mr", buyer_context=b["buyer_entities"], deal_id=b["deal_id"])
        self.assertEqual(d["reply_lang"], "hi")
        self.assertIn("प्रति पीस कीमत: 1500 रुपये", d["reply_draft"])
        self.assertIn("Unit Price: ₹1500 per piece", d["english_draft"])      # English copy
        self.assertTrue(d["local_readback"])                                    # Marathi read-back for the artisan
        self.assertIn("12 साड़ियाँ", d["reply_highlights"])                     # highlights in the reply
        self.assertIn("12 sarees", d["highlights"])                             # and in the English copy

    def test_both_versions_are_verified(self):
        b = self.hindi_buyer()
        d = self.post("/api/draft", transcript="१५०० रुपये प्रति नग, २ आठवडे", lang="mr", buyer_context=b["buyer_entities"], deal_id=b["deal_id"])
        self.assertTrue(d["verification"]["verified"])
        self.assertTrue(d["verification_reply"]["verified"], d["verification_reply"])
        keys = {c["key"] for c in d["verification_reply"]["checks"]}
        self.assertTrue({"quantity", "price", "lead_time"} <= keys)

    def test_a_wrong_number_in_the_reply_is_caught(self):
        d = self.post("/api/draft", transcript="12 sarees 1500 rupees each 2 weeks", lang="hi", reply_lang="hi")
        tampered = d["reply_draft"].replace("1500 रुपये", "1600 रुपये")
        v = verify_terms("12 sarees 1500 rupees each 2 weeks", tampered, d["local_readback"], "hi")
        self.assertFalse(v["verified"])
        self.assertIn("price", [m["key"] for m in v["mismatches"]])

    def test_explicit_choices_override_the_buyer(self):
        b = self.hindi_buyer()
        for rl, expect in (("en", "en"), ("mr", "mr"), ("gu", "gu"), ("buyer", "hi")):
            d = self.post("/api/draft", transcript="१५०० रुपये प्रति नग", lang="mr", buyer_context=b["buyer_entities"], reply_lang=rl)
            self.assertEqual(d["reply_lang"], expect, rl)
        en = self.post("/api/draft", transcript="१५०० रुपये प्रति नग", lang="mr", buyer_context=b["buyer_entities"], reply_lang="en")
        self.assertEqual(en["reply_draft"], en["english_draft"])
        self.assertIsNone(en["verification_reply"])

    def test_no_buyer_message_means_english(self):
        d = self.post("/api/draft", transcript="12 sarees 1500 rupees each", lang="hi")
        self.assertEqual(d["reply_lang"], "en")

    def test_edit_and_resolve_keep_the_reply_language(self):
        b = self.hindi_buyer()
        d = self.post("/api/draft", transcript="१५०० रुपये, २ आठवडे", lang="mr", buyer_context=b["buyer_entities"], deal_id=b["deal_id"])
        self.assertEqual(d["reply_lang"], "hi")
        self.assertEqual(d["confirm_choices"][0]["term"], "price_basis")           # basis question
        r = self.post("/api/resolve-choice", draft_id=d["draft_id"], entities=d["entities"], chosen_term="price_basis",
                      chosen_option="unit", lang="mr")
        self.assertEqual(r["reply_lang"], "hi")
        self.assertIn("प्रति पीस कीमत: 1500 रुपये", r["reply_draft"])
        e = self.post("/api/edit", instruction="price 1800 rupees kar do", previous_draft=r["english_draft"], previous_entities=r["entities"], lang="mr")
        self.assertEqual(e["reply_lang"], "hi")
        self.assertIn("1800 रुपये", e["reply_draft"])

    def test_changing_the_reply_language_after_drafting(self):
        d = self.post("/api/draft", transcript="12 sarees 1500 rupees each 2 weeks", lang="hi")
        r = self.post("/api/reply", entities=d["entities"], lang="hi", reply_lang="gu")
        self.assertEqual(r["reply_lang"], "gu")
        self.assertIn("પ્રતિ પીસ ભાવ: 1500 રૂપિયા", r["reply_draft"])
        self.assertTrue(r["verification_reply"]["verified"])

    def test_kannada_buyer_to_hindi_artisan_and_back_to_kannada(self):
        b = self.post(
            "/api/translate-buyer",
            message="ನಮಸ್ಕಾರ, ನಮಗೆ 50 ಬನಾರಸಿ ಸೀರೆಗಳು ಬೇಕು, ಪ್ರತಿ ಪೀಸ್ 800 ರೂಪಾಯಿ, 2 ವಾರದಲ್ಲಿ. 700ಕ್ಕೆ ಕೊಡ್ತೀರಾ?",
            lang="hi",
        )
        self.assertEqual(b["buyer_lang"], "kn")
        self.assertEqual(b["buyer_intent_primary"], "haggling")
        self.assertIn("बनारसी साड़ी", b["translated_text"])
        d = self.post("/api/draft", transcript="750 rupaye prati piece, 2 hafte", lang="hi", buyer_context=b["buyer_entities"], deal_id=b["deal_id"])
        self.assertEqual(d["reply_lang"], "kn")
        self.assertIn("ಪ್ರತಿ ಪೀಸ್ ಬೆಲೆ: 750 ರೂಪಾಯಿ", d["reply_draft"])
        self.assertIn("Unit Price: ₹750 per piece", d["english_draft"])
        self.assertTrue(d["verification"]["verified"])

    def test_history_reloads_the_reply_in_the_buyers_language(self):
        b = self.hindi_buyer()
        self.post("/api/draft", transcript="१५०० रुपये प्रति नग, २ आठवडे", lang="mr", buyer_context=b["buyer_entities"], deal_id=b["deal_id"])
        item = self.client.get("/api/history", headers=self.h).json()["items"][0]
        self.assertEqual(item["reply_lang"], "hi")
        self.assertIn("प्रति पीस कीमत", item["reply_draft"])


class TestFrontendWiring(unittest.TestCase):
    def test_pieces_exist(self):
        js = (ROOT / "static/app.js").read_text(encoding="utf-8")
        html = (ROOT / "static/index.html").read_text(encoding="utf-8")
        sw = (ROOT / "static/sw.js").read_text(encoding="utf-8")
        for needle in ("reply_lang: state.replyLang", "getReplyText()", "pickVerification", "/api/reply", "renderBuyerLanguage"):
            self.assertIn(needle, js, needle)
        self.assertIn("encodeURIComponent(getReplyText())", js)           # WhatsApp share uses the reply language
        self.assertIn("writeText(getReplyText())", js)                    # and so does Copy
        for needle in ('id="replyLangSelect"', 'value="buyer"', 'id="replyDraft"', 'id="buyerLangChip"'):
            self.assertIn(needle, html, needle)
        cache = int(re.search(r"vyapar-voice-shell-v(\d+)", sw).group(1))
        self.assertGreaterEqual(cache, 18)
        self.assertIn(f"/static/app.js?v={cache}", sw)
        self.assertIn(f"/static/app.js?v={cache}", html)


if __name__ == "__main__":
    unittest.main()
