"""X2: "on the phone it is not using the mic".

Found: every mic tap asked the browser for the microphone TWICE, a `getUserMedia` stream for an ambient-noise meter (now hidden, a pure
decoration) and then `SpeechRecognition.start()`. Desktop Chrome tolerates that; phones do not share one microphone between the two
(Android: recognition hears nothing or fails; iOS: one capture at a time). Now a tap makes exactly one request: speech recognition.

And when the browser really cannot listen (no speech API, an insecure page, a browser that blocks it) the page says what to do instead
and puts the typing box in reach, instead of pointing at tools that are no longer on the screen.
"""

import asyncio
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from browser_harness import BrowserHarness  # noqa: E402

JS = (ROOT / "static" / "app.js").read_text(encoding="utf-8")

# Records every microphone request, and lets a test switch features off BEFORE the page's own scripts run (flags live in sessionStorage).
SPY = """
(() => {
  window.__mic = [];
  const md = navigator.mediaDevices;
  if (md && md.getUserMedia) {
    const gum = md.getUserMedia.bind(md);
    md.getUserMedia = (c) => { window.__mic.push('getUserMedia'); return gum(c); };
  }
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (SR) {
    const start = SR.prototype.start;
    SR.prototype.start = function () { window.__mic.push('recognition.start'); return start.apply(this, arguments); };
  }
  let flags = '';
  try { flags = sessionStorage.getItem('__mic_test') || ''; } catch (e) {}
  if (flags.includes('no-speech-api')) {
    try { delete window.SpeechRecognition; delete window.webkitSpeechRecognition; } catch (e) {}
    window.SpeechRecognition = undefined; window.webkitSpeechRecognition = undefined;
  }
  if (flags.includes('insecure')) {
    Object.defineProperty(window, 'isSecureContext', { get: () => false });
  }
})();
"""
SHARE_STUB = """
(() => {
  try { sessionStorage.setItem('vyaparShare:7', 'tok'); } catch (e) {}
  const real = window.fetch.bind(window);
  const thread = {brief_id: 1, status: 'open', mode: 'local', artisan: {name: 'Anju'}, label: 'Madhubani', messages: [], quote: null,
                  expires_at: '2030-01-01T00:00:00Z',
                  brief: {text: '20 Madhubani paintings, budget 1500 rupees each', budget_summary: null,
                          buyer_message_en: 'Hi, we need 20 Madhubani paintings, budget 1500 rupees each, by 23 December.'}};
  window.fetch = (url, opts) => {
    if (String(url).startsWith('/api/shared/threads/7') && (!opts || !opts.method || opts.method === 'GET')) {
      return Promise.resolve(new Response(JSON.stringify(thread), {status: 200, headers: {'Content-Type': 'application/json'}}));
    }
    return real(url, opts);
  };
})();
"""


class TestTheCode(unittest.TestCase):
    def test_the_noise_meter_only_runs_when_it_can_be_seen(self):
        body = JS[JS.index("async function startNoiseMeter()"):][:900]
        self.assertIn("if (!els.noiseBar || !els.noiseBar.offsetParent) return;", body)
        self.assertLess(body.index("offsetParent"), body.index("getUserMedia"), "the check comes before the second microphone request")

    def test_the_messages_no_longer_point_at_tools_that_are_not_on_the_screen(self):
        for stale in ("Quick Test", "Venue Audio Backup or manual", "http://localhost or HTTPS"):
            hints = JS[JS.index("const MIC_ERROR_HINTS"):JS.index("function clearSilenceTimer")]
            start = JS[JS.index("function startBrowserListening"):][:900]
            self.assertNotIn(stale, hints + start, stale)

    def test_the_hints_name_the_way_out(self):
        self.assertIn("your keyboard's 🎤 key", JS)
        self.assertIn('MIC_TYPE_INSTEAD = new Set(["service-not-allowed", "network", "language-not-supported"])', JS)
        self.assertRegex(JS, r"document\.getElementById\(\"threadSettings\"\);\s*if \(settings\) settings\.open = true")


class TestOnAPhone(BrowserHarness, unittest.TestCase):
    INIT_SCRIPTS = (SPY, SHARE_STUB)

    def tap_mic(self, flags="", path="/app", settle=1.6):
        async def steps(js, navigate):
            await navigate("/api/health", wait=0.4)
            await js(f"localStorage.clear(); sessionStorage.clear(); sessionStorage.setItem('__mic_test', '{flags}')")
            await navigate(path, wait=2.2)
            await js("document.getElementById('micBtn').click()")
            await asyncio.sleep(settle)
            return {
                "requests": await js("window.__mic"),
                "status": await js("document.getElementById('statusText').textContent"),
                "type_panel_visible": await js("document.getElementById('typeModePanel').checkVisibility()"),
                "settings_open": await js("(() => { const d = document.getElementById('threadSettings'); return d ? d.open : null; })()"),
                "type_input_visible": await js("document.getElementById('typeInput').checkVisibility()"),
            }
        return self.session(steps)

    def test_one_tap_is_one_microphone_request_and_it_is_speech_recognition(self):
        o = self.tap_mic()
        self.assertEqual(o["requests"], ["recognition.start"], "no second microphone stream next to the recogniser")

    def test_the_same_holds_in_the_artisan_desk_of_a_share_link_and_in_a_deal_desk(self):
        for path in ("/?thread=7&shared=1", "/app?deal=1"):
            o = self.tap_mic(path=path)
            self.assertNotIn("getUserMedia", o["requests"], path)

    def test_no_speech_api_says_to_type_and_the_box_is_there(self):
        o = self.tap_mic("no-speech-api")
        self.assertEqual(o["requests"], [], "nothing was requested: there is nothing to request it from")
        self.assertIn("cannot listen for speech", o["status"])
        self.assertIn("keyboard's 🎤 key", o["status"])
        self.assertTrue(o["type_panel_visible"], "a browser that cannot recognise speech starts on the typing box")

    def test_an_insecure_page_says_so_and_does_not_pretend(self):
        o = self.tap_mic("insecure")
        self.assertEqual(o["requests"], [])
        self.assertIn("https://", o["status"])
        self.assertNotIn("Quick Test", o["status"])

    def test_in_a_share_link_the_typing_box_opens_by_itself_when_the_mic_cannot_be_used(self):
        o = self.tap_mic("insecure", path="/?thread=7&shared=1")
        self.assertTrue(o["settings_open"], "'Settings / type instead' opens")
        self.assertTrue(o["type_input_visible"])
        self.assertIn("box below", o["status"])


if __name__ == "__main__":
    unittest.main()
