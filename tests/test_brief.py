"""K2: reading a buyer brief and ranking the SAMPLE artisans.

Briefs in Hindi, English, Hinglish, Marathi and Gujarati; the forced-choice "per piece or total?" question;
deterministic ranking with reasons; capacity and deadline exclusion; nothing invented; the sample label is
always present; no contact fields; device isolation; and a page that cannot be used for XSS.
"""

import json
import os
import re
import sys
import tempfile
import types
import unittest
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

try:
    import httpx  # noqa: F401
except ImportError:
    sys.modules["httpx"] = types.ModuleType("httpx")

from app.brief import apply_basis_answer, budget_summary, buyer_message_en, match_artisans, parse_brief  # noqa: E402
from app.engine import translate_buyer_message  # noqa: E402

try:
    from fastapi.testclient import TestClient
    import app.main as main_mod

    HAS_FASTAPI = True
except ImportError:
    HAS_FASTAPI = False

TODAY = date(2026, 12, 11)
LATIN = re.compile(r"[A-Za-z]")
FORBIDDEN_KEYS = ("phone", "mobile", "whatsapp", "email", "contact", "address", "photo", "image", "picture", "upi", "bank")


def parse(text, lang="hi", **kw):
    return parse_brief(text, lang, today=TODAY, **kw)


def matches(text, **kw):
    r = parse(text, **kw)
    return match_artisans(r["brief"], r["entities"], TODAY)


def ids(result, key="matches"):
    return [m["artisan"]["id"] for m in result[key]]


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


class TestReadingABrief(PinnedToday):
    def test_hindi_brief(self):
        r = parse("मुझे 50 मधुबनी पेंटिंग चाहिए, A3 साइज़ में, बजट 40000 रुपये, 15 जनवरी तक, शादी के गिफ्ट के लिए")
        b = r["brief"]
        self.assertEqual(b["craft"]["key"], "madhubani")
        self.assertEqual(b["quantity"]["value"], 50)                 # not 3 (from A3), not 15 (from the date)
        self.assertEqual(b["size"]["key"], "A3")
        self.assertEqual((b["budget"]["value"], b["budget"]["currency"]), (40000.0, "INR"))
        self.assertEqual((b["deadline"]["kind"], b["deadline"]["iso"]), ("date", "2027-01-15"))
        self.assertEqual({u["key"] for u in b["use_cases"]}, {"gift", "wedding"})
        self.assertEqual(b["missing"], [])

    def test_english_brief_with_each(self):
        b = parse("I need 20 Sikki baskets, medium size, ₹500 each, by 20 January for corporate gifting")["brief"]
        self.assertEqual((b["craft"]["key"], b["quantity"]["value"], b["size"]["key"]), ("sikki", 20, "medium"))
        self.assertEqual((b["budget"]["value"], b["budget"]["basis"]), (500.0, "per_unit"))
        self.assertEqual(b["deadline"]["iso"], "2027-01-20")
        self.assertEqual({u["key"] for u in b["use_cases"]}, {"corporate", "gift"})
        self.assertFalse(b["needs_price_basis"])

    def test_hinglish_brief(self):
        b = parse("Mujhe 30 madhubani painting chahiye A3 size, budget 1500 rupees per piece, 20 jan tak")["brief"]
        self.assertEqual((b["craft"]["key"], b["quantity"]["value"], b["size"]["key"]), ("madhubani", 30, "A3"))
        self.assertEqual((b["budget"]["value"], b["budget"]["basis"]), (1500.0, "per_unit"))
        self.assertEqual(b["deadline"]["iso"], "2027-01-20")

    def test_marathi_and_gujarati_briefs(self):
        mr = parse("मला 25 मधुबनी चित्र हवीत, A4, बजेट 30 हजार, 20 डिसेंबर पर्यंत", "mr")["brief"]
        self.assertEqual((mr["craft"]["key"], mr["quantity"]["value"], mr["size"]["key"]), ("madhubani", 25, "A4"))
        self.assertEqual(mr["budget"]["value"], 30000.0)
        self.assertEqual(mr["deadline"]["iso"], "2026-12-20")
        gu = parse("અમારે 30 મધુબની પેઇન્ટિંગ જોઈએ છે, A3, બજેટ 25000 રૂપિયા, 10 જાન્યુઆરી સુધી", "gu")["brief"]
        self.assertEqual((gu["craft"]["key"], gu["quantity"]["value"], gu["size"]["key"]), ("madhubani", 30, "A3"))
        self.assertEqual(gu["budget"]["value"], 25000.0)
        self.assertEqual(gu["deadline"]["iso"], "2027-01-10")

    def test_total_budget_dimensions_and_a_duration_deadline(self):
        b = parse("100 Madhubani paintings 2x3 feet, total budget 2 lakh, within 3 weeks, for hotel decor")["brief"]
        self.assertEqual((b["quantity"]["value"], b["size"]["key"]), (100, "2x3ft"))
        self.assertEqual((b["budget"]["value"], b["budget"]["basis"]), (200000.0, "total"))
        self.assertEqual(b["deadline"]["kind"], "relative")
        self.assertEqual(b["deadline"]["iso"], (TODAY + timedelta(days=21)).isoformat())
        self.assertEqual({u["key"] for u in b["use_cases"]}, {"home_decor", "hotel"})

    def test_style_is_read_for_the_craft_it_belongs_to(self):
        b = parse("Kohbar style madhubani, 10 pieces, A2")["brief"]
        self.assertEqual((b["style"]["key"], b["size"]["key"], b["quantity"]["value"]), ("kohbar", "A2", 10))
        self.assertEqual(b["missing"], ["budget", "deadline"])

    def test_numbers_are_never_borrowed_from_the_wrong_field(self):
        b = parse("Madhubani A3 size, budget 800 rupees per piece, 15 jan tak, 12 pieces")["brief"]
        self.assertEqual(b["quantity"]["value"], 12)
        self.assertEqual(b["budget"]["value"], 800.0)
        self.assertEqual(b["size"]["key"], "A3")
        # a size word is only a size for the craft that uses it
        self.assertIsNone(parse("a large order of Madhubani paintings")["brief"]["size"])

    def test_nothing_is_invented_from_a_vague_brief(self):
        r = parse("something nice please")
        b = r["brief"]
        for field in ("craft", "style", "quantity", "size", "budget", "deadline"):
            self.assertIsNone(b[field], field)
        self.assertEqual(b["use_cases"], [])
        self.assertEqual(b["missing"], ["craft", "quantity", "size", "budget", "deadline"])
        self.assertEqual(r["confirm_choices"], [])

    def test_dollar_budget_is_kept_in_dollars(self):
        b = parse("20 Madhubani paintings A3, budget $30 each")["brief"]
        self.assertEqual((b["budget"]["value"], b["budget"]["currency"]), (30.0, "USD"))


class TestPriceBasisQuestion(PinnedToday):
    HINDI = "मुझे 50 मधुबनी पेंटिंग चाहिए, A3 साइज़ में, बजट 40000 रुपये, 15 जनवरी तक"

    def test_several_pieces_and_no_cue_is_a_question_not_a_guess(self):
        r = parse(self.HINDI)
        self.assertTrue(r["brief"]["needs_price_basis"])
        self.assertEqual(r["brief"]["budget"]["basis"], "unknown")
        choice = r["confirm_choices"][0]
        self.assertEqual(choice["kind"], "price_basis")
        self.assertEqual(choice["question_en"], "₹40,000 per piece, or total for 50 pieces?")   # the engine's own question
        self.assertEqual([o["value"] for o in choice["options"]], ["unit", "total"])

    def test_the_question_is_spoken_in_the_chosen_language(self):
        for lang in ("hi", "mr", "hr", "gu"):
            q = parse(self.HINDI, lang)["confirm_choices"][0]
            self.assertFalse(LATIN.search(q["spoken_question"]), (lang, q["spoken_question"]))
            for opt in q["options"]:
                self.assertFalse(LATIN.search(opt["label"]), (lang, opt["label"]))

    def test_answering_it_sets_the_basis(self):
        r = parse(self.HINDI)
        done = apply_basis_answer(r["entities"], "total")
        self.assertEqual((done["price_scope"], done["needs_price_basis"], done["price_basis_confirmed"]), ("total", False, True))
        again = parse(self.HINDI, price_basis="unit")
        self.assertEqual(again["brief"]["budget"]["basis"], "per_unit")
        self.assertEqual(again["confirm_choices"], [])

    def test_no_question_when_it_is_already_clear(self):
        self.assertEqual(parse("50 madhubani A3 budget 800 rupees each")["confirm_choices"], [])
        self.assertEqual(parse("50 madhubani A3 total budget 40000")["confirm_choices"], [])
        self.assertEqual(parse("1 madhubani A3 budget 4000")["confirm_choices"], [])          # one piece: total == per piece
        self.assertEqual(parse("madhubani A3 budget 4000")["confirm_choices"], [])            # no quantity to ask about

    def test_unanswered_basis_is_not_compared_with_prices(self):
        r = parse(self.HINDI)
        m = match_artisans(r["brief"], r["entities"], TODAY)
        codes = {x["code"] for e in m["matches"] for x in e["reasons"]}
        self.assertIn("budget_unknown", codes)
        self.assertFalse(codes & {"budget_in_range", "budget_above_range", "budget_below_range"})


class TestRanking(PinnedToday):
    A3 = "20 Madhubani paintings A3 size, budget 1500 rupees each, 15 jan tak"

    def test_deterministic_order_with_reasons(self):
        first, second = matches(self.A3), matches(self.A3)
        self.assertEqual(json.dumps(first, sort_keys=True), json.dumps(second, sort_keys=True))
        # all three fit at 100%; the tie is broken by budget headroom (Rukmini ₹600, Meera ₹500, Anju ₹300 above their lowest price)
        self.assertEqual(ids(first), ["sample-02", "sample-01", "sample-03"])
        self.assertEqual([m["rank"] for m in first["matches"]], [1, 2, 3])
        top = first["matches"][0]
        self.assertEqual(top["score_pct"], 100)
        self.assertTrue(all(r["text"] for r in top["reasons"]))
        codes = [r["code"] for r in top["reasons"]]
        self.assertEqual(codes, ["craft_match", "capacity_ok", "lead_ok", "budget_in_range"])
        self.assertIn("₹900-₹2,200", top["reasons"][-1]["text"])      # Rukmini's A3 range, in words a person can read
        self.assertIn("₹1,500", top["reasons"][-1]["text"])

    def test_style_changes_the_ranking_and_says_why(self):
        m = matches(self.A3 + ", Bharni style")
        self.assertEqual(ids(m), ["sample-01", "sample-03", "sample-02"])      # Meera and Anju tie at 100% (Meera has more budget headroom)
        self.assertEqual([e["score_pct"] for e in m["matches"]], [100, 100, 90])
        self.assertEqual(m["matches"][2]["reasons"][1]["code"], "style_missing")

    def test_budget_below_the_range_is_ranked_lower_not_hidden(self):
        m = matches("20 Madhubani paintings A3, budget 500 rupees each, 15 jan tak")
        self.assertEqual(len(m["matches"]), 3)
        for e in m["matches"]:
            self.assertEqual(e["reasons"][-1]["code"], "budget_below_range")
            self.assertEqual(e["score"], 75)             # craft 40 + capacity 20 + lead 15: no budget points
            self.assertEqual((e["max_score"], e["score_pct"]), (90, 83))

    def test_a_total_budget_is_normalised_per_piece(self):
        m = matches("20 Madhubani paintings A3, total budget 30000, 15 jan tak")
        self.assertEqual(m["criteria"]["budget_per_piece_inr"], 1500.0)
        self.assertEqual(ids(m), ["sample-02", "sample-01", "sample-03"])

    def test_capacity_excludes_and_explains(self):
        m = matches("50 Madhubani paintings A3 size, budget 1500 rupees each, 15 jan tak")
        self.assertEqual(ids(m), ["sample-03"])                           # only Anju (60 a month) can do 50
        by_id = {e["artisan"]["id"]: e for e in m["excluded"]}
        self.assertEqual(sorted(by_id), ["sample-01", "sample-02", "sample-04", "sample-05", "sample-06", "sample-07", "sample-08"])
        self.assertIn("Monthly capacity is 30 pieces, less than the 50 asked.", by_id["sample-01"]["excluded_because"])
        self.assertIn("Monthly capacity is 12 pieces, less than the 50 asked.", by_id["sample-04"]["excluded_because"])
        self.assertTrue(any("not Madhubani painting" in t for t in by_id["sample-05"]["excluded_because"]))

    def test_a_deadline_the_lead_time_cannot_meet_excludes_and_explains(self):
        m = matches("10 Madhubani paintings A3, budget 1500 each, 23 dec tak")      # 12 days away
        self.assertEqual(m["criteria"]["days_until_deadline"], 12)
        self.assertEqual(ids(m), ["sample-03"])                                       # Anju's usual lead is 10 days
        late = {e["artisan"]["id"]: e for e in m["excluded"]}
        self.assertTrue(any("2 days too long" in t for t in late["sample-01"]["excluded_because"]))   # Meera: 14 days
        self.assertTrue(any("9 days too long" in t for t in late["sample-02"]["excluded_because"]))   # Rukmini: 21 days
        self.assertTrue(any("16 days too long" in t for t in late["sample-04"]["excluded_because"]))  # Pushpa: 28 days

    def test_a_vague_deadline_excludes_nobody(self):
        m = matches("10 Madhubani paintings A3, budget 1500 each, next week")
        self.assertEqual(len(m["matches"]), 4)
        codes = {r["code"] for e in m["matches"] for r in e["reasons"]}
        self.assertIn("lead_unclear", codes)

    def test_sikki_brief_ranks_the_sikki_artisans(self):
        m = matches("40 Sikki baskets medium size ₹600 each by 20 January")
        self.assertEqual(ids(m), ["sample-05", "sample-06"])
        self.assertEqual(len(m["excluded"]), 6)             # four Madhubani artisans, one Pattachitra, one Banarasi

    def test_what_the_brief_does_not_say_is_not_scored_and_says_so(self):
        m = matches("Madhubani")
        self.assertEqual(len(m["matches"]), 4)
        codes = {r["code"] for r in m["matches"][0]["reasons"]}
        self.assertEqual(codes, {"craft_match", "capacity_unspecified", "lead_unspecified", "budget_unspecified"})
        self.assertEqual(m["matches"][0]["max_score"], 40)
        empty = matches("something nice please")
        self.assertEqual(len(empty["matches"]), 8)                      # nothing to filter on, nothing invented
        self.assertTrue(all(e["score"] == 0 and e["max_score"] == 0 for e in empty["matches"]))

    def test_an_artisan_without_a_range_for_the_size_is_not_priced(self):
        m = matches("10 Madhubani paintings 5x7 feet budget 1500 each 15 jan tak")
        self.assertIsNone(m["matches"][0]["artisan"]["price_range_for_size"])
        self.assertEqual(m["matches"][0]["reasons"][-1]["code"], "budget_no_range")
        self.assertIn("5 x 7 feet", m["matches"][0]["reasons"][-1]["text"])

    def test_dollar_budget_is_not_converted(self):
        m = matches("20 Madhubani paintings A3, budget $30 each, 15 jan tak")
        self.assertIsNone(m["criteria"]["budget_per_piece_inr"])
        self.assertIn("nothing is converted", m["criteria"]["budget_note"])


def fake(artisan_id, name, *, lo=1000, cap=30, lead=14, styles=("Bharni",)):
    """A sample artisan identical to the others except for the three things the tie-breakers look at."""
    return {
        "id": artisan_id, "name": name, "sample": True, "craft": "Madhubani painting", "styles": list(styles),
        "cluster": "Madhubani / Darbhanga, Bihar", "languages": ["hi"], "monthly_capacity": cap, "usual_lead_days": lead,
        "price_ranges_inr": {"A3": {"min": lo, "max": lo + 1500}}, "self_declared_ids": {},
    }


class TestTieBreakers(PinnedToday):
    BRIEF = "10 Madhubani paintings A3 size, budget 1500 rupees each, 15 jan tak"          # 35 days away

    def rank(self, artisans, text=BRIEF):
        r = parse(text)
        return match_artisans(r["brief"], r["entities"], TODAY, artisans=artisans)

    def order(self, artisans, text=BRIEF):
        return [e["artisan"]["id"] for e in self.rank(artisans, text)["matches"]]

    def test_a_three_way_tie_resolves_in_one_stable_order_whatever_order_the_data_comes_in(self):
        from app.refdata import load_sample_artisans
        data = load_sample_artisans()["artisans"]
        reference = ids(matches(TestRanking.A3))
        self.assertEqual(reference, ["sample-02", "sample-01", "sample-03"])
        r = parse(TestRanking.A3)
        for variant in (list(reversed(data)), data[2:] + data[:2], sorted(data, key=lambda a: a["name"])):
            got = match_artisans(r["brief"], r["entities"], TODAY, artisans=variant)
            self.assertEqual(ids(got), reference)
        first = matches(TestRanking.A3)
        self.assertEqual([e["score_pct"] for e in first["matches"]], [100, 100, 100])             # a genuine three-way tie
        self.assertEqual([e["tiebreak"]["budget_headroom"] for e in first["matches"]], [600.0, 500.0, 300.0])
        self.assertEqual([e["tiebreak"]["lead_margin_days"] for e in first["matches"]], [14, 21, 25])
        self.assertEqual([e["tiebreak"]["capacity_headroom"] for e in first["matches"]], [0, 10, 40])

    def test_budget_headroom_decides_first(self):
        a = [fake("a", "Asha", lo=1000), fake("b", "Bina", lo=800), fake("c", "Chitra", lo=1200)]
        self.assertEqual(self.order(a), ["b", "a", "c"])
        why = self.rank(a)["why_first"]
        self.assertEqual((why["code"], why["artisan_name"]), ("tie_budget", "Bina"))
        self.assertEqual((why["params"]["margin"], why["params"]["other_margin"]), ("₹700", "₹500"))

    def test_then_lead_time_margin_against_the_deadline(self):
        a = [fake("a", "Asha", lead=20), fake("b", "Bina", lead=10), fake("c", "Chitra", lead=30)]
        self.assertEqual(self.order(a), ["b", "a", "c"])
        why = self.rank(a)["why_first"]
        self.assertEqual((why["code"], why["params"]["margin"], why["params"]["other_margin"]), ("tie_lead", "25", "15"))

    def test_then_capacity_headroom(self):
        a = [fake("a", "Asha", cap=30), fake("b", "Bina", cap=80), fake("c", "Chitra", cap=12)]
        self.assertEqual(self.order(a), ["b", "a", "c"])
        why = self.rank(a)["why_first"]
        self.assertEqual((why["code"], why["params"]["margin"], why["params"]["other_margin"]), ("tie_capacity", "70", "20"))

    def test_without_a_firm_deadline_the_shorter_usual_lead_time_decides(self):
        a = [fake("a", "Asha", lead=20), fake("b", "Bina", lead=9), fake("c", "Chitra", lead=15)]
        text = "10 Madhubani paintings A3 size, budget 1500 rupees each"
        self.assertEqual(self.order(a, text), ["b", "c", "a"])
        why = self.rank(a, text)["why_first"]
        self.assertEqual((why["code"], why["params"]["lead"], why["params"]["other_lead"]), ("tie_lead_days", 9, 15))
        self.assertTrue(all(e["tiebreak"]["lead_margin_days"] is None for e in self.rank(a, text)["matches"]))

    def test_when_nothing_separates_them_the_id_decides_and_the_sentence_says_so(self):
        a = [fake("c", "Chitra"), fake("a", "Asha"), fake("b", "Bina")]
        self.assertEqual(self.order(a), ["a", "b", "c"])
        why = self.rank(a)["why_first"]
        self.assertEqual((why["code"], why["params"]["tied"]), ("tie_order", ["Bina", "Chitra"]))
        self.assertIn("fixed list order decides", why["text"]["en"])

    def test_the_score_always_wins_over_every_tie_breaker(self):
        # Chitra has by far the most headroom, but she does not list Bharni style, so she is not tied: she is behind.
        a = [fake("a", "Asha", lo=1200), fake("b", "Bina", lo=1100), fake("c", "Chitra", lo=100, cap=500, lead=3, styles=("Kohbar",))]
        m = self.rank(a, self.BRIEF + ", Bharni style")
        self.assertEqual([e["artisan"]["id"] for e in m["matches"]], ["b", "a", "c"])
        self.assertEqual([e["score_pct"] for e in m["matches"]], [100, 100, 90])
        self.assertEqual(m["why_first"]["code"], "tie_budget")

    def test_tie_breakers_do_not_change_any_score(self):
        for e in matches(TestRanking.A3)["matches"]:
            self.assertEqual(sum(1 for _ in e["reasons"]), 4)
            self.assertEqual((e["score"], e["max_score"]), (90, 90))
            self.assertEqual(set(e["tiebreak"]), {"budget_headroom", "lead_margin_days", "capacity_headroom"})

    def test_a_clear_winner_is_explained_by_the_score_not_by_a_tie_breaker(self):
        m = matches(TestRanking.A3 + ", Godna style")        # only Rukmini lists Godna among the artisans that fit
        self.assertEqual(ids(m)[0], "sample-02")
        self.assertEqual(m["why_first"]["code"], "score_lead")
        self.assertEqual((m["why_first"]["params"]["pct"], m["why_first"]["params"]["next_pct"]), (100, 90))
        self.assertIn("100%", m["why_first"]["text"]["en"])
        self.assertIn("90%", m["why_first"]["text"]["en"])

    def test_a_single_match_and_no_match(self):
        one = matches("50 Madhubani paintings A3 size, budget 1500 rupees each, 15 jan tak")
        self.assertEqual((ids(one), one["why_first"]["code"]), (["sample-03"], "only_match"))
        none = matches("500 Madhubani paintings A3 15 jan tak")
        self.assertEqual(none["matches"], [])
        self.assertIsNone(none["why_first"])

    def test_the_sentence_exists_in_every_language_fully_filled_in(self):
        why = matches(TestRanking.A3)["why_first"]
        self.assertEqual(set(why["text"]), {"en", "hi", "mr", "hr", "gu"})
        for lang, sentence in why["text"].items():
            self.assertNotRegex(sentence, r"[{}]", (lang, sentence))
            self.assertIn("Rukmini", sentence)
            self.assertIn("₹600", sentence)
            self.assertIn("100%", sentence)
        self.assertRegex(why["text"]["hi"], r"[\u0900-\u097F]")
        self.assertRegex(why["text"]["gu"], r"[\u0A80-\u0AFF]")
        self.assertIn("और", why["text"]["hi"])                    # "Meera और Anju": the joiner is in the reader's language
        self.assertIn("અને", why["text"]["gu"])

    def test_an_artisan_who_does_not_fit_gets_a_one_line_reason_in_every_language(self):
        m = matches("20 Madhubani paintings A3 size, budget 1500 rupees each, 23 dec tak")       # 12 days away
        by = {e["artisan"]["id"]: e for e in m["excluded"]}
        self.assertEqual(set(by), {"sample-01", "sample-02", "sample-04", "sample-05", "sample-06", "sample-07", "sample-08"})
        self.assertEqual(by["sample-02"]["excluded_line"]["en"], "Not a fit: usual lead time 21 days is 9 days too long for your deadline.")
        self.assertEqual(by["sample-04"]["excluded_line"]["en"],
                         "Not a fit: monthly capacity is 12 pieces, below the 20 asked; usual lead time 28 days is 16 days too long for your deadline.")
        self.assertEqual(by["sample-05"]["excluded_line"]["en"], "Not a fit: makes Sikki craft, not Madhubani painting.")
        for entry in m["excluded"]:
            line = entry["excluded_line"]
            self.assertEqual(set(line), {"en", "hi", "mr", "hr", "gu"})
            for lang, text in line.items():
                self.assertTrue(text and "{" not in text, (entry["artisan"]["id"], lang, text))
                self.assertEqual(text.count("\n"), 0)                          # one line
        self.assertTrue(by["sample-04"]["excluded_line"]["hi"].startswith("मेल नहीं: "))
        self.assertTrue(by["sample-04"]["excluded_line"]["hi"].endswith("।"))
        self.assertTrue(by["sample-04"]["excluded_line"]["gu"].startswith("મેળ ખાતા નથી: "))


class TestSampleLabelAndNoPersonalData(PinnedToday):
    def test_label_is_always_present_even_when_nothing_matches(self):
        for text in ("20 Madhubani paintings A3 budget 1500 each 15 jan tak", "something nice please",
                     "500 Madhubani paintings A3 15 jan tak", "5 Sikki baskets small"):
            m = matches(text)
            self.assertEqual(m["label"], "SAMPLE DATA")
            self.assertIs(m["sample_data"], True)
            self.assertIn("FICTIONAL", m["notice"])
            for e in m["matches"] + m["excluded"]:
                self.assertIs(e["sample"], True)
                self.assertIs(e["artisan"]["sample"], True)

    def test_no_contact_fields_or_the_word_verified_leave_the_server(self):
        dump = json.dumps(matches("20 Madhubani paintings A3 budget 1500 each 15 jan tak"))
        low = dump.lower()
        for bad in FORBIDDEN_KEYS:
            self.assertNotIn(f'"{bad}', low)
        self.assertNotRegex(dump, r"\d{8,}")
        self.assertNotIn("@", dump)
        stripped = low.replace("has not been verified", "").replace("not verified", "").replace("never verified", "")
        self.assertNotIn("verified", stripped)
        self.assertIn("self-declared", low)

    def test_ids_are_shown_as_self_declared(self):
        top = matches("20 Madhubani paintings A3 budget 1500 each 15 jan tak")["matches"][0]["artisan"]
        self.assertTrue(top["declared_ids"])
        self.assertTrue(all(label.endswith("(self-declared)") for label in top["declared_ids"]))
        self.assertEqual(top["ids_note"], "self-declared by the artisan; not verified")


class TestBuyerMessage(PinnedToday):
    def test_the_english_restatement_only_uses_what_was_read(self):
        b = parse("मुझे 50 मधुबनी पेंटिंग चाहिए, A3 साइज़ में, बजट 40000 रुपये कुल, 15 जनवरी तक, शादी के गिफ्ट के लिए")["brief"]
        text = buyer_message_en(b)
        self.assertIn("50 pieces of Madhubani painting", text)
        self.assertIn("A3", text)
        self.assertIn("Our budget is ₹40000 in total for all 50 pieces.", text)
        self.assertNotIn("per piece", text)                                      # a "per piece" cue would override a total budget
        self.assertIn("by 15 January 2027", text)
        bare = buyer_message_en(parse("Madhubani")["brief"])
        self.assertNotIn("budget", bare.lower())
        self.assertNotIn("delivery", bare.lower())

    def test_the_artisan_is_told_per_piece_or_total_and_never_the_wrong_one(self):
        import asyncio

        def said(text, lang):
            msg = buyer_message_en(parse(text)["brief"])
            return asyncio.run(translate_buyer_message(msg, lang))["translated_text"]

        per_piece = "20 Madhubani paintings A3 size, budget 1500 rupees each, 15 jan tak"
        total = "20 Madhubani paintings A3 size, total budget 30000, 15 jan tak"
        self.assertIn("प्रति पीस 1500 रुपये", said(per_piece, "hi"))
        self.assertIn("प्रति नग 1500 रुपये", said(per_piece, "mr"))
        self.assertIn("પ્રતિ નંગ 1500 રૂપિયા", said(per_piece, "gu"))
        self.assertIn("पूरे ऑर्डर के लिए 30000 रुपये", said(total, "hi"))
        self.assertIn("संपूर्ण ऑर्डरसाठी 30000 रुपये", said(total, "mr"))
        self.assertNotIn("प्रति पीस", said(total, "hi"))
        # the old wording is untouched for a buyer who did not say per piece
        old = asyncio.run(translate_buyer_message("Hi, I can pay 800 rupees for 50 pieces, delivery in 2 weeks", "hi"))["translated_text"]
        self.assertIn("ऑर्डर के लिए 800 रुपये", old)

    def test_budget_is_stated_both_ways_only_when_the_basis_is_known(self):
        each = parse("20 Madhubani paintings A3 budget 1500 rupees each")
        self.assertEqual(budget_summary(each["brief"], each["entities"]),
                         {"currency": "INR", "symbol": "₹", "basis": "per_unit", "per_piece": 1500.0, "total": 30000.0, "quantity": 20})
        tot = parse("20 Madhubani paintings A3 total budget 30000")
        self.assertEqual((budget_summary(tot["brief"], tot["entities"])["per_piece"], budget_summary(tot["brief"], tot["entities"])["total"]), (1500.0, 30000.0))
        unknown = parse("20 Madhubani paintings A3 budget 30000")
        self.assertIsNone(budget_summary(unknown["brief"], unknown["entities"]))
        self.assertIsNone(budget_summary(parse("Madhubani")["brief"], {}))


@unittest.skipUnless(HAS_FASTAPI, "fastapi/testclient not installed")
class TestAPI(PinnedToday):
    HINDI = "मुझे 50 मधुबनी पेंटिंग चाहिए, A3 साइज़ में, बजट 40000 रुपये, 15 जनवरी तक, शादी के गिफ्ट के लिए"

    def setUp(self):
        super().setUp()
        self.tmp = tempfile.TemporaryDirectory()
        main_mod.DB_PATH = Path(self.tmp.name) / "test.db"
        main_mod._rate_buckets.clear()
        main_mod.init_db()
        self.client = TestClient(main_mod.app)
        self.h = {"X-Device-Id": "buyer-dev-1"}
        self.other = {"X-Device-Id": "buyer-dev-2"}

    def tearDown(self):
        main_mod._rate_buckets.clear()
        self.tmp.cleanup()
        super().tearDown()

    def post(self, path, headers=None, expect=200, **body):
        r = self.client.post(path, headers=headers or self.h, json=body)
        self.assertEqual(r.status_code, expect, r.text)
        return r.json()

    def get(self, path, headers=None, expect=200, **params):
        r = self.client.get(path, headers=headers or self.h, params=params)
        self.assertEqual(r.status_code, expect, r.text)
        return r.json()

    def test_brief_question_answer_and_match(self):
        d = self.post("/api/brief", text=self.HINDI, lang="hi")
        self.assertEqual(d["label"], "SAMPLE DATA")
        self.assertTrue(d["brief_id"])
        self.assertEqual(d["brief"]["budget"]["basis"], "unknown")
        self.assertEqual(d["confirm_choices"][0]["question_en"], "₹40,000 per piece, or total for 50 pieces?")
        self.assertIn("50 pieces of Madhubani painting", d["buyer_message_en"])
        before = self.get("/api/match", brief_id=d["brief_id"])
        self.assertEqual(before["label"], "SAMPLE DATA")
        self.assertNotIn("budget_in_range", json.dumps(before))                     # not compared until answered
        r = self.post(f"/api/briefs/{d['brief_id']}/resolve-choice", chosen_option="total", lang="hi")
        self.assertEqual(r["confirm_choices"], [])
        self.assertEqual(r["brief"]["budget"]["basis"], "total")
        after = self.get("/api/match", brief_id=d["brief_id"])
        self.assertEqual(after["criteria"]["budget_per_piece_inr"], 800.0)
        self.assertEqual(ids(after), ["sample-03"])                                  # 50 pieces: only Anju has the capacity
        again = self.get(f"/api/briefs/{d['brief_id']}")
        self.assertEqual(again["brief"]["budget"]["basis"], "total")

    def test_other_devices_cannot_see_or_change_a_brief(self):
        d = self.post("/api/brief", text=self.HINDI)
        bid = d["brief_id"]
        self.get(f"/api/briefs/{bid}", headers=self.other, expect=404)
        self.get("/api/match", headers=self.other, expect=404, brief_id=bid)
        self.post(f"/api/briefs/{bid}/resolve-choice", headers=self.other, expect=404, chosen_option="unit")
        self.assertEqual(self.get(f"/api/briefs/{bid}")["brief"]["budget"]["basis"], "unknown")   # untouched

    def test_errors(self):
        self.get("/api/briefs/99999", expect=404)
        self.get("/api/match", expect=404, brief_id=99999)
        self.get("/api/match", expect=422)
        self.post("/api/brief", expect=422, text="")
        self.post("/api/brief", expect=422, text="x" * 2001)
        r = self.client.post("/api/brief", json={"text": self.HINDI})                 # no device id
        self.assertEqual(r.status_code, 400)
        d = self.post("/api/brief", text=self.HINDI)
        self.post(f"/api/briefs/{d['brief_id']}/resolve-choice", expect=422, chosen_option="maybe")

    def test_brief_text_is_data_never_markup(self):
        evil = '<script>alert(1)</script><img src=x onerror=alert(2)> 50 Madhubani paintings A3'
        d = self.post("/api/brief", text=evil)
        self.assertEqual(d["text"], evil)                                             # stored verbatim, as data
        self.assertEqual(d["brief"]["quantity"]["value"], 50)
        r = self.client.get(f"/api/briefs/{d['brief_id']}", headers=self.h)
        self.assertTrue(r.headers["content-type"].startswith("application/json"))
        page = self.client.get("/sourcing")
        self.assertNotIn("alert(1)", page.text)

    def test_the_api_returns_the_tie_breakers_the_sentence_and_the_exclusion_lines(self):
        d = self.post("/api/brief", text="20 Madhubani paintings A3 size, budget 1500 rupees each, 15 jan tak")
        m = self.get("/api/match", brief_id=d["brief_id"])
        self.assertEqual([e["artisan"]["id"] for e in m["matches"]], ["sample-02", "sample-01", "sample-03"])
        self.assertEqual(m["why_first"]["code"], "tie_budget")
        self.assertIn("Rukmini is first", m["why_first"]["text"]["en"])
        self.assertTrue(all("tiebreak" in e for e in m["matches"]))
        self.assertTrue(all(e["excluded_line"]["en"].startswith("Not a fit: ") for e in m["excluded"]))
        self.assertEqual(m["label"], "SAMPLE DATA")

    def test_zero_key_boot_and_the_page(self):
        page = self.client.get("/sourcing")
        self.assertEqual(page.status_code, 200)
        self.assertTrue(page.headers["content-type"].startswith("text/html"))
        for needle in ("SAMPLE DATA", "Understand brief", "briefText", "micBtn", "srcChoiceCard", "matchTable", "/static/sourcing.js"):
            self.assertIn(needle, page.text)
        self.assertNotRegex(page.text, r"\son(?:click|load|error)\s*=")                # no inline handlers

    def test_the_page_script_never_writes_html(self):
        js = (ROOT / "static" / "sourcing.js").read_text(encoding="utf-8")
        for banned in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function"):
            self.assertNotIn(banned, js, banned)


if __name__ == "__main__":
    unittest.main()
