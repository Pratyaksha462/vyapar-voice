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
            json={"transcript": "silk saree 50 pieces 10 dollars", "lang": "hi"},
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


if __name__ == "__main__":
    unittest.main()
