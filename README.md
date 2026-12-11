# 🎙️ Vyapar-Voice

**A voice-in, voice-out B2B trade desk that lets Indian artisans negotiate in 9 regional languages (Hindi, Marathi, Haryanvi-aware Hindi, Gujarati, Tamil, Telugu, Bengali, Kannada, Malayalam), hear unit prices + total order values read back aloud before sending, and export verified English quotes to WhatsApp or PDF.**

Built for the **Scaler × Wispr Flow – India Runs on Voice (Round 3 Grand Finale)** (with specs, prompts, and workflows dictated using **Wispr Flow**). Installable Mobile-First PWA · Persistent Deal Threads · **Works with zero API keys (with optional Whisper/LLM live upgrade + automatic Zero-Key fallback).**

- **🌐 Live Demo:** https://vyapar-voice.onrender.com/
- **🎬 Demo Video (3 min):** https://youtu.be/vwILFdDneSI?si=kMzadt8fIaMxDgwc

![Vyapar-Voice walkthrough: buyer inquiry summary, trade jargon quote, Hindi read-back verification gate, and WhatsApp unlock](docs/demo-walkthrough.gif)

<details>
<summary>📸 Screenshots: Home & Verification Gate</summary>

| Zero-Key Home & Buyer Message Reader | Quote + Trade Glossary + Hindi Verification Gate |
|---|---|
| ![Vyapar-Voice Home](docs/screenshot-home.png) | ![Vyapar-Voice Verification Gate](docs/screenshot-quote.png) |

</details>

---

## 🚀 Quick Start (3 steps, **no secret keys required**)

```bash
git clone https://github.com/Pratyaksha462/vyapar-voice.git   # 1. clone
cd vyapar-voice
docker compose up --build                                     # 2. run
# 3. open http://localhost:8000
```

> ✅ **No API keys, accounts, or `.env` file needed.** The app ships with a built-in Zero-Key Local Engine.

---

## ⏱️ Test every feature in 30 seconds

Use **Chrome** (the mic uses the browser's Web Speech API). No microphone? Steps 1-5 need none.

| # | Do this | You should see / hear |
|---|---------|------------------------|
| 0 | Pick your language with the 4 pills at the top: **हिंदी (HI) · मराठी (MR) · हरियाणवी (HR) · ગુજરાતી (GU)** | Mic language, read-back text, replay button and spoken voice all switch. If a draft or buyer summary is already on screen, it is re-written and spoken in the new language. Your choice is remembered |
| 0b | In **1. Buyer's English Message**, tap **Boutique Inquiry (₹)**, **Urgent Sample Request**, or **Counter-Offer** (or paste any buyer reply), then tap **🔊 Listen in My Language**; reply with only a price like *"1200 rupees, 2 weeks"* or *"हाँ मंज़ूर है"* | Summarizes the buyer's inquiry, counter-offer, or confirmation aloud in your language, shows an active **Replying to buyer** context pill (carrying over product & MOQ), and logs every turn in the **Negotiation Conversation** thread |
| 1 | Tap **Silk Weave Quote** (Quick Test, no mic needed) | A B2B English quote with **MOQ 50 pieces, ₹800, 2 weeks** highlighted in yellow, and a Hindi read-back spoken by a natural Indian neural voice |
| 2 | Tap **Banarasi Saree (₹)** | Another rupee quote: **100 pieces, ₹1500, 10 days**, read back as "1500 रुपये" |
| 3 | Tap **🔊 हिंदी में सुनें** and **🔊 Listen in English (IN)** | Hindi summary (Swara) and the written English quote (Neerja) |
| 4 | Click into the English text and change a number, then tap **Listen in English** | The voice reads *your edited* text, and Copy/WhatsApp use it too |
| 5 | Tap **Simulate Loud Loom** | Mic turns amber, noise bar spikes, and a Hindi spoken warning: "बहुत शोर है…" |
| 6 | Tap **✅ Haan, Theek Hai (Confirm)** | **WhatsApp share gate unlocks**: *Copy Reply* and *Send on WhatsApp* only appear **after** verification |
| 7 | 🎤 *(mic needed)* Tap **Edit by Voice** and say *"price 1200 rupees kar do"* | New draft with **₹1200**, other fields preserved, read back again |
| 8 | 🎤 *(mic needed)* Tap the big mic and speak Hindi/Hinglish (even with pauses, e.g. *"सिल्क साड़ी 25 है और उसका रेट 25000 है"*) | Live interim + final transcript streams on screen; auto-submits after a 3.5s pause (or tap the mic to send immediately) → draft → Hindi read-back; say *"haan, theek hai"* to confirm |
| 9 | Tap **Trade Jargon (2 Kodi Zari)** (or type `Banarasi saree zari tana bana 2 kodi 1500 rupees each three weeks`) | Trade jargon is converted and a green badge above the English draft shows e.g. **Trade Glossary: 2 kodi → 40 pieces • zari → metallic zari thread**. Also understood: `darjan` (×12), `peti`, `gaj`, `thaan`, `tana bana` |
| 10 | Tap **Unclear Slang Test** (or type gibberish like `arre bhai woh wala maal chahiye`) | **No made-up quote.** The app asks, spoken in the selected language (Hindi: *"मुझे आपका पूरा संदेश समझ नहीं आया…"*), for product, quantity and price again. An existing draft is kept untouched |
| 11 | Switch to **MR**, **HR**, or **GU**, then tap **Trade Jargon** | Same quote, read back in Marathi (*"मी तुमच्या ग्राहकासाठी हा संदेश तयार केला आहे…"*), Haryanvi-aware Hindi (*"मैंनैं थारे ग्राहक खातर यो संदेश बणाया सै…"*), or Gujarati (*"તમારા ગ્રાહક માટે સંદેશ તૈયાર છે…"*). The written quote stays in English |
| 13 | Tap **Deadline: 1 Jan** (it speaks `12 sarees 1 Jan tak chahiye`), then switch to **MR** / **GU** and tap it again | `Delivery By: 1 January 2027` in the draft, the date read back in your language (*"डिलीवरी की अंतिम तारीख 1 जनवरी 2027 है"*), a **Delivery Date** row in the verification table, and the `1` is **not** taken as a quantity |
| 14 | Tap **Deadline Too Tight** | The quote keeps both facts (4 weeks production, needed by tomorrow) and warns: *"Deadline check: delivery is needed by …, which is only 1 day away, but production takes about 28 days."* |
| 18 | In **1. Buyer's Message** tap **Hindi Buyer (haggles)**, **Marathi Buyer (Roman)** or **Gujarati Buyer (haggles)**, then **🔊 Listen in My Language** | A *Buyer wrote: हिंदी / मराठी / ગુજરાતી* chip, a summary in **your** language that says what they *mean* (a haggle at ₹700 is shown as an offer of ₹700, never as agreement to ₹800) and never says "asked in English" |
| 19 | Draft a reply (e.g. `१५०० रुपये प्रति नग, २ आठवडे`), then change **Reply language** (Same as buyer / English / हिंदी / मराठी / ગુજરાતી) | The quote the buyer receives appears in **their** language (default *Same as buyer*) with the **English copy** underneath; both are highlighted and both are verified. **WhatsApp and Copy send the buyer-language text.** Roman-script Hinglish buyers get English (no Roman-script template) and unsupported languages say so |
| 24 | On **/sourcing**, after sending a brief with a **live artisan**, tap **Share link for another device** on her card | A link, a **Copy** button, an expiry time (2 hours) and a **QR code** (a small 37×37 one). On a second phone, scan it (or open the link): her desk opens with the brief read to her in Hindi, the budget both ways, and a banner saying the link can only read this one request and send one quote. The token disappears from the address bar at once. She replies and confirms; her **LIVE** card appears on your page within 2 s, **Accept** makes a receipt that says *voice-confirmed by the artisan*. Edit one character of the link and her desk says it is not valid |
| 23 | Open **🏛 Schemes** (or `/schemes`), switch हिंदी / मराठी / हरियाणवी / ગુજરાતી. Then **My Shop → My IDs**, tick *PM Vishwakarma*, save, confirm any quote | Five scheme cards, each ending with *"अपनी पात्रता की जाँच अपने स्थानीय कार्यालय में करें।"* (in your language), an official link that opens in a new tab, a *last checked* date and a **NOT OFFICIAL** banner. No eligibility is ever decided. The tick shows up as **"PM Vishwakarma (self-declared)"** on the quote sheet, on the buyer's thread card and on the order page, never as "verified". A small dismissible digital-payments tip appears after the confirmed quote and does not block anything |
| 22 | On **/sourcing** (after the table above) tick **Anju, Meera and Rukmini**, choose **Anju** as the *live artisan* and tap **Send brief** | Three cards. Meera and Rukmini answer one after another, each tagged **SIMULATED** (per-piece price **and** total, lead time vs your 15 January deadline in green, *Terms verified (4/4)*, a receipt ref). Anju's desk opens beside them with the brief summarised in Hindi and the budget stated both ways: reply `1300 rupees each, 10 days` by voice or Flow-app text and confirm; her **LIVE** card fills in within 2 s. *Cheapest* and *Fastest* appear only because two or more real quotes exist. **Accept** Meera: an order and receipt whose page says **SIMULATED**, not "voice-confirmed". **Reset demo** clears it |
| 21 | Open **/sourcing** (or the *🔎 Sourcing* badge) and tap **Hindi brief** | A *what I understood* card (Madhubani painting, 20 pieces, A3, ₹30,000, 15 January 2027, gift + wedding), then the 💰 question **"₹30,000 per piece, or total for 20 pieces?"**. Nothing is ranked until you answer. After *total* (₹1,500 per piece) the ranked table shows **Rukmini, Meera and Anju** (all 100%; Rukmini is first because the budget leaves the most room above her usual price, and a plain sentence says so in your language) with ✓/✗ reasons, a **SAMPLE DATA** label and self-declared ID badges; Pushpa (12 pieces a month) and the two Sikki artisans are under *Not a fit* with the reason. Switch the language to हिंदी / मराठी / ગુજરાતી to see it translated |
| 20 | Tap **Floor Guard (₹1500 min)** (it speaks `banarasi saree 1500 se kam nahi`, then quotes `banarasi saree 20 pieces 1200 rupees each 2 weeks`) | The floor is saved (spoken back: *"…₹1500 से कम नहीं बताऊँगा"*), then a **red ⚠️ card** appears and is **spoken**: *"सावधान! 1200 रुपये आपके तय किए न्यूनतम भाव 1500 रुपये से कम है… हाँ या नहीं बोलिए"*. Confirm stays locked. Say/tap **No, change the price** → Edit by Voice opens (`price 1600` clears it); **Yes, sell at ₹1200** unlocks it. Also try `never below 1600` as an **Edit by Voice**, or set a default in **My Shop → Never go below**. `minimum order 50 pieces` is *not* a floor |
| 17 | Type or say `3 साड़ी 40000 रुपये` (no "each" / "total") | A 💰 card asks **"₹40,000 per piece, or total for 3 sarees?"** with two big answers (tap, or say *"per piece"* / *"total"*). The Confirm button stays locked and "haan theek hai" does not bypass it. After you answer, the draft, spoken read-back (*"…प्रति पीस है… कुल राशि ऐप ने गिनकर निकाली है"*), verification and price check all update. Adding the cue yourself (`3 साड़ी हर पीस 40000`) skips the question |
| 15 | In **1. Buyer's English Message** tap **Buyer: Within 1 Week** (or **Buyer Deadline (1 Jan)**), then **🔊 Listen in My Language** | The summary gives the resolved date (*"आख़िरी तारीख: 17 दिसंबर 2026"*) and the **"Replying to buyer"** pill shows *needs within 1 week (by 17 December 2026)* |
| 16 | Reply by typing/dictating `1200 rupees per piece` (no lead time), then `1200 rupees per piece, 4 weeks`, then **Edit by Voice** `lead time 5 days kar do` | Blue *"Say your lead time so it can be checked"* → red **⛔ 21 days after the buyer's deadline** (also **spoken**: *"आपका माल 21 दिन देर से तैयार होगा"*) → green **✅ Meets the buyer's deadline, 2 days to spare**. Sending is never wrongly blocked, and the deadline survives a second buyer message |
| 12 | Scroll to **Recent Quotes** and tap any past quote | Shows only quotes created on **your device** (`X-Device-Id` scoped). Tapping one reloads it into the draft card to replay or **✏️ Edit by Voice** |

Also try a draft with no price (e.g. type `silk saree 2 weeks` in the manual box). A **"Double-check needed"** warning appears instead of guessing.

---

## 🧠 Why this exists

Artisans negotiating with overseas buyers risk a costly misquote: a wrong price, MOQ or lead time sent in English they cannot proofread. Vyapar-Voice's **verification gate** makes the artisan *hear* the exact numbers in their own language and explicitly confirm before anything can be sent.

## 🏗️ Architecture

```mermaid
flowchart LR
    A["🎙️ Artisan & Buyer<br/>9 Indian Languages + English"] -->|"Web Speech API / Venue Audio / Buyer Input"| B["Installable PWA<br/>Negotiate · Deals · My Shop"]
    B -->|"/api/translate-buyer · /api/draft · /api/edit · /api/transcribe"| C["FastAPI backend"]
    C --> E["Zero-Key Local Engine<br/>9-lang parser, Order Total, GST, glossary"]
    E --> G["English quote + Order Total +<br/>native-script summary & read-back"]
    C <--> H[("SQLite<br/>per-device deals, quotes & shop profile")]
    G --> B
    B -->|"/api/tts"| I["edge-tts<br/>9 Indian Neural Voices + en-IN"]
    I -->|"audio/mpeg"| B
    I -. "offline" .-> J["Browser speechSynthesis<br/>fallback"]
    B --> K{"Verification gate<br/>MOQ, Price & Order Total highlighted"}
    K -->|Confirm| L["Copy / WhatsApp / Quote Sheet PDF"]
```

| Layer | Tech | Notes |
|-------|------|-------|
| API | **FastAPI** | `/api/translate-buyer`, `/api/draft`, `/api/edit`, `/api/readback`, `/api/confirm`, `/api/deals`, `/api/history`, `/api/profile`, `/api/floors`, `/api/schemes`, `/api/brief`, `/api/match`, `/api/briefs/{id}/send`, `/api/briefs/{id}/threads`, `/api/threads/{id}/{quote,simulate,accept,decline}`, `/api/transcribe`, `/api/tts`, `/api/status` across 9 languages (`hi, mr, hr, gu, ta, te, bn, kn, ml`), scoped per `X-Device-Id`, with per-IP rate limiting (`120/min` TTS, `100/min` LLM/draft) |
| Storage | **SQLite** | Per-device persistent **Buyer Deals**, **Negotiation Turns**, **Draft History**, and **Shop Profile** (Shop Name, City, UPI ID, GSTIN, GST %) stored in `vyapar_data` |
| Understanding | **Zero-Key Pan-India Parser** | Handles spoken numbers (*do, das, be, pachas…*), native digits across 7 Indian scripts, scales (`सौ` to `करोड़`/`अरब`), trade jargon (`2 kodi`, `zari`), MOQ × Unit Price = **Order Total** (+ optional GST), with automatic fallback if optional live LLM/Whisper keys are unset or fail |
| Voice out | **edge-tts** Indian neural voices | `hi-IN-SwaraNeural` (HI/HR), `mr-IN-AarohiNeural` (MR), `gu-IN-DhwaniNeural` (GU), `ta-IN-PallaviNeural` (TA), `te-IN-ShrutiNeural` (TE), `bn-IN-TanishaaNeural` (BN), `kn-IN-SapnaNeural` (KN), `ml-IN-SobhanaNeural` (ML), `en-IN-NeerjaNeural` (EN); browser fallback if offline |
| Voice in | **Speak with Wispr Flow (app)** (hero default) + **Live Mic (`Auto \| Wispr Flow \| Browser`)** | Default: free **Wispr Flow desktop/phone app** dictating into the auto-focused `18px` field (zero API key needed; [docs/PHONE_FLOW.md](docs/PHONE_FLOW.md)). Optional live streaming: `/api/flow/token` (`300s` TTL, daily cap `200`, optional `X-Flow-Code`) → `client_ws` with silent Browser Web Speech fallback, plus `MediaRecorder` → `/api/transcribe` |
| Client | Installable Mobile **PWA** | 3-tab Trade Desk (*Negotiate*, *Deals & History*, *My Shop*), `390×844` mobile keyboard UX, primary reviewed languages (`hi, mr, hr, gu`) + collapsible *More languages (beta)*, `beforeinstallprompt` **Install App**, formal printable **Quote Sheet / PDF** (`@media print`) |

> ℹ️ **Zero-Key Hero Flow + Optional Venue Switch-On Kit:** Vyapar-Voice boots and runs end-to-end with zero external keys via **🎙️ Speak with Wispr Flow (app)** and Browser Web Speech. If `WISPR_FLOW_API_KEY` (`fl-...`) is later added in `.env` or **Render → Environment Variables**, live **Wispr Flow** WebSocket streaming unlocks without code changes (see [docs/FLOW_KEY_DAY_OF.md](docs/FLOW_KEY_DAY_OF.md) and [docs/WISPR_FLOW.md](docs/WISPR_FLOW.md)). Optional guards: `FLOW_TOKEN_DAILY_CAP` (default `200`/UTC day) and `FLOW_ACCESS_CODE` (`X-Flow-Code`).

### 🎙️ How Wispr Flow was used & Production roadmap

- **During this hackathon**: Vyapar-Voice's hero mode (**Speak with Wispr Flow (app)**) pairs the free **Wispr Flow desktop & mobile app** directly with our zero-key structured quote engine (robust to formatted symbols, commas, `@`, Hinglish, and Devanagari/Gujarati/Marathi punctuation) and 3-way verification gate. We also built and offline-tested the optional **Wispr Flow WebSocket API** integration (`/api/flow/token`, `/api/glossary`, `flow_asr.js`, `/flow-test`) ready to enable on venue key provisioning.
- **Production roadmap**: For broader telecom/feature-phone reach, regional ASR/TTS can also connect to **BHASHINI** (India's open speech stack) and **VoicERA**. The `engine.py` functions (`generate_b2b_draft`, `apply_voice_edit`, `translate_buyer_message`), `flow.py`, and `/api/tts` are the clean seams.

## 🧪 Automated Tests

```bash
make test                      # EVERYTHING CI runs: Python tests + Node tests + the dataset gate
make eval                      # the dataset gate alone: exits 1 if wrong-total or silent-guess on dataset/negotiation_gold.jsonl exceeds 2%
make eval-heldout              # the HELD-OUT set (dataset/heldout.jsonl): the same metrics, reported separately; prints "no rows" while it is empty
make eval-cases                # hand-labelled negotiation cases (evals/negotiation_cases.jsonl): informational per-tag scores
python3 -m unittest discover -s tests -v
node tests/test_flow_asr.js
node tests/test_call_flow.js
# or via Makefile:
make test
```

> 🧪 **Held-out evaluation (empty today, on purpose).** `dataset/negotiation_gold.jsonl` is synthetic and the parser was tuned against its phrasings, so its 0.0% is not an error rate on real speech. `dataset/heldout.jsonl` is where real measurements go: rows follow `dataset/heldout.schema.json`, **must be written by someone who did not tune the parser**, must not be copied from the synthetic set, and must never be used to tune the parser afterwards (if you look at its failures to fix the parser, those rows are burned: write fresh ones). `make eval-heldout` validates the rows (a row that breaks any of these rules stops the run, with line numbers) and then reports exactly the same metrics as `make eval`, separately. Until rows exist it says so ("no rows") and **no held-out number should be quoted**. See `dataset/README.md`.

**479 automated tests** (`tests/test_engine.py`, `tests/test_verify.py`, `tests/test_pricing.py`, `tests/test_confusables.py`, `tests/test_receipt.py`, `tests/test_flow.py`, `tests/test_pages.py`, `tests/test_api.py`):
- `tests/test_deadlines.py` (42): `1 Jan tak` in all 9 scripts, year inference, ambiguous dates that ask instead of guess (`kal`, `5 Dec`, `3/4`, `31 Feb`), vague/festival deadlines, urgency, lead-time-vs-deadline feasibility, buyer-reader deadline, 3-way date verification, receipt fingerprint.
- `tests/test_buyer_language.py` (36): the buyer's language is detected (en / hi-deva / hi-latn / mr / gu / other), haggling / accept / sample / question / inquiry are understood in English, Hindi, Hinglish, Marathi and Gujarati (`"दाम थोड़ा ज़्यादा है, 700 में हो जाएगा?"` = haggling at ₹700; `"ठीक है, पर दाम कम करो"` = haggling, not agreement; `"Mala 100 saadya havya aahet, kiti bhav lagel?"` = inquiry + price question), no "asked in English" for other languages, the Reply language setting, the buyer-language reply plus its English copy, and verification/highlights for both.
- `tests/test_sourcing_data.py` (16): the 6 fictional artisans (first name only, `sample: true`, no contact fields / photos / numbers anywhere in the file, self-declared ids, round plausible prices), the en/hi/mr/gu craft keywords, the reference-data loader (it survives the Docker volume at `/app/data`), and Madhubani / Sikki read back in every script.
- `tests/test_brief.py` (50): Hindi, English, Hinglish, Marathi and Gujarati briefs, numbers never borrowed across fields, the "per piece or total?" forced choice, deterministic ranking with reasons, capacity and deadline exclusion, "nothing invented", the SAMPLE DATA label always present, no contact fields, cross-device 404s, and a page that cannot be used for XSS.
- `tests/test_acceptance.py` (23): a buyer who says yes without the terms ("Ok sure, I will buy it"): a 28-phrase yes table and a 24-phrase not-a-yes table (conditions, doubts, refusals, questions, haggling), the deal's last *confirmed* quote restated to the artisan in their language and never guessed (unconfirmed, unanswered per-piece-or-total, below-floor and other-device quotes are ignored; a total stays a total), the no-quote message, all 9 language packs, and the whole flow through the API including the floor guard.
- `tests/test_share.py` (44) + `tests/test_qr.js`: single-thread share links: tampered, expired, wrong-thread and forged tokens, the two things a token may do and nothing else (route by route), rate limits, draft ownership, no leakage between devices, the unchanged same-browser path, and the dependency-free QR encoder (Reed-Solomon, BCH, golden matrices that were decoded with an independent decoder).
- `tests/test_heldout.py` (13): `dataset/heldout.jsonl` is empty and `make eval-heldout` prints "no rows" cleanly; a gate can never pass on zero rows; valid rows get exactly the synthetic set's metrics under a `HELD-OUT` banner; invalid rows (bad schema, an author who tuned the parser, rows copied from the synthetic set, duplicate ids, inconsistent gold) stop the run with line numbers; and the rule is written in both READMEs.
- `tests/test_release_docs.py` (7): the README's test count is the real count, every test file is listed here, `docs/KNOWN_LIMITATIONS.md` says what must be said (fake-server Flow tests, Gujarati pending review, synthetic data, sample data, no payments, self-declared ids, no accounts, the two unopened scheme links), the demo script keeps its sourcing beats and honesty lines, and the changelog covers every task.
- `tests/test_schemes.py` (16): every scheme has an official `.gov.in` link and `last_checked`, hi / mr / hr / gu / en text, no promises, no "verified", every caution ending with *Check eligibility with your local office*, the supplied facts present, GeM and the Artisan Card with no benefit claims, complete i18n tables (the scheme page and the sourcing page), no HTML writing and no eligibility logic in the code, My IDs stored per device and shown as *self-declared* on the match, the thread, the order page and the quote sheet, and a tip that never blocks.
- `tests/test_threads.py` (38): the thread lifecycle (send, simulate, live quote, accept, decline, question, reset), **a quote only after the artisan's confirm gate** (unconfirmed, no price, unanswered per-piece-or-total, below the floor, someone else's draft), simulated replies going through the real draft + verification pipeline (a failing verification means no quote), per-piece / total normalisation, deadline feasibility (green and red), cheapest / fastest tags only from data (ties, missing numbers, mixed currencies), cross-device isolation and 404s on every route, a database that refuses unknown statuses, hostile buyer text, the `postMessage` origin and frame checks, and SIMULATED receipts that never read as a voice confirmation.
- `tests/test_floor.py` (30): `"650 se kam nahi"` / `"never below 650"` in hi / hinglish / mr / gu / en (and what is *not* a floor: minimum order, plain quotes), the floor never read as a quantity, most-specific-floor and currency rules, lot totals, price-basis-first, accepting a buyer's counter below the floor, the explicit "sell anyway" (a lower price asks again), the 9-language spoken pack, storage per device and product (voice, `PUT /api/profile`, `/api/floors`), and the `409` / `400` server guards on confirm and order.
- `tests/test_price_basis.py` (42): the per-piece vs total cue lexicon in hi / hinglish / mr / gu / en, the `"एक पीस का दाम 800, आठ साड़ियां"` quantity bug, explicit read-back wording, the forced-choice question through `/api/resolve-choice` (twin question first, then basis), the locked send gate, the order guard, and the dataset gate (wrong-total / silent-guess <= 2%).
- `tests/test_buyer_deadline.py` (30): the buyer's deadline is understood (`by 1 January`, `within 1 week`, vague/festival/urgent), every reply is judged *fits / late by N days / you haven't said*, the verdict is spoken in all 9 languages, it survives later buyer messages in the same deal, verification is not confused by it, and the order records the gap.
- `tests/test_indic_numbers.py` (18): every Marathi/Gujarati number 1–99 round-trips through the real pipeline, fractions (`સવા`, `दीड`, `पावणे` …), fused hundreds, and whole spoken sentences.
- `tests/test_engine.py` (23): trade glossary conversions (`2 kodi → 40 pieces`, `zari`, `tana bana`), formatted Flow outputs (`"We can do 50 pieces at $15 each..."`, `"50 pcs @ 15 USD"`, Hinglish/Marathi/Gujarati), statement/counter/acceptance/explicit-MOQ wording (`"We can supply ..."` vs MOQ), slang & `[inaudible]` refusal, `"50"` vs `"15"` and `₹` vs `$` read-back survival, 9-language parsing, voice edits, Order Total + GST, and buyer translation.
- `tests/test_verify.py` (8): `extract_terms` & 3-way `verify_terms` (`"pachas piece pandrah dollar do hafte"` -> `50 / 15 USD / 14 days`, formatted Flow outputs verification, corrupted quantity/currency mismatch lock, Indian digits, `ek lakh`, `kodi`, `darjan`, `hazaar`, `hi/mr/hr/gu`, unmentioned lead time).
- `tests/test_confusables.py` (5): noisy-room confusable teen/ty twins (`13/30..19/90` in English + Indic words across `hi/mr/hr/gu`), strict single-question priority (`unit_price` before `quantity`), zero false triggers for `12/100/200`, `careful_mode=False`, and draft/verification update on forced choice.
- `tests/test_receipt.py` (4): canonical terms SHA-256 stability, tamper detection across quantity/price/currency/lead-time/total/product, one-way `device_id` hashing & IST timestamps, and XSS HTML escaping in receipt rendering.
- `tests/test_pricing.py` (4): per-device price sanity checks (3 prior quotes ~12 USD vs 1.2 USD -> `unusual`, INR vs USD flip -> `unusual`, cross-device privacy -> `no_history`, normal range -> `ok`).
- `tests/test_flow.py` (8): mocked `httpx` token broker tests (missing key, `300s` JWT success + org-key redaction, `500`/timeout handling, `FLOW_TOKEN_DAILY_CAP` UTC cap & rollover, constant-time `FLOW_ACCESS_CODE`), `/api/glossary` terms, plus offline fake-WebSocket `FlowASR` protocol, tunable `?flow_chunk=16000` & redacted log test (`tests/test_flow_asr.js`).
- `tests/test_pages.py` (9): hero Flow-app dictation markup & persistence, `390×844` mobile font/CSS & `docs/PHONE_FLOW.md`, `/demo` split-screen bridge, all 20 `/noise-test` Browser vs Flow-app prompts passing end-to-end, `/flow-test` + `docs/FLOW_KEY_DAY_OF.md` + `docs/WISPR_FLOW.md`, primary vs beta language honesty, `docs/DEMO_SCRIPT.md` + `docs/BACKUP_PLAN.md`, `carefulModeToggle` + `#confirmChoiceCard`, and Hands-Free Call Mode UI + `tests/test_call_flow.js` (transitions, half-duplex enforcement, 8s silence re-prompts, stop words, forced choice).
- `tests/test_api.py` (11, runs when `fastapi` is installed; skipped on host without `fastapi`): per-device history isolation, proxy-safe rate limiting, SQLite migration, `/api/orders` + `/order/{id}` 404/cross-device isolation, `/api/health`, `/api/flow/token` cap & `403` `X-Flow-Code` guard, `/api/glossary`, `/flow-test`, `/api/draft` `confirm_choices` + `/api/resolve-choice`, and `/api/orders/{id}/verify` + receipt tamper detection.

---

## 🏆 Finale Demo

- **Live Deployment:** https://vyapar-voice.onrender.com/
- **Demo Video:** https://youtu.be/vwILFdDneSI
- **Runbooks & Scripts:**
  - [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md) — 3-minute Finale stage script with exact timings, plus an optional 60-second sourcing segment
  - [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md) — what is *not* done or *not* proven (read this before quoting a number)
  - [docs/BACKUP_PLAN.md](docs/BACKUP_PLAN.md) — Offline Docker, mobile hotspot, and stage fallback matrix
  - [docs/PHONE_FLOW.md](docs/PHONE_FLOW.md) — iPhone & Android Wispr Flow keyboard + PWA setup
  - [docs/FLOW_KEY_DAY_OF.md](docs/FLOW_KEY_DAY_OF.md) — 10-minute venue switch-on kit if a Flow API key is provisioned
- **Interactive Pages:**
  - `/` — Artisan Voice Trade Desk (**Speak with Wispr Flow (app)** hero mode, **Careful mode** forced-choice 15/50 twin confirmation, **Start Call** hands-free voice loop with big status ring, primary/beta language selector, 3-way Terms Verified gate, Price Sanity Check)
  - `/demo` — Two-sided split-screen live demo (English Buyer WhatsApp chat <-> Artisan Trade Desk via `postMessage`)
  - `/noise-test` — 20-prompt **(A) Browser mic live** vs **(B) Flow app dictation** noise harness across `quiet` / `medium` / `loud` (with **(C) Flow API** cleanly showing `not run – no key` when unconfigured, plus CSV export)
  - `/flow-test` — Wispr Flow WebSocket debug console (friendly no-key status, runtime-tunable chunk size & timeouts via URL/UI/`localStorage`, redacted frame log + Copy Log)
  - `/order/<uuid>` — Server-rendered proforma order confirmation with IST voice-confirmation receipt stamp, terms SHA-256 fingerprint, WhatsApp share link & `GET /api/orders/<uuid>/verify`

### Local Docker Boot & Hotspot Tips

```bash
make demo
# or directly:
DEMO_MODE=true docker compose up --build
```

- **Phone Hotspot Tip:** College/hackathon hall Wi-Fi sometimes blocks `edge-tts` or Chrome Web Speech upstream endpoints. Tethering via a phone hotspot enables Indian neural voices (`edge-tts`) and live Web Speech; if internet drops completely, the PWA service worker (`sw.js` `vyapar-voice-shell-v17`) serves cached pages and speaks via browser `speechSynthesis` fallback (indicated in the top-right status badge via `/api/health`).
- **`SHARE_SECRET`** (optional): the secret that signs share links. Unset, a random one is generated once and stored in the database (on a disposable disk a redeploy then invalidates links); change it to revoke every link. **`PUBLIC_BASE_URL`** (optional, e.g. `https://vyapar-voice.onrender.com`) sets the host inside the link; **`RATE_LIMIT_SHARE`** (default 30 per minute) throttles creating and using links.
- **`DEMO_MODE=true`:** Raises per-IP rate limits for back-to-back judge testing without disabling any safety or verification gate.

### Screenshot Placeholders (Finale Views)

| `/demo` Split-Screen | `/noise-test` Harness | `/order/<id>` Proforma |
|---|---|---|
| `[Screenshot placeholder: /demo buyer + artisan split view]` | `[Screenshot placeholder: /noise-test 20-prompt results]` | `[Screenshot placeholder: /order/<uuid> print proforma]` |

### Honest Limits

- **Marathi / Gujarati speech:** the app asks Chrome for `mr-IN` / `gu-IN`; how well it *hears* depends on Chrome's speech service (needs internet). What happens *after* Chrome returns text is covered by tests, but accuracy on real noisy audio has not been measured. If it mishears, the verification gate and read-back are there to catch it.
- **Deadlines:** exact dates, `kal/parso`, weekdays, `end of month` are resolved; `next week` and festivals (Diwali, Eid …) are kept as text and flagged for confirmation because they have no single date. Vague phrases are parsed for Hindi/Marathi/Gujarati/English only. Year defaults to the next occurrence of the day-month (set `VYAPAR_TODAY=YYYY-MM-DD` to pin "today" when rehearsing).
- **Price basis (per piece vs. total):** `"3 sarees 40000"` with no "each/total" is no longer assumed: the app asks *"₹40,000 per piece, or total for 3 sarees?"* and locks sending until it is answered. On the synthetic set that is 0.0% wrong-total and 0.0% silent-guess, which says the lexicon covers those phrasings, **not** that real speech is solved: see the held-out set below.

- **Zero-key default vs optional Flow API:** By default on Render and Docker, **Speak with Wispr Flow (app)** uses the free Wispr Flow app keyboard/hotkey directly (no API key needed), and live browser mic uses Chrome Web Speech API; optional `WISPR_FLOW_API_KEY` streaming (`client_ws`) stays ready in `flow.py` / `flow_asr.js` when provisioned.
- **Language review:** Primary languages (**Hindi, Marathi, Haryanvi-aware Hindi, Gujarati**) are front-and-center; **Tamil, Telugu, Bengali, Kannada, and Malayalam** live under **"More languages (beta)"** with a visible *"templates pending native review"* label (`CHANGES.md` tracks all newly added strings).
- **Single-node SQLite:** Per-device state (`X-Device-Id`) lives in local SQLite (`vyapar_data` Docker volume).

## 🗂️ Project layout

```
vyapar-voice/
├── docker-compose.yml        # one service + SQLite volume (supports DEMO_MODE & optional Flow env)
├── Dockerfile
├── Makefile                  # make demo / make test / make health
├── requirements.txt
├── CHANGES.md                # phase-by-phase changelog & native review list
├── LICENSE                   # MIT License
├── app/
│   ├── languages.py          # 9 Indian language packs, native tokens & neural voice map
│   ├── confusables.py        # Confusable number twin detection (13/30..19/90) + forced-choice helpers
│   ├── (data/schemes.json)    # the scheme passport: static, sourced, non-authoritative, hi/mr/hr/gu/en
│   ├── share.py              # Single-thread share links: HMAC-signed 2-hour token for ONE thread
│   ├── threads.py            # Sourcing threads: quote normalisation (per piece AND total), cheapest/fastest tags, simulated-reply scripts
│   ├── brief.py              # Sourcing: read a buyer brief, rank the SAMPLE artisans with reasons
│   ├── refdata.py            # Loads data/*.json (also from /app/reference_data in Docker)
│   ├── floor.py              # Floor price guard: "650 se kam nahi" parser, per-product floor rules, 9-language spoken pack
│   ├── confusables_data.json # English & Indic twin word pairs (Indic table marked 'needs native review')
│   ├── receipt.py            # Canonical terms SHA-256 fingerprint, device hash, IST receipt stamp
│   ├── flow.py               # Wispr Flow client-token broker (/api/flow/token, daily cap & code guard) & /api/glossary
│   ├── engine.py             # Zero-Key parser, statement/counter/MOQ wording, Order Total & optional LLM fallback
│   ├── verify.py             # 3-way term verification (spoken vs English draft vs native readback)
│   ├── pricing.py            # Per-device historical price sanity check
│   └── main.py               # FastAPI routes (/api/health, /api/floors, /api/resolve-choice, /api/orders/{id}/verify, /order/{id}, /demo, /noise-test, /flow-test)
├── docs/                     # DEMO_SCRIPT.md, KNOWN_LIMITATIONS.md, BACKUP_PLAN.md, PHONE_FLOW.md, FLOW_KEY_DAY_OF.md, WISPR_FLOW.md, NOISE_TEST.md, GIF & screenshots
├── static/                   # PWA: index.html, call_flow.js, flow_asr.js, flow-test.html, demo.html, noise-test.html, noise_prompts.json, sw.js
└── tests/                    # 72 Python unittest cases + pure Node suites (test_flow_asr.js, test_call_flow.js)
```

> 🗣️ **Language review note:** Hindi, Marathi, and Haryanvi-aware Hindi read-back templates were authored and reviewed by the team (with Haryanvi-aware Hindi using `hi-IN` recognition and `hi-IN-SwaraNeural` TTS); Gujarati, Tamil, Telugu, Bengali, Kannada, and Malayalam templates provide pan-India prototype coverage with verified neural voices and should be reviewed by native speakers before production rollout.

## 🩺 Troubleshooting

- **`localhost:8000` shows a different app / error:** something else already uses port 8000. Stop that service or change `"8000:8000"` in `docker-compose.yml`.
- **No neural voice, only a robotic one:** `edge-tts` needs internet. Offline, the app deliberately falls back to the browser's built-in voice.
- **Neural voice missing on a restricted network** (office/college Wi-Fi or a VPN that intercepts HTTPS): `edge-tts` can't reach its speech service there, so the app falls back to the browser's built-in voice. Try a home network or phone hotspot to hear the Indian neural voices.
- **Mic button does nothing:** use Chrome, allow microphone access, and open the app via `localhost` or HTTPS. Quick Test buttons work without any mic.
- **Install as an app (PWA):** requires `localhost` or HTTPS. Use Chrome's *Install* icon in the address bar.
