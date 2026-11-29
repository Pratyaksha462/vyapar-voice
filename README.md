# 🎙️ Vyapar-Voice

**A voice-in, voice-out B2B assistant that lets low-literacy Indian artisans speak in Hindi/Hinglish and send a polished English quote to global buyers, after hearing every price and deadline read back in Hindi.**

Built for the **Scaler x Wispr Flow** hackathon. Installable PWA · Mobile-first · **Works with zero API keys.**

---

## 🚀 Quick Start (3 steps, **no secret keys required**)

```bash
git clone https://github.com/<your-username>/vyapar-voice.git   # 1. clone
cd vyapar-voice
docker compose up --build                                       # 2. run
# 3. open http://localhost:8000
```

> ✅ **No API keys, accounts, or `.env` file needed.** The app ships with a built-in Zero-Key Local Engine.
> Port 8000 busy? Run `HOST_PORT=8080 docker compose up --build` and open `http://localhost:8080`.

---

## ⏱️ Test every feature in 30 seconds

Use **Chrome** (the mic uses the browser's Web Speech API). No microphone? Steps 1-5 need none.

| # | Do this | You should see / hear |
|---|---------|------------------------|
| 1 | Tap **Silk Weave Quote** (Quick Test, no mic needed) | A B2B English quote with **MOQ 50 pieces, $10, 2 weeks** highlighted in yellow, and a Hindi read-back spoken by a natural Indian neural voice |
| 2 | Tap **Banarasi Saree (₹)** | Same flow in rupees: **100 pieces, ₹1500, 10 days**, read back as "1500 रुपये" |
| 3 | Tap **🔊 हिंदी में सुनें** and **🔊 Listen in English (IN)** | Hindi summary (Swara) and the written English quote (Neerja) |
| 4 | Click into the English text and change a number, then tap **Listen in English** | The voice reads *your edited* text, and Copy/WhatsApp use it too |
| 5 | Tap **Simulate Loud Loom** | Mic turns amber, noise bar spikes, and a Hindi spoken warning: "बहुत शोर है…" |
| 6 | Tap **✅ Haan, Theek Hai (Confirm)** | **WhatsApp share gate unlocks**: *Copy Reply* and *Send on WhatsApp* only appear **after** verification |
| 7 | 🎤 *(mic needed)* Tap **Edit by Voice** and say *"price 12 dollars kar do"* | New draft with **$12**, other fields preserved, read back again |
| 8 | 🎤 *(mic needed)* Tap the big mic and speak Hindi/Hinglish | Live transcript → draft → Hindi read-back; say *"haan, theek hai"* to confirm |

Also try a draft with no price (e.g. type `silk saree 2 weeks` in the manual box). A **"Double-check needed"** warning appears instead of guessing.

---

## 🧠 Why this exists

Artisans negotiating with overseas buyers risk a costly misquote: a wrong price, MOQ or lead time sent in English they cannot proofread. Vyapar-Voice's **verification gate** makes the artisan *hear* the exact numbers in their own language and explicitly confirm before anything can be sent.

## 🏗️ Architecture

```mermaid
flowchart LR
    A[🎙️ Artisan speaks<br/>Hindi / Hinglish] -->|Web Speech API| B[PWA frontend<br/>static/ vanilla JS]
    B -->|/api/draft · /api/edit| C[FastAPI backend]
    C --> D{OPENAI_API_KEY set?}
    D -- No (default) --> E[Zero-Key Local Parser<br/>regex entities: product, MOQ,<br/>price ₹/$, lead time]
    D -- Yes (optional) --> F[OpenAI Live Mode<br/>gpt-4o-mini]
    F -. error / timeout .-> E
    E --> G[English quote +<br/>Devanagari Hindi read-back]
    F --> G
    C <--> H[(SQLite<br/>draft history)]
    G --> B
    B -->|/api/tts| I[edge-tts<br/>hi-IN-SwaraNeural<br/>en-IN-NeerjaNeural]
    I -->|audio/mpeg| B
    I -. offline .-> J[Browser speechSynthesis<br/>fallback]
    B --> K{Verification gate<br/>numbers highlighted}
    K -->|Confirm| L[Copy / WhatsApp share]
```

| Layer | Tech | Notes |
|-------|------|-------|
| API | **FastAPI** | `/api/draft`, `/api/edit`, `/api/confirm`, `/api/history`, `/api/tts`, `/api/status` |
| Storage | **SQLite** | Every draft/edit/confirmation is logged in a Docker volume (`vyapar_data`) |
| Understanding | **Zero-Key Local Parser** | Handles spoken numbers (*do, das, pachas…*), ₹/$ pricing, MOQ and lead times, with no network or key needed |
| Voice out | **edge-tts** Indian neural voices | Hindi `hi-IN-SwaraNeural`, English `en-IN-NeerjaNeural`; auto-falls back to the browser's voice if offline |
| Voice in | Browser **Web Speech API** (`hi-IN`) | Zero keys; plus live ambient-noise meter (Web Audio) |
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

## 🩺 Troubleshooting

- **`localhost:8000` shows a different app / error:** something else already uses port 8000. Use `HOST_PORT=8080 docker compose up --build`.
- **No neural voice, only a robotic one:** `edge-tts` needs internet. Offline, the app deliberately falls back to the browser's built-in voice.
- **Neural voice missing on a restricted network** (office/college Wi-Fi or a VPN that intercepts HTTPS): `edge-tts` can't reach its speech service there, so the app falls back to the browser's built-in voice. Try a home network or phone hotspot to hear the Indian neural voices.
- **Mic button does nothing:** use Chrome, allow microphone access, and open the app via `localhost` or HTTPS. Quick Test buttons work without any mic.
- **Install as an app (PWA):** requires `localhost` or HTTPS. Use Chrome's *Install* icon in the address bar.
