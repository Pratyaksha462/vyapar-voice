# Noise Robustness Test Protocol

1. Open `http://localhost:8000/noise-test` in Chrome with microphone permission enabled.
2. Place a speaker playing factory/power-loom background noise ~1 meter from the laptop mic.
3. Run the 20 prompts at **3 noise levels**: `quiet` (ambient only), `medium` (conversational ~60 dB), and `loud` (loom/hall ~75+ dB).
4. At each noise level, select the matching dropdown (`quiet` / `medium` / `loud`).
5. Click **🎙 Speak** on prompts 1–20 (mix of Hindi, Marathi, Haryanvi, Gujarati) and read each sentence naturally.
6. Each capture submits through Chrome Web Speech → `POST /api/draft` → `verify_terms` and checks quantity, price, currency, and lead time.
7. Record the headline score (`numbers correct: X/20`) shown in the top-right banner for each volume tier.
8. Click **Download CSV** after completing each volume tier (`vyapar-noise-test-quiet.csv`, `vyapar-noise-test-medium.csv`, `vyapar-noise-test-loud.csv`).
9. Optionally click **Run All 20 (Baseline Text)** to confirm `20/20` zero-noise parser accuracy before starting audio trials.
10. Keep all 3 exported CSVs for pitch evidence showing term accuracy across quiet, medium, and loud conditions.
