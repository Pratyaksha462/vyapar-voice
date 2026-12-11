import os
import sys
import sqlite3
import tempfile
import unittest
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

try:
    from fastapi.testclient import TestClient
    import app.main as main_mod

    HAS_FASTAPI = True
except ImportError:
    HAS_FASTAPI = False


@unittest.skipUnless(HAS_FASTAPI, "fastapi/testclient not installed in this Python environment")
class TestAPIPrivacyAndRateLimiting(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        main_mod.DB_PATH = Path(self.tmp.name) / "test.db"
        main_mod._rate_buckets.clear()
        main_mod.init_db()
        self.client = TestClient(main_mod.app)

    def tearDown(self):
        main_mod._rate_buckets.clear()
        self.tmp.cleanup()

    def test_history_is_scoped_per_device(self):
        r1 = self.client.post(
            "/api/draft",
            headers={"X-Device-Id": "device-alpha"},
            json={"transcript": "silk saree 50 pieces 800 rupees", "lang": "hi"},
        )
        self.assertEqual(r1.status_code, 200)

        r2 = self.client.post(
            "/api/draft",
            headers={"X-Device-Id": "device-beta"},
            json={"transcript": "banarasi saree 20 pieces 1500 rupees", "lang": "mr"},
        )
        self.assertEqual(r2.status_code, 200)

        hist_a = self.client.get("/api/history", headers={"X-Device-Id": "device-alpha"}).json()["items"]
        hist_b = self.client.get("/api/history", headers={"X-Device-Id": "device-beta"}).json()["items"]
        hist_none = self.client.get("/api/history").json()["items"]

        self.assertEqual(len(hist_a), 1)
        self.assertIn("silk saree", hist_a[0]["transcript"])
        self.assertEqual(len(hist_b), 1)
        self.assertIn("banarasi saree", hist_b[0]["transcript"])
        self.assertEqual(hist_none, [])

    def test_rate_limit_returns_429(self):
        old_limit = main_mod.RATE_LIMITS["llm"]
        main_mod.RATE_LIMITS["llm"] = (2, 60)
        try:
            for _ in range(2):
                ok = self.client.post(
                    "/api/translate-buyer",
                    json={"message": "What is your MOQ for 50 pieces?", "lang": "hi"},
                )
                self.assertEqual(ok.status_code, 200)

            blocked = self.client.post(
                "/api/translate-buyer",
                json={"message": "What is your MOQ for 50 pieces?", "lang": "hi"},
            )
            self.assertEqual(blocked.status_code, 429)
            self.assertIn("Retry-After", blocked.headers)
        finally:
            main_mod.RATE_LIMITS["llm"] = old_limit

    def test_rate_limiter_uses_proxy_appended_ip_and_prunes_stale_buckets(self):
        old_limit = main_mod.RATE_LIMITS["llm"]
        main_mod.RATE_LIMITS["llm"] = (2, 60)
        try:
            # Spoofing the first X-Forwarded-For entry must not bypass the proxy-appended IP (9.9.9.9)
            r1 = self.client.post(
                "/api/translate-buyer",
                headers={"X-Forwarded-For": "1.1.1.1, 9.9.9.9"},
                json={"message": "What is your MOQ for 50 pieces?", "lang": "hi"},
            )
            r2 = self.client.post(
                "/api/translate-buyer",
                headers={"X-Forwarded-For": "2.2.2.2, 9.9.9.9"},
                json={"message": "What is your MOQ for 50 pieces?", "lang": "hi"},
            )
            r3 = self.client.post(
                "/api/translate-buyer",
                headers={"X-Forwarded-For": "3.3.3.3, 9.9.9.9"},
                json={"message": "What is your MOQ for 50 pieces?", "lang": "hi"},
            )
            self.assertEqual(r1.status_code, 200)
            self.assertEqual(r2.status_code, 200)
            self.assertEqual(r3.status_code, 429)

            # Expired buckets must be cleared during pruning
            from collections import deque
            main_mod._rate_buckets[("llm", "stale-ip")] = deque([0.0])
            main_mod._last_rate_prune = 0.0
            main_mod._prune_rate_buckets(10_000.0)
            self.assertNotIn(("llm", "stale-ip"), main_mod._rate_buckets)
        finally:
            main_mod.RATE_LIMITS["llm"] = old_limit

    def test_shop_profile_deals_and_transcribe_zero_key_fallback(self):
        hdr = {"X-Device-Id": "device-round3"}
        prof = self.client.put(
            "/api/profile",
            headers=hdr,
            json={"shop_name": "Kashi Looms", "city": "Varanasi", "gst_percent": 5},
        )
        self.assertEqual(prof.status_code, 200)
        self.assertEqual(prof.json()["shop_name"], "Kashi Looms")

        buyer = self.client.post(
            "/api/translate-buyer",
            headers=hdr,
            json={"message": "What is your MOQ and price for 40 pieces of banarasi silk?", "lang": "ta"},
        )
        self.assertEqual(buyer.status_code, 200)
        deal_id = buyer.json()["deal_id"]

        draft = self.client.post(
            "/api/draft",
            headers=hdr,
            json={"transcript": "1500 rupees each 2 weeks", "lang": "ta", "buyer_context": buyer.json()["buyer_entities"], "deal_id": deal_id},
        )
        self.assertEqual(draft.status_code, 200)
        self.assertEqual(draft.json()["order_total"]["formatted_total"], "₹63,000")
        self.assertTrue(draft.json()["verification"]["verified"])

        conf = self.client.post(
            "/api/confirm",
            headers=hdr,
            json={"draft_id": draft.json()["draft_id"], "deal_id": deal_id},
        )
        self.assertEqual(conf.status_code, 200)

        deals = self.client.get("/api/deals", headers=hdr).json()
        self.assertEqual(deals["confirmed_count"], 1)
        self.assertEqual(deals["confirmed_total_inr"], 63000.0)

        asr = self.client.post(
            "/api/transcribe",
            json={"audio_b64": "UklGRgAAAABXQVZFZm10IBAAAAABAAEAQB8AAIA+AAACABAAZGF0YQAAAAA=", "mime_type": "audio/webm", "lang": "hi"},
        )
        self.assertEqual(asr.status_code, 200)
        self.assertTrue(asr.json()["needs_key_fallback"])

    def test_price_sanity_check_and_db_migration(self):
        # Simulate an older SQLite drafts table missing the Phase 2 structured columns
        old_db = Path(self.tmp.name) / "legacy.db"
        with sqlite3.connect(old_db) as conn:
            conn.execute(
                """
                CREATE TABLE drafts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    transcript TEXT NOT NULL,
                    english_draft TEXT NOT NULL,
                    hindi_readback TEXT NOT NULL,
                    confirmed INTEGER DEFAULT 0,
                    mode TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                "INSERT INTO drafts (transcript, english_draft, hindi_readback, confirmed, mode, created_at) "
                "VALUES ('old', 'old draft', 'old rb', 1, 'local_fallback', '2026-01-01')"
            )
            conn.commit()
        main_mod.DB_PATH = old_db
        main_mod.init_db()
        with sqlite3.connect(old_db) as conn:
            cols = {row[1] for row in conn.execute("PRAGMA table_info(drafts)")}
            self.assertIn("unit_price", cols)
            self.assertIn("product_keyword", cols)
            count = conn.execute("SELECT COUNT(*) FROM drafts").fetchone()[0]
            self.assertEqual(count, 1)

        hdr_a = {"X-Device-Id": "artisan-pricing-a"}
        for p in (12, 12, 12):
            d = self.client.post(
                "/api/draft",
                headers=hdr_a,
                json={"transcript": f"silk saree 50 pieces {p} dollars each 2 weeks", "lang": "hi"},
            ).json()
            self.client.post("/api/confirm", headers=hdr_a, json={"draft_id": d["draft_id"]})

        # Unusual drop: 1.2 USD vs median 12 USD
        low = self.client.post(
            "/api/draft",
            headers=hdr_a,
            json={"transcript": "silk saree 50 pieces 1.2 dollars each 2 weeks", "lang": "hi"},
        ).json()
        self.assertEqual(low["price_check"]["status"], "unusual")
        self.assertEqual(low["price_check"]["median"], 12)

        # Currency flip: INR vs USD
        flip = self.client.post(
            "/api/draft",
            headers=hdr_a,
            json={"transcript": "silk saree 50 pieces 12 rupees each 2 weeks", "lang": "hi"},
        ).json()
        self.assertEqual(flip["price_check"]["status"], "unusual")

        # Ok range
        ok_res = self.client.post(
            "/api/draft",
            headers=hdr_a,
            json={"transcript": "silk saree 50 pieces 14 dollars each 2 weeks", "lang": "hi"},
        ).json()
        self.assertEqual(ok_res["price_check"]["status"], "ok")

        # Different device -> no_history (privacy preserved)
        other = self.client.post(
            "/api/draft",
            headers={"X-Device-Id": "artisan-pricing-b"},
            json={"transcript": "silk saree 50 pieces 1.2 dollars each 2 weeks", "lang": "hi"},
        ).json()
        self.assertEqual(other["price_check"]["status"], "no_history")

    def test_order_creation_proforma_html_404_and_cross_device_isolation(self):
        hdr_a = {"X-Device-Id": "artisan-order-a"}
        hdr_b = {"X-Device-Id": "artisan-order-b"}

        draft_res = self.client.post(
            "/api/draft",
            headers=hdr_a,
            json={"transcript": "banarasi saree 50 pieces 15 dollars each 2 weeks", "lang": "hi"},
        )
        self.assertEqual(draft_res.status_code, 200)
        draft_id = draft_res.json()["draft_id"]

        # Unconfirmed draft cannot create an order
        unconfirmed = self.client.post("/api/orders", headers=hdr_a, json={"draft_id": draft_id})
        self.assertEqual(unconfirmed.status_code, 400)

        # Confirm the quote as device A
        conf = self.client.post("/api/confirm", headers=hdr_a, json={"draft_id": draft_id})
        self.assertEqual(conf.status_code, 200)

        # Cross-device isolation: device B cannot create an order for device A's draft
        leak = self.client.post("/api/orders", headers=hdr_b, json={"draft_id": draft_id})
        self.assertEqual(leak.status_code, 404)

        # Device A creates the order
        order_resp = self.client.post("/api/orders", headers=hdr_a, json={"draft_id": draft_id})
        self.assertEqual(order_resp.status_code, 200)
        order = order_resp.json()
        parsed_uuid = uuid.UUID(order["order_id"])
        self.assertEqual(str(parsed_uuid), order["order_id"])
        self.assertIn("https://wa.me/?text=", order["whatsapp_url"])
        self.assertIn(f"/order/{order['order_id']}", order["summary_text"])

        # Proforma HTML renders confirmed terms, print CSS, and zero device_id
        html_resp = self.client.get(order["order_url"])
        self.assertEqual(html_resp.status_code, 200)
        html_text = html_resp.text
        self.assertIn("Banarasi Saree", html_text)
        self.assertIn("50 pieces", html_text)
        self.assertIn("$15", html_text)
        self.assertIn("USD", html_text)
        self.assertIn("$750", html_text)
        self.assertIn("2 weeks", html_text)
        self.assertIn("Terms confirmed by the artisan by voice", html_text)
        self.assertIn("@media print", html_text)
        self.assertNotIn("artisan-order-a", html_text)

        # Unknown order_id -> 404
        missing = self.client.get("/order/00000000-0000-0000-0000-000000000000")
        self.assertEqual(missing.status_code, 404)

        # No listing endpoint
        no_list = self.client.get("/api/orders", headers=hdr_a)
        self.assertIn(no_list.status_code, (404, 405))

        # Split-screen /demo route serves cleanly
        demo = self.client.get("/demo")
        self.assertEqual(demo.status_code, 200)
        self.assertIn("Buyer (English, WhatsApp-style chat)", demo.text)

    def test_health_endpoint_and_demo_mode_rate_limit(self):
        health = self.client.get("/api/health")
        self.assertEqual(health.status_code, 200)
        hdata = health.json()
        self.assertEqual(hdata["status"], "ok")
        self.assertIn(hdata["engine_mode"], ("rules", "llm"))
        self.assertIn("tts_available", hdata)
        self.assertEqual(hdata["version"], main_mod.app.version)

        old_limit = main_mod.RATE_LIMITS["llm"]
        old_demo = os.environ.get("DEMO_MODE")
        main_mod.RATE_LIMITS["llm"] = (1, 60)
        os.environ["DEMO_MODE"] = "true"
        main_mod._rate_buckets.clear()
        try:
            for _ in range(5):
                r = self.client.post(
                    "/api/translate-buyer",
                    json={"message": "What is your MOQ for 50 pieces?", "lang": "hi"},
                )
                self.assertEqual(r.status_code, 200)
            self.assertTrue(self.client.get("/api/health").json()["demo_mode"])
        finally:
            main_mod.RATE_LIMITS["llm"] = old_limit
            main_mod._rate_buckets.clear()
            if old_demo is None:
                os.environ.pop("DEMO_MODE", None)
            else:
                os.environ["DEMO_MODE"] = old_demo

    def test_flow_token_glossary_health_and_rate_limit(self):
        health = self.client.get("/api/health").json()
        self.assertIn("flow", health)
        self.assertFalse(health["flow"]["configured"])

        glossary = self.client.get("/api/glossary")
        self.assertEqual(glossary.status_code, 200)
        terms = [t.lower() for t in glossary.json()["terms"]]
        for w in ("kodi", "darjan", "zari", "tana bana"):
            self.assertIn(w, terms)

        old_limit = main_mod.RATE_LIMITS["flow_token"]
        main_mod.RATE_LIMITS["flow_token"] = (2, 60)
        main_mod._rate_buckets.clear()
        try:
            r1 = self.client.post("/api/flow/token", headers={"X-Device-Id": "flow-dev"})
            r2 = self.client.post("/api/flow/token", headers={"X-Device-Id": "flow-dev"})
            r3 = self.client.post("/api/flow/token", headers={"X-Device-Id": "flow-dev"})
            self.assertEqual(r1.status_code, 200)
            self.assertEqual(r1.json(), {"available": False})
            self.assertEqual(r2.status_code, 200)
            self.assertEqual(r3.status_code, 429)
        finally:
            main_mod.RATE_LIMITS["flow_token"] = old_limit
            main_mod._rate_buckets.clear()

        flow_page = self.client.get("/flow-test")
        self.assertEqual(flow_page.status_code, 200)
        self.assertIn("Wispr Flow Streaming Debug Console", flow_page.text)

    def test_flow_token_access_code_and_daily_cap_endpoint(self):
        import app.flow as flow_mod

        old_code = os.environ.get("FLOW_ACCESS_CODE")
        old_key = os.environ.get("WISPR_FLOW_API_KEY")
        old_cap = os.environ.get("FLOW_TOKEN_DAILY_CAP")
        flow_mod.reset_daily_cap_state()
        main_mod._rate_buckets.clear()
        os.environ["FLOW_ACCESS_CODE"] = "secret-venue-code"
        os.environ.pop("WISPR_FLOW_API_KEY", None)
        try:
            missing = self.client.post("/api/flow/token", headers={"X-Device-Id": "flow-guard"})
            self.assertEqual(missing.status_code, 403)
            self.assertEqual(missing.json(), {"available": False, "reason": "unauthorized"})
            self.assertNotIn("secret-venue-code", missing.text)

            wrong = self.client.post(
                "/api/flow/token",
                headers={"X-Device-Id": "flow-guard", "X-Flow-Code": "nope"},
            )
            self.assertEqual(wrong.status_code, 403)
            self.assertNotIn("secret-venue-code", wrong.text)

            ok_no_key = self.client.post(
                "/api/flow/token",
                headers={"X-Device-Id": "flow-guard", "X-Flow-Code": "secret-venue-code"},
            )
            self.assertEqual(ok_no_key.status_code, 200)
            self.assertEqual(ok_no_key.json(), {"available": False})

            os.environ["WISPR_FLOW_API_KEY"] = "fl-secret-key"
            os.environ["FLOW_TOKEN_DAILY_CAP"] = "0"
            capped = self.client.post(
                "/api/flow/token",
                headers={"X-Device-Id": "flow-guard", "X-Flow-Code": "secret-venue-code"},
            )
            self.assertEqual(capped.status_code, 200)
            self.assertEqual(capped.json(), {"available": False, "reason": "cap"})
            self.assertNotIn("fl-secret-key", capped.text)
            self.assertNotIn("secret-venue-code", capped.text)
        finally:
            flow_mod.reset_daily_cap_state()
            main_mod._rate_buckets.clear()
            for k, v in (
                ("FLOW_ACCESS_CODE", old_code),
                ("WISPR_FLOW_API_KEY", old_key),
                ("FLOW_TOKEN_DAILY_CAP", old_cap),
            ):
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v

    def test_confusables_forced_choice_and_send_gate(self):
        hdr = {"X-Device-Id": "confusable-dev"}
        # Legacy request without careful_mode defaults to careful_mode=True and adds confirm_choices
        d1 = self.client.post("/api/draft", headers=hdr, json={"transcript": "50 pieces 15 dollars each 2 weeks", "lang": "hi"})
        self.assertEqual(d1.status_code, 200)
        j1 = d1.json()
        self.assertEqual(len(j1["confirm_choices"]), 1)
        self.assertEqual(j1["confirm_choices"][0]["term"], "unit_price")

        # Careful mode OFF suppresses confirm_choices
        d_off = self.client.post(
            "/api/draft",
            headers=hdr,
            json={"transcript": "50 pieces 15 dollars each 2 weeks", "lang": "hi", "careful_mode": False},
        )
        self.assertEqual(d_off.status_code, 200)
        self.assertEqual(d_off.json()["confirm_choices"], [])

        # Non-twins (12, 100, 200) return empty confirm_choices
        d_safe = self.client.post(
            "/api/draft",
            headers=hdr,
            json={"transcript": "100 pieces 200 rupees each 12 days", "lang": "hi"},
        )
        self.assertEqual(d_safe.status_code, 200)
        self.assertEqual(d_safe.json()["confirm_choices"], [])

        # Resolve choice ($15 -> $50) clears confirm_choices and verifies cleanly
        resolved = self.client.post(
            "/api/resolve-choice",
            headers=hdr,
            json={
                "draft_id": j1["draft_id"],
                "entities": j1["entities"],
                "chosen_term": "unit_price",
                "chosen_value": 50,
                "lang": "hi",
                "deal_id": j1["deal_id"],
            },
        )
        self.assertEqual(resolved.status_code, 200)
        jr = resolved.json()
        self.assertEqual(jr["confirm_choices"], [])
        self.assertEqual(jr["entities"]["price"], "$50")
        self.assertTrue(jr["verification"]["verified"])

    def test_voice_receipt_fingerprint_tamper_and_html_escape(self):
        import sqlite3
        from app.receipt import hash_device_id

        hdr = {"X-Device-Id": "receipt-dev-a"}
        d_res = self.client.post(
            "/api/draft",
            headers=hdr,
            json={"transcript": "banarasi saree 50 pieces 800 rupees each 2 weeks", "lang": "hi", "careful_mode": False},
        )
        draft_id = d_res.json()["draft_id"]

        c_res = self.client.post(
            "/api/confirm",
            headers=hdr,
            json={
                "draft_id": draft_id,
                "confirmation_transcript": "Haan <script>alert(1)</script> bhejo",
                "engine_used": "Wispr Flow app",
            },
        )
        self.assertEqual(c_res.status_code, 200)
        self.assertIn("confirmed_at_utc", c_res.json())
        self.assertIn("confirmed_at_ist", c_res.json())

        order_resp = self.client.post("/api/orders", headers=hdr, json={"draft_id": draft_id})
        self.assertEqual(order_resp.status_code, 200)
        order = order_resp.json()
        oid = order["order_id"]
        self.assertEqual(order["device_id_hash"], hash_device_id("receipt-dev-a"))
        self.assertEqual(len(order["terms_fingerprint"]), 64)
        self.assertEqual(len(order["receipt_ref"]), 8)

        # /api/orders/{id}/verify matches before tamper
        ver_ok = self.client.get(f"/api/orders/{oid}/verify")
        self.assertEqual(ver_ok.status_code, 200)
        vjson = ver_ok.json()
        self.assertTrue(vjson["matches"])
        self.assertEqual(vjson["stored_fingerprint"], order["terms_fingerprint"])
        self.assertNotIn("receipt-dev-a", ver_ok.text)

        # /order/{id} renders receipt line + escapes HTML in transcript & product
        page = self.client.get(f"/order/{oid}")
        self.assertEqual(page.status_code, 200)
        self.assertIn("Voice-confirmed by the artisan at", page.text)
        self.assertIn(f"receipt ref {order['receipt_ref']}", page.text)
        self.assertIn("terms fingerprint", page.text)
        self.assertNotIn("<script>alert(1)</script>", page.text)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", page.text)
        self.assertNotIn("receipt-dev-a", page.text)

        # Unknown id -> 404
        self.assertEqual(self.client.get("/api/orders/00000000-0000-0000-0000-000000000000/verify").status_code, 404)

        # Tamper order price in SQLite -> verify returns matches=False
        with sqlite3.connect(main_mod.DB_PATH) as conn:
            conn.execute("UPDATE orders SET unit_price = 100 WHERE order_id = ?", (oid,))
            conn.commit()
        ver_bad = self.client.get(f"/api/orders/{oid}/verify")
        self.assertEqual(ver_bad.status_code, 200)
        self.assertFalse(ver_bad.json()["matches"])


if __name__ == "__main__":
    unittest.main()
