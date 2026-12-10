import asyncio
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

from app.confusables import (  # noqa: E402
    apply_chosen_term,
    canonical_terms_text,
    find_confirm_choices,
    get_twin,
)
from app.engine import generate_b2b_draft, regenerate_draft_from_entities  # noqa: E402
from app.verify import verify_terms  # noqa: E402


def _run(coro):
    return asyncio.run(coro)


class TestConfusableTwins(unittest.TestCase):
    def test_english_and_no_twin_numbers(self):
        self.assertEqual(get_twin(13), 30)
        self.assertEqual(get_twin(30), 13)
        self.assertEqual(get_twin(15), 50)
        self.assertEqual(get_twin(50), 15)
        self.assertEqual(get_twin(19), 90)
        for no_twin in (1, 2, 10, 12, 25, 100, 200, 800, 1500, None):
            self.assertIsNone(get_twin(no_twin), f"Unexpected twin for {no_twin}")

    def test_triggers_for_quantity_and_price_priority_one_per_draft(self):
        # 50 quantity with non-confusable price 800 -> triggers quantity twin 50 <-> 15
        qty_draft = _run(generate_b2b_draft("50 pieces 800 rupees 2 weeks", "hi"))
        qty_choices = find_confirm_choices(qty_draft, "hi", careful_mode=True)
        self.assertEqual(len(qty_choices), 1)
        self.assertEqual(qty_choices[0]["term"], "quantity")
        self.assertEqual(qty_choices[0]["heard_value"], 50)
        self.assertEqual(qty_choices[0]["twin_value"], 15)
        self.assertIn("पचास", qty_choices[0]["spoken_question"])
        self.assertIn("पंद्रह", qty_choices[0]["spoken_question"])

        # 50 pieces AND $15 unit_price -> AT MOST ONE question, priority = unit_price
        both_draft = _run(generate_b2b_draft("50 pieces 15 dollars 2 weeks", "hi"))
        both_choices = find_confirm_choices(both_draft, "hi", careful_mode=True)
        self.assertEqual(len(both_choices), 1)
        self.assertEqual(both_choices[0]["term"], "unit_price")
        self.assertEqual(both_choices[0]["heard_value"], 15)
        self.assertEqual(both_choices[0]["twin_value"], 50)

    def test_no_trigger_for_non_twins_or_careful_mode_off(self):
        for phrase in (
            "12 pieces 100 rupees 2 weeks",
            "100 pieces 200 rupees 10 days",
            "200 sarees 1500 rupees 3 weeks",
        ):
            res = _run(generate_b2b_draft(phrase, "hi"))
            self.assertEqual(find_confirm_choices(res, "hi", careful_mode=True), [], phrase)

        # Careful mode OFF returns [] even for 50 vs 15
        twin_res = _run(generate_b2b_draft("50 pieces 15 dollars 2 weeks", "hi"))
        self.assertEqual(find_confirm_choices(twin_res, "hi", careful_mode=False), [])

    def test_choosing_either_twin_updates_draft_readback_and_verification(self):
        res = _run(generate_b2b_draft("50 pieces 800 rupees 2 weeks", "hi"))
        choices = find_confirm_choices(res, "hi", careful_mode=True)
        self.assertEqual(choices[0]["term"], "quantity")

        # Artisan taps/speaks 15 instead of 50
        updated_entities = apply_chosen_term(res["entities"], "quantity", 15)
        canon = canonical_terms_text(updated_entities)
        regen = regenerate_draft_from_entities(updated_entities, raw_transcript=canon, lang="hi")
        ver = verify_terms(canon, regen["english_draft"], regen["local_readback"], "hi")
        self.assertEqual(regen["entities"]["quantity"], "15 pieces")
        self.assertIn("15 pieces", regen["english_draft"])
        self.assertIn("15 पीस", regen["local_readback"])
        self.assertTrue(ver["verified"])

        # Artisan confirms original 50 on price ($15 -> $50)
        res_p = _run(generate_b2b_draft("100 pieces 15 dollars 2 weeks", "hi"))
        upd_p = apply_chosen_term(res_p["entities"], "unit_price", 50)
        canon_p = canonical_terms_text(upd_p)
        regen_p = regenerate_draft_from_entities(upd_p, raw_transcript=canon_p, lang="hi")
        ver_p = verify_terms(canon_p, regen_p["english_draft"], regen_p["local_readback"], "hi")
        self.assertEqual(regen_p["entities"]["price"], "$50")
        self.assertIn("$50", regen_p["english_draft"])
        self.assertIn("50 डॉलर", regen_p["local_readback"])
        self.assertTrue(ver_p["verified"])

    def test_works_in_hi_mr_hr_gu(self):
        expected_words = {
            "hi": ("पचास", "पंद्रह"),
            "mr": ("पन्नास", "पंधरा"),
            "hr": ("पचास", "पंद्रह"),
            "gu": ("પચાસ", "પંદર"),
        }
        for lang, (w50, w15) in expected_words.items():
            res = _run(generate_b2b_draft("50 pieces 800 rupees 2 weeks", lang))
            choices = find_confirm_choices(res, lang, careful_mode=True)
            self.assertEqual(len(choices), 1, lang)
            q = choices[0]["spoken_question"]
            self.assertIn(w50, q, lang)
            self.assertIn(w15, q, lang)


if __name__ == "__main__":
    unittest.main()
