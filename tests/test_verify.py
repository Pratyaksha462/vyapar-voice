import asyncio
import re
import sys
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

from app.engine import generate_b2b_draft  # noqa: E402
from app.verify import extract_terms, verify_terms  # noqa: E402


def _run(coro):
    return asyncio.run(coro)


class TestExtractTerms(unittest.TestCase):
    def test_spoken_hindi_numbers_currency_and_lead_time(self):
        terms = extract_terms("pachas piece pandrah dollar do hafte", "hi")
        self.assertEqual(terms["quantity"], {"value": 50, "unit": "piece"})
        self.assertEqual(terms["price"], {"value": 15, "currency": "USD"})
        self.assertEqual(terms["currency"], "USD")
        self.assertEqual(terms["lead_time_days"], 14)

    def test_indian_digits_scales_and_trade_units(self):
        dev = extract_terms("रेशम साड़ी ५० पीस १५ डॉलर २ हफ्ते", "hi")
        self.assertEqual(dev["quantity"], {"value": 50, "unit": "piece"})
        self.assertEqual(dev["price"], {"value": 15, "currency": "USD"})
        self.assertEqual(dev["lead_time_days"], 14)

        guj = extract_terms("બનારસી સાડી ૫૦ પીસ ૧૫ ડૉલર ૨ અઠવાડિયા", "gu")
        self.assertEqual(guj["quantity"], {"value": 50, "unit": "piece"})
        self.assertEqual(guj["price"], {"value": 15, "currency": "USD"})
        self.assertEqual(guj["lead_time_days"], 14)

        lakh_only = extract_terms("ek lakh", "hi")
        self.assertIn(100000, lakh_only["numbers"])

        lakh_rupees = extract_terms("ek lakh rupees 2 kodi 3 hazaar", "hi")
        self.assertEqual(lakh_rupees["price"], {"value": 100000, "currency": "INR"})
        self.assertEqual(lakh_rupees["quantity"], {"value": 40, "unit": "piece"})

        eur_darjan = extract_terms("2 darjan silk scarf 25 euros 10 days", "hi")
        self.assertEqual(eur_darjan["quantity"], {"value": 24, "unit": "piece"})
        self.assertEqual(eur_darjan["price"], {"value": 25, "currency": "EUR"})
        self.assertEqual(eur_darjan["lead_time_days"], 10)


class TestVerifyTerms(unittest.TestCase):
    def test_pachas_piece_pandrah_dollar_do_hafte_verified(self):
        spoken = "pachas piece pandrah dollar do hafte"
        res = _run(generate_b2b_draft(spoken, "hi"))
        ver = verify_terms(spoken, res["english_draft"], res["local_readback"], "hi")
        self.assertTrue(ver["verified"])
        self.assertEqual(ver["mismatches"], [])
        self.assertEqual(ver["matched_count"], 4)
        self.assertEqual(ver["total_checks"], 4)
        self.assertIn("4 of 4 terms match", ver["summary"])

    def test_corrupted_quantity_in_draft_fails_verification(self):
        spoken = "pachas piece pandrah dollar do hafte"
        res = _run(generate_b2b_draft(spoken, "hi"))
        corrupted_draft = res["english_draft"].replace("50 pieces", "15 pieces")
        ver = verify_terms(spoken, corrupted_draft, res["local_readback"], "hi")
        self.assertFalse(ver["verified"])
        self.assertEqual(len(ver["mismatches"]), 1)
        self.assertEqual(ver["mismatches"][0]["key"], "quantity")
        self.assertIsNotNone(ver["spoken_warning"])
        self.assertFalse(re.search(r"[A-Za-z]", ver["spoken_warning"]))

    def test_rupee_vs_dollar_flip_fails_verification(self):
        spoken = "pachas piece pandrah dollar do hafte"
        res = _run(generate_b2b_draft(spoken, "hi"))
        flipped_draft = res["english_draft"].replace("$", "₹")
        ver = verify_terms(spoken, flipped_draft, res["local_readback"], "hi")
        self.assertFalse(ver["verified"])
        self.assertTrue(any(m["key"] == "currency" for m in ver["mismatches"]))

    def test_four_primary_languages_pass_and_warn_without_latin(self):
        inputs = {
            "hi": "रेशम साड़ी पचास पीस पंद्रह डॉलर दो हफ्ते",
            "mr": "बनारसी साडी पन्नास नग पंधरा डॉलर दोन आठवडे",
            "hr": "सिल्क साड़ी पचास पीस पंद्रह डॉलर दो हफ्ते",
            "gu": "બનારસી સાડી પચાસ પીસ પંદર ડૉલર બે અઠવાડિયા",
        }
        for lang, spoken in inputs.items():
            res = _run(generate_b2b_draft(spoken, lang))
            ver = verify_terms(spoken, res["english_draft"], res["local_readback"], lang)
            self.assertTrue(ver["verified"], f"Verification failed for {lang}: {ver}")

            corrupted = res["english_draft"].replace("$15", "$99")
            bad = verify_terms(spoken, corrupted, res["local_readback"], lang)
            self.assertFalse(bad["verified"], f"Corrupted price should fail for {lang}")
            self.assertIsNotNone(bad["spoken_warning"])
            self.assertFalse(
                re.search(r"[A-Za-z]", bad["spoken_warning"]),
                f"Latin letters leaked in {lang} mismatch warning: {bad['spoken_warning']}",
            )

    def test_unmentioned_lead_time_is_not_a_mismatch(self):
        spoken = "pachas piece pandrah dollar"
        res = _run(generate_b2b_draft(spoken, "hi"))
        ver = verify_terms(spoken, res["english_draft"], res["local_readback"], "hi")
        self.assertTrue(ver["verified"])
        self.assertEqual(ver["total_checks"], 3)
        self.assertEqual(ver["summary"], "3 of 3 terms match")
        self.assertIsNotNone(res["confidence_warning"])
        self.assertIn("lead time", res["confidence_warning"])

    def test_flow_formatted_outputs_pass_three_way_verification(self):
        cases = [
            ("hi", "We can do 50 pieces at $15 each, delivery in 2 weeks.", 50, 15, "USD", 14),
            ("hi", "50 pieces, 15 dollar per piece, 2 hafte mein delivery.", 50, 15, "USD", 14),
            ("hi", "₹3,500 per piece, 100 pieces, 10 days", 100, 3500, "INR", 10),
            ("hi", "पचास पीस, पंद्रह डॉलर, दो हफ्ते।", 50, 15, "USD", 14),
            ("hi", "50 pcs @ 15 USD", 50, 15, "USD", None),
            ("hi", "Pachas piece, 1,500 rupaye, do hafte.", 50, 1500, "INR", 14),
            ("mr", "आम्ही ५० नग ₹३,५०० प्रति नग दराने २ आठवड्यांत देऊ शकतो.", 50, 3500, "INR", 14),
            ("gu", "૫૦ પીસ, ૧૫ ડૉલર પ્રતિ પીસ, ૨ અઠવાડિયામાં ડિલિવરી.", 50, 15, "USD", 14),
            ("gu", "100 પીસ ₹3,500 પ્રતિ પીસ, 10 દિવસ.", 100, 3500, "INR", 10),
        ]
        for lang, spoken, exp_qty, exp_price, exp_cur, exp_days in cases:
            res = _run(generate_b2b_draft(spoken, lang))
            ver = verify_terms(spoken, res["english_draft"], res["local_readback"], lang)
            terms = extract_terms(res["english_draft"], "hi")
            self.assertEqual(terms["quantity"]["value"], exp_qty, f"Qty fail: {spoken}")
            self.assertEqual(terms["price"]["value"], exp_price, f"Price fail: {spoken}")
            self.assertEqual(terms["currency"], exp_cur, f"Cur fail: {spoken}")
            self.assertEqual(terms["lead_time_days"], exp_days, f"Days fail: {spoken}")
            self.assertTrue(ver["verified"], f"Verify fail for '{spoken}': {ver}")


class TestQuoteWithoutQuantity(unittest.TestCase):
    """A quote with only a price and a lead time states the lead time twice; that must not invent a quantity."""

    def test_no_phantom_quantity_from_a_repeated_lead_time(self):
        import asyncio, os
        [os.environ.pop(_k, None) for _k in ("OPENAI_API_KEY", "LLM_API_KEY", "ASR_API_KEY")]
        from app.engine import generate_b2b_draft

        for lang, text in (("hi", "1500 rupees each, 2 weeks"), ("mr", "१५०० रुपये प्रति नग, २ आठवडे"), ("gu", "1500 રૂપિયા દરેક, 2 અઠવાડિયા")):
            res = asyncio.run(generate_b2b_draft(text, lang))
            terms = extract_terms(res["english_draft"], lang)
            self.assertIsNone(terms["quantity"], (lang, res["english_draft"]))
            v = verify_terms(text, res["english_draft"], res["local_readback"], lang)
            self.assertTrue(v["verified"], (lang, v["summary"]))

    def test_a_real_quantity_next_to_a_repeated_lead_time_is_still_found(self):
        t = extract_terms("We can supply 12 sarees, delivery in 2 weeks. Estimated Production Time: 2 weeks", "hi")
        self.assertEqual(t["quantity"]["value"], 12)
        self.assertEqual(t["lead_time_days"], 14)


if __name__ == "__main__":
    unittest.main()
