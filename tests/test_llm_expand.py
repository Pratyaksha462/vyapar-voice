"""U2: dev-time expansion (scripts/llm_expand.py) and the review queue (scripts/review_queue.py). No runtime code.

What must hold:
* output goes only to dataset/review_queue/*.jsonl, every row pending / llm_synthetic / needs_native_review;
* nothing is ever merged: accepting writes one line to a glossary-additions file or dataset/failures.jsonl and marks the row; the
  gold set, the held-out set, app/ and data/ are never touched;
* the runtime (app/) never reads or imports any of it.
All with a fake model: no network, no key.
"""

import asyncio
import hashlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import types
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

try:
    import httpx  # noqa: F401
except ImportError:
    sys.modules["httpx"] = types.ModuleType("httpx")

from app import llm_assist  # noqa: E402

ENV_NAMES = ("LLM_API_KEY", "LLM_BASE_URL", "LLM_MODEL", "OPENAI_API_KEY", "OPENAI_BASE_URL", "OPENAI_MODEL", "ASR_API_KEY", "LLM_ASSIST",
             "LLM_REWORD", "LLM_ASSIST_EXAMPLES", "VYAPAR_TODAY")


def load_script(name):
    sys.path.insert(0, str(ROOT / "scripts"))
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


expand = load_script("llm_expand")
review = load_script("review_queue")
rc = sys.modules["_review_common"]


class _Resp:
    def __init__(self, payload):
        self.payload, self.status_code = payload, 200

    def raise_for_status(self):
        pass

    def json(self):
        return self.payload


class FakeModel:
    """Answers every request by calling `answer(system, user_json_text)`; records them."""

    def __init__(self, answer):
        self.answer, self.calls = answer, []

    async def post(self, url, headers=None, json=None):
        self.calls.append(json)
        system, user = json["messages"][0]["content"], json["messages"][-1]["content"]
        return _Resp({"choices": [{"message": {"content": __import__("json").dumps(self.answer(system, user))}}]})


def slots(**over):
    base = {"quantity": None, "unit": None, "price": None, "currency": None, "price_basis": "unknown", "lead_days": None, "product": None, "intent": "unknown"}
    base.update(over)
    return base


class Env(unittest.TestCase):
    def setUp(self):
        self._saved = {k: os.environ.get(k) for k in ENV_NAMES}
        for k in ENV_NAMES:
            os.environ.pop(k, None)
        os.environ.update({"LLM_API_KEY": "fake-expand-key", "LLM_BASE_URL": "https://llm.example/v1", "LLM_MODEL": "test-model", "VYAPAR_TODAY": "2026-12-11"})
        llm_assist.reset()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.queue = self.root / "review_queue"
        self.failures = self.root / "failures.jsonl"
        self.additions = self.root / "glossary_additions.jsonl"
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(self._restore)

    def _restore(self):
        for k, v in self._saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def expand(self, argv, model=None):
        lines = []
        code = expand.main(["--queue-dir", str(self.queue), *argv], client=model, out=lines.append)
        return code, "\n".join(lines)

    def review(self, argv):
        buf = io.StringIO()
        lines = []
        code = review.main(["--queue-dir", str(self.queue), "--failures", str(self.failures), "--additions", str(self.additions), *argv], out=lines.append)
        return code, "\n".join(lines)

    def rows(self, name):
        return rc.read_rows(self.queue / name)

    def snapshot(self, *paths):
        return {str(p): hashlib.sha256(Path(p).read_bytes()).hexdigest() if Path(p).exists() else None for p in paths}


def GLOSSARY_ANSWER(system, user):
    junk = [{"term": "", "meaning_en": "empty"}, {"meaning_en": "no term"}, "not an object"]
    if "number_word" in user:
        return {"candidates": [{"term": "साढ़े तीन सौ", "meaning_en": "350"},     # a number word the engine may or may not know
                               {"term": "पचास", "meaning_en": "50"}, *junk]}     # already understood: skipped
    if "craft" in user:
        return {"candidates": [{"term": "टसर सिल्क", "meaning_en": "tussar silk"}, *junk]}
    return {"candidates": []}


class TestGlossaryMode(Env):
    def test_candidates_go_to_the_queue_as_pending_llm_synthetic_needing_a_native_speaker(self):
        model = FakeModel(GLOSSARY_ANSWER)
        code, text = self.expand(["glossary", "--langs", "hi"], model)
        self.assertEqual(code, 0, text)
        rows = self.rows("glossary_candidates.jsonl")
        self.assertTrue(rows)
        for row in rows:
            self.assertEqual((row["status"], row["source"], row["review"], row["kind"]), ("pending", "llm_synthetic", "needs_native_review", "glossary_candidate"))
            self.assertEqual(row["model"], "test-model")
            self.assertTrue(row["term"].strip())
            self.assertIn(row["term_type"], ("craft", "unit", "number_word"))
        self.assertNotIn("पचास", {r["term"] for r in rows}, "a number word the engine already reads is not worth a reviewer's time")
        self.assertIn("टसर सिल्क", {r["term"] for r in rows})
        self.assertEqual(len(model.calls), 3, "one request per category")
        self.assertIn("already understood", text)

    def test_running_it_twice_adds_nothing_new(self):
        self.expand(["glossary", "--langs", "hi"], FakeModel(GLOSSARY_ANSWER))
        first = self.rows("glossary_candidates.jsonl")
        code, text = self.expand(["glossary", "--langs", "hi"], FakeModel(GLOSSARY_ANSWER))
        self.assertEqual(self.rows("glossary_candidates.jsonl"), first)
        self.assertIn("0 written", text)

    def test_an_unusable_answer_writes_nothing_and_does_not_crash(self):
        for answer in (lambda s, u: {"oops": 1}, lambda s, u: {"candidates": "x"}):
            code, _ = self.expand(["glossary", "--langs", "hi"], FakeModel(answer))
            self.assertEqual(code, 0)
        self.assertEqual(self.rows("glossary_candidates.jsonl"), [])

    def test_unknown_languages_are_not_asked(self):
        model = FakeModel(GLOSSARY_ANSWER)
        self.expand(["glossary", "--langs", "xx"], model)
        self.assertEqual(model.calls, [])


GOLD_SEED = {"id": "syn-1", "script": "en", "utterance": "50 pieces 1200 rupees each 2 weeks",
             "gold": {"unit": "piece", "quantity": 50, "price_value": 1200, "currency": "INR", "price_basis": "per_unit", "lead_days": 14,
                      "expected_total": 60000, "expected_action": "accept"}}


class TestParaphraseMode(Env):
    def seeds(self):
        path = self.root / "seeds.jsonl"
        rc.write_rows(path, [GOLD_SEED])
        return str(path)

    def test_variants_keep_the_seeds_labels_and_unbacked_ones_are_dropped(self):
        variants = ["fifty pieces at 1200 rupees each, ready in 2 weeks",        # kept
                    "50 pieces 1500 rupees each 2 weeks",                        # the price changed: dropped
                    "50 pieces 1200 rupees 2 weeks",                             # the per-piece cue was lost: dropped
                    "50 pieces 1200 rupees each 2 weeks",                        # identical to the seed: skipped
                    "  ", 7]
        code, text = self.expand(["paraphrase", "--seeds", self.seeds()], FakeModel(lambda s, u: {"variants": variants}))
        self.assertEqual(code, 0, text)
        (row,) = self.rows("paraphrases.jsonl")
        self.assertEqual((row["status"], row["source"], row["review"], row["kind"]), ("pending", "llm_synthetic", "needs_native_review", "paraphrase"))
        self.assertEqual((row["seed_id"], row["utterance"], row["gold"]), ("syn-1", "fifty pieces at 1200 rupees each, ready in 2 weeks", GOLD_SEED["gold"]))
        self.assertIs(row["rules_agree"], True)
        self.assertIn("2 dropped", text)

    def test_a_variant_the_rules_misread_is_marked_so_the_reviewer_sees_the_interesting_ones(self):
        code, _ = self.expand(["paraphrase", "--seeds", self.seeds()], FakeModel(lambda s, u: {"variants": ["tu 1200 bol aur 50 bhej each 2 weeks rupees"]}))
        rows = self.rows("paraphrases.jsonl")
        self.assertEqual(len(rows), 1)
        self.assertIs(rows[0]["rules_agree"], False)

    def test_the_seeds_are_what_the_model_sees_and_nothing_else(self):
        model = FakeModel(lambda s, u: {"variants": []})
        self.expand(["paraphrase", "--seeds", self.seeds()], model)
        (call,) = model.calls
        self.assertEqual(set(call), {"model", "temperature", "max_tokens", "response_format", "messages"})
        self.assertEqual(json.loads(call["messages"][-1]["content"]), {"script": "en", "utterance": GOLD_SEED["utterance"]})


class TestDisagreeMode(Env):
    def utterances(self, *texts):
        path = self.root / "utterances.jsonl"
        rc.write_rows(path, [{"script": "hi-latn", "utterance": t} for t in texts])
        return str(path)

    def model(self, mapping):
        def answer(system, user):
            text = json.loads(user)["utterance"]
            return mapping.get(text, slots())
        return FakeModel(answer)

    def test_only_real_disagreements_are_queued_with_both_readings(self):
        agree = "50 pieces 1200 rupees each 2 weeks"
        differ = "tu 1200 bol aur 50 bhej"
        halluc = "50 pieces 1200 rupees each"
        model = self.model({
            agree: slots(quantity=50, unit="piece", price=1200, currency="INR", price_basis="unit", lead_days=14, intent="quote"),
            differ: slots(quantity=50, price=1200, intent="quote"),
            halluc: slots(quantity=50, price=1300, currency="INR", price_basis="unit", intent="quote"),
        })
        code, text = self.expand(["disagree", "--utterances", self.utterances(agree, differ, halluc)], model)
        self.assertEqual(code, 0, text)
        rows = {r["utterance"]: r for r in self.rows("disagreements.jsonl")}
        self.assertEqual(set(rows), {differ, halluc}, "the one the rules and the model read the same is not queued")
        d = rows[differ]
        self.assertEqual((d["outcome"], d["status"], d["source"], d["review"], d["gold"]), ("llm_differs_validated", "pending", "llm_synthetic", "needs_native_review", None))
        self.assertEqual((d["rules"]["quantity"], d["llm"]["quantity"], d["llm"]["price"]), (1200, 50, 1200))
        self.assertIn("quantity", d["differs"])
        h = rows[halluc]
        self.assertEqual((h["outcome"], h["llm"], h["llm_status"]), ("llm_unbacked", None, "rejected"))
        self.assertEqual(h["llm_raw"]["price"], 1300, "what the model said is kept for the reviewer, never trusted")
        self.assertIn("number_not_in_transcript:price=1300", h["reasons"])

    def test_generated_utterances_are_asked_per_script(self):
        def answer(system, user):
            if "Script:" in user:
                return {"utterances": ["tu 1200 bol aur 50 bhej"]}
            return slots(quantity=50, price=1200, intent="quote")
        model = FakeModel(answer)
        code, text = self.expand(["disagree", "--scripts", "hi-latn", "--count", "3"], model)
        self.assertEqual(code, 0, text)
        self.assertEqual(len(self.rows("disagreements.jsonl")), 1)


class TestSafety(Env):
    def test_without_a_model_it_says_so_and_writes_nothing(self):
        os.environ.pop("LLM_API_KEY")
        code, text = self.expand(["glossary"])
        self.assertEqual(code, 2)
        self.assertIn("No LLM configured", text)
        self.assertFalse(self.queue.exists())

    def test_a_dry_run_calls_nothing_and_writes_nothing(self):
        model = FakeModel(GLOSSARY_ANSWER)
        code, text = self.expand(["--dry-run", "glossary"], model)
        self.assertEqual((code, model.calls), (0, []))
        self.assertFalse(self.queue.exists())
        self.assertIn("nothing was called or written", text)

    def test_the_call_cap_is_obeyed(self):
        model = FakeModel(GLOSSARY_ANSWER)
        self.expand(["--max-calls", "2", "glossary", "--langs", "hi", "mr", "gu"], model)
        self.assertEqual(len(model.calls), 2)

    def test_only_the_queue_directory_is_written(self):
        gold = ROOT / "dataset" / "negotiation_gold.jsonl"
        heldout = ROOT / "dataset" / "heldout.jsonl"
        before = self.snapshot(gold, heldout, ROOT / "app" / "languages.py", ROOT / "data" / "crafts.json", self.failures, self.additions)
        self.expand(["glossary", "--langs", "hi"], FakeModel(GLOSSARY_ANSWER))
        self.expand(["paraphrase", "--limit", "2"], FakeModel(lambda s, u: {"variants": ["x 5 y"]}))
        after = self.snapshot(gold, heldout, ROOT / "app" / "languages.py", ROOT / "data" / "crafts.json", self.failures, self.additions)
        self.assertEqual(before, after)
        self.assertEqual({p.name for p in self.root.iterdir()}, {"review_queue"})
        self.assertFalse(self.failures.exists() or self.additions.exists())

    def test_the_runtime_never_reads_or_imports_any_of_it(self):
        for path in sorted((ROOT / "app").glob("*.py")):
            text = path.read_text(encoding="utf-8")
            for forbidden in ("review_queue", "llm_expand", "_review_common", "glossary_additions", "failures.jsonl", "from scripts", "import scripts"):
                self.assertNotIn(forbidden, text, f"{path.name} must not know about {forbidden}")
        for path in sorted((ROOT / "static").glob("*.js")):
            self.assertNotIn("review_queue", path.read_text(encoding="utf-8"), path.name)
        self.assertIn("NO RUNTIME CODE", (ROOT / "scripts" / "llm_expand.py").read_text(encoding="utf-8"))


class TestReviewing(Env):
    def populate(self):
        self.expand(["glossary", "--langs", "hi"], FakeModel(GLOSSARY_ANSWER))
        seeds = self.root / "seeds.jsonl"
        rc.write_rows(seeds, [GOLD_SEED])
        self.expand(["paraphrase", "--seeds", str(seeds)], FakeModel(lambda s, u: {"variants": ["fifty pieces at 1200 rupees each, ready in 2 weeks"]}))
        self.expand(["disagree", "--utterances", self._utt()], FakeModel(lambda s, u: slots(quantity=50, price=1200, intent="quote")))
        return ({r["term"]: r for r in self.rows("glossary_candidates.jsonl")}, self.rows("paraphrases.jsonl")[0], self.rows("disagreements.jsonl")[0])

    def _utt(self):
        path = self.root / "u.jsonl"
        rc.write_rows(path, [{"script": "hi-latn", "utterance": "tu 1200 bol aur 50 bhej"}])
        return str(path)

    def test_list_and_show(self):
        glossary, para, dis = self.populate()
        code, text = self.review(["list"])
        self.assertEqual(code, 0)
        for rid in (glossary["टसर सिल्क"]["id"], para["id"], dis["id"]):
            self.assertIn(rid, text)
        code, text = self.review(["list", "--kind", "paraphrase"])
        self.assertIn(para["id"], text)
        self.assertNotIn(dis["id"], text)
        self.assertEqual(json.loads(self.review(["show", dis["id"]])[1])["utterance"], "tu 1200 bol aur 50 bhej")
        self.assertEqual(self.review(["show", "q-nope-0"])[0], 1)

    def test_accepting_a_glossary_row_appends_one_line_and_marks_the_row_and_merges_nothing(self):
        glossary, _, _ = self.populate()
        row = glossary["टसर सिल्क"]
        languages = ROOT / "app" / "languages.py"
        before = self.snapshot(languages, ROOT / "data" / "crafts.json")
        code, text = self.review(["accept", row["id"], "--by", "tester", "--note", "checked with a weaver"])
        self.assertEqual(code, 0, text)
        (line,) = rc.read_rows(self.additions)
        self.assertEqual((line["term"], line["lang"], line["term_type"], line["review"], line["from_queue"], line["source"]),
                         ("टसर सिल्क", "hi", row["term_type"], "needs_native_review", row["id"], "llm_synthetic"))
        stored = next(r for r in self.rows("glossary_candidates.jsonl") if r["id"] == row["id"])
        self.assertEqual((stored["status"], stored["reviewed_by"], stored["accepted_into"], stored["note"]), ("accepted", "tester", "glossary_additions.jsonl", "checked with a weaver"))
        self.assertEqual(self.snapshot(languages, ROOT / "data" / "crafts.json"), before, "nothing was merged into the product")
        self.assertFalse(self.failures.exists())

    def test_a_native_speaker_is_recorded_only_when_someone_says_so(self):
        glossary, _, _ = self.populate()
        self.review(["accept", glossary["टसर सिल्क"]["id"], "--native-reviewed"])
        self.assertEqual(rc.read_rows(self.additions)[0]["review"], "native_reviewed")

    def test_accepting_a_paraphrase_writes_a_gold_format_failures_row(self):
        _, para, _ = self.populate()
        code, text = self.review(["accept", para["id"]])
        self.assertEqual(code, 0, text)
        (line,) = rc.read_rows(self.failures)
        self.assertEqual((line["utterance"], line["script"], line["split"], line["source"], line["review"], line["from_queue"]),
                         (para["utterance"], "en", "failures", "llm_synthetic", "needs_native_review", para["id"]))
        self.assertEqual(line["gold"], GOLD_SEED["gold"], "the seed's labels, with the total and the action worked out the dataset's way")
        sys.path.insert(0, str(ROOT / "dataset"))
        from eval_engine import gold_consistency_problems

        self.assertEqual(gold_consistency_problems(line["gold"]), [])
        self.assertFalse(self.additions.exists())

    def test_a_disagreement_needs_the_true_reading_and_it_must_be_consistent(self):
        _, _, dis = self.populate()
        code, text = self.review(["accept", dis["id"]])
        self.assertEqual(code, 1)
        self.assertIn("no gold labels", text)
        self.assertFalse(self.failures.exists())
        code, text = self.review(["accept", dis["id"], "--gold", "quantity=50", "price=1200", "basis=unit", "currency=EUR"])
        self.assertEqual(code, 1)
        self.assertIn("currency must be INR or USD", text)
        code, text = self.review(["accept", dis["id"], "--gold", "quantity=50", "price=1200", "basis=unit", "lead_days=14"])
        self.assertEqual(code, 0, text)
        (line,) = rc.read_rows(self.failures)
        self.assertEqual((line["gold"]["quantity"], line["gold"]["price_value"], line["gold"]["price_basis"], line["gold"]["expected_total"],
                          line["gold"]["expected_action"], line["gold"]["lead_days"]), (50, 1200, "per_unit", 60000, "accept", 14))

    def test_an_unknown_basis_becomes_an_ask_not_a_total(self):
        _, _, dis = self.populate()
        self.review(["accept", dis["id"], "--gold", "quantity=50", "price=1200", "basis=unknown"])
        gold = rc.read_rows(self.failures)[0]["gold"]
        self.assertEqual((gold["price_basis"], gold["expected_total"], gold["expected_action"]), ("unknown", None, "ask_basis"))

    def test_reject_records_why_and_nothing_is_written(self):
        glossary, _, _ = self.populate()
        row = glossary["टसर सिल्क"]
        with self.assertRaises(SystemExit):
            self.review(["reject", row["id"]])                      # a reason is required
        code, _ = self.review(["reject", row["id"], "--reason", "not a real word"])
        self.assertEqual(code, 0)
        stored = next(r for r in self.rows("glossary_candidates.jsonl") if r["id"] == row["id"])
        self.assertEqual((stored["status"], stored["reject_reason"]), ("rejected", "not a real word"))
        self.assertFalse(self.additions.exists() or self.failures.exists())
        self.assertEqual(self.review(["accept", row["id"]])[0], 1, "a decided row is not changed")

    def test_edit_fixes_a_row_and_leaves_it_pending(self):
        glossary, _, _ = self.populate()
        row = glossary["टसर सिल्क"]
        code, _ = self.review(["edit", row["id"], "--set", "term=तसर सिल्क", "--set", "meaning_en=tasar silk"])
        self.assertEqual(code, 0)
        stored = next(r for r in self.rows("glossary_candidates.jsonl") if r["id"] == row["id"])
        self.assertEqual((stored["term"], stored["meaning_en"], stored["status"], stored["edited"]), ("तसर सिल्क", "tasar silk", "pending", True))
        for forbidden in ("status=accepted", "id=other", "source=human"):
            self.assertEqual(self.review(["edit", row["id"], "--set", forbidden])[0], 1, forbidden)
        self.review(["accept", row["id"]])
        self.assertEqual(rc.read_rows(self.additions)[0]["term"], "तसर सिल्क", "what is accepted is the edited text")

    def test_nothing_is_accepted_twice(self):
        _, para, _ = self.populate()
        self.assertEqual(self.review(["accept", para["id"]])[0], 0)
        self.assertEqual(self.review(["accept", para["id"]])[0], 1)
        self.assertEqual(len(rc.read_rows(self.failures)), 1)

    def test_an_edited_paraphrase_can_carry_corrected_gold(self):
        _, para, _ = self.populate()
        code, text = self.review(["accept", para["id"], "--set", "gold.lead_days=21"])
        self.assertEqual(code, 0, text)
        self.assertEqual(rc.read_rows(self.failures)[0]["gold"]["lead_days"], 21)


if __name__ == "__main__":
    unittest.main()
