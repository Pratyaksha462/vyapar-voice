"""M13: the artisan's basic data reaches the deal.

When a quote becomes an order, the proforma and the WhatsApp summary say WHO is selling. A real artisan's own saved profile
(self-declared: nothing is checked by anyone) is used for an order made on their desk; a sample artisan's thread uses the
fictional sample artisan, never the device's own profile. The seller is a snapshot taken when the order is made, it is not
part of the tamper-evident terms (so the receipt fingerprint does not change), everything on the page is escaped, an order
made before this existed still renders, and a simulated quote is signed by the sample artisan instead of ending blank.
The first-run setup card asks once (name, craft and place, optional UPI), in five languages, and never inside the demo.
"""

import json
import os
import re
import shutil
import sqlite3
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

try:
    from fastapi.testclient import TestClient
    import app.main as main_mod

    HAS_FASTAPI = True
except ImportError:
    HAS_FASTAPI = False

TODAY = date(2026, 12, 11)
BRIEF = "I need 10 Banarasi silk sarees, ₹9,000 per piece, by 25 January, for a wedding."
REKHA = "sample-08"
PROFILE = {"shop_name": "Kashi Handloom Works", "owner_name": "Test Owner", "city": "Varanasi", "upi_id": "kashi@bank",
           "gstin": "09ABCDE1234F1Z5", "gst_percent": 0}
SELLER_BOX = '<div class="seller-box">'          # the CSS rule has the same class name, so the opening tag is what proves it is on the page
HAS_NODE = shutil.which("node") is not None


@unittest.skipUnless(HAS_FASTAPI, "fastapi/testclient not installed")
class ApiCase(unittest.TestCase):
    def setUp(self):
        self._old = os.environ.get("VYAPAR_TODAY")
        os.environ["VYAPAR_TODAY"] = TODAY.isoformat()
        [os.environ.pop(_k, None) for _k in ("OPENAI_API_KEY", "LLM_API_KEY", "ASR_API_KEY")]
        self.tmp = tempfile.TemporaryDirectory()
        main_mod.DB_PATH = Path(self.tmp.name) / "test.db"
        main_mod._rate_buckets.clear()
        main_mod.init_db()
        self.client = TestClient(main_mod.app)
        self.a = {"X-Device-Id": "seller-device-a"}
        self.b = {"X-Device-Id": "seller-device-b"}

    def tearDown(self):
        main_mod._rate_buckets.clear()
        self.tmp.cleanup()
        if self._old is None:
            os.environ.pop("VYAPAR_TODAY", None)
        else:
            os.environ["VYAPAR_TODAY"] = self._old

    def call(self, method, path, headers=None, expect=200, **body):
        r = self.client.request(method, path, headers=headers or self.a, json=body or None)
        self.assertEqual(r.status_code, expect, r.text)
        return r.json()

    def save_profile(self, headers=None, **over):
        return self.call("PUT", "/api/profile", headers=headers, **{**PROFILE, **over})

    def direct_order(self, headers=None, text="madhubani painting 20 pieces 1300 rupees each 10 days"):
        d = self.call("POST", "/api/draft", headers=headers, transcript=text, lang="hi")
        self.call("POST", "/api/confirm", headers=headers, draft_id=d["draft_id"])
        return self.call("POST", "/api/orders", headers=headers, draft_id=d["draft_id"])

    def page(self, order, headers=None):
        r = self.client.get(order["order_url"], headers=headers or self.a)
        self.assertEqual(r.status_code, 200)
        return r.text

    def thread_order(self, headers=None):
        h = headers or self.a
        brief_id = self.call("POST", "/api/brief", headers=h, text=BRIEF)["brief_id"]
        thread = self.call("POST", f"/api/briefs/{brief_id}/send", headers=h, artisan_ids=[REKHA])["threads"][0]
        quoted = self.call("POST", f"/api/threads/{thread['id']}/simulate", headers=h)
        accepted = self.call("POST", f"/api/threads/{thread['id']}/accept", headers=h)
        return quoted, accepted["order"]


class TestTheSellerOnAnOrderMadeOnTheArtisansDesk(ApiCase):
    def test_the_saved_profile_is_who_is_selling(self):
        self.save_profile()
        order = self.direct_order()
        self.assertEqual(order["seller"]["kind"], "artisan")
        self.assertEqual((order["seller"]["name"], order["seller"]["place"], order["seller"]["owner"]), ("Kashi Handloom Works", "Varanasi", "Test Owner"))
        self.assertIn("Seller: Kashi Handloom Works (Varanasi)", order["summary_text"])
        page = self.page(order)
        self.assertIn(SELLER_BOX, page)
        for expected in ("Kashi Handloom Works", "Owner: Test Owner", "Place: Varanasi", "09ABCDE1234F1Z5"):
            self.assertIn(expected, page)
        self.assertIn("Vyapar-Voice does not check it", page)              # the GSTIN is typed in by the seller, never claimed as checked
        self.assertNotIn("SAMPLE ARTISAN", page)
        self.assertIn("Seller%3A%20Kashi%20Handloom%20Works", page)         # the WhatsApp text on the page says who is selling too

    def test_no_profile_means_no_invented_seller(self):
        order = self.direct_order()
        self.assertIsNone(order["seller"])
        self.assertNotIn("Seller:", order["summary_text"])
        self.assertNotIn(SELLER_BOX, self.page(order))

    def test_a_profile_with_only_a_place_still_says_where(self):
        self.save_profile(shop_name="", owner_name="", gstin="", upi_id="")
        order = self.direct_order()
        self.assertEqual((order["seller"]["name"], order["seller"]["place"]), ("", "Varanasi"))
        self.assertIn("Seller: Varanasi", order["summary_text"])
        self.assertIn(SELLER_BOX, self.page(order))

    def test_the_seller_is_not_part_of_the_tamper_evident_terms(self):
        self.save_profile()
        with_profile = self.direct_order()
        without = self.direct_order(headers=self.b)
        self.assertEqual(with_profile["terms_fingerprint"], without["terms_fingerprint"])
        verify = self.client.get(f"/api/orders/{with_profile['order_id']}/verify").json()
        self.assertTrue(verify["verified"])

    def test_the_order_keeps_the_seller_it_was_made_with(self):
        self.save_profile()
        order = self.direct_order()
        self.save_profile(shop_name="Renamed Later", city="Elsewhere")
        page = self.page(order)
        self.assertIn("Kashi Handloom Works", page)
        self.assertNotIn("Renamed Later", page)

    def test_one_device_never_shows_another_devices_profile(self):
        self.save_profile()
        order_b = self.direct_order(headers=self.b)
        self.assertIsNone(order_b["seller"])
        self.assertNotIn("Kashi Handloom Works", self.page(order_b, headers=self.b))

    def test_everything_on_the_page_is_escaped(self):
        self.save_profile(shop_name="<script>alert(1)</script>", owner_name="<b>x</b>", city="<img src=x onerror=alert(2)>")
        page = self.page(self.direct_order())
        self.assertNotIn("<script>alert(1)", page)
        self.assertNotIn("<img src=x", page)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", page)

    def test_an_order_made_before_this_existed_still_opens(self):
        self.save_profile()
        order = self.direct_order()
        with sqlite3.connect(main_mod.DB_PATH) as conn:
            conn.execute("UPDATE orders SET seller = '' WHERE order_id = ?", (order["order_id"],))
            conn.commit()
        page = self.page(order)
        self.assertNotIn(SELLER_BOX, page)
        self.assertIn("PROFORMA ORDER CONFIRMATION", page)
        with sqlite3.connect(main_mod.DB_PATH) as conn:
            conn.execute("UPDATE orders SET seller = 'not json' WHERE order_id = ?", (order["order_id"],))
            conn.commit()
        self.assertNotIn(SELLER_BOX, self.page(order))


class TestTheSellerOnASampleArtisansDeal(ApiCase):
    def test_the_sample_artisan_is_the_seller_not_the_devices_own_profile(self):
        self.save_profile()                                                  # the device has a profile of its own
        _, order = self.thread_order()
        self.assertEqual(order["seller"]["kind"], "sample")
        self.assertEqual((order["seller"]["name"], order["seller"]["craft"]), ("Rekha", "Banarasi silk saree"))
        self.assertIn("Seller: Rekha (Varanasi, Uttar Pradesh) [SAMPLE ARTISAN, fictional]", order["summary_text"])
        page = self.page({"order_url": order["order_url"]})
        self.assertIn(SELLER_BOX, page)
        self.assertIn("SAMPLE ARTISAN", page)
        self.assertIn("Craft: Banarasi silk saree", page)
        self.assertNotIn("Kashi Handloom Works", page)
        self.assertNotIn("09ABCDE1234F1Z5", page)

    def test_the_devices_own_upi_is_never_printed_under_a_fictional_artisan(self):
        self.save_profile()                                                  # this device's profile has a UPI id
        _, order = self.thread_order()
        page = self.page({"order_url": order["order_url"]})
        self.assertNotIn("kashi@bank", page)
        self.assertNotIn("kashi@bank", order["payment_details"])
        self.assertIn("To be shared directly by the artisan", order["payment_details"])
        own = self.direct_order()                                            # their own order still carries it
        self.assertIn("kashi@bank", own["payment_details"])

    def test_it_works_with_no_profile_at_all(self):
        _, order = self.thread_order()
        self.assertEqual(order["seller"]["name"], "Rekha")
        self.assertIn("SIMULATED", self.page({"order_url": order["order_url"]}))

    def test_a_simulated_quote_is_signed_by_the_sample_artisan(self):
        quoted, _ = self.thread_order()
        draft = quoted["quote"]["english_draft"]
        self.assertTrue(draft.rstrip().endswith("Rekha, sample artisan (Varanasi, Uttar Pradesh)"), draft[-120:])
        self.assertEqual(quoted["quote"]["verification"]["verified"], True)    # the signature adds no number to verify


APP_JS = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
INDEX = (ROOT / "static" / "index.html").read_text(encoding="utf-8")


def setup_strings():
    start = APP_JS.index("const SETUP_I18N = {")
    end = APP_JS.index("};\nconst SETUP_SKIP_KEY") + 2
    out = subprocess.run(["node", "-e", f"{APP_JS[start:end]}\nconsole.log(JSON.stringify(SETUP_I18N))"],
                         capture_output=True, text=True, check=True, env={**os.environ, "NODE_NO_WARNINGS": "1"}).stdout
    return json.loads(out)


class TestTheFirstRunSetupCard(unittest.TestCase):
    def test_the_card_is_in_the_page_and_hidden_until_the_desk_decides(self):
        self.assertRegex(INDEX, r'<section id="setupCard" class="card setup-card hidden"')
        for element in ("setupForm", "setupName", "setupPlace", "setupUpi", "setupSave", "setupSkip", "setupStatus"):
            self.assertIn(f'id="{element}"', INDEX)
        self.assertLess(INDEX.index('id="setupCard"'), INDEX.index('id="threadBanner"'), "it sits at the top of the desk")

    def test_it_is_never_shown_inside_the_demo_or_to_someone_who_has_a_profile_or_said_not_now(self):
        body = APP_JS[APP_JS.index("function maybeShowSetup"):APP_JS.index("(function wireSetup()")]
        self.assertIn('classList.contains("embedded")', body)
        self.assertIn('classList.contains("thread-mode")', body)
        self.assertIn("profileIsEmpty(profile)", body)
        self.assertIn("SETUP_SKIP_KEY", body)

    def test_saving_keeps_everything_else_that_is_already_saved(self):
        body = APP_JS[APP_JS.index("(function wireSetup()"):APP_JS.index("async function loadShopProfile()")]
        for kept in ("owner_name", "gstin", "gst_percent"):
            self.assertRegex(body, rf"{kept}: .*saved\.{kept}")
        self.assertNotIn("price_floor", body.split("const payload")[1].split("};")[0])
        self.assertNotIn("declared_ids", body.split("const payload")[1].split("};")[0])
        self.assertIn('"/api/profile"', body)                                  # the same route as the My Shop tab, nothing new

    @unittest.skipUnless(HAS_NODE, "node is not installed")
    def test_every_string_exists_in_five_languages_and_is_in_the_right_script(self):
        packs = setup_strings()
        self.assertEqual(set(packs), {"en", "hi", "mr", "hr", "gu"})
        keys = set(packs["en"])
        self.assertEqual(keys, {"title", "hint", "name", "namePh", "place", "placePh", "upi", "upiPh", "save", "skip", "saved", "error", "need"})
        for lang, pack in packs.items():
            self.assertEqual(set(pack), keys, lang)
            self.assertTrue(all(v.strip() for v in pack.values()), lang)
        for lang, script in (("hi", r"[\u0900-\u097F]"), ("mr", r"[\u0900-\u097F]"), ("hr", r"[\u0900-\u097F]"), ("gu", r"[\u0A80-\u0AFF]")):
            for key in ("title", "hint", "name", "place", "save", "skip", "saved", "error", "need"):
                text = packs[lang][key]
                self.assertRegex(text, script, (lang, key))
                self.assertNotRegex(re.sub(r"UPI", "", text), r"[A-Za-z]", (lang, key))     # only the word UPI is Latin

    def test_the_card_has_no_real_persons_name_in_its_examples(self):
        for text in re.findall(r'(?:namePh|placePh): "([^"]+)"', APP_JS):
            self.assertNotRegex(text, r"Ramesh|Maurya|Sharma|Kumar|Singh")


if __name__ == "__main__":
    unittest.main()
