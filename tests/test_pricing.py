import re
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.pricing import evaluate_price_sanity  # noqa: E402


class TestPricingSanityCheck(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "pricing.db"
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                CREATE TABLE drafts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    transcript TEXT NOT NULL,
                    english_draft TEXT NOT NULL,
                    hindi_readback TEXT NOT NULL,
                    confirmed INTEGER DEFAULT 0,
                    mode TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    lang TEXT NOT NULL DEFAULT 'hi',
                    entities TEXT,
                    device_id TEXT NOT NULL DEFAULT '',
                    deal_id INTEGER,
                    qty_value REAL,
                    qty_unit TEXT,
                    unit_price REAL,
                    currency TEXT,
                    product_keyword TEXT,
                    lead_time_days REAL
                )
                """
            )
            conn.commit()

    def tearDown(self):
        self.tmp.cleanup()

    def _insert_quote(self, device_id: str, product: str, price: float, currency: str, confirmed: int = 1):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO drafts (
                    transcript, english_draft, hindi_readback, confirmed, mode, created_at,
                    device_id, qty_value, qty_unit, unit_price, currency, product_keyword, lead_time_days
                )
                VALUES ('t', 'd', 'r', ?, 'local_fallback', '2026-01-01T00:00:00Z', ?, 50, 'piece', ?, ?, ?, 14)
                """,
                (confirmed, device_id, price, currency, product),
            )
            conn.commit()

    def test_unusual_low_price_after_three_usd_quotes(self):
        for p in (12.0, 11.5, 12.5):
            self._insert_quote("dev-1", "silk saree", p, "USD")

        res = evaluate_price_sanity(
            self.db_path,
            device_id="dev-1",
            product_keyword="silk saree",
            unit_price=1.2,
            currency="USD",
            lang="hi",
        )
        self.assertEqual(res["status"], "unusual")
        self.assertEqual(res["median"], 12)
        self.assertTrue(res["reason"])
        self.assertTrue(res["spoken_question"])
        self.assertFalse(re.search(r"[A-Za-z]", res["spoken_question"]))

        # Verify zero Latin letters in spoken_question for mr, hr, gu too
        for lang in ("hi", "mr", "hr", "gu"):
            r_lang = evaluate_price_sanity(
                self.db_path,
                device_id="dev-1",
                product_keyword="silk saree",
                unit_price=1.2,
                currency="USD",
                lang=lang,
            )
            self.assertEqual(r_lang["status"], "unusual")
            self.assertFalse(re.search(r"[A-Za-z]", r_lang["spoken_question"]))

    def test_currency_flip_inr_vs_usd_flagged_unusual(self):
        for p in (12.0, 12.0, 12.0):
            self._insert_quote("dev-1", "silk saree", p, "USD")

        res = evaluate_price_sanity(
            self.db_path,
            device_id="dev-1",
            product_keyword="silk saree",
            unit_price=12.0,
            currency="INR",
            lang="mr",
        )
        self.assertEqual(res["status"], "unusual")
        self.assertIn("USD", res["reason"])
        self.assertFalse(re.search(r"[A-Za-z]", res["spoken_question"]))

    def test_different_device_returns_no_history(self):
        for p in (12.0, 12.0, 12.0):
            self._insert_quote("dev-1", "silk saree", p, "USD")

        res = evaluate_price_sanity(
            self.db_path,
            device_id="dev-other",
            product_keyword="silk saree",
            unit_price=1.2,
            currency="USD",
            lang="hi",
        )
        self.assertEqual(res["status"], "no_history")
        self.assertIsNone(res["median"])
        self.assertIsNone(res["spoken_question"])

    def test_price_within_normal_range_returns_ok(self):
        for p in (12.0, 12.0, 13.0):
            self._insert_quote("dev-1", "silk saree", p, "USD")
        # Unconfirmed quote should be ignored
        self._insert_quote("dev-1", "silk saree", 999.0, "USD", confirmed=0)

        res = evaluate_price_sanity(
            self.db_path,
            device_id="dev-1",
            product_keyword="silk saree",
            unit_price=14.0,
            currency="USD",
            lang="hi",
        )
        self.assertEqual(res["status"], "ok")
        self.assertEqual(res["median"], 12)
        self.assertIsNone(res["spoken_question"])


if __name__ == "__main__":
    unittest.main()
