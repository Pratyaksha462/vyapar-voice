# Vyapar-Voice — 3-Minute Finale Demo Script (`0:00–3:00`)

Target total time: **3:00 minutes** (leaves room for 1 quick Q&A follow-up). Open `http://localhost:8000/demo` (split-screen) in one tab and have `/noise-test` + terminal test summary open in another tab.

---

## `0:00–0:25` — Problem Hook (Noisy Workshop / Hall)
- **On screen:** Split-screen `/demo` with Buyer WhatsApp chat on the left and Vyapar-Voice on the right.
- **Say:**
  > "An export artisan in Varanasi or Surat doesn't lose B2B deals because of craft quality — they lose deals because one voice-recognition slip turns *50 pieces* into *15*, or *rupees* into *dollars*, on a noisy workshop floor. Vyapar-Voice lets artisans quote in Hindi, Marathi, Haryanvi, or Gujarati using Wispr Flow, and locks sending until every number matches across what they spoke, the English quote, and the native audio read-back."

## `0:25–1:00` — Hindi Quote via Free Wispr Flow App
- **Action:**
  1. Tap **1. Inquiry** on the left Buyer chat (`"Hi! We love your Banarasi silk sarees..."`). Tap **🔊 Listen in My Language** on the right panel so judges hear the Hindi audio summary.
  2. Click into the big auto-focused **🎙️ Speak with Wispr Flow (app)** textarea, trigger your Wispr Flow hotkey, and dictate:
     `"50 pieces, 15 dollar per piece, 2 hafte mein delivery."` *(or `"पचास पीस, पंद्रह डॉलर, दो हफ्ते।"`)*.
  3. Press **Enter**.
- **Point out:**
  - Notice the English reply says **"We can supply 50 pieces at $15 per piece, delivery in 2 weeks."** and labels **`Quantity: 50 pieces`** — it never invents "MOQ" because the artisan didn't say minimum!

## `1:00–1:30` — Three-Way Terms Verified Badge & Native Read-Back
- **Action:**
  1. Expand the collapsible verification table (`✓ 4 of 4 terms match`) showing **Quantity (`50 pieces`)**, **Price (`15`)**, **Currency (`USD`)**, and **Lead Time (`14 days`)** matched across Spoken Input, English Draft, and Hindi Read-Back.
  2. Briefly mention: if a number or currency ever drifts (`50` vs `15`, or `₹` vs `$`), the strict **Send Gate** locks Copy/WhatsApp and speaks a native warning.
  3. Play **🔊 हिंदी में सुनें** (`hi-IN-SwaraNeural` or offline browser fallback).

## `1:30–1:50` — Per-Device Historical Price Sanity Check
- **Action:**
  1. Mention (or quickly trigger against 3 prior `$12` quotes on that device) how typing/dictating `$1.20` (`"50 pieces 1.2 dollars each 2 weeks"`) raises the amber **Unusual Price** card and speaks a confirmation question in Hindi (`"आपका सामान्य भाव लगभग $12 है..."`), blocking WhatsApp unlock until explicitly confirmed.

## `1:50–2:20` — Two-Sided Buyer Negotiation & Proforma Order Page (`/order/<id>`)
- **Action:**
  1. Tap **Confirm** (`✅ Haan, Theek Hai`) on the valid `$15` quote -> it posts directly into the Buyer WhatsApp chat on the left!
  2. Tap **3. Accept** on the Buyer panel -> opens the generated **`/order/<uuid>`** print-ready one-page proforma confirmation (*"Terms confirmed by the artisan by voice"*, `@media print` Save-as-PDF layout, zero leaked device IDs).

## `2:20–2:45` — Automated Tests & Noise Harness Evidence (`/noise-test`)
- **Action:**
  1. Switch to `/noise-test` showing all 20 mixed `hi/mr/hr/gu` prompts comparing **(A) Browser mic live** vs **(B) Flow app dictation** across `quiet`, `medium`, and `loud` levels (`Numbers correct: Browser X/20 vs Flow app Y/20` + CSV export), while **(C) Flow API** stays cleanly `not run – no key`.
  2. Flash terminal output showing the full Python `unittest` suite (`python3 -m unittest discover -s tests -v`) + `node tests/test_flow_asr.js` passing cleanly.

## `2:45–3:00` — Honest Flow Architecture & Close
- **Say:**
  > "Because hackathon teams don't ship enterprise Wispr keys by default, our hero flow uses the free **Wispr Flow app** today with zero external keys required — on both laptop and phone — while our optional backend `/api/flow/token` broker + `client_ws` 16 kHz WAV streamer (`/flow-test`) is tested offline and ready to switch on in 10 minutes with one `WISPR_FLOW_API_KEY` environment variable."
