import asyncio
import json
import sys
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

try:
    import httpx  # noqa: F401
except ImportError:
    sys.modules["httpx"] = types.ModuleType("httpx")

from app.engine import generate_b2b_draft  # noqa: E402
from app.verify import extract_terms, verify_terms  # noqa: E402

STATIC_DIR = ROOT / "static"
DOCS_DIR = ROOT / "docs"


class TestStaticPagesAndModes(unittest.TestCase):
    def test_wispr_dictation_mode_markup_and_persistence(self):
        html = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
        js = (STATIC_DIR / "app.js").read_text(encoding="utf-8")
        flow_js = (STATIC_DIR / "flow_asr.js").read_text(encoding="utf-8")

        self.assertIn("Auto", html)
        self.assertIn("Wispr Flow", html)
        self.assertIn("Browser", html)
        self.assertIn("Speak with Wispr Flow (app)", html)
        self.assertIn("Open Wispr Flow, set language to Hindi or Hinglish, click here, press your Flow shortcut", html)
        self.assertIn('autocapitalize="off"', html)
        self.assertIn('autocorrect="off"', html)
        self.assertIn('id="wisprDictateInput"', html)
        self.assertIn("vyaparInputMode", js)
        self.assertIn("vyaparSpeechEngine", js)
        self.assertIn("FlowASR", flow_js)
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

    def test_noise_test_prompts_all_20_pass_and_docs_present(self):
        prompts = json.loads((STATIC_DIR / "noise_prompts.json").read_text(encoding="utf-8"))
        self.assertEqual(len(prompts), 20)
        self.assertEqual({p["lang"] for p in prompts}, {"hi", "mr", "hr", "gu"})

        for item in prompts:
            res = asyncio.run(generate_b2b_draft(item["prompt"], item["lang"]))
            self.assertFalse(res["needs_clarification"], f"Prompt {item['id']} needed clarification")
            terms = extract_terms(res["english_draft"], "hi")
            ver = verify_terms(item["prompt"], res["english_draft"], res["local_readback"], item["lang"])
            self.assertEqual(terms["quantity"]["value"], item["expected_qty"], f"Qty mismatch on #{item['id']}")
            self.assertEqual(terms["price"]["value"], item["expected_price"], f"Price mismatch on #{item['id']}")
            self.assertEqual(terms["currency"], item["expected_currency"], f"Currency mismatch on #{item['id']}")
            self.assertEqual(terms["lead_time_days"], item["expected_lead_time_days"], f"Days mismatch on #{item['id']}")
            self.assertTrue(ver["verified"], f"Verification failed on #{item['id']}")

        harness = (STATIC_DIR / "noise-test.html").read_text(encoding="utf-8")
        self.assertIn("Numbers correct: Browser", harness)
        self.assertIn("vs Flow app", harness)
        self.assertIn("not run – no key", harness)
        self.assertIn("(A) Browser mic live", harness)
        self.assertIn("(B) Flow app dictation", harness)
        self.assertIn("(C) Flow API", harness)
        self.assertIn("browser_transcript", harness)
        self.assertIn("flow_app_transcript", harness)
        self.assertIn("flow_api_status", harness)
        self.assertIn("Download CSV", harness)
        self.assertIn("/static/noise_prompts.json", harness)
        if DOCS_DIR.is_dir():
            self.assertTrue((DOCS_DIR / "NOISE_TEST.md").is_file())

    def test_flow_test_debug_page_and_wispr_flow_docs(self):
        flow_html = (STATIC_DIR / "flow-test.html").read_text(encoding="utf-8")
        for needle in (
            "/api/flow/token",
            "Flow API: key not set (using browser/Flow app)",
            "flow_chunk=16000",
            "Token Status",
            "WebSocket State",
            "Chunk Count",
            "Detected Language",
            "Partial Transcript",
            "Final Transcript",
            "Copy Log",
            "flow_asr.js",
        ):
            self.assertIn(needle, flow_html)

        doc = (DOCS_DIR / "WISPR_FLOW.md").read_text(encoding="utf-8")
        self.assertIn("WISPR_FLOW_API_KEY", doc)
        self.assertIn("client_ws", doc)
        self.assertIn("16 kHz", doc)
        self.assertIn("Privacy", doc)

        day_doc = (DOCS_DIR / "FLOW_KEY_DAY_OF.md").read_text(encoding="utf-8")
        self.assertIn("WISPR_FLOW_API_KEY", day_doc)
        self.assertIn("/flow-test", day_doc)
        self.assertIn("flow_chunk=16000", day_doc)

    def test_phone_usability_and_docs(self):
        css = (STATIC_DIR / "styles.css").read_text(encoding="utf-8")
        self.assertIn("font-size: 18px;", css)
        self.assertIn("font-size: max(16px, 1rem);", css)
        self.assertIn("@media (max-width: 480px)", css)
        phone_doc = (DOCS_DIR / "PHONE_FLOW.md").read_text(encoding="utf-8")
        self.assertIn("iPhone", phone_doc)
        self.assertIn("Android", phone_doc)
        self.assertIn("Speak with Wispr Flow (app)", phone_doc)

    def test_language_selector_honesty_primary_and_beta_disclosure(self):
        html = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
        primary_block = html.split("lang-switch-primary", 1)[1].split("moreLangsDetails", 1)[0]
        for code in ("hi", "mr", "hr", "gu"):
            self.assertIn(f'data-lang="{code}"', primary_block)
        for beta_code in ("ta", "te", "bn", "kn", "ml"):
            self.assertNotIn(f'data-lang="{beta_code}"', primary_block)

        self.assertIn("More languages (beta)", html)
        self.assertIn("templates pending native review", html)
        for beta_code in ("ta", "te", "bn", "kn", "ml"):
            self.assertIn(f'data-lang="{beta_code}"', html)

    def test_demo_kit_docs_present(self):
        demo_doc = (DOCS_DIR / "DEMO_SCRIPT.md").read_text(encoding="utf-8")
        backup_doc = (DOCS_DIR / "BACKUP_PLAN.md").read_text(encoding="utf-8")
        self.assertIn("Speak with Wispr Flow (app)", demo_doc)
        self.assertIn("/noise-test", demo_doc)
        self.assertIn("/order/", demo_doc)
        self.assertIn("make demo", backup_doc)
        self.assertIn("speechSynthesis", backup_doc)

    def test_confusables_careful_mode_and_forced_choice_ui(self):
        html = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
        js = (STATIC_DIR / "app.js").read_text(encoding="utf-8")
        self.assertIn('id="carefulModeToggle"', html)
        self.assertIn('id="confirmChoiceCard"', html)
        self.assertIn('id="choiceOptABtn"', html)
        self.assertIn('id="choiceOptBBtn"', html)
        self.assertIn("/api/resolve-choice", js)
        self.assertIn("vyaparCarefulMode", js)

    def test_hands_free_call_mode_markup_and_node_state_machine(self):
        import shutil
        import subprocess

        html = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
        js = (STATIC_DIR / "app.js").read_text(encoding="utf-8")
        self.assertIn('id="startCallBtn"', html)
        self.assertIn('id="callStatusRing"', html)
        self.assertIn('id="callCaptionText"', html)
        self.assertIn('id="endCallBtn"', html)
        self.assertIn('id="callHintBanner"', html)
        self.assertIn("call_flow.js", html)
        self.assertIn("CallFlowMachine", js)

        node_bin = shutil.which("node") or ("/opt/homebrew/bin/node" if Path("/opt/homebrew/bin/node").is_file() else None)
        if not node_bin:
            self.skipTest("node not installed in this environment")
        proc = subprocess.run(
            [node_bin, str(ROOT / "tests" / "test_call_flow.js")],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, f"node failed:\n{proc.stdout}\n{proc.stderr}")


if __name__ == "__main__":
    unittest.main()
