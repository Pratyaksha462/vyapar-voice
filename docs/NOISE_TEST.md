# Noise Robustness Test Protocol

1. Open `http://localhost:8000/noise-test` in Chrome with microphone permission enabled (and Wispr Flow desktop/mobile app active if testing Flow dictation).
2. Place a speaker playing factory/power-loom background noise ~1 meter from the microphone.
3. Run the 20 prompts across **3 noise levels**: `quiet` (ambient only), `medium` (conversational ~60 dB), and `loud` (loom/hall ~75+ dB).
4. At each noise level, select `quiet`, `medium`, or `loud` in the dropdown.
5. For **(A) Browser mic live**, click **🎙 Browser Mic** on each prompt, speak the sentence aloud, and click **⏹ Stop Mic**.
6. For **(B) Flow app dictation**, click into the per-prompt Flow app textarea, dictate using your Wispr Flow shortcut while the same noise plays, and press **Enter** (or **✓ Score Flow App**).
7. **(C) Flow API** automatically displays `not run – no key` cleanly when `WISPR_FLOW_API_KEY` is unset (no errors), or allows streaming if a key is provided at the venue.
8. Both (A) and (B) evaluate through `POST /api/draft` and check quantity, price, currency, and lead time (`Numbers correct: Browser X/20 vs Flow app Y/20` per level). Only measured inputs are counted — never hard-coded numbers.
9. Click **⬇ Download CSV** after completing each noise level (`vyapar-noise-test-quiet.csv`, `vyapar-noise-test-medium.csv`, `vyapar-noise-test-loud.csv`) to save full comparison columns for the demo.
