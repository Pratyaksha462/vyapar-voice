"""Price basis (J3): is "₹40,000" per piece, or the total for 3 sarees? Ask, never silently guess.

Covers the cue lexicon (hi / hinglish / mr / gu / en), the "rate of ONE piece" quantity bug, the explicit
read-back wording, the forced-choice question through /api/resolve-choice, the locked send gate, and the
dataset targets (wrong-total <= 2%, silent-guess <= 2%).
"""

import asyncio
import os
import re
import subprocess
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

from app.basis import BASIS_PACKS, price_basis_cue, spoken_basis_choice, strip_app_derived  # noqa: E402
from app.confusables import apply_chosen_term, find_confirm_choices  # noqa: E402
from app.engine import (  # noqa: E402
    SUPPORTED_LANGS,
    apply_voice_edit,
    build_price_basis_choice,
    generate_b2b_draft,
    render_readback,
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


class TestCueLexicon(unittest.TestCase):
    def test_per_unit_cues(self):
        for text in (
            "3 sarees at 800 each", "3 pieces, 800 per piece", "3 साड़ी प्रति पीस 800", "3 साड़ी हर पीस 800",
            "3 साड़ी हर एक 800", "3 साड्या प्रत्येकी 800", "3 સાડી દરેક 800", "3 સાડી દરેકનો ભાવ 800",
            "3 sarees har piece 800", "3 saree prati piece 800",
        ):
            self.assertEqual(price_basis_cue(text), "unit", text)

    def test_total_cues(self):
        for text in (
            "3 sarees total price 40000", "3 sarees for a total of 40000", "3 sarees altogether 40000", "3 sarees in all 40000",
            "3 साड़ी का टोटल प्राइस 40000", "3 साड़ी के कुल 40000", "कुल मिलाकर 40000 में 3 साड़ी", "3 साड़ी सबका 40000", "3 साड़ी सब मिलाकर 40000",
            "3 साड्या एकूण 40000", "3 સાડી કુલ ભાવ 40000", "3 ke kul 40000", "3 ka total price 40000",
        ):
            self.assertEqual(price_basis_cue(text), "total", text)

    def test_no_cue_means_ask(self):
        for text in ("3 sarees 40000", "3 sarees for 40000", "3 साड़ी 40000", "3 साड़ी का 40000", "3 साड्या 40000", "3 સાડી 40000"):
            self.assertIsNone(price_basis_cue(text), text)

    def test_total_or_per_words_that_are_not_about_the_price(self):
        self.assertIsNone(price_basis_cue("कुल 5 साड़ियां 800"))          # a total QUANTITY
        self.assertIsNone(price_basis_cue("total 12 sarees 800"))
        self.assertIsNone(price_basis_cue("हर 2 हफ्ते डिलीवरी 3 साड़ी 800"))  # "every 2 weeks"

    def test_a_per_unit_cue_beats_a_total_cue(self):
        self.assertEqual(price_basis_cue("कुल 5 साड़ी, हर पीस 800"), "unit")

    def test_spoken_answers(self):
        for said, want in (("per piece", "unit"), ("प्रति पीस", "unit"), ("हर एक", "unit"), ("દરેક", "unit"),
                           ("total", "total"), ("कुल", "total"), ("एकूण", "total"), ("કુલ", "total"),
                           ("hmm", None), ("total per piece", None)):
            self.assertEqual(spoken_basis_choice(said), want, said)


class TestQuantityBugRateOfOnePiece(unittest.TestCase):
    def test_the_cases_from_the_bug_report(self):
        for text, qty, price in (
            ("एक पीस का दाम 800, आठ साड़ियां", "8 sarees", "₹800"),
            ("ek piece ka rate ₹500, 2 sarees", "2 sarees", "₹500"),
            ("एक पीस का दाम पंद्रह हज़ार रुपये, चार साड़ियां, 2 हफ्ते में डिलीवरी", "4 sarees", "₹15000"),
            ("ek piece ka rate ₹5,000, chaar sarees, 30 din", "4 sarees", "₹5000"),
            ("एका पीसचा दर 800 रुपये, 6 साड्या", "6 sarees", "₹800"),
            ("એક પીસનો રેટ 800 રૂપિયા, 5 સાડી", "5 sarees", "₹800"),
        ):
            e = draft(text)["entities"]
            self.assertEqual(e["quantity"], qty, text)
            self.assertEqual(e["price"], price, text)
            self.assertEqual(e["price_basis"], "per_unit", text)
            self.assertFalse(e["needs_price_basis"], text)  # a rate phrase IS a per-unit cue

    def test_totals_follow_from_the_right_quantity(self):
        self.assertEqual(draft("एक पीस का दाम 800, आठ साड़ियां")["entities"]["formatted_total"], "₹6,400")
        self.assertEqual(draft("ek piece ka rate ₹500, 2 sarees")["entities"]["formatted_total"], "₹1,000")

    def test_a_genuine_quantity_of_one_is_still_a_quantity(self):
        e = draft("1 saree 800 rupees")["entities"]
        self.assertEqual(e["quantity"], "1 saree")
        self.assertFalse(e["needs_price_basis"])  # quantity 1: per piece == total


class TestPendingState(unittest.TestCase):
    def test_flag_and_no_made_up_total(self):
        res = draft("3 sarees 40000 rupees", "hi")
        e = res["entities"]
        self.assertTrue(e["needs_price_basis"])
        self.assertEqual(e["price_basis"], "unknown")
        self.assertIsNone(res["order_total"])
        self.assertNotIn("formatted_total", e)
        self.assertIn("per piece or total: to be confirmed", res["english_draft"])
        self.assertNotIn("Estimated Order Total", res["english_draft"])
        self.assertNotIn("Unit Price", res["english_draft"])
        self.assertIn("Price basis unclear", res["confidence_warning"])

    def test_readback_says_it_is_undecided_instead_of_claiming_per_piece(self):
        text = draft("3 साड़ी 40000 रुपये", "hi")["local_readback"]
        self.assertIn("प्रति पीस है या कुल, यह अभी तय करना है", text)
        self.assertNotIn("कुल ऑर्डर कीमत", text)

    def test_quantity_one_never_asks(self):
        self.assertFalse(draft("1 saree 40000 rupees")["entities"]["needs_price_basis"])

    def test_no_price_no_question(self):
        self.assertFalse(draft("3 sarees 2 weeks")["entities"]["needs_price_basis"])


class TestExplicitReadback(unittest.TestCase):
    def test_per_piece_states_the_unit_price_and_that_the_total_was_calculated(self):
        text = draft("3 साड़ी हर पीस 40000 रुपये", "hi")["local_readback"]
        self.assertIn("कीमत 40000 रुपये प्रति पीस है", text)
        self.assertIn("कुल ऑर्डर कीमत 120000 रुपये है", text)
        self.assertIn("कुल राशि ऐप ने गिनकर निकाली है", text)

    def test_total_states_the_total_for_n_and_that_the_per_piece_was_calculated(self):
        res = draft("3 साड़ी का टोटल प्राइस 40000 रुपये", "hi")
        text = res["local_readback"]
        self.assertIn("कुल ऑर्डर कीमत 40000 रुपये", text)          # (existing wording kept)
        self.assertNotIn("प्रति पीस", text)                          # (existing test relies on this)
        self.assertIn("यह 3 साड़ियाँ के लिए कुल राशि है", text)
        self.assertIn("1 साड़ी के लगभग 13333 रुपये बैठता है, यह ऐप ने गिनकर निकाला है", text)
        self.assertNotIn("per piece", res["english_draft"])

    def test_marathi_and_gujarati(self):
        mr = draft("3 साड्या प्रत्येकी 40000 रुपये", "mr")["local_readback"]
        self.assertIn("प्रति नग आहे", mr)
        self.assertIn("एकूण रक्कम ॲपने मोजून काढली आहे", mr)
        gu = draft("3 સાડી કુલ ભાવ 40000 રૂપિયા", "gu")["local_readback"]
        self.assertIn("આ 3 સાડીઓ માટેની કુલ રકમ છે", gu)
        self.assertIn("એપે ગણતરી કરીને કાઢ્યું છે", gu)

    def test_all_languages_well_formed_and_native_only(self):
        for lang in SUPPORTED_LANGS:
            for text in ("3 sarees at 800 each", "3 sarees total price 800", "3 sarees 800 rupees"):
                spoken = draft(text, lang)["local_readback"]
                self.assertFalse(_LATIN.search(spoken), (lang, text, spoken))
        for lang, pack in BASIS_PACKS.items():
            for key, tpl in pack.items():
                tpl.format(price="1", qty="2", one="3")  # must not raise
                self.assertFalse(_LATIN.search(re.sub(r"\{\w+\}", "", tpl)), (lang, key))

    def test_language_switch_keeps_the_basis(self):
        ent = draft("3 sarees total price 40000", "hi")["entities"]
        self.assertIn("ही 3 साड्या साठीची एकूण रक्कम आहे", render_readback(ent, "mr"))
        pending = draft("3 sarees 40000", "hi")["entities"]
        self.assertIn("कुल", render_readback(pending, "hi"))
        self.assertNotIn("प्रति पीस है। ", render_readback(pending, "hi"))


class TestVerificationIgnoresWhatTheAppCalculated(unittest.TestCase):
    def test_total_quote_verifies_with_a_raw_verify_call(self):
        # The derived "about 13333 for one saree" must never be read as the artisan's unit price.
        for lang in SUPPORTED_LANGS:
            res = draft("3 sarees total price 40000", lang)
            v = verify_terms("3 sarees total price 40000", res["english_draft"], res["local_readback"], lang)
            self.assertTrue(v["verified"], (lang, v["summary"], v["checks"]))

    def test_per_piece_quote_verifies(self):
        for lang in SUPPORTED_LANGS:
            res = draft("3 sarees 40000 each", lang)
            v = verify_terms("3 sarees 40000 each", res["english_draft"], res["local_readback"], lang)
            self.assertTrue(v["verified"], (lang, v["summary"]))

    def test_the_pending_state_verifies_too(self):
        res = draft("3 sarees 40000 rupees", "hi")
        v = verify_terms("3 sarees 40000 rupees", res["english_draft"], res["local_readback"], "hi")
        self.assertTrue(v["verified"], v["summary"])

    def test_strip_app_derived_only_removes_the_calculated_sentences(self):
        text = "कीमत 40000 रुपये है। 1 साड़ी के लगभग 13333 रुपये बैठता है, यह ऐप ने गिनकर निकाला है। दो हफ्ते लगेंगे।"
        out = strip_app_derived(text)
        self.assertNotIn("13333", out)
        self.assertIn("40000", out)
        self.assertIn("दो हफ्ते", out)


class TestEditsKeepTheBasis(unittest.TestCase):
    def test_changing_only_the_number_keeps_a_total_a_total(self):
        first = draft("3 sarees total price 40000")
        edited = _run(apply_voice_edit("price 45000 kar do", first["entities"], first["english_draft"], "hi"))
        self.assertEqual(edited["entities"]["price"], "₹45000")
        self.assertEqual(edited["entities"]["price_scope"], "total")
        self.assertFalse(edited["entities"]["needs_price_basis"])
        self.assertEqual(edited["entities"]["formatted_total"], "₹45,000")

    def test_an_edit_that_states_the_basis_changes_it(self):
        first = draft("3 sarees total price 40000")
        edited = _run(apply_voice_edit("1000 rupees each", first["entities"], first["english_draft"], "hi"))
        self.assertEqual(edited["entities"]["price_scope"], "unit")
        self.assertEqual(edited["entities"]["formatted_total"], "₹3,000")

    def test_raising_the_quantity_above_one_asks(self):
        first = draft("1 saree 800 rupees")
        edited = _run(apply_voice_edit("quantity 5 pieces", first["entities"], first["english_draft"], "hi"))
        self.assertTrue(edited["entities"]["needs_price_basis"])

    def test_a_pending_quote_can_be_settled_by_an_edit_that_says_it(self):
        first = draft("3 sarees 40000 rupees")
        edited = _run(apply_voice_edit("40000 rupees per piece", first["entities"], first["english_draft"], "hi"))
        self.assertFalse(edited["entities"]["needs_price_basis"])
        self.assertEqual(edited["entities"]["formatted_total"], "₹1,20,000")


class TestForcedChoiceSelection(unittest.TestCase):
    def test_choice_shape_and_english_hint(self):
        res = draft("3 sarees 40000 rupees")
        choices = find_confirm_choices(res, "hi", careful_mode=False, ask_price_basis=True)
        self.assertEqual(len(choices), 1)
        c = choices[0]
        self.assertEqual((c["term"], c["kind"]), ("price_basis", "price_basis"))
        self.assertEqual(c["question_en"], "₹40,000 per piece, or total for 3 sarees?")
        self.assertEqual([o["value"] for o in c["options"]], ["unit", "total"])
        self.assertIn("प्रति पीस", c["options"][0]["label"])
        self.assertEqual(c["options"][1]["label_en"], "₹40,000 total for 3 sarees")

    def test_library_default_is_unchanged(self):
        res = draft("3 sarees 40000 rupees")
        self.assertEqual(find_confirm_choices(res, "hi", careful_mode=True), [])

    def test_twin_question_comes_first_then_the_basis(self):
        res = draft("50 pieces 15 dollars 2 weeks")
        first = find_confirm_choices(res, "hi", careful_mode=True, ask_price_basis=True)
        self.assertEqual(first[0]["term"], "unit_price")
        fixed = apply_chosen_term(res["entities"], "unit_price", 50)
        res2 = _run(generate_b2b_draft("x", "hi")) if False else None
        from app.engine import regenerate_draft_from_entities
        regen = regenerate_draft_from_entities(fixed, "50 pieces 50 dollars", "hi")
        second = find_confirm_choices(regen, "hi", careful_mode=False, ask_price_basis=True)
        self.assertEqual(second[0]["term"], "price_basis")

    def test_no_question_when_a_cue_was_given_or_it_is_answered(self):
        cued = draft("3 sarees 40000 each")
        self.assertEqual(find_confirm_choices(cued, "hi", careful_mode=False, ask_price_basis=True), [])
        ent = apply_chosen_term(draft("3 sarees 40000")["entities"], "price_basis", 0, "total")
        self.assertTrue(ent["price_basis_confirmed"])
        self.assertEqual(ent["price_scope"], "total")
        self.assertIsNone(build_price_basis_choice(ent, "hi"))

    def test_options_are_native_in_every_language(self):
        for lang in SUPPORTED_LANGS:
            c = build_price_basis_choice(draft("3 sarees 40000 rupees", lang)["entities"], lang)
            self.assertFalse(_LATIN.search(c["spoken_question"]), (lang, c["spoken_question"]))
            for opt in c["options"]:
                self.assertFalse(_LATIN.search(opt["label"]), (lang, opt["label"]))


@unittest.skipUnless(HAS_FASTAPI, "fastapi/testclient not installed")
class TestAPIFlow(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        main_mod.DB_PATH = Path(self.tmp.name) / "test.db"
        main_mod._rate_buckets.clear()
        main_mod.init_db()
        self.client = TestClient(main_mod.app)
        self.h = {"X-Device-Id": "price-basis-dev"}

    def tearDown(self):
        main_mod._rate_buckets.clear()
        self.tmp.cleanup()

    def post(self, path, **body):
        r = self.client.post(path, headers=self.h, json=body)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def resolve(self, d, option=None, term="price_basis", value=0):
        return self.post("/api/resolve-choice", draft_id=d["draft_id"], entities=d["entities"], chosen_term=term,
                         chosen_value=value, chosen_option=option, lang="hi", deal_id=d.get("deal_id"))

    def test_ask_then_resolve_as_total(self):
        d = self.post("/api/draft", transcript="3 साड़ी 40000 रुपये", lang="hi")
        self.assertTrue(d["entities"]["needs_price_basis"])
        self.assertEqual(len(d["confirm_choices"]), 1)               # send gate stays locked while this is non-empty
        self.assertEqual(d["confirm_choices"][0]["question_en"], "₹40,000 per piece, or total for 3 sarees?")
        self.assertIsNone(d["order_total"])
        self.assertTrue(d["verification"]["verified"])
        r = self.resolve(d, "total")
        self.assertEqual(r["confirm_choices"], [])
        self.assertEqual(r["entities"]["price_scope"], "total")
        self.assertEqual(r["order_total"]["formatted_total"], "₹40,000")
        self.assertIn("total price of ₹40,000", r["english_draft"])
        self.assertIn("कुल ऑर्डर कीमत 40000 रुपये", r["local_readback"])
        self.assertIn("ऐप ने गिनकर निकाला है", r["local_readback"])
        self.assertTrue(r["verification"]["verified"], r["verification"])

    def test_resolve_as_per_piece_recomputes_everything(self):
        d = self.post("/api/draft", transcript="3 साड़ी 40000 रुपये", lang="hi")
        r = self.resolve(d, "unit")
        self.assertEqual(r["confirm_choices"], [])
        self.assertEqual(r["order_total"]["formatted_total"], "₹1,20,000")
        self.assertIn("₹40000 per piece", r["english_draft"])
        self.assertIn("कीमत 40000 रुपये प्रति पीस है", r["local_readback"])
        self.assertTrue(r["verification"]["verified"])

    def test_the_price_sanity_check_waits_for_the_answer_then_runs(self):
        for _ in range(3):  # history: three confirmed per-piece quotes around ₹800
            h = self.post("/api/draft", transcript="silk saree 3 pieces 800 rupees each 2 weeks", lang="hi")
            self.client.post("/api/confirm", headers=self.h, json={"draft_id": h["draft_id"]})
        d = self.post("/api/draft", transcript="silk saree 3 pieces 40000 rupees 2 weeks", lang="hi")
        self.assertNotEqual((d["price_check"] or {}).get("status"), "unusual")  # no verdict on a guess
        r = self.resolve(d, "unit")
        self.assertEqual(r["price_check"]["status"], "unusual")                  # ₹40,000 EACH vs your ~₹800
        total = self.resolve(d, "total")
        self.assertNotEqual((total["price_check"] or {}).get("status"), "unusual")  # as a total it is not a unit price

    def test_twin_first_then_basis_through_the_api(self):
        d = self.post("/api/draft", transcript="50 pieces 15 dollars 2 weeks", lang="hi")
        self.assertEqual(d["confirm_choices"][0]["term"], "unit_price")
        r = self.resolve(d, term="unit_price", value=50)
        self.assertEqual(r["confirm_choices"][0]["term"], "price_basis")     # the answer to the first reveals the second
        r2 = self.resolve(r, "unit")
        self.assertEqual(r2["confirm_choices"], [])
        self.assertEqual(r2["order_total"]["formatted_total"], "$2500")

    def test_no_question_when_the_artisan_said_it(self):
        for text in ("3 साड़ी हर पीस 800 रुपये", "3 साड़ी का टोटल प्राइस 800 रुपये", "एक पीस का दाम 800, तीन साड़ियां"):
            d = self.post("/api/draft", transcript=text, lang="hi")
            self.assertEqual(d["confirm_choices"], [], text)

    def test_basis_question_is_asked_even_with_careful_mode_off(self):
        d = self.post("/api/draft", transcript="3 साड़ी 40000 रुपये", lang="hi", careful_mode=False)
        self.assertEqual(d["confirm_choices"][0]["term"], "price_basis")

    def test_an_order_cannot_be_created_from_an_unanswered_quote(self):
        d = self.post("/api/draft", transcript="3 sarees 40000 rupees", lang="hi")
        self.client.post("/api/confirm", headers=self.h, json={"draft_id": d["draft_id"]})
        blocked = self.client.post("/api/orders", headers=self.h, json={"draft_id": d["draft_id"]})
        self.assertEqual(blocked.status_code, 400)
        self.assertIn("per piece or total", blocked.json()["detail"])
        r = self.resolve(d, "total")
        self.client.post("/api/confirm", headers=self.h, json={"draft_id": r["draft_id"]})
        ok = self.client.post("/api/orders", headers=self.h, json={"draft_id": r["draft_id"]})
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.json()["formatted_total"], "₹40,000")


class TestFrontendWiring(unittest.TestCase):
    def test_ui_has_the_pieces(self):
        js = (ROOT / "static/app.js").read_text(encoding="utf-8")
        html = (ROOT / "static/index.html").read_text(encoding="utf-8")
        sw = (ROOT / "static/sw.js").read_text(encoding="utf-8")
        for needle in ("spokenBasisChoice", "chosen_option", "price_basis", "question_en"):
            self.assertIn(needle, js, needle)
        self.assertIn('id="confirmChoiceHint"', html)
        # The cache name and every asset version must move together (a stale mix serves old JS offline).
        cache = int(re.search(r"vyapar-voice-shell-v(\d+)", sw).group(1))
        self.assertGreaterEqual(cache, 17)
        self.assertIn(f"/static/app.js?v={cache}", sw)
        self.assertIn(f"/static/app.js?v={cache}", html)
        self.assertIn(f"/static/styles.css?v={cache}", html)


class TestDatasetGate(unittest.TestCase):
    def run_gate(self, *extra):
        return subprocess.run(
            [sys.executable, "dataset/eval_engine.py", "dataset/negotiation_gold.jsonl",
             "--max-wrong-total", "0.02", "--max-silent-guess", "0.02", *extra],
            cwd=ROOT, capture_output=True, text=True, timeout=300,
        )

    def test_gate_passes_on_the_held_out_test_split(self):
        out = self.run_gate("--split", "test")
        self.assertEqual(out.returncode, 0, out.stdout[-1500:] + out.stderr[-500:])

    def test_gate_passes_on_everything(self):
        out = self.run_gate()
        self.assertEqual(out.returncode, 0, out.stdout[-1500:] + out.stderr[-500:])
        self.assertIn("GATE PASSED", out.stdout)

    def test_the_gate_really_fails_when_a_rate_is_too_high(self):
        out = subprocess.run(
            [sys.executable, "dataset/eval_engine.py", "dataset/negotiation_gold.jsonl", "--split", "test",
             "--max-over-ask", "-1"], cwd=ROOT, capture_output=True, text=True, timeout=300,
        )
        self.assertEqual(out.returncode, 1)
        self.assertIn("GATE FAILED", out.stdout)


if __name__ == "__main__":
    unittest.main()
