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

### I1–I3 — Delivery Deadlines, Marathi/Gujarati Number Coverage & Voice-Confirm Fix
- **I1 (Delivery deadlines — `app/deadlines.py`):** `"12 sarees 1 Jan tak chahiye"` now yields a `Delivery By: 1 January 2027` line instead of silently dropping the date (or, worse, reading its `1` as a quantity). A *deadline* (calendar date) is kept separate from a *lead time* (`"2 weeks lagega"`); either, both or neither may be present and nothing is invented. Handles: day+month in all 9 scripts (`1 Jan`, `1 जनवरी`, `१ जानेवारी`, `૧ જાન્યુઆરી`, Tamil/Telugu/Bengali/Kannada/Malayalam month names), `15/01/2027`, `15 तारीख तक`, `by the 20th`, `kal`/`parso`/`उद्या`/`tomorrow`/`today`, weekdays, `end of month`, vague (`next week`) and festival (`Diwali`) deadlines (kept as text and flagged to confirm), and urgency (`jaldi`/`urgent`/`ASAP` = priority, not a date). Year is inferred from IST today (`VYAPAR_TODAY=YYYY-MM-DD` pins it for tests/rehearsals); ambiguous readings (`kal`, a date that just passed, `3/4`, `31 Feb`) set `deadline_confirm` + a note instead of guessing.
  - Wired through the engine (extraction first, so date digits are excluded from quantity/price/lead time; English draft, native read-back, highlights, edit-by-voice merge, buyer-context carry-over), the buyer-message reader ("They need this by 1 January 2027" in the artisan's language), `verify.py` (a fifth `Delivery Date` row checked spoken vs draft vs read-back, and date digits ignored by `extract_terms`), and orders/receipts (`orders.delivery_by`, added to the SHA-256 fingerprint only when present so older receipts still verify).
  - **Feasibility check:** if the lead time cannot fit before the deadline the draft warns (`Deadline check: delivery is needed by 1 January 2027, which is only 22 days away, but production takes about 28 days.`).
- **I2 (Marathi & Gujarati spoken numbers):** the Marathi table had ~20 number words and Gujarati ~30 (mostly round tens), so words such as `પચ્ચીસ` or `बावीस` were silently skipped and the price came out wrong (`સો સાડી પચ્ચીસ હજાર રૂપિયા કુલ` read as ₹1,000). Added complete 1–99 vocabularies (with spelling variants), fused hundreds (`દોઢસો`, `एकशे पन्नास`), Indian fractions (`સવા`, `દોઢ`, `અઢી`, `પોણા`, `सव्वा`, `दीड`, `अडीच`, `पावणे`, `साडे`; `सवा लाख`, `पौने दो लाख`), `एक सौ पचास` = 150, and Gujarati/Marathi minimum-order wording (`ઓછામાં ઓછી`, `कमीत कमी`).
- **I3 (Voice confirm vs edit):** `handleVoiceConfirmation` treated *any* utterance containing a confirm word as a confirmation, so `"50 साड़ी भेज दो"` or Marathi `"दर १२ डॉलर हो"` (`हो` = yes/"be") confirmed the quote instead of editing it. Anything containing a number (in any script) or longer than 6 words is now an edit; extra Marathi/Gujarati confirm words added (`ओके`, `मान्य`, `ઓકે`, `પાક્કું`, `મંજૂર`, `સાચું`). Also fixed a doubled `और और` in the buyer-message summary.
- **I4 (The buyer's deadline, kept for the whole negotiation):** the buyer's requirement is now separate from anything the artisan says (`entities.buyer_need`). Read from the buyer message as an exact date (`by 1 January`), a duration (`within 1 week` / `delivery in 10 days`, resolved to a **fixed** date the day the message is read so it does not drift), something vague (`next week`, `Diwali`) or `urgent`. Every artisan reply is then judged against it (`delivery_check`: `fits` / `late` by N days / `unknown` = "you have not said when" / `vague` / `urgent`), shown as a coloured status line, a screen warning, extra lines in the English quote (`Buyer's Requested Delivery`, `Our Estimated Ready Date`) and, importantly, **spoken to the artisan in their own language** (`आपका माल 21 दिन देर से तैयार होगा`). It persists across later buyer messages in the same deal (`POST /api/translate-buyer` carries it forward), is shown on the "Replying to buyer" pill, is re-checked after every voice edit, and the order/receipt records what was requested vs. what was offered (`Ready by 7 January 2027 (buyer requested 17 December 2026)`).
  - **Bug fixed:** a buyer saying `delivery within 1 week` made the verifier treat 7 days as something the *artisan* had said, so a price-only reply was locked with "Lead Time does not match". The buyer's timeline/deadline is now never counted as an artisan-spoken term (`carried_for_verification`), and the buyer-requirement lines are ignored by verification (`ignore_snippets`). The buyer's date also no longer masquerades as the artisan's own `Delivery By` commitment.
- **I7 (The buyer's language is first-class):** `translate_buyer_message` now detects the buyer's language/script (`buyer_lang`: `en | hi-deva | hi-latn | mr | gu | ta | te | bn | kn | ml | other`, plus `buyer_lang_code`, `buyer_script`, `buyer_lang_confidence`) and understands what they mean in English, Hindi, Hinglish, Marathi and Gujarati via `app/buyer_intents.py`: `buyer_intent_primary` (`inquiry | haggling | accept | sample_request | question`) and `buyer_intents` tags (`price_question`, `delivery_question`, `moq_question`, ...). The existing `buyer_intent` field is unchanged. A haggling buyer's proposed price is the **lower** amount (`price`; the price pushed back on is `previous_price`), also for English ("…800 rupees… can you do 700?" used to report ₹800). `"ठीक है, पर दाम कम करो"` is haggling, not agreement. The "asked in English" wording is gone from all nine summaries. A message in a script we cannot read (e.g. Punjabi) says so and lists the numbers it found instead of guessing. `"भाई 50 पीस चाहिए, कल तक"` keeps its *kal* confirmation (`buyer_warnings`).
  - **Reply language** (`reply_lang`: `buyer` default | `en | hi | mr | gu`, on `/api/draft`, `/api/edit`, `/api/resolve-choice`; new `POST /api/reply`): the response adds `reply_lang`, `reply_lang_note`, `reply_draft`, `reply_highlights` and `verification_reply`; the English copy stays in `english_draft`. The send gate locks on a mismatch in either version, the UI shows the reply (editable) above the English copy, and **WhatsApp / Copy send the buyer-language reply**. History reloads it. New module `app/reply.py` (Hindi / Marathi / Gujarati templates, pending native review).
  - **Two verifier bugs fixed on the way:** a quote with a price and a lead time but no quantity stated the lead time twice and the second "2" became a phantom "2 pieces" that locked sending; and the read-back phrase "એક પીસનો ભાવ …" ("the rate of one piece") was read as a quantity of 1.
- **I6 (Ask when the price basis is unclear):** `"3 sarees 40000"` used to be silently priced as 40,000 *per piece* (a ₹1,20,000 order). With quantity > 1 and no per-piece or total cue the engine now sets `entities.needs_price_basis` and asks `"₹40,000 per piece, or total for 3 sarees?"` through the forced-choice UI and `POST /api/resolve-choice` (new optional `chosen_option: "unit"|"total"`); the send gate stays locked until it is answered, and `/api/orders` refuses an unanswered quote. The cue lexicon (`app/basis.py`) covers hi / hinglish / mr / gu / en (+ the other regional scripts); the read-back now says "₹X per piece" or "total ₹X for N sarees" and that derived numbers were calculated by the app. Fixed the quantity bug where a rate phrase ("एक पीस का दाम 800, आठ साड़ियां", "ek piece ka rate ₹500, 2 sarees") set the quantity to 1. A voice edit that only changes the number keeps the old basis. New fields: `entities.{needs_price_basis, price_basis, price_basis_cue, price_basis_confirmed}`, choice `kind`/`options`/`question_en`.
  - **Dataset gate:** on `dataset/negotiation_gold.jsonl` (1,500 synthetic rows) wrong-total went 15.9% -> 0.0% and silent-guess 100% -> 0.0%; `make eval` fails the build above 2%. The data is template-generated, so this proves the lexicon covers those phrasings, not real speech.
  - **Existing tests changed (inputs only):** tests that drafted a cue-less price and then relied on a per-piece total now say "each"/"per piece" (`test_api.py` x8, `test_engine.py` x3), because that silent guess is exactly what this task removes. Assertions about quantities, prices, verification and wording are untouched, except two "no warning at all" checks that now allow the price-basis warning.
- **I5 (Offline voice fallback):** when the neural voice (`/api/tts`) is unavailable the browser fallback only set `utter.lang`, so a device with no Marathi/Gujarati voice read the text with its default **English** voice (Marathi "said in English"). `pickBrowserVoice` now picks a real matching voice, uses a Hindi voice for Marathi/Haryanvi (same script) with a one-time notice, and for languages with no installed voice (e.g. Gujarati) stays silent and says so instead of speaking garbage.
- **D / J2 (Floor price guard — `app/floor.py`):** the artisan says **"650 se kam nahi"** / **"never below 650"** (or sets a default in **My Shop → Never go below**), and any reply, edit or *accepted counter-offer* whose unit price is under that floor is stopped: the app **speaks a warning in the artisan's language** (*"सावधान! 600 रुपये आपके तय किए न्यूनतम भाव 650 रुपये से कम है। क्या फिर भी इसी भाव पर देना है? हाँ या नहीं बोलिए।"*), shows a red card with two answers (*sell at this price* / *change the price*), and the Confirm button stays locked until the artisan explicitly says yes. **"No" never confirms**: it opens Edit by Voice. A different, lower price asks again.
  - **Stored per device and per product** (`price_floors` table; a spoken floor names its product, else it applies to the quote being edited, else to all products; the most specific floor wins; rupees and dollars are never compared). New endpoints `GET/POST/DELETE /api/floors`; `PUT /api/profile` accepts an optional `price_floor` (INR default for all products; omitted = unchanged, `0` = remove) and `GET/PUT /api/profile` return `price_floor` + `price_floors`.
  - **Intercepted before parsing** in `/api/draft` and `/api/edit` (otherwise `650 se kam nahi` is read as *quantity 650*): hi / hinglish / mr / gu / en ("650 से कम नहीं", "650 पेक्षा कमी नाही", "650 થી ઓછું નહીં", "never go below 650", "floor price 650"). A minimum **order** ("minimum order 50 pieces", "कम से कम 50 पीस") is never a floor. A message may carry both a floor and a quote ("... 1200 each, never below 1000").
  - **Never guesses:** while "per piece or total?" is unanswered nothing is compared (the basis question comes first); a lot total is divided by the quantity (and the warning says so); the floor sentence is ignored by the 3-way verifier; the English draft never mentions the floor (the buyer must not see it).
  - **Server-side guards behind the locked button:** `POST /api/confirm` returns **409** and `POST /api/orders` **400** for a quote that is below the floor and was not confirmed as "sell anyway" (`entities.floor_confirmed_price` is the exact price that was accepted). New fields: `entities.floor_check`, `entities.floor_confirmed_price`, choice `kind: "floor_guard"` with `term: "floor_guard"` / `chosen_option: "override" | "edit"` on `/api/resolve-choice`, `floor_saved` on the draft/edit response, `ask_floor_guard` on `find_confirm_choices`. The "careful mode" switch no longer clears the price-basis or floor questions.
  - **Demo path:** tap **Floor Guard (₹1500 min)** (says `banarasi saree 1500 se kam nahi`, then quotes ₹1200). A red card appears and the warning is spoken; tap *change the price* and say `price 1600`, or tap *sell at ₹1200* to proceed.
  - **Assumptions (written down, not asked):** voice floors are per piece in the currency spoken (default ₹); a floor spoken while editing applies to that quote's product; the My Shop input sets the all-products rupee floor; the UI card titles/labels are English like the rest of the interface, only spoken text is localised.
- **K1 (Sourcing data — `data/`, `app/refdata.py`):** `data/sample_artisans.json` holds **6 fictional artisans** (first name only, each flagged `"sample": true`, file labelled `SAMPLE DATA`): 4 Madhubani painting, 2 Sikki craft, cluster *Madhubani / Darbhanga, Bihar*, languages `["hi"]` (Maithili `mai` is roadmap only), size-wise price ranges in INR (round numbers), monthly capacity, usual lead days and four **self-declared** id flags (`artisan_card`, `pm_vishwakarma`, `gi_craft`, `udyam`: claims, never "verified"). **No phone numbers, e-mails, addresses, UPI/bank details, links or photos**, enforced by a test that scans every key and value. `data/crafts.json` holds the craft / style / size / use-case keywords in en, hi, mr and gu (Madhubani, मधुबनी, Mithila, सिक्की, A4 / A3 / A2, "2x3 feet", Bharni, Kachni, Kohbar, Godna, Mauni, Pauti …), marked `needs_native_review`.
  - **Docker:** `/app/data` is the SQLite volume mount and would hide any file copied there, so the image carries the files in `/app/reference_data` (`COPY data ./reference_data`) and `app/refdata.py` reads `data/`, then `reference_data/` (or `VYAPAR_REFERENCE_DIR`). A missing file is an error, never invented data.
  - **Engine (additive):** `madhubani painting` / `madhubani` / `sikki craft` / `sikki` (and मधुबनी / सिक्की / મધુબની / સિક્કી) are now recognised products, with native names in all 9 read-back languages, so a sourcing quote reads "मधुबनी पेंटिंग" instead of a generic "handcrafted order".
- **K2 (Brief parsing and matching — `app/brief.py`, `/sourcing`):** a buyer's brief, typed, said into the browser mic or dictated with the Wispr Flow app, is read (Hindi, English, Hinglish, Marathi, Gujarati) into **craft, style, quantity, size, budget `{value, currency, basis}`, deadline and use-case words**. It reuses the engine: number normalisation, `find_deadline` / `buyer_need_from_entities` (an exact date *or* "within 3 weeks" resolved to a fixed date), `price_basis_cue`, and `build_price_basis_choice`: **a budget for several pieces with no "each" / "total" is a forced-choice question** (`₹40,000 per piece, or total for 50 pieces?`, spoken in hi / mr / hr / gu …), never a guess, and the budget is not compared with any price until it is answered. A dollar budget stays in dollars (nothing is converted). Numbers are never borrowed across fields (the `3` of `A3`, the `15` of `15 Jan`, the budget are not quantities), size words are only read for the craft that uses them, and anything the brief does not say stays `null` and is listed in `missing`.
  - **`POST /api/brief`** (stores it in the new `briefs` table, device-scoped; returns `brief_id`, `brief`, `entities`, `confirm_choices`, `buyer_message_en`), **`GET /api/briefs/{id}`**, **`POST /api/briefs/{id}/resolve-choice`** (`chosen_option: unit | total`), **`GET /api/match?brief_id=`**. Other devices get 404.
  - **Deterministic matching with reasons:** craft match (40), style (10), monthly capacity ≥ quantity (20), usual lead time vs the deadline (15), budget per piece vs the size's range (15). A craft mismatch, too little capacity or a lead time that misses a firm deadline **excludes** the artisan (listed under *Not a fit* with the reason); a budget under the range only lowers the score. A criterion the brief does not mention is not scored and says so. Every response carries `label: "SAMPLE DATA"`, `sample_data: true`, `sample: true` per artisan, only whitelisted non-personal fields, and IDs as *"(self-declared)"*.
  - **`/sourcing` page (first half):** input (type / mic / Flow-app box), a structured "what I understood" card, the forced-choice question, a ranked match table (stacked cards on a phone) with a SAMPLE DATA tag, and a language switch (English, हिंदी, मराठी, हरियाणवी, ગુજરાતી). Everything from a person is shown with `textContent` (no HTML is ever written; a test enforces it).
  - sw.js `v20`; a *Sourcing* link on the main app.
- **Tests & evals:** `tests/test_deadlines.py` (41), `tests/test_indic_numbers.py` (18), `tests/test_buyer_deadline.py` (30) → **162** Python tests; `evals/` holds a hand-labelled negotiation dataset (`make eval`).
- **New fields (I4):** `entities.buyer_need`, `entities.delivery_check`, `buyer_entities.buyer_need`.
- **New fields:** `entities.{deadline_iso, deadline_label, deadline_kind, deadline_key, deadline_confirm, deadline_note, deadline_source, urgent}`, `verification.checks[key="deadline"]`, `orders.delivery_by`, `POST /api/orders -> delivery_by`.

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

6. **Delivery-Deadline Sentences & Month Names (also the buyer-deadline verdicts `NEED_SENTENCES` — `fits` / `late` / `unknown`) (`app/deadlines.py` — `DEADLINE_PACKS`, `_LOCAL_MONTHS`):** the spoken `date`, `vague`, `urgent`, `unclear`, `buyer_date`, `buyer_vague`, `pt_deadline` templates, the seven `when` phrases (`next_week`, `this_week`, `next_month`, `diwali`, `holi`, `eid`, `rakhi`) and the 12 month names for all 9 languages *(needs native review; ta/te/bn/kn/ml are beta)*. Example `hi`: `"डिलीवरी की अंतिम तारीख {date} है"`; `mr`: `"डिलिव्हरीची अंतिम तारीख {date} आहे"`; `gu`: `"ડિલિવરીની છેલ્લી તારીખ {date} છે"`.

7. **Marathi & Gujarati Number Words (`app/languages.py` — `_MARATHI_NUMBER_WORDS`, `_GUJARATI_NUMBER_WORDS`):** all of 1–99 plus variants, written from standard dictionaries/grammar and round-trip tested, but *needs native review* (speech engines also differ in spelling, e.g. `પચીસ`/`પચ્ચીસ`).

10. **Sourcing page UI strings (`static/sourcing.js` — `I18N`: `hi`, `mr`, `hr`, `gu`)**: about 85 labels, hints and messages, and the 11 match-reason templates (`reasons`: craft, style, capacity, lead time, budget). `en` is the source; the four Indian-language versions are first drafts *(need native review; `hr` is Haryanvi-flavoured Hindi)*. The server's reason sentences (`/api/match` `reasons[].text`) are English and are only used when a reason has no template.

9. **Craft keyword lists (`data/crafts.json`) in Hindi / Marathi / Gujarati** (craft, style, size and use-case words used to read a buyer's brief) and the **Madhubani / Sikki product names in all 9 read-back languages** (`app/languages.py` — `_CRAFT_PRODUCT_NAMES`) *(needs native review; ta/te/bn/kn/ml are beta)*.

8. **Floor Price Guard Prompts (`app/floor.py` — `FLOOR_PACKS`: `warn`, `ask`, `opt_override`, `opt_edit`, `saved`, `all`) for all 9 languages** *(needs native review; ta/te/bn/kn/ml are beta)*. Also the spoken floor-command wording the parser accepts in Hindi / Marathi / Gujarati (`से कम नहीं`, `पेक्षा कमी नाही`, `થી ઓછું નહીં`, `न्यूनतम भाव`, `किमान किंमत`, `ઓછામાં ઓછો ભાવ`). Example strings:
   - `hi`: `"सावधान! {price} आपके तय किए न्यूनतम भाव {floor} से कम है।"` / `"क्या फिर भी इसी भाव पर देना है? हाँ या नहीं बोलिए।"` / `"हाँ, {price} में ही दूँगा"` / `"नहीं, भाव बदलूँगा"` / `"ठीक है, {product} का भाव {floor} से कम नहीं बताऊँगा।"`
   - `mr`: `"सावधान! {price} हा तुम्ही ठरवलेल्या किमान भाव {floor} पेक्षा कमी आहे."` / `"तरीही याच भावाने द्यायचे आहे का? होय किंवा नाही म्हणा."`
   - `hr`: `"सावधान! {price} तेरे तय करे न्यूनतम भाव {floor} तै कम सै।"` / `"के फेर भी इसे भाव पै देणा सै? हाँ या ना बोल।"`
   - `gu`: `"સાવધાન! {price} તમે નક્કી કરેલા ઓછામાં ઓછા ભાવ {floor} કરતાં ઓછો છે."` / `"શું તો પણ આ જ ભાવે આપવો છે? હા કે ના કહો."`
   - Spoken yes/no words for answering the question by voice (`static/app.js` — `SPOKEN_NO_WORDS`, plus the existing confirm words) *(needs native review)*.

---

## Known Limitations

- **Speak with Wispr Flow (app)** mode uses OS/mobile Wispr Flow keyboard/hotkey dictation into the textarea (no Wispr Flow API involved).
- **Wispr Flow API streaming** (`Auto` / `Wispr Flow`) requires `WISPR_FLOW_API_KEY` on the server (`300s` client JWT, `FLOW_TOKEN_DAILY_CAP` default `200`/UTC day, optional `FLOW_ACCESS_CODE`); when unset or unreachable, it silently falls back to the browser's Web Speech API.
- Offline mode serves cached app shells via `sw.js` (`vyapar-voice-shell-v17`) and falls back from `edge-tts` to browser `speechSynthesis` when disconnected.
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
