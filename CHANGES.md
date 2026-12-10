# Vyapar-Voice — Hackathon Finale Changes (`CHANGES.md`)

## Phase-by-Phase Summary

### Phase 1 — Three-Way "Terms Verified" Check (`a4575b8`)
- **What changed:**
  - Added `app/verify.py` with `extract_terms(text, lang)` (normalizing Devanagari/Gujarati digits, colloquial words `pachas`, `pachaas`, `pandrah`, `kodi`, `darjan`, `lakh`, `hazaar`, currency symbols/words `$`/`₹`/`€`/`£`/`USD`/`INR`/`EUR`/`GBP`, and lead time in days) and `verify_terms(spoken_text, english_draft, local_readback, lang, carried_terms=None)` comparing Quantity, Price, Currency, and Lead Time across all three sources.
  - Extended `app/engine.py` scale/number tokens (`hazaar`/`hajaar`, `laakh`, `pachaas`, `pandhra`) and made `edge_tts` import in `app/main.py` resilient for offline/minimal environments.
  - Attached `verification` on `DraftResponse` (`POST /api/draft` and `POST /api/edit`).
  - Locked the UI Send Gate (`#confirmBtn` disabled, `#sendActions` hidden, voice confirm blocked — no override in v1) when `verification.verified === false`, speaking the mismatch warning in the artisan's language. Added green/red badge (`✓ X of X terms match` / `✗ <Term> does not match — say it again`) and collapsible per-term comparison table (`#verifyDetails`), preserving yellow highlights and missing-term double-check warnings.
- **Files touched:** `app/verify.py`, `app/engine.py`, `app/main.py`, `static/index.html`, `static/styles.css`, `static/app.js`, `static/sw.js`, `tests/test_verify.py`, `tests/test_api.py`.
- **New endpoint fields:** `DraftResponse.verification` (`verified`, `checks`, `mismatches`, `matched_count`, `total_checks`, `summary`, `spoken_warning`).

### Phase 2 — Historical Price Sanity Check (`93ced0a`)
- **What changed:**
  - Safely migrated SQLite `drafts` via `ALTER TABLE` (preserving existing rows) to store `qty_value`, `qty_unit`, `unit_price`, `currency`, `product_keyword`, `lead_time_days`.
  - Added `app/pricing.py` (`evaluate_price_sanity`) comparing new quotes against that device's last 10 confirmed quotes for the same `product_keyword`, flagging `unusual` when ratio is outside `[1/3, 3]` or currency differs from the device's usual currency (`no_history` when empty; cross-device privacy preserved).
  - Attached `price_check` to `DraftResponse` (`status`, `median`, `currency`, `reason`, `spoken_question`).
  - Added amber `#priceCheckCard` + explicit voice/tap confirmation gate (`#priceAckBtn` + voice confirmation) before unlocking Copy/WhatsApp when `status === "unusual"`.
- **Files touched:** `app/pricing.py`, `app/main.py`, `static/index.html`, `static/styles.css`, `static/app.js`, `static/sw.js`, `tests/test_pricing.py`, `tests/test_api.py`.
- **New endpoint fields:** `DraftResponse.price_check` (`status`, `median`, `currency`, `reason`, `spoken_question`).

### Phase 3 — Two-Sided Live Demo & Proforma Order Confirmation (`dd9b763`)
- **What changed:**
  - Added `static/demo.html` (`GET /demo`): split-screen with English WhatsApp-style buyer chat (`1. Inquiry`, `2. Counter-offer`, `3. Accept`, custom message, `Reset demo`) on the left and the artisan app `/` in a same-origin iframe on the right, communicating strictly over same-origin `window.postMessage` (`buyer_message`, `artisan_reply`, `reset_demo`).
  - Added SQLite `orders` table (UUID `order_id`, no listing endpoint), `POST /api/orders` (device-scoped, confirmed draft required), and `GET /order/{order_id}` server-rendered, print-friendly one-page proforma HTML (`@media print` Save-as-PDF layout, `"Terms confirmed by the artisan by voice"`, payment placeholder, WhatsApp `wa.me` share link, `404` on unknown ID, zero personal data/device IDs).
- **Files touched:** `app/main.py`, `static/demo.html`, `static/app.js`, `static/index.html`, `static/sw.js`, `tests/test_api.py`.
- **New endpoints:** `GET /demo`, `POST /api/orders`, `GET /order/{order_id}`.

### Phase 4 — Wispr Flow Dictation Mode (`dcc1397`)
- **What changed:**
  - Added segmented input mode toggle: `"Speak (browser mic)"` | `"Dictate with Wispr Flow / type"` with `localStorage` persistence (`vyaparInputMode`), large focused textarea (`#wisprDictateInput`), hint (`"Click here, then use your Wispr Flow shortcut to dictate"`), and Enter/button submit flowing through `processTranscript` (`draft -> verification -> price check -> gate`).
- **Files touched:** `static/index.html`, `static/styles.css`, `static/app.js`, `static/sw.js`, `tests/test_pages.py`.

### Phase 5 — 20-Prompt Noise Robustness Test Harness (`0ec7329`)
- **What changed:**
  - Added `static/noise-test.html` (`GET /noise-test`), editable `static/noise_prompts.json` (20 mixed `hi`/`mr`/`hr`/`gu` prompts with expected qty/price/currency/lead time), and `docs/NOISE_TEST.md` 10-line protocol.
  - Added Marathi/Gujarati number tokens (`पंधराशे`, `बाराशे`, `अठराशे`, `અઢાર`, etc.) in `app/languages.py` so all 20 prompts resolve cleanly.
- **Files touched:** `app/languages.py`, `app/main.py`, `static/noise-test.html`, `static/noise_prompts.json`, `static/sw.js`, `docs/NOISE_TEST.md`, `tests/test_pages.py`.
- **New endpoints:** `GET /noise-test`, `GET /static/noise_prompts.json`.

### Phase 6 — Demo Reliability, Health Indicator & CI (`e5d8a06`)
- **What changed:**
  - Added `GET /api/health` (`status`, `engine_mode`, `tts_available`, `version`, `demo_mode`) and online/offline engine indicator in `#engineBadge`.
  - Added `DEMO_MODE` environment variable support (raises per-IP rate limits when enabled without disabling verification/price gates).
  - Updated `docker-compose.yml`, `static/sw.js` (`vyapar-voice-shell-v13` caching `/`, `/demo`, `/noise-test`, `/static/noise_prompts.json`), `Makefile` (`make demo`, `make test`, `make health`), `.github/workflows/tests.yml`, and `README.md` (`Finale Demo` section & exact test count `42`).
- **Files touched:** `app/main.py`, `docker-compose.yml`, `Makefile`, `.github/workflows/tests.yml`, `README.md`, `static/app.js`, `static/index.html`, `static/styles.css`, `static/sw.js`, `tests/test_api.py`, `tests/test_pages.py`.
- **New endpoints:** `GET /api/health`.

### F1–F5 — Wispr Flow Primary Speech Engine (`bf66fee`, `67dc3eb`, `2a3930b`, HEAD)
- **F1 (Token broker & glossary):** Added `app/flow.py` (`WISPR_FLOW_API_KEY`, `WISPR_FLOW_BASE`), `POST /api/flow/token` (20/min per-IP rate limit, 3s timeout, org key never exposed or logged), `GET /api/glossary`, `flow: {configured}` on `/api/health`, `.env.example`, and `docker-compose.yml` pass-through. Tested with mocked `httpx` transport in `tests/test_flow.py`.
- **F2 & F4 (Browser `FlowASR` & Desktop Dictation):** Added `static/flow_asr.js` (16 kHz mono int16 WAV resampling, equal-duration 0.5s chunks with zero-padded tail, `volumes` array, official `auth`/`append`/`commit` over `client_ws`, 2s auth / 6s commit timeouts, ISO 639-1 language list + glossary/buyer `context`), integrated **Auto | Wispr Flow | Browser** selector (`vyaparSpeechEngine`), telemetry chips (engine badge, `detected_language`, ms latency), silent fallback toast, half-duplex lock, `sw.js` `vyapar-voice-shell-v14`, and renamed desktop dictation mode to **Dictate with the Wispr Flow app** (no API involved).
- **F3 (A/B Noise Benchmark):** Extended `/noise-test` (`static/noise-test.html`) to run Flow WebSocket streaming and Browser Web Speech in parallel per utterance across 20 prompts and `quiet`/`medium`/`loud` levels, scoring `"Numbers correct: Flow X/20 vs Browser Y/20"` with dual-engine CSV export.
- **F5 (Debug Page, Docs & Offline Protocol Tests):** Added `GET /flow-test` (`static/flow-test.html`), `docs/WISPR_FLOW.md`, `tests/test_flow_asr.js` (fake Flow WebSocket + token endpoint), and updated `README.md` / `CHANGES.md` (50 tests total).
- **New endpoints & fields:** `POST /api/flow/token`, `GET /api/glossary`, `GET /flow-test`, `GET /api/health -> flow.configured`.

---

## New Native-Script Strings — Needs Native Review

All new strings below are strictly native script (zero Latin letters) and should be reviewed by native speakers (`needs native review`):

1. **Term Verification Mismatch Prompts (`app/verify.py` — `_MISMATCH_TERM_NAMES`, `_MISMATCH_SPEECH_TEMPLATES`):**
   - `hi` *(needs native review)*: `"सावधान! {terms} मेल नहीं खा रहे हैं। कृपया दोबारा बोलें।"` (`मात्रा`, `कीमत`, `मुद्रा`, `समय`)
   - `mr` *(needs native review)*: `"सावधान! {terms} जुळत नाहीत. कृपया पुन्हा बोला."` (`संख्या`, `किंमत`, `चलन`, `वेळ`)
   - `hr` *(needs native review)*: `"सावधान! {terms} मेल कोनी खांदे। कृपया फेर तै बोलो।"` (`गिनती`, `भाव`, `मुद्रा`, `टेम`)
   - `gu` *(needs native review)*: `"સાવધાન! {terms} મળતા નથી. મહેરબાની કરીને ફરીથી બોલો."` (`જથ્થો`, `ભાવ`, `ચલણ`, `સમય`)
   - `ta`/`te`/`bn`/`kn`/`ml` fallback mismatch prompts in `_MISMATCH_SPEECH_TEMPLATES` *(needs native review)*.

2. **Price Sanity Question Prompts (`app/pricing.py` — `_CURRENCY_WORDS`, `_UNUSUAL_PRICE_TEMPLATES`):**
   - `hi` *(needs native review)*: `"आपका सामान्य भाव लगभग {usual} है। यहाँ {current} लिखा है। क्या यह सही है?"`
   - `mr` *(needs native review)*: `"तुमचा नेहमीचा दर सुमारे {usual} आहे. इथे {current} लिहिले आहे. हे बरोबर आहे का?"`
   - `hr` *(needs native review)*: `"थारा आम भाव लगभग {usual} सै। अड़े {current} लिख्या सै। के यो सही सै?"`
   - `gu` *(needs native review)*: `"તમારો સામાન્ય ભાવ લગભગ {usual} છે. અહીં {current} લખ્યું છે. શું આ બરાબર છે?"`
   - `ta`/`te`/`bn`/`kn`/`ml` fallback price-check prompts in `_UNUSUAL_PRICE_TEMPLATES` *(needs native review)*.

3. **Noise Benchmark Prompts (`static/noise_prompts.json`, prompts #1–#20 across `hi`, `mr`, `hr`, `gu`):**
   - Spoken phrasing for `mr` (#6–#10), `hr` (#11–#15), and `gu` (#16–#20) *(needs native review)*.

---

## Known Limitations

- **Wispr Flow mode** requires `WISPR_FLOW_API_KEY` on the server; when unset or unreachable, **Auto** silently falls back to the browser's Web Speech API (`SpeechRecognition` / `webkitSpeechRecognition`).
- **Dictate with the Wispr Flow app** mode uses OS/desktop dictation into a focused textarea (no Wispr Flow API involved).
- Offline mode serves cached app shells via `sw.js` (`vyapar-voice-shell-v14`) and falls back from `edge-tts` to browser `speechSynthesis` when disconnected.
- Host Python without `fastapi` installed skips the 8 `TestClient` tests in `tests/test_api.py` (all 50 tests run and pass inside Docker and in CI).

---

## Run Tests & Boot Docker

```bash
# Run host unittest suite
python3 -m unittest discover -s tests -v

# Boot local Docker stack in zero-key demo mode
DEMO_MODE=true docker compose up --build
# or:
make demo

# Run full 50-test suite (including FastAPI endpoints) inside Docker
docker build -t vyapar-voice:test .
docker run --rm -v "$(pwd)/tests:/app/tests" vyapar-voice:test python3 -m unittest discover -s tests -v
```
