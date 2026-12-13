"""Spoken-number lock + everyday Hinglish numbers.

1. "ek saree ka 2500" / "2500 ek ka" / "ek saree 2500 ki" are a per-piece price, and the "1 saree" is not the quantity when
   another quantity is said ("pachees saree"). Alone ("ek piece ka 150") the 1 may still be the quantity.
2. Roman Hinglish fractions read like their Devanagari twins: dhai sau = 250, sava sau = 125, dedh hazaar = 1500, saadhe teen
   hazaar = 3500, paune do sau = 175. "ke saath" is "with", not sixty. "ek mahina" is a lead time.
3. The lock: every number the artisan said must be used in the terms (quantity, price, lead time, date, stated total, a spec)
   or the quote is held (verified = false, the server refuses to send) with one question: "You also said 25. What is it?"
"""
import asyncio
import tempfile
import unittest
from pathlib import Path

from app import engine, sanity


def draft(text, lang="hi"):
    return asyncio.run(engine.generate_b2b_draft(text, lang))


def entities(text):
    return engine._extract_entities(engine._preprocess_transcript(text)[0])


class TestEverydayHinglishNumbers(unittest.TestCase):
    def test_ek_saree_ka_is_the_price_of_one_piece_not_the_quantity(self):
        for text in ("do hazaar paanch sau rupaye ek saree ka, pachees saree, teen hafte",
                     "ek saree ka 2500, 25 saree, 3 hafte",
                     "pachees saree, ek ka do hazaar paanch sau, teen hafte"):
            e = draft(text)["entities"]
            self.assertEqual((e["quantity"], e["price"], e["formatted_total"]), ("25 sarees", "₹2500", "₹62,500"), text)
            self.assertEqual(e["price_basis_cue"], "unit", text)

    def test_one_unit_then_price_then_ki(self):
        e = draft("बीस साड़ी, एक साड़ी बारह सौ की, दस दिन में")["entities"]
        self.assertEqual((e["quantity"], e["price"], e["price_basis_cue"]), ("20 sarees", "₹1200", "unit"))

    def test_alone_the_one_may_still_be_the_quantity(self):
        e = entities("ek piece ka 150")
        self.assertEqual((e["quantity"], e["price"]), ("1 piece", "₹150"))

    def test_roman_fractions_read_like_the_devanagari_ones(self):
        cases = {"dhai sau dupatte": "250", "sava sau dupatta": "125", "dedh hazaar": "1500", "saadhe teen hazaar": "3500",
                 "paune do sau": "175"}
        for text, number in cases.items():
            self.assertIn(number, engine._preprocess_transcript(text)[0], text)
        e = entities("dhai sau dupatte, sava sau rupaye wala, ek mahina")
        self.assertEqual((e["quantity"], e["price"], e["timeline"]), ("250 pieces", "₹125", "1 month"))

    def test_ke_saath_is_with_not_sixty(self):
        self.assertEqual(entities("5% GST ke saath 20 saree 900 each")["unused_numbers"], [])
        self.assertEqual(entities("saath saree 900 each")["quantity"], "60 sarees")


class TestTheSpokenNumberLock(unittest.TestCase):
    def test_every_used_number_and_measurements_leave_nothing(self):
        for text in ("25 saree 2500 per piece, 15 jan tak", "50 saree 800 each, 3 hafte, 6 meter", "120 gsm cotton 50 piece 200 each",
                     "mujhe ek order chahiye 20 saree 900 rupaye"):
            self.assertEqual(entities(text)["unused_numbers"], [], text)

    def test_a_number_the_quote_does_not_use_holds_it_with_one_question(self):
        e = entities("ek saree 2500, teen hafte")
        self.assertEqual(e["unused_numbers"], ["2500"])
        e["sanity_check"] = sanity.evaluate(e)
        self.assertEqual(e["sanity_check"]["kind"], "unused_number")
        choice = sanity.build_choice(e, "hi")
        self.assertEqual([o["value"] for o in choice["options"]], ["as_price", "ignore"])
        self.assertIn("2500", choice["question_en"])
        fixed = sanity.apply_answer(e, "as_price")
        self.assertEqual((fixed["price"], fixed["unused_numbers"]), ("₹2500", []))
        self.assertIn("unused_number", fixed["sanity_confirmed"])

    def test_the_likelier_role_is_the_quantity_when_the_quote_has_a_price(self):
        e = {"quantity": "1 saree", "price": "₹2500", "unused_numbers": ["25"], "sanity_confirmed": []}
        e["sanity_check"] = sanity.evaluate(e)
        self.assertEqual(e["sanity_check"]["role"], "quantity")
        self.assertEqual(sanity.apply_answer(e, "as_quantity")["quantity"], "25 sarees")

    def test_ignore_keeps_the_terms(self):
        e = {"quantity": "20 sarees", "price": "₹900", "unused_numbers": ["7"], "sanity_confirmed": []}
        e["sanity_check"] = sanity.evaluate(e)
        kept = sanity.apply_answer(e, "ignore")
        self.assertEqual((kept["quantity"], kept["price"], kept["unused_numbers"]), ("20 sarees", "₹900", []))


class TestTheLockOnTheRoutes(unittest.TestCase):
    """The hold is enforced by the server, not only the screen: /api/confirm says 409 until the question is answered."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        from fastapi.testclient import TestClient
        from app import main
        cls.main = main
        cls.saved_db = main.DB_PATH
        main.DB_PATH = Path(cls.tmp.name) / "lock.db"
        cls.client_cm = TestClient(main.app)
        cls.client = cls.client_cm.__enter__()
        cls.h = {"X-Device-Id": "lock-test-device-0001"}

    @classmethod
    def tearDownClass(cls):
        cls.client_cm.__exit__(None, None, None)
        cls.main.DB_PATH = cls.saved_db
        cls.tmp.cleanup()

    def test_send_is_refused_until_the_leftover_number_is_answered(self):
        data = self.client.post("/api/draft", headers=self.h, json={"transcript": "ek saree 2500, teen hafte", "lang": "hi"}).json()
        self.assertFalse(data["verification"]["verified"])
        self.assertEqual(data["confirm_choices"][0]["sanity_kind"], "unused_number")
        self.assertEqual(self.client.post("/api/confirm", headers=self.h, json={"draft_id": data["draft_id"]}).status_code, 409)
        fixed = self.client.post("/api/resolve-choice", headers=self.h, json={
            "draft_id": data["draft_id"], "entities": data["entities"], "chosen_term": "sanity", "chosen_option": "as_price",
            "lang": "hi"}).json()
        self.assertEqual(fixed["entities"]["price"], "₹2500")
        self.assertTrue(fixed["verification"]["verified"])
        self.assertEqual(self.client.post("/api/confirm", headers=self.h, json={"draft_id": fixed["draft_id"]}).status_code, 200)


class TestRateUnitInAReply(unittest.TestCase):
    """In a reply that carries the buyer's quantity, "ek piece ka 2250" is the rate's unit, not 1 piece."""

    CTX = {"quantity": "40 pieces", "product": "stoles", "price": "₹90000", "currency_symbol": "₹", "timeline": "3 weeks"}

    def test_reply_keeps_the_buyers_quantity_and_verifies(self):
        from fastapi.testclient import TestClient
        from app.main import app
        with TestClient(app) as client:
            r = client.post("/api/draft", headers={"X-Device-Id": "rate-unit-reply-device"},
                            json={"transcript": "2250 rupaye ek piece ka, 3 hafte", "lang": "hi", "buyer_context": self.CTX}).json()
        self.assertEqual(r["entities"]["quantity"], "40 pieces")
        self.assertEqual(r["entities"]["formatted_total"], "₹90,000")
        self.assertTrue(r["verification"]["verified"])

    def test_alone_the_one_is_still_the_quantity(self):
        from app.verify import extract_terms
        terms = extract_terms("ek piece ka 150", "hi")
        self.assertEqual(terms["quantity"]["value"], 1)


class TestGarmentWords(unittest.TestCase):
    """Stoles, dupattas, shawls and kurtas are read as counts (in pieces) by the quote, the checker and the buyer reader."""

    QUOTES = {
        "chaalees stole, 2250 rupaye ek stole ka, 3 hafte": ("40 pieces", "stole", "₹90,000"),
        "pachaas dupatte, teen sau rupaye ek dupatte ka, do hafte": ("50 pieces", "dupatta", "₹15,000"),
        "ek shawl ka 1800, 25 shawl, 3 hafte": ("25 pieces", "shawl", "₹45,000"),
        "tees kurte, aath sau rupaye ek kurta ka, ek mahina": ("30 pieces", "kurta", "₹24,000"),
        "dupatta 2 meter ka hai, 40 dupatte, 300 rupaye each, 2 hafte": ("40 pieces", "dupatta", "₹12,000"),
    }
    BUYER = {
        "Need 100 dupattas at 250 each": "100 pieces",
        "Can you make 60 kurtas, 700 per piece?": "60 pieces",
        "Please quote for 200 kurtis": "200 pieces",
        "We need 40 stoles, budget 90000 total, delivery in 3 weeks": "40 pieces",
    }

    def test_artisan_quotes_read_the_count_and_verify(self):
        from fastapi.testclient import TestClient
        from app.main import app
        with TestClient(app) as client:
            results = {t: client.post("/api/draft", headers={"X-Device-Id": "garment-words-device"},
                                      json={"transcript": t, "lang": "hi"}).json() for t in self.QUOTES}
        for text, (qty, product, total) in self.QUOTES.items():
            with self.subTest(text=text):
                r = results[text]
                e = r["entities"]
                self.assertEqual((e["quantity"], e["product"], e["formatted_total"]), (qty, product, total))
                self.assertTrue(r["verification"]["verified"])

    def test_a_size_alone_is_still_the_quantity(self):
        import asyncio
        from app.engine import generate_b2b_draft
        r = asyncio.run(generate_b2b_draft("50 meter fabric, 200 rupaye per meter, 2 hafte", lang="hi"))
        self.assertEqual(r["entities"]["quantity"], "50 meters")

    def test_buyer_orders_read_the_count(self):
        import asyncio
        from app.engine import translate_buyer_message
        for msg, qty in self.BUYER.items():
            with self.subTest(msg=msg):
                r = translate_buyer_message(msg, "hi")
                r = asyncio.run(r) if asyncio.iscoroutine(r) else r
                self.assertEqual(r["buyer_entities"]["quantity"], qty)


if __name__ == "__main__":
    unittest.main()
