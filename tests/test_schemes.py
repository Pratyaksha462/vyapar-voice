"""K4: the scheme passport (static, sourced, non-authoritative) and the self-declared "My IDs".

Every scheme has an official link and a last_checked date; the text makes no promise, never says "verified"
and never decides eligibility; every card ends with "Check eligibility with your local office." in hi / mr / hr /
gu; the IDs buyers see are labelled "self-declared"; the i18n tables are complete.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

try:
    import httpx  # noqa: F401
except ImportError:
    sys.modules["httpx"] = types.ModuleType("httpx")

try:
    from fastapi.testclient import TestClient
    import app.main as main_mod

    HAS_FASTAPI = True
except ImportError:
    HAS_FASTAPI = False

DATA = json.loads((ROOT / "data" / "schemes.json").read_text(encoding="utf-8"))
META = DATA["_meta"]
SCHEMES = {s["id"]: s for s in DATA["schemes"]}
LANGS = ("en", "hi", "mr", "hr", "gu")
OFFICIAL_HOSTS = {"myscheme.gov.in", "www.india.gov.in", "handicrafts.gov.in", "gem.gov.in", "ipindia.gov.in"}

PROMISES = (
    r"guarantee", r"assured", r"you will (?:get|receive)", r"you are eligible", r"you qualify", r"apply now",
    r"approved", r"sanctioned", r"free money", r"100\s*%", r"sure to", r"definitely",
    r"गारंटी", r"ज़रूर मिलेगा", r"पक्का मिलेगा", r"आप पात्र हैं", r"तुम पात्र", r"नक्की मिळेल", r"तुम्ही पात्र आहात",
    r"ચોક્કસ મળશે", r"તમે પાત્ર છો", r"जरूर मिलैगा", r"पक्का मिलैगा",
)
VERIFIED = (r"verified", r"verify", r"certified by", r"सत्यापित", r"प्रमाणित", r"पडताळले", r"ચકાસેલ", r"जाँची हुई सरकारी")


def all_text(node):
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for v in node.values():
            yield from all_text(v)
    elif isinstance(node, list):
        for v in node:
            yield from all_text(v)


def scheme_texts():
    for s in DATA["schemes"]:
        for key in ("title", "summary", "caution"):
            for lang, text in s[key].items():
                yield s["id"], key, lang, text
    for tip in DATA["tips"]:
        for lang, text in tip["text"].items():
            yield tip["id"], "tip", lang, text


class TestSchemeData(unittest.TestCase):
    def test_every_scheme_has_a_link_a_last_checked_date_and_all_languages(self):
        self.assertEqual(set(SCHEMES), {"pm_vishwakarma", "odop", "gi_tag", "artisan_card", "gem"})
        self.assertEqual(META["last_checked"], "2026-12-11")
        for s in DATA["schemes"]:
            for field in ("id", "title", "summary", "caution", "official_link", "last_checked"):
                self.assertIn(field, s, (s["id"], field))
            self.assertEqual(s["last_checked"], "2026-12-11", s["id"])
            url = urlparse(s["official_link"])
            self.assertEqual(url.scheme, "https", s["id"])
            self.assertIn(url.netloc, OFFICIAL_HOSTS, s["id"])
            self.assertTrue(url.netloc.endswith(".gov.in"), s["id"])
            for key in ("title", "summary", "caution"):
                self.assertEqual(set(s[key]), set(LANGS), (s["id"], key))
                self.assertTrue(all(v.strip() for v in s[key].values()), (s["id"], key))

    def test_the_links_are_exactly_the_official_pages_that_were_named(self):
        self.assertEqual(SCHEMES["pm_vishwakarma"]["official_link"], "https://myscheme.gov.in/schemes/pmv")
        self.assertEqual(SCHEMES["odop"]["official_link"], "https://www.india.gov.in/explore-india/odop/details/madhubani-paintings")
        self.assertEqual(SCHEMES["artisan_card"]["official_link"], "https://handicrafts.gov.in")
        self.assertEqual(SCHEMES["gem"]["official_link"], "https://gem.gov.in")
        self.assertEqual(len({s["official_link"] for s in DATA["schemes"]}), 5)

    def test_what_could_and_could_not_be_checked_is_recorded_honestly(self):
        for s in DATA["schemes"]:
            check = s["link_check"]
            self.assertEqual(check["checked_on"], "2026-12-11", s["id"])
            self.assertTrue(check["result"], s["id"])
            self.assertIs(check["facts_reread_by_script"], False, s["id"])          # nobody pretends a script re-read the figures
        unreachable = [i for i, s in SCHEMES.items() if "open it in a browser" in s["link_check"]["result"]]
        self.assertEqual(sorted(unreachable), ["artisan_card", "odop"])
        self.assertIn("Open each link in a browser before release", META["verification_notes"])

    def test_every_caution_ends_with_check_eligibility_in_the_readers_language(self):
        self.assertEqual(META["check_eligibility"]["en"], "Check eligibility with your local office.")
        for s in DATA["schemes"]:
            for lang in LANGS:
                self.assertTrue(s["caution"][lang].endswith(META["check_eligibility"][lang]), (s["id"], lang))
                self.assertTrue(s["caution"][lang].startswith(META["caution_prefix"][lang]), (s["id"], lang))
        for lang in ("hi", "mr", "hr", "gu"):
            self.assertRegex(META["check_eligibility"][lang], r"[\u0900-\u097F\u0A80-\u0AFF]")
            self.assertNotRegex(META["check_eligibility"][lang], r"[A-Za-z]")

    def test_no_promises_and_no_verified_claims_anywhere(self):
        for sid, key, lang, text in scheme_texts():
            for pattern in PROMISES:
                self.assertIsNone(re.search(pattern, text, re.IGNORECASE), (sid, key, lang, pattern))
            for pattern in VERIFIED:
                self.assertIsNone(re.search(pattern, text, re.IGNORECASE), (sid, key, lang, pattern))
        # the disclaimer is about what the page does NOT claim
        for lang in LANGS:
            self.assertTrue(META["not_official"][lang].strip())
        self.assertIn("not a government service", META["not_official"]["en"])

    def test_the_facts_are_the_ones_that_were_supplied(self):
        pmv = SCHEMES["pm_vishwakarma"]["summary"]
        for needle in ("certificate", "ID card", "₹15,000", "₹3 lakh", "₹1 per digital transaction", "100 a month", "18 listed trades", "marketing support"):
            self.assertIn(needle, pmv["en"], needle)
        self.assertTrue(pmv["en"].startswith("The official page lists"))             # "lists", never "gives you"
        for lang in ("hi", "mr", "hr", "gu"):
            for needle in ("₹15,000", "₹1", "100", "18"):
                self.assertIn(needle, pmv[lang], (lang, needle))
        self.assertIn("₹3 ", pmv["hi"] + " ")
        odop = SCHEMES["odop"]["summary"]["en"]
        self.assertIn("one product per district", odop)
        self.assertIn("Madhubani painting", odop)
        self.assertIn("GI tag", odop)
        self.assertIn("2007", SCHEMES["gi_tag"]["summary"]["en"])
        self.assertIn("Madhubani", SCHEMES["gi_tag"]["title"]["en"])
        for lang in LANGS:
            self.assertIn("2007", SCHEMES["gi_tag"]["summary"][lang], lang)

    def test_gem_and_the_artisan_card_are_links_with_no_benefit_claims(self):
        for sid in ("gem", "artisan_card"):
            for lang, text in SCHEMES[sid]["summary"].items():
                self.assertNotRegex(text, r"\d", (sid, lang))
                self.assertNotIn("₹", text, (sid, lang))
        gem = SCHEMES["gem"]["summary"]["en"].lower()
        for word in ("earn", "sell", "orders", "income", "profit", "benefit", "discount", "free", "increase", "grow"):
            self.assertNotIn(word, gem)
        self.assertIn("link only", gem)

    def test_the_tip_is_neutral_and_complete(self):
        tip = DATA["tips"][0]
        self.assertEqual(tip["id"], "digital_payments")
        for key in ("text", "dismiss", "link_label"):
            self.assertEqual(set(tip[key]), set(LANGS), key)
        for lang, text in tip["text"].items():
            self.assertNotIn("₹", text, lang)                                       # no amounts, no incentive claims
            self.assertNotRegex(text, r"\d", lang)


class TestI18nTablesAreComplete(unittest.TestCase):
    @staticmethod
    def table(js_path, name, end_marker="\n};\n"):
        js = (ROOT / "static" / js_path).read_text(encoding="utf-8")
        start = js.index(f"const {name} = {{")
        end = js.index(end_marker, start) + len(end_marker)
        out = subprocess.run(["node", "-e", f"{js[start:end]}\nconsole.log(JSON.stringify({name}));"],
                             capture_output=True, text=True, timeout=30)
        assert out.returncode == 0, out.stderr
        return json.loads(out.stdout)

    @unittest.skipUnless(shutil.which("node"), "node not installed")
    def test_the_scheme_page_has_the_same_keys_in_every_language(self):
        ui = self.table("schemes.js", "UI")
        self.assertEqual(set(ui), set(LANGS))
        for lang in LANGS:
            self.assertEqual(set(ui[lang]), set(ui["en"]), lang)
            self.assertTrue(all(v.strip() for v in ui[lang].values()), lang)
        for lang in ("hi", "mr", "hr", "gu"):
            for key, text in ui[lang].items():
                self.assertRegex(text, r"[\u0900-\u097F\u0A80-\u0AFF]", (lang, key))

    @unittest.skipUnless(shutil.which("node"), "node not installed")
    def test_the_sourcing_page_has_the_same_keys_in_every_language(self):
        i18n = self.table("sourcing.js", "I18N")
        self.assertEqual(set(i18n), {"en", "hi", "mr", "hr", "gu"})
        for lang in ("hi", "mr", "hr", "gu"):
            self.assertEqual(set(i18n[lang]) - {"reasons"}, set(i18n["en"]) - {"reasons"}, (lang, set(i18n["en"]) ^ set(i18n[lang])))
            for key, text in i18n[lang].items():
                if key == "reasons":
                    continue
                self.assertRegex(text, r"[\u0900-\u097F\u0A80-\u0AFF]", (lang, key))
        codes = set(i18n["hi"]["reasons"])
        self.assertEqual(len(codes), 11)
        for lang in ("mr", "hr", "gu"):
            self.assertEqual(set(i18n[lang]["reasons"]), codes, lang)
        for code in codes:
            placeholders = {tuple(sorted(re.findall(r"\{(\w+)\}", i18n[lang]["reasons"][code]))) for lang in ("hi", "mr", "hr", "gu")}
            self.assertEqual(len(placeholders), 1, code)                              # every language fills the same slots

    def test_no_page_script_writes_html_and_none_decides_eligibility(self):
        for rel in ("static/schemes.js", "static/sourcing.js"):
            js = (ROOT / rel).read_text(encoding="utf-8")
            for banned in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function"):
                self.assertNotIn(banned, js, (rel, banned))
        for path in list((ROOT / "app").glob("*.py")) + list((ROOT / "static").glob("*.js")):
            self.assertIsNone(re.search(r"(?:def|function)\s+\w*[Ee]ligib", path.read_text(encoding="utf-8")), path.name)
        js = (ROOT / "static" / "schemes.js").read_text(encoding="utf-8")
        self.assertNotIn("income", js.lower())
        self.assertNotIn("deviceId", js)                                              # the page looks at nobody


@unittest.skipUnless(HAS_FASTAPI, "fastapi/testclient not installed")
class TestApiAndBadges(unittest.TestCase):
    def setUp(self):
        self._old = os.environ.get("VYAPAR_TODAY")
        os.environ["VYAPAR_TODAY"] = "2026-12-11"
        [os.environ.pop(_k, None) for _k in ("OPENAI_API_KEY", "LLM_API_KEY", "ASR_API_KEY")]
        self.tmp = tempfile.TemporaryDirectory()
        main_mod.DB_PATH = Path(self.tmp.name) / "test.db"
        main_mod._rate_buckets.clear()
        main_mod.init_db()
        self.client = TestClient(main_mod.app)
        self.h = {"X-Device-Id": "artisan-dev-1"}
        self.other = {"X-Device-Id": "artisan-dev-2"}

    def tearDown(self):
        main_mod._rate_buckets.clear()
        self.tmp.cleanup()
        if self._old is None:
            os.environ.pop("VYAPAR_TODAY", None)
        else:
            os.environ["VYAPAR_TODAY"] = self._old

    def call(self, method, path, headers=None, expect=200, **body):
        r = self.client.request(method, path, headers=headers or self.h, json=body or None)
        self.assertEqual(r.status_code, expect, r.text)
        return r.json()

    def test_the_api_serves_the_same_passport_to_everyone(self):
        a = self.client.get("/api/schemes", headers=self.h).json()
        b = self.client.get("/api/schemes", headers=self.other).json()
        c = self.client.get("/api/schemes").json()                                    # no device at all
        self.assertEqual(a, b)
        self.assertEqual(a, c)
        self.assertEqual(a, DATA)
        self.assertEqual(len(a["schemes"]), 5)

    def test_the_pages_are_served_and_in_the_offline_shell(self):
        page = self.client.get("/schemes")
        self.assertEqual(page.status_code, 200)
        for needle in ("schemeList", "/static/schemes.js", "schLang", "NOT OFFICIAL"):
            self.assertIn(needle, page.text)
        self.assertNotRegex(page.text, r"\son(?:click|load|error)\s*=")
        sw = (ROOT / "static" / "sw.js").read_text(encoding="utf-8")
        for asset in ('"/schemes"', '"/sourcing"', "schemes.js", "sourcing.js", "sourcing.css"):
            self.assertIn(asset, sw)
        index = self.client.get("/app").text   # the product page (`/` is the story page by default since M6)
        for needle in ('href="/schemes"', 'id="myIds"', 'id="tipCard"', "self-declared"):
            self.assertIn(needle, index)

    def test_my_ids_are_self_declared_tick_boxes_stored_per_device(self):
        p = self.call("GET", "/api/profile")
        self.assertEqual(p["declared_ids"], {"artisan_card": False, "pm_vishwakarma": False, "gi_craft": False, "udyam": False})
        self.assertEqual(p["declared_labels"], [])
        self.assertEqual(p["declared_ids_note"], "self-declared by the artisan; not verified")
        saved = self.call("PUT", "/api/profile", shop_name="Test Looms", declared_ids={"artisan_card": True, "udyam": True})
        self.assertEqual(saved["declared_labels"], ["DC Handicrafts Artisan Card (self-declared)", "Udyam registration (self-declared)"])
        again = self.call("PUT", "/api/profile", shop_name="Test Looms")                 # saving without the field keeps them
        self.assertEqual(again["declared_ids"]["udyam"], True)
        off = self.call("PUT", "/api/profile", shop_name="Test Looms", declared_ids={"udyam": False})
        self.assertEqual(off["declared_labels"], ["DC Handicrafts Artisan Card (self-declared)"])
        self.assertEqual(self.call("GET", "/api/profile", headers=self.other)["declared_labels"], [])
        self.call("PUT", "/api/profile", expect=400, declared_ids={"verified_by_government": True})
        for label in saved["declared_labels"]:
            self.assertTrue(label.endswith("(self-declared)"))
            self.assertNotIn("verified", label.lower())

    def test_buyers_see_self_declared_badges_on_the_order_the_thread_and_the_match(self):
        self.call("PUT", "/api/profile", shop_name="Test Looms", declared_ids={"pm_vishwakarma": True})
        brief = self.call("POST", "/api/brief", text="20 Madhubani paintings A3 size, budget 1500 rupees each, 15 jan tak")
        bid = brief["brief_id"]
        match = self.call("GET", f"/api/match?brief_id={bid}")
        for entry in match["matches"]:
            self.assertTrue(all(x.endswith("(self-declared)") for x in entry["artisan"]["declared_ids"]))
        threads = self.call("POST", f"/api/briefs/{bid}/send", artisan_ids=["sample-01", "sample-03"], live_artisan_id="sample-03")["threads"]
        by = {t["artisan"]["id"]: t for t in threads}
        self.assertEqual(by["sample-03"]["artisan"]["declared_ids"], ["PM Vishwakarma (self-declared)"])    # the live artisan's OWN ticks
        self.assertEqual(by["sample-03"]["artisan"]["ids_source"], "the live artisan's own My IDs")
        self.assertEqual(by["sample-01"]["artisan"]["declared_ids"], ["DC Handicrafts Artisan Card (self-declared)", "GI-tagged craft (self-declared)"])
        # a live artisan's order shows the line; a SIMULATED order never borrows the artisan's ticks
        d = self.call("POST", "/api/draft", transcript="madhubani painting 20 pieces 1300 rupees each 10 days", lang="hi")
        self.call("POST", "/api/confirm", draft_id=d["draft_id"])
        self.call("POST", f"/api/threads/{by['sample-03']['id']}/quote", draft_id=d["draft_id"])
        live_order = self.call("POST", f"/api/threads/{by['sample-03']['id']}/accept")["order"]
        page = self.client.get(live_order["order_url"]).text
        self.assertIn("Artisan IDs (self-declared, not verified by anyone):", page)
        self.assertIn("PM Vishwakarma (self-declared)", page)
        self.call("POST", f"/api/threads/{by['sample-01']['id']}/simulate")
        sim_order = self.call("POST", f"/api/threads/{by['sample-01']['id']}/accept")["order"]
        self.assertNotIn("Artisan IDs", self.client.get(sim_order["order_url"]).text)

    def test_the_tip_never_blocks_and_is_dismissible(self):
        app_js = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
        tip = app_js[app_js.index("async function showTip()"): app_js.index("// --- thread mode (K3) ---")]
        for banned in ("alert(", "confirm(", "prompt(", "showModal", "disabled = true", "innerHTML"):
            self.assertNotIn(banned, tip, banned)
        self.assertIn("vyaparTipDismissed", tip)
        confirm = app_js[app_js.index("async function confirmDraft"): app_js.index("// Formal B2B Quote Sheet")]
        self.assertLess(confirm.index("submitThreadQuote()"), confirm.index("showTip()"))


if __name__ == "__main__":
    unittest.main()
