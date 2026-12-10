# Using Wispr Flow Keyboard with Vyapar-Voice on Phone (iPhone & Android)

Vyapar-Voice is a zero-key Installable PWA whose primary workflow uses the **free Wispr Flow mobile app/keyboard** on iPhone or Android (`390×844` mobile layout tested). No Wispr Flow API key is needed.

---

## 1. Install Wispr Flow & Enable Its Keyboard

### iPhone (iOS)
1. Install **Wispr Flow** from the Apple App Store and sign in.
2. Open **Settings → General → Keyboard → Keyboards → Add New Keyboard... → Wispr Flow**.
3. Tap **Wispr Flow** in the keyboards list and enable **Allow Full Access** (required by iOS for keyboard microphone streaming).
4. In the Wispr Flow app settings, set dictation language to **Hindi / Hinglish** (or **Marathi / Gujarati / English** depending on what the artisan speaks).

### Android
1. Install **Wispr Flow** from the Google Play Store and sign in.
2. Open **Settings → System → Languages & input → On-screen keyboard → Manage on-screen keyboards** and toggle on **Wispr Flow**.
3. Grant **Microphone** permission when prompted and set your preferred dictation language (**Hindi / Hinglish**).

---

## 2. Install & Try the Vyapar-Voice PWA

1. Open Vyapar-Voice in **Safari** (iPhone) or **Chrome** (Android):
   - Live Render URL: `https://vyapar-voice.onrender.com/`
   - Or local Docker / laptop over HTTPS (`make demo`).
2. **Install to Home Screen**:
   - **iPhone (Safari)**: Tap **Share → Add to Home Screen → Add**.
   - **Android (Chrome)**: Tap the **📲 Install App** banner (or Chrome menu **⋮ → Install app**).
3. Launch **VyaparVoice** from your Home Screen:
   - The app opens directly in **🎙️ Speak with Wispr Flow (app)** mode with the large `18px` input box (`>=16px` so mobile browsers never auto-zoom on focus) and the **Submit & Draft Quote** button positioned cleanly above the keyboard.
   - Pick your primary language (**हिंदी / मराठी / हरियाणवी / ગુજરાતી**).
   - Tap the input box, switch your phone keyboard to **Wispr Flow** (globe icon on iOS / keyboard picker on Android), hold/tap the Flow mic, and speak naturally — e.g. `"50 pieces, 15 dollar per piece, 2 hafte mein delivery."`
   - Tap **Submit & Draft Quote** (or press **Enter**).
   - Verify the spoken native read-back (`🔊 हिंदी में सुनें`), inspect the green **Terms Verified** badge, tap **Confirm**, and share directly via **Send on WhatsApp** or PDF Quote Sheet.

---

## Troubleshooting on Mobile
- **Keyboard hides the Submit button**: Scroll slightly or dismiss keyboard; Vyapar-Voice automatically scrolls the **Submit & Draft Quote** button into view via `visualViewport`.
- **iOS TTS doesn't play**: Tap **🔊 हिंदी में सुनें** directly (iOS requires a direct user tap before audio playback).
- **No signal in the hall**: Use the local laptop/Docker server over mobile hotspot or offline cached PWA shell (`sw.js`).
