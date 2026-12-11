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
                       "**M1 (A buyer says yes"):
            self.assertIn(marker, CHANGES, marker)
        review = CHANGES[CHANGES.index("## New Native-Script Strings"):]
        for item in ("Floor Price Guard Prompts", "Craft keyword lists", "Sourcing page UI strings", "Per-piece buyer-budget phrases", "Scheme passport",
                     "Match explanations", "Share link strings", "Buyer said yes"):
            self.assertIn(item, review, item)
        self.assertIn("docs/KNOWN_LIMITATIONS.md", CHANGES)

    def test_no_stale_cache_version_is_quoted_as_current(self):
        sw = (ROOT / "static" / "sw.js").read_text(encoding="utf-8")
        current = re.search(r'vyapar-voice-shell-(v\d+)', sw).group(1)
        quoted = set(re.findall(r"\bsw\.js\b[^.\n]{0,40}`(v\d+)`", README))
        self.assertTrue(quoted <= {current}, (quoted, current))


if __name__ == "__main__":
    unittest.main()
