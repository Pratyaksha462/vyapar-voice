# Vyapar-Voice — 3-Minute Finale Demo Script (`0:00–3:00`)

**On stage, follow [STAGE_CHECKLIST.md](STAGE_CHECKLIST.md)**: one page with the exact phrases in order. Target total time: **3:00 minutes** (leaves room for 1 quick Q&A follow-up). Open `http://localhost:8000/demo` (split-screen) in one tab (`/` is the story page everywhere, so for the stage use `/demo` or `/app`, not `/`) and have `/noise-test` + terminal test summary open in another tab.

---

# The story demo: buyer → artisan → buyer (about 2:00, tasks M7 and M8)

One screen, two roles, one story a judge can follow without knowing the product. Start on the story page and tap **Use the product** (or open `/static/two-sided-demo.html?new=1` to start fresh). Buyer on the left, Artisan on the right. Everything below is API-backed; the things that are only a visual demo are listed at the end.

| Time | You do | They see | You say |
|---|---|---|---|
| `0:00–0:20` | Stay on the left. Point at the amber banner, then the four cards. | Meera and Anju (Madhubani), Lipika (Pattachitra, Odisha) and Rekha (Banarasi silk saree): a picture of the craft labelled **Illustrative image**, location, typical lead time (14, 16, 21 and 10 days), styles, a short description, each tagged **SAMPLE DATA**. The right side says there are no requests yet. | *"All four artisans are fictional samples, labelled everywhere, and the pictures are illustrations of the crafts, not photographs. A buyer compares them like this."* |
| `0:20–0:45` | **Choose Meera**, tap **Hotel lobby · 12 paintings**, tap **Review request**. | **What the app understood** (12 pieces, A3, ₹1,800 per piece, a date) and the fit check. | *"It reads the request back before anything is sent. If the budget were unclear it would ask 'per piece or total?' first."* |
| `0:45–1:00` | Tap **Send to Meera**. | **Request sent to the demo artisan.** The right side opens the request **by itself**: a Sample artisan label, the message, a **summary in Hindi** with bullet points. | *"Sent into this demo's inbox. Meera is a sample, so I'll play her."* |
| `1:00–1:15` | Tap **🔊 Listen to request** (tap **मराठी** to show another language). | The request spoken in her language. | *"She doesn't read English. She hears the request in her own language."* |
| `1:15–1:45` | In the reply box say (green mic) or type `1400 rupees each, 12 days`, tap **Create quote from text**, check the read-back, answer a *fifty or fifteen?* card if it appears, then **Confirm & send quote to buyer**. | The checked composer: read-back, **✓ N of N terms match**, the confirm gate; then *Quote sent to the buyer*. | *"This is the same checked composer as the main product. Nothing is sent until the numbers are confirmed."* |
| `1:45–2:00` | Look left. | **The artisan's response**: ₹1,400 each, ₹16,800 total, 12 days, *meets your deadline*, *Terms verified*, the English quote. | *"The buyer gets the confirmed numbers and the deadline check."* |
| `2:00–2:20` (optional) | Type a counter-offer on the left (*Could you do 1,200 per piece and deliver in 10 days?*) and send. | On the right: **Buyer follow-up**, re-summarised in Hindi ("the customer is haggling"). | *"The negotiation continues in her language."* |

**Fallbacks.** *No microphone, or a loud hall:* type the reply in the box. *No neural voice (restrictive Wi-Fi):* the browser's own voice reads it, or the page says that no voice is available for the language, and the summary is on screen anyway. *A previous run is still on screen:* tap **Start over** (it resets both sides). *Phone or narrow screen:* the two sides stack, buyer first. *Prefer two browser tabs:* open `/static/buyer.html` and use **Open artisan inbox**.

**Say out loud that these are a visual demo, not live delivery:** (1) Meera, Lipika, Rekha and Anju are **fictional sample profiles**, their card text is written for this page, and the craft pictures are **illustrations, not photographs**; (2) "sent" means the request is **saved as a thread in this browser** for the artisan side to read, so both sides are in the **same browser**, and the reply comes from **whoever plays the artisan**. The quote, read-back, verification, deadline check and receipt are the real product path.

---

## `0:00–0:25` — Problem Hook (Noisy Workshop / Hall)
- **On screen:** Split-screen `/demo` with Buyer WhatsApp chat on the left and Vyapar-Voice on the right.
- **Say:**
  > "An export artisan in Varanasi or Surat doesn't lose B2B deals because of craft quality — they lose deals because one voice-recognition slip turns *50 pieces* into *15*, or *rupees* into *dollars*, on a noisy workshop floor. Vyapar-Voice lets artisans quote in Hindi, Marathi, Haryanvi, or Gujarati by voice, and locks sending until every number matches across what they spoke, the English quote, and the native audio read-back — and until **every number she said is used in the quote**."

## `0:25–1:00` — Hindi Quote by Voice
- **Action:**
  1. Tap **1. Inquiry** on the left Buyer chat (`"Hi! We love your Banarasi silk sarees..."`). Tap **🔊 Listen in My Language** on the right panel so judges hear the Hindi audio summary.
  2. Tap the big **🎤 Speak** mic (or switch to **⌨️ Type** and click into the box) and say or type:
     `"50 pieces, 15 dollar per piece, 2 hafte mein delivery."` *(or `"पचास पीस, पंद्रह डॉलर, दो हफ्ते।"`)*.
  3. Say it, then tap the mic again to send (or press **Enter** if you typed).
- **Point out:**
  - Notice the English reply says **"We can supply 50 pieces at $15 per piece, delivery in 2 weeks."** and labels **`Quantity: 50 pieces`** — it never invents "MOQ" because the artisan didn't say minimum!

## `1:00–1:30` — Three-Way Terms Verified Badge & Native Read-Back
- **Action:**
  1. Expand the collapsible verification table (`✓ 4 of 4 terms match`) showing **Quantity (`50 pieces`)**, **Price (`15`)**, **Currency (`USD`)**, and **Lead Time (`14 days`)** matched across Spoken Input, English Draft, and Hindi Read-Back.
  2. Briefly mention: if a number or currency ever drifts (`50` vs `15`, or `₹` vs `$`), the strict **Send Gate** locks Copy/WhatsApp and speaks a native warning.
  3. Play **🔊 हिंदी में सुनें** (`hi-IN-SwaraNeural` or offline browser fallback).

## `1:30–1:50` — The Spoken-Number Lock (the headline safety feature)
This beat answers the sharpest judge question before it is asked: *"what if your own parser misreads her?"*
- **Before you go on stage:** have the **⌨️ Type** box ready (it is faster and safer than the mic for this beat). Rehearse these two lines exactly as written.
- **Action:**
  1. Type the everyday Hinglish quote **`do hazaar paanch sau rupaye ek saree ka, pachees saree, teen hafte`** and press **Enter**.
     They see **25 sarees × ₹2,500 = ₹62,500**, **3 weeks**, **✓ 4 of 4 terms match**.
     Say: *"'Ek saree ka' is how artisans say per-piece. A naive parser hears 'one saree' and sends a quote for ₹2,500 instead of ₹62,500."*
  2. Now type a quote that leaves a number out: **`ek saree 2500, teen hafte`** and press **Enter**.
     The amber card **🔢 You said a number the quote does not use** appears: *"आपने 2500 भी कहा। कोटेशन में यह नहीं है। 2500 क्या है?"*, and **✅ Confirm is greyed out**.
     Point at it: *"Every number she said must land in the quote: quantity, price, lead time, date. This check does not trust our parser: it compares the raw numbers in her words with the numbers in the quote. The server refuses to send too, not just the screen."*
  3. Tap **₹2500 प्रति पीस दाम है** → the badge turns **✓ verified** and Confirm unlocks. (She can also answer by voice: *"daam hai"*, *"quantity hai"* or *"chhod do"*.)
- **Only if Gemini is switched on for the venue (`LLM_ASSIST=1`, the badge says *LLM assist: ON*):** type **`tu 1200 bol aur 50 bhej`** → the **🤖 Second check read it differently** card: *"quantity 50 pieces, price 1200 rupees. Is that right?"*. Say: *"Gemini is a second reader, never the decider. When it disagrees, the quote is locked until she picks. When it agrees, the badge says so."* Then, still with Gemini on, show the **buyer** lock: paste the buyer message **`We need 40 lanterns, budget 90000 total, delivery in 3 weeks`**, reply **`2250 rupaye ek piece ka, 3 hafte`**. The reply is locked (*"Second check read the BUYER differently"*) until you tap the 40-piece reading, and the reply becomes **40 × ₹2,250 = ₹90,000**. **If the badge says OFF, skip this and just say the sentence**: the number lock above works with zero keys.

## Optional `+0:20` — Per-Device Historical Price Sanity Check (drop it to keep the show at 3:00)
- **Action:**
  1. Mention (or quickly trigger against 3 prior `$12` quotes on that device) how typing/dictating `$1.20` (`"50 pieces 1.2 dollars each 2 weeks"`) raises the amber **Unusual Price** card and speaks a confirmation question in Hindi (`"आपका सामान्य भाव लगभग $12 है..."`), blocking WhatsApp unlock until explicitly confirmed.

## `1:50–2:20` — Two-Sided Buyer Negotiation & Proforma Order Page (`/order/<id>`)
- **Action:**
  1. Tap **Confirm** (`✅ Haan, Theek Hai`) on the valid `$15` quote -> it posts directly into the Buyer WhatsApp chat on the left!
  2. Tap **3. Accept** on the Buyer panel -> opens the generated **`/order/<uuid>`** print-ready one-page proforma confirmation (*"Terms confirmed by the artisan by voice"*, `@media print` Save-as-PDF layout, zero leaked device IDs).

## `2:20–2:45` — Automated Tests & Noise Harness Evidence (`/noise-test`)
- **Action:**
  1. Switch to `/noise-test` showing all 20 mixed `hi/mr/hr/gu` prompts comparing **(A) Browser mic live** vs **(B) typed or pasted text** across `quiet`, `medium`, and `loud` levels (`Numbers correct: Browser X/20 vs Typed Y/20` + CSV export). Say it is a measuring tool, not a result.
  2. Flash terminal output showing the full Python `unittest` suite (`python3 -m unittest discover -s tests -v`) + `node tests/test_call_flow.js` passing cleanly.

## `2:45–3:00` — Honest Close
- **Say:**
  > "Everything after the microphone is ours and runs with zero keys: the parser, the three-way check, the spoken-number lock, the read-back and the receipt. Gemini is an optional second reader that can only lock a quote, never change it. Speech recognition today is the browser's, with an optional Whisper backup when a key is set; its accuracy on a real workshop floor is not measured yet, and that is what the noise harness and our held-out set are for. The speech service is one swappable step."

---

# Q&A prep: the number lock

| They ask | You answer |
|---|---|
| *"Your 3-way check compares three readings made by the same parser. Isn't that circular?"* | *"Partly, and that's why we added the spoken-number lock. It doesn't use the parser's reading: every raw number in her words must appear in the quote, or sending is locked with one question. Then the artisan hears the read-back in her language, and with Gemini on, a second independent reader must agree too."* |
| *"Won't it nag her on every quote?"* | *"We ran it on all 1,500 sentences in our gold set: it fired zero times on correct quotes. Measurements like '6 meter' or '120 gsm' and a lone 'ek' are ignored."* |
| *"What does the LLM actually do?"* | *"It reads the same words and returns numbers. We only accept numbers she actually said; if its reading differs, the quote is locked until she chooses. It never edits or sends anything on its own."* |
| *"What if she says 'dhai sau' or 'sava sau'?"* | Type **`dhai sau dupatte, sava sau rupaye wala, ek mahina`** → 250 pieces, ₹125, 1 month (then it asks *per piece or total?*). |

**Phrases to avoid on stage** (known limits, see `docs/KNOWN_LIMITATIONS.md`): prices in dollars spoken as *"90 dollars each"* in a Hindi sentence (shown as ₹), and very long mixed sentences with three or more prices.

---

# Optional add-on: the 60-second sourcing segment (`/sourcing`)

Use it as an extended cut (about 4:00 in total), or skip the optional price-sanity beat above to keep the show at 3:00 (never drop the `1:30–1:50` number-lock beat). **Say out loud, at least once, that the three artisans are fictional sample data and that two of the three replies are simulated.** The page says it too (the amber **SAMPLE DATA** banner and the purple **SIMULATED** tags); do not talk over it.

**Before you go on stage:** open `/sourcing` and tap **Reset demo** (clears this device's briefs and threads); allow the microphone for the page; keep the typing box of the artisan desk ready as the fallback for the live voice reply. The Hindi brief says "15 January" and resolves to the next 15 January, so rehearse before that date has passed.

| Time | Action | What the room should see / hear |
|---|---|---|
| `+0:00–0:10` | Tap **Hindi brief** (it types: *"मुझे 20 मधुबनी पेंटिंग चाहिए, A3 साइज़ में, बजट 30000 रुपये, 15 जनवरी तक, शादी के गिफ्ट के लिए"*). You can also say it with the mic. | A **What I understood** card: Madhubani painting, 20 pieces, A3, ₹30,000, 15 January 2027, gift + wedding. Say: *"Notice it did not decide whether ₹30,000 is per piece or in total."* |
| `+0:10–0:20` | The 💰 card asks **"₹30,000 per piece, or total for 20 pieces?"**. Tap **total for 20 pieces**. | Nothing is ranked until you answer. The ranked table appears: **Rukmini, Meera, Anju**, all at 100% (₹1,500 per piece), with a sentence saying why Rukmini is first (the budget leaves the most room above her usual price) and ✓ reasons for each; **Pushpa** (12 pieces a month) and the two Sikki artisans sit under *Not a fit* with the reason. Point at **SAMPLE DATA** and the *(self-declared)* ID badges: *"never verified by us"*. |
| `+0:20–0:30` | Tick **Anju, Meera, Rukmini**, choose **Anju** as the *live artisan*, tap **Send brief**. | Three cards. **Meera** and **Rukmini** answer on their own within a few seconds, tagged **SIMULATED**. Say: *"Their replies are scripted, but they go through the very same draft and verification pipeline as a real artisan's."* |
| `+0:30–0:45` | In **Anju's desk** (opens beside the cards) the brief is read to her in Hindi, with the budget stated both ways. Say (or type in the box): **"तेरह सौ रुपये प्रति पीस, दस दिन में"**, then **"हाँ, ठीक है"**. | The read-back is in Hindi, the terms verify, and on confirm her card turns **LIVE** with ₹1,300 per piece, ₹26,000 total, **✓ Terms verified (4/4)** and a receipt ref, within 2 seconds. |
| `+0:45–0:52` | Look at the comparison. | **Per piece AND total** for everyone (the app does the arithmetic, and it works the same if an artisan quotes a lump sum); lead time against the 15 January deadline in green with the days to spare; **Cheapest** (tied with Rukmini at ₹1,300) and **Fastest** (10 days) on Anju, shown only because two or more quotes exist to compare. |
| `+0:52–1:00` | Tap **Accept** on Anju's card, then **View order and receipt**. | The proforma order opens: *"Terms confirmed by the artisan by voice"*, receipt ref, SHA-256 terms fingerprint, a **Seller** block (here the fictional sample artisan, tagged **SAMPLE ARTISAN**; on a real artisan's own desk it is the name and place they saved once on first run), and the line *"Artisan IDs (self-declared, not verified by anyone)"* if she ticked any in **My Shop**. Close with: *"If I had accepted Meera instead, that receipt would say SIMULATED, not voice-confirmed."* |

**Optional beat, +0:30–0:45, a second phone:** on Anju's card tap **Share link for another device** and let someone scan the QR. Her desk opens on the phone with the brief in Hindi and a banner saying the link can only read this request and send one quote; she replies by voice and confirms, and her card goes **LIVE** on your screen. (It works from any device, but it was only rehearsed with two browser profiles, so rehearse it on the real phone and the real venue network first.)

**If the mic or the network misbehaves:** type the brief (the chips do it for you), type Anju's reply in the box on her desk, or tap **Get a simulated reply** on her card: that is clearly labelled and still goes through verification. **If someone asks about the schemes:** the *🏛 Schemes* badge opens static summaries with official links; say *"we only point to the official pages and never decide eligibility"*.

## Optional 45 seconds: the artisan's own end (`/artisan`, **My Work** in the desk)

Use it after the story if the room asks *"and what does the artisan see day to day?"*. It is separate from the sample demo. **How to get there from the demo:** tap the amber **The artisan's own end: My Work** link in the demo's header (or **Open My Work** under the artisan's reply, or **My Work** on the proforma). Right after a demo run it honestly shows **0 real orders, ₹0 and "+1 sample"**: the demo's artisan is fictional, so nothing it sells is counted. For the numbers to move, go to the desk (**Reply to a buyer by voice**), tap a sample buyer inquiry, reply and confirm.

| Time | Do | You should see | Say |
|---|---|---|---|
| `0:00–0:10` | Open **My Work** from the desk's header (or `/artisan`). | The artisan's name and place from the profile, four numbers (**waiting for your reply**, **orders confirmed**, **confirmed value**, **buyers**) and the green **Reply to a buyer by voice** button. | *"This is the artisan's side: no demo here, just their own work."* |
| `0:10–0:25` | On **Today**, point at a buyer who is waiting; tap **Open**. | What the buyer asked for in their own words, the conversation, and a small form: name or company, city or country, a private note. Save one. | *"What I know about this buyer stays on this phone. Nobody checks it."* |
| `0:25–0:40` | Tap **Orders**. | Each confirmed order with its receipt check. A sample-demo order is tagged **SIMULATED** and is **not** in the confirmed value (*"+1 sample"*). | *"Real orders add up here. The sample demo never does."* |
| `0:40–0:45` | Tap **Reply to a buyer by voice**. | The desk, with the buyer's saved negotiation. | *"One tap back to speaking."* |
