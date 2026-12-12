"""Floor price guard (J2): "never below 650" / "650 se kam nahi".

Covers the command parser (hi / hinglish / mr / gu / en, and what must NOT be read as a floor), the
engine check (unit price, lot totals, currency, specificity, basis-first), the spoken warning in every
language, the forced choice + explicit confirmation, the server-side guards, and storage per device and
product (voice, Shop Profile and /api/floors).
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

from app.confusables import apply_chosen_term, find_confirm_choices  # noqa: E402
from app.engine import (  # noqa: E402
    SUPPORTED_LANGS,
    build_floor_choice,
    floor_saved_text,
    generate_b2b_draft,
    split_floor_command,
    verification_ignore_snippets,
)
from app.floor import (  # noqa: E402
    FLOOR_PACKS,
    evaluate_floor,
    floor_for,
    money_text,
    parse_floor_command,
    strip_floor_command,
)
from app.verify import verify_terms  # noqa: E402

try:
    from fastapi.testclient import TestClient
    import app.main as main_mod

    HAS_FASTAPI = True
except ImportError:
    HAS_FASTAPI = False

_LATIN = re.compile(r"[A-Za-z]")


def _run(coro):
    return asyncio.run(coro)


def draft(text, lang="hi", **kw):
    [os.environ.pop(_k, None) for _k in ("OPENAI_API_KEY", "LLM_API_KEY", "ASR_API_KEY")]
    return _run(generate_b2b_draft(text, lang, **kw))


def floors(*rows):
    return [{"product": p, "currency": c, "amount": a, "source": "voice"} for p, c, a in rows]


class TestCommandParser(unittest.TestCase):
    FLOOR_PHRASES = (
        # English
        "never below 650", "never go below 650 rupees", "don't sell below ₹650", "no less than 650",
        "not under 650", "floor price 650", "my floor is 650", "650 is my floor", "minimum price 650",
        "minimum rate is 650 rupees", "lowest price: 650", "at least ₹650", "at least 650 rupees",
        # Hindi / Hinglish
        "650 se kam nahi", "650 rupees se kam nahi", "₹650 se kam nahi", "650 se kam mein nahi bechna",
        "650 se kam bechna nahi", "650 se neeche nahi", "650 se kam mat dena", "650 से कम नहीं",
        "650 से कम में नहीं बेचना", "650 से नीचे नहीं", "650 रुपये से कम नहीं", "650 तै कम ना",
        "न्यूनतम भाव 650", "सबसे कम भाव 650", "minimum bhav 650",
        # Marathi
        "650 पेक्षा कमी नाही", "650 पेक्षा कमी नको", "650 च्या खाली नाही", "किमान किंमत 650", "650 peksha kami nahi",
        # Gujarati
        "650 થી ઓછું નહીં", "650 કરતાં ઓછું નહીં", "650 થી નીચે નહીં", "ઓછામાં ઓછો ભાવ 650", "650 thi ochhu nahi",
    )
    NOT_FLOOR = (
        "minimum order 50 pieces", "कम से कम 50 पीस", "not less than 50 pieces", "at least 50 pieces",
        "never below 50 pieces", "minimum order quantity 100", "50 sarees 1200 rupees each", "price 650",
        "650 rupees each 2 weeks", "50 se kam pieces nahi", "kam se kam 50 piece", "किमान 50 नग",
        "12 sarees 1 Jan tak chahiye", "reduce price to 650", "Banarasi saree 100 pieces minimum order",
    )

    def test_floor_phrases_in_every_supported_style(self):
        for text in self.FLOOR_PHRASES:
            with self.subTest(text=text):
                got = parse_floor_command(text)
                self.assertIsNotNone(got, text)
                self.assertEqual(got["amount"], 650.0)
                self.assertEqual(got["currency"], "INR")

    def test_minimum_order_and_ordinary_quotes_are_not_floors(self):
        for text in self.NOT_FLOOR:
            with self.subTest(text=text):
                self.assertIsNone(parse_floor_command(text), text)

    def test_amounts_and_currency(self):
        self.assertEqual(parse_floor_command("never below 1,500")["amount"], 1500.0)
        usd = parse_floor_command("not lower than $12")
        self.assertEqual((usd["amount"], usd["currency"]), (12.0, "USD"))
        self.assertEqual(parse_floor_command("12 dollars se kam nahi")["currency"], "USD")

    def test_strip_leaves_the_rest_of_the_message(self):
        cmd, rest = strip_floor_command("silk saree 650 se kam nahi")
        self.assertEqual((cmd["amount"], rest), (650.0, "silk saree"))
        cmd, rest = strip_floor_command("price 700 rupees, never below 650 aur 2 weeks")
        self.assertEqual(cmd["amount"], 650.0)
        self.assertEqual(rest, "price 700 rupees, aur 2 weeks")
        self.assertEqual(strip_floor_command("12 sarees 1500 each"), (None, "12 sarees 1500 each"))

    def test_floor_is_never_read_as_a_quantity(self):
        split = split_floor_command("banarasi saree 1500 se kam nahi")
        self.assertEqual(split["amount"], 1500.0)
        self.assertEqual(split["product"], "banarasi saree")
        self.assertFalse(split["has_terms"])          # a pure floor command: no quote is drafted
        mixed = split_floor_command("banarasi saree 10 pieces 1200 each, never below 1000")
        self.assertTrue(mixed["has_terms"])
        self.assertEqual(mixed["amount"], 1000.0)
        self.assertIsNone(split_floor_command("minimum order 50 pieces"))

    def test_number_words_are_normalised_before_matching(self):
        self.assertEqual(split_floor_command("छह सौ पचास से कम नहीं")["amount"], 650.0)


class TestFloorMath(unittest.TestCase):
    def test_most_specific_floor_wins_and_currency_must_match(self):
        fl = floors(("*", "INR", 500), ("banarasi saree", "INR", 1500), ("*", "USD", 9))
        self.assertEqual(floor_for(fl, "banarasi saree", "INR")["amount"], 1500)
        self.assertEqual(floor_for(fl, "kurta", "INR")["amount"], 500)
        self.assertEqual(floor_for(fl, "kurta", "USD")["amount"], 9)
        self.assertIsNone(floor_for(floors(("kurta", "INR", 300)), "saree", "INR"))
        self.assertIsNone(floor_for(floors(("*", "INR", 500)), "saree", "USD"))
        self.assertEqual(floor_for(floors(("saree", "INR", 700)), "banarasi saree", "INR")["amount"], 700)

    def test_at_the_floor_is_fine_below_is_not(self):
        fl = floors(("*", "INR", 650))
        self.assertIsNone(evaluate_floor(fl, "saree", "INR", 650))
        self.assertIsNone(evaluate_floor(fl, "saree", "INR", 700))
        info = evaluate_floor(fl, "saree", "INR", 649.99)
        self.assertTrue(info["below"] and info["needs_confirm"])
        self.assertFalse(evaluate_floor(fl, "saree", "INR", 600, confirmed_price=600)["needs_confirm"])
        self.assertTrue(evaluate_floor(fl, "saree", "INR", 590, confirmed_price=600)["needs_confirm"])

    def test_money_text_uses_indian_grouping(self):
        self.assertEqual(money_text("₹", 1500), "₹1,500")
        self.assertEqual(money_text("₹", 125000), "₹1,25,000")
        self.assertEqual(money_text("$", 12), "$12")
        self.assertEqual(money_text("₹", 13333.33), "₹13,333.33")


class TestEngineCheck(unittest.TestCase):
    PROFILE = {"floors": floors(("banarasi saree", "INR", 1500))}
    QUOTE = "banarasi saree 20 pieces 1200 rupees each 2 weeks"

    def test_below_floor_is_flagged_everywhere_it_must_be(self):
        r = draft(self.QUOTE, shop_profile=self.PROFILE)
        fc = r["entities"]["floor_check"]
        self.assertTrue(fc["needs_confirm"])
        self.assertEqual((fc["price"], fc["floor"], fc["product"]), (1200.0, 1500.0, "banarasi saree"))
        self.assertIn("Below your floor price", r["confidence_warning"])
        self.assertIn("₹1,200", r["confidence_warning"])
        self.assertIn("₹1,500", r["confidence_warning"])
        self.assertIn("1200 रुपये आपके तय किए न्यूनतम भाव 1500 रुपये से कम है", r["local_readback"])
        self.assertNotIn("floor", r["english_draft"].lower())   # the buyer never sees the artisan's floor

    def test_no_floor_or_price_at_floor_is_silent_and_zero_key_unchanged(self):
        for profile in (None, {}, {"floors": []}, {"floors": floors(("banarasi saree", "INR", 1200))}):
            with self.subTest(profile=profile):
                r = draft(self.QUOTE, shop_profile=profile)
                self.assertIsNone(r["entities"]["floor_check"])
                self.assertIsNone(r["confidence_warning"])

    def test_the_verifier_does_not_mistake_the_warning_for_quote_terms(self):
        r = draft(self.QUOTE, shop_profile=self.PROFILE)
        v = verify_terms(
            self.QUOTE, r["english_draft"], r["local_readback"], r["lang"],
            ignore_snippets=verification_ignore_snippets(r["entities"], r["lang"]),
        )
        self.assertTrue(v["verified"], v)

    def test_a_lot_total_is_divided_by_the_quantity(self):
        r = draft("20 banarasi saree total 24000 rupees 2 weeks", shop_profile=self.PROFILE)
        fc = r["entities"]["floor_check"]
        self.assertEqual(fc["price"], 1200.0)
        self.assertTrue(fc["derived"])
        self.assertIn("worked out from the lot total", r["confidence_warning"])

    def test_price_basis_is_asked_before_the_floor_and_nothing_is_guessed(self):
        r = draft("20 banarasi saree 1200 rupees 2 weeks", shop_profile=self.PROFILE)
        self.assertTrue(r["entities"]["needs_price_basis"])
        self.assertIsNone(r["entities"]["floor_check"])
        choices = find_confirm_choices(r, "hi", careful_mode=False, ask_price_basis=True, ask_floor_guard=True)
        self.assertEqual([c["kind"] for c in choices], ["price_basis"])
        # once answered ("per piece"), the floor question follows
        answered = apply_chosen_term(r["entities"], "price_basis", 0, "unit")
        from app.engine import regenerate_draft_from_entities
        after = regenerate_draft_from_entities(answered, "x", "hi", shop_profile=self.PROFILE)
        self.assertEqual(
            [c["kind"] for c in find_confirm_choices(after, "hi", careful_mode=False, ask_price_basis=True, ask_floor_guard=True)],
            ["floor_guard"],
        )

    def test_other_currency_and_other_product_are_not_compared(self):
        self.assertIsNone(draft("banarasi saree 20 pieces $12 each 2 weeks", shop_profile=self.PROFILE)["entities"]["floor_check"])
        self.assertIsNone(draft("brass lamp 20 pieces 100 rupees each 2 weeks", shop_profile=self.PROFILE)["entities"]["floor_check"])

    def test_accepting_a_buyers_counter_below_the_floor_is_caught(self):
        ctx = {"product": "banarasi saree", "quantity": "20 pieces", "price": "₹900", "currency_symbol": "₹",
               "price_scope": "unit", "price_basis_cue": "unit"}
        r = draft("manzoor hai", shop_profile=self.PROFILE, buyer_context=ctx)
        self.assertEqual(r["entities"]["stance"], "accept")
        self.assertEqual(r["entities"]["price"], "₹900")
        self.assertTrue(r["entities"]["floor_check"]["needs_confirm"])
        self.assertEqual(find_confirm_choices(r, "hi", careful_mode=False, ask_floor_guard=True)[0]["kind"], "floor_guard")

    def test_the_forced_choice_needs_an_explicit_yes(self):
        r = draft(self.QUOTE, shop_profile=self.PROFILE)
        choice = find_confirm_choices(r, "hi", careful_mode=False, ask_price_basis=True, ask_floor_guard=True)[0]
        self.assertEqual(choice["kind"], "floor_guard")
        self.assertEqual([o["value"] for o in choice["options"]], ["override", "edit"])
        self.assertEqual(choice["question_en"], "₹1,200 is below your ₹1,500 floor. Sell at this price anyway?")
        self.assertIn("हाँ या नहीं", choice["spoken_question"])
        # asking is the default, "edit" does not confirm anything
        same = apply_chosen_term(r["entities"], "floor_guard", 0, "edit")
        self.assertIsNone(same["floor_confirmed_price"])
        agreed = apply_chosen_term(r["entities"], "floor_guard", 0, "override")
        self.assertEqual(agreed["floor_confirmed_price"], 1200.0)
        from app.engine import regenerate_draft_from_entities
        again = regenerate_draft_from_entities(agreed, "x", "hi", shop_profile=self.PROFILE)
        self.assertFalse(again["entities"]["floor_check"]["needs_confirm"])
        self.assertTrue(again["entities"]["floor_check"]["confirmed"])
        self.assertEqual(find_confirm_choices(again, "hi", careful_mode=False, ask_floor_guard=True), [])
        self.assertIn("You confirmed this", again["confidence_warning"])
        # a DIFFERENT below-floor price must be confirmed again
        lower = dict(agreed, price="₹1000")
        lowered = regenerate_draft_from_entities(lower, "x", "hi", shop_profile=self.PROFILE)
        self.assertTrue(lowered["entities"]["floor_check"]["needs_confirm"])
        self.assertIsNone(build_floor_choice(again["entities"], "hi"))


class TestLanguages(unittest.TestCase):
    def test_every_language_has_the_same_complete_pack(self):
        self.assertEqual(set(FLOOR_PACKS), set(SUPPORTED_LANGS))
        keys = set(FLOOR_PACKS["hi"])
        for lang, pack in FLOOR_PACKS.items():
            self.assertEqual(set(pack), keys, lang)
            for k, v in pack.items():
                self.assertTrue(v.strip(), (lang, k))
            self.assertIn("{price}", pack["warn"])
            self.assertIn("{floor}", pack["warn"])
            self.assertIn("{price}", pack["opt_override"])
            self.assertIn("{product}", pack["saved"])
            self.assertIn("{floor}", pack["saved"])

    def test_spoken_warning_is_in_the_artisans_script_in_all_languages(self):
        profile = {"floors": floors(("banarasi saree", "INR", 1500))}
        for lang in SUPPORTED_LANGS:
            with self.subTest(lang=lang):
                r = draft("banarasi saree 20 pieces 1200 rupees each 2 weeks", lang, shop_profile=profile)
                choice = find_confirm_choices(r, lang, careful_mode=False, ask_floor_guard=True)[0]
                for text in [choice["spoken_question"]] + [o["label"] for o in choice["options"]]:
                    self.assertFalse(_LATIN.search(text), (lang, text))
                    self.assertTrue(re.search(r"\d", choice["spoken_question"]))
                said = floor_saved_text("banarasi saree", 1500, "INR", lang)["spoken"]
                self.assertFalse(re.search(r"[A-Za-z]", said.replace("banarasi saree", "")), (lang, said))
        self.assertIn("सभी माल", floor_saved_text(None, 650, "INR", "hi")["spoken"])
        self.assertEqual(floor_saved_text(None, 650, "INR", "hi")["english"], "Floor saved: never below ₹650 for all products.")


@unittest.skipUnless(HAS_FASTAPI, "fastapi/testclient not installed")
class TestAPIFlow(unittest.TestCase):
    QUOTE = "banarasi saree 20 pieces 1200 rupees each 2 weeks"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        main_mod.DB_PATH = Path(self.tmp.name) / "test.db"
        main_mod._rate_buckets.clear()
        main_mod.init_db()
        self.client = TestClient(main_mod.app)
        self.h = {"X-Device-Id": "floor-dev"}

    def tearDown(self):
        main_mod._rate_buckets.clear()
        self.tmp.cleanup()

    def call(self, method, path, headers=None, expect=200, **body):
        r = self.client.request(method, path, headers=headers or self.h, json=body or None)
        self.assertEqual(r.status_code, expect, r.text)
        return r.json()

    def post(self, path, **body):
        return self.call("POST", path, **body)

    def set_floor_by_voice(self, text="banarasi saree 1500 se kam nahi", lang="hi"):
        return self.post("/api/draft", transcript=text, lang=lang)

    def test_voice_command_stores_the_floor_and_drafts_no_quote(self):
        d = self.set_floor_by_voice()
        self.assertTrue(d["needs_clarification"])
        self.assertIsNone(d["draft_id"])
        self.assertEqual(d["floor_saved"]["product"], "banarasi saree")
        self.assertEqual(d["floor_saved"]["amount"], 1500.0)
        self.assertIn("1500 रुपये से कम नहीं बताऊँगा", d["local_readback"])
        self.assertEqual(d["entities"], {})                       # 1500 was NOT read as a quantity
        listed = self.call("GET", "/api/floors")["floors"]
        self.assertEqual([(f["product"], f["currency"], f["amount"], f["source"]) for f in listed],
                         [("banarasi saree", "INR", 1500.0, "voice")])

    def test_below_floor_blocks_confirm_until_the_artisan_says_sell_anyway(self):
        self.set_floor_by_voice()
        d = self.post("/api/draft", transcript=self.QUOTE, lang="hi")
        self.assertEqual([c["kind"] for c in d["confirm_choices"]], ["floor_guard"])
        self.assertEqual(d["entities"]["floor_check"]["floor"], 1500.0)
        self.assertIn("floor", d["confidence_warning"].lower())
        # the server refuses to confirm, whatever the client does
        blocked = self.call("POST", "/api/confirm", expect=409, draft_id=d["draft_id"], deal_id=d["deal_id"])
        self.assertIn("floor", blocked["detail"].lower())
        # "No, I will change the price" never confirms; the question simply stays open
        edit_choice = self.post("/api/resolve-choice", draft_id=d["draft_id"], entities=d["entities"],
                                chosen_term="floor_guard", chosen_option="edit", lang="hi", deal_id=d["deal_id"])
        self.assertEqual([c["kind"] for c in edit_choice["confirm_choices"]], ["floor_guard"])
        # explicit yes
        ok = self.post("/api/resolve-choice", draft_id=d["draft_id"], entities=d["entities"],
                       chosen_term="floor_guard", chosen_option="override", lang="hi", deal_id=d["deal_id"])
        self.assertEqual(ok["confirm_choices"], [])
        self.assertTrue(ok["entities"]["floor_check"]["confirmed"])
        self.assertTrue(ok["verification"]["verified"])
        confirmed = self.post("/api/confirm", draft_id=ok["draft_id"], deal_id=ok["deal_id"])
        self.assertTrue(confirmed)

    def test_editing_the_price_re_checks_the_floor(self):
        self.set_floor_by_voice()
        d = self.post("/api/draft", transcript=self.QUOTE, lang="hi")
        ok = self.post("/api/resolve-choice", draft_id=d["draft_id"], entities=d["entities"],
                       chosen_term="floor_guard", chosen_option="override", lang="hi", deal_id=d["deal_id"])
        lower = self.post("/api/edit", instruction="price 1100 rupees", previous_draft=ok["english_draft"],
                          previous_entities=ok["entities"], lang="hi", deal_id=ok["deal_id"])
        self.assertEqual([c["kind"] for c in lower["confirm_choices"]], ["floor_guard"])   # a new, lower price: ask again
        fixed = self.post("/api/edit", instruction="price 1600 rupees", previous_draft=lower["english_draft"],
                          previous_entities=lower["entities"], lang="hi", deal_id=lower["deal_id"])
        self.assertEqual(fixed["confirm_choices"], [])
        self.assertIsNone(fixed["entities"]["floor_check"])
        self.assertTrue(self.post("/api/confirm", draft_id=fixed["draft_id"], deal_id=fixed["deal_id"]))

    def test_never_below_by_voice_while_editing_applies_to_this_quote_and_re_checks_it(self):
        d = self.post("/api/draft", transcript=self.QUOTE, lang="hi")
        self.assertEqual(d["confirm_choices"], [])
        e = self.post("/api/edit", instruction="never below 1600", previous_draft=d["english_draft"],
                      previous_entities=d["entities"], lang="hi", deal_id=d["deal_id"])
        self.assertEqual(e["floor_saved"]["product"], "banarasi saree")
        self.assertEqual(e["entities"]["quantity"], "20 pieces")      # the 1600 did not become a quantity
        self.assertEqual(e["entities"]["price"], "₹1200")
        self.assertEqual([c["kind"] for c in e["confirm_choices"]], ["floor_guard"])
        self.assertIn("1200 रुपये आपके तय किए न्यूनतम भाव 1600 रुपये से कम है", e["local_readback"])
        self.assertTrue(e["verification"]["verified"])

    def test_floor_and_price_in_one_message(self):
        d = self.post("/api/draft", transcript="banarasi saree 10 pieces 1200 each 2 weeks, never below 1000", lang="hi")
        self.assertEqual(d["floor_saved"]["amount"], 1000.0)
        self.assertEqual(d["entities"]["quantity"], "10 pieces")
        self.assertEqual(d["confirm_choices"], [])                   # 1200 >= 1000

    def test_marathi_and_gujarati_artisans_hear_the_confirmation_in_their_language(self):
        mr = self.post("/api/draft", transcript="साडी 650 पेक्षा कमी नाही", lang="mr")
        self.assertEqual(mr["floor_saved"]["amount"], 650.0)
        self.assertFalse(_LATIN.search(mr["local_readback"].replace("saree", "")), mr["local_readback"])
        self.assertIn("650 रुपये पेक्षा कमी सांगणार नाही", mr["local_readback"])
        gu = self.post("/api/draft", transcript="650 થી ઓછું નહીં", lang="gu")
        self.assertEqual(gu["floor_saved"]["product"], "*")
        self.assertIn("650", gu["local_readback"])
        self.assertFalse(_LATIN.search(gu["local_readback"]), gu["local_readback"])

    def test_minimum_order_is_still_a_quote_not_a_floor(self):
        d = self.post("/api/draft", transcript="Banarasi saree 100 pieces minimum order, 1500 rupees per piece, delivery 10 days", lang="hi")
        self.assertIsNone(d["floor_saved"])
        self.assertTrue(d["entities"]["is_moq"])
        self.assertEqual(self.call("GET", "/api/floors")["floors"], [])

    def test_shop_profile_floor_applies_to_all_products(self):
        saved = self.call("PUT", "/api/profile", shop_name="Test Looms", price_floor=1300)
        self.assertEqual(saved["price_floor"], 1300.0)
        self.assertEqual(saved["price_floors"][0]["source"], "profile")
        d = self.post("/api/draft", transcript=self.QUOTE, lang="hi")
        self.assertEqual([c["kind"] for c in d["confirm_choices"]], ["floor_guard"])
        self.assertEqual(d["entities"]["floor_check"]["product"], "*")
        # a product floor beats the general one
        self.set_floor_by_voice("banarasi saree 1000 se kam nahi")
        d2 = self.post("/api/draft", transcript=self.QUOTE, lang="hi")
        self.assertEqual(d2["confirm_choices"], [])
        # saving the profile again without a floor field keeps it; 0 removes it
        kept = self.call("PUT", "/api/profile", shop_name="Test Looms")
        self.assertEqual(kept["price_floor"], 1300.0)
        cleared = self.call("PUT", "/api/profile", shop_name="Test Looms", price_floor=0)
        self.assertEqual(cleared["price_floor"], 0.0)
        self.assertEqual(self.call("GET", "/api/profile")["price_floor"], 0.0)

    def test_floors_are_stored_per_device_and_product(self):
        self.set_floor_by_voice("banarasi saree 1500 se kam nahi")
        self.post("/api/floors", product="brass lamp", amount=300, currency="INR", lang="hi")
        mine = self.call("GET", "/api/floors")["floors"]
        self.assertEqual({f["product"]: f["amount"] for f in mine}, {"banarasi saree": 1500.0, "brass lamp": 300.0})
        other = {"X-Device-Id": "someone-else"}
        self.assertEqual(self.call("GET", "/api/floors", headers=other)["floors"], [])
        d = self.client.post("/api/draft", headers=other, json={"transcript": self.QUOTE, "lang": "hi"}).json()
        self.assertEqual(d["confirm_choices"], [])                    # another device's floor does not apply
        # update in place, then remove
        self.post("/api/floors", product="brass lamp", amount=350, currency="INR")
        self.assertEqual(len(self.call("GET", "/api/floors")["floors"]), 2)
        removed = self.client.delete("/api/floors", headers=self.h, params={"product": "brass lamp"}).json()
        self.assertEqual(removed["removed"], 1)
        self.assertEqual([f["product"] for f in removed["floors"]], ["banarasi saree"])

    def test_a_floor_needs_a_device_id(self):
        r = self.client.post("/api/draft", json={"transcript": "650 se kam nahi", "lang": "hi"})
        self.assertEqual(r.status_code, 400)

    def test_an_order_below_the_floor_needs_the_explicit_sell_anyway(self):
        import sqlite3

        self.set_floor_by_voice()
        d = self.post("/api/draft", transcript=self.QUOTE, lang="hi")
        # Even if something marked the draft confirmed behind the app's back, no order is made from it.
        with sqlite3.connect(main_mod.DB_PATH) as conn:
            conn.execute("UPDATE drafts SET confirmed = 1 WHERE id = ?", (d["draft_id"],))
        refused = self.client.post("/api/orders", headers=self.h, json={"draft_id": d["draft_id"], "deal_id": d["deal_id"]})
        self.assertEqual(refused.status_code, 400, refused.text)
        self.assertIn("floor", refused.json()["detail"].lower())
        # the proper path: say "sell anyway", confirm, order
        ok = self.post("/api/resolve-choice", draft_id=d["draft_id"], entities=d["entities"],
                       chosen_term="floor_guard", chosen_option="override", lang="hi", deal_id=d["deal_id"])
        self.post("/api/confirm", draft_id=ok["draft_id"], deal_id=ok["deal_id"])
        order = self.client.post("/api/orders", headers=self.h, json={"draft_id": ok["draft_id"], "deal_id": ok["deal_id"]})
        self.assertIn(order.status_code, (200, 201), order.text)


if __name__ == "__main__":
    unittest.main()
