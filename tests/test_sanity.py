"""V1: the sanity layer, buyer go-aheads, security headers, the container and the SQL whitelists.

What must hold:
* A lot total that does not equal quantity x unit price is asked about ("₹15 each (₹750 total) or ₹100 total?") in en / hi / mr / hr / gu; the
  terms are not marked verified and the send gate stays locked until the question is answered.
* A zero, a minus, an absurd size (limits configurable) or "free" with a quantity is asked about, never quoted. Numbers are Decimal, never float.
* "haan bhej do" / "yes send" are acceptance, "sample bhejo" is a sample request, a terse "150 for 3" is a question: in en / hi / mr / gu.
* The three security headers are on every response and the two-sided demo (same-origin iframes) still works.
* The Dockerfile runs as a non-root user with a HEALTHCHECK; the f-string SQL takes its column names from fixed whitelists.
* S1: no autofocus on /app, the demo tools are collapsed.
"""

import ast
import asyncio
import os
import re
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import confusables, engine, sanity  # noqa: E402

try:
    from fastapi.testclient import TestClient
    import app.main as main_mod

    HAS_FASTAPI = True
except ImportError:
    HAS_FASTAPI = False

LATIN = re.compile(r"[A-Za-z]")
ENV_NAMES = ("SANITY_MAX_QUANTITY", "SANITY_MAX_UNIT_PRICE", "VYAPAR_TODAY")


def run(coro):
    return asyncio.run(coro)


def draft(text, lang="en"):
    os.environ["VYAPAR_TODAY"] = "2026-12-13"
    return run(engine.generate_b2b_draft(text, lang))


def check_of(text, lang="en"):
    return draft(text, lang)["entities"].get("sanity_check")


def choice_of(text, lang="en"):
    result = draft(text, lang)
    found = confusables.find_confirm_choices(result, lang, careful_mode=False, ask_sanity=True)
    return found[0] if found else None


class EnvCase(unittest.TestCase):
    def setUp(self):
        self._saved = {k: os.environ.get(k) for k in ENV_NAMES}
        for k in ENV_NAMES:
            os.environ.pop(k, None)
        self.addCleanup(self._restore)

    def _restore(self):
        for k, v in self._saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


class TestTheArithmetic(EnvCase):
    def test_a_total_that_is_not_quantity_times_price_is_asked_about_in_every_language(self):
        cases = {
            "en": "50 pieces 15 rupees each 100 total",
            "hi": "50 पीस 15 रुपये प्रति पीस कुल 100 रुपये",
            "mr": "50 नग 15 रुपये प्रत्येकी एकूण 100 रुपये",
            "hr": "50 पीस 15 रुपये प्रति पीस कुल 100 रुपये",
            "gu": "૫૦ પીસ ૧૫ રૂપિયા દરેક કુલ ૧૦૦ રૂપિયા",
        }
        for lang, text in cases.items():
            c = choice_of(text, lang)
            self.assertIsNotNone(c, lang)
            self.assertEqual((c["kind"], c["sanity_kind"], c["term"]), ("sanity", "total_mismatch", "sanity"), lang)
            self.assertEqual([o["value"] for o in c["options"]], ["unit", "total"])
            for amount in ("₹15", "₹750", "₹100"):
                self.assertIn(amount, c["spoken_question"], (lang, c["spoken_question"]))
            self.assertEqual(c["question_en"], "₹15 each (₹750 total) or ₹100 total? Which one is right?")
            if lang != "en":
                self.assertTrue(re.search(r"[\u0900-\u0DFF]", c["spoken_question"]), "the question is in the artisan's own language")

    def test_per_set_and_total_cues(self):
        c = choice_of("5 sets 200 rupees per set 500 total")
        self.assertEqual(c["sanity_kind"], "total_mismatch")
        self.assertIn("₹1,000", c["question_en"])

    def test_the_order_of_the_two_prices_does_not_matter(self):
        c = choice_of("50 pieces total 100 rupees, 15 rupees each")
        self.assertEqual(c["sanity_kind"], "total_mismatch")

    def test_a_consistent_total_is_not_asked_about(self):
        for text in ("50 pieces ₹15 each, total ₹750", "50 pieces 15 rupees each 750 total", "total 750 rupees, 50 pieces, 15 each"):
            self.assertIsNone(check_of(text), text)

    def test_rounding_is_allowed(self):
        self.assertIsNone(check_of("3 pieces 33.33 rupees each 100 total"))     # 99.99 vs 100
        self.assertIsNone(check_of("50 pieces 15.01 rupees each 750 total"))    # 750.50 vs 750
        self.assertIsNotNone(check_of("50 pieces 15 rupees each 760 total"), "more than 1% and more than one rupee is a real difference")

    def test_the_quantity_is_not_mistaken_for_a_total(self):
        self.assertIsNone(check_of("total 50 pieces 15 rupees each"))
        self.assertIsNone(check_of("50 pieces total 750 rupees"))

    def test_the_terms_are_not_verified_and_the_gate_stays_locked_until_it_is_answered(self):
        if not HAS_FASTAPI:
            self.skipTest("fastapi not installed")
        with tempfile.TemporaryDirectory() as tmp:
            old = main_mod.DB_PATH
            main_mod.DB_PATH = Path(tmp) / "t.db"
            try:
                main_mod._rate_buckets.clear()
                main_mod.init_db()
                client, h = TestClient(main_mod.app), {"X-Device-Id": "sanity-device"}
                r = client.post("/api/draft", headers=h, json={"transcript": "50 pieces 15 rupees each 100 total", "lang": "en"})
                self.assertEqual(r.status_code, 200, r.text)
                data = r.json()
                self.assertEqual(data["confirm_choices"][0]["kind"], "sanity")
                self.assertIs(data["verification"]["verified"], False, "not marked verified")
                self.assertEqual(data["verification"]["sanity_hold"], "total_mismatch")
                self.assertEqual(client.post("/api/confirm", headers=h, json={"draft_id": data["draft_id"]}).status_code, 409,
                                 "the send gate is locked server-side too")
                # "edit" leaves the question open
                again = client.post("/api/resolve-choice", headers=h, json={
                    "draft_id": data["draft_id"], "entities": data["entities"], "chosen_term": "sanity", "chosen_option": "total", "lang": "en"})
                self.assertEqual(again.status_code, 200, again.text)
                solved = again.json()
                self.assertEqual(solved["confirm_choices"], [])
                self.assertIsNone(solved["entities"]["sanity_check"])
                self.assertEqual((solved["entities"]["price"], solved["entities"]["price_scope"]), ("₹100", "total"))
                self.assertEqual(solved["order_total"]["plain_total"], "₹100")
                self.assertTrue(solved["verification"]["verified"])
                ok = client.post("/api/confirm", headers=h, json={"draft_id": solved["draft_id"]})
                self.assertEqual(ok.status_code, 200, ok.text)
            finally:
                main_mod.DB_PATH = old

    def test_answering_per_piece_keeps_the_unit_price_and_the_computed_total(self):
        result = draft("50 pieces 15 rupees each 100 total")
        updated = confusables.apply_chosen_term(result["entities"], "sanity", 0, "unit")
        again = run(engine.regenerate_draft_from_entities(updated, raw_transcript="x", lang="en")) if asyncio.iscoroutinefunction(
            engine.regenerate_draft_from_entities) else engine.regenerate_draft_from_entities(updated, raw_transcript="x", lang="en")
        self.assertIsNone(again["entities"]["sanity_check"])
        self.assertEqual((again["entities"]["price"], again["entities"]["price_scope"]), ("₹15", "unit"))
        self.assertEqual(again["order_total"]["plain_total"], "₹750")

    def test_edit_leaves_the_question_open(self):
        result = draft("50 pieces 15 rupees each 100 total")
        same = confusables.apply_chosen_term(result["entities"], "sanity", 0, "edit")
        self.assertEqual(same["sanity_confirmed"], [])


class TestZeroAndMagnitude(EnvCase):
    def test_zero_negative_and_free_are_asked_about(self):
        expect = {
            "0 pieces 500 rupees each": "zero_quantity",
            "20 pieces 0 rupees each": "zero_price",
            "-5 pieces 100 rupees each": "negative_number",
            "minus 5 pieces 100 rupees each": "negative_number",
            "50 pieces free": "free_price",
            "50 piece muft": "free_price",
            "50 पीस मुफ्त": "free_price",
            "५० नग मोफत": "free_price",
            "૫૦ પીસ મફત": "free_price",
        }
        for text, kind in expect.items():
            c = check_of(text, "hi")
            self.assertIsNotNone(c, text)
            self.assertEqual(c["kind"], kind, text)
            self.assertTrue(c["needs_confirm"])

    def test_the_questions_are_spoken_in_the_artisans_language(self):
        for lang in ("hi", "mr", "hr", "gu"):
            c = choice_of("0 pieces 500 rupees each", lang)
            self.assertEqual(c["sanity_kind"], "zero_quantity")
            self.assertTrue(re.search(r"[\u0900-\u0DFF]", c["spoken_question"]), lang)
            self.assertEqual([o["value"] for o in c["options"]], ["confirm", "edit"])
        free = choice_of("50 pieces free", "mr")
        self.assertIn("मोफत", free["spoken_question"])

    def test_the_new_native_strings_are_native_script_only(self):
        for lang in ("hi", "mr", "hr", "gu"):
            for key, text in sanity.PACKS[lang].items():
                self.assertFalse(LATIN.search(re.sub(r"\{[a-z_]+\}", "", text)), (lang, key, text))     # {placeholders} are filled with digits
        self.assertEqual(set(sanity.PACKS["hi"]), set(sanity.PACKS["en"]))
        for lang in ("mr", "hr", "gu"):
            self.assertEqual(set(sanity.PACKS[lang]), set(sanity.PACKS["en"]), lang)

    def test_an_absurd_size_is_asked_about_and_the_limits_are_inclusive(self):
        self.assertEqual(check_of("1000001 pieces 10 rupees each")["kind"], "huge_quantity")
        self.assertIsNone(check_of("1000000 pieces 10 rupees each"), "exactly the limit is allowed")
        self.assertEqual(check_of("10 pieces 10000001 rupees each")["kind"], "huge_price")
        self.assertIsNone(check_of("10 pieces 10000000 rupees each"), "exactly one crore is allowed")

    def test_a_lot_total_is_divided_before_it_is_called_huge(self):
        self.assertIsNone(check_of("1000 pieces total 50000000 rupees"))                 # 50,000 each: fine
        self.assertEqual(check_of("2 pieces total 50000000 rupees")["kind"], "huge_price")  # 2.5 crore each

    def test_the_limits_are_configurable(self):
        os.environ["SANITY_MAX_QUANTITY"] = "100"
        os.environ["SANITY_MAX_UNIT_PRICE"] = "500"
        self.assertEqual(check_of("101 pieces 10 rupees each")["kind"], "huge_quantity")
        self.assertEqual(check_of("10 pieces 501 rupees each")["kind"], "huge_price")
        self.assertIsNone(check_of("100 pieces 500 rupees each"))
        os.environ["SANITY_MAX_QUANTITY"] = "not a number"
        self.assertEqual(sanity.max_quantity(), sanity.DEFAULT_MAX_QUANTITY, "a bad value falls back to the default")

    def test_a_confirmation_counts_until_the_numbers_change(self):
        result = draft("0 pieces 500 rupees each")
        confirmed = confusables.apply_chosen_term(result["entities"], "sanity", 0, "confirm")
        self.assertEqual(confirmed["sanity_confirmed"], ["zero_quantity"])
        self.assertIsNone(engine.regenerate_draft_from_entities(confirmed, raw_transcript="x", lang="en")["entities"]["sanity_check"])
        edited = run(engine.apply_voice_edit("quantity 0 pieces", confirmed, "draft", "en"))
        self.assertEqual(edited["entities"]["sanity_check"]["kind"], "zero_quantity", "new numbers are checked again")
        fixed = run(engine.apply_voice_edit("20 pieces", confirmed, "draft", "en"))
        self.assertIsNone(fixed["entities"]["sanity_check"])

    def test_ordinary_quotes_and_free_delivery_are_left_alone(self):
        for text in ("50 pieces 800 rupees each 2 weeks", "50 pieces 800 rupees each free delivery", "banarasi saree 20 pieces 1500 rupees each"):
            self.assertIsNone(check_of(text), text)

    def test_numbers_are_decimal_never_float(self):
        self.assertNotIn("float(", Path(sanity.__file__).read_text(encoding="utf-8"))
        self.assertEqual(sanity.dec("123456789012345678901234567890 pieces"), Decimal("123456789012345678901234567890"))
        self.assertEqual(engine.compute_order_total("3 pieces", "₹0.1")["plain_total"], "₹0.3", "0.1 x 3 is 0.3, not 0.30000000000000004")
        big = engine.compute_order_total("123456789012 pieces", "₹3")
        self.assertEqual(big["plain_total"], "₹370370367036")
        self.assertEqual(engine.compute_order_total("7 pieces", "₹12345.67")["plain_total"], "₹86419.69")
        self.assertEqual(engine.compute_order_total("10 pieces", "₹100", gst_percent=5)["plain_total"], "₹1050")
        shape = engine.compute_order_total("10 pieces", "₹100", gst_percent=5)
        self.assertEqual({"currency_symbol", "subtotal", "gst_percent", "gst_amount", "grand_total", "plain_total", "formatted_subtotal",
                          "formatted_total"}, set(shape), "same fields as before")
        self.assertEqual(sanity.money(Decimal("12000000")), "₹1,20,00,000")


class TestBuyerGoAheads(EnvCase):
    def read(self, text, lang):
        os.environ["VYAPAR_TODAY"] = "2026-12-13"
        return run(engine.translate_buyer_message(text, lang))

    def test_yes_send_is_acceptance_in_every_language(self):
        for text, lang in (("yes send", "en"), ("Yes, please send", "en"), ("ok send", "en"), ("haan bhej do", "hi"), ("ok bhej do", "hi"),
                           ("हाँ भेज दो", "hi"), ("हो पाठवा", "mr"), ("હા મોકલો", "gu")):
            self.assertEqual(self.read(text, lang)["buyer_intent_primary"], "accept", (text, lang))

    def test_send_sample_is_a_sample_request_in_every_language(self):
        for text, lang in (("send sample first", "en"), ("sample bhejo", "hi"), ("पहले सैंपल भेजो", "hi"), ("आधी नमुना पाठवा", "mr"),
                           ("પહેલા નમૂનો મોકલો", "gu"), ("yes send sample", "en"), ("haan sample bhejo", "hi")):
            self.assertEqual(self.read(text, lang)["buyer_intent_primary"], "sample_request", (text, lang))

    def test_a_go_ahead_with_a_condition_a_question_or_a_refusal_is_not_acceptance(self):
        for text, lang in (("haan bhej do par rate kam karo", "hi"), ("haan bhej do?", "hi"), ("no, don't send", "en"), ("ok send me the price", "en")):
            self.assertNotEqual(self.read(text, lang)["buyer_intent_primary"], "accept", (text, lang))

    def test_a_terse_150_for_3_is_a_question_never_a_guess(self):
        for text, lang in (("150 for 3", "en"), ("3 के 150", "hi"), ("३ चे १५०", "mr"), ("૩ ના ૧૫૦", "gu")):
            r = self.read(text, lang)
            self.assertTrue(r["clarify_question_en"], (text, lang))
            self.assertIn("per piece", r["clarify_question_en"])
            self.assertIsNone((r.get("buyer_entities") or {}).get("quantity"), "no quantity is invented")


@unittest.skipUnless(HAS_FASTAPI, "fastapi not installed")
class TestSecurityHeaders(unittest.TestCase):
    EXPECTED = {"x-content-type-options": "nosniff", "referrer-policy": "strict-origin-when-cross-origin", "x-frame-options": "SAMEORIGIN"}

    def test_every_kind_of_response_carries_the_three_headers(self):
        client = TestClient(main_mod.app)
        for path in ("/", "/app", "/demo", "/api/health", "/static/app.js", "/static/sw.js", "/api/does-not-exist"):
            r = client.get(path)
            for name, value in self.EXPECTED.items():
                self.assertEqual(r.headers.get(name), value, (path, name))

    def test_the_two_sided_demo_still_works_with_same_origin_iframes(self):
        client = TestClient(main_mod.app)
        r = client.get("/demo")
        self.assertEqual(r.status_code, 200)
        self.assertIn("<iframe", r.text)
        self.assertEqual(r.headers["x-frame-options"], "SAMEORIGIN", "SAMEORIGIN, not DENY: the demo embeds /app")
        for src in re.findall(r'<iframe[^>]+src="([^"]+)"', r.text):
            self.assertTrue(src.startswith("/"), f"iframe {src} must be same-origin")
            self.assertEqual(client.get(src).status_code, 200, src)


class TestTheContainer(unittest.TestCase):
    def setUp(self):
        self.dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
        self.compose = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")

    def test_it_runs_as_a_non_root_user(self):
        users = re.findall(r"^USER\s+(\S+)", self.dockerfile, re.M)
        self.assertTrue(users, "no USER line")
        self.assertNotIn(users[-1].lower(), ("root", "0", "0:0"))
        self.assertIn("useradd", self.dockerfile)
        self.assertLess(self.dockerfile.index("chown -R app:app /app/data"), self.dockerfile.index("USER app"))

    def test_it_has_a_healthcheck_against_the_health_endpoint(self):
        m = re.search(r"^HEALTHCHECK\b.*?(?=^\S|\Z)", self.dockerfile, re.M | re.S)
        self.assertIsNotNone(m, "no HEALTHCHECK")
        self.assertIn("/api/health", m.group(0))

    def test_an_old_root_owned_volume_is_handed_over_before_the_app_starts(self):
        self.assertIn("data-perms", self.compose)
        self.assertIn("service_completed_successfully", self.compose)
        self.assertIn('"chown", "-R", "app:app", "/app/data"', self.compose)


class TestTheSqlWhitelists(unittest.TestCase):
    ALLOWED = {"col_name", "col_def", "not_sample", "marks", "', '.join(sets)"}

    def f_string_statements(self):
        found = []
        for path in sorted((ROOT / "app").glob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in ("execute", "executemany", "executescript")
                        and node.args and isinstance(node.args[0], ast.JoinedStr)):
                    names = [ast.unparse(v.value) for v in node.args[0].values if isinstance(v, ast.FormattedValue)]
                    found.append((path.name, node.lineno, names, ast.unparse(node.args[0])))
        return found

    def test_every_f_string_statement_interpolates_only_known_safe_names(self):
        found = self.f_string_statements()
        self.assertGreaterEqual(len(found), 2)
        for name, line, names, _ in found:
            self.assertTrue(set(names) <= self.ALLOWED, f"{name}:{line} interpolates {names}: add a whitelist, then list it here")

    def test_the_two_alter_table_statements_take_their_column_names_from_fixed_lists(self):
        alters = [f for f in self.f_string_statements() if "ALTER TABLE" in f[3]]
        self.assertEqual(len(alters), 2)
        tree = ast.parse((ROOT / "app" / "main.py").read_text(encoding="utf-8"))
        loops = [n for n in ast.walk(tree) if isinstance(n, ast.For) and isinstance(n.iter, ast.Name)
                 and n.iter.id in ("DEALS_EXTRA_COLUMNS", "ORDERS_EXTRA_COLUMNS")]
        self.assertEqual(sorted(n.iter.id for n in loops), ["DEALS_EXTRA_COLUMNS", "ORDERS_EXTRA_COLUMNS"])
        for node in loops:
            self.assertTrue(any("ALTER TABLE" in ast.unparse(c) for c in ast.walk(node) if isinstance(c, ast.JoinedStr)))

    @unittest.skipUnless(HAS_FASTAPI, "fastapi not installed")
    def test_the_lists_are_plain_lowercase_identifiers_and_odd_names_are_refused(self):
        names = list(main_mod.DEALS_EXTRA_COLUMNS) + [n for n, _ in main_mod.ORDERS_EXTRA_COLUMNS]
        self.assertGreater(len(names), 5)
        for n in names:
            self.assertRegex(n, r"^[a-z][a-z0-9_]*$")
            main_mod._assert_safe_identifier(n)
        for bad in ("x; DROP TABLE orders", "a b", "Robert'); --", "", "1abc"):
            with self.assertRaises(RuntimeError):
                main_mod._assert_safe_identifier(bad)


class TestS1(unittest.TestCase):
    def test_no_autofocus_on_the_product_page(self):
        for name in ("index.html", "app.js"):
            self.assertNotRegex((ROOT / "static" / name).read_text(encoding="utf-8"), r"\bautofocus\b|\.focus\(\)\s*;?\s*//\s*autofocus", name)

    def test_the_demo_tools_are_collapsed_by_default(self):
        html = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
        m = re.search(r'<details[^>]*class="demo-tools"[^>]*>', html)
        self.assertIsNotNone(m, "the demo chips must sit inside a <details class=\"demo-tools\">")
        self.assertNotIn(" open", m.group(0), "closed by default")
        self.assertIn("noiseTestBtn", html[m.end():html.index("</details>", m.end())])

    def test_the_microphone_is_the_default_input(self):
        js = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
        self.assertRegex(js, r'inputMode:\s*loadSavedInputMode\(\)')
        self.assertIn('"speak"', js)

    def test_the_cache_version_was_bumped_for_this_change(self):
        n = int(re.search(r"vyapar-voice-shell-v(\d+)", (ROOT / "static" / "sw.js").read_text(encoding="utf-8")).group(1))
        self.assertGreaterEqual(n, 52)


if __name__ == "__main__":
    unittest.main()
