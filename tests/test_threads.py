"""K3: a brief sent to artisans, their quotes, and the comparison.

Thread lifecycle, a quote only after the artisan's confirm gate, simulated replies that go through the same
draft + verification pipeline (never hard-coded), per-piece / total normalisation, deadline feasibility,
cheapest / fastest tags only from data, cross-device isolation, 404s and hostile input.
"""

import asyncio
import json
import os
import re
import sqlite3
import sys
import tempfile
import types
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

try:
    import httpx  # noqa: F401
except ImportError:
    sys.modules["httpx"] = types.ModuleType("httpx")

from app.refdata import load_sample_artisans  # noqa: E402
from app.threads import compute_tags, normalise_quote, simulated_reply_script  # noqa: E402

try:
    from fastapi.testclient import TestClient
    import app.main as main_mod

    HAS_FASTAPI = True
except ImportError:
    HAS_FASTAPI = False

TODAY = date(2026, 12, 11)
BRIEF = "20 Madhubani paintings A3 size, budget 1500 rupees each, 15 jan tak"
ARTISANS = {a["id"]: a for a in load_sample_artisans()["artisans"]}
MEERA, RUKMINI, ANJU, PUSHPA = "sample-01", "sample-02", "sample-03", "sample-04"


class TestPureHelpers(unittest.TestCase):
    BRIEF = {"quantity": {"value": 20}, "size": {"key": "A3"}, "craft": {"key": "madhubani"}}

    def test_per_piece_quote_gets_a_total(self):
        n = normalise_quote({"price": "₹1700", "price_scope": "unit", "quantity": "20 pieces", "timeline": "14 days"}, self.BRIEF, {}, TODAY)
        self.assertEqual((n["per_piece"], n["total"], n["basis"], n["derived"]), (1700.0, 34000.0, "per_unit", "total"))
        self.assertEqual((n["lead_days"], n["currency"], n["comparable"]), (14.0, "INR", True))

    def test_total_quote_gets_a_per_piece_price(self):
        n = normalise_quote({"price": "₹46000", "price_scope": "total", "quantity": "20 pieces", "timeline": "10 days"}, self.BRIEF, {}, TODAY)
        self.assertEqual((n["per_piece"], n["total"], n["basis"], n["derived"]), (2300.0, 46000.0, "total", "per_piece"))

    def test_quantity_falls_back_to_the_brief_and_says_so(self):
        n = normalise_quote({"price": "₹1000", "price_scope": "unit", "quantity": None}, self.BRIEF, {}, TODAY)
        self.assertEqual((n["quantity"], n["quantity_from_brief"], n["total"]), (20, True, 20000.0))
        none = normalise_quote({"price": "₹1000", "price_scope": "unit"}, {"quantity": None}, {}, TODAY)
        self.assertIsNone(none["total"])                       # no quantity anywhere: no total is invented
        self.assertFalse(none["comparable"])

    def test_an_unanswered_price_basis_is_never_normalised(self):
        n = normalise_quote({"price": "₹1000", "needs_price_basis": True, "quantity": "20 pieces"}, self.BRIEF, {}, TODAY)
        self.assertEqual((n["per_piece"], n["total"], n["basis"]), (None, None, "unknown"))

    def test_deadline_feasibility_is_judged_against_the_brief(self):
        need = {"kind": "date", "iso": "2026-12-23", "label": "23 December 2026", "urgent": False}
        late = normalise_quote({"price": "₹1", "quantity": "5 pieces", "timeline": "14 days"}, self.BRIEF, {"buyer_need": need}, TODAY)
        self.assertEqual((late["delivery"]["status"], late["delivery"]["late_days"]), ("late", 2))
        fits = normalise_quote({"price": "₹1", "quantity": "5 pieces", "timeline": "10 days"}, self.BRIEF, {"buyer_need": need}, TODAY)
        self.assertEqual((fits["delivery"]["status"], fits["delivery"]["slack_days"]), ("fits", 2))
        unknown = normalise_quote({"price": "₹1", "quantity": "5 pieces"}, self.BRIEF, {"buyer_need": need}, TODAY)
        self.assertEqual(unknown["delivery"]["status"], "unknown")
        self.assertIsNone(normalise_quote({"price": "₹1", "timeline": "3 days"}, self.BRIEF, {}, TODAY)["delivery"])

    @staticmethod
    def row(i, status="quoted", per=None, total=None, qty=20, lead=None, cur="INR"):
        comparable = per is not None and total is not None
        return {"id": i, "status": status, "normalised": {"per_piece": per, "total": total, "quantity": qty,
                                                          "lead_days": lead, "currency": cur, "comparable": comparable}}

    def test_tags_only_from_data_and_never_for_a_single_quote(self):
        self.assertEqual(compute_tags([self.row(1, per=100, total=2000, lead=5)]), {1: []})
        two = compute_tags([self.row(1, per=100, total=2000, lead=9), self.row(2, per=90, total=1800, lead=12)])
        self.assertEqual(two, {1: ["fastest"], 2: ["cheapest"]})

    def test_ties_share_a_tag_and_unquoted_threads_get_none(self):
        rows = [self.row(1, per=100, total=2000, lead=7), self.row(2, per=100, total=2000, lead=7),
                self.row(3, status="sent"), self.row(4, status="declined", per=1, total=1, lead=1)]
        tags = compute_tags(rows)
        self.assertEqual(tags[1], ["cheapest", "fastest"])
        self.assertEqual(tags[2], ["cheapest", "fastest"])
        self.assertEqual((tags[3], tags[4]), ([], []))

    def test_missing_prices_or_lead_times_are_not_tagged_and_currencies_are_not_mixed(self):
        rows = [self.row(1, per=None, total=None, lead=None), self.row(2, per=50, total=1000, lead=None),
                self.row(3, per=2, total=40, lead=None, cur="USD")]
        self.assertEqual(compute_tags(rows), {1: [], 2: [], 3: []})             # one INR price, one USD price: nothing to compare
        self.assertEqual(compute_tags([self.row(1, per=5, total=100, lead=3), self.row(2, per=6, total=120, lead=None)])[2], [])

    def test_different_quantities_are_compared_per_piece(self):
        rows = [self.row(1, per=100, total=2000, qty=20), self.row(2, per=90, total=900, qty=10)]
        self.assertEqual(compute_tags(rows)[2], ["cheapest"])

    def test_scripts_come_from_the_artisans_own_data(self):
        brief = {"quantity": {"value": 20}, "size": {"key": "A3"}, "craft": {"key": "madhubani"}}
        meera = simulated_reply_script(ARTISANS[MEERA], brief)
        self.assertEqual(meera["text"], "20 pieces madhubani painting 1700 rupees each, 14 din mein ready")
        anju = simulated_reply_script(ARTISANS[ANJU], brief)
        self.assertEqual(anju["text"], "20 pieces madhubani painting total 46000 rupees, 10 din mein ready")
        for a in ARTISANS.values():
            s = simulated_reply_script(a, brief)
            if s["can_quote"]:
                rng = a["price_ranges_inr"]["A3"]
                self.assertTrue(rng["min"] <= s["price_per_piece"] <= rng["max"], a["id"])
        refusal = simulated_reply_script(ARTISANS[PUSHPA], brief)                    # 12 a month < 20
        self.assertFalse(refusal["can_quote"])
        self.assertNotRegex(refusal["text"], r"\d")                                  # a refusal contains no numbers to read as a quote
        self.assertFalse(simulated_reply_script(ARTISANS["sample-05"], brief)["can_quote"])   # no A3 for a Sikki artisan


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
        self.h = {"X-Device-Id": "buyer-dev-1"}
        self.other = {"X-Device-Id": "buyer-dev-2"}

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

    def post(self, path, **kw):
        return self.call("POST", path, **kw)

    def get(self, path, **kw):
        return self.call("GET", path, **kw)

    def make_brief(self, text=BRIEF, headers=None):
        return self.call("POST", "/api/brief", headers=headers, text=text)["brief_id"]

    def send(self, brief_id, artisans, live=None, **kw):
        body = {"artisan_ids": artisans}
        if live:
            body["live_artisan_id"] = live
        return self.call("POST", f"/api/briefs/{brief_id}/send", **kw, **body)

    def threads(self, brief_id, **kw):
        return {t["artisan"]["id"]: t for t in self.get(f"/api/briefs/{brief_id}/threads", **kw)["threads"]}

    def confirmed_draft(self, text="madhubani painting 20 pieces 1300 rupees each 10 days", headers=None):
        d = self.call("POST", "/api/draft", headers=headers, transcript=text, lang="hi")
        self.assertTrue(d["draft_id"], d)
        self.call("POST", "/api/confirm", headers=headers, draft_id=d["draft_id"])
        return d["draft_id"]


class TestLifecycle(ApiCase):
    def test_send_simulate_quote_accept_decline_and_the_order_receipt(self):
        bid = self.make_brief()
        sent = self.send(bid, [MEERA, RUKMINI, ANJU], live=ANJU)
        self.assertEqual(sent["label"], "SAMPLE DATA")
        by = {t["artisan"]["id"]: t for t in sent["threads"]}
        self.assertEqual({a: (t["status"], t["mode"], t["label"]) for a, t in by.items()},
                         {MEERA: ("sent", "simulated", "SIMULATED"), RUKMINI: ("sent", "simulated", "SIMULATED"), ANJU: ("sent", "live", "LIVE")})
        self.assertTrue(all(t["sample_data"] and t["artisan"]["sample"] for t in by.values()))
        # the sample artisans answer
        m = self.post(f"/api/threads/{by[MEERA]['id']}/simulate")
        r = self.post(f"/api/threads/{by[RUKMINI]['id']}/simulate")
        self.assertEqual((m["status"], r["status"]), ("quoted", "quoted"))
        self.assertEqual(m["label"], "SIMULATED")
        # the live artisan answers by the normal draft + confirm gate, then the quote is posted
        draft_id = self.confirmed_draft()
        live = self.post(f"/api/threads/{by[ANJU]['id']}/quote", draft_id=draft_id)
        self.assertEqual((live["status"], live["quote"]["source"], live["label"]), ("quoted", "live", "LIVE"))
        self.assertTrue(live["quote"]["verification"]["verified"])
        self.assertRegex(live["quote"]["receipt_ref"], r"^[0-9a-f]{8}$")
        self.assertEqual(len(live["quote"]["terms_fingerprint"]), 64)
        self.assertEqual(live["quote"]["english_draft"], self.get(f"/api/threads/{by[ANJU]['id']}")["quote"]["english_draft"])
        self.assertEqual({t["status"] for t in self.threads(bid).values()}, {"quoted"})
        # accept one: an order with a receipt through the existing flow
        acc = self.post(f"/api/threads/{by[MEERA]['id']}/accept")
        self.assertEqual(acc["status"], "accepted")
        order = acc["order"]
        self.assertTrue(order["order_id"] and order["receipt_ref"] and order["terms_fingerprint"])
        self.assertEqual(acc["quote"]["order"]["order_id"], order["order_id"])
        page = self.client.get(order["order_url"])
        self.assertEqual(page.status_code, 200)
        self.assertIn("SIMULATED", page.text)                                        # a sample artisan's order never reads as a voice confirmation
        self.assertNotIn("Terms confirmed by the artisan by voice", page.text)
        self.assertNotIn("Verified B2B Trade Record", page.text)
        self.assertTrue(self.get(f"/api/orders/{order['order_id']}/verify")["verified"])
        # decline another; a decision is final
        dec = self.post(f"/api/threads/{by[RUKMINI]['id']}/decline")
        self.assertEqual(dec["status"], "declined")
        self.post(f"/api/threads/{by[RUKMINI]['id']}/accept", expect=409)
        self.post(f"/api/threads/{by[MEERA]['id']}/decline", expect=409)
        self.post(f"/api/threads/{by[MEERA]['id']}/accept", expect=409)
        self.post(f"/api/threads/{by[MEERA]['id']}/simulate")                         # does not regenerate over a decision
        self.assertEqual(self.threads(bid)[MEERA]["status"], "accepted")

    def test_a_live_artisans_order_reads_as_a_real_confirmation(self):
        bid = self.make_brief()
        tid = self.send(bid, [ANJU], live=ANJU)["threads"][0]["id"]
        self.post(f"/api/threads/{tid}/quote", draft_id=self.confirmed_draft())
        order = self.post(f"/api/threads/{tid}/accept")["order"]
        page = self.client.get(order["order_url"]).text
        self.assertIn("Terms confirmed by the artisan by voice", page)
        self.assertNotIn("SIMULATED", page)

    def test_sending_twice_does_not_duplicate_and_can_still_pick_the_live_artisan(self):
        bid = self.make_brief()
        first = self.send(bid, [MEERA, RUKMINI])
        again = self.send(bid, [MEERA, RUKMINI], live=RUKMINI)
        self.assertEqual({t["id"] for t in first["threads"]}, {t["id"] for t in again["threads"]})
        self.assertEqual(len(self.threads(bid)), 2)
        self.assertEqual(self.threads(bid)[RUKMINI]["mode"], "live")
        self.send(bid, [MEERA, ANJU], live=ANJU, expect=409)                           # at most one live artisan per brief

    def test_a_question_reaches_the_live_artisan_only(self):
        bid = self.make_brief()
        by = {t["artisan"]["id"]: t for t in self.send(bid, [MEERA, ANJU], live=ANJU)["threads"]}
        q = self.post(f"/api/threads/{by[ANJU]['id']}/question", text="Can you do it in Kohbar style?")
        self.assertEqual(q["messages"][-1]["text"], "Can you do it in Kohbar style?")
        self.assertEqual(self.get(f"/api/threads/{by[ANJU]['id']}")["messages"][-1]["role"], "buyer")
        self.post(f"/api/threads/{by[MEERA]['id']}/question", text="Hello?", expect=409)   # a sample artisan cannot answer

    def test_the_live_artisan_can_ask_the_buyer_and_it_is_not_mistaken_for_a_buyer_question(self):
        bid = self.make_brief()
        by = {t["artisan"]["id"]: t for t in self.send(bid, [MEERA, ANJU], live=ANJU)["threads"]}
        live, sample = by[ANJU]["id"], by[MEERA]["id"]
        q = self.post(f"/api/threads/{live}/ask-buyer", text="  Is 150 the price, or the number of pieces?  ")
        last = q["messages"][-1]
        self.assertEqual((last["role"], last["kind"], last["text"]), ("artisan", "artisan_question", "Is 150 the price, or the number of pieces?"))
        self.assertEqual(self.get(f"/api/threads/{live}")["messages"][-1]["kind"], "artisan_question")   # the buyer's poll sees it
        self.assertEqual(self.threads(bid)[ANJU]["messages"][-1]["kind"], "artisan_question")
        # the buyer's answer goes the other way, through the existing route, and keeps its own role and kind
        a = self.post(f"/api/threads/{live}/question", text="150 is the price per piece")
        self.assertEqual([m["kind"] for m in a["messages"]], ["artisan_question", "question"])
        self.assertEqual([m["role"] for m in a["messages"]], ["artisan", "buyer"])
        # a sample artisan does not ask; bad input is refused; an unknown thread is 404
        self.post(f"/api/threads/{sample}/ask-buyer", text="Hello?", expect=409)
        self.call("POST", f"/api/threads/{live}/ask-buyer", expect=422, text="x")
        self.call("POST", f"/api/threads/{live}/ask-buyer", expect=422, text="y" * 501)
        self.post("/api/threads/99999/ask-buyer", text="Hello?", expect=404)
        # once the thread is declined it takes no more questions
        self.post(f"/api/threads/{live}/decline")
        self.post(f"/api/threads/{live}/ask-buyer", text="Still there?", expect=409)


class TestQuoteOnlyAfterTheConfirmGate(ApiCase):
    def setUp(self):
        super().setUp()
        self.bid = self.make_brief()
        self.by = {t["artisan"]["id"]: t for t in self.send(self.bid, [ANJU, MEERA], live=ANJU)["threads"]}
        self.live = self.by[ANJU]["id"]

    def test_an_unconfirmed_draft_is_refused_and_nothing_is_stored(self):
        d = self.post("/api/draft", transcript="madhubani painting 20 pieces 1300 rupees each 10 days", lang="hi")
        r = self.post(f"/api/threads/{self.live}/quote", draft_id=d["draft_id"], expect=409)
        self.assertIn("not confirmed", r["detail"])
        t = self.get(f"/api/threads/{self.live}")
        self.assertEqual((t["status"], t["quote"]), ("sent", None))
        self.post("/api/confirm", draft_id=d["draft_id"])
        self.assertEqual(self.post(f"/api/threads/{self.live}/quote", draft_id=d["draft_id"])["status"], "quoted")

    def test_an_unanswered_price_basis_is_refused_even_if_the_draft_was_confirmed(self):
        d = self.post("/api/draft", transcript="madhubani painting 20 pieces 1300 rupees 10 days", lang="hi")
        self.assertTrue(d["entities"]["needs_price_basis"])
        self.post("/api/confirm", draft_id=d["draft_id"])
        r = self.post(f"/api/threads/{self.live}/quote", draft_id=d["draft_id"], expect=409)
        self.assertIn("per piece or total", r["detail"])

    def test_a_quote_below_the_artisans_floor_needs_the_explicit_sell_anyway(self):
        self.post("/api/floors", product="madhubani painting", amount=2000, currency="INR")
        d = self.post("/api/draft", transcript="madhubani painting 20 pieces 1300 rupees each 10 days", lang="hi")
        self.assertEqual([c["kind"] for c in d["confirm_choices"]], ["floor_guard"])
        self.call("POST", "/api/confirm", expect=409, draft_id=d["draft_id"])           # the server's own guard
        self.post(f"/api/threads/{self.live}/quote", draft_id=d["draft_id"], expect=409)

    def test_a_draft_without_a_price_is_not_a_quote(self):
        draft_id = self.confirmed_draft("madhubani painting 20 pieces 10 days")
        self.post(f"/api/threads/{self.live}/quote", draft_id=draft_id, expect=409)

    def test_a_simulated_thread_is_never_quoted_from_outside(self):
        draft_id = self.confirmed_draft()
        r = self.post(f"/api/threads/{self.by[MEERA]['id']}/quote", draft_id=draft_id, expect=409)
        self.assertIn("simulate", r["detail"])

    def test_someone_elses_or_a_missing_draft_is_a_404(self):
        theirs = self.confirmed_draft(headers=self.other)
        self.post(f"/api/threads/{self.live}/quote", draft_id=theirs, expect=404)
        self.post(f"/api/threads/{self.live}/quote", draft_id=99999, expect=404)

    def test_a_requote_is_a_new_revision_and_a_closed_thread_refuses(self):
        first = self.post(f"/api/threads/{self.live}/quote", draft_id=self.confirmed_draft())
        second = self.post(f"/api/threads/{self.live}/quote", draft_id=self.confirmed_draft("madhubani painting 20 pieces 1250 rupees each 9 days"))
        self.assertEqual((first["quote"]["revision"], second["quote"]["revision"]), (1, 2))
        self.assertEqual(second["normalised"]["per_piece"], 1250.0)
        self.post(f"/api/threads/{self.live}/decline")
        self.post(f"/api/threads/{self.live}/quote", draft_id=self.confirmed_draft(), expect=409)


class TestSimulatedRepliesUseTheRealPipeline(ApiCase):
    def setUp(self):
        super().setUp()
        self.bid = self.make_brief()
        self.by = {t["artisan"]["id"]: t for t in self.send(self.bid, [MEERA, ANJU, PUSHPA])["threads"]}

    def drafts(self):
        with sqlite3.connect(main_mod.DB_PATH) as conn:
            return conn.execute("SELECT confirmed, confirmation_engine, transcript, entities FROM drafts").fetchall()

    def test_the_quote_is_what_the_engine_and_the_verifier_read_from_the_script(self):
        t = self.post(f"/api/threads/{self.by[MEERA]['id']}/simulate")
        q = t["quote"]
        self.assertEqual((q["source"], q["script"]), ("simulated", "20 pieces madhubani painting 1700 rupees each, 14 din mein ready"))
        self.assertEqual((q["entities"]["price"], q["entities"]["quantity"], q["entities"]["timeline"]), ("₹1700", "20 pieces", "14 days"))
        self.assertEqual(q["entities"]["product"], "madhubani painting")
        self.assertIs(q["verification"]["verified"], True)
        self.assertGreaterEqual(q["verification"]["total_checks"], 3)
        self.assertIn("20 pieces", q["english_draft"])
        self.assertIn("SIMULATED", q["engine"])
        rows = self.drafts()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][0], 1)
        self.assertIn("SIMULATED", rows[0][1])

    def test_it_is_not_hard_coded_a_failing_verification_means_no_quote(self):
        failing = {"verified": False, "summary": "Price does not match", "checks": [], "total_checks": 3, "matched_count": 2}
        with mock.patch.object(main_mod, "verify_terms", return_value=failing):
            t = self.post(f"/api/threads/{self.by[MEERA]['id']}/simulate")
        self.assertEqual((t["status"], t["quote"]), ("replied", None))
        self.assertTrue(t["messages"][-1]["note"].startswith("verification_failed"))
        self.assertEqual(self.drafts(), [])                                              # nothing saved, nothing to accept
        self.post(f"/api/threads/{self.by[MEERA]['id']}/accept", expect=409)
        again = self.post(f"/api/threads/{self.by[MEERA]['id']}/simulate")                # a later attempt can still succeed
        self.assertEqual(again["status"], "quoted")

    def test_the_quote_follows_what_the_engine_returns_not_the_script(self):
        real = main_mod.generate_b2b_draft

        async def other_price(text, lang="hi", **kw):
            res = await real(text.replace("1700", "1900"), lang, **kw)
            return res

        with mock.patch.object(main_mod, "generate_b2b_draft", other_price):
            t = self.post(f"/api/threads/{self.by[MEERA]['id']}/simulate")
        # the engine read 1900, the verifier compared it with the script (1700) and refused
        self.assertEqual(t["status"], "replied")
        self.assertIsNone(t["quote"])

    def test_a_reply_that_cannot_quote_is_not_turned_into_a_quote(self):
        t = self.post(f"/api/threads/{self.by[PUSHPA]['id']}/simulate")                  # 12 a month < 20 pieces
        self.assertEqual((t["status"], t["quote"]), ("replied", None))
        self.assertEqual(t["messages"][-1]["note"], "no_quote:capacity")
        self.assertIn("nahi", t["messages"][-1]["text"])
        self.assertEqual(self.drafts(), [])

    def test_per_piece_and_total_are_normalised_for_both_ways_of_quoting(self):
        meera = self.post(f"/api/threads/{self.by[MEERA]['id']}/simulate")["normalised"]
        anju = self.post(f"/api/threads/{self.by[ANJU]['id']}/simulate")["normalised"]
        self.assertEqual((meera["basis"], meera["per_piece"], meera["total"]), ("per_unit", 1700.0, 34000.0))
        self.assertEqual((anju["basis"], anju["per_piece"], anju["total"]), ("total", 2300.0, 46000.0))
        self.assertEqual((meera["quantity"], anju["quantity"]), (20, 20))

    def test_deadline_feasibility_green_and_red(self):
        t = {x["artisan"]["id"]: x for x in self.threads(self.bid).values()}
        meera = self.post(f"/api/threads/{t[MEERA]['id']}/simulate")["normalised"]["delivery"]
        self.assertEqual((meera["status"], meera["slack_days"], meera["need_label"]), ("fits", 21, "15 January 2027"))
        tight = self.make_brief("20 Madhubani paintings A3 size, budget 1500 rupees each, 23 dec tak")           # 12 days away
        row = self.send(tight, [MEERA])["threads"][0]
        late = self.post(f"/api/threads/{row['id']}/simulate")["normalised"]["delivery"]
        self.assertEqual((late["status"], late["late_days"]), ("late", 2))                                         # Meera needs 14 days

    def test_tags_appear_only_once_two_quotes_exist_and_come_from_the_data(self):
        self.post(f"/api/threads/{self.by[MEERA]['id']}/simulate")
        self.assertTrue(all(t["tags"] == [] for t in self.threads(self.bid).values()))
        self.post(f"/api/threads/{self.by[ANJU]['id']}/simulate")
        th = self.threads(self.bid)
        self.assertEqual(th[MEERA]["tags"], ["cheapest"])                 # 34,000 vs 46,000
        self.assertEqual(th[ANJU]["tags"], ["fastest"])                   # 10 days vs 14
        self.assertEqual(th[PUSHPA]["tags"], [])

    def test_simulating_twice_keeps_the_same_quote(self):
        a = self.post(f"/api/threads/{self.by[MEERA]['id']}/simulate")
        b = self.post(f"/api/threads/{self.by[MEERA]['id']}/simulate")
        self.assertEqual(a["quote"]["draft_id"], b["quote"]["draft_id"])
        self.assertEqual(len(self.drafts()), 1)

    def test_a_live_thread_cannot_be_simulated(self):
        live = self.send(self.bid, [ANJU], live=ANJU)["threads"][0]["id"]
        self.post(f"/api/threads/{live}/simulate", expect=409)


class TestIsolationErrorsAndHostileInput(ApiCase):
    def test_other_devices_see_nothing_and_can_change_nothing(self):
        bid = self.make_brief()
        tid = self.send(bid, [MEERA])["threads"][0]["id"]
        self.post(f"/api/threads/{tid}/simulate")
        paths = [("GET", f"/api/briefs/{bid}/threads"), ("GET", f"/api/threads/{tid}"), ("POST", f"/api/briefs/{bid}/send"),
                 ("POST", f"/api/threads/{tid}/simulate"), ("POST", f"/api/threads/{tid}/accept"),
                 ("POST", f"/api/threads/{tid}/decline")]
        for method, path in paths:
            body = {"artisan_ids": [MEERA]} if path.endswith("/send") else {}
            r = self.client.request(method, path, headers=self.other, json=body or None)
            self.assertEqual(r.status_code, 404, (method, path, r.text))
        for path, body in ((f"/api/threads/{tid}/quote", {"draft_id": 1}), (f"/api/threads/{tid}/question", {"text": "hello?"}),
                           (f"/api/threads/{tid}/ask-buyer", {"text": "hello?"})):
            self.assertEqual(self.client.post(path, headers=self.other, json=body).status_code, 404, path)
        self.assertEqual(self.get(f"/api/threads/{tid}")["status"], "quoted")           # untouched
        self.assertEqual(self.client.post("/api/sourcing/reset", headers=self.other).json()["threads"], 0)
        self.assertEqual(len(self.threads(bid)), 1)

    def test_not_found_and_bad_requests(self):
        bid = self.make_brief()
        self.get("/api/briefs/99999/threads", expect=404)
        self.get("/api/threads/99999", expect=404)
        self.post("/api/briefs/99999/send", expect=404, artisan_ids=[MEERA])
        for action in ("simulate", "accept", "decline"):
            self.post(f"/api/threads/99999/{action}", expect=404)
        self.post("/api/threads/99999/quote", expect=404, draft_id=1)
        self.post("/api/threads/99999/question", expect=404, text="hello?")
        self.send(bid, ["sample-99"], expect=400)
        self.send(bid, [MEERA], live=ANJU, expect=400)                                   # live must be one of the chosen
        self.call("POST", f"/api/briefs/{bid}/send", expect=422, artisan_ids=[])
        self.call("POST", f"/api/briefs/{bid}/send", expect=422, artisan_ids=[f"sample-0{i}" for i in range(1, 7)] + ["sample-07"])
        self.post(f"/api/threads/{self.send(bid, [MEERA])['threads'][0]['id']}/accept", expect=409)   # nothing quoted yet
        r = self.client.post(f"/api/briefs/{bid}/send", json={"artisan_ids": [MEERA]})
        self.assertEqual(r.status_code, 400)                                              # no device id

    def test_the_brief_must_be_fully_understood_before_it_goes_out(self):
        bid = self.make_brief("50 Madhubani paintings A3, budget 40000 rupees, 15 jan tak")      # per piece or total? unanswered
        r = self.send(bid, [ANJU], expect=409)
        self.assertIn("per piece or total", r["detail"])
        self.post(f"/api/briefs/{bid}/resolve-choice", chosen_option="total")
        self.assertEqual(len(self.send(bid, [ANJU])["threads"]), 1)

    def test_buyer_text_comes_back_as_data_never_as_markup(self):
        evil = '<script>alert(1)</script><img src=x onerror=alert(2)> 20 Madhubani paintings A3'
        bid = self.make_brief(evil)
        tid = self.send(bid, [ANJU], live=ANJU)["threads"][0]["id"]
        self.post(f"/api/threads/{tid}/question", text="<b onmouseover=alert(3)>price?</b>")
        r = self.client.get(f"/api/threads/{tid}", headers=self.h)
        self.assertTrue(r.headers["content-type"].startswith("application/json"))
        body = r.json()
        self.assertEqual(body["brief"]["text"], evil)
        self.assertEqual(body["messages"][-1]["text"], "<b onmouseover=alert(3)>price?</b>")
        self.assertNotIn("<script>", self.client.get("/sourcing").text)

    def test_the_pages_script_code_never_writes_html(self):
        for rel in ("static/sourcing.js",):
            js = (ROOT / rel).read_text(encoding="utf-8")
            for banned in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function"):
                self.assertNotIn(banned, js, (rel, banned))
        app_js = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
        section = app_js[app_js.index("// --- thread mode (K3) ---"): app_js.index("// --- end thread mode ---")]
        for banned in ("innerHTML", "insertAdjacentHTML", "document.write", "eval("):
            self.assertNotIn(banned, section, banned)

    def test_the_postmessage_listener_checks_origin_and_frame(self):
        js = (ROOT / "static" / "sourcing.js").read_text(encoding="utf-8")
        listener = js[js.index('addEventListener("message"'):]
        self.assertIn("event.origin !== window.location.origin", listener)
        self.assertIn("event.source", listener)
        self.assertNotIn('postMessage(', js.replace("// ", ""))                       # the buyer page never posts to "*"
        app_js = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
        section = app_js[app_js.index("// --- thread mode (K3) ---"): app_js.index("// --- end thread mode ---")]
        self.assertNotIn('"*"', section)
        self.assertIn("window.location.origin", section)

    def test_reset_clears_this_devices_briefs_and_threads_but_keeps_orders(self):
        bid = self.make_brief()
        tid = self.send(bid, [MEERA])["threads"][0]["id"]
        self.post(f"/api/threads/{tid}/simulate")
        order = self.post(f"/api/threads/{tid}/accept")["order"]
        other_bid = self.make_brief(headers=self.other)
        r = self.post("/api/sourcing/reset")
        self.assertEqual((r["briefs"], r["threads"]), (1, 1))
        self.get(f"/api/briefs/{bid}", expect=404)
        self.get(f"/api/threads/{tid}", expect=404)
        self.assertEqual(self.client.get(order["order_url"]).status_code, 200)            # the receipt survives
        self.assertEqual(self.get(f"/api/briefs/{other_bid}", headers=self.other)["brief_id"], other_bid)

    def test_the_database_itself_refuses_a_status_it_does_not_know(self):
        bid = self.make_brief()
        with sqlite3.connect(main_mod.DB_PATH) as conn:
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute("INSERT INTO threads (brief_id, artisan_id, status, mode, updated_at) VALUES (?, 'x', 'maybe', 'live', 'now')", (bid,))
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute("INSERT INTO threads (brief_id, artisan_id, status, mode, updated_at) VALUES (?, 'x', 'sent', 'robot', 'now')", (bid,))


if __name__ == "__main__":
    unittest.main()
