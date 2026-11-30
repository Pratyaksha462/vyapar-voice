# 🎙️ Vyapar-Voice

**A voice-in, voice-out B2B assistant that lets low-literacy Indian artisans speak in Hindi, Tamil or Gujarati and send a polished English quote to global buyers, after hearing every price and deadline read back in their own language.**

Built for the **Scaler x Wispr Flow** hackathon. Installable PWA · Mobile-first · **Works with zero API keys.**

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
| 0 | Pick your language with the 3 pills at the top: **हिंदी (HI) · தமிழ் (TA) · ગુજરાતી (GU)** | Mic language, read-back text, replay button and spoken voice all switch. If a draft is already on screen, its read-back is re-written and spoken in the new language. Your choice is remembered |
| 0b | In **1. Buyer's English Message**, tap **US Boutique Inquiry**, **Urgent Sample Request**, or **Counter-Offer** (or paste any buyer reply), then reply with only a price like *"12 dollars, 2 weeks"* or *"हाँ मंज़ूर है"* | Summarizes the buyer's inquiry, counter-offer, or confirmation aloud in your language, shows an active **Replying to buyer** context pill (carrying over product & MOQ), and logs every turn in the **Negotiation Conversation** thread |
| 1 | Tap **Silk Weave Quote** (Quick Test, no mic needed) | A B2B English quote with **MOQ 50 pieces, $10, 2 weeks** highlighted in yellow, and a Hindi read-back spoken by a natural Indian neural voice |
| 2 | Tap **Banarasi Saree (₹)** | Same flow in rupees: **100 pieces, ₹1500, 10 days**, read back as "1500 रुपये" |
| 3 | Tap **🔊 हिंदी में सुनें** and **🔊 Listen in English (IN)** | Hindi summary (Swara) and the written English quote (Neerja) |
| 4 | Click into the English text and change a number, then tap **Listen in English** | The voice reads *your edited* text, and Copy/WhatsApp use it too |
| 5 | Tap **Simulate Loud Loom** | Mic turns amber, noise bar spikes, and a Hindi spoken warning: "बहुत शोर है…" |
| 6 | Tap **✅ Haan, Theek Hai (Confirm)** | **WhatsApp share gate unlocks**: *Copy Reply* and *Send on WhatsApp* only appear **after** verification |
| 7 | 🎤 *(mic needed)* Tap **Edit by Voice** and say *"price 12 dollars kar do"* | New draft with **$12**, other fields preserved, read back again |
| 8 | 🎤 *(mic needed)* Tap the big mic and speak Hindi/Hinglish (even with pauses, e.g. *"सिल्क साड़ी 25 है और उसका रेट 25000 है"*) | Live interim + final transcript streams on screen; auto-submits after a 3.5s pause (or tap the mic to send immediately) → draft → Hindi read-back; say *"haan, theek hai"* to confirm |
| 9 | Tap **Trade Jargon (2 Kodi Zari)** (or type `Banarasi saree zari tana bana 2 kodi 20 dollars three weeks`) | Trade jargon is converted and a green badge above the English draft shows e.g. **Trade Glossary: 2 kodi → 40 pieces • zari → metallic zari thread**. Also understood: `darjan` (×12), `peti`, `gaj`, `thaan`, `tana bana` |
| 10 | Tap **Unclear Slang Test** (or type gibberish like `arre bhai woh wala maal chahiye`) | **No made-up quote.** The app asks, spoken in the selected language (Hindi: *"मुझे आपका पूरा संदेश समझ नहीं आया…"*), for product, quantity and price again. An existing draft is kept untouched |
| 11 | Switch to **TA** or **GU**, then tap **Trade Jargon** | Same quote, read back in Tamil (*"உங்கள் வாடிக்கையாளருக்கான செய்தி தயார்…"*) or Gujarati (*"તમારા ગ્રાહક માટે સંદેશ તૈયાર છે…"*). The written quote stays in English |
| 12 | Scroll to **Recent Quotes** and tap any past quote | It reloads into the draft card (in the language it was made in) and scrolls into view. Tap **🔊 Replay**, or **✏️ Edit by Voice** and say *"Change quantity to 100 pieces"* for a repeat buyer. Re-confirm before sending |

Also try a draft with no price (e.g. type `silk saree 2 weeks` in the manual box). A **"Double-check needed"** warning appears instead of guessing.

---

## 🧠 Why this exists

Artisans negotiating with overseas buyers risk a costly misquote: a wrong price, MOQ or lead time sent in English they cannot proofread. Vyapar-Voice's **verification gate** makes the artisan *hear* the exact numbers in their own language and explicitly confirm before anything can be sent.

## 🏗️ Architecture

```mermaid
flowchart LR
    A[🎙️ Artisan speaks<br/>Hindi / Tamil / Gujarati] -->|Web Speech API| B[PWA frontend<br/>static/ vanilla JS]
    B -->|/api/draft · /api/edit · /api/readback  (lang=hi|ta|gu)| C[FastAPI backend]
    C --> D{OPENAI_API_KEY set?}
    D -- No (default) --> E[Zero-Key Local Parser<br/>regex entities: product, MOQ,<br/>price ₹/$, lead time]
    D -- Yes (optional) --> F[OpenAI Live Mode<br/>gpt-4o-mini]
    F -. error / timeout .-> E
    E --> G[English quote +<br/>native-script read-back<br/>(Devanagari / Tamil / Gujarati)]
    F --> G
    C <--> H[(SQLite<br/>draft history)]
    G --> B
    B -->|/api/tts| I[edge-tts<br/>hi-IN-SwaraNeural · ta-IN-PallaviNeural<br/>gu-IN-DhwaniNeural · en-IN-NeerjaNeural]
    I -->|audio/mpeg| B
    I -. offline .-> J[Browser speechSynthesis<br/>fallback]
    B --> K{Verification gate<br/>numbers highlighted}
    K -->|Confirm| L[Copy / WhatsApp share]
```

| Layer | Tech | Notes |
|-------|------|-------|
| API | **FastAPI** | `/api/translate-buyer`, `/api/draft`, `/api/edit`, `/api/readback`, `/api/confirm`, `/api/history` (last 8 quotes, with entities so they can be reloaded), `/api/tts`, `/api/status` (optional `lang`: `hi` default, `ta`, `gu`) |
| Storage | **SQLite** | Every draft/edit/confirmation is logged in a Docker volume (`vyapar_data`) |
| Understanding | **Zero-Key Local Parser** | Handles spoken numbers (*do, das, pachas…*), native digits & Indian commas (`25,000`), implicit rate/quantity phrasing (`रेट`, `कीमत`, `दाम`, `भाव`), ₹/$ pricing, MOQ, lead times and trade jargon, with no network or key needed. Devanagari/Tamil/Gujarati script input is parsed via native-script vocabulary maps alongside Hinglish/Tanglish |
| Voice out | **edge-tts** Indian neural voices | Hindi `hi-IN-SwaraNeural`, Tamil `ta-IN-PallaviNeural`, Gujarati `gu-IN-DhwaniNeural`, English `en-IN-NeerjaNeural`; auto-falls back to the browser's voice if offline |
| Voice in | Browser **Web Speech API** (`hi-IN` / `ta-IN` / `gu-IN`, follows the language pills) | Continuous listening with live interim transcript, 3.5s silence auto-submit timer, zero keys, plus live ambient-noise meter (Web Audio) |
| Optional LLM | **OpenAI Live Mode** | Set `OPENAI_API_KEY` (see `.env.example`); silently falls back to the local engine on any error |
| Client | Mobile-first **PWA** | Manifest + service worker, 44px+ tap targets, no build step |

### 🛣️ Production roadmap (not wired into this prototype)

For real-world rollout, speech recognition, translation and speech output would move from browser/cloud services to India's open language stack: **BHASHINI** (ASR / translation / TTS for Indian languages) with **VoicERA** as the production fallback layer. The goal is broader regional-language coverage, devices whose browsers lack the Web Speech API, and keeping artisan voice data in India. The `engine.py` functions (`generate_b2b_draft`, `apply_voice_edit`) and the `/api/tts` endpoint are the seams where these providers would plug in.

## 🔑 Optional: OpenAI Live Mode

```bash
cp .env.example .env        # then paste your key after OPENAI_API_KEY=
docker compose up --build
```

The header badge switches from *"Running Local Zero-Key Engine"* to *"Live LLM Mode (OpenAI)"*. `.env` is git-ignored.

## 🗂️ Project layout

```
vyapar-voice/
├── docker-compose.yml     # one service + SQLite volume
├── Dockerfile
├── requirements.txt
├── app/
│   ├── engine.py          # Zero-Key parser + optional OpenAI client
│   └── main.py            # FastAPI routes, SQLite, /api/tts
└── static/                # PWA: index.html, styles.css, app.js, manifest.json, sw.js, icons/
```

> 🗣️ **Language note:** the Hindi, Tamil and Gujarati read-back templates were written for this prototype and should be reviewed by native speakers before real-world use.

## 🩺 Troubleshooting

- **`localhost:8000` shows a different app / error:** something else already uses port 8000. Stop that service or change `"8000:8000"` in `docker-compose.yml`.
- **No neural voice, only a robotic one:** `edge-tts` needs internet. Offline, the app deliberately falls back to the browser's built-in voice.
- **Neural voice missing on a restricted network** (office/college Wi-Fi or a VPN that intercepts HTTPS): `edge-tts` can't reach its speech service there, so the app falls back to the browser's built-in voice. Try a home network or phone hotspot to hear the Indian neural voices.
- **Mic button does nothing:** use Chrome, allow microphone access, and open the app via `localhost` or HTTPS. Quick Test buttons work without any mic.
- **Install as an app (PWA):** requires `localhost` or HTTPS. Use Chrome's *Install* icon in the address bar.
