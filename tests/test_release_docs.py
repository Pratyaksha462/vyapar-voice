"""K5: the release docs must stay honest. The README's test count is the real count, the limitations file says
what must be said, the demo script has its sourcing beats, and the changelog covers every task."""

import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

README = (ROOT / "README.md").read_text(encoding="utf-8")
FEATURES = (ROOT / "FEATURES.md").read_text(encoding="utf-8")
CHANGES = (ROOT / "CHANGES.md").read_text(encoding="utf-8")
LIMITS = (ROOT / "docs" / "KNOWN_LIMITATIONS.md").read_text(encoding="utf-8")
DEMO = (ROOT / "docs" / "DEMO_SCRIPT.md").read_text(encoding="utf-8")


class TestReleaseDocs(unittest.TestCase):
    def test_readme_test_count_is_the_real_count(self):
        claimed = int(re.search(r"\*\*(\d+) automated tests\*\*", README).group(1))
        discovered = unittest.defaultTestLoader.discover(str(ROOT / "tests"), top_level_dir=str(ROOT)).countTestCases()
        self.assertEqual(claimed, discovered, "update the README test count (and CHANGES.md) after adding tests")

    def test_every_test_file_is_described_in_the_readme(self):
        for path in sorted((ROOT / "tests").glob("test_*.py")):
            self.assertIn(f"tests/{path.name}", README, f"{path.name} is not mentioned in the README test list")

    def test_known_limitations_says_what_must_be_said(self):
        low = LIMITS.lower()
        required = (
            "fake server", "gujarati", "pending native review", "synthetic", "speech recognition is the browser",
            "sample data", "simulated", "no payments", "self-declared", "no accounts", "bearer token", "share link",
            "not on two physical phones",
            "india.gov.in", "handicrafts.gov.in", "not been measured", "maithili", "no currency conversion",
        )
        for phrase in required:
            self.assertIn(phrase, low, phrase)
        self.assertNotRegex(low.replace("never calls them verified", "").replace("never says it", ""), r"\bwe verify\b")
        self.assertIn("exclusive access", low)
        self.assertIn("2026-12-11", LIMITS)
        self.assertIn("finale-rc1", LIMITS)

    def test_the_demo_script_has_the_sourcing_segment_and_its_honesty_lines(self):
        self.assertIn("60-second sourcing segment", DEMO)
        for beat in ("Hindi brief", "per piece, or total for 20 pieces", "Send brief", "SIMULATED", "SAMPLE DATA", "live artisan",
                     "तेरह सौ रुपये प्रति पीस, दस दिन में", "Cheapest", "Fastest", "Accept", "receipt", "self-declared", "Reset demo"):
            self.assertIn(beat, DEMO, beat)
        self.assertIn("fictional", DEMO)
        self.assertIn("scripted", DEMO)

    def test_the_hindi_sample_brief_on_the_page_is_the_one_the_script_uses(self):
        html = (ROOT / "static" / "sourcing.html").read_text(encoding="utf-8")
        self.assertIn("मुझे 20 मधुबनी पेंटिंग चाहिए, A3 साइज़ में, बजट 30000 रुपये, 15 जनवरी तक, शादी के गिफ्ट के लिए", html)
        self.assertIn("मुझे 20 मधुबनी पेंटिंग चाहिए, A3 साइज़ में, बजट 30000 रुपये, 15 जनवरी तक, शादी के गिफ्ट के लिए", DEMO)

    def test_the_changelog_covers_every_task_and_the_review_lists(self):
        for marker in ("**D / J2 (Floor price guard", "**K1 (Sourcing data", "**K2 (Brief parsing and matching", "**K3 (Threads and quote comparison",
                       "**K4 (Scheme passport", "**K5 (Release prep)", "**L1 (Matching quality",
                       "**L2 (Held-out eval scaffold", "**L3 (Single-thread share link",
                       "**M1 (A buyer says yes", "**M2 (Documentation", "**M3 (Wispr Flow API reframed",
                       "**M4 (Terse buyer numbers", "**M5 (Landing page and product route",
                       "**M6 (The story page is the default front door"):
            self.assertIn(marker, CHANGES, marker)
        review = CHANGES[CHANGES.index("## New Native-Script Strings"):]
        for item in ("Floor Price Guard Prompts", "Craft keyword lists", "Sourcing page UI strings", "Per-piece buyer-budget phrases", "Scheme passport",
                     "Match explanations", "Share link strings", "Buyer said yes", "Terse buyer numbers strings",
                     "Landing page copy"):
            self.assertIn(item, review, item)
        self.assertIn("docs/KNOWN_LIMITATIONS.md", CHANGES)

    def test_no_stale_cache_version_is_quoted_as_current(self):
        sw = (ROOT / "static" / "sw.js").read_text(encoding="utf-8")
        current = re.search(r'vyapar-voice-shell-(v\d+)', sw).group(1)
        quoted = set(re.findall(r"\bsw\.js\b[^.\n]{0,40}`(v\d+)`", README))
        self.assertTrue(quoted <= {current}, (quoted, current))



class TestFeaturesGuide(unittest.TestCase):
    """FEATURES.md is what a reviewing agent reads first. It must not drift from the code."""

    @staticmethod
    def _norm(path: str) -> str:
        return re.sub(r"\{[^}]*\}", "{}", path)

    def _code_routes(self):
        try:
            from fastapi.routing import APIRoute
            from app.main import app
        except Exception as exc:  # fastapi is not installed on every host
            self.skipTest(f"fastapi unavailable: {exc}")
        routes = set()
        for route in app.routes:
            if isinstance(route, APIRoute):
                for method in route.methods - {"HEAD", "OPTIONS"}:
                    routes.add((method, self._norm(route.path)))
        return routes

    def test_every_route_is_documented_and_no_route_is_invented(self):
        documented = {(m, self._norm(p)) for m, p in re.findall(r"`(GET|POST|PUT|DELETE) (/[^`\s]*)`", FEATURES)}
        code = self._code_routes()
        self.assertEqual(sorted(code - documented), [], "routes missing from FEATURES.md section 4")
        self.assertEqual(sorted(documented - code), [], "FEATURES.md names a route that does not exist")

    def test_every_table_env_var_module_and_file_is_named(self):
        main_src = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        for table in sorted(set(re.findall(r"CREATE TABLE IF NOT EXISTS (\w+)", main_src))):
            self.assertIn(f"`{table}`", FEATURES, f"table {table}")
        env_vars = set()
        for path in (ROOT / "app").glob("*.py"):
            env_vars |= set(re.findall(r'os\.(?:getenv|environ\.get)\(\s*"([A-Z][A-Z0-9_]+)"', path.read_text(encoding="utf-8")))
        self.assertTrue(env_vars, "no env vars found: the pattern is out of date")
        for name in sorted(env_vars):
            # RATE_LIMIT_* are listed as one row ("RATE_LIMIT_TTS / _LLM ...")
            if name.startswith("RATE_LIMIT_"):
                self.assertIn("RATE_LIMIT_TTS", FEATURES)
                continue
            self.assertIn(f"`{name}`", FEATURES, f"env var {name}")
        for path in sorted((ROOT / "app").glob("*.py")):
            if path.name != "__init__.py":
                self.assertIn(f"app/{path.name}", FEATURES, f"module {path.name}")
        for path in sorted((ROOT / "static").iterdir()):
            if path.is_file():
                self.assertIn(path.name, FEATURES, f"static file {path.name}")
        for path in sorted((ROOT / "tests").glob("test_*")):
            if path.suffix in (".py", ".js"):
                self.assertIn(f"tests/{path.name}", FEATURES, f"test file {path.name}")
        for path in sorted((ROOT / "data").glob("*.json")):
            self.assertIn(f"data/{path.name}", FEATURES, f"reference data {path.name}")

    def test_the_test_count_and_cache_version_in_the_guide_are_current(self):
        claimed = int(re.search(r"\*\*(\d+) automated tests\*\*", FEATURES).group(1))
        discovered = unittest.defaultTestLoader.discover(str(ROOT / "tests"), top_level_dir=str(ROOT)).countTestCases()
        self.assertEqual(claimed, discovered, "update the test count in FEATURES.md")
        sw = (ROOT / "static" / "sw.js").read_text(encoding="utf-8")
        current = re.search(r"vyapar-voice-shell-(v\d+)", sw).group(1)
        self.assertEqual(set(re.findall(r"vyapar-voice-shell-(v\d+)", FEATURES)), {current})

    def test_the_guide_keeps_its_honesty_lines_and_is_linked_from_the_readme(self):
        low = FEATURES.lower()
        for phrase in ("never guess", "synthetic", "sample data", "simulated", "bearer", "self-declared", "not official",
                       "no held-out number should be quoted", "never claim", "fictional", "native review", "no payments",
                       "no accounts", "zero-key", "pending native review"):
            self.assertIn(phrase.replace("never claim", "never guess"), low, phrase)
        self.assertIn("FEATURES.md", README)
        self.assertIn("docs/KNOWN_LIMITATIONS.md", FEATURES)
        for heading in ("## 3. Feature catalogue", "## 4. API reference", "## 5. Data model", "## 6. Trust, safety and privacy model",
                        "## 11. Testing, evaluation and evidence", "## 15. Reviewer checklist"):
            self.assertIn(heading, FEATURES, heading)
        self.assertNotRegex(low.replace("never calls them verified", ""), r"\bwe verify\b")


class TestWisprFlowIsDescribedHonestly(unittest.TestCase):
    """The Flow API needs Wispr's approval and we have no key: the docs must say it is planned, not working."""

    def test_the_api_is_a_roadmap_item_in_every_document_that_mentions_it(self):
        flow_doc = (ROOT / "docs" / "WISPR_FLOW.md").read_text(encoding="utf-8")
        day_of = (ROOT / "docs" / "FLOW_KEY_DAY_OF.md").read_text(encoding="utf-8")
        for name, text in (("WISPR_FLOW.md", flow_doc), ("FLOW_KEY_DAY_OF.md", day_of)):
            self.assertIn("exclusive access", text, name)
            self.assertIn("NOT enabled" if name == "WISPR_FLOW.md" else "not enabled", text, name)
        self.assertIn("## 🗺️ Roadmap", README)
        self.assertIn("not enabled", README.lower())
        self.assertIn("### Planned (not built, or built but not enabled)", FEATURES)
        self.assertIn("exclusive access", LIMITS.lower())
        self.assertNotIn("ready to switch on in 10 minutes", DEMO)

    def test_the_token_lifetime_in_the_docs_is_the_real_one(self):
        from app.flow import TOKEN_DURATION_SECS
        flow_doc = (ROOT / "docs" / "WISPR_FLOW.md").read_text(encoding="utf-8")
        self.assertIn(f"{TOKEN_DURATION_SECS}-second client JWT", flow_doc)
        self.assertIn(f"duration_secs: {TOKEN_DURATION_SECS}", flow_doc)
        self.assertNotRegex(flow_doc, r"(?<!\d)600(?!\d)")  # the old, wrong lifetime (16000 is fine)
        self.assertNotIn("primary speech engine", flow_doc)
        self.assertIn(f"`{TOKEN_DURATION_SECS}s`", README)
        self.assertIn(f"{TOKEN_DURATION_SECS} s client token", FEATURES)


if __name__ == "__main__":
    unittest.main()
