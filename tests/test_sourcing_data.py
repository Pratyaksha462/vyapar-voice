"""K1: the sourcing reference data (data/sample_artisans.json, data/crafts.json).

The artisans are fictional, first name only, flagged `sample`, and the file carries no contact details,
photos or other personal data. IDs are self-declared flags, never "verified".
"""

import asyncio
import json
import os
import re
import sys
import tempfile
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

try:
    import httpx  # noqa: F401
except ImportError:
    sys.modules["httpx"] = types.ModuleType("httpx")

from app import refdata  # noqa: E402
from app.engine import SUPPORTED_LANGS, generate_b2b_draft  # noqa: E402

ARTISANS = json.loads((ROOT / "data" / "sample_artisans.json").read_text(encoding="utf-8"))
CRAFTS = json.loads((ROOT / "data" / "crafts.json").read_text(encoding="utf-8"))

# craft label -> (where its sample artisans are, the local language that is roadmap only)
CLUSTER_AND_ROADMAP = {
    "Madhubani painting": ("Madhubani / Darbhanga, Bihar", "mai"),
    "Sikki craft": ("Madhubani / Darbhanga, Bihar", "mai"),
    "Pattachitra painting": ("Raghurajpur, Puri, Odisha", "or"),
    "Banarasi silk saree": ("Varanasi, Uttar Pradesh", "bho"),
}
RAW = (ROOT / "data" / "sample_artisans.json").read_text(encoding="utf-8")

FORBIDDEN_KEYS = (
    "phone", "mobile", "whatsapp", "email", "mail", "contact", "address", "photo", "image", "picture",
    "avatar", "aadhaar", "aadhar", "pan", "gstin", "upi", "bank", "account", "ifsc", "url", "link", "website",
    "surname", "lastname", "last_name", "fullname", "full_name",
)
LATIN = re.compile(r"[A-Za-z]")


def walk(node, path=""):
    if isinstance(node, dict):
        for key, value in node.items():
            yield f"{path}/{key}", key, value
            yield from walk(value, f"{path}/{key}")
    elif isinstance(node, list):
        for i, value in enumerate(node):
            yield from walk(value, f"{path}[{i}]")


class TestSampleArtisans(unittest.TestCase):
    def setUp(self):
        self.artisans = ARTISANS["artisans"]

    def test_eight_fictional_artisans_all_flagged_sample(self):
        self.assertEqual(len(self.artisans), 8)
        self.assertIs(ARTISANS["_meta"]["sample"], True)
        self.assertEqual(ARTISANS["_meta"]["label"], "SAMPLE DATA")
        self.assertIn("FICTIONAL", ARTISANS["_meta"]["notice"])
        for a in self.artisans:
            self.assertIs(a["sample"], True, a["id"])
        self.assertEqual(len({a["id"] for a in self.artisans}), 8)

    def test_first_name_only(self):
        for a in self.artisans:
            self.assertRegex(a["name"], r"^[A-Z][a-z]+$", a["name"])

    def test_no_contact_details_photos_or_personal_data(self):
        for path, key, value in walk(ARTISANS):
            low = key.lower()
            for bad in FORBIDDEN_KEYS:
                self.assertNotIn(bad, low, f"forbidden field {path}")
            if isinstance(value, str) and not path.startswith("/_meta"):
                self.assertNotRegex(value, r"\d{7,}", path)
                self.assertNotIn("@", value, path)
                self.assertNotRegex(value, r"https?://|www\.|\.(?:jpg|jpeg|png|webp)\b", path)
        # also in the raw text, whatever the key names are
        self.assertNotRegex(RAW, r"(?<![\d.])(?:\+?91[\s-]?)?[6-9]\d{9}(?!\d)")
        self.assertNotRegex(RAW, r"[\w.+-]+@[\w-]+\.[\w.]+")

    def test_fields_and_plausible_round_numbers(self):
        crafts = {c["label"]: c for c in CRAFTS["crafts"].values()}
        for a in self.artisans:
            for field in ("id", "name", "craft", "styles", "cluster", "languages", "price_ranges_inr",
                          "monthly_capacity", "usual_lead_days", "self_declared_ids"):
                self.assertIn(field, a, (a["id"], field))
            self.assertIn(a["craft"], CLUSTER_AND_ROADMAP)
            cluster, roadmap = CLUSTER_AND_ROADMAP[a["craft"]]
            self.assertEqual(a["cluster"], cluster)
            self.assertEqual(a["languages"], ["hi"])                       # the local language (Maithili, Odia, Bhojpuri) is roadmap only
            self.assertEqual(a["languages_roadmap"], [roadmap])
            self.assertGreater(a["monthly_capacity"], 0)
            self.assertTrue(3 <= a["usual_lead_days"] <= 60)
            sizes = crafts[a["craft"]]["sizes"]
            self.assertEqual(sorted(a["price_ranges_inr"]), sorted(sizes), a["id"])
            for size, rng in a["price_ranges_inr"].items():
                self.assertLess(rng["min"], rng["max"], (a["id"], size))
                self.assertEqual(rng["min"] % 50, 0)
                self.assertEqual(rng["max"] % 50, 0)
            self.assertEqual(set(a["styles"]) - {s["label"] for s in CRAFTS["styles"].values()}, set())

    def test_all_four_crafts_and_several_styles_are_covered(self):
        crafts = {a["craft"] for a in self.artisans}
        self.assertEqual(crafts, set(CLUSTER_AND_ROADMAP))
        self.assertEqual(len([a for a in self.artisans if a["craft"] == "Madhubani painting"]), 4)
        styles = {s for a in self.artisans for s in a["styles"]}
        self.assertTrue({"Bharni", "Kachni", "Kohbar", "Godna", "Tree of Life", "Dashavatara", "Katan", "Tanchoi"} <= styles)

    def test_ids_are_self_declared_flags_never_verified(self):
        for a in self.artisans:
            ids = a["self_declared_ids"]
            self.assertEqual(set(ids), {"artisan_card", "pm_vishwakarma", "gi_craft", "udyam"}, a["id"])
            self.assertTrue(all(isinstance(v, bool) for v in ids.values()), a["id"])
        self.assertIn("self-declared", ARTISANS["_meta"]["ids_note"])
        self.assertNotRegex(RAW.lower().replace("never calls them verified", "").replace("has not been verified", "")
                            .replace("does not check them", ""), r"\bverified\b")
        self.assertTrue(any(any(a["self_declared_ids"].values()) for a in self.artisans))
        self.assertTrue(any(not any(a["self_declared_ids"].values()) for a in self.artisans))

    def test_the_artisans_differ_so_ranking_means_something(self):
        self.assertGreater(len({a["monthly_capacity"] for a in self.artisans}), 4)
        self.assertGreater(len({a["usual_lead_days"] for a in self.artisans}), 4)


class TestCraftKeywords(unittest.TestCase):
    def test_marked_for_native_review_and_four_languages(self):
        self.assertIs(CRAFTS["_meta"]["needs_native_review"], True)
        for section in ("crafts", "styles", "sizes", "use_cases"):
            for key, entry in CRAFTS[section].items():
                for lang in ("en", "hi", "mr", "gu"):
                    self.assertTrue(entry["keywords"].get(lang), (section, key, lang))

    def test_the_words_a_buyer_would_use(self):
        madhubani = CRAFTS["crafts"]["madhubani"]["keywords"]
        self.assertIn("madhubani", madhubani["en"])
        self.assertIn("mithila", madhubani["en"])
        self.assertIn("मधुबनी", madhubani["hi"])
        self.assertIn("સિક્કી", CRAFTS["crafts"]["sikki"]["keywords"]["gu"])
        self.assertIn("सिक्की", CRAFTS["crafts"]["sikki"]["keywords"]["hi"])
        for size in ("A4", "A3", "A2"):
            self.assertIn(size.lower(), CRAFTS["sizes"][size]["keywords"]["en"])
        self.assertIn("2x3 feet", CRAFTS["sizes"]["2x3ft"]["keywords"]["en"])
        for style in ("Bharni", "Kachni", "Kohbar", "Godna"):
            self.assertIn(style.lower(), CRAFTS["styles"][style.lower()]["keywords"]["en"])

    def test_keywords_are_in_the_right_script(self):
        for section in ("crafts", "styles", "sizes", "use_cases"):
            for key, entry in CRAFTS[section].items():
                for kw in entry["keywords"]["hi"] + entry["keywords"]["mr"]:
                    if re.search(r"[A-Za-z]", kw):
                        self.assertRegex(kw, r"^[0-9xX*\s]+(?:[^\sA-Za-z]+)?$|^\d", (section, key, kw))

    def test_every_size_belongs_to_the_craft_that_lists_it(self):
        for craft_key, craft in CRAFTS["crafts"].items():
            for size in craft["sizes"]:
                self.assertIn(craft_key, CRAFTS["sizes"][size]["crafts"])


class TestLoader(unittest.TestCase):
    def tearDown(self):
        os.environ.pop("VYAPAR_REFERENCE_DIR", None)
        refdata.clear_cache()

    def test_loads_the_repo_files(self):
        self.assertEqual(len(refdata.load_sample_artisans()["artisans"]), 8)
        self.assertIn("madhubani", refdata.load_crafts()["crafts"])

    def test_falls_back_to_reference_data_when_data_is_a_volume(self):
        # Docker mounts the SQLite volume at /app/data (which would hide data/*.json); the image also
        # carries the files in /app/reference_data, and an env override can point anywhere.
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "sample_artisans.json").write_text(json.dumps({"artisans": []}), encoding="utf-8")
            os.environ["VYAPAR_REFERENCE_DIR"] = tmp
            refdata.clear_cache()
            self.assertEqual(refdata.load_sample_artisans(), {"artisans": []})
            self.assertEqual(str(refdata.reference_path("sample_artisans.json")), str(Path(tmp, "sample_artisans.json")))
        refdata.clear_cache()
        self.assertEqual(len(refdata.load_sample_artisans()["artisans"]), 8)

    def test_missing_file_is_an_error_not_invented_data(self):
        with self.assertRaises(FileNotFoundError):
            refdata._load("does_not_exist.json")

    def test_the_docker_image_carries_the_data_outside_the_volume(self):
        dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
        self.assertIn("COPY data ./reference_data", dockerfile)
        self.assertNotIn("COPY data ./data", dockerfile)


class TestProductNames(unittest.TestCase):
    def test_madhubani_and_sikki_are_recognised_and_read_back_in_every_script(self):
        [os.environ.pop(_k, None) for _k in ("OPENAI_API_KEY", "LLM_API_KEY", "ASR_API_KEY")]
        for lang in SUPPORTED_LANGS:
            with self.subTest(lang=lang):
                r = asyncio.run(generate_b2b_draft("50 madhubani painting 800 rupees each 2 weeks", lang))
                self.assertEqual(r["entities"]["product"], "madhubani painting")
                self.assertFalse(LATIN.search(r["local_readback"]), r["local_readback"])
        r = asyncio.run(generate_b2b_draft("मुझे 20 मधुबनी पेंटिंग 900 रुपये प्रति नग 3 हफ्ते", "hi"))
        self.assertEqual((r["entities"]["product"], r["entities"]["quantity"]), ("madhubani painting", "20 pieces"))
        r = asyncio.run(generate_b2b_draft("sikki baskets 20 pieces 400 rupees each 10 days", "hi"))
        self.assertEqual(r["entities"]["product"], "sikki")


if __name__ == "__main__":
    unittest.main()
