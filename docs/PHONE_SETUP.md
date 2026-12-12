# Using Vyapar-Voice on a phone (iPhone and Android)

Vyapar-Voice is an installable web app (PWA); the `390×844` phone layout is the main design target. It needs no account and no API key.

## 1. Open and install

1. Open the app in **Chrome** (Android) or **Safari** (iPhone):
   - Live URL: `https://vyapar-voice.onrender.com/` (it opens the story page; tap **Open the product**, or go straight to `/app`).
   - Or a laptop on the same network (`make demo`; for the microphone the page must be served over HTTPS or `localhost`).
2. **Install to the home screen:**
   - **Android (Chrome):** tap the **📲 Install App** banner (or the Chrome menu **⋮ → Install app**).
   - **iPhone (Safari):** tap **Share → Add to Home Screen → Add**.
3. Open **VyaparVoice** from the home screen. It starts on the product (`/app`).

## 2. Speak, or type

- **🎤 Speak (the default where the browser can recognise speech):** pick your language (**हिंदी / मराठी / हरियाणवी / ગુજરાતી**), tap the big mic, and say the offer, for example *"50 pieces, 15 dollar per piece, 2 hafte mein delivery."* The app reads the numbers back in your language; say or tap **Confirm** to unlock sending.
- **⌨️ Type (the default in browsers without speech recognition, such as Safari and Firefox):** type or paste the same sentence into the box and press **Submit & Draft Quote**. Your phone keyboard's own microphone button (dictation) also works here.
- Nothing is sent until you confirm: after the read-back, check the green **Terms Verified** badge, tap **Confirm**, then share with **Send on WhatsApp** or the PDF Quote Sheet.

## Honest notes

- Speech recognition is the **browser's**. How well it hears Hindi, Marathi or Gujarati on a noisy floor has **not been measured** (`/noise-test` is the harness for that). If it mishears, the read-back and the verification gate are what catch it.
- This guide has been exercised on desktop Chrome with a phone-sized window, **not on a real iPhone**. On iPhone, if **Speak** does not hear you, switch to **Type** and use the keyboard's dictation button.

## Troubleshooting on mobile

- **The keyboard hides the Submit button:** scroll slightly or dismiss the keyboard; the page scrolls the button into view when you tap the box.
- **iOS voice does not play:** tap **🔊 हिंदी में सुनें** directly (iOS needs a direct tap before audio plays).
- **No signal in the hall:** use a local laptop or Docker server over a phone hotspot, or the offline cached app shell (`sw.js`).
