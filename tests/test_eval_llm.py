"""U3: the A/B evaluation (dataset/eval_llm.py, `make eval-llm`). A fake model only: no network, no key.

What must hold: it measures the three gate numbers for both arms the way the dataset gate defines them; it asks the model only where
the app would; the worst case (every shown suggestion confirmed) is the default and the gate exits 1 if the assist raises wrong_total;
it skips (exit 0, claiming nothing) without a model; the held-out file is validated first and a bad one stops it; and the rules arm is
the deterministic engine whatever the environment says.
"""
import asyncio
import importlib.util
import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for entry in (str(ROOT), str(ROOT / "dataset")):
    if entry not in sys.path:
        sys.path.insert(0, entry)

try:
    import httpx  # noqa: F401
except ImportError:
    sys.modules["httpx"] = types.ModuleType("httpx")

from app import llm_assist  # noqa: E402

spec = importlib.util.spec_from_file_location("eval_llm", ROOT / "dataset" / "eval_llm.py")
eval_llm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(eval_llm)

ENV_NAMES = ("LLM_API_KEY", "LLM_BASE_URL", "LLM_MODEL", "OPENAI_API_KEY", "OPENAI_BASE_URL", "OPENAI_MODEL", "ASR_API_KEY", "LLM_ASSIST",
             "LLM_REWORD", "LLM_ASSIST_EXAMPLES", "VYAPAR_TODAY")


def slots(**over):
    base = {"quantity": None, "unit": None, "price": None, "currency": None, "price_basis": "unknown", "lead_days": None, "product": None, "intent": "unknown"}
    base.update(over)
    return base


def gold(q, p, basis="per_unit", lead=None, currency="INR", unit="piece"):
    total = None if basis == "unknown" else (p if basis == "total" else q * p)
    return {"unit": unit, "quantity": q, "price_value": p, "currency": currency, "price_basis": basis, "lead_days": lead,
            "expected_total": total, "expected_action": "ask_basis" if basis == "unknown" else "accept"}


class _Resp:
    def __init__(self, payload):
        self.payload, self.status_code = payload, 200

    def raise_for_status(self):
        pass

    def json(self):
        return self.payload


class FakeModel:
    def __init__(self, mapping, delay=0.0):
        self.mapping, self.delay, self.calls = mapping, delay, 0

    async def post(self, url, headers=None, json=None):
        self.calls += 1
        if self.delay:
            await asyncio.sleep(self.delay)
        utterance = __import__("json").loads(json["messages"][-1]["content"])["utterance"]
        return _Resp({"choices": [{"message": {"content": __import__("json").dumps(self.mapping.get(utterance, slots()))}}]})


MISREAD = {"id": "fail-1", "script": "hi-latn", "utterance": "tu 1200 bol aur 50 bhej", "gold": gold(50, 1200, "unknown"), "split": "failures"}
CLEAN = {"id": "syn-1", "script": "en", "utterance": "50 pieces 1200 rupees each 2 weeks", "gold": gold(50, 1200, "per_unit", 14), "split": "dev"}
TRAP = {"id": "syn-2", "script": "en", "utterance": "40 pieces 500 rupees each 7", "gold": gold(40, 500, "per_unit"), "split": "dev"}


class Case(unittest.TestCase):
    def setUp(self):
        self._saved = {k: os.environ.get(k) for k in ENV_NAMES}
        for k in ENV_NAMES:
            os.environ.pop(k, None)
        os.environ.update({"LLM_API_KEY": "fake-eval-key", "LLM_BASE_URL": "https://llm.example/v1", "LLM_MODEL": "test-model", "VYAPAR_TODAY": "2026-12-11"})
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(self._restore)

    def _restore(self):
        for k, v in self._saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def write(self, name, rows):
        (self.dir / name).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")

    def run_eval(self, model, *argv):
        lines = []
        code = eval_llm.main(["--dataset-dir", str(self.dir), *argv], client=model, out=lines.append)
        return code, "\n".join(lines)


class TestTheScoring(unittest.TestCase):
    def test_a_request_to_repeat_is_asked_not_an_answer(self):
        o = eval_llm.read({"entities": {"quantity": None, "price": None, "timeline": None}, "needs_clarification": True})
        self.assertEqual((o["asked"], o["clarify"], o["total"]), (True, True, None))

    def test_correct_means_the_right_numbers_and_an_unknown_basis_asked_not_guessed(self):
        g = gold(50, 1200, "unknown")
        self.assertTrue(eval_llm.correct({"q": 50, "p": 1200, "cur": "INR", "lead": None, "asked": True, "total": None}, g))
        self.assertFalse(eval_llm.correct({"q": 50, "p": 1200, "cur": "INR", "lead": None, "asked": False, "total": 60000}, g), "a guess")
        g2 = gold(50, 1200, "per_unit", 14)
        self.assertTrue(eval_llm.correct({"q": 50, "p": 1200, "cur": "INR", "lead": 14, "asked": False, "total": 60000}, g2))
        self.assertFalse(eval_llm.correct({"q": 50, "p": 1200, "cur": "INR", "lead": 7, "asked": False, "total": 60000}, g2))

    def test_the_three_gate_numbers_are_the_datasets_own(self):
        right = ({"asked": False, "total": 60000}, gold(50, 1200))
        wrong = ({"asked": False, "total": 1}, gold(50, 1200))
        silent = ({"asked": False, "total": None}, gold(50, 1200, "unknown"))
        over = ({"asked": True, "total": None}, gold(50, 1200))
        s = eval_llm.score([right, wrong, silent, over])
        self.assertEqual((s["wrong_total"], s["answered"], s["silent"], s["unk_n"], s["over_ask"], s["known_n"]), (1, 2, 1, 1, 1, 3))
        self.assertAlmostEqual(s["wrong_total_rate"], 0.5)

    def test_percentiles(self):
        self.assertEqual((eval_llm.percentile([10, 20, 30, 40, 50], 50), eval_llm.percentile([10, 20, 30, 40, 50], 95)), (30, 50))
        self.assertIsNone(eval_llm.percentile([], 50))


class TestTheComparison(Case):
    def test_without_a_model_it_skips_and_claims_nothing(self):
        os.environ.pop("LLM_API_KEY")
        code, text = self.run_eval(None)
        self.assertEqual(code, 0)
        self.assertIn("SKIPPED", text)
        self.assertNotIn("wrong_total", text)

    def test_a_phrase_the_rules_misread_is_covered_after_a_yes_and_nothing_else_moves(self):
        self.write("negotiation_gold.jsonl", [CLEAN])
        self.write("failures.jsonl", [MISREAD])
        model = FakeModel({MISREAD["utterance"]: slots(quantity=50, price=1200, intent="quote")})
        code, text = self.run_eval(model)
        self.assertEqual(code, 0, text)
        self.assertIn("coverage (read correctly after a yes): 1/1 = 100.0%", text)
        self.assertRegex(text, r"silent_guess\s+1\.0000 \(\s*1\)\s+0\.0000 \(\s*0\)")        # the rules guessed per piece; after a yes it is asked
        self.assertRegex(text, r"wrong_total\s+0\.0000 \(\s*0\)\s+0\.0000 \(\s*0\)")
        self.assertIn("shown 1 suggestion(s): 1 right, 0 wrong", text)
        self.assertIn("GATE PASSED", text)
        self.assertEqual(model.calls, 1, "the clean row never reaches the model")
        self.assertIn("latency of the model's answers: p50", text)

    def test_a_validated_but_wrong_suggestion_that_is_confirmed_fails_the_gate(self):
        self.write("negotiation_gold.jsonl", [TRAP])
        model = FakeModel({TRAP["utterance"]: slots(quantity=7, unit="piece", price=500, currency="INR", price_basis="unit", intent="quote")})
        code, text = self.run_eval(model)
        self.assertEqual(code, 1, text)
        self.assertRegex(text, r"wrong_total\s+0\.0000 \(\s*0\)\s+1\.0000 \(\s*1\)")
        self.assertIn("1 wrong (passed the checks but the reading is wrong)", text)
        self.assertIn("GATE FAILED: the assist raised wrong_total from 0 to 1", text)
        self.assertIn("syn-2", text)

    def test_a_careful_artisan_who_only_confirms_right_suggestions_does_not_trip_it(self):
        self.write("negotiation_gold.jsonl", [TRAP])
        model = FakeModel({TRAP["utterance"]: slots(quantity=7, unit="piece", price=500, currency="INR", price_basis="unit", intent="quote")})
        code, text = self.run_eval(model, "--confirm", "correct")
        self.assertEqual(code, 0, text)
        self.assertIn("only a right suggestion is confirmed (upper bound)", text)

    def test_a_hallucination_is_refused_by_the_checks_and_changes_nothing(self):
        self.write("negotiation_gold.jsonl", [TRAP])
        model = FakeModel({TRAP["utterance"]: slots(quantity=7, price=999, intent="quote")})
        code, text = self.run_eval(model)
        self.assertEqual(code, 0, text)
        self.assertIn("refused by the checks 1", text)
        self.assertIn("shown 0 suggestion(s)", text)

    def test_the_model_is_asked_only_where_the_app_would_ask_it(self):
        self.write("negotiation_gold.jsonl", [CLEAN, CLEAN | {"id": "syn-3"}])
        model = FakeModel({})
        code, text = self.run_eval(model)
        self.assertEqual((code, model.calls), (0, 0))
        self.assertIn("latency: no model call was made", text)
        self.assertIn("no such rows", text)

    def test_the_call_cap_is_obeyed_and_reported(self):
        self.write("failures.jsonl", [MISREAD | {"id": f"fail-{i}", "utterance": f"tu 1200 bol aur 5{i} bhej"} for i in range(3)])
        model = FakeModel({})
        code, text = self.run_eval(model, "--max-calls", "1")
        self.assertEqual(model.calls, 1)
        self.assertIn("2 rows were not asked because of the --max-calls cap", text)

    def test_a_slow_model_shows_in_the_latency(self):
        self.write("failures.jsonl", [MISREAD])
        model = FakeModel({MISREAD["utterance"]: slots(quantity=50, price=1200, intent="quote")}, delay=0.05)
        _, text = self.run_eval(model)
        self.assertRegex(text, r"p50 \d+ ms, p95 \d+ ms over 1 calls")


class TestTheInputsAndTheEnvironment(Case):
    def test_a_bad_heldout_file_stops_it_before_anything_is_scored(self):
        self.write("negotiation_gold.jsonl", [CLEAN])
        self.write("heldout.jsonl", [{"id": "ho-1", "utterance": "hello"}])
        (self.dir / "heldout.schema.json").write_text((ROOT / "dataset" / "heldout.schema.json").read_text(encoding="utf-8"), encoding="utf-8")
        model = FakeModel({})
        code, text = self.run_eval(model)
        self.assertEqual(code, 2)
        self.assertIn("HELD-OUT SET", text)
        self.assertEqual(model.calls, 0)

    def test_a_valid_heldout_row_is_included_and_the_key_is_not_lost_by_loading_it(self):
        self.write("negotiation_gold.jsonl", [CLEAN])
        (self.dir / "heldout.schema.json").write_text((ROOT / "dataset" / "heldout.schema.json").read_text(encoding="utf-8"), encoding="utf-8")
        self.write("heldout.jsonl", [{"id": "ho-1", "script": "en", "utterance": "thirty pieces nine hundred rupees each three weeks",
                                      "gold": gold(30, 900, "per_unit", 21), "split": "heldout", "source": "hand_written", "author": "test author",
                                      "author_tuned_parser": False, "written_on": "2026-12-12"}])
        rows, counts, problems = eval_llm.load_rows(self.dir, "all", 0)
        self.assertEqual((problems, counts), ([], {"negotiation_gold.jsonl": 1, "heldout.jsonl": 1}))
        self.assertEqual(os.environ.get("LLM_API_KEY"), "fake-eval-key", "importing the held-out validator clears the keys; they must be restored")

    def test_the_rules_arm_is_the_deterministic_engine_whatever_the_environment(self):
        import subprocess

        env = {**os.environ, "LLM_REWORD": "1", "LLM_ASSIST": "1", "LLM_API_KEY": "fake-eval-key"}
        out = subprocess.run([sys.executable, "-c", "import sys, os; sys.path.insert(0, 'dataset'); sys.path.insert(0, '.'); import eval_llm; "
                              "print(os.environ['LLM_REWORD'], os.environ['LLM_ASSIST'], os.environ['LLM_API_KEY'])"],
                             cwd=ROOT, env=env, capture_output=True, text=True, check=True).stdout.split()
        self.assertEqual(out, ["0", "0", "fake-eval-key"], "a shell with the flags on still scores the plain rules, and the key is left alone")

    def test_the_split_and_the_limit_apply_to_the_gold_file_only(self):
        self.write("negotiation_gold.jsonl", [CLEAN, CLEAN | {"id": "syn-9", "split": "test"}, CLEAN | {"id": "syn-8", "split": "test"}])
        self.write("failures.jsonl", [MISREAD])
        rows, counts, _ = eval_llm.load_rows(self.dir, "test", 1)
        self.assertEqual(counts, {"negotiation_gold.jsonl": 1, "failures.jsonl": 1})

    def test_the_real_dataset_still_loads_and_the_makefile_has_the_target(self):
        rows, counts, problems = eval_llm.load_rows(ROOT / "dataset", "all", 5)
        self.assertEqual((problems, counts["negotiation_gold.jsonl"]), ([], 5))
        make = (ROOT / "Makefile").read_text(encoding="utf-8")
        self.assertIn("eval-llm:\n\t$(PYTHON) dataset/eval_llm.py", make)
        test_target = make.split("test: ")[1].split("\n")[0]
        self.assertNotIn("eval-llm", test_target, "it spends model calls, so it is not part of `make test`")


if __name__ == "__main__":
    unittest.main()
