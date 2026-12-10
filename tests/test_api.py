import os
import sys
import tempfile
import unittest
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
            json={"transcript": "1500 rupees 2 weeks", "lang": "ta", "buyer_context": buyer.json()["buyer_entities"], "deal_id": deal_id},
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


if __name__ == "__main__":
    unittest.main()
