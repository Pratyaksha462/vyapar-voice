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

### F1–F5 — Wispr Flow Primary Speech Engine (`bf66fee`, `67dc3eb`, `2a3930b`, `578c524`)
- **F1 (Token broker & glossary):** Added `app/flow.py` (`WISPR_FLOW_API_KEY`, `WISPR_FLOW_BASE`), `POST /api/flow/token` (20/min per-IP rate limit, 3s timeout, org key never exposed or logged), `GET /api/glossary`, `flow: {configured}` on `/api/health`, `.env.example`, and `docker-compose.yml` pass-through. Tested with mocked `httpx` transport in `tests/test_flow.py`.
- **F2 & F4 (Browser `FlowASR` & Desktop Dictation):** Added `static/flow_asr.js` (16 kHz mono int16 WAV resampling, equal-duration chunks with zero-padded tail, `volumes` array, official `auth`/`append`/`commit` over `client_ws`, 2s auth / 6s commit timeouts, ISO 639-1 language list + glossary/buyer `context`), integrated **Auto | Wispr Flow | Browser** selector (`vyaparSpeechEngine`), telemetry chips (engine badge, `detected_language`, ms latency), silent fallback toast, half-duplex lock, and desktop dictation mode.
- **F3 & F5 (Noise Test & Debug Console):** Added `GET /flow-test` (`static/flow-test.html`), `docs/WISPR_FLOW.md`, and `tests/test_flow_asr.js`.

### G1–G8 — Zero-Key Hero Flow App, Phone UX, Guardrails & Demo Kit (`feat/wispr-flow-engine`)
- **G1 (Hero Mode & Formatted Flow Output Parser):** Made **Speak with Wispr Flow (app)** the default hero mode (`localStorage` persisted, auto-focused large textarea, `lang` tracked per language, `autocapitalize="off"`, `autocorrect="off"`, hint `"Open Wispr Flow, set language to Hindi or Hinglish, click here, press your Flow shortcut"`). Hardened `app/engine.py` and `app/verify.py` for Flow-formatted text (`"We can do 50 pieces..."`, `"₹3,500"`, `"50 pcs @ 15 USD"`, Hinglish/Marathi/Gujarati punctuation & prefixes).
- **G2 (Mobile `390×844` Keyboard Usability):** Enforced `>=16px` (`18px` textarea) to stop mobile zoom, `visualViewport`-aware scroll-into-view above soft keyboard, and added `docs/PHONE_FLOW.md`.
- **G3 (`/noise-test` Without API):** Updated `/noise-test` to compare **(A) Browser mic live** vs **(B) Flow app dictation** (`Numbers correct: Browser X/20 vs Flow app Y/20` per level + CSV export) with **(C) Flow API** cleanly displaying `"not run – no key"` when unconfigured.
- **G4 (Venue Switch-On Kit):** Made Flow chunk size (`8000` / `16000`) & auth/commit timeouts tunable via URL params (`?flow_chunk=16000`) and `localStorage`, added live redacted frame log + **Copy Log** and friendly `"Flow API: key not set (using browser/Flow app)"` status on `/flow-test`, and created `docs/FLOW_KEY_DAY_OF.md`.
- **G5 (Token Abuse Guard):** Reduced Flow client token lifetime to `300s`, added `FLOW_TOKEN_DAILY_CAP` (default `200`/UTC day -> `{"available": false, "reason": "cap"}`) and constant-time `FLOW_ACCESS_CODE` (`X-Flow-Code` -> `403` when invalid/missing), plus `/api/health -> flow.access_code_required`.
- **G6 (Honest Quote Wording):** Quantity labels no longer say `"Minimum Order Quantity (MOQ)"` unless the artisan spoke MOQ/minimum; supply statements use `"We can supply X pieces at Y per piece, delivery in Z."` while keeping highlights, totals, and 3-way verification identical across `hi/mr/hr/gu`.
- **G7 (Language Honesty):** Primary selector shows only `hi`, `mr`, `hr`, `gu`; moved `ta`, `te`, `bn`, `kn`, `ml` under collapsible **More languages (beta)** with *"templates pending native review"*.
- **G8 (Demo Kit & SW Bump):** Added `docs/DEMO_SCRIPT.md` and `docs/BACKUP_PLAN.md`, bumped `sw.js` to `vyapar-voice-shell-v15`, and verified all `59` tests (`50` host passed, `9` `TestClient` skipped outside Docker) + `tests/test_flow_asr.js`.
- **New endpoints & fields:** `POST /api/flow/token`, `GET /api/glossary`, `GET /flow-test`, `GET /api/health -> flow.{configured, access_code_required}`.

### H1–H3 — Confusable-Number Guard, Hands-Free Call Mode & Voice Receipt (`feat/wispr-flow-engine`)
- **H1 (Confusable-Number Forced-Choice Confirmation):** Added `app/confusables.py` + `app/confusables_data.json` (English `13/30..19/90` teen/ty pairs + Indic word twins for `hi/mr/hr/gu` marked *"needs native review"*). Additive `confirm_choices` on `/api/draft` & `/api/edit` (at most 1 per draft; priority: `unit_price`, then `quantity`, then `lead_time`, then `order_total`; none for `12/100/200`), `careful_mode` toggle (default ON, `vyaparCarefulMode`), `POST /api/resolve-choice`, large digit tap buttons + spoken disambiguation keeping the Send Gate locked until resolved.
- **H2 (Hands-Free Call Mode):** Added pure-JS zero-DOM state machine `static/call_flow.js` (`CallFlowMachine`) + `tests/test_call_flow.js` covering strict half-duplex (mic OFF while TTS plays), buyer -> reply -> readback -> forced choice -> send yes/no -> next buyer transitions, 8s silence re-prompts (ending after 2 re-prompts), and `"ruko/stop"` termination across `hi/mr/hr/gu`. Added **📞 Start Call** + animated status ring + live captions + text-mode switch hint in `static/index.html` / `static/app.js`, and bumped `sw.js` to `vyapar-voice-shell-v16`.
- **H3 (Voice Receipt on Order Page):** Added `app/receipt.py` storing confirmation transcript, UTC & IST timestamps, engine used, one-way `device_id` SHA-256 hash, deterministic 8-char `receipt_ref`, and canonical terms SHA-256 fingerprint on `/api/confirm` + `/api/orders`. `/order/{id}` renders HTML-escaped `"Voice-confirmed by the artisan at HH:MM IST · receipt ref ab12cd34 · terms fingerprint …"` and `GET /api/orders/{id}/verify` detects any post-confirmation tampering.
- **New endpoints & fields:** `DraftResponse.confirm_choices`, `DraftRequest.careful_mode`, `POST /api/resolve-choice`, `ConfirmRequest.{confirmation_transcript, engine_used}`, `GET /api/orders/{id}/verify`.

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

4. **Confusable Number Twins Table & Forced-Choice Prompts (`app/confusables_data.json` — `indic_twins`, `question_templates`):**
   - Indic number-word twins (`13/30` through `19/90`) across `hi`, `mr`, `hr`, `gu` *(needs native review)*.
   - Question templates in `hi` (`"कीमत/मात्रा: {heard} या {twin}?"`), `mr` (`"किंमत/संख्या: {heard} की {twin}?"`), `hr` (`"भाव/गिनती: {heard} कै {twin}?"`), and `gu` (`"ભાવ/જથ્થો: {heard} કે {twin}?"`) *(needs native review)*.

5. **Hands-Free Call Mode Prompts (`static/call_flow.js` — `CALL_PROMPTS`):**
   - Call loop prompts (`buyerFallback`, `reprompt`, `askSend`, `reaskEdit`, `sentNext`, `sentDone`, `endedSilence`, `endedStopped`, `clarifyRetry`) across `hi`, `mr`, `hr`, `gu` *(needs native review)*.

---

## Known Limitations

- **Speak with Wispr Flow (app)** mode uses OS/mobile Wispr Flow keyboard/hotkey dictation into the textarea (no Wispr Flow API involved).
- **Wispr Flow API streaming** (`Auto` / `Wispr Flow`) requires `WISPR_FLOW_API_KEY` on the server (`300s` client JWT, `FLOW_TOKEN_DAILY_CAP` default `200`/UTC day, optional `FLOW_ACCESS_CODE`); when unset or unreachable, it silently falls back to the browser's Web Speech API.
- Offline mode serves cached app shells via `sw.js` (`vyapar-voice-shell-v16`) and falls back from `edge-tts` to browser `speechSynthesis` when disconnected.
- Host Python without `fastapi` installed skips the 11 `TestClient` tests in `tests/test_api.py` (`61` host unittest cases pass, including `tests/test_flow_asr.js` and `tests/test_call_flow.js`; all `72` run and pass inside Docker and in CI).

---

## Run Tests & Boot Docker

```bash
# Run host unittest suite + standalone Node suites
python3 -m unittest discover -s tests -v
node tests/test_flow_asr.js
node tests/test_call_flow.js

# Boot local Docker stack in zero-key demo mode
DEMO_MODE=true docker compose up --build
# or:
make demo

# Run full 72-test suite (including FastAPI endpoints) inside Docker
docker build -t vyapar-voice:test .
docker run --rm -v "$(pwd)/tests:/app/tests" vyapar-voice:test python3 -m unittest discover -s tests -v
```
