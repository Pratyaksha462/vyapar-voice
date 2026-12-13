"""M5: the landing (story) page, the product at /app, and the LANDING_AT_ROOT front door.

The rules these tests pin: `/landing` and `/app` always work; `/` is the story page by default (M6: a plain local run, `make
demo` and Render all open on it) and the product only when LANDING_AT_ROOT is explicitly off; a link with a `thread`
parameter is always the product, so share links and the sourcing page's live-artisan frames keep working; the live product
frame on the landing is created only when the visitor taps; and nothing on the landing page overclaims."""

import json
import os
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

STATIC = ROOT / "static"
LANDING = (STATIC / "landing.html").read_text(encoding="utf-8")
PRODUCT = (STATIC / "index.html").read_text(encoding="utf-8")
SW = (STATIC / "sw.js").read_text(encoding="utf-8")


def product_page(text: str) -> bool:
    return 'id="micBtn"' in text and "Submit &amp; Draft Quote" in text


def landing_page(text: str) -> bool:
    return "Say the deal." in text and "data-product" in text


class TestRoutes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            from fastapi.testclient import TestClient
            from app.main import app
        except Exception as exc:  # fastapi is not installed on every host
            raise unittest.SkipTest(f"fastapi unavailable: {exc}")
        cls.client = TestClient(app)

    def get(self, path, flag=None):
        env = {k: v for k, v in os.environ.items() if k != "LANDING_AT_ROOT"}
        if flag is not None:
            env["LANDING_AT_ROOT"] = flag
        with mock.patch.dict(os.environ, env, clear=True):
            return self.client.get(path)

    def test_landing_and_app_always_work(self):
        for flag in (None, "true", "false"):
            with self.subTest(flag=flag):
                landing = self.get("/landing", flag)
                self.assertEqual(landing.status_code, 200)
                self.assertTrue(landing_page(landing.text))
                self.assertEqual(landing.headers["cache-control"], "no-cache")
                app = self.get("/app", flag)
                self.assertEqual(app.status_code, 200)
                self.assertTrue(product_page(app.text))
                self.assertEqual(app.text, PRODUCT)
                with_params = self.get("/app?thread=1&share=x", flag)
                self.assertTrue(product_page(with_params.text))

    def test_by_default_the_root_is_the_story(self):
        # M6: with no environment variable at all (a plain local run, `make demo`, Render) `/` opens the story page
        home = self.get("/")
        self.assertTrue(landing_page(home.text))
        self.assertFalse(product_page(home.text))
        self.assertTrue(landing_page(self.get("/?utm_source=judges").text))
        self.assertTrue(landing_page(self.get("/", "").text))      # an empty value counts as "not set"

    def test_only_an_explicit_off_makes_the_root_the_product(self):
        for off in ("false", "0", "no", "off", "FALSE", " Off "):
            with self.subTest(flag=off):
                self.assertTrue(product_page(self.get("/", off).text))

    def test_with_the_flag_on_the_root_is_the_story(self):
        for on in ("true", "1", "YES", "On", " true "):
            with self.subTest(flag=on):
                self.assertTrue(landing_page(self.get("/", on).text))
        self.assertTrue(landing_page(self.get("/?utm_source=judges", "true").text))

    def test_a_link_with_a_thread_is_always_the_product(self):
        # share links (/?thread=ID&share=TOKEN) and the sourcing page's live-artisan frame (/?thread=ID&embedded=1),
        # whatever the flag says, including no flag at all (the default)
        for flag in (None, "true", "false"):
            for path in ("/?thread=7&share=AQAAAA.xyz", "/?thread=7&embedded=1", "/?thread=7"):
                with self.subTest(path=path, flag=flag):
                    self.assertTrue(product_page(self.get(path, flag).text))

    def test_every_internal_link_on_the_landing_resolves(self):
        hrefs = set(re.findall(r'href="([^"]+)"', LANDING)) | set(re.findall(r'src="([^"]+)"', LANDING))
        internal = sorted(h for h in hrefs if h.startswith("/") and not h.startswith("//"))
        self.assertTrue(internal)
        for href in internal:
            with self.subTest(href=href):
                self.assertEqual(self.get(href.split("#")[0], "true").status_code, 200, href)

    def test_the_other_pages_link_to_the_product_not_the_root(self):
        for page, needle in (("sourcing.html", 'id="srcBack" href="/app"'), ("schemes.html", 'id="schBack" href="/app"'),
                             ("noise-test.html", 'href="/app">← Artisan App'),
                             ("demo.html", 'id="artisanFrame" src="/app"')):
            with self.subTest(page=page):
                text = (STATIC / page).read_text(encoding="utf-8")
                self.assertIn(needle, text)
                self.assertNotIn('href="/">', text.replace('href="/landing"', ""))
                self.assertNotRegex(text, r'<iframe[^>]*\ssrc="/"')
        self.assertIn('href="/app">Open Full Artisan App', (STATIC / "demo.html").read_text(encoding="utf-8"))


class TestTheLandingPage(unittest.TestCase):
    def test_every_product_button_goes_to_the_product(self):
        # M7/M8: "Use the product" opens the one-screen buyer + artisan demo (the story starts there); the artisan's desk
        # stays one click away.
        self.assertIn('var PRODUCT_URL = "/app"', LANDING)                        # the artisan's desk (an installed app opens it)
        self.assertIn('var BUYER_URL = "/static/two-sided-demo.html?new=1"', LANDING)   # "Use the product": a fresh demo
        desk = re.findall(r"<a\b[^>]*\bdata-product\b[^>]*>", LANDING)
        self.assertGreaterEqual(len(desk), 3)
        for tag in desk:
            self.assertIn('href="/app"', tag)
        buyer = re.findall(r"<a\b[^>]*\bdata-buyer\b[^>]*>", LANDING)
        self.assertGreaterEqual(len(buyer), 4)
        for tag in buyer:       # the markup and the script agree, so the link is right before (or without) JavaScript
            self.assertIn('href="/static/two-sided-demo.html?new=1"', tag)

    def test_the_live_product_frame_only_exists_after_a_tap(self):
        self.assertNotIn("<iframe", LANDING.split("<script>")[0], "the frame must be created by the tap, not shipped in the markup")
        script = LANDING.split("<script>")[-1]
        self.assertIn('document.createElement("iframe")', script)
        self.assertIn("f.src = PRODUCT_URL", script)
        self.assertIn('"microphone; autoplay; clipboard-write"', script)
        self.assertIn('referrerpolicy", "same-origin"', script)
        self.assertIn('id="tryLive"', LANDING)
        self.assertIn('id="closeLive"', LANDING)
        self.assertIn("function stopLive", script)           # the visitor can go back and the frame is removed
        self.assertIn('frameBox.textContent = ""', script)

    def test_the_live_frame_is_offered_on_wide_screens_only(self):
        self.assertRegex(LANDING, r"\.live-actions\{display:none;")
        self.assertRegex(LANDING, r"@media\(min-width:900px\)\{\.live-actions\{display:flex\}\}")
        # the "Use the product" button in the first screen works at every width (it opens the one-screen demo)
        hero = LANDING.split('<section class="hero">')[1].split("</section>")[0]
        self.assertIn('class="btn btn-primary" data-buyer href="/static/two-sided-demo.html?new=1">Use the product', hero)

    def test_the_drawing_stays_as_the_poster_and_is_labelled(self):
        self.assertIn('id="phonePoster" role="img" aria-label="Illustration of the app asking: fifty or fifteen?"', LANDING)
        self.assertIn("Illustration of the real flow", LANDING)

    def test_no_inline_event_handlers_and_basic_accessibility(self):
        self.assertNotRegex(LANDING, r"\son(?:click|load|error|submit|change)\s*=")
        self.assertIn('<html lang="en">', LANDING)
        self.assertIn('class="skip"', LANDING)
        self.assertIn("viewport-fit=cover", LANDING)
        for img in re.findall(r"<img\b[^>]*>", LANDING):
            self.assertIn("alt=", img)
        self.assertEqual(LANDING.count('id="main"'), 1)

    def test_first_screen_asks_comfortable_language_and_saves_preference(self):
        hero = LANDING.split('<section class="hero">')[1].split("</section>")[0]
        self.assertIn('id="langWelcomeBar"', hero)
        for code in ("hi", "mr", "hr", "gu", "kn", "ta", "te", "bn", "ml", "en"):
            self.assertIn(f'data-lang-pick="{code}"', hero)
        self.assertIn('localStorage.setItem("vyaparLang", code)', LANDING)
        self.assertIn('sessionStorage.setItem("vyaparLandingPicked", "1")', LANDING)

    def test_in_page_anchors_all_exist(self):
        ids = set(re.findall(r'\bid="([^"]+)"', LANDING))
        for target in set(re.findall(r'href="#([^"]+)"', LANDING)):
            self.assertIn(target, ids, target)

    def test_it_registers_the_service_worker_so_install_can_be_offered(self):
        self.assertIn('navigator.serviceWorker.register("/sw.js")', LANDING)
        self.assertIn('rel="manifest" href="/static/manifest.json"', LANDING)

    def test_nothing_on_the_page_overclaims(self):
        # the test count may be rounded down, never up, and must not go stale
        import unittest as _u
        real = _u.defaultTestLoader.discover(str(ROOT / "tests"), top_level_dir=str(ROOT)).countTestCases()
        claims = {int(n) for n in re.findall(r"(\d+)\+ automated tests", LANDING)}
        self.assertTrue(claims, "the page should state how many automated tests there are")
        for claimed in claims:
            self.assertLessEqual(claimed, real)
            self.assertLess(real - claimed, 80, "the landing's test count is stale: update it")
        self.assertNotIn("450+", LANDING)
        low = LANDING.lower()
        self.assertNotIn("wispr", low.replace("feat/wispr-flow-engine", ""))  # no third-party speech product is named (the branch name in a URL is not a mention)
        self.assertIn("optional whisper backup when a key is set", low)
        self.assertIn("synthetic dataset", low)
        self.assertNotIn("labelled dataset", low)
        for honest in ("sample data", "targets, not results", "our estimate", "self-declared", "check eligibility with your local office"):
            self.assertIn(honest, low, honest)
        self.assertNotRegex(low, r"\bwe verify\b")
        self.assertNotIn("blob/main/", LANDING)                         # main does not have the docs yet

    def test_every_cited_statistic_has_a_source_link(self):
        for n in (1, 2, 3):
            self.assertIn(f'id="s{n}"', LANDING)
            self.assertRegex(LANDING, rf'id="s{n}">\[{n}\][^<]*<a href="https://')
        self.assertIn('id="s1"', LANDING)


class TestThePwaAndTheShell(unittest.TestCase):
    def test_manifest_opens_the_product(self):
        manifest = json.loads((STATIC / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["start_url"], "/app")
        self.assertEqual(manifest["scope"], "/")

    def test_service_worker_knows_both_pages_and_falls_back_to_the_product(self):
        for page in ('"/app"', '"/landing"', '"/"'):
            self.assertIn(page, SW)
        self.assertIn('caches.match("/app")', SW)
        self.assertNotIn('caches.match("/")', SW)

    def test_one_cache_version_everywhere(self):
        version = re.search(r"vyapar-voice-shell-v(\d+)", SW).group(1)
        for name in ("sw.js", "index.html", "sourcing.html", "schemes.html", "landing.html"):
            text = (STATIC / name).read_text(encoding="utf-8")
            versions = set(re.findall(r"\?v=(\d+)", text))
            self.assertTrue(versions <= {version}, (name, versions, version))

    def test_docker_turns_the_front_door_on(self):
        self.assertRegex((ROOT / "Dockerfile").read_text(encoding="utf-8"), r"(?m)^ENV LANDING_AT_ROOT=true$")
        self.assertIn("LANDING_AT_ROOT=${LANDING_AT_ROOT:-true}", (ROOT / "docker-compose.yml").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
