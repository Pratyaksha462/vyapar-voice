# Noise Robustness Test Protocol

1. Open `http://localhost:8000/noise-test` in Chrome with microphone permission enabled.
2. Place a speaker playing factory/power-loom background noise about 1 meter from the microphone.
3. Run the 20 prompts across **3 noise levels**: `quiet` (ambient only), `medium` (conversational, about 60 dB) and `loud` (loom/hall, 75+ dB). Choose the level in the dropdown.
4. For **(A) Browser mic live**, click **🎙 Browser Mic** on each prompt, say the sentence aloud, and click **⏹ Stop Mic**.
5. For **(B) Typed or pasted text**, type or paste what was said into the per-prompt box and press **Enter** (or **✓ Score typed text**). This column is also where you score any *other* speech service: dictate with it, paste its transcript here, and the same checks apply. Use it for a typed baseline too (typed text should score near 20/20, which isolates the speech step from the parser).
6. Both columns are checked through `POST /api/draft` for quantity, price, currency and lead time (`Numbers correct: Browser X/20 vs Typed Y/20` per level). Only measured inputs are counted, never hard-coded numbers.
7. Click **⬇ Download CSV** after each noise level (`vyapar-noise-test-quiet.csv`, `…-medium.csv`, `…-loud.csv`) to keep the full comparison.

This harness is a **measuring tool, not a result**: nothing in the repository reports a measured accuracy on real noisy speech yet.
