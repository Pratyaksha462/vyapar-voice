import asyncio
import re
import sys
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Allow running engine unit tests in minimal Python environments without httpx installed.
try:
    import httpx  # noqa: F401
except ImportError:
    sys.modules["httpx"] = types.ModuleType("httpx")

from app.engine import (  # noqa: E402
    LANG_PACKS,
    SUPPORTED_LANGS,
    apply_voice_edit,
    generate_b2b_draft,
    render_readback,
    transcribe_audio_bytes,
    translate_buyer_message,
)


def _run(coro):
    return asyncio.run(coro)


class TestTradeGlossaryAndCurrencies(unittest.TestCase):
    def test_two_kodi_and_zari_conversion(self):
        res = _run(
            generate_b2b_draft(
                "Buyer ko bolo 2 kodi zari silk saree hai, 1500 rupees per piece, 2 weeks lagega",
                "hi",
            )
        )
        self.assertFalse(res["needs_clarification"])
        self.assertEqual(res["entities"]["product"], "silk saree")
        self.assertEqual(res["entities"]["quantity"], "40 pieces")
        self.assertEqual(res["entities"]["price"], "₹1500")
        self.assertEqual(res["entities"]["timeline"], "2 weeks")
        self.assertIn("2 kodi → 40 pieces", res["glossary_applied"])
        self.assertIn("zari → metallic zari thread", res["glossary_applied"])

    def test_other_trade_glossary_terms(self):
        res = _run(
            generate_b2b_draft(
                "Banarasi saree zari tana bana 3 darjan 2000 rupees three weeks",
                "hi",
            )
        )
        self.assertEqual(res["entities"]["quantity"], "36 pieces")
        self.assertEqual(res["entities"]["price"], "₹2000")
        self.assertEqual(res["entities"]["timeline"], "3 weeks")
        self.assertIn("Metallic zari thread", res["entities"]["specs"])
        self.assertIn("Warp and weft construction", res["entities"]["specs"])

    def test_rupees_vs_dollars_distinction(self):
        inr = _run(
            generate_b2b_draft(
                "Buyer ko bol do ki silk weave mein two weeks lagega, minimum order 50 pieces hai, aur price 800 rupees each",
                "hi",
            )
        )
        usd = _run(
            generate_b2b_draft(
                "Export buyer ko bol do ki silk weave mein two weeks lagega, minimum order 50 pieces hai, aur price 10 dollars each",
                "hi",
            )
        )
        self.assertEqual(inr["entities"]["price"], "₹800")
        self.assertIn("800 रुपये", inr["local_readback"])
        self.assertEqual(usd["entities"]["price"], "$10")
        self.assertIn("10 डॉलर", usd["local_readback"])


class TestNeverGuessesSafetyGate(unittest.TestCase):
    def test_slang_refusal(self):
        for slang in ("bhaiya woh jhakas wala patti bhej dena", "ek number jhakas hai"):
            res = _run(generate_b2b_draft(slang, "hi"))
            self.assertTrue(res["needs_clarification"], slang)
            self.assertEqual(res["english_draft"], "")
            self.assertEqual(res["highlights"], [])

    def test_inaudible_marker_refusal(self):
        res = _run(generate_b2b_draft("silk saree [inaudible]", "hi"))
        self.assertTrue(res["needs_clarification"])
        self.assertEqual(res["english_draft"], "")

    def test_missing_price_warns_instead_of_guessing(self):
        res = _run(generate_b2b_draft("silk saree 2 weeks", "hi"))
        self.assertFalse(res["needs_clarification"])
        self.assertIsNone(res["entities"]["price"])
        self.assertIsNone(res["entities"]["quantity"])
        self.assertIsNotNone(res["confidence_warning"])
        self.assertIn("Double-check needed", res["confidence_warning"])


class TestDevanagariAndImplicitPhrasing(unittest.TestCase):
    def test_devanagari_implicit_rate_and_quantity(self):
        res = _run(generate_b2b_draft("सिल्क साड़ी 25 है और उसका रेट 25000 है", "hi"))
        self.assertFalse(res["needs_clarification"])
        self.assertEqual(res["entities"]["product"], "silk saree")
        self.assertEqual(res["entities"]["quantity"], "25 pieces")
        self.assertEqual(res["entities"]["price"], "₹25000")

    def test_hindi_connector_price(self):
        res = _run(generate_b2b_draft("10000 की पांच साड़ियां है", "hi"))
        self.assertFalse(res["needs_clarification"])
        self.assertEqual(res["entities"]["product"], "saree")
        self.assertEqual(res["entities"]["quantity"], "5 sarees")
        self.assertEqual(res["entities"]["price"], "₹10000")

    def test_devanagari_digits_and_indian_commas(self):
        res = _run(generate_b2b_draft("रेशम साड़ी २५,००० रुपये है और ५० पीस, २ हफ्ते में", "hi"))
        self.assertEqual(res["entities"]["product"], "silk saree")
        self.assertEqual(res["entities"]["quantity"], "50 pieces")
        self.assertEqual(res["entities"]["price"], "₹25000")
        self.assertEqual(res["entities"]["timeline"], "2 weeks")

    def test_marathi_and_haryanvi_inputs(self):
        mr = _run(generate_b2b_draft("बनारसी साडी 20 नग किंमत 1,500 रुपये 2 आठवडे", "mr"))
        self.assertEqual(mr["entities"]["product"], "banarasi saree")
        self.assertEqual(mr["entities"]["quantity"], "20 pieces")
        self.assertEqual(mr["entities"]["price"], "₹1500")
        self.assertEqual(mr["entities"]["timeline"], "2 weeks")
        self.assertIn("1500 रुपये", mr["local_readback"])
        self.assertFalse(re.search(r"[A-Za-z]", mr["local_readback"]))

        mr_hajar = _run(generate_b2b_draft("50 साडी 25 हजाराच्या दोन हप्त्यामध्ये मिळतील", "mr"))
        self.assertEqual(mr_hajar["entities"]["product"], "saree")
        self.assertEqual(mr_hajar["entities"]["quantity"], "50 sarees")
        self.assertEqual(mr_hajar["entities"]["price"], "₹25000")
        self.assertEqual(mr_hajar["entities"]["timeline"], "2 weeks")
        # "50 sarees of 25 thousand" is per piece or total? It now asks (price basis) instead of guessing.
        self.assertTrue(mr_hajar["entities"]["needs_price_basis"])
        self.assertTrue(mr_hajar["confidence_warning"].startswith("Price basis unclear"), mr_hajar["confidence_warning"])

        eng_time = _run(generate_b2b_draft("50 saree 25 thousand rupees 2 weeks it will take to", "mr"))
        self.assertEqual(eng_time["entities"]["price"], "₹25000")
        self.assertEqual(eng_time["entities"]["timeline"], "2 weeks")

        # Compound numbers, hundreds, and inflected Marathi/Hindi/Haryanvi/Gujarati forms
        mr_inflected = _run(generate_b2b_draft("पन्नास साड्यांची किंमत पाचशे रुपये दीड महिना", "mr"))
        self.assertEqual(mr_inflected["entities"]["product"], "saree")
        self.assertEqual(mr_inflected["entities"]["quantity"], "50 sarees")
        self.assertEqual(mr_inflected["entities"]["price"], "₹500")
        self.assertEqual(mr_inflected["entities"]["timeline"], "1.5 months")

        mr_hajar_loc = _run(generate_b2b_draft("पंचवीस पीस पन्नास हजारांमध्ये", "mr"))
        self.assertEqual(mr_hajar_loc["entities"]["quantity"], "25 pieces")
        self.assertEqual(mr_hajar_loc["entities"]["price"], "₹50000")

        compound = _run(generate_b2b_draft("twenty five silk sarees five hundred rupees two weeks", "hi"))
        self.assertEqual(compound["entities"]["product"], "silk saree")
        self.assertEqual(compound["entities"]["quantity"], "25 sarees")
        self.assertEqual(compound["entities"]["price"], "₹500")
        self.assertEqual(compound["entities"]["timeline"], "2 weeks")

        gu_in = _run(generate_b2b_draft("પચીસ બનારસી સાડી બે હજાર રૂપિયા ત્રણ અઠવાડિયા", "gu"))
        self.assertEqual(gu_in["entities"]["product"], "banarasi saree")
        self.assertEqual(gu_in["entities"]["quantity"], "25 sarees")
        self.assertEqual(gu_in["entities"]["price"], "₹2000")
        self.assertEqual(gu_in["entities"]["timeline"], "3 weeks")

        hr = _run(generate_b2b_draft("सिल्क साड़ी 30 पीस दाम 1200 रुपये 2 हफ्ते", "hr"))
        self.assertEqual(hr["entities"]["product"], "silk saree")
        self.assertEqual(hr["entities"]["quantity"], "30 pieces")
        self.assertEqual(hr["entities"]["price"], "₹1200")
        self.assertIn("सै", hr["local_readback"])
        self.assertFalse(re.search(r"[A-Za-z]", hr["local_readback"]))

    def test_five_consecutive_pure_hindi_scenarios(self):
        scenarios = [
            ("पैंतीस बनारसी साड़ियां पंद्रह सौ रूपए तीन सप्ताह", "banarasi saree", "35 sarees", "₹1500", "3 weeks"),
            ("हजार रुपए सौ पीस दस दिन", "handcrafted order", "100 pieces", "₹1000", "10 days"),
            ("दो हजार पांच सौ रुपए पचास दुपट्टे साढ़े तीन हफ्ते", "dupatta", "50 pieces", "₹2500", "3.5 weeks"),
            ("दो कोड़ी ज़री सिल्क साड़ी अठारह सौ रुपए दो हफ्ते", "silk saree", "40 pieces", "₹1800", "2 weeks"),
            ("पचहत्तर कॉटन कुर्ते साढ़े तीन हजार रुपए एक महीने", "cotton kurta", "75 pieces", "₹3500", "1 month"),
        ]
        for spoken, exp_prod, exp_qty, exp_price, exp_time in scenarios:
            res = _run(generate_b2b_draft(spoken, "hi"))
            self.assertFalse(res["needs_clarification"], f"Failed on: {spoken}")
            self.assertEqual(res["entities"]["product"], exp_prod)
            self.assertEqual(res["entities"]["quantity"], exp_qty)
            self.assertEqual(res["entities"]["price"], exp_price)
            self.assertEqual(res["entities"]["timeline"], exp_time)
            # these have no "per piece"/"total" cue, so the only warning allowed is the price-basis question
            warn = res["confidence_warning"]
            self.assertTrue(warn is None or warn.startswith("Price basis unclear"), warn)
            self.assertFalse(re.search(r"[A-Za-z]", res["local_readback"]))

        # And a 6th voice edit in pure Hindi updates price cleanly while keeping everything else
        edited = _run(apply_voice_edit("कीमत बाईस सौ कर दो", res["entities"], res["english_draft"], "hi"))
        self.assertEqual(edited["entities"]["price"], "₹2200")
        self.assertEqual(edited["entities"]["quantity"], "75 pieces")
        self.assertEqual(edited["entities"]["timeline"], "1 month")

    def test_large_indian_scales_and_regional_be_accent(self):
        # Regional accent "बे" = 2 ("बे हजार" -> 2000, "बे सौ" -> 200, "बे हफ्ते" -> 2 weeks)
        be_res = _run(generate_b2b_draft("बनारसी साड़ी बे सौ पीस बे हजार रुपए बे हफ्ते", "hi"))
        self.assertEqual(be_res["entities"]["quantity"], "200 pieces")
        self.assertEqual(be_res["entities"]["price"], "₹2000")
        self.assertEqual(be_res["entities"]["timeline"], "2 weeks")

        be_latin = _run(generate_b2b_draft("silk saree be sau pieces be hajar rupees be hafte", "hi"))
        self.assertEqual(be_latin["entities"]["quantity"], "200 pieces")
        self.assertEqual(be_latin["entities"]["price"], "₹2000")
        self.assertEqual(be_latin["entities"]["timeline"], "2 weeks")

        # Large numbers from 100 to 10,00,00,000+ (crore, arab, million, commas, multi-scale)
        crore = _run(generate_b2b_draft("दस करोड़ रुपए सौ पीस दो हफ्ते", "hi"))
        self.assertEqual(crore["entities"]["price"], "₹100000000")
        self.assertEqual(crore["entities"]["quantity"], "100 pieces")

        commas = _run(generate_b2b_draft("silk saree 10,00,00,000 rupees 1,000 pieces 2 weeks", "hi"))
        self.assertEqual(commas["entities"]["price"], "₹100000000")
        self.assertEqual(commas["entities"]["quantity"], "1000 pieces")

        compound = _run(generate_b2b_draft("एक करोड़ पच्चीस लाख तीस हजार पांच सौ रुपए पचास पीस", "hi"))
        self.assertEqual(compound["entities"]["price"], "₹12530500")
        self.assertEqual(compound["entities"]["quantity"], "50 pieces")

        hundred_crore = _run(generate_b2b_draft("सौ करोड़ रुपए 500 पीस", "hi"))
        self.assertEqual(hundred_crore["entities"]["price"], "₹1000000000")
        self.assertEqual(hundred_crore["entities"]["quantity"], "500 pieces")

    def test_all_supported_readbacks_have_no_latin_letters(self):
        sample_entities = {
            "product": "banarasi saree",
            "quantity": "50 pieces",
            "price": "₹1500",
            "timeline": "2 weeks",
            "specs": ["Metallic zari thread"],
        }
        for lang in SUPPORTED_LANGS:
            rb = render_readback(sample_entities, lang)
            self.assertTrue(rb)
            self.assertFalse(re.search(r"[A-Za-z]", rb), f"Unexpected Latin in {lang}: {rb}")


class TestVoiceEditsAndBuyerNegotiation(unittest.TestCase):
    def test_voice_edit_preserves_existing_fields(self):
        base = _run(generate_b2b_draft("सिल्क साड़ी 25 है और उसका रेट 25000 है", "hi"))
        edited = _run(apply_voice_edit("रेट 30000 कर दो", base["entities"], base["english_draft"], "hi"))
        self.assertEqual(edited["entities"]["quantity"], "25 pieces")
        self.assertEqual(edited["entities"]["price"], "₹30000")

        unclear_edit = _run(apply_voice_edit("arre woh patti", edited["entities"], edited["english_draft"], "hi"))
        self.assertTrue(unclear_edit["needs_clarification"])
        self.assertEqual(unclear_edit["entities"]["price"], "₹30000")

    def test_buyer_translation_inquiry_counter_and_acceptance(self):
        inq = _run(
            translate_buyer_message(
                "Hi, we love your Banarasi silk sarees. What is your MOQ, price per piece in rupees, and delivery time for 50 pieces?",
                "mr",
            )
        )
        self.assertEqual(inq["buyer_intent"], "inquiry")
        self.assertEqual(inq["buyer_entities"]["product"], "banarasi silk")
        self.assertEqual(inq["buyer_entities"]["quantity"], "50 pieces")
        self.assertFalse(re.search(r"[A-Za-z]", inq["translated_text"]))

        counter = _run(
            translate_buyer_message(
                "Price is a bit high. Can you do ₹3,500 per piece if we order 100 pieces with delivery in 10 days?",
                "hr",
            )
        )
        self.assertEqual(counter["buyer_intent"], "counter_offer")
        self.assertEqual(counter["buyer_entities"]["price"], "₹3500")
        self.assertFalse(re.search(r"[A-Za-z]", counter["translated_text"]))

        firm_hi = _run(
            generate_b2b_draft(
                "कम से कम 3800 रुपये लगेगा, इससे कम नहीं होगा",
                "hi",
                buyer_context=counter["buyer_entities"],
            )
        )
        self.assertEqual(firm_hi["entities"]["stance"], "counter")
        self.assertEqual(firm_hi["entities"]["price"], "₹3800")
        self.assertEqual(firm_hi["entities"]["quantity"], "100 pieces")

        firm_hi_alt = _run(
            generate_b2b_draft(
                "4000 रुपये से कम नहीं होगा",
                "hi",
                buyer_context=counter["buyer_entities"],
            )
        )
        self.assertEqual(firm_hi_alt["entities"]["stance"], "counter")
        self.assertEqual(firm_hi_alt["entities"]["price"], "₹4000")
        self.assertEqual(firm_hi_alt["entities"]["quantity"], "100 pieces")

        acc = _run(
            translate_buyer_message(
                "I am ready to buy 2000 pieces at a price of 100000 rupees",
                "hi",
            )
        )
        self.assertEqual(acc["buyer_intent"], "acceptance")
        self.assertIn("100000 रुपये", acc["translated_text"])
        self.assertIn("2000 पीस", acc["translated_text"])

        pay = _run(
            translate_buyer_message(
                "Yes I am ready to pay 2000 for all the pieces, this is the address, kindly share your details",
                "hi",
            )
        )
        self.assertEqual(pay["buyer_intent"], "acceptance")
        self.assertNotIn("2000 पीस", pay["translated_text"])

    def test_context_carry_over_for_negotiation_reply(self):
        inq = _run(
            translate_buyer_message(
                "Hi, we love your Banarasi silk sarees. What is your MOQ, price per piece in rupees, and delivery time for 50 pieces?",
                "hi",
            )
        )
        reply = _run(generate_b2b_draft("1200 rupees per piece, 2 weeks", "hi", buyer_context=inq["buyer_entities"]))
        self.assertFalse(reply["needs_clarification"])
        self.assertEqual(reply["entities"]["product"], "banarasi silk")
        self.assertEqual(reply["entities"]["quantity"], "50 pieces")
        self.assertEqual(reply["entities"]["price"], "₹1200")

        # Artisan counters with standalone scale words ("हजार रुपए सौ पीस" -> ₹1000, 100 pieces)
        counter_reply = _run(
            generate_b2b_draft(
                "हजार रुपए सौ पीस",
                "hi",
                buyer_context={"product": "banarasi silk", "quantity": "100 pieces", "price": "₹1200"},
            )
        )
        self.assertEqual(counter_reply["entities"]["price"], "₹1000")
        self.assertEqual(counter_reply["entities"]["quantity"], "100 pieces")

        # Voice edit with standalone "हजार रुपए" also overrides the previous ₹1200 price
        edited_counter = _run(
            apply_voice_edit("हजार रुपए सौ पीस", reply["entities"], reply["english_draft"], "hi")
        )
        self.assertEqual(edited_counter["entities"]["price"], "₹1000")
        self.assertEqual(edited_counter["entities"]["quantity"], "100 pieces")


class TestHeadlineRiskReadback(unittest.TestCase):
    def test_fifty_vs_fifteen_survives_readback_in_all_languages(self):
        for lang in SUPPORTED_LANGS:
            fifty = _run(generate_b2b_draft("silk saree fifty pieces 800 rupees 2 weeks", lang))
            fifteen = _run(generate_b2b_draft("silk saree fifteen pieces 800 rupees 2 weeks", lang))

            self.assertEqual(fifty["entities"]["quantity"], "50 pieces")
            self.assertEqual(fifteen["entities"]["quantity"], "15 pieces")
            self.assertIn("50", fifty["local_readback"])
            self.assertNotIn("15", fifty["local_readback"])
            self.assertIn("15", fifteen["local_readback"])
            self.assertNotIn("50", fifteen["local_readback"])

    def test_rupees_vs_dollars_survives_readback_in_all_languages(self):
        for lang in SUPPORTED_LANGS:
            inr = _run(generate_b2b_draft("silk saree 50 pieces 1500 rupees 2 weeks", lang))
            usd = _run(generate_b2b_draft("silk saree 50 pieces 1500 dollars 2 weeks", lang))
            rupees_word = LANG_PACKS[lang]["rupees"]
            dollars_word = LANG_PACKS[lang]["dollars"]

            self.assertEqual(inr["entities"]["price"], "₹1500")
            self.assertEqual(usd["entities"]["price"], "$1500")
            self.assertNotEqual(inr["local_readback"], usd["local_readback"])
            self.assertIn("1500", inr["local_readback"])
            self.assertIn("1500", usd["local_readback"])
            self.assertIn(rupees_word, inr["local_readback"])
            self.assertNotIn(dollars_word, inr["local_readback"])
            self.assertIn(dollars_word, usd["local_readback"])
            self.assertNotIn(rupees_word, usd["local_readback"])

    def test_pan_india_south_and_east_languages(self):
        cases = [
            ("ta", "பனாரசி பட்டு 20 பீஸ் 1500 ரூபாய் 2 வாரம்", "banarasi silk", "20 pieces", "₹1500", "2 weeks"),
            ("te", "పట్టు చీర 30 పీసులు 1200 రూపాయలు 2 వారాలు", "silk saree", "30 pieces", "₹1200", "2 weeks"),
            ("bn", "বেনারসি শাড়ি 25 পিস 1500 টাকা 3 সপ্তাহ", "banarasi saree", "25 pieces", "₹1500", "3 weeks"),
            ("kn", "ರೇಷ್ಮೆ ಸೀರೆ 40 ಪೀಸ್ 1000 ರೂಪಾಯಿ 2 ವಾರ", "silk saree", "40 pieces", "₹1000", "2 weeks"),
            ("ml", "പട്ട് സാരി 15 പീസ് 2000 രൂപ 3 ആഴ്ച", "silk saree", "15 pieces", "₹2000", "3 weeks"),
        ]
        for lang, spoken, exp_prod, exp_qty, exp_price, exp_time in cases:
            res = _run(generate_b2b_draft(spoken, lang))
            self.assertFalse(res["needs_clarification"], f"Failed draft in {lang}")
            self.assertEqual(res["entities"]["product"], exp_prod)
            self.assertEqual(res["entities"]["quantity"], exp_qty)
            self.assertEqual(res["entities"]["price"], exp_price)
            self.assertEqual(res["entities"]["timeline"], exp_time)
            self.assertFalse(re.search(r"[A-Za-z]", res["local_readback"]), f"Latin leaked in {lang}")

            buyer = _run(translate_buyer_message("What is your MOQ and price in rupees for 50 pieces?", lang))
            self.assertFalse(re.search(r"[A-Za-z]", buyer["translated_text"]), f"Latin in buyer {lang}")

    def test_order_total_shop_profile_gst_and_whisper_zero_key_fallback(self):
        profile = {
            "shop_name": "Kashi Looms",
            "city": "Varanasi",
            "upi_id": "kashilooms@okicici",
            "gstin": "09ABCDE1234F1Z5",
            "gst_percent": 5.0,
        }
        res = _run(
            generate_b2b_draft(
                "2 kodi zari silk saree 1500 rupees per piece 2 weeks bank details",
                "hi",
                shop_profile=profile,
            )
        )
        self.assertEqual(res["order_total"]["formatted_subtotal"], "₹60,000")
        self.assertEqual(res["order_total"]["formatted_total"], "₹63,000")
        self.assertIn("₹63,000", res["english_draft"])
        self.assertIn("Kashi Looms (Varanasi)", res["english_draft"])
        self.assertIn("kashilooms@okicici", res["english_draft"])
        self.assertIn("63000 रुपये", res["local_readback"])

        asr_res = _run(transcribe_audio_bytes(b"RIFF0000WAVEfmt ", "audio/webm", "hi"))
        self.assertFalse(asr_res["ok"])
        self.assertTrue(asr_res["needs_key_fallback"])

    def test_missing_lead_time_triggers_double_check_warning(self):
        res = _run(generate_b2b_draft("fifteen pieces five hundred rupees", "hi"))
        self.assertFalse(res["needs_clarification"])
        self.assertEqual(res["entities"]["quantity"], "15 pieces")
        self.assertEqual(res["entities"]["price"], "₹500")
        self.assertIsNone(res["entities"]["timeline"])
        self.assertIsNotNone(res["confidence_warning"])
        self.assertIn("lead time", res["confidence_warning"])

    def test_flow_formatted_outputs_extract_cleanly(self):
        cases = [
            ("hi", "We can do 50 pieces at $15 each, delivery in 2 weeks.", "50 pieces", "$15", "2 weeks"),
            ("hi", "50 pieces, 15 dollar per piece, 2 hafte mein delivery.", "50 pieces", "$15", "2 weeks"),
            ("hi", "₹3,500 per piece, 100 pieces, 10 days", "100 pieces", "₹3500", "10 days"),
            ("hi", "पचास पीस, पंद्रह डॉलर, दो हफ्ते।", "50 pieces", "$15", "2 weeks"),
            ("hi", "50 pcs @ 15 USD", "50 pieces", "$15", None),
            ("hi", "Hum 50 pieces banarasi saree de sakte hain, ₹1,500 per piece, 2 hafte mein delivery.", "50 pieces", "₹1500", "2 weeks"),
            ("mr", "आम्ही ५० नग ₹३,५०० प्रति नग दराने २ आठवड्यांत देऊ शकतो.", "50 pieces", "₹3500", "2 weeks"),
            ("gu", "૫૦ પીસ, ૧૫ ડૉલર પ્રતિ પીસ, ૨ અઠવાડિયામાં ડિલિવરી.", "50 pieces", "$15", "2 weeks"),
        ]
        for lang, spoken, exp_qty, exp_price, exp_time in cases:
            res = _run(generate_b2b_draft(spoken, lang))
            self.assertFalse(res["needs_clarification"], f"Clarification on: {spoken}")
            self.assertEqual(res["entities"]["quantity"], exp_qty, f"Qty mismatch on: {spoken}")
            self.assertEqual(res["entities"]["price"], exp_price, f"Price mismatch on: {spoken}")
            self.assertEqual(res["entities"]["timeline"], exp_time, f"Time mismatch on: {spoken}")
            self.assertFalse(re.search(r"[A-Za-z]", res["local_readback"]), f"Latin in readback: {spoken}")

    def test_quote_wording_follows_statement_counter_accept_and_moq(self):
        from app.verify import verify_terms

        # 1. Supply statements across hi/mr/hr/gu: never say MOQ; use "We can supply X pieces at Y per piece, delivery in Z."
        statements = {
            "hi": "पचास पीस प्रति पीस पंद्रह डॉलर दो हफ्ते",
            "mr": "पन्नास नग प्रत्येकी पंधरा डॉलर दोन आठवडे",
            "hr": "पचास पीस हर पीस पंद्रह डॉलर दो हफ्ते",
            "gu": "૫૦ પીસ દરેક ૧૫ ડૉલર ૨ અઠવાડિયા",
        }
        for lang, spoken in statements.items():
            res = _run(generate_b2b_draft(spoken, lang))
            self.assertIn(
                "We can supply 50 pieces at $15 per piece, delivery in 2 weeks.",
                res["english_draft"],
                f"Missing supply wording in {lang}",
            )
            self.assertNotIn("MOQ", res["english_draft"])
            self.assertNotIn("Minimum Order Quantity", res["english_draft"])
            self.assertIn("Quantity: 50 pieces", res["english_draft"])
            self.assertIn("50 pieces", res["highlights"])
            self.assertIn("$15", res["highlights"])
            self.assertIn("2 weeks", res["highlights"])
            self.assertNotIn(LANG_PACKS[lang]["moq_qty"].split("{}")[0], res["local_readback"])
            ver = verify_terms(spoken, res["english_draft"], res["local_readback"], lang)
            self.assertTrue(ver["verified"], f"Verification failed in {lang}: {ver}")

        # 2. Counter-offers across hi/mr/hr/gu: counter greeting, no MOQ label unless requested
        counters = {
            "hi": "50 पीस कम से कम 3800 रुपये लगेगा दो हफ्ते",
            "mr": "50 नग कमीत कमी 3800 रुपये लागतील दोन आठवडे",
            "hr": "50 पीस कम तै कम 3800 रुपये लागेंगे दो हफ्ते",
            "gu": "50 પીસ 3800 રૂપિયા છેલ્લો ભાવ 2 અઠવાડિયા",
        }
        for lang, spoken in counters.items():
            res = _run(generate_b2b_draft(spoken, lang))
            self.assertEqual(res["entities"]["stance"], "counter", f"Counter stance missed in {lang}")
            self.assertIn("best quote we can offer", res["english_draft"])
            self.assertNotIn("Minimum Order Quantity (MOQ)", res["english_draft"])
            self.assertIn("Quantity: 50 pieces", res["english_draft"])

        # 3. Acceptances across hi/mr/hr/gu
        accepts = {
            "hi": "50 पीस 1500 रुपये 2 हफ्ते मंजूर है",
            "mr": "50 नग 1500 रुपये 2 आठवडे मंजूर आहे",
            "hr": "50 पीस 1500 रुपये 2 हफ्ते मंज़ूर सै",
            "gu": "50 પીસ 1500 રૂપિયા 2 અઠવાડિયા મંજૂર છે",
        }
        for lang, spoken in accepts.items():
            res = _run(generate_b2b_draft(spoken, lang))
            self.assertEqual(res["entities"]["stance"], "accept", f"Accept stance missed in {lang}")
            self.assertIn("pleased to accept these terms", res["english_draft"])
            self.assertNotIn("Minimum Order Quantity (MOQ)", res["english_draft"])

        # 4. Explicit MOQ / minimum order across hi/mr/hr/gu -> DOES label MOQ
        moqs = {
            "hi": "न्यूनतम ऑर्डर 50 पीस 1500 रुपये 2 हफ्ते",
            "mr": "किमान ऑर्डर 50 नग 1500 रुपये 2 आठवडे",
            "hr": "कम तै कम ऑर्डर 50 पीस 1500 रुपये 2 हफ्ते",
            "gu": "ઓછામાં ઓછો ઓર્ડર 50 પીસ 1500 રૂપિયા 2 અઠવાડિયા",
        }
        for lang, spoken in moqs.items():
            res = _run(generate_b2b_draft(spoken, lang))
            self.assertTrue(res["entities"]["is_moq"], f"MOQ flag missed in {lang}")
            self.assertIn("Minimum Order Quantity (MOQ): 50 pieces", res["english_draft"])
            ver = verify_terms(spoken, res["english_draft"], res["local_readback"], lang)
            self.assertTrue(ver["verified"], f"MOQ verification failed in {lang}: {ver}")

    def test_total_price_lot_quote_does_not_multiply_as_unit_price(self):
        from app.verify import verify_terms

        spoken = "तीन साड़ियां का टोटल प्राइस ₹40000"
        res = _run(generate_b2b_draft(spoken, "hi"))
        self.assertFalse(res["needs_clarification"])
        self.assertEqual(res["entities"]["product"], "saree")
        self.assertEqual(res["entities"]["quantity"], "3 sarees")
        self.assertEqual(res["entities"]["price_scope"], "total")
        self.assertEqual(res["order_total"]["formatted_total"], "₹40,000")
        self.assertIn("for a total price of ₹40,000", res["english_draft"])
        self.assertIn("Total Order Price: ₹40,000", res["english_draft"])
        self.assertNotIn("per piece", res["english_draft"])
        self.assertNotIn("1,20,000", res["english_draft"])
        self.assertIn("कुल ऑर्डर कीमत 40000 रुपये", res["local_readback"])
        self.assertNotIn("प्रति पीस", res["local_readback"])
        ver = verify_terms(spoken, res["english_draft"], res["local_readback"], "hi")
        self.assertTrue(ver["verified"], f"Verification failed: {ver}")


if __name__ == "__main__":
    unittest.main()
