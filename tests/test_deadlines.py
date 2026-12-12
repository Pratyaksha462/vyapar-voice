"""Delivery-deadline handling: "12 sarees 1 Jan tak chahiye" and every neighbouring case.

"Today" is pinned to 2026-12-10 so year inference is deterministic.
"""

import asyncio
import os
import re
import sys
import types
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

try:
    import httpx  # noqa: F401
except ImportError:
    sys.modules["httpx"] = types.ModuleType("httpx")

from app.deadlines import (  # noqa: E402
    DEADLINE_PACKS,
    _LOCAL_MONTHS,
    _MONTH_LOOKUP,
    check_feasibility,
    deadline_entities,
    find_deadline,
    format_date_local,
    localize_deadline_sentence,
)
from app.engine import (  # noqa: E402
    SUPPORTED_LANGS,
    apply_voice_edit,
    generate_b2b_draft,
    translate_buyer_message,
)
from app.receipt import canonical_order_terms, compute_terms_fingerprint  # noqa: E402
from app.verify import extract_terms, verify_terms  # noqa: E402

TODAY = date(2026, 12, 10)
_LATIN = re.compile(r"[A-Za-z]")


def _run(coro):
    return asyncio.run(coro)


class PinnedToday(unittest.TestCase):
    def setUp(self):
        self._old = os.environ.get("VYAPAR_TODAY")
        os.environ["VYAPAR_TODAY"] = TODAY.isoformat()
        [os.environ.pop(_k, None) for _k in ("OPENAI_API_KEY", "LLM_API_KEY", "ASR_API_KEY")]

    def tearDown(self):
        if self._old is None:
            os.environ.pop("VYAPAR_TODAY", None)
        else:
            os.environ["VYAPAR_TODAY"] = self._old


class TestFindDeadline(unittest.TestCase):
    def iso(self, text):
        return find_deadline(text, TODAY)["iso"]

    def test_the_motivating_example(self):
        r = find_deadline("12 sarees 1 Jan tak chaiye", TODAY)
        self.assertEqual((r["kind"], r["iso"], r["confirm"]), ("date", "2027-01-01", False))
        self.assertEqual(r["label"], "1 January 2027")

    def test_same_date_in_every_script(self):
        for text in (
            "12 sarees 1 January tak",
            "बारह साड़ी 1 जनवरी तक चाहिए",
            "१२ साड्या १ जानेवारी पर्यंत हव्यात",
            "12 સાડી ૧ જાન્યુઆરી સુધી જોઈએ",
            "12 சேலை 1 ஜனவரி வரை",
            "12 చీర 1 జనవరి లోపు",
            "12 শাড়ি 1 জানুয়ারি",
            "12 ಸೀರೆ 1 ಜನವರಿ",
            "12 സാരി 1 ജനുവരി",
        ):
            self.assertEqual(self.iso(text), "2027-01-01", text)

    def test_year_inference(self):
        self.assertEqual(self.iso("20 march tak"), "2027-03-20")        # passed this year, far away -> next year
        self.assertEqual(self.iso("20 dec tak"), "2026-12-20")          # still ahead this year
        self.assertEqual(self.iso("1 jan 2028 tak"), "2028-01-01")      # explicit year wins
        self.assertEqual(self.iso("15/01/2027 tak"), "2027-01-15")

    def test_just_passed_date_asks_instead_of_assuming(self):
        r = find_deadline("5 dec tak 12 saree", TODAY)
        self.assertEqual(r["iso"], "2027-12-05")
        self.assertTrue(r["confirm"])
        self.assertIn("just passed", r["note"])

    def test_explicit_past_year_is_flagged(self):
        r = find_deadline("1 jan 2026 tak", TODAY)
        self.assertTrue(r["confirm"])
        self.assertIn("already passed", r["note"])

    def test_impossible_dates_are_never_guessed(self):
        for text in ("31 feb tak 12 saree", "30 february tak", "31 april tak"):
            r = find_deadline(text, TODAY)
            self.assertIsNone(r["iso"], text)
            self.assertTrue(r["confirm"], text)
            self.assertEqual(r["key"], "invalid", text)

    def test_leap_day(self):
        self.assertEqual(self.iso("29 feb tak"), "2028-02-29")

    def test_day_only_dates(self):
        self.assertEqual(self.iso("15 तारीख तक 20 साड़ी"), "2026-12-15")
        self.assertEqual(self.iso("by the 20th 50 pieces"), "2026-12-20")
        self.assertEqual(self.iso("5 तारीख तक"), "2027-01-05")          # day already passed this month -> next month
        self.assertEqual(self.iso("૧૫ તારીખ સુધી"), "2026-12-15")

    def test_relative_days_resolve_and_ambiguous_ones_ask(self):
        self.assertEqual(self.iso("need it tomorrow"), "2026-12-11")
        tomorrow_hindi = find_deadline("kal tak chahiye", TODAY)
        self.assertEqual(tomorrow_hindi["iso"], "2026-12-11")
        self.assertTrue(tomorrow_hindi["confirm"])  # "kal" can also mean yesterday
        self.assertEqual(self.iso("उद्या पर्यंत हवे"), "2026-12-11")
        self.assertFalse(find_deadline("उद्या पर्यंत हवे", TODAY)["confirm"])
        self.assertEqual(self.iso("need it day after tomorrow"), "2026-12-12")
        self.assertTrue(find_deadline("parso tak bhej do", TODAY)["confirm"])
        self.assertEqual(self.iso("aaj tak chahiye"), "2026-12-10")

    def test_weekday_is_always_the_next_one(self):
        self.assertEqual(self.iso("need it by monday"), "2026-12-14")
        self.assertEqual(self.iso("गुरुवार तक चाहिए"), "2026-12-17")  # today is Thursday: "Thursday tak" = next Thursday
        self.assertEqual(self.iso("सोमवार तक चाहिए"), "2026-12-14")

    def test_end_of_month(self):
        self.assertEqual(self.iso("end of month tak 30 pieces"), "2026-12-31")

    def test_vague_and_event_deadlines_are_kept_but_flagged(self):
        r = find_deadline("next week tak chahiye", TODAY)
        self.assertEqual((r["kind"], r["key"], r["iso"], r["confirm"]), ("vague", "next_week", None, True))
        r = find_deadline("Diwali tak 50 saree chahiye", TODAY)
        self.assertEqual((r["kind"], r["key"], r["iso"], r["confirm"]), ("event", "diwali", None, True))
        self.assertEqual(find_deadline("दिवाळी पर्यंत हव्यात", TODAY)["key"], "diwali")
        self.assertEqual(find_deadline("દિવાળી સુધી જોઈએ", TODAY)["key"], "diwali")

    def test_urgency_is_a_priority_not_a_date(self):
        r = find_deadline("jaldi chahiye 12 saree", TODAY)
        self.assertTrue(r["urgent"])
        self.assertIsNone(r["kind"])
        r = find_deadline("urgent, 5 jan tak", TODAY)
        self.assertTrue(r["urgent"])
        self.assertEqual(r["iso"], "2027-01-05")

    def test_no_deadline_means_nothing_is_invented(self):
        for text in (
            "12 sarees 1500 rupees each 2 weeks",
            "50 pieces 15 dollars each",
            "silk saree 2 weeks",
            "I may need 50 pieces",          # 'may' the verb
            "2 मेरी साड़ी चाहिए",              # 'मे' inside 'मेरी'
            "march 15 sarees",               # a quantity follows, not a date
            "bhaiya woh jhakas wala patti bhej dena",
        ):
            r = find_deadline(text, TODAY)
            self.assertFalse(r["found"], text)
            self.assertIsNone(r["kind"], text)

    def test_price_after_a_date_is_not_read_as_a_year(self):
        r = find_deadline("12 sarees 1 jan 2000 rupees each", TODAY)
        self.assertEqual(r["iso"], "2027-01-01")
        self.assertEqual(r["spans"], [(10, 15)])  # only "1 jan"; "2000 rupees" is left for the price

    def test_ambiguous_numeric_date_asks(self):
        r = find_deadline("3/4 tak chahiye", TODAY)
        self.assertEqual(r["iso"], "2027-04-03")
        self.assertTrue(r["confirm"])

    def test_feasibility(self):
        ent = deadline_entities(find_deadline("1 jan tak", TODAY))
        self.assertFalse(check_feasibility(ent, 28, TODAY)["fits"])   # 22 days away, needs 28
        self.assertTrue(check_feasibility(ent, 14, TODAY)["fits"])
        self.assertIsNone(check_feasibility(ent, None, TODAY))
        self.assertIsNone(check_feasibility(deadline_entities(find_deadline("diwali tak", TODAY)), 14, TODAY))


class TestLocalization(unittest.TestCase):
    def test_every_local_month_name_round_trips(self):
        for lang, months in _LOCAL_MONTHS.items():
            for idx, name in enumerate(months, start=1):
                self.assertEqual(find_deadline(f"5 {name} 2027", TODAY)["iso"], f"2027-{idx:02d}-05", (lang, name))

    def test_every_language_has_every_phrase_and_no_latin_letters(self):
        ent_date = deadline_entities(find_deadline("1 jan tak", TODAY))
        for lang in SUPPORTED_LANGS:
            self.assertIn(lang, DEADLINE_PACKS)
            for key in ("next_week", "this_week", "next_month", "diwali", "holi", "eid", "rakhi"):
                ent = {"deadline_kind": "vague", "deadline_key": key}
                text = localize_deadline_sentence(ent, lang)
                self.assertIsNotNone(text)
                self.assertFalse(_LATIN.search(text), (lang, key, text))
            for ent in (ent_date, {"deadline_kind": "vague", "deadline_key": "invalid"}):
                text = localize_deadline_sentence(ent, lang)
                self.assertFalse(_LATIN.search(text), (lang, text))
            self.assertIn("2027", format_date_local("2027-01-01", lang))
            for field in ("urgent", "buyer_date", "buyer_vague", "pt_deadline", "unclear"):
                self.assertFalse(_LATIN.search(DEADLINE_PACKS[lang][field].replace("{date}", "").replace("{when}", "")), (lang, field))


class TestEngineIntegration(PinnedToday):
    def draft(self, text, lang="hi", **kw):
        return _run(generate_b2b_draft(text, lang, **kw))

    def test_motivating_example_end_to_end(self):
        res = self.draft("12 sarees 1 Jan tak chaiye")
        e = res["entities"]
        self.assertFalse(res["needs_clarification"])
        self.assertEqual(e["quantity"], "12 sarees")          # the "1" of "1 Jan" is NOT a quantity
        self.assertEqual(e["deadline_iso"], "2027-01-01")
        self.assertIsNone(e["timeline"])                       # a deadline is not a lead time
        self.assertIn("Delivery By: 1 January 2027", res["english_draft"])
        self.assertIn("1 January 2027", res["highlights"])
        self.assertIn("1 जनवरी 2027", res["local_readback"])
        self.assertNotIn("lead time", (res["confidence_warning"] or "").lower().replace("lead time or delivery date", ""))

    def test_date_digits_never_leak_into_quantity_or_price(self):
        for text in (
            "silk saree 1 Jan tak chahiye",
            "1 jan tak silk saree 1500 rupees",
            "saree 15 january tak 1500 rupees each",
        ):
            e = self.draft(text)["entities"]
            self.assertIsNone(e["quantity"], text)
            self.assertEqual(e["deadline_iso"][5:], text_to_md(text), text)

    def test_deadline_with_price_and_lead_time_both_kept(self):
        e = self.draft("12 sarees 1500 rupees each 2 weeks, 1 Jan tak chahiye")["entities"]
        self.assertEqual((e["quantity"], e["price"], e["timeline"], e["deadline_iso"]),
                         ("12 sarees", "₹1500", "2 weeks", "2027-01-01"))

    def test_lead_time_that_misses_the_deadline_warns(self):
        res = self.draft("12 sarees 1500 rupees each 4 weeks, 1 Jan tak chahiye")
        self.assertIn("Deadline check", res["confidence_warning"])
        self.assertIn("22 days", res["confidence_warning"])
        ok = self.draft("12 sarees 1500 rupees each 2 weeks, 1 Jan tak chahiye")
        self.assertNotIn("Deadline check", ok["confidence_warning"] or "")

    def test_no_deadline_and_no_lead_time_is_called_out_not_invented(self):
        res = self.draft("12 sarees 1500 rupees each")
        self.assertNotIn("Delivery By", res["english_draft"])
        self.assertIsNone(res["entities"]["deadline_kind"])
        self.assertIn("lead time or delivery date", res["confidence_warning"])

    def test_deadline_only_replaces_the_lead_time_warning(self):
        res = self.draft("12 sarees 1500 rupees each 1 Jan tak chahiye")
        self.assertIsNone(res["confidence_warning"])

    def test_vague_deadline_is_kept_and_flagged_for_confirmation(self):
        res = self.draft("12 sarees 1500 rupees each Diwali tak chahiye")
        self.assertIn("Delivery By: Diwali (exact date to be confirmed)", res["english_draft"])
        self.assertIn("Please confirm the delivery date", res["confidence_warning"])
        self.assertFalse(_LATIN.search(res["local_readback"]))

    def test_urgent_priority_line(self):
        res = self.draft("12 sarees 1500 rupees each jaldi chahiye")
        self.assertIn("Priority: Urgent", res["english_draft"])
        self.assertTrue(res["entities"]["urgent"])

    def test_invalid_date_is_not_drafted_as_a_date(self):
        res = self.draft("12 sarees 1500 rupees each 31 feb tak")
        self.assertIsNone(res["entities"]["deadline_iso"])
        self.assertIn("date not clear", res["english_draft"])
        self.assertIn("Please confirm the delivery date", res["confidence_warning"])

    def test_readback_in_every_language_has_no_latin_letters(self):
        for lang in SUPPORTED_LANGS:
            res = self.draft("12 sarees 1500 rupees each 1 Jan tak chahiye", lang)
            self.assertFalse(_LATIN.search(res["local_readback"]), (lang, res["local_readback"]))
            self.assertIn("1", res["local_readback"])

    def test_voice_edit_can_set_and_replace_the_deadline(self):
        first = self.draft("12 sarees 1500 rupees each 1 Jan tak chahiye")
        edited = _run(apply_voice_edit("deadline 20 Jan kar do", first["entities"], first["english_draft"], "hi"))
        self.assertFalse(edited["needs_clarification"])
        self.assertEqual(edited["entities"]["deadline_iso"], "2027-01-20")
        self.assertEqual(edited["entities"]["quantity"], "12 sarees")
        self.assertEqual(edited["entities"]["price"], "₹1500")
        self.assertIn("Delivery By: 20 January 2027", edited["english_draft"])
        # an edit about something else keeps the deadline
        again = _run(apply_voice_edit("price 1800 rupees kar do", edited["entities"], edited["english_draft"], "hi"))
        self.assertEqual(again["entities"]["deadline_iso"], "2027-01-20")
        self.assertEqual(again["entities"]["price"], "₹1800")

    def test_date_only_message_is_a_valid_draft_but_gibberish_still_refused(self):
        self.assertFalse(self.draft("1 Jan tak chahiye")["needs_clarification"])
        self.assertTrue(self.draft("bhaiya woh jhakas wala patti bhej dena")["needs_clarification"])


def text_to_md(text):
    """Expected MM-DD for the date inside the leak-test sentences."""
    return "01-01" if "1 jan" in text.lower() else "01-15"


class TestBuyerReader(PinnedToday):
    def test_buyer_deadline_is_read_out_in_the_artisans_language(self):
        for lang, expect in (("hi", "1 जनवरी 2027"), ("mr", "1 जानेवारी 2027"), ("gu", "1 જાન્યુઆરી 2027")):
            res = _run(translate_buyer_message("Hello, we need 12 sarees by 1 January for our boutique.", lang))
            self.assertIn(expect, res["translated_text"], lang)
            self.assertTrue(any(expect in p for p in res["buyer_summary_points"]), lang)
            self.assertFalse(_LATIN.search(res["translated_text"]), (lang, res["translated_text"]))

    def test_buyer_without_deadline_gets_no_deadline_clause(self):
        res = _run(translate_buyer_message("Hello, we love your Banarasi silk sarees. What is the price?", "hi"))
        self.assertNotIn("2027", res["translated_text"])
        self.assertIsNone(res["buyer_entities"]["deadline_kind"])

    def test_buyer_urgent_and_vague_deadlines(self):
        res = _run(translate_buyer_message("We need 20 sarees by next week, urgent!", "hi"))
        self.assertEqual(res["buyer_entities"]["deadline_key"], "next_week")
        self.assertIn("अगले हफ्ते", res["translated_text"])


class TestVerificationOfDates(PinnedToday):
    def draft(self, text, lang="hi"):
        return _run(generate_b2b_draft(text, lang))

    def test_date_is_checked_three_ways_and_matches(self):
        text = "12 sarees 1500 rupees each 1 Jan tak chahiye"
        res = self.draft(text)
        v = verify_terms(text, res["english_draft"], res["local_readback"], "hi")
        keys = {c["key"]: c for c in v["checks"]}
        self.assertIn("deadline", keys)
        self.assertTrue(keys["deadline"]["match"])
        self.assertTrue(v["verified"])
        self.assertEqual(keys["quantity"]["spoken"], "12 sarees")

    def test_every_language_verifies_its_own_readback(self):
        for lang in ("hi", "mr", "hr", "gu", "ta", "te", "bn", "kn", "ml"):
            text = "12 sarees 1500 rupees each 1 Jan tak chahiye"
            res = self.draft(text, lang)
            v = verify_terms(text, res["english_draft"], res["local_readback"], lang)
            dl = [c for c in v["checks"] if c["key"] == "deadline"]
            self.assertTrue(dl and dl[0]["match"], (lang, dl))

    def test_a_wrong_date_in_the_readback_is_caught(self):
        text = "12 sarees 1500 rupees each 1 Jan tak chahiye"
        res = self.draft(text)
        tampered = res["local_readback"].replace("1 जनवरी 2027", "11 जनवरी 2027")
        v = verify_terms(text, res["english_draft"], tampered, "hi")
        self.assertFalse(v["verified"])
        self.assertIn("deadline", [m["key"] for m in v["mismatches"]])
        self.assertIn("तारीख", v["spoken_warning"])

    def test_extract_terms_ignores_the_date_digits(self):
        t = extract_terms("1 Jan tak silk saree chahiye", "hi")
        self.assertIsNone(t["quantity"])
        self.assertEqual(t["deadline_iso"], "2027-01-01")
        t = extract_terms("Delivery By: 1 January 2027", "hi")
        self.assertIsNone(t["quantity"])

    def test_quotes_without_a_date_have_no_deadline_row(self):
        text = "50 pieces 15 dollars each 2 weeks"
        res = self.draft(text)
        v = verify_terms(text, res["english_draft"], res["local_readback"], "hi")
        self.assertNotIn("deadline", [c["key"] for c in v["checks"]])
        self.assertTrue(v["verified"])


class TestReceiptCoversDeliveryDate(unittest.TestCase):
    BASE = dict(product="Saree", quantity="12 sarees", price=1500, currency="INR", lead_time="As agreed", total="₹18,000")

    def test_old_fingerprints_are_unchanged_when_there_is_no_date(self):
        self.assertNotIn("delivery_by", canonical_order_terms(**self.BASE))
        self.assertNotIn("delivery_by", canonical_order_terms(**self.BASE, delivery_by=""))

    def test_changing_the_delivery_date_changes_the_fingerprint(self):
        a = compute_terms_fingerprint(canonical_order_terms(**self.BASE, delivery_by="1 January 2027"))
        b = compute_terms_fingerprint(canonical_order_terms(**self.BASE, delivery_by="11 January 2027"))
        c = compute_terms_fingerprint(canonical_order_terms(**self.BASE))
        self.assertEqual(len({a, b, c}), 3)


if __name__ == "__main__":
    unittest.main()
