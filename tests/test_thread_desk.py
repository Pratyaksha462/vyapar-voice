"""W1: the artisan desk when a share link is opened on its own (presentation only).

Two layers:
* STATIC (always runs): every id is still there, no handler was duplicated, all new CSS is scoped to `body.thread-standalone`
  (so the two-sided demo, which never gets that class, is untouched), the labels exist in hi / mr / hr / gu, the cache was bumped.
* DOM (headless Chrome at 390 x 844, skipped when Chrome / websockets / uvicorn are missing): the request card and the mic are
  visible without scrolling, the settings are collapsed, after a quote exists the Confirm button is visible without scrolling in a
  fixed bar, the English reply is collapsed, and in the demo (embedded=1, or inside an iframe) NOTHING of this applies.
"""

import asyncio
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "static"
HTML = (STATIC / "index.html").read_text(encoding="utf-8")
JS = (STATIC / "app.js").read_text(encoding="utf-8")
CSS = (STATIC / "styles.css").read_text(encoding="utf-8")
W1_MARK = "W1: the artisan desk when a share link is opened on its own"

IDS_THAT_MUST_SURVIVE = (
    "confirmBtn", "voiceEditBtn", "micBtn", "micLabel", "statusText", "replyLangRow", "replyLangSelect", "replyLangNote", "typeModePanel",
    "typeInput", "typeSubmitBtn", "speakModePanel", "speechToast", "buyerMsgInput", "listenBuyerBtn", "buyerTranslationBox",
    "buyerTranslatedText", "buyerSummaryPoints", "buyerWarnings", "buyerLangChip", "threadBanner", "threadBannerTitle", "threadBannerBrief",
    "threadBannerQuestions", "threadBannerStatus", "draftCard", "transcriptCard", "heardText", "verifyGate", "verificationBox", "verifyBadge",
    "verifyDetails", "verifyTableBody", "englishDraft", "replyDraftWrap", "replyDraft", "hindiReadback", "replayAudioBtn", "playEnglishBtn",
    "orderTotalPill", "deliveryCheck", "warningBanner", "priceCheckCard", "confirmChoiceCard", "choiceOptABtn", "choiceOptBBtn", "sendActions",
    "copyBtn", "whatsappBtn", "tipCard", "assistCard", "tab-negotiate",
)


class TestTheStructureIsUntouched(unittest.TestCase):
    def test_every_id_is_still_in_the_page_once(self):
        for ident in IDS_THAT_MUST_SURVIVE:
            self.assertEqual(len(re.findall(rf'\bid="{re.escape(ident)}"', HTML)), 1, ident)

    def test_no_handler_was_duplicated(self):
        for needle in ('els.confirmBtn.addEventListener("click"', 'els.voiceEditBtn.addEventListener("click"', 'els.micBtn.addEventListener("click"',
                       'els.listenBuyerBtn.addEventListener("click"', 'els.replayAudioBtn.addEventListener("click"'):
            self.assertEqual(JS.count(needle), 1, needle)
        w1 = JS[JS.index("// --- W1:"):JS.index("// A SHARE LINK")]
        self.assertNotIn("addEventListener", w1, "W1 moves and styles elements; it adds no handlers")
        self.assertNotIn("fetch(", w1, "W1 sends nothing")

    def test_the_index_html_was_not_changed_for_w1(self):
        self.assertNotIn("thread-standalone", HTML)
        self.assertNotIn("threadSettings", HTML)


class TestTheDemoIsNotTouched(unittest.TestCase):
    def test_the_standalone_class_needs_no_embedded_param_and_the_top_window(self):
        self.assertIn('if (threadParams.get("embedded") === "1") return true;', JS)
        self.assertIn("window.self !== window.top", JS)
        self.assertIn("const THREAD_STANDALONE = THREAD_ID !== null && !IN_DEMO;", JS)
        self.assertEqual(JS.count('classList.add("thread-standalone")'), 1)

    def test_every_new_rule_is_scoped_to_the_standalone_class(self):
        block = CSS[CSS.rindex("/*", 0, CSS.index(W1_MARK)):]
        block = re.sub(r"/\*.*?\*/", "", block, flags=re.S)
        for selectors, _ in re.findall(r"([^{}]+)\{([^{}]*)\}", block):
            for selector in (x.strip() for x in selectors.split(",") if x.strip()):
                self.assertTrue(selector.startswith("body.thread-standalone") or selector.startswith(".w1-"),
                                f"unscoped selector in the W1 block: {selector}")

    def test_the_w1_utility_classes_exist_only_in_nodes_the_standalone_desk_creates(self):
        self.assertNotIn("w1-", HTML)
        self.assertIn('className = "w1-tile', JS)

    def test_the_rest_of_the_stylesheet_has_no_w1_rule(self):
        before = CSS[:CSS.index(W1_MARK)]
        self.assertNotIn("thread-standalone", before)
        self.assertNotIn(".w1-", before)


class TestWhatTheCssPromises(unittest.TestCase):
    def setUp(self):
        self.w1 = CSS[CSS.index(W1_MARK):]

    def test_the_confirm_bar_is_fixed_respects_the_safe_area_and_uses_the_existing_buttons(self):
        m = re.search(r"body\.thread-standalone #verifyGate:not\(\.hidden\)\s*\{([^}]*)\}", self.w1)
        self.assertIsNotNone(m)
        self.assertIn("position: fixed", m.group(1))
        self.assertIn("bottom: 0", m.group(1))
        self.assertIn("env(safe-area-inset-bottom", m.group(1))
        self.assertIn("env(safe-area-inset-bottom", self.w1[self.w1.index(":has(#draftCard"):][:200], "room is kept under the content for the bar")
        self.assertIn("body.thread-standalone #confirmBtn", self.w1)
        self.assertIn("body.thread-standalone #voiceEditBtn", self.w1)

    def test_highlights_do_not_wrap_and_nested_card_padding_is_flattened(self):
        self.assertRegex(self.w1, r"body\.thread-standalone \.highlight\s*\{\s*white-space:\s*nowrap")
        self.assertRegex(self.w1, r"body\.thread-standalone \.card \.card[^{]*\{\s*margin:\s*0")
        self.assertRegex(self.w1, r"body\.thread-standalone \.voice-hub\s*\{[^}]*padding:\s*0")

    def test_the_order_is_request_mic_quote(self):
        order = {name: int(n) for name, n in re.findall(r"body\.thread-standalone (\.buyer-card|\.voice-hub|#draftCard) \{[^}]*?order:\s*(\d+)", self.w1)}
        self.assertLess(order[".buyer-card"], order[".voice-hub"])
        self.assertLess(order[".voice-hub"], order["#draftCard"])

    def test_the_quiet_notice_and_the_collapsed_sections_are_styled(self):
        self.assertRegex(self.w1, r"#speechToast\s*\{[^}]*font-size:\s*0\.74rem")
        self.assertIn(".thread-settings", self.w1)
        self.assertIn(".w1-english", self.w1)


class TestTheWords(unittest.TestCase):
    def table(self):
        block = JS[JS.index("const W1_UI = {"):JS.index("function w1Ui()")]
        langs = {}
        for lang, body in re.findall(r"\n  (\w\w): \{(.*?)\},(?=\n  \w\w: \{|\n\};)", block, re.S):
            langs[lang] = dict(re.findall(r'(\w+): "([^"]*)"', body))
        return langs

    def test_hi_mr_hr_gu_have_every_string(self):
        t = self.table()
        self.assertEqual(set(t), {"en", "hi", "mr", "hr", "gu"})
        for lang in ("hi", "mr", "hr", "gu"):
            self.assertEqual(set(t[lang]), set(t["en"]), lang)
            for key, text in t[lang].items():
                self.assertTrue(re.search(r"[\u0900-\u0DFF]", text), (lang, key))

    def test_the_exact_hindi_words_that_were_asked_for(self):
        t = self.table()["hi"]
        self.assertEqual(t["request"], "खरीदार का अनुरोध")
        self.assertEqual(t["confirm"], "✅ हाँ, ठीक है — भेजें (Confirm & Send)")
        self.assertIn("🔊", t["listen"])
        self.assertIn("function w1Heading", JS)
        self.assertEqual(self.table()["en"]["request"], "Request from the buyer")

    def test_the_cache_was_bumped(self):
        n = int(re.search(r"vyapar-voice-shell-v(\d+)", (STATIC / "sw.js").read_text(encoding="utf-8")).group(1))
        self.assertGreaterEqual(n, 53)
        for page in STATIC.glob("*.html"):
            self.assertNotIn("?v=52", page.read_text(encoding="utf-8"), page.name)


# ---------------------------------------------------------------------------------------------------------------------
# The DOM, in a real browser
# ---------------------------------------------------------------------------------------------------------------------
def _find_chrome():
    for candidate in (os.environ.get("CHROME_BIN"), "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                      shutil.which("google-chrome"), shutil.which("chromium"), shutil.which("chromium-browser")):
        if candidate and Path(candidate).exists():
            return candidate
    return None


def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


try:
    import websockets  # noqa: F401
    import uvicorn  # noqa: F401
    HAVE_TOOLS = True
except ImportError:
    HAVE_TOOLS = False

THREAD = {
    "brief_id": 1, "status": "open", "mode": "local", "artisan": {"name": "Anju"}, "label": "Madhubani paintings",
    "brief": {"text": "20 Madhubani paintings A3 size, budget 1500 rupees each, 23 dec tak",
              "budget_summary": {"symbol": "₹", "per_piece": 1500, "total": None, "quantity": 20},
              "buyer_message_en": "Hi, we need 20 Madhubani paintings, A3 size, budget 1500 rupees each, by 23 December."},
    "messages": [], "quote": None, "expires_at": "2030-01-01T00:00:00Z",
}
STUB = """
(() => {
  try { sessionStorage.setItem('vyaparShare:7', 'tok'); } catch (e) {}
  const real = window.fetch.bind(window);
  const thread = %s;
  window.fetch = (url, opts) => {
    if (String(url).startsWith('/api/shared/threads/7') && (!opts || !opts.method || opts.method === 'GET')) {
      return Promise.resolve(new Response(JSON.stringify(thread), { status: 200, headers: { 'Content-Type': 'application/json' } }));
    }
    return real(url, opts);
  };
})();
""" % json.dumps(THREAD)


@unittest.skipUnless(_find_chrome() and HAVE_TOOLS, "needs Chrome, websockets and uvicorn")
class TestInABrowser(unittest.TestCase):
    W, H = 390, 844

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.port, cls.cdp = _free_port(), _free_port()
        env = {**os.environ, "DB_PATH": str(Path(cls.tmp.name) / "w1.db"), "DEMO_MODE": "true", "VYAPAR_TODAY": "2026-12-13"}
        for k in ("LLM_API_KEY", "OPENAI_API_KEY", "LLM_ASSIST", "LLM_REWORD"):
            env.pop(k, None)
        cls.server = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(cls.port)], cwd=str(ROOT), env=env,
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        cls.chrome = subprocess.Popen([_find_chrome(), "--headless=new", f"--remote-debugging-port={cls.cdp}", "--no-first-run",
                                       "--no-default-browser-check", f"--user-data-dir={cls.tmp.name}/chrome", "about:blank"],
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for url in (f"http://127.0.0.1:{cls.port}/api/health", f"http://127.0.0.1:{cls.cdp}/json"):
            for _ in range(80):
                try:
                    urllib.request.urlopen(url, timeout=1)
                    break
                except Exception:
                    time.sleep(0.25)

    @classmethod
    def tearDownClass(cls):
        for proc in (cls.chrome, cls.server):
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except Exception:
                proc.kill()
        cls.tmp.cleanup()

    def session(self, steps):
        """Run `steps(js, navigate, pause)` against one fresh page. `js(expr)` evaluates in the page and returns the value."""
        import websockets

        async def main():
            tabs = json.load(urllib.request.urlopen(f"http://127.0.0.1:{self.cdp}/json"))
            page = next(t for t in tabs if t["type"] == "page")
            async with websockets.connect(page["webSocketDebuggerUrl"], max_size=50_000_000) as ws:
                counter, pending = [0], {}

                async def reader():
                    async for raw in ws:
                        m = json.loads(raw)
                        if "id" in m and m["id"] in pending:
                            pending[m["id"]].set_result(m)

                task = asyncio.get_event_loop().create_task(reader())

                async def send(method, **params):
                    counter[0] += 1
                    fut = asyncio.get_event_loop().create_future()
                    pending[counter[0]] = fut
                    await ws.send(json.dumps({"id": counter[0], "method": method, "params": params}))
                    return (await fut).get("result", {})

                async def js(expr):
                    r = await send("Runtime.evaluate", expression=expr, returnByValue=True, awaitPromise=True)
                    if "exceptionDetails" in r:
                        raise AssertionError(r["exceptionDetails"].get("exception", {}).get("description", "page error")[:300])
                    return r["result"].get("value")

                async def navigate(path):
                    await send("Page.navigate", url=f"http://127.0.0.1:{self.port}{path}")
                    await asyncio.sleep(2.2)

                await send("Page.enable")
                await send("Runtime.enable")
                await send("Emulation.setDeviceMetricsOverride", width=self.W, height=self.H, deviceScaleFactor=2, mobile=True)
                await send("Page.addScriptToEvaluateOnNewDocument", source=STUB)
                try:
                    return await steps(js, navigate)
                finally:
                    task.cancel()

        return asyncio.run(main())

    RECT = "(id) => { const r = document.getElementById(id).getBoundingClientRect(); return {top: r.top, bottom: r.bottom, height: r.height}; }"

    def test_the_request_card_and_the_mic_are_visible_without_scrolling_then_the_confirm_bar_after_a_quote(self):
        async def steps(js, navigate):
            await navigate("/?thread=7&shared=1")
            out = {}
            out["classes"] = await js("document.body.className")
            out["scroll_y"] = await js("window.scrollY")
            out["request"] = await js(f"({self.RECT})('buyerTranslationBox')")
            out["card"] = await js("(() => { const r = document.querySelector('.buyer-card').getBoundingClientRect(); return {top: r.top, bottom: r.bottom}; })()")
            out["mic"] = await js(f"({self.RECT})('micBtn')")
            out["heading"] = await js("document.querySelector('.buyer-card .buyer-summary .card-label').textContent")
            out["tiles"] = await js("[...document.querySelectorAll('#requestTiles .w1-tile')].map(t => t.querySelector('b').textContent + '|' + t.querySelector('span').textContent)")
            out["summary"] = await js("document.getElementById('buyerTranslatedText').textContent")
            out["listen"] = await js("document.getElementById('listenBuyerBtn').textContent")
            out["tile_widths"] = await js("[...document.querySelectorAll('#requestTiles .w1-tile b')].map(b => b.scrollWidth <= b.clientWidth + 1)")
            out["listen_h"] = await js(f"({self.RECT})('listenBuyerBtn')")
            out["settings_open"] = await js("document.getElementById('threadSettings').open")
            out["settings_has"] = await js("['replyLangRow','typeInput','typeSubmitBtn','threadSettingsNote'].every(id => document.getElementById('threadSettings').contains(document.getElementById(id)))")
            out["settings_h"] = await js(f"({self.RECT})('threadSettings')")
            out["typeinput_visible"] = await js("document.getElementById('typeInput').checkVisibility()")
            out["settings_summary"] = await js("document.getElementById('threadSettingsSummary').textContent")
            out["gate_hidden_before"] = await js("!document.getElementById('verifyGate').checkVisibility()")
            out["padding_before"] = await js("parseFloat(getComputedStyle(document.body).paddingBottom)")
            # a quote
            await js("(() => { const t = document.getElementById('typeInput'); t.value = '12 pieces 1800 rupees each 3 weeks'; document.getElementById('typeSubmitBtn').click(); })()")
            await asyncio.sleep(3.0)
            out["draft_visible"] = await js("!document.getElementById('draftCard').classList.contains('hidden')")
            out["bar"] = await js("(() => { const g = document.getElementById('verifyGate'); const cs = getComputedStyle(g); const r = g.getBoundingClientRect(); return {position: cs.position, bottom: r.bottom, top: r.top}; })()")
            out["confirm"] = await js("(() => { const r = document.getElementById('confirmBtn').getBoundingClientRect(); return {top: r.top, bottom: r.bottom, text: document.getElementById('confirmBtn').textContent, disabled: document.getElementById('confirmBtn').disabled}; })()")
            out["edit"] = await js("(() => { const r = document.getElementById('voiceEditBtn').getBoundingClientRect(); return {top: r.top, bottom: r.bottom, text: document.getElementById('voiceEditBtn').textContent}; })()")
            out["qtiles"] = await js("[...document.querySelectorAll('#quoteTiles .w1-tile')].map(t => t.querySelector('b').textContent + '|' + t.querySelector('span').textContent)")
            out["qtitle"] = await js("document.getElementById('quoteCheckTitle').textContent")
            out["pill"] = await js("document.getElementById('quoteVerifiedPill').textContent")
            out["english_open"] = await js("document.getElementById('englishReplyDetails').open")
            out["english_has"] = await js("['englishDraft','verifyDetails','replyDraftWrap','playEnglishBtn'].every(id => document.getElementById('englishReplyDetails').contains(document.getElementById(id)))")
            out["english_h"] = await js(f"({self.RECT})('englishReplyDetails')")
            out["english_draft_visible"] = await js("document.getElementById('englishDraft').checkVisibility()")
            out["total_pill_shown"] = await js("getComputedStyle(document.getElementById('orderTotalPill')).display")
            out["highlight_ws"] = await js("(() => { const h = document.querySelector('#englishDraft .highlight'); return h ? getComputedStyle(h).whiteSpace : 'none'; })()")
            out["nested_card_padding"] = await js("getComputedStyle(document.querySelector('.voice-hub')).paddingTop")
            return out

        o = self.session(steps)
        H = self.H
        self.assertIn("thread-standalone", o["classes"])
        self.assertEqual(o["scroll_y"], 0)
        # 1. the request card
        self.assertEqual(o["heading"], "खरीदार का अनुरोध / Request from the buyer")
        self.assertEqual(len(o["tiles"]), 3)
        self.assertTrue(o["tiles"][0].startswith("20|"), ("the quantity falls back to the brief's own", o["tiles"]))
        self.assertIn("1500", o["tiles"][1])
        for tile in o["tiles"]:
            self.assertNotIn("Decembe\n", tile)
        self.assertTrue(o["summary"].strip(), "the translated summary is shown")
        self.assertIn("सुनें", o["listen"])
        self.assertGreaterEqual(o["listen_h"]["height"], 48)
        self.assertTrue(all(o["tile_widths"]), "no big number is cut off or broken inside a word")
        self.assertGreaterEqual(o["card"]["top"], 0)
        self.assertLessEqual(o["card"]["bottom"], H, "the request card is fully on the first screen")
        # 2. the mic, on the first screen too, with the settings collapsed below it
        self.assertLessEqual(o["mic"]["bottom"], H, "the mic is visible without scrolling")
        self.assertGreaterEqual(o["mic"]["height"], 90)
        self.assertLess(o["card"]["bottom"], o["mic"]["top"] + 1, "request first, then the mic")
        self.assertFalse(o["settings_open"])
        self.assertTrue(o["settings_has"])
        self.assertLess(o["settings_h"]["height"], 60, "the settings are one collapsed line")
        self.assertFalse(o["typeinput_visible"], "the typed input is collapsed")
        self.assertIn("सेटिंग्स", o["settings_summary"])
        self.assertTrue(o["gate_hidden_before"], "no Confirm bar before there is a quote")
        self.assertLess(o["padding_before"], 40, "and no room is reserved for it")
        self.assertEqual(o["nested_card_padding"], "0px")
        # 3, 4, 5. the quote
        self.assertTrue(o["draft_visible"])
        self.assertEqual(o["bar"]["position"], "fixed")
        self.assertAlmostEqual(o["bar"]["bottom"], H, delta=1)
        self.assertGreaterEqual(o["confirm"]["top"], 0)
        self.assertLessEqual(o["confirm"]["bottom"], H, "Confirm is visible without scrolling")
        self.assertLessEqual(o["edit"]["bottom"], H)
        self.assertEqual(o["confirm"]["text"], "✅ हाँ, ठीक है — भेजें (Confirm & Send)")
        self.assertEqual(o["edit"]["text"].strip(), "✏️ Edit by Voice")
        self.assertLess(o["confirm"]["top"], o["edit"]["top"], "Confirm is the primary, Edit by Voice below it")
        self.assertEqual(len(o["qtiles"]), 4)
        values = " ".join(t.split("|")[0] for t in o["qtiles"])
        for needle in ("12", "1800", "3 weeks", "21,600"):
            self.assertIn(needle, values)
        self.assertEqual(o["qtitle"], "अपना कोटेशन जाँचें / Check your quote")
        self.assertIn("✓", o["pill"])
        self.assertFalse(o["english_open"])
        self.assertTrue(o["english_has"])
        self.assertLess(o["english_h"]["height"], 60, "the English reply is one collapsed line")
        self.assertFalse(o["english_draft_visible"])
        self.assertEqual(o["total_pill_shown"], "none")
        self.assertIn(o["highlight_ws"], ("nowrap", "none"))

    def test_the_two_sided_demo_is_not_touched(self):
        async def steps(js, navigate):
            await navigate("/?thread=7&shared=1&embedded=1")
            return {
                "classes": await js("document.body.className"),
                "new_nodes": await js("['threadSettings','requestTiles','quoteTiles','quoteCheckTitle','englishReplyDetails'].filter(id => document.getElementById(id))"),
                "buyer_card_display": await js("getComputedStyle(document.querySelector('.buyer-card')).display"),
                "confirm_text": await js("document.getElementById('confirmBtn').textContent"),
                "reply_row_parent": await js("document.getElementById('replyLangRow').parentElement.className"),
                "type_panel_parent": await js("document.getElementById('typeModePanel').parentElement.className"),
                "gate_position": await js("getComputedStyle(document.getElementById('verifyGate')).position"),
                "demo_tools": await js("!!document.getElementById('demoTools')"),
            }

        o = self.session(steps)
        self.assertNotIn("thread-standalone", o["classes"])
        self.assertIn("thread-mode", o["classes"])
        self.assertEqual(o["new_nodes"], [])
        self.assertEqual(o["buyer_card_display"], "none", "the demo still hides the buyer card")
        self.assertEqual(o["confirm_text"], "✅ Haan, Theek Hai (Confirm & Send)")
        self.assertEqual(o["reply_row_parent"], "voice-hub", "nothing was moved")
        self.assertEqual(o["type_panel_parent"], "thread-inputs")
        self.assertNotEqual(o["gate_position"], "fixed")

    def test_inside_an_iframe_it_is_the_demo_layout_even_without_the_param(self):
        async def steps(js, navigate):
            await navigate("/landing")
            await js("""new Promise(res => { const f = document.createElement('iframe'); f.id = 'probe'; f.style.cssText = 'width:390px;height:700px';
                        f.src = '/?thread=7&shared=1'; f.onload = () => setTimeout(res, 2200); document.body.appendChild(f); })""")
            return {
                "classes": await js("document.getElementById('probe').contentDocument.body.className"),
                "settings": await js("!!document.getElementById('probe').contentDocument.getElementById('threadSettings')"),
            }

        o = self.session(steps)
        self.assertNotIn("thread-standalone", o["classes"])
        self.assertFalse(o["settings"])


if __name__ == "__main__":
    unittest.main()
