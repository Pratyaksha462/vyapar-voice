"""M11: more than one craft in the sample data (Madhubani, Pattachitra, Banarasi silk saree, Sikki), pictures, and the credit.

Every claim the screens make about the new crafts is checked here: the pictures exist, are small, are labelled as
illustrations (never as photos of real people or work) and are attached to the CRAFT, not to a fictional person; each
craft's sample requests parse cleanly (no "per piece or total?" question) and fit the artisans of that craft; a saree's
single standard size is the craft's own and is never shown as something the buyer said; a quote for each new craft goes
through the same draft + verification pipeline; the product names exist in every supported language.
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
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

try:
    import httpx  # noqa: F401
except ImportError:
    sys.modules["httpx"] = types.ModuleType("httpx")

from app.brief import buyer_message_en, match_artisans, parse_brief  # noqa: E402
from app.languages import LANG_PACKS  # noqa: E402
from app.refdata import load_crafts, load_sample_artisans  # noqa: E402

try:
    from fastapi.testclient import TestClient
    import app.main as main_mod

    HAS_FASTAPI = True
except ImportError:
    HAS_FASTAPI = False

TODAY = date(2026, 12, 11)
CRAFTS = load_crafts()
ARTISANS = {a["id"]: a for a in load_sample_artisans()["artisans"]}
CREDIT = "Pratyaksha Newalkar"
IMAGES = {key: ROOT / entry["illustration"].lstrip("/") for key, entry in CRAFTS["crafts"].items() if entry.get("illustration")}
LIPIKA, REKHA = "sample-07", "sample-08"
HAS_NODE = shutil.which("node") is not None


def read(*parts):
    return ROOT.joinpath(*parts).read_text(encoding="utf-8")


def presets_by_craft():
    """The sample requests the buyer page offers, exactly as the page's own module defines them."""
    out = subprocess.run(
        ["node", "-e", "const S=require('./static/story_common.js');console.log(JSON.stringify(S.PRESETS_BY_CRAFT))"],
        cwd=ROOT, capture_output=True, text=True, check=True, env={**os.environ, "NODE_NO_WARNINGS": "1"},
    ).stdout
    return json.loads(out)


class TestTheCraftsAndTheirPictures(unittest.TestCase):
    def test_four_crafts_and_the_three_that_have_a_picture(self):
        self.assertEqual(set(CRAFTS["crafts"]), {"madhubani", "sikki", "pattachitra", "banarasi"})
        self.assertEqual(set(IMAGES), {"madhubani", "pattachitra", "banarasi"})
        self.assertEqual({a["craft"] for a in ARTISANS.values()}, {c["label"] for c in CRAFTS["crafts"].values()})

    def test_each_picture_is_a_small_real_jpeg(self):
        for key, path in IMAGES.items():
            self.assertTrue(path.is_file(), path)
            data = path.read_bytes()
            self.assertEqual(data[:3], b"\xff\xd8\xff", f"{key} is a JPEG")
            self.assertLess(len(data), 300_000, f"{key} stays small enough for a phone on a weak connection")

    def test_each_picture_has_alt_text_that_says_it_is_an_illustration(self):
        for key in IMAGES:
            alt = CRAFTS["crafts"][key]["illustration_alt"]
            self.assertTrue(alt.startswith("Illustration of"), (key, alt))
            self.assertGreater(len(alt), 40)

    def test_the_pictures_are_labelled_illustrations_and_never_photos_of_real_work(self):
        note = CRAFTS["_meta"]["illustration_note"]
        self.assertIn("not photographs", note)
        self.assertIn("image generator", note)
        raw = read("data", "sample_artisans.json")
        self.assertNotRegex(raw, r"\.(jpg|jpeg|png|webp)\b")                 # no picture, and no URL, is attached to a person
        self.assertIn("illustrations made for this demo", ARTISANS_META()["notice"])

    def test_the_new_artisans_are_as_fictional_as_the_old_ones(self):
        for aid, craft, cluster in ((LIPIKA, "Pattachitra painting", "Raghurajpur, Puri, Odisha"),
                                    (REKHA, "Banarasi silk saree", "Varanasi, Uttar Pradesh")):
            a = ARTISANS[aid]
            self.assertIs(a["sample"], True)
            self.assertEqual((a["craft"], a["cluster"]), (craft, cluster))
            self.assertRegex(a["name"], r"^[A-Z][a-z]+$")                  # first name only
            self.assertEqual(set(a["price_ranges_inr"]), set(CRAFTS["crafts"][{"Pattachitra painting": "pattachitra", "Banarasi silk saree": "banarasi"}[craft]]["sizes"]))
            self.assertEqual(a["languages"], ["hi"])
        # the declared ids stay self-declared flags
        self.assertEqual(set(ARTISANS[REKHA]["self_declared_ids"]), {"artisan_card", "pm_vishwakarma", "gi_craft", "udyam"})

    def test_the_service_worker_precaches_the_pictures_and_the_files_are_there(self):
        sw = read("static", "sw.js")
        for path in IMAGES.values():
            self.assertIn(f'"/static/img/crafts/{path.name}"', sw)


def ARTISANS_META():
    return load_sample_artisans()["_meta"]


@unittest.skipUnless(HAS_NODE, "node is not installed")
class TestEveryCraftsSampleRequestsFitThatCraft(unittest.TestCase):
    EXPECT = {"madhubani": ("Madhubani painting", {"sample-01", "sample-02", "sample-03"}),
              "pattachitra": ("Pattachitra painting", {LIPIKA}),
              "banarasi": ("Banarasi silk saree", {REKHA})}

    def test_each_sample_request_reads_cleanly_and_fits_only_its_own_craft(self):
        presets = presets_by_craft()
        self.assertEqual(set(presets), set(self.EXPECT))
        for key, (label, fits) in self.EXPECT.items():
            self.assertEqual(len(presets[key]), 3, key)
            for preset in presets[key]:
                where = f"{key}: {preset['label']}"
                r = parse_brief(preset["text"], "hi", today=TODAY)
                brief = r["brief"]
                self.assertEqual(brief["craft"]["label"], label, where)
                self.assertTrue(brief["quantity"] and brief["budget"] and brief["deadline"], where)
                self.assertEqual(brief["budget"]["basis"], "per_unit", where)
                self.assertEqual(r["confirm_choices"], [], f"{where}: nothing to ask the buyer")
                self.assertEqual(brief["missing"], [], where)
                result = match_artisans(brief, r["entities"], TODAY)
                top = {m["artisan"]["id"] for m in result["matches"]}
                self.assertTrue(top and top <= fits, f"{where}: {top}")
                self.assertTrue(all(m["score_pct"] == 100 for m in result["matches"]), where)
                excluded = {e["artisan"]["id"] for e in result["excluded"]}
                self.assertEqual(top | excluded, set(ARTISANS), where)           # every other artisan is explained, none is dropped


class TestASareeHasOneStandardSize(unittest.TestCase):
    TEXT = "I need 10 Banarasi silk sarees, ₹9,000 per piece, by 25 January, for a wedding."

    def test_the_craft_supplies_its_own_size_and_marks_it_assumed(self):
        brief = parse_brief(self.TEXT, "en", today=TODAY)["brief"]
        self.assertEqual(brief["craft"]["key"], "banarasi")
        self.assertEqual(brief["size"]["key"], "standard_saree")
        self.assertIs(brief["size"]["assumed"], True)
        self.assertNotIn("size", brief["missing"])

    def test_it_is_never_said_to_be_the_buyers_words(self):
        brief = parse_brief(self.TEXT, "en", today=TODAY)["brief"]
        self.assertNotIn("size", buyer_message_en(brief).lower())
        madhubani = parse_brief("20 Madhubani paintings A3 size, ₹1,500 per piece, by 15 January", "en", today=TODAY)["brief"]
        self.assertNotIn("assumed", madhubani["size"])                          # a size the buyer wrote is not marked assumed
        self.assertIn("size A3", buyer_message_en(madhubani))

    def test_other_crafts_without_a_size_still_ask_for_one(self):
        brief = parse_brief("20 Madhubani paintings, ₹1,500 per piece, by 15 January", "en", today=TODAY)["brief"]
        self.assertIsNone(brief["size"])

    def test_sarees_count_as_a_quantity_unit(self):
        for text, qty in (("5 sarees Banarasi, 8000 each", 5), ("Banarasi sari 12 pieces", 12), ("बनारसी साड़ी 6 नग", 6)):
            self.assertEqual(parse_brief(text, "hi", today=TODAY)["brief"]["quantity"]["value"], qty, text)

    def test_the_pattachitra_names_are_found_in_every_language_script(self):
        for text in ("Pattachitra painting A3 15 pieces", "15 पट्टचित्र पेंटिंग A3", "પટ્ટચિત્ર 15 નંગ"):
            self.assertEqual(parse_brief(text, "hi", today=TODAY)["brief"]["craft"]["key"], "pattachitra", text)
        self.assertEqual(parse_brief("Odisha painting 10 pieces A4", "en", today=TODAY)["brief"]["craft"]["key"], "pattachitra")


class TestProductNamesExistInEveryLanguage(unittest.TestCase):
    def test_pattachitra_is_named_in_the_artisans_own_script_in_every_language(self):
        for lang, pack in LANG_PACKS.items():
            names = pack["products"]
            self.assertIn("pattachitra painting", names, lang)
            self.assertIn("pattachitra", names, lang)
            if lang != "en":
                self.assertNotRegex(names["pattachitra painting"], r"[A-Za-z]", f"{lang}: written in the language's own script")


@unittest.skipUnless(HAS_FASTAPI, "fastapi/testclient not installed")
class TestTheNewCraftsGoThroughTheWholePipeline(unittest.TestCase):
    def setUp(self):
        self._old = os.environ.get("VYAPAR_TODAY")
        os.environ["VYAPAR_TODAY"] = TODAY.isoformat()
        [os.environ.pop(_k, None) for _k in ("OPENAI_API_KEY", "LLM_API_KEY", "ASR_API_KEY")]
        self.tmp = tempfile.TemporaryDirectory()
        main_mod.DB_PATH = Path(self.tmp.name) / "test.db"
        main_mod._rate_buckets.clear()
        main_mod.init_db()
        self.client = TestClient(main_mod.app)
        self.h = {"X-Device-Id": "buyer-crafts-1"}

    def tearDown(self):
        main_mod._rate_buckets.clear()
        self.tmp.cleanup()
        if self._old is None:
            os.environ.pop("VYAPAR_TODAY", None)
        else:
            os.environ["VYAPAR_TODAY"] = self._old

    def call(self, method, path, **body):
        r = self.client.request(method, path, headers=self.h, json=body or None)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def test_a_request_for_each_new_craft_is_matched_sent_and_quoted_for_that_craft(self):
        cases = (
            ("I need 15 Pattachitra paintings in A3 size, ₹2,000 per piece, by 20 January, for corporate gifts.", LIPIKA, "A3",
             "pattachitra painting", "Pattachitra Painting", "/static/img/crafts/pattachitra.jpg"),
            ("मुझे 10 बनारसी साड़ी चाहिए, ₹9,000 प्रति पीस, 25 जनवरी तक, शादी के लिए", REKHA, "standard_saree",
             "banarasi saree", "Banarasi Saree", "/static/img/crafts/banarasi.jpg"),
        )
        for text, artisan_id, size, product, english_product, picture in cases:
            brief_id = self.call("POST", "/api/brief", text=text)["brief_id"]
            matched = self.client.get("/api/match", params={"brief_id": brief_id}, headers=self.h).json()
            self.assertEqual([m["artisan"]["id"] for m in matched["matches"]], [artisan_id], text)
            artisan = matched["matches"][0]["artisan"]
            self.assertEqual(artisan["illustration"], picture)                  # the craft's picture comes with the match
            self.assertTrue(artisan["illustration_alt"].startswith("Illustration of"))
            self.assertIn("not photographs", artisan["illustration_note"])
            thread = self.call("POST", f"/api/briefs/{brief_id}/send", artisan_ids=[artisan_id])["threads"][0]
            quoted = self.call("POST", f"/api/threads/{thread['id']}/simulate")
            self.assertEqual(quoted["status"], "quoted", text)
            self.assertEqual(quoted["label"], "SIMULATED")
            self.assertIn(product, quoted["quote"]["script"])
            self.assertIn(f"Product: {english_product}", quoted["quote"]["english_draft"])
            rng = ARTISANS[artisan_id]["price_ranges_inr"][size]
            self.assertTrue(rng["min"] <= quoted["normalised"]["per_piece"] <= rng["max"])    # priced from the artisan's own range

    def test_the_old_crafts_still_work_exactly_as_before(self):
        brief_id = self.call("POST", "/api/brief", text="20 Madhubani paintings A3 size, ₹1,500 per piece, by 15 January, for wedding gifts.")["brief_id"]
        matched = self.client.get("/api/match", params={"brief_id": brief_id}, headers=self.h).json()
        self.assertEqual({m["artisan"]["id"] for m in matched["matches"]}, {"sample-01", "sample-02", "sample-03"})
        self.assertEqual(len(matched["excluded"]), 5)
        self.assertTrue(all(m["artisan"]["illustration"].endswith("madhubani.jpg") for m in matched["matches"]))


class TestTheCredit(unittest.TestCase):
    def test_the_name_is_on_the_landing_page_the_demo_and_the_readme(self):
        landing = read("static", "landing.html")
        self.assertIn(f'<meta name="author" content="{CREDIT}"', landing)
        self.assertGreaterEqual(landing.count(CREDIT), 3)                      # the author meta, the byline and the footer
        self.assertIn(f"Built by <b>{CREDIT}</b>", landing)
        self.assertIn(CREDIT, read("static", "two-sided-demo.html"))
        self.assertIn(CREDIT, read("README.md"))

    def test_the_landing_shows_the_three_crafts_with_labelled_pictures(self):
        landing = read("static", "landing.html")
        section = landing.split('<section id="crafts"')[1].split("</section>")[0]
        imgs = re.findall(r"<img\b[^>]*>", section)
        self.assertEqual(len(imgs), 3)
        for img in imgs:
            self.assertRegex(img, r'alt="Illustration of [^"]{30,}"')
            self.assertIn('loading="lazy"', img)                               # the pictures never slow the first paint
            self.assertRegex(img, r'width="800" height="600"')                 # no layout jump
        self.assertEqual(section.count("Illustrative image"), 3)
        self.assertIn("not photographs of real artisans or products", section)
        for src in re.findall(r'src="(/static/img/crafts/[^"]+)"', section):
            self.assertTrue((ROOT / src.lstrip("/")).is_file(), src)
        self.assertIn('href="#crafts"', landing)                               # reachable from the top bar


if __name__ == "__main__":
    unittest.main()
