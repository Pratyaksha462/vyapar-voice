"""U5: the assist is shown OUR labelled examples (in-context learning). Nothing is trained, nothing is stored, nothing here touches a network.

What must hold:
* The examples file is built only from TRAIN rows (and reviewed failures), never dev / test / held-out, and it is in step with its builder.
* Every example is something the app's own checks would accept against its own sentence (the model is never taught what would be thrown away).
* A sentence gets the few examples that look most like it (same script first) and the meaning of its trade words; nothing more.
* The examples go into the instructions, never into the user's slot; a number copied from an example still discards the suggestion.
* Missing / broken file, or LLM_ASSIST_EXAMPLES=0: no examples and no error.
* The evaluation leaves out the rows the assist is shown, so it never marks its own homework.
"""

import asyncio
import importlib.util
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "dataset") not in sys.path:
    sys.path.insert(0, str(ROOT / "dataset"))

from app import assist_context, engine, llm_assist, llm_config, refdata  # noqa: E402

KEY = "fake-context-key-for-tests"
ENV_NAMES = ("LLM_API_KEY", "LLM_BASE_URL", "LLM_MODEL", "OPENAI_API_KEY", "OPENAI_BASE_URL", "OPENAI_MODEL", "ASR_API_KEY",
             "LLM_ASSIST", "LLM_REWORD", "LLM_ASSIST_EXAMPLES", "VYAPAR_TODAY", "VYAPAR_REFERENCE_DIR")


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


builder = load(ROOT / "scripts" / "build_assist_examples.py", "build_assist_examples")


def run(coro):
    return asyncio.run(coro)


def rows_of(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


class _Resp:
    def __init__(self, payload):
        self.payload, self.status_code = payload, 200

    def raise_for_status(self):
        pass

    def json(self):
        return self.payload


class FakeLLM:
    def __init__(self, reply):
        self.reply, self.calls = reply, []

    async def post(self, url, headers=None, json=None):
        self.calls.append(json)
        return _Resp({"choices": [{"message": {"content": __import__("json").dumps(self.reply)}}]})


def slots(**over):
    base = {"quantity": 50, "unit": "piece", "price": 1200, "currency": None, "price_basis": "unknown", "lead_days": None, "product": None, "intent": "quote"}
    base.update(over)
    return base


class EnvCase(unittest.TestCase):
    def setUp(self):
        self._saved = {k: os.environ.get(k) for k in ENV_NAMES}
        for k in ENV_NAMES:
            os.environ.pop(k, None)
        os.environ.update({"LLM_API_KEY": KEY, "LLM_BASE_URL": "https://llm.example/v1", "LLM_MODEL": "test-model", "LLM_ASSIST": "1",
                           "VYAPAR_TODAY": "2026-12-11"})
        llm_assist.reset()
        assist_context.clear_cache()
        refdata.clear_cache()
        self.addCleanup(self._restore)

    def _restore(self):
        for k, v in self._saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        assist_context.clear_cache()
        llm_assist.reset()


class TestTheExamplesFile(EnvCase):
    def setUp(self):
        super().setUp()
        self.rows = rows_of(ROOT / "data" / assist_context.FILENAME)

    def test_it_ships_in_data_where_the_docker_image_looks(self):
        self.assertEqual(refdata.reference_path(assist_context.FILENAME), ROOT / "data" / assist_context.FILENAME)
        self.assertGreater(len(self.rows), 200)
        self.assertEqual(assist_context.example_count(), len(self.rows))

    def test_it_is_in_step_with_its_builder(self):
        built = builder.render(builder.build(ROOT / "dataset"))
        self.assertEqual((ROOT / "data" / assist_context.FILENAME).read_text(encoding="utf-8"), built,
                         "run: python3 scripts/build_assist_examples.py")

    def test_only_train_rows_and_reviewed_failures_are_in_it(self):
        gold = {r["id"]: r for r in rows_of(ROOT / "dataset" / "negotiation_gold.jsonl")}
        failures = {r["id"] for r in rows_of(ROOT / "dataset" / "failures.jsonl")} if (ROOT / "dataset" / "failures.jsonl").exists() else set()
        held_text = (ROOT / "dataset" / "heldout.jsonl").read_text(encoding="utf-8")
        held = {r["id"] for r in map(json.loads, filter(str.strip, held_text.splitlines()))}
        for r in self.rows:
            self.assertNotIn(r["id"], held, "the held-out set is never shown to the model")
            if r["id"] in gold:
                self.assertEqual(gold[r["id"]]["split"], "train", r["id"])
                self.assertEqual(r["utterance"], gold[r["id"]]["utterance"])
            else:
                self.assertIn(r["id"], failures, r["id"])
        self.assertEqual(len({r["id"] for r in self.rows}), len(self.rows), "no duplicate ids")

    def test_the_builder_never_reads_the_dev_test_or_heldout_rows(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            base = {"script": "en", "utterance": "50 pieces 1200 rupees each 2 weeks",
                    "gold": {"unit": "piece", "quantity": 50, "price_value": 1200, "currency": "INR", "price_basis": "per_unit", "lead_days": 14,
                             "expected_total": 60000, "expected_action": "accept"}}
            (d / "negotiation_gold.jsonl").write_text("".join(json.dumps({**base, "id": f"x-{s}", "split": s}) + "\n" for s in ("train", "dev", "test")), encoding="utf-8")
            (d / "heldout.jsonl").write_text(json.dumps({**base, "id": "x-held", "split": "heldout"}) + "\n", encoding="utf-8")
            self.assertEqual([r["id"] for r in builder.build(d)], ["x-train"])

    def test_every_example_is_one_the_checks_would_accept_against_its_own_sentence(self):
        for r in self.rows:
            self.assertEqual(set(r["slots"]), set(assist_context.SLOT_ORDER), r["id"])
            ok, why, _ = llm_assist.validate_slots(r["slots"], r["utterance"])
            self.assertTrue(ok, (r["id"], r["utterance"], why))

    def test_every_script_and_every_basis_is_represented(self):
        self.assertEqual({r["script"] for r in self.rows}, {"en", "hi-latn", "hi-deva", "mr-deva", "gu-gujr"})
        self.assertEqual({r["slots"]["price_basis"] for r in self.rows}, {"unit", "total", "unknown"})

    def test_a_currency_that_was_not_said_becomes_null_not_a_guess(self):
        got = builder.checked_slots(builder.to_slots({"unit": "piece", "quantity": 50, "price_value": 1200, "currency": "INR",
                                                      "price_basis": "unknown", "lead_days": None}), "50 pieces 1200")
        self.assertIsNone(got["currency"])
        self.assertIsNone(builder.checked_slots(builder.to_slots({"unit": "piece", "quantity": 50, "price_value": 1200, "currency": "INR",
                                                                  "price_basis": "per_unit", "lead_days": None}), "50 pieces 1200"),
                          "a per-piece label the sentence does not say is left out")


class TestWhatASentenceGets(EnvCase):
    def scripts(self, text):
        return [r["script"] for r in assist_context.similar_examples(text)]

    def test_a_roman_hinglish_sentence_gets_roman_hinglish_examples(self):
        got = self.scripts("bhai 40 saree bhejni hai, bhav 900 laga do, 10 din")
        self.assertTrue(got)
        self.assertIn("hi-latn", got)

    def test_other_scripts_get_their_own(self):
        self.assertEqual(self.scripts("मला ६० साड्या ९०० रुपये हव्यात")[0], "mr-deva")
        self.assertEqual(self.scripts("૪૦ સાડી ૧૨૦૦ રૂપિયા ૭ દિવસ")[0], "gu-gujr")
        self.assertIn(self.scripts("मुझे 30 साड़ी चाहिए 2000 रुपये में")[0], ("hi-deva", "mr-deva"))

    def test_at_most_four_and_never_the_same_phrasing_twice(self):
        got = assist_context.similar_examples("30 pieces 750 rupees each 12 days")
        self.assertLessEqual(len(got), assist_context.MAX_EXAMPLES)
        shapes = [tuple(assist_context.tokens(r["utterance"])) for r in got]
        self.assertEqual(len(shapes), len(set(shapes)))

    def test_nothing_alike_means_no_examples_rather_than_bad_ones(self):
        self.assertEqual(assist_context.similar_examples("zzqq xxvv"), [])
        self.assertEqual(assist_context.similar_examples("12 345"), [])
        self.assertEqual(assist_context.similar_examples(""), [])

    def test_a_trade_word_comes_with_its_meaning(self):
        block = assist_context.context_block("do kodi bhej dena, 800 ek ka, ek hafte me")
        self.assertIn('1 kodi = 20 pieces', block)
        self.assertIn("so 2 kodi = 40", block)
        self.assertNotIn("darjan", block)

    def test_the_block_is_bounded_and_says_never_to_copy_a_number(self):
        for text in ("30 pieces 750 rupees each 12 days", "मला ६० साड्या ९०० रुपये हव्यात", "do kodi 800 ek ka"):
            block = assist_context.context_block(text)
            self.assertLessEqual(len(block), assist_context.MAX_BLOCK_CHARS)
            self.assertIn("never copy a number", block)
            for line in block.splitlines():
                if " -> {" in line:
                    json.loads(line.split(" -> ", 1)[1])                  # a line is never cut in half

    def test_the_switch_turns_it_off(self):
        os.environ["LLM_ASSIST_EXAMPLES"] = "0"
        self.assertEqual(assist_context.context_block("do kodi bhej dena, 800 ek ka"), "")
        os.environ["LLM_ASSIST_EXAMPLES"] = "off"
        self.assertFalse(llm_config.examples_enabled())
        os.environ["LLM_ASSIST_EXAMPLES"] = "1"
        self.assertTrue(llm_config.examples_enabled())
        os.environ.pop("LLM_ASSIST_EXAMPLES")
        self.assertTrue(llm_config.examples_enabled(), "on unless switched off")

    def assert_no_examples(self):
        assist_context.clear_cache()
        self.assertEqual(assist_context.similar_examples("50 pieces 1200 rupees each"), [])
        self.assertEqual(assist_context.example_count(), 0)
        self.assertEqual(assist_context.context_block("50 pieces 1200 rupees each"), "")

    def test_a_missing_file_is_no_examples_not_an_error(self):
        with mock.patch.object(refdata, "reference_path", lambda name: None):
            self.assert_no_examples()

    def test_a_broken_file_is_no_examples_not_an_error(self):
        with tempfile.TemporaryDirectory() as d:
            os.environ["VYAPAR_REFERENCE_DIR"] = d                 # found before the repo's own copy
            for content in ("not json at all\n{broken", '{"id":"a","utterance":"x","slots":{}}\n', ""):
                (Path(d) / assist_context.FILENAME).write_text(content, encoding="utf-8")
                self.assert_no_examples()


class TestWhatTheModelIsSent(EnvCase):
    SAID = "bhai 40 saree bhejni hai, bhav 900 laga do, 10 din"

    def ask(self, text=None, reply=None):
        fake = FakeLLM(reply or slots(quantity=40, unit="saree", price=900, lead_days=10))
        out = run(llm_assist.extract_slots_detailed(text or self.SAID, "hi", client=fake))
        return fake, out

    def test_the_examples_go_into_the_instructions_and_the_user_slot_is_only_the_utterance(self):
        fake, out = self.ask()
        system, user = fake.calls[0]["messages"]
        self.assertEqual((system["role"], user["role"]), ("system", "user"))
        self.assertIn("Solved examples from our own labelled data", system["content"])
        self.assertIn("never copy a number", system["content"])
        self.assertEqual(json.loads(user["content"]), {"language": "hi", "utterance": self.SAID})
        self.assertEqual(out.status, "ok")

    def test_without_the_switch_the_request_is_the_plain_instructions(self):
        os.environ["LLM_ASSIST_EXAMPLES"] = "0"
        fake, _ = self.ask()
        self.assertNotIn("Solved examples", fake.calls[0]["messages"][0]["content"])
        self.assertTrue(fake.calls[0]["messages"][0]["content"].startswith("You read ONE short utterance"))

    def test_a_number_copied_from_an_example_still_discards_the_suggestion(self):
        example = assist_context.similar_examples(self.SAID)[0]["slots"]
        fake, out = self.ask(reply=slots(quantity=example["quantity"], unit="saree", price=example["price"], lead_days=10))
        self.assertEqual(out.status, "rejected")
        self.assertTrue(any(r.startswith("number_not_in_transcript") for r in out.reasons), out.reasons)

    def test_the_cache_does_not_serve_an_answer_made_under_other_examples(self):
        fake, _ = self.ask()
        run(llm_assist.extract_slots_detailed(self.SAID, "hi", client=fake))
        self.assertEqual(len(fake.calls), 1, "the same words and the same examples: one request")
        os.environ["LLM_ASSIST_EXAMPLES"] = "0"
        run(llm_assist.extract_slots_detailed(self.SAID, "hi", client=fake))
        self.assertEqual(len(fake.calls), 2, "other instructions: asked again")

    def test_only_spoken_words_and_synthetic_examples_leave_the_machine(self):
        fake, _ = self.ask("bhai 40 saree, bhav 900, 10 din, mera number 9876543210")
        sent = json.dumps(fake.calls[0], ensure_ascii=False)
        self.assertNotIn("9876543210", sent)
        for r in rows_of(ROOT / "data" / assist_context.FILENAME):
            self.assertNotRegex(r["utterance"], r"\d{8,}|@|https?:", "no phone, e-mail or link in an example")


class TestTheNewPerPieceWords(EnvCase):
    def check(self, text, **over):
        return llm_assist.validate_slots(slots(**{"quantity": 40, "unit": "saree", "price": 800, "price_basis": "unit", **over}), text)

    def test_ek_ka_and_pe_piece_are_said_per_piece_words(self):
        for text in ("40 saree 800 ek ka", "40 saree 800 ek ke hisab", "40 saree 800 ek ki", "40 saree 800 ka ek", "40 saree 800 pe piece",
                     "40 saree 800 har saree", "40 साड़ी 800 एक का", "40 साड़ी 800 का एक"):
            self.assertTrue(self.check(text)[0], text)

    def test_a_bare_one_is_still_not_a_basis(self):
        for text in ("40 saree 800 rate", "40 saree 800, ek hafte me", "ek saree 800"):
            ok, why, _ = self.check(text)
            self.assertFalse(ok, text)
            self.assertIn("basis_not_said:unit", why)


class TestTheEvaluationLeavesTheExampleRowsOut(EnvCase):
    def setUp(self):
        super().setUp()
        import eval_llm
        self.eval_llm = eval_llm

    def run_eval(self, folder):
        fake = FakeLLM(slots())
        lines = []
        code = self.eval_llm.main(["--dataset-dir", str(folder), "--max-calls", "5"], client=fake, out=lines.append)
        return code, "\n".join(lines)

    def folder(self, ids):
        d = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(d, ignore_errors=True))
        base = {"script": "en", "utterance": "50 pieces 1200 rupees each 2 weeks",
                "gold": {"unit": "piece", "quantity": 50, "price_value": 1200, "currency": "INR", "price_basis": "per_unit", "lead_days": 14,
                         "expected_total": 60000, "expected_action": "accept"}, "split": "dev"}
        (d / "negotiation_gold.jsonl").write_text("".join(json.dumps({**base, "id": i}) + "\n" for i in ids), encoding="utf-8")
        return d

    def test_rows_shown_as_examples_are_not_scored(self):
        used = sorted(assist_context.example_ids())[0]
        code, text = self.run_eval(self.folder([used, "not-an-example"]))
        self.assertEqual(code, 0, text)
        self.assertIn("left out of the scoring: 1 rows", text)

    def test_with_the_switch_off_nothing_is_left_out(self):
        os.environ["LLM_ASSIST_EXAMPLES"] = "0"
        used = sorted(assist_context.example_ids())[0]
        _, text = self.run_eval(self.folder([used, "not-an-example"]))
        self.assertNotIn("left out of the scoring", text)


if __name__ == "__main__":
    unittest.main()
