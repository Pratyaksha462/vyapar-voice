"""X1: three things the artisan sees, and the first impression of the desk.

1. In the two-sided demo the artisan inbox reads the buyer's request aloud; the reply desk (the mic) is a frame inside it. Tapping the mic
   must silence that voice so the artisan is heard. (The desk asks its parent to be quiet; the parent only listens to its own frame.)
2. A desk opened from My Work with ?deal=ID leads with the negotiation: no first-run registration card stacked on top, no paste box and
   eight sample inquiries before the conversation, the saved conversation first.
3. There is no call flow, so its furniture (noise meter, Start Call, call panel) is not drawn, and the demo tools are not on the product
   screen (?tools=1 brings them back). The elements stay in the page: the code and its tests are unchanged.
"""

import asyncio
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from browser_harness import BrowserHarness  # noqa: E402
from app.refdata import load_sample_artisans  # noqa: E402

JS = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
INBOX = (ROOT / "static" / "inbox.js").read_text(encoding="utf-8")
HTML = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
CSS = (ROOT / "static" / "styles.css").read_text(encoding="utf-8")
X1 = CSS[CSS.rindex("/*", 0, CSS.index("X1: there is no call flow")):]
BUYER_MESSAGE = "Hi, we need 50 Banarasi sarees at 800 rupees each, delivery in 2 weeks. Can you do 700?"
BRIEF = "20 Madhubani paintings A3 size, budget 1500 rupees each, 15 jan tak"
DEVICE = "x1-test-device"


class TestTheMicSilencesTheRoom(unittest.TestCase):
    def test_the_desk_asks_its_parent_to_be_quiet_and_only_its_own_origin_is_addressed(self):
        m = re.search(r"function stopParentSpeech\(\) \{(.*?)\n\}", JS, re.S)
        self.assertIsNotNone(m)
        body = m.group(1)
        self.assertIn('{ type: "stop_speech" }', body)
        self.assertIn("window.location.origin", body)
        self.assertNotIn('"*"', body, "never a wildcard target")
        self.assertIn("window.parent !== window", body)

    def test_it_runs_when_the_mic_is_tapped_and_whenever_listening_starts(self):
        mic = JS[JS.index('els.micBtn.addEventListener("click"'):][:200]
        self.assertIn("stopParentSpeech();", mic)
        start = JS[JS.index("function startBrowserListening"):][:120]
        self.assertIn("stopParentSpeech();", start, "Edit by Voice and Speak Choice go through here too")
        self.assertEqual(JS.count("stopParentSpeech()"), 3, "the definition and the two calls")

    def test_the_inbox_goes_quiet_only_for_its_own_reply_frame(self):
        guard = INBOX.index("event.origin !== window.location.origin")
        source = INBOX.index("event.source !== state.frame.contentWindow")
        stop = INBOX.index('d.type === "stop_speech"')
        self.assertLess(guard, stop)
        self.assertLess(source, stop, "the origin and the frame are checked before the message is acted on")
        self.assertIn("stopSpeaking();", INBOX[stop:stop + 160])

    @unittest.skipUnless(True, "")
    def test_nothing_else_about_how_a_quote_is_reported_changed(self):
        self.assertIn('d.type !== "thread_quote"', INBOX)
        self.assertIn("refreshThread().then(onReplySent)", INBOX)


class TestTheCallFlowIsNotDrawn(unittest.TestCase):
    def test_the_x1_block_hides_the_call_furniture_and_the_demo_tools(self):
        for selector in (".noise-wrap", ".call-bar", "#callPanel", "#callHintBanner"):
            self.assertIn(selector, X1.split("{")[1] + X1.split("{")[0], selector)
        self.assertRegex(X1, r"\.noise-wrap, \.call-bar, #callPanel, #callHintBanner \{ display: none !important; \}")
        self.assertRegex(X1, r"\.demo-tools \{ display: none !important; \}")
        self.assertRegex(X1, r"body\.show-demo-tools \.demo-tools \{ display: block !important; \}")

    def test_the_elements_are_still_in_the_page_because_the_code_and_its_tests_use_them(self):
        for ident in ("startCallBtn", "callPanel", "callHintBanner", "noiseBar", "noiseStatus", "demoTools", "noiseTestBtn", "endCallBtn"):
            self.assertEqual(len(re.findall(rf'\bid="{ident}"', HTML)), 1, ident)

    def test_the_tools_flag_comes_from_the_address(self):
        self.assertIn('threadParams.get("tools") === "1"', JS)
        self.assertIn('classList.add("show-demo-tools")', JS)


class TestADeskOpenedFromMyWork(unittest.TestCase):
    def test_the_first_run_card_does_not_stack_on_an_open_negotiation(self):
        block = JS[JS.index("function maybeShowSetup"):][:900]
        self.assertIn('document.body.classList.contains("deal-mode") || Boolean(state.currentDealId)', block)
        self.assertIn("!negotiationOpen", block)

    def test_deal_mode_is_set_from_the_deal_parameter_and_folds_the_paste_card(self):
        self.assertIn('/^\\d+$/.test(threadParams.get("deal") || "")', JS)
        self.assertIn('document.body.classList.add("deal-mode")', JS)
        self.assertIn("pasteCard.open = false", JS)

    def test_deal_mode_css_orders_the_conversation_first_and_drops_the_sample_chips(self):
        order = {name: int(n) for name, n in re.findall(r"body\.deal-mode (#threadCard|\.voice-hub|#draftCard|\.buyer-card) \{ order: (\d+); \}", X1)}
        self.assertLess(order["#threadCard"], order[".voice-hub"])
        self.assertLess(order[".voice-hub"], order["#draftCard"])
        self.assertLess(order["#draftCard"], order[".buyer-card"])
        self.assertIn("body.deal-mode .buyer-samples { display: none; }", X1)


class TestInARealBrowser(BrowserHarness, unittest.TestCase):
    SPY = """
    (() => {
      window.__cancelCalls = 0;
      try {
        const synth = window.speechSynthesis;
        const real = synth.cancel.bind(synth);
        synth.cancel = () => { window.__cancelCalls += 1; return real(); };
      } catch (e) {}
    })();
    """
    INIT_SCRIPTS = (SPY,)

    def set_device(self, js, navigate, device=DEVICE):
        async def go():
            await navigate("/api/health", wait=0.4)
            await js(f"localStorage.clear(); sessionStorage.clear(); localStorage.setItem('vyaparDeviceId', '{device}')")
        return go()

    def test_there_is_no_call_flow_furniture_on_the_desk_and_the_demo_tools_are_off_by_default(self):
        async def steps(js, navigate):
            out = {}
            await self.set_device(js, navigate, device="x1-fresh-device")
            await navigate("/app")
            vis = "(sel) => { const n = document.querySelector(sel); return n ? n.checkVisibility() : 'absent'; }"
            for name, sel in (("noise", ".noise-wrap"), ("call_btn", "#startCallBtn"), ("call_panel", "#callPanel"), ("call_hint", "#callHintBanner"),
                              ("demo_tools", ".demo-tools"), ("mic", "#micBtn")):
                out[name] = await js(f"({vis})('{sel}')")
            out["first_run_card"] = await js("document.getElementById('setupCard').checkVisibility()")
            await navigate("/app?tools=1")
            out["tools_with_flag"] = await js(f"({vis})('.demo-tools')")
            out["noise_with_flag"] = await js(f"({vis})('.noise-wrap')")
            return out

        o = self.session(steps)
        for name in ("noise", "call_btn", "call_panel", "call_hint", "demo_tools"):
            self.assertFalse(o[name], name)
        self.assertTrue(o["mic"], "the mic is still there")
        self.assertTrue(o["first_run_card"], "a brand-new desk with nothing open still asks for the name and place once")
        self.assertTrue(o["tools_with_flag"], "?tools=1 brings the demo tools back")
        self.assertFalse(o["noise_with_flag"], "and nothing else")

    def test_a_desk_opened_from_my_work_leads_with_the_negotiation(self):
        deal_id = self.api("POST", "/api/translate-buyer", {"message": BUYER_MESSAGE, "lang": "hi", "record": True}, device=DEVICE)["deal_id"]

        async def steps(js, navigate):
            out = {}
            await self.set_device(js, navigate)
            await navigate("/artisan")
            out["reply_link"] = await js("(() => { const a = document.querySelector('#pane-today a[href*=\"deal=\"]'); return a ? a.getAttribute('href') : null; })()")
            await navigate(f"/app?deal={deal_id}", wait=3.0)
            vis = "(sel) => { const n = document.querySelector(sel); return n ? n.checkVisibility() : 'absent'; }"
            out["classes"] = await js("document.body.className")
            out["setup_card"] = await js(f"({vis})('#setupCard')")
            out["paste_card_open"] = await js("document.querySelector('.buyer-card').open")
            out["samples"] = await js(f"({vis})('.buyer-samples')")
            out["conversation"] = await js(f"({vis})('#threadCard')")
            out["conversation_text"] = await js("document.getElementById('threadList').innerText.slice(0, 400)")
            out["order"] = await js("(() => { const top = s => document.querySelector(s).getBoundingClientRect().top; return {thread: top('#threadCard'), hub: top('.voice-hub'), paste: top('.buyer-card')}; })()")
            out["noise"] = await js(f"({vis})('.noise-wrap')")
            out["call"] = await js(f"({vis})('#startCallBtn')")
            out["demo"] = await js(f"({vis})('.demo-tools')")
            # the same negotiation is still saved on this device: plain /app does not stack the card on it either
            await navigate("/app", wait=2.5)
            out["plain_with_saved_negotiation_setup_card"] = await js(f"({vis})('#setupCard')")
            # and the registration is one tap away: My Work's "add your name and place" opens the My Shop tab
            await navigate("/app?tab=shop", wait=1.5)
            out["shop_visible"] = await js("document.getElementById('tab-shop').checkVisibility()")
            out["shop_has_a_field"] = await js("document.querySelectorAll('#tab-shop input').length > 0")
            return out

        o = self.session(steps)
        self.assertIsNotNone(o["reply_link"])
        self.assertIn("deal-mode", o["classes"])
        self.assertFalse(o["setup_card"], "no registration card stacked on top of the negotiation")
        self.assertFalse(o["paste_card_open"], "the paste box is folded")
        self.assertFalse(o["samples"], "no sample inquiries in front of a real buyer")
        self.assertTrue(o["conversation"])
        self.assertIn("बनारसी", o["conversation_text"])
        self.assertIn("Banarasi", o["conversation_text"])
        self.assertLess(o["order"]["thread"], o["order"]["hub"], "the conversation comes before the mic")
        self.assertLess(o["order"]["hub"], o["order"]["paste"])
        self.assertFalse(o["noise"] or o["call"] or o["demo"] is True)
        self.assertFalse(o["plain_with_saved_negotiation_setup_card"])
        self.assertTrue(o["shop_visible"])
        self.assertTrue(o["shop_has_a_field"])

    def test_tapping_the_mic_in_the_reply_desk_silences_the_inbox_that_is_reading_the_request(self):
        artisan = load_sample_artisans()["artisans"][0]["id"]
        brief_id = self.api("POST", "/api/brief", {"text": BRIEF}, device=DEVICE)["brief_id"]
        self.api("POST", f"/api/briefs/{brief_id}/send", {"artisan_ids": [artisan], "live_artisan_id": artisan}, device=DEVICE)
        thread_id = self.api("GET", f"/api/briefs/{brief_id}/threads", device=DEVICE)["threads"][0]["id"]

        async def steps(js, navigate):
            await self.set_device(js, navigate)
            await navigate(f"/static/inbox.html?thread={thread_id}&brief={brief_id}", wait=3.0)
            await js("(() => { const item = [...document.querySelectorAll('button')].filter(b => b.checkVisibility()).pop(); item.click(); })()")
            await asyncio.sleep(3.5)                       # the request opens, its reply desk loads inside it
            out = {"frame": await js("(() => { const f = document.querySelector('iframe'); return f ? f.getAttribute('src') : null; })()")}
            out["frame_ready"] = await js("(() => { const f = document.querySelector('iframe'); return !!(f && f.contentDocument && f.contentDocument.getElementById('micBtn')); })()")
            before = await js("window.__cancelCalls")
            await js("document.querySelector('iframe').contentDocument.getElementById('micBtn').click()")
            await asyncio.sleep(0.6)
            out["silenced_by_the_mic"] = (await js("window.__cancelCalls")) - before
            # a message from anywhere else is ignored: the page itself posting to itself is not our reply frame
            before = await js("window.__cancelCalls")
            await js("window.postMessage({ type: 'stop_speech' }, window.location.origin)")
            await asyncio.sleep(0.4)
            out["silenced_by_a_stranger"] = (await js("window.__cancelCalls")) - before
            return out

        o = self.session(steps)
        self.assertIn("thread=", o["frame"] or "", "the reply desk is a frame inside the inbox")
        self.assertTrue(o["frame_ready"])
        self.assertGreaterEqual(o["silenced_by_the_mic"], 1, "the inbox stopped speaking when the mic was tapped in its reply desk")
        self.assertEqual(o["silenced_by_a_stranger"], 0, "only the inbox's own reply frame can do that")


if __name__ == "__main__":
    unittest.main()
