"""The speech vocabulary endpoint (neutral: any speech-to-text service can use it) and the removal of the old streaming
integration: its routes, page and health field are gone."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.glossary import get_trade_glossary_terms  # noqa: E402


class TestGlossary(unittest.TestCase):
    def test_contains_trade_and_product_terms(self):
        g = get_trade_glossary_terms()
        terms_lower = {t.lower() for t in g["terms"]}
        for expected in ("kodi", "darjan", "zari", "tana bana", "banarasi silk", "saree", "silk weave", "moq"):
            self.assertIn(expected, terms_lower)
        self.assertEqual(g["count"], len(g["terms"]))

    def test_no_duplicates_and_a_stable_order(self):
        g = get_trade_glossary_terms()
        lowered = [t.lower() for t in g["terms"]]
        self.assertEqual(len(lowered), len(set(lowered)))
        self.assertEqual(g, get_trade_glossary_terms())

    def test_it_is_not_tied_to_any_provider(self):
        source = (ROOT / "app" / "glossary.py").read_text(encoding="utf-8").lower()
        for brand in ("wispr", "openai", "whisper", "sarvam", "deepgram"):
            self.assertNotIn(brand, source)


class TestRoutes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            from fastapi.testclient import TestClient
            from app.main import app
        except Exception as exc:  # fastapi is not installed on every host
            raise unittest.SkipTest(f"fastapi unavailable: {exc}")
        cls.client = TestClient(app)

    def test_the_glossary_route_works(self):
        res = self.client.get("/api/glossary")
        self.assertEqual(res.status_code, 200)
        self.assertGreater(res.json()["count"], 20)

    def test_the_old_streaming_routes_are_gone(self):
        self.assertEqual(self.client.post("/api/flow/token", headers={"X-Device-Id": "x"}).status_code, 404)
        self.assertEqual(self.client.get("/flow-test").status_code, 404)
        self.assertEqual(self.client.get("/static/flow_asr.js").status_code, 404)
        self.assertEqual(self.client.get("/static/flow-test.html").status_code, 404)

    def test_health_has_no_streaming_field(self):
        health = self.client.get("/api/health").json()
        self.assertNotIn("flow", health)
        self.assertEqual(health["status"], "ok")


if __name__ == "__main__":
    unittest.main()
