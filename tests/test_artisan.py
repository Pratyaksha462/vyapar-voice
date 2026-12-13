"""M14: the artisan's own end (/artisan): who is waiting for a reply, the buyers, the confirmed orders.

One read (GET /api/artisan/overview) feeds the page; the only write is what the artisan knows about a buyer
(PUT /api/deals/{id}/buyer). Everything is scoped to the device. The numbers at the top count REAL orders: a SIMULATED
order (the sample demo) is listed and tagged but never added to the confirmed value. The page is built without markup
written from data, in five languages, and every receipt is re-checked when the list is read.

Also here: the buyer-reader fix this page exposed ("can you do 100 scarves for 2 dollars each" is not an offer of 100).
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

from app.buyer_intents import price_mentions, proposed_price  # noqa: E402

try:
    from fastapi.testclient import TestClient
    import app.main as main_mod

    HAS_FASTAPI = True
except ImportError:
    HAS_FASTAPI = False

TODAY = date(2026, 12, 11)
MSG_SILK = "Hi, I need 50 silk sarees at $15 per piece, delivery by 20 January. Please confirm."
MSG_STOLE = "Hello, we want 20 cotton stoles at $9 each by 5 February."
MSG_SCARF = "Can you do 100 scarves for 2 dollars each?"
BRIEF = "I need 10 Banarasi silk sarees, ₹9,000 per piece, by 25 January, for a wedding."
HAS_NODE = shutil.which("node") is not None
ARTISAN_JS = (ROOT / "static" / "artisan.js").read_text(encoding="utf-8")
ARTISAN_HTML = (ROOT / "static" / "artisan.html").read_text(encoding="utf-8")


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
        self.a = {"X-Device-Id": "artisan-device-a"}
        self.b = {"X-Device-Id": "artisan-device-b"}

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

    def buyer_message(self, text, headers=None):
        return self.call("POST", "/api/translate-buyer", headers=headers, message=text, lang="hi")["deal_id"]

    def confirmed_order(self, deal_id, headers=None, text="cotton stole 20 pieces 700 rupees each 12 days"):
        d = self.call("POST", "/api/draft", headers=headers, transcript=text, lang="hi", deal_id=deal_id)
        self.call("POST", "/api/confirm", headers=headers, draft_id=d["draft_id"], deal_id=deal_id)
        return self.call("POST", "/api/orders", headers=headers, draft_id=d["draft_id"], deal_id=deal_id)

    def sample_order(self, headers=None):
        h = headers or self.a
        brief_id = self.call("POST", "/api/brief", headers=h, text=BRIEF)["brief_id"]
        thread = self.call("POST", f"/api/briefs/{brief_id}/send", headers=h, artisan_ids=["sample-08"])["threads"][0]
        self.call("POST", f"/api/threads/{thread['id']}/simulate", headers=h)
        return self.call("POST", f"/api/threads/{thread['id']}/accept", headers=h)["order"]

    def overview(self, headers=None):
        return self.call("GET", "/api/artisan/overview", headers=headers)


class TestTheOverview(ApiCase):
    def test_a_new_device_gets_an_honest_empty_home(self):
        out = self.overview(self.b)
        self.assertEqual((out["buyers"], out["orders"], out["profile"]), ([], [], None))
        self.assertEqual(out["summary"], {"buyers": 0, "sample_buyers": 0, "needs_reply": 0, "open_deals": 0, "orders": 0, "orders_total_inr": 0.0, "simulated_orders": 0})

    def test_who_is_waiting_for_a_reply_comes_first_and_what_they_asked_is_read_from_their_message(self):
        answered = self.buyer_message(MSG_STOLE)
        self.confirmed_order(answered)
        waiting = self.buyer_message(MSG_SILK)
        out = self.overview()
        self.assertEqual([b["deal_id"] for b in out["buyers"]], [waiting, answered], "the one waiting is listed first")
        first, second = out["buyers"]
        self.assertTrue(first["needs_reply"] and not second["needs_reply"])
        self.assertEqual(first["last_role"], "buyer")
        self.assertEqual(first["message_count"], 1)
        self.assertIn("50 sarees", first["asked"]["quantity"])
        self.assertEqual((first["asked"]["price"], first["asked"]["price_scope"], first["asked"]["deadline"]), ("$15", "unit", "20 January 2027"))
        self.assertEqual(first["last_text"], MSG_SILK)
        self.assertTrue(first["last_text_local"], "localized buyer summary is returned alongside English")
        self.assertNotEqual(first["last_text_local"], MSG_SILK)
        self.assertEqual(out["summary"]["needs_reply"], 1)
        self.assertEqual(out["summary"]["buyers"], 2)

    def test_a_confirmed_deal_is_not_waiting_and_carries_its_orders(self):
        deal = self.buyer_message(MSG_STOLE)
        order = self.confirmed_order(deal)
        buyer = self.overview()["buyers"][0]
        self.assertEqual((buyer["status"], buyer["needs_reply"], buyer["orders"]), ("confirmed", False, 1))
        self.assertEqual(buyer["orders_total_inr"], 14000.0)
        listed = self.overview()["orders"][0]
        self.assertEqual((listed["order_id"], listed["deal_id"], listed["buyer_label"]), (order["order_id"], deal, buyer["label"]))
        self.assertEqual((listed["product"], listed["unit_price_display"], listed["formatted_total"]), ("Stole", "₹700", "₹14,000"))  # "20 cotton stoles": the item is the stole
        self.assertEqual(listed["order_url"], f"/order/{order['order_id']}")

    def test_the_top_numbers_are_real_orders_and_a_sample_order_is_counted_apart(self):
        deal = self.buyer_message(MSG_STOLE)
        self.confirmed_order(deal)
        sample = self.sample_order()
        out = self.overview()
        self.assertEqual((out["summary"]["orders"], out["summary"]["orders_total_inr"], out["summary"]["simulated_orders"]), (1, 14000.0, 1))
        by_id = {o["order_id"]: o for o in out["orders"]}
        self.assertEqual(len(by_id), 2, "both are listed")
        self.assertTrue(by_id[sample["order_id"]]["simulated"])
        self.assertEqual(by_id[sample["order_id"]]["seller"]["kind"], "sample")
        self.assertIn("Banarasi silk sarees", by_id[sample["order_id"]]["buyer_label"])      # labelled with the request it came from
        self.assertFalse([o for o in out["orders"] if not o["simulated"]][0]["simulated"])
        self.assertIn("SIMULATED", out["sample_data_note"])

    def test_an_order_a_person_typed_while_playing_a_sample_artisan_is_a_sample_too(self):
        """The one-screen demo: a person plays the fictional sample artisan and types the reply (no SIMULATED engine). The
        seller on that order is the sample artisan, so it is never added to the real numbers."""
        brief_id = self.call("POST", "/api/brief", text=BRIEF)["brief_id"]
        thread = self.call("POST", f"/api/briefs/{brief_id}/send", artisan_ids=["sample-08"], live_artisan_id="sample-08")["threads"][0]
        self.assertEqual(thread["mode"], "live")
        d = self.call("POST", "/api/draft", transcript="banarasi saree 10 pieces 9500 rupees each 20 days", lang="hi")
        self.call("POST", "/api/confirm", draft_id=d["draft_id"])
        self.call("POST", f"/api/threads/{thread['id']}/quote", draft_id=d["draft_id"])
        self.call("POST", f"/api/threads/{thread['id']}/accept")
        out = self.overview()
        order = out["orders"][0]
        self.assertEqual((order["simulated"], order["sample"], order["seller"]["kind"]), (False, True, "sample"))
        self.assertEqual((out["summary"]["orders"], out["summary"]["orders_total_inr"], out["summary"]["simulated_orders"]), (0, 0.0, 1))
        self.assertEqual([(b["orders"], b["orders_total_inr"]) for b in out["buyers"]], [(1, 0.0)], "the buyer shows the order but no money")

    def test_a_real_order_is_not_a_sample(self):
        self.confirmed_order(self.buyer_message(MSG_STOLE))
        order = self.overview()["orders"][0]
        self.assertEqual((order["simulated"], order["sample"]), (False, False))

    def test_the_profile_is_the_identity_shown_at_the_top(self):
        self.call("PUT", "/api/profile", shop_name="Kashi Handloom Works", city="Varanasi")
        self.assertEqual(self.overview()["profile"], {"name": "Kashi Handloom Works", "place": "Varanasi"})

    def test_every_receipt_is_checked_again_when_the_list_is_read(self):
        deal = self.buyer_message(MSG_STOLE)
        order = self.confirmed_order(deal)
        self.assertTrue(self.overview()["orders"][0]["verified"])
        with sqlite3.connect(main_mod.DB_PATH) as conn:
            conn.execute("UPDATE orders SET formatted_total = '₹1' WHERE order_id = ?", (order["order_id"],))
            conn.commit()
        self.assertFalse(self.overview()["orders"][0]["verified"], "a changed order no longer matches its receipt")

    def test_one_device_never_sees_another_devices_buyers_or_orders(self):
        self.confirmed_order(self.buyer_message(MSG_STOLE))
        self.sample_order()
        self.assertEqual((self.overview(self.b)["buyers"], self.overview(self.b)["orders"]), ([], []))

    def test_a_title_that_is_only_a_price_is_not_used_as_the_buyers_name(self):
        deal = self.buyer_message(MSG_SCARF)
        buyer = self.overview()["buyers"][0]
        self.assertEqual(buyer["deal_id"], deal)
        self.assertRegex(buyer["label"], r"[A-Za-z]")
        self.assertTrue(buyer["label"].startswith("Can you do 100 scarves"), buyer["label"])
        long_deal = self.buyer_message("Can you do 100 handloom scarves for 2 dollars each? We are a shop in Dubai.")
        long_label = next(b["label"] for b in self.overview()["buyers"] if b["deal_id"] == long_deal)
        self.assertTrue(long_label.endswith("…") and not long_label.endswith(" ea…"), long_label)     # cut between words


class TestReadingARequestAgainIsNotAnotherBuyer(ApiCase):
    """The sample demo's inbox reads the same request on every load and language change. That must not look like new buyers."""

    def test_translate_only_saves_nothing(self):
        out = self.call("POST", "/api/translate-buyer", message=MSG_SILK, lang="hi", record=False)
        self.assertNotIn("deal_id", out)
        self.assertEqual(out["buyer_entities"]["quantity"], "50 sarees")           # it still reads the message
        self.assertEqual(self.overview()["buyers"], [])

    def test_by_default_a_pasted_buyer_message_is_still_a_buyer(self):
        for _ in range(3):
            self.call("POST", "/api/translate-buyer", message=MSG_SILK, lang="hi", record=False)
        deal = self.buyer_message(MSG_SILK)
        buyers = self.overview()["buyers"]
        self.assertEqual([b["deal_id"] for b in buyers], [deal])
        self.assertTrue(buyers[0]["needs_reply"])

    def test_the_inbox_asks_for_a_translation_only(self):
        inbox = (ROOT / "static" / "inbox.js").read_text(encoding="utf-8")
        call = inbox[inbox.index('"/api/translate-buyer"'):][:400]
        self.assertIn("record: false", call)


class TestTheSampleDemosRequestIsNotABuyerWaiting(ApiCase):
    """On the one device that is both buyer and artisan (the demo), the desk reads the sourcing request again each time it
    loads (a reload, Back) and saves each read. Those copies are one sample request, not several buyers waiting."""

    def demo_request(self):
        brief_id = self.call("POST", "/api/brief", text=BRIEF)["brief_id"]
        thread = self.call("POST", f"/api/briefs/{brief_id}/send", artisan_ids=["sample-08"], live_artisan_id="sample-08")["threads"][0]
        full = self.call("GET", f"/api/threads/{thread['id']}")
        return thread["id"], full["brief"]["buyer_message_en"]       # the text the inbox and the desk are shown

    def test_many_reads_of_the_same_request_are_one_sample_buyer_and_nobody_is_waiting(self):
        _, text = self.demo_request()
        for _ in range(4):
            self.call("POST", "/api/translate-buyer", message=text, lang="hi")          # what the desk does on every load
        out = self.overview()
        self.assertEqual(len(out["buyers"]), 1, "the copies are collapsed")
        self.assertTrue(out["buyers"][0]["sample"])
        self.assertFalse(out["buyers"][0]["needs_reply"])
        self.assertEqual((out["summary"]["buyers"], out["summary"]["sample_buyers"], out["summary"]["needs_reply"]), (0, 1, 0))

    def test_the_copy_that_got_furthest_is_the_one_kept(self):
        thread_id, text = self.demo_request()
        first = self.call("POST", "/api/translate-buyer", message=text, lang="hi")["deal_id"]            # the desk's own deal for this request
        d = self.call("POST", "/api/draft", transcript="banarasi saree 10 pieces 9500 rupees each 20 days", lang="hi", deal_id=first)
        self.call("POST", "/api/confirm", draft_id=d["draft_id"], deal_id=first)
        self.call("POST", f"/api/threads/{thread_id}/quote", draft_id=d["draft_id"])
        self.call("POST", f"/api/threads/{thread_id}/accept")
        for _ in range(3):
            self.call("POST", "/api/translate-buyer", message=text, lang="hi")                         # later reloads
        out = self.overview()
        self.assertEqual([b["deal_id"] for b in out["buyers"]], [first])
        self.assertEqual((out["buyers"][0]["status"], out["buyers"][0]["orders"], out["buyers"][0]["orders_total_inr"]), ("confirmed", 1, 0.0))
        self.assertEqual((out["summary"]["orders"], out["summary"]["orders_total_inr"], out["summary"]["simulated_orders"], out["summary"]["needs_reply"]), (0, 0.0, 1, 0))

    def test_a_real_buyer_message_that_is_not_a_sourcing_request_still_waits(self):
        self.demo_request()
        deal = self.buyer_message(MSG_SILK)
        out = self.overview()
        by_id = {b["deal_id"]: b for b in out["buyers"]}
        self.assertTrue(by_id[deal]["needs_reply"] and not by_id[deal]["sample"])
        self.assertEqual((out["summary"]["buyers"], out["summary"]["needs_reply"]), (1, 1))


class TestWhatTheArtisanKnowsAboutABuyer(ApiCase):
    def test_details_are_saved_tidied_and_become_the_buyers_name(self):
        deal = self.buyer_message(MSG_SILK)
        before = self.overview()["buyers"][0]
        out = self.call("PUT", f"/api/deals/{deal}/buyer", buyer_name="  Test   Buyer  Trading ", buyer_place=" Dubai,\n UAE ", buyer_note="Pays in USD.\nPrefers WhatsApp.")
        self.assertEqual((out["buyer_name"], out["buyer_place"]), ("Test Buyer Trading", "Dubai, UAE"))
        self.assertEqual(out["buyer_note"], "Pays in USD.\nPrefers WhatsApp.")          # a note may have lines; a name may not
        after = self.overview()["buyers"][0]
        self.assertEqual((after["label"], after["buyer_place"], after["buyer_note"]), ("Test Buyer Trading", "Dubai, UAE", "Pays in USD.\nPrefers WhatsApp."))
        self.assertEqual(after["updated_at"], before["updated_at"], "saving a note does not make an old buyer look new")
        again = self.call("GET", f"/api/deals/{deal}")["deal"]
        self.assertEqual(again["buyer_name"], "Test Buyer Trading")          # the desk's own reader sees it too (additive field)

    def test_clearing_the_name_goes_back_to_the_deals_own_title(self):
        deal = self.buyer_message(MSG_SILK)
        title = self.overview()["buyers"][0]["title"]
        self.call("PUT", f"/api/deals/{deal}/buyer", buyer_name="Someone")
        self.call("PUT", f"/api/deals/{deal}/buyer", buyer_name="", buyer_place="", buyer_note="")
        self.assertEqual(self.overview()["buyers"][0]["label"], title)

    def test_it_is_this_devices_deal_only(self):
        deal = self.buyer_message(MSG_SILK)
        self.call("PUT", f"/api/deals/{deal}/buyer", headers=self.b, expect=404, buyer_name="x")
        self.call("PUT", "/api/deals/9999/buyer", expect=404, buyer_name="x")
        self.assertEqual(self.overview()["buyers"][0]["buyer_name"], "")

    def test_oversized_details_are_refused(self):
        deal = self.buyer_message(MSG_SILK)
        self.call("PUT", f"/api/deals/{deal}/buyer", expect=422, buyer_name="n" * 81)
        self.call("PUT", f"/api/deals/{deal}/buyer", expect=422, buyer_note="n" * 301)


class TestAnOfferIsNotAQuantity(unittest.TestCase):
    """"Can you do 100 scarves for 2 dollars each?" was read as an offer of $100: the 100 is how many."""

    def offered(self, text):
        mentions = price_mentions(text)
        return proposed_price(text.lower(), True), mentions

    def test_a_number_followed_by_a_product_is_a_quantity_not_an_offer(self):
        for text in ("Can you do 100 scarves for 2 dollars each?", "Can you do 100 stoles at 3 dollars each?",
                     "Can you do 100 handloom scarves for 2 dollars each? We are a shop in Dubai.", "Can you do 100 paintings for 1500 each?"):
            proposal, mentions = self.offered(text)
            self.assertNotIn(100.0, [amount for _, _, amount in mentions], text)
            self.assertNotIn(10.0, [amount for _, _, amount in mentions], f"{text}: the number is read whole")
            self.assertTrue(proposal is None or proposal[1] != 100.0, text)

    def test_a_real_offer_is_still_an_offer(self):
        for text, amount in (("Can you do 700?", 700.0), ("can you do 150 only", 150.0), ("How about 650 please", 650.0),
                             ("Can you do 700 per piece?", 700.0), ("Can you do 700 for 50 pieces?", 700.0),
                             ("We need 50 sarees at 800 each. Can you do 700?", 700.0), ("Can you do 700. We need 50 pieces.", 700.0),
                             ("Can you do 1200 for the whole order?", 1200.0)):
            proposal, _ = self.offered(text)
            self.assertIsNotNone(proposal, text)
            self.assertEqual(proposal[1], amount, text)


class TestThePage(unittest.TestCase):
    def test_the_route_serves_the_page_and_the_proforma_goes_back_to_it(self):
        if not HAS_FASTAPI:
            self.skipTest("fastapi/testclient not installed")
        with TestClient(main_mod.app) as client:
            r = client.get("/artisan")
            self.assertEqual(r.status_code, 200)
            self.assertIn("text/html", r.headers["content-type"])
            self.assertEqual(r.headers.get("cache-control"), "no-cache")
        self.assertIn('"← Back to My Work" if back_href == "/artisan"', (ROOT / "app" / "main.py").read_text(encoding="utf-8"))

    def test_nothing_is_written_as_markup_from_data_and_there_are_no_inline_handlers(self):
        self.assertNotRegex(ARTISAN_JS, r"\.innerHTML|insertAdjacentHTML|document\.write|outerHTML")
        self.assertNotRegex(ARTISAN_HTML, r"\son(?:click|load|error|submit|change|input)\s*=")
        self.assertNotIn("eval(", ARTISAN_JS)

    def test_the_page_uses_only_routes_that_exist(self):
        paths = set(re.findall(r'api\(\s*[`"](/api/[^`"?$]*)', ARTISAN_JS)) | set(re.findall(r'api\(\s*`(/api/[a-z/]+)', ARTISAN_JS))
        self.assertTrue({"/api/artisan/overview"} <= paths, paths)
        features = (ROOT / "FEATURES.md").read_text(encoding="utf-8")
        for needed in ("GET /api/artisan/overview", "PUT /api/deals/{deal_id}/buyer", "GET /artisan"):
            self.assertIn(f"`{needed}`", features, needed)
        self.assertRegex(ARTISAN_JS, r"/api/deals/\$\{b\.deal_id\}/buyer")

    def test_the_desk_links_to_it_and_opens_what_it_asks_for(self):
        index = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
        app_js = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
        self.assertIn('href="/artisan" id="workLink"', index)
        self.assertIn('threadParams.get("deal")', app_js)                    # /app?deal=ID opens that buyer's negotiation
        self.assertRegex(app_js, r"resumeDeal\(state\.currentDealId, \{ keepTab:")   # ?tab=shop is not undone by a saved deal resuming
        self.assertRegex(app_js, r"if \(!keepTab\) switchTab\(\"negotiate\"\)")
        self.assertIn("/app?deal=", ARTISAN_JS)
        self.assertIn("/app?paste=1", ARTISAN_JS)
        self.assertIn("listenButton(", ARTISAN_JS)
        self.assertIn('id="listenThreadBuyerBtn"', index)
        self.assertIn('threadParams.get("paste")', app_js)
        self.assertIn("/app?tab=shop", ARTISAN_HTML)

    def test_the_way_in_from_the_demo_the_landing_and_the_proforma(self):
        demo = (ROOT / "static" / "two-sided-demo.html").read_text(encoding="utf-8")
        inbox = (ROOT / "static" / "inbox.html").read_text(encoding="utf-8")
        landing = (ROOT / "static" / "landing.html").read_text(encoding="utf-8")
        self.assertIn('href="/artisan" id="demoWorkLink"', demo)                  # the one-screen demo: always visible in its header
        self.assertIn('<a href="/artisan">My Work</a>', demo)                      # and in its footer
        self.assertRegex(inbox, r'id="doneWorkLink" href="/artisan" target="_top"')   # after the reply, from inside the demo's frame, to the whole page
        self.assertGreaterEqual(landing.count('href="/artisan"'), 2)              # the story page: the footer and the artisan call to action
        if HAS_FASTAPI:
            self.assertIn('{\'\' if back_href == "/artisan"', (ROOT / "app" / "main.py").read_text(encoding="utf-8"))

    @unittest.skipUnless(HAS_FASTAPI, "fastapi/testclient not installed")
    def test_the_proforma_links_to_my_work_without_doubling_it(self):
        tmp = tempfile.TemporaryDirectory()
        old_path = main_mod.DB_PATH
        main_mod.DB_PATH = Path(tmp.name) / "t.db"
        try:
            main_mod.init_db()
            with TestClient(main_mod.app) as client:
                h = {"X-Device-Id": "proforma-device"}
                d = client.post("/api/draft", headers=h, json={"transcript": "cotton stole 20 pieces 700 rupees each 12 days", "lang": "hi"}).json()
                client.post("/api/confirm", headers=h, json={"draft_id": d["draft_id"]})
                order = client.post("/api/orders", headers=h, json={"draft_id": d["draft_id"]}).json()
                plain = client.get(order["order_url"]).text
                from_work = client.get(order["order_url"] + "?back=/artisan").text
        finally:
            main_mod.DB_PATH = old_path
            tmp.cleanup()
        self.assertEqual(plain.count('href="/artisan">📋 My Work'), 1)
        self.assertIn("← Back to Live Demo", plain)
        self.assertIn("← Back to My Work", from_work)
        self.assertEqual(from_work.count("📋 My Work"), 0, "when it already goes back to My Work there is no second link")

    def test_it_works_offline_like_the_rest_of_the_shell(self):
        sw = (ROOT / "static" / "sw.js").read_text(encoding="utf-8")
        for item in ('"/artisan"', "/static/artisan.js?v=", "/static/artisan.css?v="):
            self.assertIn(item, sw)

    @unittest.skipUnless(HAS_NODE, "node is not installed")
    def test_every_string_exists_in_five_languages_and_is_in_the_right_script(self):
        start = ARTISAN_JS.index("const I18N = {")
        end = ARTISAN_JS.index("\n  };\n  const LOCALE") + 5
        out = subprocess.run(["node", "-e", f"{ARTISAN_JS[start:end]}\nconsole.log(JSON.stringify(I18N))"],
                             capture_output=True, text=True, check=True, env={**os.environ, "NODE_NO_WARNINGS": "1"}).stdout
        packs = json.loads(out)
        self.assertEqual(set(packs), {"en", "hi", "mr", "hr", "gu"})
        keys = set(packs["en"])
        self.assertGreater(len(keys), 40)
        used = set(re.findall(r'tr\("([A-Za-z0-9]+)"', ARTISAN_JS))
        self.assertEqual(sorted(used - keys), [], "a string the page asks for that no language has")
        for lang, pack in packs.items():
            self.assertEqual(set(pack), keys, lang)
            self.assertTrue(all(v.strip() for v in pack.values()), lang)
            for key in keys:
                self.assertEqual(pack[key].count("{n}"), packs["en"][key].count("{n}"), (lang, key))
                self.assertEqual(pack[key].count("{total}"), packs["en"][key].count("{total}"), (lang, key))
        for lang, script in (("hi", r"[\u0900-\u097F]"), ("mr", r"[\u0900-\u097F]"), ("hr", r"[\u0900-\u097F]"), ("gu", r"[\u0A80-\u0AFF]")):
            for key, text in packs[lang].items():
                self.assertRegex(text, script, (lang, key))
                stripped = re.sub(r"SIMULATED|SAMPLE|\{n\}|\{total\}", "", text)
                self.assertNotRegex(stripped, r"[A-Za-z]", (lang, key))        # only the fixed words SIMULATED and SAMPLE are Latin

    def test_the_credit_and_the_honest_labels_are_there(self):
        self.assertIn("SIMULATED", ARTISAN_JS)
        self.assertIn("Nobody checks it", ARTISAN_JS)                          # what the artisan types about a buyer is not verified by anyone


if __name__ == "__main__":
    unittest.main()
