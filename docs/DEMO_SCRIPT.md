# Vyapar-Voice — 3-Minute Finale Demo Script (`0:00–3:00`)

Target total time: **3:00 minutes** (leaves room for 1 quick Q&A follow-up). Open `http://localhost:8000/demo` (split-screen) in one tab (`/` is the story page everywhere, so for the stage use `/demo` or `/app`, not `/`) and have `/noise-test` + terminal test summary open in another tab.

---

# The story demo: buyer → artisan → buyer (about 2:00, task M7)

One story a judge can follow without knowing the product. Start on the story page and tap **Use the product** (or open `/static/buyer.html?new=1` to start fresh). Use **one browser, two tabs**, and let the browser open the second tab from *your click*. Everything below is API-backed; the three things that are only a visual demo are listed at the end.

| Time | You do | They see | You say |
|---|---|---|---|
| `0:00–0:20` | Stay on the **Buyer view**. Point at the amber banner, then the two cards. | Meera and Anju: craft, location, typical lead time (14 and 10 days), styles, a short description, each tagged **SAMPLE DATA**. | *"Both artisans are fictional samples, labelled everywhere. A buyer compares them like this."* |
| `0:20–0:45` | Tap **Choose Meera**, tap **Wedding gifts · 20 paintings**, tap **Review request**. | **What the app understood** (20 pieces, A3, ₹1,500 per piece, 15 January) and the fit check. | *"It reads the request back before anything is sent. If the budget were unclear it would ask 'per piece or total?' first."* |
| `0:45–1:00` | Tap **Send to Meera**. | **Request sent to the demo artisan**, a timeline that says *waiting*, and **Open artisan inbox**. | *"Sent into this demo's inbox. Meera is a sample, so I'll play her."* |
| `1:00–1:20` | Tap **Open artisan inbox** (a real click). | A second tab: **Sample artisan**, a green banner in Hindi and English, one **New** request with a preview. | *"Her side. The labels are in her language, with English underneath for us."* |
| `1:20–1:40` | Tap the request, then **🔊 Listen to request**. | The full message, then the **summary in Hindi** with bullet points, spoken aloud. Switch to **मराठी** to show the language change. | *"She doesn't read English. She hears the request in her language."* |
| `1:40–2:00` | In **Your reply** say (or type) `1300 rupees each, 10 days`. Check the read-back, answer a *fifty or fifteen?* card if it appears, then confirm. | The normal artisan desk: read-back, **✓ N of N terms match**, the confirm gate; then *Quote sent to the buyer* and **Reply sent**. | *"This is the same checked composer as the main product. Nothing is sent until the numbers are confirmed."* |
| `2:00–2:15` | Switch to the buyer tab. | **The artisan's response**: ₹1,300 each, ₹26,000 total, 10 days, *meets your deadline*, *Terms verified*, all five steps ticked. | *"The buyer gets the confirmed numbers and the deadline check."* |

**Fallbacks.** *Second tab blocked:* a notice offers **Open the inbox in this tab**, and **← Switch to buyer view** brings you back to the saved request. *No microphone, or a loud hall:* type the reply in the box (the inbox shows an example). *No neural voice (restrictive Wi-Fi):* the browser's own voice reads it, or the page says that no voice is available for the language, and the summary is on screen anyway. *A previous run is still on screen:* tap **Start over**.

**Say out loud that three things are a visual demo, not live delivery:** (1) Meera and Anju are **fictional sample profiles**, and their card text is written for this page; (2) "sent" means the request is **saved as a thread in this browser** for the inbox tab to read, so both tabs must be in the **same browser**, and the reply comes from **whoever plays the artisan**; (3) the **"opened"** tick is a **demo signal between the two tabs**, not a delivery receipt. The quote, read-back, verification, deadline check and receipt are the real product path.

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
  > "Wispr's streaming API is invite-only and we don't have access yet, so today our voice input is the free **Wispr Flow app** with zero keys, on laptop and phone, and everything after it (the parser, the three-way check, the read-back) is ours. We have already written the API client to Wispr's published protocol and tested it against a fake server only. If Wispr grants access, we switch it on with one environment variable and measure it live in `/noise-test`."

---

# Optional add-on: the 60-second sourcing segment (`/sourcing`)

Use it as an extended cut (about 4:00 in total), or drop the `1:30–1:50` price-sanity beat above to keep the show at 3:00. **Say out loud, at least once, that the three artisans are fictional sample data and that two of the three replies are simulated.** The page says it too (the amber **SAMPLE DATA** banner and the purple **SIMULATED** tags); do not talk over it.

**Before you go on stage:** open `/sourcing` and tap **Reset demo** (clears this device's briefs and threads); allow the microphone for the page; keep the *Wispr Flow app* box or the manual input of the artisan desk ready as the fallback for the live voice reply. The Hindi brief says "15 January" and resolves to the next 15 January, so rehearse before that date has passed.

| Time | Action | What the room should see / hear |
|---|---|---|
| `+0:00–0:10` | Tap **Hindi brief** (it types: *"मुझे 20 मधुबनी पेंटिंग चाहिए, A3 साइज़ में, बजट 30000 रुपये, 15 जनवरी तक, शादी के गिफ्ट के लिए"*). You can also say it with the mic or dictate it with Wispr Flow. | A **What I understood** card: Madhubani painting, 20 pieces, A3, ₹30,000, 15 January 2027, gift + wedding. Say: *"Notice it did not decide whether ₹30,000 is per piece or in total."* |
| `+0:10–0:20` | The 💰 card asks **"₹30,000 per piece, or total for 20 pieces?"**. Tap **total for 20 pieces**. | Nothing is ranked until you answer. The ranked table appears: **Rukmini, Meera, Anju**, all at 100% (₹1,500 per piece), with a sentence saying why Rukmini is first (the budget leaves the most room above her usual price) and ✓ reasons for each; **Pushpa** (12 pieces a month) and the two Sikki artisans sit under *Not a fit* with the reason. Point at **SAMPLE DATA** and the *(self-declared)* ID badges: *"never verified by us"*. |
| `+0:20–0:30` | Tick **Anju, Meera, Rukmini**, choose **Anju** as the *live artisan*, tap **Send brief**. | Three cards. **Meera** and **Rukmini** answer on their own within a few seconds, tagged **SIMULATED**. Say: *"Their replies are scripted, but they go through the very same draft and verification pipeline as a real artisan's."* |
| `+0:30–0:45` | In **Anju's desk** (opens beside the cards) the brief is read to her in Hindi, with the budget stated both ways. Say (or type in the Flow-app box): **"तेरह सौ रुपये प्रति पीस, दस दिन में"**, then **"हाँ, ठीक है"**. | The read-back is in Hindi, the terms verify, and on confirm her card turns **LIVE** with ₹1,300 per piece, ₹26,000 total, **✓ Terms verified (4/4)** and a receipt ref, within 2 seconds. |
| `+0:45–0:52` | Look at the comparison. | **Per piece AND total** for everyone (the app does the arithmetic, and it works the same if an artisan quotes a lump sum); lead time against the 15 January deadline in green with the days to spare; **Cheapest** (tied with Rukmini at ₹1,300) and **Fastest** (10 days) on Anju, shown only because two or more quotes exist to compare. |
| `+0:52–1:00` | Tap **Accept** on Anju's card, then **View order and receipt**. | The proforma order opens: *"Terms confirmed by the artisan by voice"*, receipt ref, SHA-256 terms fingerprint, and the line *"Artisan IDs (self-declared, not verified by anyone)"* if she ticked any in **My Shop**. Close with: *"If I had accepted Meera instead, that receipt would say SIMULATED, not voice-confirmed."* |

**Optional beat, +0:30–0:45, a second phone:** on Anju's card tap **Share link for another device** and let someone scan the QR. Her desk opens on the phone with the brief in Hindi and a banner saying the link can only read this request and send one quote; she replies by voice and confirms, and her card goes **LIVE** on your screen. (It works from any device, but it was only rehearsed with two browser profiles, so rehearse it on the real phone and the real venue network first.)

**If the mic or the network misbehaves:** type the brief (the chips do it for you), type Anju's reply in the Wispr Flow box on her desk, or tap **Get a simulated reply** on her card: that is clearly labelled and still goes through verification. **If someone asks about the schemes:** the *🏛 Schemes* badge opens static summaries with official links; say *"we only point to the official pages and never decide eligibility"*.
