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
| 9 | Tap **Trade Jargon (2 Kodi Zari)** (or type `Banarasi saree zari tana bana 2 kodi 1500 rupees three weeks`) | Trade jargon is converted and a green badge above the English draft shows e.g. **Trade Glossary: 2 kodi → 40 pieces • zari → metallic zari thread**. Also understood: `darjan` (×12), `peti`, `gaj`, `thaan`, `tana bana` |
| 10 | Tap **Unclear Slang Test** (or type gibberish like `arre bhai woh wala maal chahiye`) | **No made-up quote.** The app asks, spoken in the selected language (Hindi: *"मुझे आपका पूरा संदेश समझ नहीं आया…"*), for product, quantity and price again. An existing draft is kept untouched |
| 11 | Switch to **MR**, **HR**, or **GU**, then tap **Trade Jargon** | Same quote, read back in Marathi (*"मी तुमच्या ग्राहकासाठी हा संदेश तयार केला आहे…"*), Haryanvi-aware Hindi (*"मैंनैं थारे ग्राहक खातर यो संदेश बणाया सै…"*), or Gujarati (*"તમારા ગ્રાહક માટે સંદેશ તૈયાર છે…"*). The written quote stays in English |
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
| API | **FastAPI** | `/api/translate-buyer`, `/api/draft`, `/api/edit`, `/api/readback`, `/api/confirm`, `/api/deals`, `/api/history`, `/api/profile`, `/api/transcribe`, `/api/tts`, `/api/status` across 9 languages (`hi, mr, hr, gu, ta, te, bn, kn, ml`), scoped per `X-Device-Id`, with per-IP rate limiting (`120/min` TTS, `100/min` LLM/draft) |
| Storage | **SQLite** | Per-device persistent **Buyer Deals**, **Negotiation Turns**, **Draft History**, and **Shop Profile** (Shop Name, City, UPI ID, GSTIN, GST %) stored in `vyapar_data` |
| Understanding | **Zero-Key Pan-India Parser** | Handles spoken numbers (*do, das, be, pachas…*), native digits across 7 Indian scripts, scales (`सौ` to `करोड़`/`अरब`), trade jargon (`2 kodi`, `zari`), MOQ × Unit Price = **Order Total** (+ optional GST), with automatic fallback if optional live LLM/Whisper keys are unset or fail |
| Voice out | **edge-tts** Indian neural voices | `hi-IN-SwaraNeural` (HI/HR), `mr-IN-AarohiNeural` (MR), `gu-IN-DhwaniNeural` (GU), `ta-IN-PallaviNeural` (TA), `te-IN-ShrutiNeural` (TE), `bn-IN-TanishaaNeural` (BN), `kn-IN-SapnaNeural` (KN), `ml-IN-SobhanaNeural` (ML), `en-IN-NeerjaNeural` (EN); browser fallback if offline |
| Voice in | **Wispr Flow WebSocket ASR (`Auto \| Wispr Flow \| Browser`)** + Desktop Dictation | Primary: client-side JWT via `/api/flow/token` → `wss://platform-api.wisprflow.ai/api/v1/dash/client_ws` (16 kHz mono WAV chunks, trade `dictionary_context`, 2s auth / 6s commit timeouts). Silent fallback to Browser Web Speech API (`hi-IN`…`ml-IN`), plus **Dictate with the Wispr Flow app** (desktop shortcut) and `MediaRecorder` → `/api/transcribe` |
| Client | Installable Mobile **PWA** | 3-tab Trade Desk (*Negotiate*, *Deals & History*, *My Shop*), `beforeinstallprompt` **Install App**, formal printable **Quote Sheet / PDF** (`@media print`) |

> ℹ️ **Zero-Key default with Wispr Flow primary speech engine:** Set `WISPR_FLOW_API_KEY` (`fl-...`, optional `WISPR_FLOW_BASE`) in `.env` or **Render → Environment Variables** to enable live **Wispr Flow** streaming (`Auto` uses Flow when configured and falls back silently to Browser Web Speech if unavailable; see [docs/WISPR_FLOW.md](docs/WISPR_FLOW.md)). `https://vyapar-voice.onrender.com/` boots cleanly with zero keys when unset.

### 🎙️ How Wispr Flow was used & Production roadmap

- **During this hackathon**: Vyapar-Voice integrates the official **Wispr Flow WebSocket API** (`client_ws` with backend JWT token broker at `/api/flow/token` and Indian craft `dictionary_context` at `/api/glossary`) as its primary speech engine (`Auto | Wispr Flow | Browser`), alongside **Dictate with the Wispr Flow app** desktop shortcut mode, while keeping `docker compose up` working with **zero API keys** via silent browser Web Speech fallback.
- **Production roadmap**: For broader telecom/feature-phone reach, regional ASR/TTS can also connect to **BHASHINI** (India's open speech stack) and **VoicERA**. The `engine.py` functions (`generate_b2b_draft`, `apply_voice_edit`, `translate_buyer_message`), `flow.py`, and `/api/tts` are the clean seams.

## 🧪 Automated Tests

```bash
python3 -m unittest discover -s tests -v
# or via Makefile:
make test
```

**50 automated tests** (`tests/test_engine.py`, `tests/test_verify.py`, `tests/test_pricing.py`, `tests/test_flow.py`, `tests/test_pages.py`, `tests/test_api.py`):
- `tests/test_engine.py` (21): trade glossary conversions (`2 kodi → 40 pieces`, `zari`, `tana bana`), slang & `[inaudible]` refusal, double-check warnings, `"50"` vs `"15"` and `₹` vs `$` read-back survival, 9-language parsing, voice edits, Order Total + GST, and buyer translation.
- `tests/test_verify.py` (7): `extract_terms` & 3-way `verify_terms` (`"pachas piece pandrah dollar do hafte"` -> `50 / 15 USD / 14 days`, corrupted quantity/currency mismatch lock, Indian digits, `ek lakh`, `kodi`, `darjan`, `hazaar`, `hi/mr/hr/gu`, unmentioned lead time).
- `tests/test_pricing.py` (4): per-device price sanity checks (3 prior quotes ~12 USD vs 1.2 USD -> `unusual`, INR vs USD flip -> `unusual`, cross-device privacy -> `no_history`, normal range -> `ok`).
- `tests/test_flow.py` (6): mocked `httpx` token broker tests (missing key, JWT success + org-key redaction, 500/timeout handling), `/api/glossary` terms, plus offline fake-WebSocket `FlowASR` protocol & equal-chunk WAV test (`tests/test_flow_asr.js`).
- `tests/test_pages.py` (4): Flow engine selector (`Auto | Wispr Flow | Browser`) & desktop dictation markup, `/demo` split-screen bridge, all 20 `/noise-test` A/B prompts passing end-to-end, and `/flow-test` + `docs/WISPR_FLOW.md`.
- `tests/test_api.py` (8, runs when `fastapi` is installed): per-device history isolation, proxy-safe rate limiting, SQLite migration, `/api/orders` + `/order/{id}` 404/cross-device isolation, `/api/health` (`flow.configured`), `/api/flow/token` + `/api/glossary`, `/flow-test`.

---

## 🏆 Finale Demo

- **Live Deployment:** https://vyapar-voice.onrender.com/
- **Demo Video:** https://youtu.be/vwILFdDneSI
- **Interactive Pages:**
  - `/` — Artisan Voice Trade Desk (`Auto | Wispr Flow | Browser` speech engine selector, **Dictate with the Wispr Flow app**, 3-way Terms Verified gate, Price Sanity Check)
  - `/demo` — Two-sided split-screen live demo (English Buyer WhatsApp chat <-> Artisan Trade Desk via `postMessage`)
  - `/noise-test` — 20-prompt parallel **Flow vs Browser** A/B noise robustness harness (`quiet` / `medium` / `loud` + dual-engine CSV export)
  - `/flow-test` — Wispr Flow WebSocket debug console (token status, WS state, 0.5s WAV chunks, partial/final, `detected_language`, latency)
  - `/order/<uuid>` — Server-rendered, print-friendly one-page proforma order confirmation + WhatsApp share link

### Local Docker Boot & Hotspot Tips

```bash
make demo
# or directly:
DEMO_MODE=true docker compose up --build
```

- **Phone Hotspot Tip:** College/hackathon hall Wi-Fi sometimes blocks `edge-tts` or Chrome Web Speech upstream endpoints. Tethering via a phone hotspot enables Indian neural voices (`edge-tts`) and live Web Speech; if internet drops completely, the PWA service worker serves cached pages and speaks via the browser's built-in `speechSynthesis` fallback (indicated in the top-right status badge via `/api/health`).
- **`DEMO_MODE=true`:** Raises per-IP rate limits for back-to-back judge testing without disabling any safety or verification gate.

### 90-Second Finale Demo Script

1. **0:00–0:20 — Buyer Inquiry (`/demo`):** Open `http://localhost:8000/demo`. Tap **1. Inquiry** on the left Buyer WhatsApp panel; the artisan panel on the right speaks the inquiry aloud in Hindi.
2. **0:20–0:40 — Speak or Dictate with Wispr Flow:** Switch to **Dictate with Wispr Flow / type** (or tap the mic) and enter *"pachas piece pandrah dollar do hafte"*. Show the yellow-highlighted English draft (`50 pieces`, `$15`, `2 weeks`, `$750` total), the green **`✓ 4 of 4 terms match`** badge + collapsible comparison table, and the Hindi audio read-back.
3. **0:40–1:00 — Price Sanity Guard:** Switch to a repeat quote at `1.2 dollars` vs 3 confirmed `12 dollar` quotes; show the amber **Unusual Price** card and spoken native question requiring explicit artisan confirmation before Copy/WhatsApp unlocks.
4. **1:00–1:20 — Confirm & Proforma Order:** Tap **Confirm** (`Haan, Theek Hai`) -> reply appears on the Buyer WhatsApp chat -> tap **3. Accept** on the Buyer panel -> open the generated **`/order/<id>`** proforma PDF-ready confirmation & WhatsApp share link.
5. **1:20–1:30 — Noise Evidence (`/noise-test`):** Show `/noise-test` (`20/20` baseline across `hi/mr/hr/gu`, noise-tier selector, CSV export) and `/api/health`.

### Screenshot Placeholders (Finale Views)

| `/demo` Split-Screen | `/noise-test` Harness | `/order/<id>` Proforma |
|---|---|---|
| `[Screenshot placeholder: /demo buyer + artisan split view]` | `[Screenshot placeholder: /noise-test 20-prompt results]` | `[Screenshot placeholder: /order/<uuid> print proforma]` |

### Honest Limits

- **Speech recognition:** In `Auto` / `Wispr Flow` mode, audio streams over WebSocket to Wispr Flow (`WISPR_FLOW_API_KEY` required on backend; see [docs/WISPR_FLOW.md](docs/WISPR_FLOW.md) for privacy & setup). When no key is configured or Flow times out, Vyapar-Voice falls back silently to Chrome's Web Speech API; **Dictate with the Wispr Flow app** uses your OS shortcut directly without Flow API calls.
- **Language review:** Hindi templates are team-reviewed; new Gujarati, Marathi, Haryanvi-aware Hindi, and pan-India verification/price-check warning strings are marked **"needs native review"** in `CHANGES.md`.
- **Single-node SQLite:** Per-device state (`X-Device-Id`) lives in local SQLite (`vyapar_data` Docker volume).

## 🗂️ Project layout

```
vyapar-voice/
├── docker-compose.yml        # one service + SQLite volume (supports DEMO_MODE)
├── Dockerfile
├── Makefile                  # make demo / make test / make health
├── requirements.txt
├── CHANGES.md                # phase-by-phase changelog & native review list
├── LICENSE                   # MIT License
├── app/
│   ├── languages.py          # 9 Indian language packs, native tokens & neural voice map
│   ├── flow.py               # Wispr Flow client-token broker (/api/flow/token) & /api/glossary
│   ├── engine.py             # Zero-Key parser, Order Total, buyer reader & optional ASR/LLM fallback
│   ├── verify.py             # 3-way term verification (spoken vs English draft vs native readback)
│   ├── pricing.py            # Per-device historical price sanity check
│   └── main.py               # FastAPI routes (/api/health, /api/flow/token, /api/orders, /order/{id}, /demo, /noise-test, /flow-test)
├── docs/                     # WISPR_FLOW.md, NOISE_TEST.md protocol, walkthrough GIF and screenshots
├── static/                   # PWA: index.html, flow_asr.js, flow-test.html, demo.html, noise-test.html, noise_prompts.json, sw.js
└── tests/                    # 50 unit, protocol & API tests (unittest + Node)
```

> 🗣️ **Language review note:** Hindi, Marathi, and Haryanvi-aware Hindi read-back templates were authored and reviewed by the team (with Haryanvi-aware Hindi using `hi-IN` recognition and `hi-IN-SwaraNeural` TTS); Gujarati, Tamil, Telugu, Bengali, Kannada, and Malayalam templates provide pan-India prototype coverage with verified neural voices and should be reviewed by native speakers before production rollout.

## 🩺 Troubleshooting

- **`localhost:8000` shows a different app / error:** something else already uses port 8000. Stop that service or change `"8000:8000"` in `docker-compose.yml`.
- **No neural voice, only a robotic one:** `edge-tts` needs internet. Offline, the app deliberately falls back to the browser's built-in voice.
- **Neural voice missing on a restricted network** (office/college Wi-Fi or a VPN that intercepts HTTPS): `edge-tts` can't reach its speech service there, so the app falls back to the browser's built-in voice. Try a home network or phone hotspot to hear the Indian neural voices.
- **Mic button does nothing:** use Chrome, allow microphone access, and open the app via `localhost` or HTTPS. Quick Test buttons work without any mic.
- **Install as an app (PWA):** requires `localhost` or HTTPS. Use Chrome's *Install* icon in the address bar.
