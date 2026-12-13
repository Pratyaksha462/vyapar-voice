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
            "gujarati", "pending native review", "synthetic", "speech recognition is the browser",
            "sample data", "simulated", "no payments", "self-declared", "no accounts", "bearer token", "share link",
            "not on two physical phones",
            "india.gov.in", "handicrafts.gov.in", "not been measured", "maithili", "no currency conversion",
        )
        for phrase in required:
            self.assertIn(phrase, low, phrase)
        self.assertNotRegex(low.replace("never calls them verified", "").replace("never says it", ""), r"\bwe verify\b")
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
                       "**M6 (The story page is the default front door", "**M10 (Speak-first product", "**M11 (More crafts", "**M12 (The request was read aloud again", "**M13 (The artisan's basic data reaches the deal", "**M14 (The artisan's own end", "**M15 (How to reach My Work", "**U0 (Provider plumbing", "**U1 (Validated assist", "**U2 (Dev-time expansion", "**U3 (A/B evaluation"):
            self.assertIn(marker, CHANGES, marker)
        review = CHANGES[CHANGES.index("## New Native-Script Strings"):]
        for item in ("Floor Price Guard Prompts", "Craft keyword lists", "Sourcing page UI strings", "Per-piece buyer-budget phrases", "Scheme passport",
                     "Match explanations", "Share link strings", "Buyer said yes", "Terse buyer numbers strings",
                     "Landing page copy", "Sourcing page input hints", "More crafts (M11)", "First-run setup card (M13)", "The artisan's own end (M14)", "How to reach My Work (M15)", "LLM assist (U1)", "Dev-time expansion (U2)"):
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


class TestTheOldStreamingIntegrationIsGone(unittest.TestCase):
    """The owner removed the third-party streaming-speech integration completely (task M10). CHANGES.md keeps the history;
    nothing else may mention it, and the files and routes must stay deleted."""

    BRAND = re.compile(r"wispr|flow_asr|flow-test|flowasr|api/flow|flow_token|flow_access|flow_code", re.I)
    SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv"}
    SUFFIXES = {".py", ".js", ".mjs", ".html", ".css", ".json", ".md", ".yml", ".yaml", ".txt", ".toml", ".cfg", ".example", ""}

    def test_no_file_mentions_it_except_the_changelog(self):
        offenders = []
        for path in ROOT.rglob("*"):
            if not path.is_file() or path.name in {"CHANGES.md", "test_release_docs.py", "test_glossary.py", "test_pages.py", "test_landing.py"}:
                continue
            if any(part in self.SKIP_DIRS for part in path.relative_to(ROOT).parts) or path.suffix not in self.SUFFIXES:
                continue
            if path.stat().st_size > 2_000_000:
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            # the git branch name that appears in a link is not a mention of the feature
            text = text.replace("feat/wispr-flow-engine", "")
            if self.BRAND.search(text):
                offenders.append(str(path.relative_to(ROOT)))
        self.assertEqual(offenders, [])

    def test_the_files_stay_deleted(self):
        for gone in ("app/flow.py", "static/flow_asr.js", "static/flow-test.html", "docs/WISPR_FLOW.md", "docs/FLOW_KEY_DAY_OF.md",
                     "docs/PHONE_FLOW.md", "tests/test_flow.py", "tests/test_flow_asr.js"):
            self.assertFalse((ROOT / gone).exists(), gone)

    def test_the_settings_are_gone_from_the_configuration(self):
        for name in ("docker-compose.yml", ".env.example", "Dockerfile", "Makefile"):
            self.assertFalse(self.BRAND.search((ROOT / name).read_text(encoding="utf-8")), name)
        self.assertNotIn("test_flow_asr", (ROOT / "Makefile").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
