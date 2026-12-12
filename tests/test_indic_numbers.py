"""Marathi & Gujarati spoken-number coverage (the cause of "mr / gu mic reads prices wrong").

Indian number words 21-99 are all irregular, so a single missing word is silently skipped by the
parser and turns "પચ્ચીસ હજાર" (25,000) into the wrong price. These tests make that impossible to
regress: every number 1-99 must round-trip through the real pipeline in each language.
"""

import asyncio
import os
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

from app.engine import _normalize_spoken_numbers, generate_b2b_draft  # noqa: E402
from app.languages import _GUJARATI_NUMBER_WORDS, _MARATHI_NUMBER_WORDS  # noqa: E402


def _run(coro):
    return asyncio.run(coro)


def draft(text, lang):
    [os.environ.pop(_k, None) for _k in ("OPENAI_API_KEY", "LLM_API_KEY", "ASR_API_KEY")]
    return _run(generate_b2b_draft(text, lang))


class TestNumberWordCoverage(unittest.TestCase):
    def test_every_number_1_to_99_has_a_word(self):
        for name, table in (("marathi", _MARATHI_NUMBER_WORDS), ("gujarati", _GUJARATI_NUMBER_WORDS)):
            self.assertEqual(sorted(table), list(range(1, 100)), f"{name} is missing numbers")

    def test_every_word_converts_to_its_number_through_the_pipeline(self):
        for name, table in (("marathi", _MARATHI_NUMBER_WORDS), ("gujarati", _GUJARATI_NUMBER_WORDS)):
            for n, spellings in table.items():
                for word in spellings:
                    out = _normalize_spoken_numbers(f"{word} pieces").split()
                    self.assertEqual(out[0], str(n), f"{name}: {word!r} should be {n}, got {out}")

    def test_independent_spot_checks(self):
        # Typed separately from the tables so a typo in a table cannot hide itself.
        expected = {
            "mr": {"बावीस": 22, "तेवीस": 23, "पंचवीस": 25, "सत्तावीस": 27, "पस्तीस": 35, "चव्वेचाळीस": 44,
                   "पंचावन्न": 55, "पासष्ट": 65, "पंचाहत्तर": 75, "ऐंशी": 80, "पंच्याण्णव": 95, "नव्व्याण्णव": 99},
            "gu": {"બાવીસ": 22, "ત્રેવીસ": 23, "પચ્ચીસ": 25, "સત્તાવીસ": 27, "પાંત્રીસ": 35, "સાડત્રીસ": 37,
                   "પંચાવન": 55, "પાંસઠ": 65, "પંચોતેર": 75, "એંસી": 80, "પંચાણું": 95, "નવ્વાણું": 99},
        }
        for lang, words in expected.items():
            for word, n in words.items():
                self.assertEqual(_normalize_spoken_numbers(f"{word} साड़ी").split()[0], str(n), (lang, word))


class TestMarathiSentences(unittest.TestCase):
    def check(self, text, qty, price, scope="unit", lead=None, moq=False):
        res = draft(text, "mr")
        e = res["entities"]
        self.assertFalse(res["needs_clarification"], text)
        self.assertEqual(e["quantity"], qty, text)
        self.assertEqual(e["price"], price, text)
        self.assertEqual(e["price_scope"], scope, text)
        self.assertEqual(e["timeline"], lead, text)
        self.assertEqual(bool(e["is_moq"]), moq, text)

    def test_digits_as_chrome_returns_them(self):
        self.check("५० साड्या १५ डॉलर प्रति नग दोन आठवड्यात", "50 sarees", "$15", lead="2 weeks")

    def test_every_number_spelled_out(self):
        self.check("बावीस साड्या पंचवीस हजार रुपये एकूण", "22 sarees", "₹25000", scope="total")
        self.check("पन्नास साड्या पंधरा डॉलर प्रत्येकी दोन आठवड्यात", "50 sarees", "$15", lead="2 weeks")
        self.check("वीस साड्या दीड हजार रुपये नग दहा दिवसात", "20 sarees", "₹1500", lead="10 days")

    def test_fractions(self):
        self.check("अठ्ठावीस साड्या पावणे दोन लाख रुपये एकूण", "28 sarees", "₹175000", scope="total")
        self.check("पाच साड्या सव्वा लाख रुपये एकूण", "5 sarees", "₹125000", scope="total")
        self.check("दहा साड्या साडे तीन हजार रुपये प्रति नग", "10 sarees", "₹3500")

    def test_minimum_order_wording(self):
        self.check("कमीत कमी ५० साड्या १२ डॉलर", "50 sarees", "$12", moq=True)
        self.check("किमान पन्नास साड्या १२ डॉलर", "50 sarees", "$12", moq=True)


class TestGujaratiSentences(unittest.TestCase):
    def check(self, text, qty, price, scope="unit", lead=None, moq=False):
        res = draft(text, "gu")
        e = res["entities"]
        self.assertFalse(res["needs_clarification"], text)
        self.assertEqual(e["quantity"], qty, text)
        self.assertEqual(e["price"], price, text)
        self.assertEqual(e["price_scope"], scope, text)
        self.assertEqual(e["timeline"], lead, text)
        self.assertEqual(bool(e["is_moq"]), moq, text)

    def test_digits_as_chrome_returns_them(self):
        self.check("૫૦ સાડી ૧૫ ડૉલર પ્રતિ પીસ બે અઠવાડિયામાં", "50 sarees", "$15", lead="2 weeks")

    def test_the_reported_bug_pachchis_hazaar_and_dodh_hazaar(self):
        # Previously: ₹1000 (the number word was silently skipped).
        self.check("સો સાડી પચ્ચીસ હજાર રૂપિયા કુલ", "100 sarees", "₹25000", scope="total")
        self.check("વીસ સાડી દોઢ હજાર રૂપિયા એક પીસના દસ દિવસમાં", "20 sarees", "₹1500", lead="10 days")

    def test_every_number_spelled_out(self):
        self.check("પચાસ સાડી પંદર ડૉલર દરેક બે અઠવાડિયા", "50 sarees", "$15", lead="2 weeks")
        self.check("સાડત્રીસ સાડી પાંત્રીસ હજાર રૂપિયા કુલ", "37 sarees", "₹35000", scope="total")

    def test_fractions(self):
        self.check("બાર સાડી સવા લાખ રૂપિયા કુલ", "12 sarees", "₹125000", scope="total")
        self.check("દસ સાડી અઢી હજાર રૂપિયા પ્રતિ પીસ", "10 sarees", "₹2500")
        self.check("પાંચ સાડી પોણા બે લાખ રૂપિયા કુલ", "5 sarees", "₹175000", scope="total")

    def test_minimum_order_wording(self):
        self.check("ઓછામાં ઓછી ૫૦ સાડી ૧૨ ડૉલર", "50 sarees", "$12", moq=True)
        self.check("ઓછામાં ઓછા પચાસ સાડી ૧૨ ડૉલર", "50 sarees", "$12", moq=True)


class TestFusedHundreds(unittest.TestCase):
    def test_marathi_and_gujarati_hundreds_plus_units_are_one_number(self):
        cases = {
            "एकशे पन्नास रुपये": "150",
            "दोनशे पंचवीस साड्या": "225",
            "दीडशे रुपये": "150",
            "पाचशे रुपये": "500",
            "એકસો પચાસ રૂપિયા": "150",
            "બસો પચ્ચીસ સાડી": "225",
            "દોઢસો રૂપિયા": "150",
        }
        for text, first in cases.items():
            self.assertEqual(_normalize_spoken_numbers(text).split()[0], first, text)

    def test_thousands_after_hundreds(self):
        self.assertEqual(_normalize_spoken_numbers("पाचशे पन्नास हजार").split()[0], "550000")

    def test_plain_digits_are_never_merged(self):
        self.assertEqual(_normalize_spoken_numbers("100 50 pieces"), "100 50 pieces")


class TestHindiFractionsAndHundreds(unittest.TestCase):
    def test_spelled_out_hundreds_are_one_number(self):
        for text, qty in (
            ("एक सौ पचास साड़ी बीस डॉलर प्रति पीस", "150 sarees"),
            ("दो सौ पच्चीस पीस बीस डॉलर प्रति पीस", "225 pieces"),
        ):
            self.assertEqual(draft(text, "hi")["entities"]["quantity"], qty, text)

    def test_savaa_dedh_dhaai_saadhe_paune(self):
        cases = {
            "पाँच साड़ी सवा लाख रुपये सब मिलाकर": "₹125000",
            "पाँच साड़ी डेढ़ लाख रुपये सब मिलाकर": "₹150000",
            "पाँच साड़ी ढाई लाख रुपये सब मिलाकर": "₹250000",
            "पाँच साड़ी साढ़े तीन हज़ार रुपये प्रति पीस": "₹3500",
            "पाँच साड़ी पौने दो लाख रुपये सब मिलाकर": "₹175000",
        }
        for text, price in cases.items():
            self.assertEqual(draft(text, "hi")["entities"]["price"], price, text)

    def test_digits_next_to_a_hundred_word_are_not_merged_by_mistake(self):
        e = draft("50 pieces 100 rupees each", "hi")["entities"]
        self.assertEqual((e["quantity"], e["price"]), ("50 pieces", "₹100"))


if __name__ == "__main__":
    unittest.main()
