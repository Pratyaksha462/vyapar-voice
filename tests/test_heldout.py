"""L2: the held-out evaluation scaffold.

dataset/heldout.jsonl is empty on purpose and `make eval-heldout` must say "no rows" cleanly. When rows exist they
are validated first (schema, self-consistent gold, not copied from the synthetic set, author did not tune the
parser) and then scored with exactly the same metrics as the synthetic set, reported separately.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVAL = ROOT / "dataset" / "eval_engine.py"
HELDOUT = ROOT / "dataset" / "heldout.jsonl"
SCHEMA = json.loads((ROOT / "dataset" / "heldout.schema.json").read_text(encoding="utf-8"))
GOLD_ROW = json.loads((ROOT / "dataset" / "negotiation_gold.jsonl").read_text(encoding="utf-8").splitlines()[0])


def run_eval(path, *flags):
    env = {k: v for k, v in os.environ.items() if k not in ("OPENAI_API_KEY", "LLM_API_KEY", "ASR_API_KEY", "LLM_ASSIST", "LLM_REWORD")}
    return subprocess.run([sys.executable, str(EVAL), str(path), *flags], capture_output=True, text=True, cwd=ROOT, env=env, timeout=120)


def row(i, utterance, gold, **over):
    base = {
        "id": f"ho-{i:03d}", "script": "en", "utterance": utterance, "gold": gold, "split": "heldout", "source": "hand_written",
        "author": "Test Writer", "author_tuned_parser": False, "written_on": "2026-12-11",
    }
    base.update(over)
    return base


PER_UNIT = {"unit": "saree", "quantity": 4, "price_value": 15000, "currency": "INR", "price_basis": "per_unit", "lead_days": 14,
            "expected_total": 60000, "expected_action": "accept"}
TOTAL = {"quantity": 3, "price_value": 40000, "currency": "INR", "price_basis": "total", "lead_days": None,
         "expected_total": 40000, "expected_action": "accept"}
UNKNOWN = {"quantity": 3, "price_value": 40000, "currency": "INR", "price_basis": "unknown", "lead_days": None,
           "expected_total": None, "expected_action": "ask_basis"}
GOOD = [
    row(1, "bhaiya 4 sarees hain, 15000 each, delivery 2 hafte", PER_UNIT, script="hi-latn"),
    row(2, "Three sarees for 40,000 rupees altogether", TOTAL),
    row(3, "3 sarees 40000 rupees", UNKNOWN),
]


class TempFile:
    def __init__(self, rows, raw=None):
        self.dir = tempfile.TemporaryDirectory()
        self.path = Path(self.dir.name) / "heldout.jsonl"
        self.path.write_text(raw if raw is not None else "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")

    def __enter__(self):
        return self.path

    def __exit__(self, *exc):
        self.dir.cleanup()


class TestScaffold(unittest.TestCase):
    def test_the_file_is_empty_and_the_schema_matches_the_synthetic_gold_block(self):
        self.assertEqual(HELDOUT.read_text(encoding="utf-8"), "")
        gold_props = set(SCHEMA["properties"]["gold"]["properties"])
        self.assertEqual(gold_props, set(GOLD_ROW["gold"]), "the held-out gold block must be the one the metrics read")
        for needed in ("id", "script", "utterance", "gold", "split"):
            self.assertIn(needed, SCHEMA["required"])                    # everything eval_engine reads is required
        self.assertEqual(SCHEMA["properties"]["author_tuned_parser"], {"const": False, "description": SCHEMA["properties"]["author_tuned_parser"]["description"]})
        self.assertEqual(SCHEMA["properties"]["split"], {"const": "heldout"})
        self.assertNotIn("synthetic", SCHEMA["properties"]["source"]["enum"])
        self.assertIn("did NOT tune the parser", SCHEMA["description"])

    def test_empty_prints_no_rows_cleanly(self):
        r = run_eval(HELDOUT, "--heldout")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("no rows", r.stdout)
        self.assertIn("someone who did not tune the parser", r.stdout)
        for noise in ("OVERALL", "GATE", "WRONG TOTAL", "Traceback"):
            self.assertNotIn(noise, r.stdout + r.stderr)

    def test_a_gate_can_never_pass_on_zero_rows(self):
        r = run_eval(HELDOUT, "--heldout", "--max-wrong-total", "0.02")
        self.assertEqual(r.returncode, 1)
        self.assertIn("GATE FAILED", r.stdout)
        self.assertIn("no rows", r.stdout)
        with TempFile([], raw="") as empty:                                   # the synthetic gate had the same hole
            plain = run_eval(empty, "--max-wrong-total", "0.02", "--max-silent-guess", "0.02")
        self.assertEqual(plain.returncode, 1)
        self.assertNotIn("GATE PASSED", plain.stdout)

    @unittest.skipUnless(shutil.which("make"), "make not installed")
    def test_make_eval_heldout(self):
        r = subprocess.run(["make", "eval-heldout", f"PYTHON={sys.executable}"], capture_output=True, text=True, cwd=ROOT, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("no rows", r.stdout)
        makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
        self.assertRegex(makefile, r"(?m)^\.PHONY:.*\beval-heldout\b")
        self.assertRegex(makefile, r"(?m)^test:.*\beval-heldout\b")
        self.assertIn("--heldout", makefile)


class TestScoring(unittest.TestCase):
    def test_valid_rows_get_the_same_metrics_as_the_synthetic_set_but_labelled_held_out(self):
        with TempFile(GOOD) as path:
            r = run_eval(path, "--heldout")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        out = r.stdout
        self.assertIn("HELD-OUT SET (never used for tuning)", out)
        for column in ("WRONG TOTAL", "SILENT GUESS", "OVER-ASK", "qty", "price", "cur", "lead"):
            self.assertIn(column, out)
        for sliced in ("ALL", "basis:per_unit", "basis:total", "basis:unknown", "hi-latn", "en"):
            self.assertIn(sliced, out)
        self.assertIn("HELD-OUT OVERALL  wrong_total=0.0000  silent_guess=0.0000  over_ask=0.0000  (n=3, split=all)", out)
        synthetic = run_eval(ROOT / "dataset" / "negotiation_gold.jsonl")
        self.assertNotIn("HELD-OUT", synthetic.stdout)                       # the two reports never mix
        self.assertIn("n=1500", synthetic.stdout)

    def test_a_real_misread_is_reported_not_hidden(self):
        wrong = row(9, "4 sarees 15000 each", {**PER_UNIT, "expected_total": 60000, "price_value": 15000, "quantity": 5})
        wrong["gold"]["expected_total"] = 75000          # gold says 5 x 15000
        with TempFile([wrong]) as path:
            r = run_eval(path, "--heldout", "--show-failures", "3")
        self.assertEqual(r.returncode, 0)
        self.assertIn("WRONG TOTAL", r.stdout)
        self.assertIn("[WRONG TOTAL] ho-009", r.stdout)
        self.assertNotIn("HELD-OUT OVERALL  wrong_total=0.0000", r.stdout)

    def test_gates_still_work_on_held_out_rows(self):
        wrong = row(9, "4 sarees 15000 each", {**PER_UNIT, "quantity": 5, "expected_total": 75000})
        with TempFile([wrong]) as path:
            r = run_eval(path, "--heldout", "--max-wrong-total", "0.02")
        self.assertEqual(r.returncode, 1)
        self.assertIn("GATE FAILED", r.stdout)


class TestRulesAreEnforced(unittest.TestCase):
    def problems(self, rows=None, raw=None):
        with TempFile(rows or [], raw=raw) as path:
            r = run_eval(path, "--heldout")
        return r.returncode, r.stdout

    def test_invalid_rows_stop_the_run_with_line_numbers_and_nothing_is_scored(self):
        bad = row(1, "short", {**PER_UNIT, "currency": "EUR"}, source="synthetic", split="test", author="A", author_tuned_parser=True,
                  written_on="yesterday", id="syn-9")
        code, out = self.problems([bad], raw=json.dumps(bad) + "\nnot json at all\n")
        self.assertEqual(code, 2)
        for fragment in ("line 1: row.id", "line 1: row.gold.currency", "line 1: row.split", "line 1: row.source", "line 1: row.author",
                         "line 1: row.author_tuned_parser", "line 1: row.written_on", "line 2: not valid JSON", "nothing was scored"):
            self.assertIn(fragment, out)
        self.assertNotIn("OVERALL", out)

    def test_the_author_must_attest_they_did_not_tune_the_parser(self):
        code, out = self.problems([row(1, "4 sarees 15000 each", PER_UNIT, author_tuned_parser=True)])
        self.assertEqual(code, 2)
        self.assertIn("author_tuned_parser: must be False", out)
        missing = dict(row(1, "4 sarees 15000 each", PER_UNIT))
        del missing["author_tuned_parser"]
        code, out = self.problems([missing])
        self.assertEqual(code, 2)
        self.assertIn("missing required field 'author_tuned_parser'", out)

    def test_rows_copied_from_the_synthetic_set_are_refused(self):
        code, out = self.problems([row(1, GOLD_ROW["utterance"], PER_UNIT, script=GOLD_ROW["script"])])
        self.assertEqual(code, 2)
        self.assertIn("copied from the synthetic set", out)
        code, out = self.problems([row(1, GOLD_ROW["utterance"].upper() + " ", PER_UNIT)])         # case and spacing do not hide a copy
        self.assertEqual(code, 2)

    def test_duplicate_ids_and_inconsistent_gold_are_refused(self):
        code, out = self.problems([row(1, "first row 4 sarees 15000 each", PER_UNIT), row(1, "second row 3 sarees 40000 total", TOTAL)])
        self.assertEqual(code, 2)
        self.assertIn("is used twice", out)
        for label, gold, fragment in (
            ("per piece total", {**PER_UNIT, "expected_total": 61000}, "expected_total must equal quantity x price_value"),
            ("total", {**TOTAL, "expected_total": 41000}, "expected_total must equal price_value"),
            ("unknown with a total", {**UNKNOWN, "expected_total": 40000}, "'unknown' needs expected_total null"),
            ("unknown with accept", {**UNKNOWN, "expected_action": "accept"}, "needs expected_action 'ask_basis'"),
            ("known with no total", {**TOTAL, "expected_total": None}, "needs a numeric expected_total"),
        ):
            code, out = self.problems([row(1, f"a brand new utterance {label}", gold)])
            self.assertEqual(code, 2, label)
            self.assertIn(fragment, out, label)

    def test_unknown_fields_and_bad_types_are_refused(self):
        code, out = self.problems([row(1, "4 sarees 15000 each", PER_UNIT, extra="x")])
        self.assertEqual((code, "unexpected field 'extra'" in out), (2, True))
        code, out = self.problems([row(1, "4 sarees 15000 each", {**PER_UNIT, "quantity": "four"})])
        self.assertEqual((code, "row.gold.quantity: expected integer/null" in out), (2, True))
        code, out = self.problems([row(1, "4 sarees 15000 each", {k: v for k, v in PER_UNIT.items() if k != "lead_days"})])
        self.assertEqual((code, "missing required field 'lead_days'" in out), (2, True))

    def test_the_rule_is_written_down_where_people_will_read_it(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        dataset_readme = (ROOT / "dataset" / "README.md").read_text(encoding="utf-8")
        for text in (readme, dataset_readme):
            self.assertIn("someone who did not tune the parser", text)
            self.assertIn("make eval-heldout", text)
        self.assertIn("no held-out number should be quoted", readme)
        self.assertIn("Never tune on it", dataset_readme)


if __name__ == "__main__":
    unittest.main()
