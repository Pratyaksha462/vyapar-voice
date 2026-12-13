# Vyapar-Voice — Finale Day-Of Backup Plan

Everything in Vyapar-Voice is designed to run cleanly even if venue Wi-Fi, external APIs, or browser microphones misbehave.

---

## Level 1 — Live Render (Ideal Path)
- Open `https://vyapar-voice.onrender.com/demo` on laptop and `/app` on phone (PWA installed; `/` is the story page).
- Keep the product on **🎤 Speak** (it is the default where the browser can recognise speech; `localStorage` remembers a change).
- Keep an Android/iPhone set up as in [docs/PHONE_SETUP.md](PHONE_SETUP.md) ready next to the laptop.

## Level 2 — Offline Local Docker Boot (Zero External Wi-Fi Dependency)
If Render or venue Wi-Fi is slow/unreachable:
```bash
cd /Users/pratyaksha.newalkar/scaler_hackathon_project/vyapar-voice
make demo
# equivalent to: DEMO_MODE=true docker compose up --build
```
- Boots in **zero-key mode** on `http://localhost:8000` with SQLite volume persistence and higher `DEMO_MODE` rate limits.
- **No Whisper or OpenAI keys needed** — parser, 3-way verification, price sanity checks, `/demo`, `/noise-test`, and `/order/<id>` all run 100% locally.

## Level 3 — Mobile Hotspot Switch (Restores Neural `edge-tts` & Cloud Mic)
- College / auditorium Wi-Fi often blocks Microsoft's `edge-tts` WebSocket or Google's Web Speech upstream endpoint.
- Connect the demo laptop to a **4G/5G phone hotspot** to immediately restore `hi-IN-SwaraNeural` / `mr-IN-AarohiNeural` neural voice playback and Render connectivity.

## Level 4 — Feature-Specific Fallbacks (Stay Calm On Stage)

| Failure | Automatic App Behavior | What to Say / Do |
|---|---|---|
| **Venue Wi-Fi drops completely** | PWA Service Worker (`sw.js` `vyapar-voice-shell-v15`) serves cached app shell; local Docker serves full API | Point to local `http://localhost:8000/demo` — zero cloud dependencies! |
| **`edge-tts` neural voice fails or 502s** | App automatically falls back to browser `window.speechSynthesis` (no crash) and keeps native-script text visible | Say: *"Even without cloud neural TTS, the artisan still hears offline browser voice and sees their native-script read-back before sending."* |
| **Noisy mic or speech recognition mishears** | Switch to **⌨️ Type**, or open `/app?tools=1` for the **Quick Test (No Mic Needed)** chips (they are not on the normal screen) and type or paste the sentence | Say: *"If the workshop mic drops completely, any typed or pasted correction still goes through our exact same 3-way verification gate."* |
| **Chrome blocks Web Speech (the browser mic)** | **⌨️ Type** needs no speech permission at all | Switch to **Type** and carry on: the same verification gate applies. |
| **Laptop crashes / total hardware emergency** | Recorded 3-minute walkthrough video (`https://youtu.be/vwILFdDneSI?si=kMzadt8fIaMxDgwc` or offline screen recording) | Switch HDMI/screen to the pre-downloaded video file ready on Desktop. |
