import unittest
from pathlib import Path

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


class TestStaticPagesAndModes(unittest.TestCase):
    def test_wispr_dictation_mode_markup_and_persistence(self):
        html = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
        js = (STATIC_DIR / "app.js").read_text(encoding="utf-8")

        self.assertIn("Speak (browser mic)", html)
        self.assertIn("Dictate with Wispr Flow / type", html)
        self.assertIn("Click here, then use your Wispr Flow shortcut to dictate", html)
        self.assertIn('id="wisprDictateInput"', html)
        self.assertIn("vyaparInputMode", js)
        self.assertIn("processTranscript(val)", js)

    def test_demo_page_has_split_screen_scripts_and_postmessage(self):
        demo = (STATIC_DIR / "demo.html").read_text(encoding="utf-8")
        self.assertIn("Buyer (English, WhatsApp-style chat)", demo)
        self.assertIn("1. Inquiry", demo)
        self.assertIn("2. Counter-offer", demo)
        self.assertIn("3. Accept", demo)
        self.assertIn("Reset demo", demo)
        self.assertIn("postMessage", demo)
        self.assertIn("/api/orders", demo)


if __name__ == "__main__":
    unittest.main()
