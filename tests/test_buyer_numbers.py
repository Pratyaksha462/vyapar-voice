"""M4: terse buyer numbers ("150 for 3", "150 ruppes per piece", "reduce by 50") and the dataset you grow yourself.

The reader used to turn any bare number into "N pieces" (a silent guess). These tests pin the replacement: a number's role
comes from the words around it, anything still ambiguous is flagged (never guessed) with a ready-to-send English question,
and the dataset tool (dataset/eval_buyer.py) keeps every conversation you add as a regression case."""

import importlib.util
import io
import json
import re
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.buyer_numbers import NUMBER_PACKS, clarifying_question, expand_dozens, prepare_buyer_text  # noqa: E402
from app.engine import _extract_entities, _local_translate_buyer_message as read_buyer, _preprocess_transcript  # noqa: E402
from app.languages import SUPPORTED_LANGS  # noqa: E402

_spec = importlib.util.spec_from_file_location("eval_buyer", ROOT / "dataset" / "eval_buyer.py")
eb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(eb)

LATIN = re.compile(r"[A-Za-z]")


def entities(message, lang="hi"):
    return read_buyer(message, lang)["buyer_entities"]


class TestTheMessagesThatWereReported(unittest.TestCase):
    def test_150_for_3_is_not_150_pieces(self):
        result = read_buyer("150 for 3", "hi")
        self.assertIsNone(result["buyer_entities"]["quantity"])
        self.assertIsNone(result["buyer_entities"]["price"])
        self.assertEqual(result["buyer_numbers"]["unclear"]["reason"], "role")
        self.assertIn("unclear_numbers", result["buyer_intents"])
        self.assertNotIn("150 पीस", result["translated_text"])
        self.assertIn("150 और 3", result["translated_text"])
        self.assertIn("साफ़ नहीं", result["translated_text"])

    def test_the_artisan_gets_a_question_to_send_back_in_english(self):
        result = read_buyer("150 for 3", "hi")
        self.assertIn('"150 for 3"', result["clarify_question_en"])
        self.assertIn("price per piece or the total", result["clarify_question_en"])
        self.assertTrue(any(w.startswith("Ask the buyer: ") for w in result["buyer_warnings"]))

    def test_150_ruppes_per_piece_is_a_price_per_piece_not_a_quantity(self):
        result = read_buyer("150 ruppes per piece", "hi")
        e = result["buyer_entities"]
        self.assertIsNone(e["quantity"])
        self.assertEqual((e["price"], e["price_scope"]), ("₹150", "unit"))
        self.assertIsNone(result["buyer_numbers"]["unclear"])
        self.assertIn("150 रुपये प्रति पीस", result["translated_text"])

    def test_the_same_reading_in_every_language(self):
        for lang in SUPPORTED_LANGS:
            with self.subTest(lang=lang):
                self.assertIsNone(entities("150 for 3", lang)["quantity"])
                self.assertEqual(entities("150 ruppes per piece", lang)["price"], "₹150")
                self.assertIsNone(entities("150 ruppes per piece", lang)["quantity"])


class TestNeverNPiecesByDefault(unittest.TestCase):
    NO_QUANTITY = [
        "150", "150?", "150 for 3", "3 for 150", "450 for 3", "3 x 150", "150, 3", "reduce by 50", "10% off", "50 off", "under 150",
        "less than 150", "max 150", "can you do 150?", "150 final", "make it 150", "how about 150?", "150 ruppes per piece",
        "150 rupees each", "Rs 150", "$150", "I will pay 150", "this is the address 12 MG Road 400001", "please send 5 samples",
        "Hello, do you make Banarasi sarees?", "order #1234", "call me on 9876543210", "need it by 15 January",
        "delivery in 2 weeks", "my 2nd order", "we are 2 shops", "Can you do 700? Then I will buy it",
    ]

    def test_none_of_these_invent_a_quantity(self):
        for message in self.NO_QUANTITY:
            with self.subTest(message=message):
                self.assertIsNone(entities(message)["quantity"], message)

    def test_a_quantity_is_still_read_when_the_buyer_says_one(self):
        for message, expected in [("150 pieces", "150 pieces"), ("need 150", "150 pieces"), ("150 nos", "150 pieces"),
                                  ("I want 150", "150 pieces"), ("a dozen sarees", "12 sarees"), ("2 dozen", "24 pieces"),
                                  ("half dozen", "6 pieces"), ("₹150 for 3", "3 pieces"), ("3 pieces at 150", "3 pieces")]:
            with self.subTest(message=message):
                self.assertEqual(entities(message)["quantity"], expected)


class TestWhatTheWordsMean(unittest.TestCase):
    def reading(self, message):
        n = read_buyer(message, "hi")
        e = n["buyer_entities"]
        return (e["quantity"], e["price"], n["buyer_numbers"]["scope"], (n["buyer_numbers"]["unclear"] or {}).get("reason"))

    def test_for_means_the_whole_lot_at_means_each(self):
        self.assertEqual(self.reading("3 pieces for 450"), ("3 pieces", "₹450", "total", None))
        self.assertEqual(self.reading("150 for all 3 pieces"), ("3 pieces", "₹150", "total", None))
        self.assertEqual(self.reading("₹450 for 3"), ("3 pieces", "₹450", "total", None))
        self.assertEqual(self.reading("3 pieces at 150"), ("3 pieces", "₹150", "unit", None))
        self.assertEqual(self.reading("2 dozen at 150"), ("24 pieces", "₹150", "unit", None))
        self.assertEqual(self.reading("150 total for 3"), ("3 pieces", "₹150", "total", None))
        self.assertEqual(self.reading("3 for 150 total"), ("3 pieces", "₹150", "total", None))

    def test_without_a_cue_the_basis_is_asked_not_assumed(self):
        self.assertEqual(self.reading("50 pieces, 800"), ("50 pieces", "₹800", None, "basis"))
        self.assertEqual(self.reading("50 pieces 800 rupees"), ("50 pieces", "₹800", None, "basis"))

    def test_bare_numbers_are_unclear(self):
        for message in ("150", "150 for 3", "3 for 150", "450 for 3", "3 x 150", "150 x 3", "100 or 150", "150-200", "around 150"):
            with self.subTest(message=message):
                self.assertEqual(self.reading(message)[3], "role", message)

    def test_discounts_and_ceilings_are_not_prices(self):
        for message, kind in [("reduce by 50", "amount:50"), ("50 off", "amount:50"), ("reduce by 50 rupees", "amount:50"),
                              ("10% off", "percent:10"), ("give 20% discount", "percent:20"), ("discount of 50", "amount:50")]:
            with self.subTest(message=message):
                d = read_buyer(message, "hi")["buyer_numbers"]["discount"]
                self.assertEqual(f"{d['kind']}:{d['value']}", kind)
                self.assertIsNone(entities(message)["price"])
        for message in ("under 150", "less than 150", "max 150", "up to ₹150", "not more than 150 rupees", "150 max"):
            with self.subTest(message=message):
                result = read_buyer(message, "hi")
                self.assertEqual(result["buyer_numbers"]["ceiling"]["value"], "150")
                self.assertIsNone(result["buyer_entities"]["price"])
                self.assertEqual(result["buyer_intent_primary"], "haggling")

    def test_a_price_being_pushed_back_on_is_not_unclear(self):
        n = read_buyer("700 is high, can you do 600?", "hi")
        self.assertEqual(n["buyer_entities"]["price"], "₹600")
        self.assertIsNone(n["buyer_numbers"]["unclear"])

    def test_numbers_that_are_not_about_the_deal_are_ignored_not_flagged(self):
        for message in ("order #1234", "call me on 9876543210", "my 2nd order", "we are 2 shops", "please send 5 samples",
                        "this is the address 12 MG Road 400001", "need it by 15 January"):
            with self.subTest(message=message):
                self.assertIsNone(read_buyer(message, "hi")["buyer_numbers"]["unclear"], message)

    def test_a_hindi_word_for_two_inside_an_english_sentence_is_not_a_number(self):
        n = read_buyer("Hello, do you make Banarasi sarees?", "hi")
        self.assertIsNone(n["buyer_entities"]["quantity"])
        self.assertIsNone(n["buyer_numbers"]["unclear"])

    def test_the_old_double_counting_is_gone(self):
        n = read_buyer("Can you reduce it to $12 each? We saw $15 on your site", "hi")
        self.assertEqual((n["buyer_entities"]["price"], n["buyer_entities"]["quantity"]), ("$12", None))


class TestCurrencySpellings(unittest.TestCase):
    def test_misspelt_rupees_are_still_rupees(self):
        for word in ("rupees", "rupee", "ruppes", "rupes", "rupess", "ruppees", "rupaye", "rupiya", "rupiye", "roopaye", "rs", "Rs.", "INR"):
            with self.subTest(word=word):
                self.assertEqual(entities(f"150 {word} per piece")["price"], "₹150")

    def test_misspelt_dollars_are_still_dollars(self):
        for word in ("dollars", "dolars", "dollers", "USD"):
            with self.subTest(word=word):
                self.assertEqual(entities(f"150 {word} each")["price"], "$150")

    def test_the_artisan_engine_reads_them_too(self):
        processed, _ = _preprocess_transcript("banarasi saree 150 ruppes each 20 pieces")
        e = _extract_entities(processed)
        self.assertEqual((e["price"], e["quantity"]), ("₹150", "20 pieces"))

    def test_indian_price_mark(self):
        self.assertEqual(entities("150/-")["price"], "₹150")
        self.assertEqual(entities("Rs 150/-")["price"], "₹150")


class TestTheArtisansOwnWordsAtPrice(unittest.TestCase):
    def extract(self, text):
        processed, _ = _preprocess_transcript(text)
        return _extract_entities(processed)

    def test_pieces_at_a_number_is_a_price(self):
        e = self.extract("3 pieces at 150")
        self.assertEqual((e["quantity"], e["price"]), ("3 pieces", "₹150"))
        e = self.extract("12 sarees at 900")
        self.assertEqual((e["quantity"], e["price"]), ("12 sarees", "₹900"))

    def test_at_a_time_or_a_duration_is_not_a_price(self):
        for text in ("we deliver 50 pieces at 5 pm", "100 pieces at 15 days"):
            with self.subTest(text=text):
                self.assertIsNone(self.extract(text)["price"])


class TestHelpers(unittest.TestCase):
    def test_dozens(self):
        self.assertEqual(expand_dozens("2 dozen at 150"), "24 pieces at 150")
        self.assertEqual(expand_dozens("a dozen sarees"), "12 sarees")
        self.assertEqual(expand_dozens("half dozen"), "6 pieces")
        self.assertEqual(expand_dozens("1.5 dozen"), "18 pieces")
        self.assertEqual(expand_dozens("dozens of ideas"), "dozens of ideas")

    def test_prepare_keeps_the_indian_price_mark(self):
        self.assertEqual(prepare_buyer_text("Rs 150/-"), "Rs 150 rupees")

    def test_the_questions_for_the_buyer(self):
        role = clarifying_question({"numbers": ["150", "3"], "text": "150 for 3", "reason": "role"}, None, "₹", None, "150 for 3")
        self.assertIn('"150 for 3"', role)
        self.assertIn("which number is the price", role)
        single = clarifying_question({"numbers": ["150"], "text": "150", "reason": "role"}, None, "₹", None, "150")
        self.assertIn("is 150 the price, or the number of pieces", single)
        basis = clarifying_question({"numbers": [], "text": "50 pieces 800", "reason": "basis"}, "₹800", "₹", "50 pieces", "50 pieces 800")
        self.assertEqual(basis, "Just to confirm: is ₹800 the price per piece, or the total for 50 pieces?")
        self.assertIsNone(clarifying_question(None, "₹800", "₹", "50 pieces", "x"))
        for question in (role, single, basis):
            self.assertTrue(question.endswith("?"))


class TestWhatTheArtisanHears(unittest.TestCase):
    def test_every_language_has_every_sentence(self):
        keys = set(NUMBER_PACKS["hi"])
        for lang in SUPPORTED_LANGS:
            with self.subTest(lang=lang):
                self.assertEqual(set(NUMBER_PACKS[lang]), keys)
                self.assertIn("{numbers}", NUMBER_PACKS[lang]["unclear"])
                self.assertIn("{amount}", NUMBER_PACKS[lang]["discount_amount"])
                self.assertIn("{percent}", NUMBER_PACKS[lang]["discount_percent"])
                self.assertIn("{amount}", NUMBER_PACKS[lang]["ceiling"])

    def test_the_spoken_summary_never_contains_latin_text_for_unclear_numbers(self):
        # the artisan's neural voice reads the summary aloud: it must be in their script (the buyer's words stay in the
        # English question instead)
        for lang in SUPPORTED_LANGS:
            for message in ("150 for 3", "150", "50 pieces, 800", "reduce by 50", "10% off", "under 150", "around ₹150 per piece"):
                with self.subTest(lang=lang, message=message):
                    self.assertFalse(LATIN.search(read_buyer(message, lang)["translated_text"]), (lang, message))

    def test_per_piece_and_total_are_said_in_the_artisans_words(self):
        unit = read_buyer("150 rupees per piece", "mr")["translated_text"]
        total = read_buyer("450 for 3 pieces", "mr")["translated_text"]
        self.assertIn("प्रति नग", unit)
        self.assertIn("एकूण", total)

    def test_the_llm_path_keeps_the_honest_note(self):
        import asyncio
        from app import engine

        async def fake_llm(message, lang):
            return {"translated_text": "The buyer wrote some numbers.", "buyer_summary_points": [], "mode": "openai_live"}

        with mock.patch.object(engine, "_call_openai_buyer_translator", fake_llm):
            result = asyncio.run(engine.translate_buyer_message("150 for 3", "hi"))
        self.assertIn("साफ़ नहीं", result["translated_text"])
        self.assertTrue(result["clarify_question_en"])
        self.assertIsNone(result["buyer_entities"]["quantity"])


class TestTheApi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            from fastapi.testclient import TestClient
            from app import main
        except Exception as exc:  # fastapi is not installed on every host
            raise unittest.SkipTest(f"fastapi unavailable: {exc}")
        cls.tmp = tempfile.TemporaryDirectory()
        cls.main = main
        cls.patch = mock.patch.object(main, "DB_PATH", Path(cls.tmp.name) / "numbers.db")
        cls.patch.start()
        cls.client = TestClient(main.app)
        cls.client.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)
        cls.patch.stop()
        cls.tmp.cleanup()

    def test_translate_buyer_reports_the_unclear_numbers_and_the_question(self):
        res = self.client.post("/api/translate-buyer", json={"message": "150 for 3", "lang": "hi"}, headers={"X-Device-Id": "n-1"})
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIsNone(data["buyer_entities"]["quantity"])
        self.assertEqual(data["buyer_numbers"]["unclear"]["reason"], "role")
        self.assertIn('"150 for 3"', data["clarify_question_en"])
        self.assertTrue(data["buyer_warnings"][0].startswith("Ask the buyer: "))
        self.assertIn("unclear_numbers", data["buyer_intents"])

    def test_the_second_message_resolves_it_and_the_reply_carries_no_phantom_quantity(self):
        headers = {"X-Device-Id": "n-2"}
        first = self.client.post("/api/translate-buyer", json={"message": "150 for 3", "lang": "hi"}, headers=headers).json()
        second = self.client.post("/api/translate-buyer", json={"message": "150 ruppes per piece", "lang": "hi", "deal_id": first["deal_id"]},
                                  headers=headers).json()
        self.assertEqual((second["buyer_entities"]["price"], second["buyer_entities"]["quantity"]), ("₹150", None))
        draft = self.client.post("/api/draft", json={"transcript": "3 pieces 1500 rupees per piece 2 weeks", "lang": "hi",
                                                     "buyer_context": second["buyer_entities"], "deal_id": first["deal_id"],
                                                     "careful_mode": False}, headers=headers).json()
        self.assertEqual(draft["entities"]["quantity"], "3 pieces")
        self.assertEqual(draft["entities"]["price"], "₹1500")


class TestTheBuyerCasesFile(unittest.TestCase):
    def test_the_file_is_valid_and_every_case_passes(self):
        rows, problems = eb.load(eb.CASES)
        self.assertEqual(problems, [])
        self.assertGreaterEqual(len(rows), 100)
        failing = [(r["id"], r["message"], eb.mismatches(r)) for r in rows if eb.mismatches(r)]
        self.assertEqual(failing, [])

    def test_the_pending_file_is_valid(self):
        _, problems = eb.load(eb.PENDING)
        self.assertEqual(problems, [])

    def test_it_covers_the_scenario_families(self):
        rows, _ = eb.load(eb.CASES)
        tags = {t for r in rows for t in (r.get("tags") or [])}
        for needed in ("bare-numbers", "unclear", "per-piece", "total", "at", "quantity", "dozen", "discount", "ceiling", "offer",
                       "ignore", "samples", "hindi", "marathi", "gujarati", "hinglish", "usd", "basis-unclear"):
            self.assertIn(needed, tags, needed)
        self.assertGreaterEqual(len({r.get("lang", "hi") for r in rows}), 4)
        messages = {r["message"] for r in rows}
        for reported in ("150 for 3", "150 ruppes per piece"):
            self.assertIn(reported, messages)

    def test_ids_are_unique(self):
        rows, _ = eb.load(eb.CASES)
        self.assertEqual(len({r["id"] for r in rows}), len(rows))


class TestTheCaseTool(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cases = Path(self.tmp.name) / "buyer_cases.jsonl"
        self.pending = Path(self.tmp.name) / "buyer_cases_pending.jsonl"
        for path in (self.cases, self.pending):
            path.write_text("", encoding="utf-8")
        self.patches = [mock.patch.object(eb, "CASES", self.cases), mock.patch.object(eb, "PENDING", self.pending)]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    @staticmethod
    def answers(*values):
        queue = list(values)
        return lambda question: queue.pop(0)

    def test_accepting_our_reading_saves_it_to_the_regression_set(self):
        row, where = eb.add_case("150 for 3", ask=self.answers("y"), out=lambda s: None)
        self.assertEqual(where, "main")
        saved = json.loads(self.cases.read_text(encoding="utf-8").strip())
        self.assertEqual(saved["message"], "150 for 3")
        self.assertEqual(saved["expect"]["unclear"], "role")
        self.assertEqual(saved["expect"]["quantity"], None)

    def test_saying_the_reading_is_wrong_queues_it_to_fix(self):
        # the buyer meant 3 pieces for 150 in total; we say unclear, so it goes to PENDING
        answers = self.answers("n", "3 pieces", "₹150", "total", "none", "", "", "")
        row, where = eb.add_case("150 for 3", ask=answers, out=lambda s: None)
        self.assertEqual(where, "pending")
        self.assertEqual(self.cases.read_text(encoding="utf-8"), "")
        saved = json.loads(self.pending.read_text(encoding="utf-8").strip())
        self.assertEqual((saved["expect"]["quantity"], saved["expect"]["price"], saved["expect"]["basis"]), ("3 pieces", "₹150", "total"))

    def test_a_pending_case_is_promoted_once_the_reader_passes_it(self):
        eb.append(self.pending, {"id": "p-1", "message": "450 for 3 pieces", "lang": "hi", "tags": ["x"],
                                 "expect": {"quantity": "3 pieces", "price": "₹450", "basis": "total"}})
        eb.append(self.pending, {"id": "p-2", "message": "150 for 3", "lang": "hi", "tags": ["x"],
                                 "expect": {"quantity": "3 pieces", "price": "₹150", "basis": "total"}})
        with redirect_stdout(io.StringIO()):
            self.assertEqual(eb.main(["promote"]), 0)
        self.assertEqual([r["id"] for r in eb.load(self.cases)[0]], ["p-1"])
        self.assertEqual([r["id"] for r in eb.load(self.pending)[0]], ["p-2"])

    def test_ids_never_collide_across_both_files(self):
        eb.append(self.cases, {"id": "u-0001", "message": "x 1", "expect": {"quantity": None}})
        eb.append(self.pending, {"id": "u-0002", "message": "x 2", "expect": {"quantity": None}})
        self.assertEqual(eb.next_id(), "u-0003")

    def test_validation_rejects_bad_rows(self):
        bad = [
            ({"message": "x", "expect": {"quantity": None}}, "id"),
            ({"id": "a", "message": "", "expect": {"quantity": None}}, "message"),
            ({"id": "a", "message": "x", "expect": {}}, "expect"),
            ({"id": "a", "message": "x", "expect": {"colour": "red"}}, "unknown expect key"),
            ({"id": "a", "message": "x", "expect": {"basis": "both"}}, "basis"),
            ({"id": "a", "message": "x", "expect": {"unclear": "maybe"}}, "unclear"),
            ({"id": "a", "message": "x", "expect": {"discount": "50"}}, "discount"),
            ({"id": "a", "message": "x", "lang": "xx", "expect": {"quantity": None}}, "lang"),
            ({"id": "a", "message": "x", "tags": "oops", "expect": {"quantity": None}}, "tags"),
        ]
        for row, word in bad:
            with self.subTest(word=word):
                problems = eb.validate(row, "t")
                self.assertTrue(problems and any(word in p for p in problems), (row, problems))
        self.assertEqual(eb.validate({"id": "a", "message": "x", "expect": {"quantity": None}}, "t"), [])

    def test_check_fails_on_a_wrong_case_and_on_a_broken_file(self):
        eb.append(self.cases, {"id": "c-1", "message": "150 ruppes per piece", "expect": {"price": "₹150", "basis": "unit"}})
        with redirect_stdout(io.StringIO()):
            self.assertEqual(eb.main(["check"]), 0)
        eb.append(self.cases, {"id": "c-2", "message": "150 for 3", "expect": {"quantity": "150 pieces"}})
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(eb.main(["check"]), 1)
        self.assertIn("FAIL c-2", out.getvalue())
        self.cases.write_text("not json\n", encoding="utf-8")
        with redirect_stdout(io.StringIO()):
            self.assertEqual(eb.main(["check"]), 2)

    def test_the_conversation_you_paste_is_understood(self):
        chat = "uyer (English)\n150 for 3\nBuyer (English)\n150 ruppes per piece\nArtisan (Hindi)\nok\nBuyer: need 3 pieces\n"
        self.assertEqual(eb.parse_chat(chat), [("buyer", "150 for 3"), ("buyer", "150 ruppes per piece"), ("artisan", "ok"),
                                              ("buyer", "need 3 pieces")])
        self.assertEqual(eb.parse_chat("Buyer (English)\nyou can do 150?\n"), [("buyer", "you can do 150?")])

    def test_import_chat_without_review_saves_unreviewed_messages(self):
        chat = Path(self.tmp.name) / "chat.txt"
        chat.write_text("Buyer (English)\n150 for 3\nBuyer (English)\n150 ruppes per piece\n", encoding="utf-8")
        with redirect_stdout(io.StringIO()):
            self.assertEqual(eb.main(["import-chat", str(chat), "--no-review"]), 0)
        rows, problems = eb.load(self.pending)
        self.assertEqual(problems, [])
        self.assertEqual([(r["message"], r["status"]) for r in rows], [("150 for 3", "unreviewed"), ("150 ruppes per piece", "unreviewed")])
        self.assertEqual({r["id"] for r in rows}, {"u-0001", "u-0002"})

    def test_review_labels_the_unreviewed_messages(self):
        eb.append(self.pending, {"id": "u-0001", "message": "150 ruppes per piece", "lang": "hi", "tags": ["user-added"], "status": "unreviewed"})
        with mock.patch("builtins.input", side_effect=["y"]), redirect_stdout(io.StringIO()):
            self.assertEqual(eb.main(["review"]), 0)
        self.assertEqual([r["id"] for r in eb.load(self.cases)[0]], ["u-0001"])
        self.assertEqual(eb.load(self.pending)[0], [])

    def test_show_prints_our_reading_and_the_question(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(eb.main(["show", "150 for 3"]), 0)
        text = out.getvalue()
        self.assertIn("UNCLEAR (role)", text)
        self.assertIn("Just to confirm", text)

    def test_add_from_the_command_line_with_explicit_expectations(self):
        with redirect_stdout(io.StringIO()):
            self.assertEqual(eb.main(["add", "reduce by 50", "--expect", "discount=amount:50", "intent=haggling", "--tag", "discount"]), 0)
        saved = json.loads(self.cases.read_text(encoding="utf-8").strip())
        self.assertEqual(saved["expect"], {"discount": "amount:50", "intent": "haggling"})
        self.assertEqual(saved["tags"], ["discount"])

    def test_the_tool_says_it_is_a_dev_set_not_an_accuracy(self):
        self.assertIn("NOT how it does on real buyers", eb.__doc__)
        self.assertIn("no number from it may be quoted as accuracy", " ".join(eb.__doc__.split()))
        out = io.StringIO()
        with redirect_stdout(out):
            eb.main(["check"])
        self.assertIn("NOT an accuracy number", out.getvalue())


class TestTheWiringAndTheDocs(unittest.TestCase):
    def test_make_test_runs_the_buyer_cases(self):
        makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
        self.assertRegex(makefile, r"(?m)^test: .*\beval-buyer\b")
        self.assertIn("eval_buyer.py check", makefile)
        for target in ("add-case", "read:", "import-chat"):
            self.assertIn(target, makefile)

    def test_the_documents_explain_how_to_grow_the_dataset(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        features = (ROOT / "FEATURES.md").read_text(encoding="utf-8")
        dataset_readme = (ROOT / "dataset" / "README.md").read_text(encoding="utf-8")
        for text in (readme, features, dataset_readme):
            self.assertIn("make eval-buyer", text)
            self.assertIn("buyer_cases.jsonl", text)
        for text in (readme, dataset_readme):
            self.assertIn("make add-case", text)
        self.assertIn("not an accuracy", dataset_readme.lower())


if __name__ == "__main__":
    unittest.main()
