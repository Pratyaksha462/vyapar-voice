import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.receipt import (  # noqa: E402
    canonical_order_terms,
    compute_receipt_ref,
    compute_terms_fingerprint,
    format_ist_hhmm,
    hash_device_id,
    render_receipt_stamp_and_box,
    utc_and_ist_timestamps,
    verify_order_fingerprint,
)


class TestVoiceReceipt(unittest.TestCase):
    def test_stable_hash_and_receipt_ref(self):
        t1 = canonical_order_terms(
            product="Banarasi Silk",
            quantity="50 pieces",
            price=15,
            currency="usd",
            lead_time="2 weeks",
            total="$750",
        )
        t2 = canonical_order_terms(
            product=" Banarasi Silk ",
            quantity="50 pieces",
            price=15.0,
            currency="USD",
            lead_time="2 weeks",
            total="$750",
        )
        fp1 = compute_terms_fingerprint(t1)
        fp2 = compute_terms_fingerprint(t2)
        self.assertEqual(fp1, fp2)
        self.assertEqual(len(fp1), 64)

        ref1 = compute_receipt_ref("ord-uuid-123", fp1)
        ref2 = compute_receipt_ref("ord-uuid-123", fp2)
        self.assertEqual(ref1, ref2)
        self.assertEqual(len(ref1), 8)

    def test_tamper_detection_on_every_term(self):
        terms = canonical_order_terms(
            product="Silk Saree",
            quantity="50 pieces",
            price=800,
            currency="INR",
            lead_time="2 weeks",
            total="₹40,000",
        )
        stored_fp = compute_terms_fingerprint(terms)
        row = {
            "order_id": "ord-1",
            "product": "Silk Saree",
            "quantity": "50 pieces",
            "unit_price": 800.0,
            "currency": "INR",
            "lead_time": "2 weeks",
            "formatted_total": "₹40,000",
            "terms_fingerprint": stored_fp,
            "receipt_ref": compute_receipt_ref("ord-1", stored_fp),
            "confirmed_at_utc": "2026-12-10T10:00:00+00:00",
            "confirmed_at_ist": "2026-12-10T15:30:00+05:30",
            "engine_used": "Wispr Flow app",
            "device_id_hash": hash_device_id("dev-1"),
        }
        self.assertTrue(verify_order_fingerprint(row)["matches"])

        # Tamper any canonical field -> fingerprint mismatch detected
        for field, bad_val in (
            ("unit_price", 80.0),
            ("quantity", "15 pieces"),
            ("currency", "USD"),
            ("lead_time", "1 week"),
            ("formatted_total", "₹4,000"),
            ("product", "Cotton"),
        ):
            tampered = dict(row)
            tampered[field] = bad_val
            res = verify_order_fingerprint(tampered)
            self.assertFalse(res["matches"], f"Tamper undetected for {field}")
            self.assertEqual(res["stored_fingerprint"], stored_fp)
            self.assertNotEqual(res["recomputed_fingerprint"], stored_fp)

    def test_device_hash_and_ist_timestamps(self):
        raw_id = "device-secret-uuid-999"
        h = hash_device_id(raw_id)
        self.assertNotEqual(h, raw_id)
        self.assertEqual(len(h), 64)
        self.assertEqual(h, hash_device_id(raw_id))

        dt = datetime(2026, 12, 10, 15, 0, tzinfo=timezone.utc)
        ts = utc_and_ist_timestamps(dt)
        self.assertEqual(ts["ist_hhmm"], "20:30 IST")
        self.assertEqual(format_ist_hhmm(ts["ist"]), "20:30 IST")

    def test_html_escaping_in_receipt_rendering(self):
        row = {
            "order_id": "ord-xss-1",
            "product": "<img src=x onerror=alert(1)>",
            "quantity": "50 pieces",
            "unit_price": 500,
            "currency": "INR",
            "lead_time": "2 weeks",
            "formatted_total": "₹25,000",
            "confirmed_at_utc": "2026-12-10T10:00:00+00:00",
            "confirmed_at_ist": "2026-12-10T15:30:00+05:30",
            "confirmation_transcript": "Haan <script>alert(1)</script> bhejo",
            "engine_used": "Wispr Flow <b>app</b>",
            "device_id_hash": hash_device_id("dev-xss"),
            "receipt_ref": "ab12cd34",
            "terms_fingerprint": compute_terms_fingerprint(
                canonical_order_terms(
                    product="<img src=x onerror=alert(1)>",
                    quantity="50 pieces",
                    price=500,
                    currency="INR",
                    lead_time="2 weeks",
                    total="₹25,000",
                )
            ),
        }
        ver = verify_order_fingerprint(row)
        rendered = render_receipt_stamp_and_box(row, ver)
        self.assertIn("Voice-confirmed by the artisan at 15:30 IST", rendered["stamp_html"])
        self.assertIn("receipt ref ab12cd34", rendered["stamp_html"])
        self.assertIn("terms fingerprint", rendered["stamp_html"])
        self.assertNotIn("<script>", rendered["box_html"])
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", rendered["box_html"])
        self.assertNotIn("<b>app</b>", rendered["box_html"])
        self.assertNotIn("dev-xss", rendered["box_html"])


if __name__ == "__main__":
    unittest.main()
