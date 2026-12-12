"""The BUYER's deadline: understood from the buyer's message, kept for the whole negotiation, and
every artisan reply is judged against it (fits / late by N days / "you have not said when").

"Today" is pinned to 2026-12-10.
"""

import asyncio
import os
import re
import sqlite3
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

from app.deadlines import assess_delivery, buyer_need_from_entities  # noqa: E402
from app.engine import (  # noqa: E402
    SUPPORTED_LANGS,
    apply_voice_edit,
    buyer_need_snippets,
    carried_for_verification,
    delivery_terms_for_order,
    generate_b2b_draft,
    render_readback,
    translate_buyer_message,
)
from app.verify import verify_terms  # noqa: E402

try:
    from fastapi.testclient import TestClient
    import app.main as main_mod

    HAS_FASTAPI = True
except ImportError:
    HAS_FASTAPI = False

_LATIN = re.compile(r"[A-Za-z]")
TODAY = "2026-12-10"
WITHIN_A_WEEK = "Hello, we need 20 sarees delivered within 1 week. What is your price per piece in rupees?"
BY_NEW_YEAR = "Hello, we need 20 sarees by 1 January. What is your price per piece in rupees?"


def _run(coro):
    return asyncio.run(coro)


class Pinned(unittest.TestCase):
    def setUp(self):
        self._old = os.environ.get("VYAPAR_TODAY")
        os.environ["VYAPAR_TODAY"] = TODAY
        [os.environ.pop(_k, None) for _k in ("OPENAI_API_KEY", "LLM_API_KEY", "ASR_API_KEY")]

    def tearDown(self):
        if self._old is None:
            os.environ.pop("VYAPAR_TODAY", None)
        else:
            os.environ["VYAPAR_TODAY"] = self._old

    def buyer(self, msg, lang="hi"):
        return _run(translate_buyer_message(msg, lang))["buyer_entities"]

    def reply(self, text, ctx, lang="hi"):
        return _run(generate_b2b_draft(text, lang, buyer_context=ctx))


class TestUnderstandingTheBuyersDeadline(Pinned):
    def test_a_duration_is_a_requirement_resolved_to_a_fixed_date(self):
        need = self.buyer(WITHIN_A_WEEK)["buyer_need"]
        self.assertEqual((need["kind"], need["iso"], need["within_days"]), ("relative", "2026-12-17", 7.0))
        self.assertEqual(need["resolved_on"], TODAY)

    def test_a_date_is_a_requirement(self):
        need = self.buyer(BY_NEW_YEAR)["buyer_need"]
        self.assertEqual((need["kind"], need["iso"]), ("date", "2027-01-01"))

    def test_vague_urgent_and_festival_needs(self):
        self.assertEqual(self.buyer("We need 20 sarees by next week")["buyer_need"]["kind"], "vague")
        self.assertEqual(self.buyer("We need 20 sarees by Diwali")["buyer_need"]["kind"], "event")
        urgent = self.buyer("Urgent! Please send 20 sarees asap")["buyer_need"]
        self.assertEqual((urgent["kind"], urgent["urgent"], urgent["iso"]), ("urgent", True, None))

    def test_no_requirement_means_no_need(self):
        ctx = self.buyer("We love your Banarasi silk sarees. What is your price?")
        self.assertIsNone(ctx["buyer_need"])
        self.assertIsNone(buyer_need_from_entities({"timeline": None}))

    def test_a_buyer_question_about_delivery_time_is_not_a_requirement(self):
        self.assertIsNone(self.buyer("What is your delivery time for 50 pieces?")["buyer_need"])

    def test_the_resolved_date_does_not_drift_as_days_pass(self):
        need = self.buyer(WITHIN_A_WEEK)["buyer_need"]
        later = assess_delivery(need, 5, None, today=date(2026, 12, 14))  # 4 days later, 5-day lead time
        self.assertEqual(later["status"], "late")                          # 14+5 = 19 Dec > 17 Dec
        self.assertEqual(later["late_days"], 2)


class TestEveryReplyIsJudgedAgainstIt(Pinned):
    def test_fits_late_and_unknown(self):
        ctx = self.buyer(WITHIN_A_WEEK)
        fits = self.reply("1200 rupees per piece, 5 days", ctx)["entities"]["delivery_check"]
        self.assertEqual((fits["status"], fits["slack_days"]), ("fits", 2))
        late = self.reply("1200 rupees per piece, 4 weeks", ctx)["entities"]["delivery_check"]
        self.assertEqual((late["status"], late["late_days"], late["ready_iso"]), ("late", 21, "2027-01-07"))
        unknown = self.reply("1200 rupees per piece", ctx)["entities"]["delivery_check"]
        self.assertEqual(unknown["status"], "unknown")

    def test_exactly_on_the_deadline_fits(self):
        ctx = self.buyer(WITHIN_A_WEEK)
        self.assertEqual(self.reply("1200 rupees, 1 week", ctx)["entities"]["delivery_check"]["status"], "fits")

    def test_screen_warning_and_draft_lines(self):
        res = self.reply("1200 rupees per piece, 4 weeks", self.buyer(WITHIN_A_WEEK))
        self.assertIn("Buyer's deadline", res["confidence_warning"])
        self.assertIn("21 days late", res["confidence_warning"])
        self.assertIn("Buyer's Requested Delivery: by 17 December 2026", res["english_draft"])
        self.assertIn("Our Estimated Ready Date: 7 January 2027", res["english_draft"])
        ok = self.reply("1200 rupees per piece, 5 days", self.buyer(WITHIN_A_WEEK))
        self.assertIsNone(ok["confidence_warning"])

    def test_the_buyers_date_is_never_the_artisans_own_commitment(self):
        res = self.reply("1200 rupees per piece, 2 weeks", self.buyer(BY_NEW_YEAR))
        e = res["entities"]
        self.assertIsNone(e["deadline_iso"])             # we did not promise a date
        self.assertEqual(e["timeline"], "2 weeks")
        self.assertEqual(e["buyer_need"]["iso"], "2027-01-01")
        self.assertNotIn("\n• Delivery By:", res["english_draft"])
        self.assertEqual(e["delivery_check"]["status"], "fits")

    def test_an_explicit_artisan_date_is_compared_too(self):
        ctx = self.buyer(BY_NEW_YEAR)
        late = self.reply("1200 rupees, 10 Jan tak dunga", ctx)["entities"]["delivery_check"]
        self.assertEqual((late["status"], late["late_days"], late["basis"]), ("late", 9, "promised"))
        ok = self.reply("1200 rupees, 28 Dec tak dunga", ctx)["entities"]["delivery_check"]
        self.assertEqual((ok["status"], ok["slack_days"]), ("fits", 4))

    def test_vague_and_urgent_needs_ask_instead_of_judging(self):
        res = self.reply("1200 rupees, 2 weeks", self.buyer("We need 20 sarees by Diwali"))
        self.assertEqual(res["entities"]["delivery_check"]["status"], "vague")
        self.assertIn("Diwali", res["confidence_warning"])
        urgent = self.reply("1200 rupees, 2 weeks", self.buyer("Urgent! need 20 sarees asap"))
        self.assertEqual(urgent["entities"]["delivery_check"]["status"], "urgent")
        self.assertIn("as soon as possible", urgent["english_draft"])

    def test_no_buyer_deadline_changes_nothing(self):
        res = self.reply("1200 rupees, 2 weeks", self.buyer("We love your silk sarees. What is your price?"))
        self.assertNotIn("delivery_check", res["entities"])
        self.assertNotIn("Buyer's Requested", res["english_draft"])

    def test_voice_edit_rechecks_against_the_same_buyer_deadline(self):
        ctx = self.buyer(WITHIN_A_WEEK)
        first = self.reply("1200 rupees per piece, 4 weeks", ctx)
        self.assertEqual(first["entities"]["delivery_check"]["status"], "late")
        edited = _run(apply_voice_edit("lead time 5 days kar do", first["entities"], first["english_draft"], "hi"))
        self.assertEqual(edited["entities"]["timeline"], "5 days")
        self.assertEqual(edited["entities"]["delivery_check"]["status"], "fits")
        self.assertIsNone(edited["confidence_warning"])
        self.assertEqual(edited["entities"]["buyer_need"]["iso"], "2026-12-17")  # still remembered


class TestTheArtisanHearsTheVerdict(Pinned):
    def test_spoken_in_every_language_without_latin_letters(self):
        ctx = self.buyer(WITHIN_A_WEEK)
        for lang in SUPPORTED_LANGS:
            for reply, needle in (("1200 rupees, 4 weeks", "21"), ("1200 rupees, 5 days", None), ("1200 rupees", None)):
                text = self.reply(reply, ctx, lang)["local_readback"]
                self.assertFalse(_LATIN.search(text), (lang, reply, text))
                self.assertIn("17", text, (lang, reply))                 # the buyer's date is spoken
                if needle:
                    self.assertIn(needle, text, (lang, reply))          # and the number of days late

    def test_hindi_verdicts(self):
        ctx = self.buyer(WITHIN_A_WEEK)
        self.assertIn("आपका माल 21 दिन देर से तैयार होगा", self.reply("1200 rupees, 4 weeks", ctx)["local_readback"])
        self.assertIn("समय पर पहुँच जाएगा", self.reply("1200 rupees, 5 days", ctx)["local_readback"])
        self.assertIn("आपने अपना समय अभी नहीं बताया", self.reply("1200 rupees", ctx)["local_readback"])

    def test_switching_language_keeps_the_verdict(self):
        ctx = self.buyer(WITHIN_A_WEEK)
        ent = self.reply("1200 rupees, 4 weeks", ctx)["entities"]
        self.assertIn("21 दिवस उशिरा", render_readback(ent, "mr"))
        self.assertIn("21 દિવસ મોડો", render_readback(ent, "gu"))

    def test_buyer_message_summary_mentions_the_resolved_date(self):
        res = _run(translate_buyer_message(WITHIN_A_WEEK, "mr"))
        self.assertTrue(any("17" in p for p in res["buyer_summary_points"]), res["buyer_summary_points"])
        self.assertFalse(_LATIN.search(res["translated_text"]))


class TestVerificationNoLongerConfusesTheBuyersDeadline(Pinned):
    def verify(self, reply, ctx, lang="hi"):
        res = self.reply(reply, ctx, lang)
        return verify_terms(
            reply, res["english_draft"], res["local_readback"], lang,
            carried_terms=carried_for_verification(ctx, res["entities"]),
            ignore_snippets=buyer_need_snippets(res["entities"], lang),
        ), res

    def test_regression_price_only_reply_is_not_locked_by_the_buyers_week(self):
        ctx = self.buyer(WITHIN_A_WEEK)
        # Before the fix: "Lead Time does not match" (the buyer's 7 days was treated as spoken by the artisan).
        res = self.reply("1200 rupees per piece", ctx)
        old = verify_terms("1200 rupees per piece", res["english_draft"], res["local_readback"], "hi", carried_terms=ctx)
        self.assertFalse(old["verified"])  # documents the old failure mode when buyer data is passed through raw
        v, _ = self.verify("1200 rupees per piece", ctx)
        self.assertTrue(v["verified"], v["summary"])
        self.assertNotIn("lead_time", [c["key"] for c in v["checks"]])

    def test_buyers_dates_never_become_the_artisans_delivery_date_row(self):
        v, _ = self.verify("1200 rupees per piece, 2 weeks", self.buyer(BY_NEW_YEAR))
        self.assertTrue(v["verified"], v["summary"])
        self.assertNotIn("deadline", [c["key"] for c in v["checks"]])

    def test_every_language_stays_verified_with_a_late_verdict(self):
        ctx = self.buyer(WITHIN_A_WEEK)
        for lang in SUPPORTED_LANGS:
            v, _ = self.verify("1200 rupees per piece, 4 weeks", ctx, lang)
            self.assertTrue(v["verified"], (lang, v["summary"], v["checks"]))
            lead = [c for c in v["checks"] if c["key"] == "lead_time"][0]
            self.assertEqual(lead["readback"], "28 days", lang)

    def test_a_wrong_lead_time_in_the_readback_is_still_caught(self):
        ctx = self.buyer(WITHIN_A_WEEK)
        res = self.reply("1200 rupees per piece, 4 weeks", ctx)
        bad = res["local_readback"].replace("4 हफ्ते", "2 हफ्ते")
        v = verify_terms("1200 rupees per piece, 4 weeks", res["english_draft"], bad, "hi",
                         carried_terms=carried_for_verification(ctx, res["entities"]),
                         ignore_snippets=buyer_need_snippets(res["entities"], "hi"))
        self.assertFalse(v["verified"])

    def test_an_acceptance_still_inherits_what_it_should(self):
        ctx = self.buyer("Yes, we agree. Please deliver the 20 sarees at 1200 rupees in 2 weeks")
        v, res = self.verify("manzoor hai", ctx)
        self.assertEqual(res["entities"]["timeline"], "2 weeks")
        self.assertTrue(v["verified"], v["summary"])


class TestOrderRecordsTheGap(Pinned):
    def test_order_wording_for_each_outcome(self):
        ctx = self.buyer(WITHIN_A_WEEK)
        fits = self.reply("1200 rupees, 5 days", ctx)["entities"]
        late = self.reply("1200 rupees, 4 weeks", ctx)["entities"]
        unknown = self.reply("1200 rupees", ctx)["entities"]
        self.assertEqual(delivery_terms_for_order(fits), "17 December 2026 (as requested by buyer)")
        self.assertEqual(delivery_terms_for_order(late), "Ready by 7 January 2027 (buyer requested 17 December 2026)")
        self.assertEqual(delivery_terms_for_order(unknown), "Buyer requested 17 December 2026 (not yet confirmed)")

    def test_artisan_date_wins_but_the_difference_is_recorded(self):
        ctx = self.buyer(BY_NEW_YEAR)
        ent = self.reply("1200 rupees, 10 Jan tak dunga", ctx)["entities"]
        self.assertEqual(delivery_terms_for_order(ent), "10 January 2027 (buyer requested 1 January 2027)")

    def test_no_buyer_need_leaves_order_wording_as_before(self):
        ent = self.reply("1200 rupees, 2 weeks", self.buyer("We love your silk sarees"))["entities"]
        self.assertEqual(delivery_terms_for_order(ent), "")


@unittest.skipUnless(HAS_FASTAPI, "fastapi/testclient not installed")
class TestAcrossTheWholeNegotiation(Pinned):
    def setUp(self):
        super().setUp()
        self.tmp = tempfile.TemporaryDirectory()
        main_mod.DB_PATH = Path(self.tmp.name) / "test.db"
        main_mod._rate_buckets.clear()
        main_mod.init_db()
        self.client = TestClient(main_mod.app)
        self.h = {"X-Device-Id": "buyer-deadline-test"}

    def tearDown(self):
        main_mod._rate_buckets.clear()
        self.tmp.cleanup()
        super().tearDown()

    def post(self, path, **body):
        r = self.client.post(path, headers=self.h, json=body)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def test_a_later_buyer_message_does_not_wipe_the_deadline(self):
        first = self.post("/api/translate-buyer", message=WITHIN_A_WEEK, lang="hi")
        deal = first["deal_id"]
        self.assertEqual(first["buyer_entities"]["buyer_need"]["iso"], "2026-12-17")
        second = self.post("/api/translate-buyer", message="Price is a bit high. Can you do 1100 rupees per piece?", lang="hi", deal_id=deal)
        need = second["buyer_entities"]["buyer_need"]
        self.assertEqual(need["iso"], "2026-12-17")
        self.assertTrue(need.get("carried"))
        stored = self.client.get(f"/api/deals/{deal}", headers=self.h).json()
        self.assertEqual(stored["deal"]["buyer_entities"]["buyer_need"]["iso"], "2026-12-17")

    def test_a_new_deadline_from_the_buyer_replaces_the_old_one(self):
        first = self.post("/api/translate-buyer", message=WITHIN_A_WEEK, lang="hi")
        again = self.post("/api/translate-buyer", message="Actually we need them by 5 January", lang="hi", deal_id=first["deal_id"])
        self.assertEqual(again["buyer_entities"]["buyer_need"]["iso"], "2027-01-05")
        self.assertFalse(again["buyer_entities"]["buyer_need"].get("carried"))

    def test_draft_api_returns_check_verification_and_is_not_locked(self):
        buyer = self.post("/api/translate-buyer", message=WITHIN_A_WEEK, lang="hi")
        late = self.post("/api/draft", transcript="1200 rupees per piece, 4 weeks", lang="hi",
                         buyer_context=buyer["buyer_entities"], deal_id=buyer["deal_id"])
        self.assertEqual(late["entities"]["delivery_check"]["status"], "late")
        self.assertTrue(late["verification"]["verified"], late["verification"]["summary"])
        self.assertIn("Buyer's deadline", late["confidence_warning"])
        price_only = self.post("/api/draft", transcript="1200 rupees per piece", lang="hi",
                               buyer_context=buyer["buyer_entities"], deal_id=buyer["deal_id"])
        self.assertTrue(price_only["verification"]["verified"], price_only["verification"]["summary"])

    def test_order_and_receipt_carry_the_buyers_requirement(self):
        buyer = self.post("/api/translate-buyer", message=WITHIN_A_WEEK, lang="hi")
        d = self.post("/api/draft", transcript="1200 rupees per piece, 4 weeks", lang="hi",
                      buyer_context=buyer["buyer_entities"], deal_id=buyer["deal_id"])
        self.post("/api/confirm", draft_id=d["draft_id"], confirmation_transcript="haan theek hai", engine_used="Browser")
        order = self.post("/api/orders", draft_id=d["draft_id"])
        self.assertEqual(order["delivery_by"], "Ready by 7 January 2027 (buyer requested 17 December 2026)")
        self.assertIn("Delivery By: Ready by 7 January 2027", order["summary_text"])
        v = self.client.get(f"/api/orders/{order['order_id']}/verify").json()
        self.assertTrue(v["matches"])
        with sqlite3.connect(main_mod.DB_PATH) as conn:
            conn.execute("UPDATE orders SET delivery_by = ? WHERE order_id = ?", ("Ready by 1 January 2027", order["order_id"]))
        self.assertFalse(self.client.get(f"/api/orders/{order['order_id']}/verify").json()["matches"])


if __name__ == "__main__":
    unittest.main()
