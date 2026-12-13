# 🎙️ Vyapar-Voice

**A voice-in, voice-out trade desk for Indian artisans.** Speak a quote in Hindi, Marathi, Gujarati or Haryanvi-aware Hindi (plus Tamil, Telugu, Bengali, Kannada and Malayalam in beta). Vyapar-Voice writes it as a clear English quote, **reads the exact numbers back to you in your own language**, checks them three ways, and will not let anything be sent until you confirm. A buyer-side **sourcing desk** then lets a buyer describe what they need, compare ranked artisans, send the request to several of them and compare the quotes that come back.

Built by **Pratyaksha Newalkar** for the **Scaler “India Runs on Voice” hackathon (Round 3 Grand Finale)**. Installable mobile-first PWA · persistent deal threads · **works with zero API keys** (optional Whisper / LLM upgrades fall back to the local engine automatically).

- **🌐 Live demo:** https://vyapar-voice.onrender.com/
- **🎬 Demo video (3 min):** https://youtu.be/vwILFdDneSI?si=kMzadt8fIaMxDgwc
- **📘 Full product and feature guide (for reviewers and agents): [FEATURES.md](FEATURES.md)**
- **⚠️ What is *not* done or *not* proven: [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md)**

![Vyapar-Voice walkthrough: buyer inquiry summary, trade jargon quote, Hindi read-back verification gate, and WhatsApp unlock](docs/demo-walkthrough.gif)

<details>
<summary>📸 Screenshots: Home & Verification Gate</summary>

| Zero-Key Home & Buyer Message Reader | Quote + Trade Glossary + Hindi Verification Gate |
|---|---|
| ![Vyapar-Voice Home](docs/screenshot-home.png) | ![Vyapar-Voice Verification Gate](docs/screenshot-quote.png) |

</details>

---

## ✨ What it does, at a glance

| | Feature | In one line |
|---|---|---|
| 🗣️ | **Speak in your language** | tap the mic (the browser's speech recognition, no key) or type; tapping the mic also silences any voice that is still reading the request; an optional Whisper backup when a key is set |
| 🔊 | **Hear it back** | quantity, price, lead time, deadline and the app-computed order total are spoken in your language by a neural voice |
| ✅ | **3-way verification** | what you *said*, the *English quote* and the *read-back* must agree, or sending stays locked |
| ❓ | **Asks instead of guessing** | forced-choice cards for confusable numbers (15 / 50), **"₹40,000 per piece, or total?"**, and below-floor prices |
| 🛑 | **Floor price guard** | say *"banarasi saree 1500 se kam nahi"*; a lower quote needs an explicit, spoken yes |
| 📅 | **Delivery deadlines** | *"1 Jan tak"* is resolved, read back, and checked against your lead time (late by N days / N days to spare) |
| 👂 | **Buyer reader** | an English / Hindi / Hinglish / Marathi / Gujarati buyer message is summarised for you in your language, with intent, price and deadline understood |
| 🤝 | **"Ok sure, I will buy it"** | a bare yes from the buyer is recognised and answered with the deal's last *confirmed* quote, never a guess |
| 🔢 | **Terse buyer numbers** | `150 for 3` is flagged as unclear (never "150 pieces"); `150 ruppes per piece` is a per-piece price; `reduce by 50`, `10% off` and `under 150` are a discount and a ceiling; and you get the English question to send the buyer |
| 🧾 | **Receipts** | order page with a SHA-256 terms fingerprint and an IST confirmation stamp; later edits are detectable |
| 🛍 | **Buyer → artisan story** | the main **Use the product** button opens **one screen with both roles**: a buyer compares two **sample** artisan profiles and sends a short request; the artisan pane opens it by itself, summarises and reads it in the artisan's language, and takes the reply through the normal checked composer; the buyer sees the confirmed response and can send a counter-offer |
| 📋 | **The artisan's own end** (`/artisan`, **My Work** in the desk) | what an artisan needs at their end, apart from the sample demo: **Today** (who is waiting for a reply, latest orders), **Buyers** (each buyer with what they asked for, the conversation and a name, place and private note you type), **Orders** (every confirmed order with a receipt check and the proforma); four numbers at the top that count real orders only; hi / mr / hr / gu / en; **Reply by voice** is always one tap away and opens that buyer in the desk. **How to get there:** the **📋 My Work** badge in the desk, the amber *The artisan's own end: My Work* link in the one-screen demo's header, **Open My Work** after a reply in the artisan inbox, **My Work** on the proforma, and the story page's footer |
| 🤖 | **Optional, checked LLM assist** (off by default) | with `LLM_ASSIST=1` a language model may *suggest* a reading of words the rules cannot place; the numbers are checked against what was said, the artisan hears a yes / no question, and nothing changes without a yes. `LLM_REWORD=1` lets it reword the quote only if no number, currency or date changes and no promise is added. Header badge **LLM assist: ON / OFF**; details and the privacy trade-off in [docs/LLM_ASSIST.md](docs/LLM_ASSIST.md) |
| 🔎 | **Sourcing desk** | read a buyer brief, rank six **fictional sample** artisans with reasons, send to several, compare quotes, accept one |
| 📱 | **Share link + QR** | a live artisan answers from another phone through a 2-hour, single-request link |
| 🏛️ | **Scheme passport + My IDs** | five government schemes (static, sourced, **not official**) and self-declared IDs that are never called "verified" |
| 📊 | **Honest evaluation** | a dataset gate (≤ 2% wrong-total and silent-guess) and an *empty-on-purpose* held-out set for real measurements |
| 🧪 | **Grow your own test set** | `make add-case` and `make import-chat` save any buyer conversation as a regression case; `make eval-buyer` (part of `make test`) keeps it passing |

> The **one rule behind all of it: never guess, always confirm.** See [FEATURES.md](FEATURES.md) for how each feature works, the API, the data model and the safety invariants.

---

## 🚀 Quick start (no secret keys required)

```bash
git clone https://github.com/Pratyaksha462/vyapar-voice.git   # 1. clone
cd vyapar-voice
docker compose up --build                                     # 2. run
# 3. open http://localhost:8000   (the story page; the product itself is at http://localhost:8000/app)
```

Without Docker (`/` is the story page here too; the product is at `/app`; set `LANDING_AT_ROOT=false` to make `/` the product):

```bash
python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
DB_PATH=./dev.db uvicorn app.main:app --port 8000
```

> ✅ **No API keys, accounts, or `.env` file needed.** The app ships with a built-in Zero-Key Local Engine. `make demo` starts it with `DEMO_MODE=true` (higher rate limits for back-to-back testing; no gate is relaxed).

---

## ⏱️ Test every feature in 30 seconds

Use **Chrome** (the mic uses the browser's Web Speech API). No microphone? Everything marked without 🎤 needs none.

### The buyer → artisan story (start here: the **Use the product** button on `/`, or `/static/two-sided-demo.html`)

One screen, two roles: the **Buyer** on the left and the **Artisan** on the right, joined by an API-backed request (the same thread flow as the sourcing desk). The only frontend-only parts are marked.

| # | Do this | You should see / hear |
|---|---------|------------------------|
| S1 | Open the story page and tap **Use the product** | One screen with a **SAMPLE DEMO** tag and the line *No real artisan is contacted*. **Buyer** (left): an amber **SAMPLE DATA** banner and **four profile cards** (Meera and Anju: Madhubani painting; Lipika: Pattachitra painting; Rekha: Banarasi silk saree), each with an *Illustrative image* of its craft: craft, location, typical lead time (14 and 10 days), styles, a short description, each tagged **SAMPLE DATA**. **Artisan** (right): *no requests yet* |
| S2 | Buyer: **Choose Meera**, pick a sample request (e.g. *Hotel lobby · 12 paintings*), **Review request** | **What the app understood** (12 pieces, A3, ₹1,800 per piece, a deadline) and a fit check. A budget with no *per piece / total* (try `budget Rs 30000`) asks the question first and keeps **Send** locked |
| S3 | Buyer: **Send to Meera** | **Request sent to the demo artisan**; *their reply will appear here* |
| S4 | Look right | The artisan pane **opens the request by itself**: a **Sample artisan** label, the language pills (HI MR HR GU), the buyer's message, a **summary in the artisan's language** with bullet points (an English caption under each label), and **Listen to request** (neural voice, or a browser voice; if the device has none for the language it says so instead of speaking English). The request is read aloud by itself **only the first time it is opened**; after Back, a reload or a returning visit it stays quiet and **Listen** is one tap away |
| S5 | Artisan: say (green mic) or type `1400 rupees each, 12 days`, **Create quote from text**, check the read-back, answer a *fifty or fifteen?* card if one is shown, then **Confirm & send quote to buyer** | The normal artisan desk in a simplified one-screen form: read-back, **✓ N of N terms match**, floor and deadline guards and the confirm gate are unchanged. On confirm: *Quote sent to the buyer*, and the send buttons disappear |
| S6 | Look left | **The artisan's response**: ₹1,400 per piece, ₹16,800 total, 12 days, *Meets your deadline*, *Terms verified (4/4)*, the English quote, a receipt ref, and a **Counter-offer or question** box |
| S7 | Buyer: type a counter-offer (*Could you do 1,200 per piece and deliver in 10 days?*) and send | The artisan pane shows **Buyer follow-up**, re-summarises it in the artisan's language (a haggle is read as a haggle) and forwards it to the reply box. **Start over** resets both panes |
| S8 | Buyer sends something unclear (*150 for 3*) | The summary says it cannot tell the price from the quantity, and an **Ask the buyer** box appears with the English question **already typed in** (editable; **Send to buyer** or **Copy**). The buyer pane shows *Meera asks you* with an answer box; the answer comes back as a clear follow-up. A clear message such as *15000 is too much, lets do 12000 perpiece, total piece 20 only* is read as ₹12,000 per piece, 20 pieces, and asks nothing |

The two pages also work **separately** (`/static/buyer.html` and `/static/inbox.html`): **Open artisan inbox** then opens the inbox in a second tab (with an in-page, same-tab fallback and a way back).

> **Honest labels.** Meera, Lipika, Rekha and Anju are fictional, and the craft pictures are *illustrations made for the demo* (each says **Illustrative image**), not photographs of any real artisan or product. "Sent" means *saved as a thread in this browser's sample sourcing desk, where the artisan pane reads it*: both panes are in the same browser (one device id), and the reply comes from whoever plays the artisan. The profile descriptions are written for the page. Nothing claims a real artisan received anything.

### The quote loop (artisan side, `/app`)

| # | Do this | You should see / hear |
|---|---------|------------------------|
| 1 | Pick your language with the 4 pills at the top: **हिंदी (HI) · मराठी (MR) · हरियाणवी (HR) · ગુજરાતી (GU)** | Mic language, read-back text, replay button and spoken voice all switch. If a draft or buyer summary is already on screen, it is re-written and spoken in the new language. Your choice is remembered |
| 2 | Open `/app?tools=1`, expand **Demo tools** and tap **Silk Weave Quote** (Quick Test, no mic needed; the tools are not on the normal screen), or just type the sentence | A B2B English quote with **MOQ 50 pieces, ₹800, 2 weeks** highlighted in yellow, and a Hindi read-back spoken by a natural Indian neural voice |
| 3 | Tap **Banarasi Saree (₹)** | Another rupee quote: **100 pieces, ₹1500, 10 days**, read back as "1500 रुपये" |
| 4 | Tap **🔊 हिंदी में सुनें** and **🔊 Listen in English (IN)** | Hindi summary (Swara) and the written English quote (Neerja) |
| 5 | Click into the English text and change a number, then tap **Listen in English** | The voice reads *your edited* text, and Copy/WhatsApp use it too |
| 6 | Tap **Simulate Loud Loom** | Mic turns amber, noise bar spikes, and a Hindi spoken warning: "बहुत शोर है…" |
| 7 | Tap **✅ Haan, Theek Hai (Confirm)** | **WhatsApp share gate unlocks**: *Copy Reply* and *Send on WhatsApp* only appear **after** verification |
| 8 | 🎤 Tap **Edit by Voice** and say *"price 1200 rupees kar do"* | New draft with **₹1200**, other fields preserved, read back again |
| 9 | 🎤 Tap the big mic and speak Hindi/Hinglish (even with pauses, e.g. *"सिल्क साड़ी 25 है और उसका रेट 25000 है"*) | Live interim + final transcript streams on screen; auto-submits after a 3.5 s pause (or tap the mic to send immediately) → draft → Hindi read-back; say *"haan, theek hai"* to confirm |
| 10 | Tap **Trade Jargon (2 Kodi Zari)** (or type `Banarasi saree zari tana bana 2 kodi 1500 rupees each three weeks`) | Trade jargon is converted and a green badge above the English draft shows e.g. **Trade Glossary: 2 kodi → 40 pieces • zari → metallic zari thread**. Also understood: `darjan` (×12), `peti`, `gaj`, `thaan`, `tana bana` |
| 11 | Tap **Unclear Slang Test** (or type gibberish like `arre bhai woh wala maal chahiye`) | **No made-up quote.** The app asks, spoken in the selected language (Hindi: *"मुझे आपका पूरा संदेश समझ नहीं आया…"*), for product, quantity and price again. An existing draft is kept untouched |
| 12 | Switch to **MR**, **HR**, or **GU**, then tap **Trade Jargon** | Same quote, read back in Marathi (*"मी तुमच्या ग्राहकासाठी हा संदेश तयार केला आहे…"*), Haryanvi-aware Hindi (*"मैंनैं थारे ग्राहक खातर यो संदेश बणाया सै…"*), or Gujarati (*"તમારા ગ્રાહક માટે સંદેશ તૈયાર છે…"*). The written quote stays in English |
| 13 | Scroll to **Recent Quotes** and tap any past quote | Shows only quotes created on **your device** (`X-Device-Id` scoped). Tapping one reloads it into the draft card to replay or **✏️ Edit by Voice** |

Also try a draft with no price (e.g. type `silk saree 2 weeks` in the manual box). A **"Double-check needed"** warning appears instead of guessing.

### The guard rails

| # | Do this | You should see / hear |
|---|---------|------------------------|
| 14 | Type or say `3 साड़ी 40000 रुपये` (no "each" / "total") | A 💰 card asks **"₹40,000 per piece, or total for 3 sarees?"** with two big answers (tap, or say *"per piece"* / *"total"*). Confirm stays locked and "haan theek hai" does not bypass it. After you answer, the draft, spoken read-back (*"…प्रति पीस है… कुल राशि ऐप ने गिनकर निकाली है"*), verification and price check all update. Adding the cue yourself (`3 साड़ी हर पीस 40000`) skips the question |
| 15 | Tap **Floor Guard (₹1500 min)** (it speaks `banarasi saree 1500 se kam nahi`, then quotes `banarasi saree 20 pieces 1200 rupees each 2 weeks`) | The floor is saved (spoken back: *"…₹1500 से कम नहीं बताऊँगा"*), then a **red ⚠️ card** appears and is **spoken**: *"सावधान! 1200 रुपये आपके तय किए न्यूनतम भाव 1500 रुपये से कम है… हाँ या नहीं बोलिए"*. Confirm stays locked. Say/tap **No, change the price** → Edit by Voice opens (`price 1600` clears it); **Yes, sell at ₹1200** unlocks it. Also try `never below 1600` as an **Edit by Voice**, or set a default in **My Shop → Never go below**. `minimum order 50 pieces` is *not* a floor |
| 16 | Tap **Deadline: 1 Jan** (it speaks `12 sarees 1 Jan tak chahiye`), then switch to **MR** / **GU** and tap it again | `Delivery By: 1 January 2027` in the draft, the date read back in your language (*"डिलीवरी की अंतिम तारीख 1 जनवरी 2027 है"*), a **Delivery Date** row in the verification table, and the `1` is **not** taken as a quantity |
| 17 | Tap **Deadline Too Tight** | The quote keeps both facts (4 weeks production, needed by tomorrow) and warns: *"Deadline check: delivery is needed by …, which is only 1 day away, but production takes about 28 days."* |

### The buyer reader

| # | Do this | You should see / hear |
|---|---------|------------------------|
| 18 | In **1. Buyer's English Message** tap **Boutique Inquiry (₹)**, **Urgent Sample Request**, or **Counter-Offer** (or paste any buyer reply), then tap **🔊 Listen in My Language**; reply with only a price like *"1200 rupees, 2 weeks"* or *"हाँ मंज़ूर है"* | Summarizes the buyer's inquiry, counter-offer, or confirmation aloud in your language, shows an active **Replying to buyer** context pill (carrying over product & MOQ), and logs every turn in the **Negotiation Conversation** thread |
| 19 | In **1. Buyer's Message** tap **Hindi Buyer (haggles)**, **Marathi Buyer (Roman)** or **Gujarati Buyer (haggles)**, then **🔊 Listen in My Language** | A *Buyer wrote: हिंदी / मराठी / ગુજરાતી* chip, a summary in **your** language that says what they *mean* (a haggle at ₹700 is shown as an offer of ₹700, never as agreement to ₹800) and never says "asked in English" |
| 20 | Draft a reply (e.g. `१५०० रुपये प्रति नग, २ आठवडे`), then change **Reply language** (Same as buyer / English / हिंदी / मराठी / ગુજરાતી) | The quote the buyer receives appears in **their** language (default *Same as buyer*) with the **English copy** underneath; both are highlighted and both are verified. **WhatsApp and Copy send the buyer-language text.** Roman-script Hinglish buyers get English (no Roman-script template) and unsupported languages say so |
| 21 | In **1. Buyer's Message** tap **Buyer: Within 1 Week** (or **Buyer Deadline (1 Jan)**), then **🔊 Listen in My Language** | The summary gives the resolved date (*"आख़िरी तारीख: 17 दिसंबर 2026"*) and the **"Replying to buyer"** pill shows *needs within 1 week (by 17 December 2026)* |
| 22 | Reply by typing/dictating `1200 rupees per piece` (no lead time), then `1200 rupees per piece, 4 weeks`, then **Edit by Voice** `lead time 5 days kar do` | Blue *"Say your lead time so it can be checked"* → red **⛔ 21 days after the buyer's deadline** (also **spoken**: *"आपका माल 21 दिन देर से तैयार होगा"*) → green **✅ Meets the buyer's deadline, 2 days to spare**. Sending is never wrongly blocked, and the deadline survives a second buyer message |
| 23 | Tap **Silk Weave Quote**, **✅ Confirm** it, then in **1. Buyer's Message** type `Ok sure, I will buy it` and tap **🔊 Listen in My Language** | Understood as **agreement**, not an inquiry. The summary restates the deal's last *confirmed* terms in your language (*"ये शर्तें आपके पिछले पक्के भाव से ली गई हैं: … 50 पीस … 800 रुपये प्रति पीस … 2 हफ्ते"*) and your reply draft carries them. In a **new deal with no confirmed quote**, it says plainly that there are no confirmed terms and asks you to say them; a bare *"haan"* reply then asks for quantity, price and lead time instead of a dead end. Try `Ok, I will buy it if you reduce the price` or `maybe I will buy`: **not** a yes |
| 24 | In **1. Buyer's Message** type `150 for 3` and tap **🔊 Listen in My Language**; then type `150 ruppes per piece` | The first is read as **unclear** (*"ग्राहक ने 150 और 3 लिखा है, पर मतलब साफ़ नहीं है…"*), never as "150 pieces", and a ⚠️ line shows the English question to send back: *Just to confirm what you meant by "150 for 3": which number is the price and which is the quantity, and is the price per piece or the total?* The second is read as **₹150 per piece** (*"कीमत 150 रुपये प्रति पीस है"*) with no quantity. Also try `reduce by 50`, `10% off`, `under 150`, `3 pieces at 150` (₹150 each), `450 for 3 pieces` (₹450 total), `2 dozen at 150` (24 pieces) |

### The sourcing desk (`/sourcing`, tap **🔎 Sourcing** on the home page)

| # | Do this | You should see / hear |
|---|---------|------------------------|
| 25 | Tap **Hindi brief** | A *what I understood* card (Madhubani painting, 20 pieces, A3, ₹30,000, 15 January 2027, gift + wedding), then the 💰 question **"₹30,000 per piece, or total for 20 pieces?"**. Nothing is compared with a price until you answer. After *total* (₹1,500 per piece) the ranked table shows **Rukmini, Meera and Anju** (all 100%; Rukmini is first because the budget leaves the most room above her usual price, and a plain sentence says so in your language) with ✓/✗ reasons, a **SAMPLE DATA** label and self-declared ID badges; Pushpa (12 pieces a month) and the two Sikki artisans are under *Not a fit* with the reason. Switch to हिंदी / मराठी / ગુજરાતી to see it translated |
| 26 | Tick **Anju, Meera and Rukmini**, choose **Anju** as the *live artisan* and tap **Send brief** | Three cards. Meera and Rukmini answer one after another, each tagged **SIMULATED** (per-piece price **and** total, lead time vs your 15 January deadline in green, *Terms verified (4/4)*, a receipt ref). Anju's desk opens beside them with the brief summarised in Hindi and the budget stated both ways: reply `1300 rupees each, 10 days` by voice or Flow-app text and confirm; her **LIVE** card fills in within 2 s. *Cheapest* and *Fastest* appear only because two or more real quotes exist. **Accept** Meera: an order and receipt whose page says **SIMULATED**, not "voice-confirmed". **Reset demo** clears it |
| 27 | After sending a brief with a **live artisan**, tap **Share link for another device** on her card | A link, a **Copy** button, an expiry time (2 hours) and a **QR code**. On a second phone, scan it (or open the link): her desk opens with the brief read to her in Hindi, the budget both ways, and a banner saying the link can only read this one request and send one quote. The token disappears from the address bar at once. She replies and confirms; her **LIVE** card appears on your page within 2 s, **Accept** makes a receipt that says *voice-confirmed by the artisan*. Edit one character of the link and her desk says it is not valid |

### Schemes and IDs

| # | Do this | You should see / hear |
|---|---------|------------------------|
| 28 | Open **🏛 Schemes** (or `/schemes`), switch हिंदी / मराठी / हरियाणवी / ગુજરાતી. Then **My Shop → My IDs**, tick *PM Vishwakarma*, save, confirm any quote | Five scheme cards, each ending with *"अपनी पात्रता की जाँच अपने स्थानीय कार्यालय में करें।"* (in your language), an official link that opens in a new tab, a *last checked* date and a **NOT OFFICIAL** banner. No eligibility is ever decided. The tick shows up as **"PM Vishwakarma (self-declared)"** on the quote sheet, on the buyer's thread card and on the order page, never as "verified". A small dismissible digital-payments tip appears after the confirmed quote and does not block anything |

---

## 🧠 Why this exists

Artisans negotiating with buyers risk a costly misquote: a wrong price, MOQ or lead time sent in English they cannot proofread, a per-piece rate sent as an order total, a date they cannot meet. Vyapar-Voice's **verification gate** makes the artisan *hear* the exact numbers in their own language and explicitly confirm before anything can be sent; where it is unsure it **asks** rather than assumes. The sourcing desk and the scheme passport address the other two gaps of a small maker: finding and comparing buyers' requests, and knowing which programmes exist.

## 🏗️ Architecture

```mermaid
flowchart LR
    A["🎙️ Artisan & Buyer<br/>9 Indian languages + English"] -->|"Web Speech / typing"| B["Installable PWA<br/>Negotiate · Deals · My Shop · Sourcing · Schemes"]
    B -->|"/api/draft · /api/edit · /api/resolve-choice · /api/translate-buyer"| C["FastAPI backend"]
    C --> E["Zero-Key Local Engine<br/>9-lang parser, glossary, order total, GST"]
    E --> F["Guards<br/>3-way verify · price basis · floor · deadline · confusables"]
    F --> G["English quote + native read-back"]
    C -->|"/api/brief · /api/match · /api/briefs/.../send"| S["Sourcing<br/>brief · ranking · threads · share link"]
    C <--> H[("SQLite<br/>per-device deals, quotes, floors, briefs, threads")]
    G --> B
    B -->|"/api/tts"| I["edge-tts<br/>9 Indian neural voices + en-IN"]
    I -. "offline" .-> J["Browser speechSynthesis"]
    B --> K{"Verification gate<br/>3-way check + confirm"}
    K -->|Confirm| L["Copy / WhatsApp / Quote Sheet / Order + receipt"]
```

| Layer | Tech | Notes |
|-------|------|-------|
| API | **FastAPI** (53 routes) | quote loop (`/api/draft`, `/api/edit`, `/api/resolve-choice`, `/api/reply`, `/api/readback`, `/api/confirm`, `/api/orders`), buyer reader (`/api/translate-buyer`), shop (`/api/profile`, `/api/floors`, `/api/deals`, `/api/history`), the artisan's home (`/api/artisan/overview`), sourcing (`/api/brief`, `/api/match`, `/api/briefs/…`, `/api/threads/…`, `/api/shared/threads/…`), `/api/schemes`, speech (`/api/tts`, `/api/transcribe`, `/api/glossary`), `/api/health`, `/api/status`. Every data route is scoped by `X-Device-Id`; per-IP rate limits. Full table in [FEATURES.md §4](FEATURES.md#4-api-reference) |
| Storage | **SQLite** | `drafts`, `deals`, `deal_turns`, `orders`, `shop_profiles`, `price_floors`, `declared_ids`, `briefs`, `threads`, `app_secrets` (in the `vyapar_data` Docker volume) |
| Understanding | **Zero-Key Pan-India parser** | spoken numbers (*do, das, pachas…*), native digits in 7 scripts, scales (`सौ` to `करोड़`), trade jargon (`2 kodi`, `zari`), qty × unit price = **order total** (+ optional GST), automatic fallback if optional LLM/Whisper keys are unset or fail |
| Guards | pure-function modules | `verify`, `basis` (per piece / total), `floor`, `deadlines`, `confusables`, `pricing`, `receipt`: each has its own tests |
| Buyer side | `buyer_intents`, `buyer_accept`, `reply` | multilingual intent lexicon, "buyer said yes" handling, the reply the buyer receives in their language |
| Sourcing | `brief`, `matchwhy`, `threads`, `share`, `refdata` | brief parsing, deterministic ranking with reasons, live + simulated threads, HMAC share links; reference data in `data/*.json` |
| Voice out | **edge-tts** Indian neural voices | `hi-IN-SwaraNeural` (HI/HR), `mr-IN-AarohiNeural`, `gu-IN-DhwaniNeural`, `ta-IN-PallaviNeural`, `te-IN-ShrutiNeural`, `bn-IN-TanishaaNeural`, `kn-IN-SapnaNeural`, `ml-IN-SobhanaNeural`, `en-IN-NeerjaNeural`; browser fallback if offline |
| Voice in | **🎤 Speak** (the default where the browser can recognise speech) + **⌨️ Type** (the hands-free call screen is not shown: see CHANGES.md, X1) | Chrome Web Speech with live interim text; typing everywhere else (the phone keyboard's own dictation button works in the box); an optional Whisper backup (`/api/transcribe`) when a key is set. A different speech service is one swappable step: `GET /api/glossary` gives it the trade vocabulary ([docs/PHONE_SETUP.md](docs/PHONE_SETUP.md)) |
| Client | Installable mobile **PWA** (no framework, no build step) | 3-tab trade desk (*Negotiate*, *Deals & History*, *My Shop*) plus `/sourcing`, `/schemes`, `/demo`; `390×844` keyboard UX; primary reviewed languages (`hi, mr, hr, gu`) + collapsible *More languages (beta)*; **Install App**; printable **Quote Sheet / PDF** |

> ℹ️ **Zero-key by design.** Vyapar-Voice boots and runs end-to-end with zero external keys, using the browser's speech recognition (or typing). Everything after the microphone (the parser, the three-way check, the read-back, the receipt) is ours and runs locally.

### 🎙️ Speech: what is used today, and what can be swapped

- **Used today:** the browser's speech recognition (Chrome Web Speech, with interim text) or typing, feeding our zero-key structured quote engine. The parser is hardened for dictation-style output (formatted symbols, commas, `@`, Hinglish, Devanagari/Gujarati/Marathi punctuation) and the 3-way verification gate checks the result. An optional server-side Whisper backup (`POST /api/transcribe`) works when a key is set; it has never been run with a real key.
- **Swappable:** speech recognition is one step. A different speech-to-text service (for example a regional-language one) plugs in at `/api/transcribe` or in the browser; `GET /api/glossary` supplies the trade vocabulary to bias it, and `/noise-test` measures it against the browser's.
- **Later:** for telecom/feature-phone reach, regional ASR/TTS could connect to **BHASHINI** (India's open speech stack) and **VoicERA**. `generate_b2b_draft`, `apply_voice_edit`, `translate_buyer_message` in `app/engine.py`, `/api/transcribe` and `/api/tts` are the clean seams.

---

## 🧪 Automated tests and evaluation

```bash
make test                      # EVERYTHING CI runs: Python tests + Node tests + the dataset gate + the held-out report
make eval                      # the dataset gate alone: exits 1 if wrong-total or silent-guess on dataset/negotiation_gold.jsonl exceeds 2%
make eval-heldout              # the HELD-OUT set (dataset/heldout.jsonl): the same metrics, reported separately; prints "no rows" while it is empty
make eval-buyer                # the BUYER-MESSAGE cases (dataset/buyer_cases.jsonl): terse messages like "150 for 3"; must all pass
make eval-llm                  # rules only vs rules + LLM assist (needs a configured model, SKIPPED without one, not part of make test); docs/LLM_ASSIST.md
make eval-cases                # hand-labelled negotiation cases (evals/negotiation_cases.jsonl): informational per-tag scores
python3 -m unittest discover -s tests -v
node tests/test_call_flow.js && node tests/test_qr.js && node tests/test_story.js
```

> 🧪 **Held-out evaluation (empty today, on purpose).** `dataset/negotiation_gold.jsonl` is synthetic and the parser was tuned against its phrasings, so its 0.0% is not an error rate on real speech. `dataset/heldout.jsonl` is where real measurements go: rows follow `dataset/heldout.schema.json`, **must be written by someone who did not tune the parser**, must not be copied from the synthetic set, and must never be used to tune the parser afterwards (if you look at its failures to fix the parser, those rows are burned: write fresh ones). `make eval-heldout` validates the rows (a row that breaks any of these rules stops the run, with line numbers) and then reports exactly the same metrics as `make eval`, separately. Until rows exist it says so ("no rows") and **no held-out number should be quoted**. See `dataset/README.md`.

> 🧪 **Grow your own buyer test set.** `dataset/buyer_cases.jsonl` keeps terse buyer messages (`150 for 3`, `150 ruppes per piece`, `reduce by 50` …) together with what a person says they mean, and `make eval-buyer` (part of `make test`) fails if the reader gets any wrong. Add every conversation that surprises you: `make read MSG="150 for 3"` shows how we read it, `make add-case` saves one (we show our reading, you say if it is right), and `make import-chat FILE=chat.txt` takes a pasted conversation (`Buyer (English)` / the message, repeated). Messages the reader gets wrong wait in `dataset/buyer_cases_pending.jsonl` until a fix makes them pass. **It is a regression set written by the team that tuned the reader: it is not an accuracy number.** See `dataset/README.md`.

**859 automated tests** (37 Python files plus 3 Node suites) guard the behaviour above. Every file, what it proves:

| File | Tests | What it proves |
|---|---|---|
| `tests/test_engine.py` | 24 | trade glossary conversions (`2 kodi → 40 pieces`, `zari`, `tana bana`), formatted Flow outputs (`"50 pcs @ 15 USD"`, Hinglish/Marathi/Gujarati), statement/counter/acceptance/MOQ wording, slang and `[inaudible]` refusal, `50` vs `15` and `₹` vs `$` read-back survival, 9-language parsing, voice edits, Order Total + GST, buyer translation |
| `tests/test_verify.py` | 10 | `extract_terms` and 3-way `verify_terms` (spoken ↔ English ↔ read-back), corrupted quantity/currency lock, Indian digits, `ek lakh`, `kodi`, `darjan`, `hazaar`, hi/mr/hr/gu, unmentioned lead time |
| `tests/test_confusables.py` | 5 | noisy-room twins (13/30 … 19/90) in English and Indic words, single-question priority, zero false triggers for 12/100/200, `careful_mode=False`, draft update on forced choice |
| `tests/test_price_basis.py` | 42 | the per-piece vs total cue lexicon in hi / Hinglish / mr / gu / en, the `"एक पीस का दाम 800, आठ साड़ियां"` quantity bug, explicit read-back wording, the forced-choice question through `/api/resolve-choice`, the locked send gate, the order guard, and the dataset gate (wrong-total / silent-guess ≤ 2%) |
| `tests/test_floor.py` | 30 | `"650 se kam nahi"` / `"never below 650"` in hi / Hinglish / mr / gu / en (and what is *not* a floor), most-specific-floor and currency rules, lot totals, accepting a counter below the floor, the explicit "sell anyway", the 9-language spoken pack, storage per device and product, and the `409` / `400` server guards |
| `tests/test_deadlines.py` | 41 | `1 Jan tak` in all 9 scripts, year inference, ambiguous dates that ask instead of guess, vague/festival deadlines, urgency, lead-time-vs-deadline feasibility, 3-way date verification, receipt fingerprint |
| `tests/test_buyer_deadline.py` | 30 | the buyer's deadline is understood, every reply is judged *fits / late by N days / you haven't said*, spoken in all 9 languages, survives later buyer messages, and the order records the gap |
| `tests/test_buyer_language.py` | 37 | buyer language detection (en / hi / hi-latn / mr / gu / kn / other), haggling / accept / sample / question / inquiry across languages, Kannada buyer ↔ Hindi artisan cross-language negotiation, the Reply language setting, buyer-language reply plus English copy, verification for both |
| `tests/test_acceptance.py` | 23 | "Ok sure, I will buy it": a 28-phrase yes table and a 24-phrase not-a-yes table (conditions, doubts, refusals, questions, haggling), the deal's last *confirmed* quote restated and never guessed, the no-quote message, all 9 language packs, the whole flow through the API including the floor guard |
| `tests/test_buyer_numbers.py` | 47 | terse buyer numbers: `150 for 3` is unclear and never "150 pieces", `150 ruppes per piece` is a per-piece price, misspelt rupees and dollars, `for` = whole lot / `at` = each, discounts and ceilings are not prices, numbers that are not about the deal are ignored, a Hindi number word inside an English sentence is not a number, every language's sentences have no Latin text, the English question for the buyer, the API and the LLM path, and the whole case tool (`dataset/eval_buyer.py`: add, review, promote, paste a chat, validation) plus the 120+ labelled cases themselves |
| `tests/test_indic_numbers.py` | 18 | every Marathi/Gujarati number 1–99 through the real pipeline, fractions (`સવા`, `दीड`, `पावणे`), fused hundreds, whole spoken sentences |
| `tests/test_receipt.py` | 4 | canonical terms SHA-256 stability, tamper detection, one-way device hashing, IST timestamps, XSS escaping in receipt rendering |
| `tests/test_pricing.py` | 4 | per-device price sanity (`unusual`, `no_history`, `ok`, currency flip, cross-device privacy) |
| `tests/test_sourcing_data.py` | 16 | eight fictional artisans in four crafts (first name only, `sample: true`, no contact fields anywhere), craft keywords en/hi/mr/gu, the reference-data loader (survives the Docker volume), Madhubani / Sikki read back in every script |
| `tests/test_eval_llm.py` | 17 | **the A/B evaluation** (a fake model): wrong_total / silent_guess / over_ask as the dataset gate defines them, a skipped run without a model, a misread covered after a yes, a wrong confirmed suggestion failing the gate, a hallucination refused, no model call for clean rows, the call cap, latency percentiles, a bad held-out file stopping it, the keys left alone |
| `tests/test_llm_expand.py` | 24 | **dev-time expansion** (a fake model): the glossary, paraphrase and disagree modes write only pending / `llm_synthetic` / `needs_native_review` rows to `dataset/review_queue/`, skip what the product already understands, drop a variant whose numbers or cue did not survive, add nothing on a second run, write nothing without a model or on `--dry-run`; the review queue accepts, rejects and edits by rule, refuses an inconsistent gold block, never accepts twice and merges nothing; the runtime never mentions any of it |
| `tests/test_number_lock.py` | 15 | **spoken-number lock + everyday Hinglish numbers**: `ek saree ka 2500, pachees saree` = 25 × ₹2500 (not 1 saree), `ek ka`, `ek saree 2500 ki`, Roman `dhai` / `sava` / `dedh` / `saadhe` / `paune`, `ke saath` is not 60, every spoken number must be used or the quote is held (`409` until answered), quantity / price / ignore answers, and in a reply that carries the buyer's quantity *ek piece ka 2250* is the rate's unit; stoles / dupattas / shawls / kurtas (Hinglish and Hindi forms) read as counts by the quote, the checker and the buyer reader, and a size (*2 meter*) yields to a count |
| `tests/test_llm_assist.py` | 64 | **validated LLM assist and reword** (a fake HTTP client only): a second opinion on every quote that locks the quote when it disagrees (and says *agrees* when it does), the same lock on a reply when it reads the **buyer's** numbers differently (keep / use, no duplicate buyer turn, not asked when the reader asks the buyer), a valid suggestion, a hallucinated number / currency / per-piece-or-total basis rejected, the strict schema, a timeout, the circuit breaker (3 failures, 60 s), the cache (still re-validated), never auto-applied (the draft is the rules' own), no personal field or phone / e-mail / id sent, the `llm` rate-limit bucket, a reword adding *free shipping* (en / hi / mr / gu) or changing a number rejected on the old overwrite path too, the badge and the yes / no card in five languages |
| `tests/test_assist_context.py` | 25 | **the assist is shown our own examples** (fake model, no network): the examples file is in step with its builder, holds only train rows and reviewed failures (never dev / test / held-out), every example passes the app's own checks, a sentence gets the examples of its own script and the meaning of its trade words, they go into the instructions and never into the user's slot, a number copied from an example still discards the suggestion, a missing or broken file or `LLM_ASSIST_EXAMPLES=0` means none, the evaluation leaves those rows out, and the new *ek ka / pe piece* per-piece words |
| `tests/test_sanity.py` | 34 | **the sanity layer (V1)**: a lot total that is not quantity x price is asked about in en / hi / mr / hr / gu and locks the send gate (page and server), zero / minus / absurd size / "free" are asked about, limits are configurable, numbers are Decimal never float, buyer go-aheads (*haan bhej do*, *yes send*) are acceptance and samples are not, the three security headers on every response and the same-origin demo still loads, the Dockerfile is non-root with a HEALTHCHECK, the f-string SQL names come from fixed whitelists, and S1 (no autofocus, demo tools collapsed) |
| `tests/test_thread_desk.py` | 17 | **the artisan desk in a share link (W1)**: every id and handler survives, every new CSS rule is scoped to `body.thread-standalone`, the hi / mr / hr / gu labels, and (headless Chrome at 390 x 844, skipped if Chrome is missing) the request card and the mic on the first screen, the settings collapsed, the Confirm button visible in a fixed bar after a quote, the English reply collapsed, and the two-sided demo and any iframe untouched |
| `tests/test_desk_cleanup.py` | 13 | **X1**: tapping the mic in the reply desk silences the inbox that is reading the request (a real browser, with a check that the test fails without the fix; only the inbox's own reply frame can do it), a desk opened from My Work leads with the negotiation (no registration card on top, the paste box folded, no sample chips) while a brand-new desk still asks for the name once, and the call-flow furniture and demo tools are not drawn (`?tools=1` brings the tools back). Shared browser set-up: `tests/browser_harness.py` |
| `tests/test_mobile_mic.py` | 8 | **X2**: phone microphone fixes — tapping Speak makes one microphone request (`SpeechRecognition.start()` only, no duplicate `getUserMedia` from the hidden noise meter) and opens the keyboard-dictation box cleanly when speech recognition is blocked, insecure or unsupported |
| `tests/test_llm_config.py` | 24 | **provider plumbing and key hygiene**: `LLM_*` wins over the older `OPENAI_*` names and each falls back on its own; speech uses only `ASR_*` (a Gemini-style LLM setup makes no speech request at all, never reaches the speech URL, and the old OpenAI key alone no longer switches speech on); the text-model calls go to the LLM endpoint with the LLM key; `/api/health` shows `llm: {configured, host}` and nothing of the key, path or model; `scripts/llm_ping.py` checks endpoint, model and JSON mode, prints latency and never the key |
| `tests/test_artisan.py` | 31 | **the artisan's own end** (`/artisan`): one read gives the buyers (who is waiting for a reply first, what each asked for, read from their own message), the confirmed orders (each receipt re-checked, tampering shows) and the numbers at the top (real orders only: a SIMULATED order is listed and tagged, never added to the confirmed value); details typed about a buyer are tidied, saved per device and never move an old buyer up the list; a title that is only a price is not used as a name; one device never sees another's; the page writes no markup from data, has no inline handlers, uses only documented routes, works offline, and has every string in en / hi / mr / hr / gu in the right script; a sample artisan's order is a sample whoever typed the reply (never in the real numbers, tagged **SAMPLE**), the sample demo's request read again by the desk on every reload collapses into one **SAMPLE** buyer and never counts as someone waiting, the way in from the demo, the inbox, the proforma and the story page, and `record: false` (translate only); plus the buyer-reader fix this page exposed (*can you do 100 scarves for 2 dollars each* is not an offer of 100, while *can you do 700 for 50 pieces* still is) |
| `tests/test_seller.py` | 17 | **who is selling is on the deal**: the proforma and the WhatsApp summary name the seller (the artisan's own saved profile on their desk, the fictional sample artisan on a sample thread, never the device's profile or UPI under a fictional name), the seller is a snapshot that is not part of the tamper-evident terms (the fingerprint does not change), everything is escaped, an older order still opens, a simulated quote is signed by the sample artisan; the first-run setup card is hidden by default, never in the demo, keeps what is already saved, and exists in en / hi / mr / hr / gu in the right script |
| `tests/test_crafts.py` | 17 | the craft pictures (real small JPEGs, labelled *Illustrative image*, alt text, never attached to a person), every craft's sample requests read cleanly and fit only that craft's artisans, a saree's one standard size is the craft's own and never shown as the buyer's words, Pattachitra named in every language, a request for each new craft goes brief → match → send → simulated quote, the credit and the landing's crafts section |
| `tests/test_brief.py` | 50 | hi / en / Hinglish / mr / gu briefs, numbers never borrowed across fields, the "per piece or total?" choice, deterministic ranking with reasons and tie-breakers, capacity/deadline exclusion, "nothing invented", SAMPLE DATA label, cross-device 404s, XSS-safe page |
| `tests/test_threads.py` | 38 | thread lifecycle, **a quote only after the artisan's confirm gate**, simulated replies through the real pipeline, per-piece / total normalisation, deadline feasibility, Cheapest/Fastest only from data, isolation, hostile text, `postMessage` checks, SIMULATED receipts |
| `tests/test_share.py` (+ `tests/test_qr.js`) | 44 | share links: tampered, expired, wrong-thread and forged tokens, the two things a token may do, rate limits, draft ownership, no leakage, same-browser path unchanged; the dependency-free QR encoder (Reed-Solomon, BCH, golden matrices decoded with an independent decoder) |
| `tests/test_schemes.py` | 16 | official `.gov.in` links and `last_checked`, hi/mr/hr/gu/en text, no promises, never "verified", every caution ends *Check eligibility with your local office*, complete i18n tables, self-declared IDs on quote sheet / thread / order page, a tip that never blocks |
| `tests/test_heldout.py` | 13 | `dataset/heldout.jsonl` is empty and `make eval-heldout` prints "no rows" cleanly; a gate cannot pass on zero rows; invalid rows (bad schema, tuned-on, copied from the synthetic set, duplicates) stop the run; the rule is written in both READMEs |
| `tests/test_glossary.py` | 6 | the speech-vocabulary endpoint (neutral: names no speech provider), no duplicates and a stable order, and the old streaming routes, page and script stay 404 with no streaming field on `/api/health` |
| `tests/test_pages.py` (+ `tests/test_call_flow.js`) | 8 | Speak-first markup (mic before Type, typing box hidden until chosen, no autofocus, `vyaparInputModeV2`), `390×844` CSS, `/demo`, all 20 `/noise-test` prompts and the Browser-vs-typed harness, primary vs beta language honesty, demo docs, Careful-mode UI, Hands-Free Call Mode (transitions, half-duplex, 8 s re-prompts, stop words, forced choice) |
| `tests/test_api.py` | 10 | per-device history isolation, proxy-safe rate limiting, SQLite migration, `/api/orders` + `/order/{id}` isolation, `/api/health`, `/api/draft` `confirm_choices` + `/api/resolve-choice`, receipt tamper detection (skipped when `fastapi` is not installed) |
| `tests/test_landing.py` | 21 | the story page and the routes: `/landing` and `/app` always work, `/` is the story page by default and the product only when `LANDING_AT_ROOT` is explicitly off (a plain local run, `make demo` and Render all open on the story), first-screen comfortable language selector (`vyaparLang`), a `thread` link is always the product so share links and the live-artisan frame keep working, every landing button and internal link resolves, the live product frame is created only when the visitor taps, nothing on the page overclaims (test count, "synthetic dataset", "targets, not results", "our estimate", no third-party speech product named), every statistic has a source link, the manifest opens `/app`, one cache version everywhere |
| `tests/test_story.js` | Node | the buyer view, the artisan inbox and their shared module (frontend only): the four profiles and their craft pictures match `data/sample_artisans.json` and `data/crafts.json` (same lead time, styles, capacity), the inbox strings are complete in en / hi / mr / hr / gu, the pure helpers (delivery line, status), the demo state, no markup is ever written from data, no inline handlers, only our own origin and our own frames are trusted (the one-screen host accepts only two message types from the buyer pane and validates the ids before building a URL), **every `/api` path the pages use is a documented route** (no invented endpoint), neither page can post a quote itself, one cache version for every page and every precached asset, the new files are precached, the main artisan desk keeps its own wording outside thread mode, and the story page's main button opens the one-screen demo |
| `tests/test_release_docs.py` | 14 | the README and FEATURES test counts are the real count, every test file is listed here, **FEATURES.md names every route, table, env var, module, static file and test file that exists** (and no route that does not), `docs/KNOWN_LIMITATIONS.md` says what must be said, the demo script keeps its honesty lines, **the removed streaming-speech integration stays removed (no mention outside the changelog, its files and routes stay gone)**, the changelog covers every task |

---

## 🏆 Finale demo

- **Live deployment:** https://vyapar-voice.onrender.com/ (free instances sleep: the first load may be slow)
- **Demo video:** https://youtu.be/vwILFdDneSI
- **Runbooks and scripts:**
  - [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md): 3-minute Finale stage script with exact timings, plus an optional 60-second sourcing segment
  - [docs/STAGE_CHECKLIST.md](docs/STAGE_CHECKLIST.md): one printable page with the exact phrases to type, in show order, what must appear, and what to tap
  - [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md): what is *not* done or *not* proven (read this before quoting a number)
  - [docs/BACKUP_PLAN.md](docs/BACKUP_PLAN.md): offline Docker, mobile hotspot, stage fallback matrix
  - [docs/PHONE_SETUP.md](docs/PHONE_SETUP.md): iPhone & Android: install the PWA, speak or type
  - [docs/NOISE_TEST.md](docs/NOISE_TEST.md): the noise-test protocol
- **Interactive pages:**
  - `/static/two-sided-demo.html`: the **one-screen demo** and the target of every **Use the product** button on `/landing`: the **buyer view** on the left, the **artisan inbox** on the right, joined by an API-backed request. It embeds the two pages below (in `pane=1` mode, which hides their own headers). `/static/buyer.html` is the **buyer view** on its own (two **sample** artisan profiles, a short request, the response, a counter-offer box); `/static/inbox.html` is the **artisan inbox** (request, summary and **Listen to request** in the artisan's language, and the existing artisan desk embedded for the reply), which the standalone buyer view opens in a second tab. All are plain static pages: no backend route was added for them
  - `/landing`: the story page for a first-time visitor (the problem with sourced statistics, how it works, why it is not just a translator, market and risks, install on a phone, and a **Try it live** button that loads the real product in a phone frame on wide screens). English only. `/` opens it everywhere by default (a plain local run, `make demo`, the Docker image and Render); set `LANDING_AT_ROOT=false` to make `/` the product instead
  - `/app`: the artisan's trade desk, always (the installed app opens here). `/` is the same page only when `LANDING_AT_ROOT` is explicitly off, and a `/?thread=…` link (a share link, or the live-artisan frame) is always the trade desk (**🎤 Speak / ⌨️ Type** modes, **Careful mode** forced-choice twin confirmation, **Start Call** hands-free loop, language selector, 3-way Terms Verified gate, Price Sanity Check)
  - `/sourcing`: the buyer's sourcing desk (brief → ranked sample artisans → threads → quote comparison → accept; live artisan desk; share link + QR)
  - `/schemes`: the scheme passport (static, sourced, **not official**)
  - `/demo`: two-sided split-screen demo (English buyer WhatsApp chat ↔ artisan trade desk via `postMessage`)
  - `/noise-test`: 20-prompt **(A) Browser mic** vs **(B) typed or pasted text** noise harness across quiet / medium / loud, plus CSV export (also where any other speech service is scored)
  - `/order/<uuid>`: server-rendered proforma order confirmation with a **Seller** block (the artisan's saved profile, or the labelled sample artisan), the IST confirmation stamp, terms SHA-256 fingerprint, WhatsApp link and `GET /api/orders/<uuid>/verify`

### Local Docker boot & hotspot tips

```bash
make demo
# or directly:
DEMO_MODE=true docker compose up --build
```

- **Phone hotspot tip:** college/hackathon hall Wi-Fi sometimes blocks `edge-tts` or Chrome Web Speech endpoints. Tethering via a phone hotspot enables the Indian neural voices and live Web Speech; if the internet drops completely, the PWA service worker (`sw.js`, cache `vyapar-voice-shell-v51`) serves cached pages and speaks via the browser's `speechSynthesis` fallback (shown in the top-right status badge via `/api/health`).
- **`DEMO_MODE=true`:** raises per-IP rate limits for back-to-back judge testing without disabling any safety or verification gate.

### Configuration (all optional)

| Variable | Effect |
|---|---|
| `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL` (the older `OPENAI_*` names still work) | the optional text model: any OpenAI-compatible endpoint, Gemini included. Check it with `python3 scripts/llm_ping.py`. Always falls back to the local engine |
| `ASR_API_KEY`, `ASR_BASE_URL`, `ASR_MODEL` | optional server-side transcription. **Separate from the text model**: it never uses an LLM key or URL |
| `SHARE_SECRET`, `PUBLIC_BASE_URL`, `RATE_LIMIT_SHARE` | share links: signing secret (unset → a random one is stored in the database; on a disposable disk a redeploy then invalidates links; change it to revoke all), the host inside the link, and the limit (default 30/min) |
| `DB_PATH`, `VYAPAR_REFERENCE_DIR`, `VYAPAR_TODAY` | SQLite file, reference-data folder, and a fixed "today" (`YYYY-MM-DD`) for rehearsing deadline demos |
| `RATE_LIMIT_TTS`, `RATE_LIMIT_LLM`, `RATE_LIMIT_GENERAL`, `DEMO_MODE` | per-IP limits and the demo switch |
| `LANDING_AT_ROOT` | **on by default**: `/` opens the story page (`/landing`) and the product is at `/app`. Set it to `false` (or `0`, `no`, `off`) to make `/` the product instead. The Dockerfile and `docker-compose.yml` also set it to `true` explicitly. `/app` is the product either way |

The full table with defaults is in [FEATURES.md §7](FEATURES.md#7-configuration).

### Honest limits (short version; the full list is [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md))

- **Speech recognition is the browser's** (with an optional Whisper backup when a key is set). Accuracy on a noisy workshop floor has **not been measured**; the optional OpenAI and Whisper paths were never run with a real key.
- **The evaluation dataset is synthetic**, and the held-out set is empty: no real-speech error rate exists, and none should be quoted.
- **Native-language wording added after the original Hindi / Marathi / Haryanvi read-backs is a first draft** (Gujarati and the beta languages especially); every new string is listed in `CHANGES.md` under "Needs native review".
- **The sourcing artisans are fictional**, and two of the three replies in the demo are **simulated** (labelled so everywhere).
- **No payments, no accounts.** Receipts are proforma records, not contracts. A share link is a **bearer token** (2 hours, one request, two actions). IDs are **self-declared**; the scheme passport is **not official** and its five links still need to be opened by a person.
- "Ok sure, I will buy it" is recognised from a **cautious list of phrases**, not from meaning; its terms come only from the deal's last *confirmed* quote on this device.
- **Deadlines:** exact dates, `kal/parso`, weekdays and `end of month` are resolved; `next week` and festivals are kept as text and flagged for confirmation. Set `VYAPAR_TODAY` to pin "today" when rehearsing.
- **Terse buyer numbers are read from the words around them, in English and Hinglish first.** `150 ruppes per piece`, `3 pieces at 150`, `450 for 3 pieces`, `reduce by 50` and `under 150` are understood; a bare `150 for 3` is flagged as unclear on purpose. Hindi, Marathi and Gujarati cover the common cues only, and the artisan's own reply box still reads a bare `150 for 3` as a quantity of 150 (it shows its usual "double-check" warning about the missing price).
- **Single-node SQLite** (the `vyapar_data` Docker volume); rate limiting is in-process.

## 🗺️ Roadmap (planned: not built, or built but not enabled)

| Item | Status today | What it needs |
|---|---|---|
| **A better speech service** | the browser's recognition is the only one today | the choice of service and its key; the seams are `/api/transcribe`, `GET /api/glossary` (vocabulary hints) and `/noise-test` (to measure it against the browser) |
| **Real-speech evaluation** | `dataset/heldout.jsonl` is empty on purpose | rows written by someone who did not tune the parser (`make eval-heldout`) |
| **Native-speaker review** | all newer hi / mr / hr / gu strings and every beta language are first drafts | a reviewer working through the `CHANGES.md` list |
| **Regional speech for feature phones** | idea only | BHASHINI / VoicERA behind the existing `engine.py` and `/api/tts` seams |
| **Two-phone and link checks** | share link tested in two browser profiles; five scheme links not opened | a person with two phones, and a person who opens the links |

## 🗂️ Project layout

```
vyapar-voice/
├── README.md                 # this file: quick start, 30-second tour, tests
├── FEATURES.md               # the detailed product and feature guide (start here if you are reviewing)
├── CHANGES.md                # change log by task, plus the "Needs native review" list
├── Dockerfile                # python:3.11-slim; ships data/ as /app/reference_data
├── docker-compose.yml        # one service + the SQLite volume (DEMO_MODE and optional Flow env)
├── Makefile                  # make demo / test / eval / eval-heldout / eval-cases / health
├── requirements.txt          # fastapi, uvicorn, httpx, pydantic, edge-tts
├── LICENSE                   # MIT
├── app/
│   ├── main.py               # FastAPI routes, request models, SQLite schema, rate limits, /order page
│   ├── engine.py             # zero-key parser, quote wording, order totals, voice edits, buyer reader, optional LLM
│   ├── languages.py          # 9 language packs, native digits, neural voice map
│   ├── verify.py             # 3-way term verification (spoken vs English vs read-back)
│   ├── confusables.py        # 13/30..19/90 twin detection and forced-choice builders (+ confusables_data.json)
│   ├── basis.py              # per piece vs total cues; the rate-of-one-piece fix
│   ├── floor.py              # floor price guard: "650 se kam nahi", per-product rules, spoken pack
│   ├── deadlines.py          # delivery-date parsing (9 scripts), feasibility, buyer need
│   ├── pricing.py            # per-device price sanity check
│   ├── receipt.py            # canonical terms, SHA-256 fingerprint, device hash, IST stamp
│   ├── buyer_intents.py      # multilingual buyer-intent lexicon (inquiry, haggle, accept, sample, question)
│   ├── buyer_accept.py       # "buyer said yes": last-confirmed-quote restatement packs
│   ├── buyer_numbers.py      # terse buyer numbers ("150 for 3"): price / quantity / discount / ceiling by the words around them, else UNCLEAR + a question for the buyer
│   ├── reply.py              # the reply the buyer receives, in the buyer's language, plus the English copy
│   ├── brief.py              # sourcing: read a buyer brief, rank the SAMPLE artisans with reasons
│   ├── matchwhy.py           # "why this artisan is first" / "why excluded" sentences (en/hi/mr/gu)
│   ├── threads.py            # sourcing threads: quote normalisation, cheapest/fastest tags, simulated scripts
│   ├── share.py              # single-thread share links (HMAC token, 2 hours)
│   ├── refdata.py            # loads data/*.json (also from /app/reference_data in Docker)
│   ├── glossary.py           # trade vocabulary for any speech service (GET /api/glossary)
│   ├── llm_config.py         # the one place the LLM_* / ASR_* settings and the two LLM flags are read
│   ├── llm_assist.py         # optional LLM assist + reword: checked suggestions, never applied (docs/LLM_ASSIST.md)
│   ├── assist_context.py     # the assist is shown a few of OUR labelled examples that look like the sentence (in-context, not training)
│   └── sanity.py             # V1: totals that do not add up, zero / minus / absurd sizes, "free": asked about, never quoted (Decimal)
├── data/                     # sample_artisans.json (8 fictional, 4 crafts), crafts.json, schemes.json (static, non-authoritative)
├── scripts/                  # llm_ping.py (check the LLM endpoint); dev-time only: llm_expand.py + review_queue.py (propose, then a person reviews), build_assist_examples.py (data/assist_examples.jsonl)
├── dataset/                  # negotiation_gold.jsonl (synthetic), heldout.jsonl (empty), eval_engine.py, eval_llm.py (rules vs rules + assist), README.md, review_queue/ (pending LLM rows),
│                             #   buyer_cases.jsonl + buyer_cases_pending.jsonl + eval_buyer.py (the buyer-message dataset you grow yourself)
├── evals/                    # negotiation_cases.jsonl + run_eval.py (informational)
├── docs/                     # DEMO_SCRIPT, KNOWN_LIMITATIONS, BACKUP_PLAN, PHONE_SETUP, NOISE_TEST, GIF + screenshots
├── static/                   # PWA: landing.html (story page), two-sided-demo.{html,js,css} (the one-screen demo), buyer.html + buyer.js (buyer view), inbox.html + inbox.js (artisan inbox), story_common.js + story.css (shared by both),
│                             #      index.html (the artisan desk), app.js, styles.css, sourcing.{html,js,css}, schemes.{html,js}, demo.html, noise-test.html,
│                             #      artisan.{html,js,css} (the artisan's own end), call_flow.js, qr.js, noise_prompts.json, manifest.json, sw.js,
│                             #      img/crafts/ (three illustrations of the demo crafts)
├── tests/                    # 35 Python unittest files + 3 Node suites (test_call_flow.js, test_qr.js, test_story.js)
└── .github/workflows/ci.yml  # runs exactly `make test`
```

> 🗣️ **Language review note:** the original Hindi, Marathi and Haryanvi-aware Hindi read-back templates were authored and reviewed by the team (Haryanvi-aware Hindi uses `hi-IN` recognition and `hi-IN-SwaraNeural` TTS). Gujarati, Tamil, Telugu, Bengali, Kannada and Malayalam templates, and **every string added since**, give pan-India prototype coverage with verified neural voices but **must be reviewed by native speakers before production rollout** (see `CHANGES.md`).

## 🩺 Troubleshooting

- **`localhost:8000` shows a different app / error:** something else already uses port 8000. Stop that service or change `"8000:8000"` in `docker-compose.yml`.
- **No neural voice, only a robotic one:** `edge-tts` needs internet. Offline, the app deliberately falls back to the browser's built-in voice (and stays silent with a notice if no voice for that language is installed).
- **Neural voice missing on a restricted network** (office/college Wi-Fi or a VPN that intercepts HTTPS): `edge-tts` can't reach its speech service there. Try a home network or phone hotspot.
- **Mic button does nothing:** use Chrome, allow microphone access, and open the app via `localhost` or HTTPS. The Quick Test buttons (open `/app?tools=1`) work without any mic, and so does **⌨️ Type**.
- **Install as an app (PWA):** requires `localhost` or HTTPS. Use Chrome's *Install* icon in the address bar.
- **Old page after an update:** the service worker is network-first, but a hard refresh (or "Clear site data") forces the newest `sw.js` cache.
- **A share link says it is not valid:** it expires after 2 hours, is for one request only, and breaks if one character is changed; ask the buyer to make a new one.
