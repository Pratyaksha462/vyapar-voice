# Vyapar-Voice: product and feature guide

> **Who this is for:** a reviewer (human or AI agent) who needs to understand the whole product in one read: what it is for, what every feature does, how it is built, what is real and what is only a sample, which guarantees are enforced by tests, and what is *not* proven.
>
> **Companion documents:** [README.md](README.md) (quick start and the 30-second feature tour) · [CHANGES.md](CHANGES.md) (every change, in order, plus the native-review list) · [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md) (what is *not* done or *not* proven) · [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md) (the 3-minute stage script).
>
> **Status of this document:** written against branch `feat/wispr-flow-engine` (tag `finale-rc1` plus tasks L1–L3 and M1), 2026-12-11. `tests/test_release_docs.py` fails the build if this guide stops listing a route, a table, an environment variable, a module, a test file or a static file that exists in the code, so the reference sections cannot silently go stale.

---

## Contents

0. [Orientation in one minute](#0-orientation-in-one-minute)
1. [The product](#1-the-product)
2. [How it works end to end](#2-how-it-works-end-to-end)
3. [Feature catalogue](#3-feature-catalogue)
4. [API reference](#4-api-reference)
5. [Data model](#5-data-model)
6. [Trust, safety and privacy model](#6-trust-safety-and-privacy-model)
7. [Configuration](#7-configuration)
8. [Languages and voices](#8-languages-and-voices)
9. [Front end](#9-front-end)
10. [Code map](#10-code-map)
11. [Testing, evaluation and evidence](#11-testing-evaluation-and-evidence)
12. [Limitations](#12-limitations)
13. [History: task letters and commits](#13-history-task-letters-and-commits)
14. [Glossary](#14-glossary)
15. [Reviewer checklist: verify the product in ten minutes](#15-reviewer-checklist-verify-the-product-in-ten-minutes)

---

## 0. Orientation in one minute

**Vyapar-Voice is a voice-in, voice-out trade desk for Indian artisans who sell to buyers (often abroad) in English.** The artisan speaks in their own language (Hindi, Marathi, Gujarati, Haryanvi-aware Hindi, plus Tamil, Telugu, Bengali, Kannada and Malayalam in beta). The app turns what was said into a business-English quote, then **reads the exact numbers back aloud in the artisan's language** and will not let the quote be sent until the artisan confirms. A second half of the app lets a **buyer** describe what they need, see ranked artisans (sample data), send the request to several of them, and compare the quotes that come back.

**The one idea everything serves: never guess, always confirm.** A misquote (wrong price, quantity, lead time, or "₹40,000 per piece" when the artisan meant "₹40,000 in total") is the costly error. So wherever the app is unsure it **asks**, in the artisan's language, with a forced-choice card, and it **locks sending** until the answer is given.

**Shape of the system:** FastAPI backend, SQLite, a vanilla-JS installable PWA (no front-end framework, no build step). It boots and works **with zero API keys** (a rule-based engine in `app/engine.py`); OpenAI and Whisper are optional upgrades that fall back silently, with the browser's speech recognition as the one speech step (swappable).

**The four loops, in order of importance:**

| Loop | One line | Where |
|---|---|---|
| **Quote** | speak → English quote + native read-back → 3-way verification → forced-choice cards → confirm → WhatsApp / PDF / order receipt | `/` |
| **Buyer reader** | an English (or Hindi / Hinglish / Marathi / Gujarati) buyer message is summarised for the artisan in their language, with the buyer's intent, deadline and price understood; "Ok, I will buy it" is recognised as a yes | `/` (panel 1) |
| **Sourcing** | a buyer brief is parsed, a "per piece or total?" question is asked if needed, eight **fictional** sample artisans in four crafts (Madhubani painting, Pattachitra painting, Banarasi silk saree, Sikki craft) are ranked with reasons, a request goes to several of them, quotes are compared, one is accepted | `/sourcing` |
| **Guard rails** | floor price ("650 se kam nahi"), delivery deadline feasibility, price sanity check, confusable numbers (15/50), receipts with a tamper-evident fingerprint | everywhere |

**What it is not:** no payments, no accounts, no government verification of anything, not a marketplace of real artisans. See [section 12](#12-limitations).

**Fast ways to check a claim:**

| To check… | Look at |
|---|---|
| a number in this guide (tests, routes) | `make test`; section 4 is enforced against the code by `tests/test_release_docs.py` |
| what a feature promises | its **Tests** line in section 3 → the named test file |
| what was only checked by hand | section 11.3 |
| the honest gaps | [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md) |

---

## 1. The product

### 1.1 The problem

An artisan (a Banarasi silk weaver, a Madhubani painter, a brass-lamp maker) negotiates with buyers over WhatsApp. The buyer writes in English; the artisan is most comfortable in Hindi, Marathi or Gujarati and often cannot proofread an English quote. A single wrong figure (a price off by a factor of ten, "50" heard as "15", a per-piece rate sent as an order total, a delivery date they cannot meet) costs real money and trust. And a small maker has no easy way to find other buyers' requests, compare offers, or learn which government schemes may help.

### 1.2 Who uses it

| Persona | What they do | Entry point |
|---|---|---|
| **Artisan** (the primary user) | reads the buyer's message in their language, speaks a reply, hears it back, confirms, sends | `/` (Negotiate · Deals & History · My Shop) |
| **Buyer** (the second user) | writes a brief, compares ranked artisans, sends a request, accepts a quote | `/sourcing`, and `/demo` for the split-screen story |
| **Live artisan on another phone** | opens a single-thread share link, hears the brief read to them, speaks a quote | `/?thread=ID&share=TOKEN` |
| **Reviewer / judge** | walks the demo, checks the guarantees, reads this file | `/demo`, `/noise-test`, section 15 |

### 1.3 Design principles (each is enforced by tests, not just stated)

1. **Never guess.** Unclear speech produces a question or a refusal ("I couldn't understand… say the product, quantity and price again"), not an invented quote. An existing draft is left untouched.
2. **Hear before you send.** The exact numbers are read back in the artisan's language, and sending (WhatsApp, copy, order) unlocks only after the artisan confirms.
3. **Three ways to check the same terms.** What was *spoken*, what the *English draft* says and what the *native read-back* says must agree (`app/verify.py`); any mismatch locks sending.
4. **Ask with a forced choice, not an assumption.** Confusable numbers (15/50), price basis (per piece / total) and below-floor prices each produce a card the artisan must answer; "haan, theek hai" does not bypass it.
5. **The server enforces what the screen shows.** Confirming, ordering and quoting are re-checked server-side (HTTP 400/409), so a hand-made API call cannot skip a gate.
6. **Label what is not real.** Sample artisans say **SAMPLE DATA**; scripted replies say **SIMULATED**; IDs are **self-declared**; schemes are **NOT OFFICIAL**.
7. **Per-device privacy.** No accounts. Everything is scoped to a random `X-Device-Id`; another device gets 404, never your data.
8. **Zero keys to boot.** Every optional integration falls back silently to the local engine.
9. **Honest evaluation.** The only dataset is synthetic; the held-out set is empty on purpose and no number from it may be quoted until it has real rows.

### 1.4 What is real, sample, simulated or unproven

| Thing | Status | How the user can tell |
|---|---|---|
| Quote parsing, read-back, verification, floor/price-basis/deadline guards, receipts | **Real code, tested** (zero-key rule engine) | n/a |
| The eight artisans in sourcing (first names, crafts, prices, capacities) | **Fictional sample data** | **SAMPLE DATA** label everywhere (API fields and pages) |
| The craft pictures (Madhubani, Pattachitra, Banarasi) | **Illustrations generated for the demo**, not photographs of any real artisan, workshop or product; attached to the craft, never to a person | **Illustrative image** on every card and picture; `illustration_note` in the API |
| Replies from sample artisans | **Scripted** (but run through the real draft + verification pipeline) | **SIMULATED** on thread, quote, order page and receipt |
| The live artisan's quote (this device or via share link) | **Real**, voice- or text-confirmed by a human | **LIVE**; receipt says *voice-confirmed by the artisan* |
| Artisan Card / PM Vishwakarma / GI / Udyam ticks | **Self-declared** claims | always rendered "(self-declared)", never "verified" |
| Scheme passport | **Static, sourced, non-authoritative** | **NOT OFFICIAL** banner, *last checked* date, "Check eligibility with your local office." |
| Speech recognition | The browser's (Web Speech API); an optional server-side Whisper backup that has **never run with a real key**; accuracy on real noisy speech **not measured** | `/noise-test` is a harness, not a result |
| Text-model (LLM) and Whisper-style speech paths | Implemented for any OpenAI-compatible endpoint (OpenAI, Gemini's compatible URL, a local server); tests use fakes and **never a real key** | the LLM needs `LLM_API_KEY` (or the older `OPENAI_API_KEY`); speech needs its own `ASR_API_KEY` |
| Native-language wording beyond the original Hindi/Marathi/Haryanvi read-backs | **First drafts**, pending native review | listed in `CHANGES.md` → "Needs native review" |
| Accuracy on real noisy speech | **Not measured** | `/noise-test` is a harness, not a result |

---

## 2. How it works end to end

### 2.1 Architecture

```mermaid
flowchart LR
    subgraph Client["Browser PWA (vanilla JS)"]
      UI["/  Negotiate · Deals · My Shop"]
      SRC["/sourcing  brief · match · compare"]
      SCH["/schemes"]
      CALL["call_flow.js  hands-free"]
      QR["qr.js  QR encoder"]
    end
    subgraph Voice["Speech in / out"]
      WS["Browser speech recognition / typing"]
      TTS["edge-tts neural voices"]
    end
    subgraph API["FastAPI (app/main.py)"]
      ENG["engine.py  zero-key parser + optional LLM"]
      VER["verify.py  3-way check"]
      GRD["floor · basis · deadlines · pricing · confusables"]
      BUY["buyer_intents · buyer_accept"]
      SRCH["brief · matchwhy · threads · share"]
      REC["receipt.py"]
    end
    DB[("SQLite  per X-Device-Id")]
    REF[("data/*.json  reference data")]
    Voice --> UI
    UI -->|"/api/draft /edit /resolve-choice /translate-buyer"| ENG
    ENG --> VER
    ENG --> GRD
    ENG --> BUY
    SRC -->|"/api/brief /match /briefs/..."| SRCH
    SRCH --> ENG
    API <--> DB
    SRCH --> REF
    UI -->|"/api/tts"| TTS
    UI -->|"/api/confirm /orders"| REC
```

The back end is **one FastAPI module** (`app/main.py`, routes, SQLite access, rate limits) over small, pure-function modules (engine, verify, floor, deadlines, brief, …). The front end is **static files** served from `/static` (service worker `static/sw.js`, network-first, cache name `vyapar-voice-shell-v58`). All state is in one SQLite file, scoped by the `X-Device-Id` header (a random id the browser generates and keeps in `localStorage`).

### 2.2 Journey A: the artisan quotes a buyer

```mermaid
sequenceDiagram
    participant A as Artisan
    participant UI as Browser
    participant S as Server
    A->>UI: pastes/receives buyer message
    UI->>S: POST /api/translate-buyer
    S-->>UI: summary in artisan's language + buyer_entities (product, MOQ, deadline, price, language)
    A->>UI: speaks reply (mic / typing)
    UI->>S: POST /api/draft (transcript, lang, reply_lang, buyer_context, deal_id)
    S-->>UI: English quote, native read-back, verification, price_check, confirm_choices
    UI->>S: POST /api/tts → neural voice reads the numbers back
    opt a card is required
      A->>UI: answers "15 or 50?" / "per piece or total?" / "sell below your floor?"
      UI->>S: POST /api/resolve-choice
      S-->>UI: updated draft and verification
    end
    A->>UI: says "haan, theek hai" or taps Confirm
    UI->>S: POST /api/confirm (409 if below floor and unconfirmed)
    S-->>UI: confirmed → WhatsApp / Copy / Quote Sheet unlock
    UI->>S: POST /api/orders → /order/{id} with SHA-256 fingerprint
```

1. **Read the buyer.** Panel 1 takes the buyer's message (or a quick-test button). `translate_buyer_message` tells the artisan, in their language, what the buyer *means* (inquiry, counter-offer, haggling, acceptance, sample request, question), the product, MOQ, price and deadline, and sets a **"Replying to buyer"** context pill that follows into the reply.
2. **Speak the reply.** Any input path produces a transcript (see F1). `generate_b2b_draft` extracts entities (product, quantity, price, currency, price scope, lead time, deadline, specs, tone).
3. **Hear it back.** The read-back is composed in the artisan's language and spoken by a neural voice. The English quote is highlighted and editable; if the artisan edits the English, the voice reads the edited text.
4. **Verify (3-way).** Spoken ↔ English draft ↔ native read-back, compared field by field. A mismatch locks sending.
5. **Forced-choice cards** appear only when needed, in this order: confusable twin (13/30 … 19/90) → price basis → floor guard. Each blocks the Confirm button until answered.
6. **Guards report, they do not decide.** The price sanity check and the delivery-deadline check show a banner and speak a warning; the artisan chooses.
7. **Confirm.** Voice ("haan, theek hai") or tap. The server stores the draft as confirmed with the confirming transcript, engine and IST timestamp.
8. **Send / order.** Copy, WhatsApp and the printable Quote Sheet unlock. `POST /api/orders` creates an order whose page (`/order/{id}`) carries a **terms fingerprint (SHA-256)**; `GET /api/orders/{order_id}/verify` recomputes it to detect later edits.

### 2.3 Journey B: the buyer says yes (task M1)

Before M1, *"Ok sure, I will buy it"* was summarised as an inquiry and the artisan's reply dead-ended in "I couldn't understand". Now:

1. **Recognition.** `app/buyer_intents.py` treats a decision to buy (EN, Hinglish, Hindi, Marathi, Gujarati phrases such as *I'll take it*, *let's do it*, *sounds good*, *ले लूँगा*, *घेईन*, *લઈશ*) as acceptance, but **never** when the same message contains a condition, doubt, refusal, question mark or haggling (`if`, `but`, `maybe`, `not`, `?`, *अगर*, *नहीं*, *જો* …). A first inquiry (*I want to buy 50 sarees*) stays an inquiry.
2. **Terms from the deal's last confirmed quote, never a guess.** `/api/translate-buyer` looks up the last quote the artisan **confirmed on that deal on this device** (`_last_confirmed_quote`). If it exists and is usable (a price with ₹/$, its per-piece-or-total question answered, not an unconfirmed below-floor price), the reader restates it to the artisan in their language and passes it to the reply as context (`terms_from_last_quote`, `accept_note`). The buyer's own numbers always win; a total stays a total.
3. **Reply.** The artisan says "haan, manzoor hai"; the draft restates the terms and goes through the **same** verification, floor guard and confirm gate as any quote. Acceptance cannot bypass a gate.
4. **No earlier quote?** The artisan is told plainly, and a bare "haan" reply yields *"The buyer has said yes, but there are no confirmed terms on this deal. Please say the quantity, price and lead time."* (in their language) instead of the generic dead end.

Code: `app/buyer_accept.py` (`ACCEPT_PACKS` for 9 languages, `usable_last_quote`), `app/buyer_intents.py`, `app/engine.py` (`_local_translate_buyer_message`, `generate_b2b_draft`), `app/main.py` (`/api/translate-buyer`). Tests: `tests/test_acceptance.py`.

### 2.3b Journey B2: the buyer writes only numbers (task M4)

A buyer who types `150 for 3` has not said what the numbers are. The app no longer guesses: it tells the artisan, in their language, that the message is **unclear** (price or quantity? per piece or total?) and shows an English question to send back. `150 ruppes per piece` is read as ₹150 per piece (and no quantity). `reduce by 50`, `10% off` and `under 150` are a discount and a ceiling, not a price and not a quantity. Details in F10; the labelled cases in F20.

### 2.4 Journey C: sourcing (buyer, one device)

1. **Brief.** On `/sourcing` the buyer types or taps a sample brief (e.g. Hindi *"मुझे 20 मधुबनी पेंटिंग चाहिए, A3 साइज़ में, बजट 30000 रुपये, 15 जनवरी तक, शादी के गिफ्ट के लिए"*). `POST /api/brief` returns a *what I understood* card (craft, size, quantity, budget, deadline, use case) read from hi / en / Hinglish / mr / gu text; numbers are never borrowed across fields.
2. **Forced choice.** If the budget has no basis, the page asks *"₹30,000 per piece, or total for 20 pieces?"*; `POST /api/briefs/{brief_id}/resolve-choice` answers it. Until it is answered the budget is **not compared with any price** (the page shows no ranking, `/api/match` leaves the budget criterion out), and sending the brief is a 409.
3. **Match.** `GET /api/match` ranks the sample artisans deterministically (weights craft 40, style 10, capacity 20, lead time 15, budget 15; criteria the brief does not mention are not scored and the response says so). Ties are broken by budget headroom, lead-time margin, then capacity headroom, then id. Each artisan shows ✓/✗ reasons, a one-sentence **why first** in the chosen language, and non-fits show a one-line **why excluded**.
4. **Send.** `POST /api/briefs/{brief_id}/send` creates one **thread** per chosen artisan (up to 6). At most one may be `live` (a human answers); the others are `simulated`.
5. **Replies.** Simulated artisans answer one after another (`POST /api/threads/{thread_id}/simulate`), each reply produced by a *scripted input run through the real draft and verification pipeline*; if verification fails, there is no quote. The live artisan's desk opens in a second panel; the quote is accepted **only from a draft the artisan has confirmed** (`POST /api/threads/{thread_id}/quote`).
6. **Compare.** `GET /api/briefs/{brief_id}/threads` powers a side-by-side table (per-piece **and** total price, lead time vs the deadline in green/red, *Terms verified (4/4)*, receipt ref). **Cheapest** and **Fastest** tags appear only when two or more real numbers exist (never from ties, gaps or mixed currencies).
7. **Accept / decline / ask.** `…/accept` creates an order and receipt through the existing order pipeline (SIMULATED threads say SIMULATED, never "voice-confirmed"); `…/decline`; `…/question` sends the buyer's question to the live artisan's desk. `POST /api/sourcing/reset` clears this device's briefs and threads (orders and receipts stay).

### 2.5 Journey D: a live artisan on another phone (task L3)

The buyer taps **Share link for another device** on the live artisan's card (`POST /api/threads/{thread_id}/share`) and gets `{url, expires_at}` plus a **QR code** drawn by `static/qr.js` (no library, no network). On the artisan's phone, `/?thread=ID&share=TOKEN`:

- The token is moved out of the address bar at once and sent only as an `X-Share-Token` header.
- It grants exactly two things for **that one thread**: read the brief summary (`GET /api/shared/threads/{thread_id}`) and submit a quote (`POST /api/shared/threads/{thread_id}/quote`); the quote's draft must belong to the *calling* device and have been created after the link.
- The artisan's desk reads the brief to them in Hindi, states the budget both ways, takes a spoken or typed reply, runs the normal confirm gate, and posts the quote. The buyer's **LIVE** card fills in within about 2 seconds.
- Token: HMAC-SHA256 with a 128-bit tag, 2-hour TTL, canonical encoding (a tampered, re-encoded, expired or wrong-thread token is rejected with 403/410), constant-time compare. A shared-link order omits the buyer's ticks and says the quote came through a share link.

### 2.6 Journey E: schemes and "My IDs"

`/schemes` lists five cards from `data/schemes.json` (PM Vishwakarma, ODOP, GI tag, Artisan Card, GeM), each with an official link, a *last checked* date and a **NOT OFFICIAL** banner, in hi / mr / hr / gu / en, each ending *"Check eligibility with your local office."* **My Shop → My IDs** lets the artisan tick what they hold (Artisan Card, PM Vishwakarma, GI-tagged craft, Udyam). Ticks are stored per device and rendered **"(self-declared)"** on the quote sheet, the buyer thread card and the order page. After the first confirmed quote a small, dismissible digital-payments tip appears; it never blocks anything. No eligibility is ever decided.

---

## 3. Feature catalogue

Each entry: **What** the user sees · **How** it works · **Code** · **Tests** · **Limits**. Task letters (A–M) refer to [section 13](#13-history-task-letters-and-commits).

### F1. Voice and text input

- **What:** ways to get a transcript (the no-mic quick tests are behind `/app?tools=1`).
  1. **🎤 Speak** (the default where the browser can recognise speech): Chrome Web Speech (`hi-IN`, `mr-IN`, `gu-IN`, …) with interim text, auto-submit after a 3.5 s pause or on tap.
  2. **⌨️ Type** (the default in browsers without speech recognition, such as Safari and Firefox): type or paste the sentence; the phone keyboard's own dictation button works in the box. Nothing is focused at page load, so the page never jumps (it used to open about 1,000px down); only a tap on **Type** focuses the box, without scrolling. The choice is remembered under a new key (`vyaparInputModeV2`) so every device gets the new default once. See `docs/PHONE_SETUP.md`.
  3. **Recorded audio → `POST /api/transcribe`** (optional Whisper via `ASR_API_KEY`, `ASR_BASE_URL` and `ASR_MODEL` **only**: it never uses the LLM's key or URL, so a Gemini setup for the text model cannot reach a speech endpoint; never run with a real key).
  4. **Hands-free Call Mode** (`static/call_flow.js`; **not shown on screen since X1**: its Start Call button, panel and the noise meter are hidden, the state machine and its Node tests are kept): a pure state machine (`IDLE → SPEAKING_BUYER → LISTENING_REPLY → SPEAKING_READBACK → LISTENING_CHOICE → ASKING_SEND → LISTENING_SEND → SENDING → ENDED`), half-duplex (never listens while speaking), 8 s silence re-prompts, spoken stop words, forced choices spoken and answered by voice. It needs the microphone (it refuses in Type mode and says so).
- **Swappable:** the speech service is one step. A different speech-to-text service plugs in at `/api/transcribe` (server side) or in the browser; `GET /api/glossary` supplies the trade vocabulary to bias it (`app/glossary.py`), and `/noise-test` measures it against the browser's.
- **Code:** `static/app.js`, `static/call_flow.js`, `app/glossary.py`, `app/main.py`.
- **Tests:** `tests/test_pages.py` (Speak-first markup, no autofocus, saved-choice key), `tests/test_glossary.py`, `tests/test_call_flow.js`.
- **Limits:** recognition accuracy is the browser's and is not measured on real noisy audio.

### F2. The zero-key engine (`app/engine.py`)

- **What:** turns a transcript in any of 9 languages (or Hinglish/Roman script) into a structured quote.
- **How:** deterministic rules: spoken numbers (*do, das, pachas, pandrah …*), native digits across 7 Indian scripts, scales (*सौ … करोड़*, *lakh*, *hazaar*), Marathi/Gujarati compound numbers and fractions (*सवा, दीड, पावणे*), trade glossary (`kodi`=20, `darjan`=12, `peti`, `gaj`, `thaan`, `zari`, `tana bana`), currency symbols/words (₹, rupees, $, USD; **INR and USD only**), formatted Flow output (`"50 pcs @ 15 USD"`), wording that matches what was said (statement vs counter vs acceptance vs MOQ), Order Total (qty × unit price, optional GST), voice edits (`POST /api/edit`: *"price 1200 rupees kar do"*), and a refusal for slang/inaudible input. An optional LLM path (`OPENAI_API_KEY`) can enrich results but any failure falls back to the rules.
- **Output (`entities`):** see [section 5.2](#52-the-entities-object).
- **Code:** `app/engine.py`, `app/languages.py` (9 language packs, native digits, voice map), `app/glossary.py` (speech vocabulary hints).
- **Tests:** `tests/test_engine.py`, `tests/test_indic_numbers.py`, `tests/test_api.py`, and the dataset gate (`make eval`).
- **Limits:** the rule set was tuned on the team's phrasings; real-speech coverage is unmeasured (see F20).

### F3. Native-language read-back and neural voice

- **What:** the artisan *hears* quantity, unit price (or total), currency, lead time, deadline and the app-computed order total in their language; "the total was computed by the app" is said explicitly. A replay button and a language-specific voice are provided; the written English quote stays English.
- **How:** read-back text is composed from per-language template packs (never machine-translated at run time); `POST /api/tts` (edge-tts) returns `audio/mpeg`; offline the PWA falls back to the browser's `speechSynthesis`, and if no voice for that language is installed it stays silent with a notice rather than speaking the wrong language. `POST /api/readback` and `POST /api/reply` re-render without re-parsing.
- **Code:** `app/languages.py`, `app/engine.py`, `static/app.js`.
- **Tests:** `tests/test_engine.py`, `tests/test_indic_numbers.py`, `tests/test_pages.py`.
- **Limits:** Gujarati and every later template are first drafts pending native review; neural voices need internet.

### F4. Three-way verification and the send gate (`app/verify.py`)

- **What:** a table (Quantity, Unit Price, Currency, Lead Time, Delivery Date, Order Total …) with the **spoken**, **English-draft** and **read-back** values and a ✓/✗ per row; **Terms Verified (n/n)** or a lock.
- **How:** `extract_terms` re-derives the terms independently from the spoken transcript, the English draft and the native read-back (digits, words, Indic numerals, glossary units), and `verify_terms` compares them. A corrupted quantity, a currency mismatch or an unmentioned lead time yields `verified: false` with a per-row `checks` list and a `summary`. Sending (Copy, WhatsApp, Quote Sheet, order) is unlocked only after the artisan's confirm.
- **Code:** `app/verify.py`; response field `verification` (and `verification_reply` for the buyer-language copy).
- **Tests:** `tests/test_verify.py`, `tests/test_deadlines.py`, `tests/test_buyer_language.py`.
- **Limits:** it checks consistency between the three renderings, not whether the artisan *meant* those numbers; that is what the read-back and confirm gate are for.

### F5. Confusable-number forced choice, "Careful mode" (`app/confusables.py`)

- **What:** in a noisy workshop *fifteen/fifty* (and 13/30 … 19/90) sound alike. When a quantity or unit price is one of these twins, a card asks *"15 or 50?"* in the artisan's language before anything can be confirmed. It is on by default (`careful_mode=true` in the request) and togglable.
- **How:** `confirm_choices` in the draft response lists the pending questions in strict priority (unit price before quantity); `POST /api/resolve-choice` applies the answer (`chosen_term`, `chosen_value`) and regenerates the draft and verification. 12, 100 and 200 never trigger it.
- **Code:** `app/confusables.py`, `app/confusables_data.json` (Indic twin pairs, needs native review), `app/main.py`.
- **Tests:** `tests/test_confusables.py`, `tests/test_api.py`, `tests/test_call_flow.js` (spoken answers).

### F6. Price basis: "per piece or total?" (task B, `app/basis.py`)

- **What:** *"3 साड़ी 40000 रुपये"* has no "each" or "total". Instead of assuming, a 💰 card asks *"₹40,000 per piece, or total for 3 sarees?"*; Confirm stays locked, and *"haan theek hai"* does not bypass it. Adding the cue yourself (*"हर पीस 40000"*) skips the question. Also fixes a real bug where *"एक पीस का दाम 800, आठ साड़ियां"* read the "1" as the quantity.
- **How:** cue lexicons (`UNIT_CUE_RE`, `TOTAL_CUE_RE`, rate-of-one phrases) in hi / Hinglish / mr / gu / en set `price_scope` (`unit` | `total`) and `price_basis_cue`; with no cue and a quantity > 1 the entities get `needs_price_basis: true` and a `confirm_choices` card of kind `price_basis`. `/api/orders` and `/api/threads/{id}/quote` refuse an unanswered basis (400/409). The read-back says explicitly *per piece* or *total*, and says the other figure was computed by the app.
- **Tests:** `tests/test_price_basis.py` (42) and the dataset gate (wrong-total ≤ 2%, silent-guess ≤ 2%; currently 0.0% on the synthetic set).

### F7. Floor price guard (task D, `app/floor.py`)

- **What:** the artisan can say *"banarasi saree 1500 se kam nahi"* (or set a default in **My Shop → Never go below**). If a later quote is below the floor, a red ⚠️ card is shown and **spoken**; Confirm is locked until the artisan taps **Yes, sell at ₹1200** or changes the price.
- **How:** `parse_floor_command` understands "never below / se kam nahi / कमी नको / …" in hi, Hinglish, mr, gu and en (and ignores *minimum order 50 pieces*). Floors are stored per device and product (`price_floors`; `"*"` means all products) and applied with the most-specific rule and currency match; lot totals are compared per piece; the price-basis question is answered first; accepting a buyer's counter below the floor also asks. The override is `floor_confirmed_price` (a *lower* price asks again). Server guards: `POST /api/confirm` returns **409** and `POST /api/orders` returns **400** for an unconfirmed below-floor quote; thread quotes are refused too.
- **API:** `GET/POST/DELETE /api/floors`, `PUT /api/profile` (`price_floor`), floor commands inside `/api/draft`.
- **Tests:** `tests/test_floor.py` (30).

### F8. Delivery deadlines and feasibility (tasks I, `app/deadlines.py`)

- **What:** *"12 sarees 1 Jan tak chahiye"* → `Delivery By: 1 January 2027`, read back as a date in the artisan's language and shown as a **Delivery Date** verification row. The date's digits are never taken as a quantity. When a lead time is also given the app compares: green **✅ Meets the buyer's deadline, N days to spare** or red **⛔ N days after the buyer's deadline** (also spoken).
- **How:** `find_deadline` resolves exact dates in all 9 scripts (year inferred as the next occurrence; `VYAPAR_TODAY=YYYY-MM-DD` pins "today"), weekdays, *kal/parso*, *end of month*; ambiguous input (`5 Dec`, `3/4`, `31 Feb`, *next week*, festivals) is **kept as text and flagged to confirm** instead of guessed. `buyer_need` stores the buyer's own deadline from the buyer reader and survives later messages in the same deal; `assess_delivery` yields `delivery_check`. Urgent phrases flag urgency.
- **Tests:** `tests/test_deadlines.py` (41), `tests/test_buyer_deadline.py` (30).
- **Limits:** vague-phrase parsing is hi/mr/gu/en only.

### F9. Price sanity check (`app/pricing.py`)

- **What:** if a new unit price is far from what this device usually quotes for the same product, a banner and a spoken question appear (*"Usually about … Is that right?"*).
- **How:** median of the last 10 confirmed quotes for the same product on this device; `unusual` if the price is more than 3× or less than ⅓ of it, or the currency differs from the usual one; `no_history` otherwise (and never leaks across devices). It informs; it does not block.
- **Tests:** `tests/test_pricing.py`.

### F10. Buyer reader (`translate_buyer_message`, `app/buyer_intents.py`)

- **What:** panel 1 shows the buyer's message, a **"Buyer wrote: हिंदी/मराठी/ગુજરાતી/English"** chip and a spoken summary in the artisan's language that says what the buyer *means*: a haggle at ₹700 is "an offer of ₹700", never agreement to ₹800; *"ठीक है, पर दाम कम करो"* is haggling, not a yes.
- **How:** language detection (en / hi-Deva / hi-Latn / mr / gu / other), a multilingual intent lexicon (inquiry, haggling, acceptance, sample request, question, price question) with priority rules, `buyer_entities` as reply context (`_apply_buyer_context`): product, MOQ, price, deadline carry into the reply (a stance of *accept* carries price/timeline/quantity from context). **Reply language** (`reply_lang`: *Same as buyer* / English / हिंदी / मराठी / ગુજરાતી) controls what the buyer receives: the quote appears in the buyer's language with the **English copy** beneath, both highlighted and both verified; Roman-script Hinglish buyers get English; languages without a template get English with a note.
- **Tests:** `tests/test_buyer_language.py` (37), `tests/test_buyer_deadline.py`, `tests/test_acceptance.py`.

**Terse numbers (task M4, `app/buyer_numbers.py`).** The reader no longer turns a bare number into "N pieces" (a silent guess: `150 for 3` used to become 150 pieces and `reduce by 50` 50 pieces). Each number's role comes from the words around it: a currency, `per piece`, `each` or `at` makes it a price (`at` means each, `for` means the whole lot); `need`, `nos` or a unit word make it a quantity; `reduce by`, `off` or `%` make it a discount; `under`, `max` or `up to` make it a ceiling; samples, order numbers, phone numbers and a Hindi number word inside an English sentence (`do you make…`) are ignored; dozens become counts. Anything still ambiguous (`150`, `150 for 3`, `3 x 150`, `50 pieces, 800`) is **flagged, not guessed**: the artisan hears (in their language, numbers only, no Latin text for the voice) that it is unclear and to ask the buyer, the response carries `clarify_question_en` (English, for the buyer: *Just to confirm what you meant by "150 for 3": which number is the price and which is the quantity, and is the price per piece or the total?*), the existing warning line shows it as *Ask the buyer: …*, and the intents include `unclear_numbers`. Misspellings such as `ruppes`, `rupes`, `rupiya`, `dolars` and the price mark `150/-` are understood, and the artisan's reply box now reads `3 pieces at 150` (it used to drop the price). New additive response fields on `/api/translate-buyer`: `buyer_numbers`, `clarify_question_en`, `number_note`. Tests: `tests/test_buyer_numbers.py`. Limits: English and Hinglish are covered most; Hindi, Marathi and Gujarati get the common cues; the artisan's own reply box still reads a bare `150 for 3` as a quantity of 150.

### F11. Buyer says yes (task M1)

Described in [section 2.3](#23-journey-b-the-buyer-says-yes-task-m1). Tests: `tests/test_acceptance.py` (23): a 28-phrase yes table, a 24-phrase not-a-yes table, last-quote rules (unconfirmed / unanswered basis / below-floor / other device are ignored; total stays total), the no-quote message, all 9 language packs, and the whole flow through the API including the floor guard.

### F12. Deals, history, shop profile, quote sheet

- **What:** **Deals & History** keeps one thread per buyer (`deals` + `deal_turns`) with the conversation log; **Recent Quotes** shows the newest 8 quotes *of this device* and reloads one into the draft card; **My Shop** stores shop name, owner, city, UPI ID, GSTIN, GST %, price floor and the self-declared IDs; a formal printable **Quote Sheet / PDF** (`@media print`) carries the shop details, order total and ID badges. **First run (task M13):** a fresh desk with no profile shows one small card at the top of Negotiate, asked once: *your name or shop name*, *your craft and place* (saved in the existing city / craft cluster field), *UPI ID (optional)*, in the desk's language (hi / mr / hr / gu / en; the beta languages show English). It saves through the same `PUT /api/profile`, keeps everything else already saved (GSTIN, GST %, floors, IDs), is never shown inside the demo's embedded artisan pane (that artisan is a fictional sample), and **Not now** is remembered on the device.
- **API:** `GET/POST /api/deals`, `GET /api/deals/{deal_id}`, `GET /api/history`, `GET/PUT /api/profile`.
- **Tests:** `tests/test_api.py` (per-device isolation, migration), `tests/test_schemes.py` (IDs on the quote sheet).

### F13. Orders and tamper-evident receipts (`app/receipt.py`)

- **What:** `POST /api/orders` turns a *confirmed* draft into an order (400 if unconfirmed, unanswered basis or unconfirmed below-floor). `/order/{order_id}` is a server-rendered, print-friendly **proforma** with: terms, IST voice-confirmation stamp, one-way **device hash**, **terms SHA-256 fingerprint**, receipt ref and a WhatsApp link. `GET /api/orders/{order_id}/verify` recomputes the fingerprint and reports `match` / tamper.
- **How:** `canonical_order_terms` → `compute_terms_fingerprint` (SHA-256 over canonical quantity, price, currency, lead time, total, product, delivery) → `compute_receipt_ref`. All rendered values are HTML-escaped. Orders created from simulated threads are stamped **SIMULATED**. **Who is selling (task M13):** the proforma and the WhatsApp summary carry a **Seller** block taken at the moment the order is made (a snapshot in `orders.seller`, not part of the fingerprint): on the artisan's own desk it is their saved profile (name, place, GSTIN typed in by them and labelled as not checked by Vyapar-Voice); on a sample artisan's thread it is the fictional sample artisan with a **SAMPLE ARTISAN** tag, and the device's own UPI is not printed under that name. An order made before this existed has no seller block and still opens. A simulated quote's English draft is signed by the sample artisan.
- **Tests:** `tests/test_receipt.py`, `tests/test_api.py`, `tests/test_threads.py`.
- **Limits:** a proforma record, **not** a contract, signature, or e-invoice.

### F14. Sourcing: brief parsing and matching (tasks K1, K2, L1)

See [section 2.4](#24-journey-c-sourcing-buyer-one-device). Modules: `app/brief.py` (`parse_brief`, `match_artisans`, deterministic `_rank_key`), `app/matchwhy.py` ("why first" and "why excluded" sentences in en/hi/mr/gu), `app/refdata.py` (loads `data/*.json`, also from `/app/reference_data` in Docker because the SQLite volume hides `/app/data`), data `data/sample_artisans.json`, `data/crafts.json`. Tests: `tests/test_sourcing_data.py` (16), `tests/test_brief.py` (50).
Sample-data rules enforced by tests: six **fictional** artisans, **first name only**, `sample: true`, **no phone, address, photo or contact field anywhere**, round plausible prices, `self_declared_ids` only; every response carries the **SAMPLE DATA** label.

### F15. Sourcing: threads, quotes and comparison (task K3, `app/threads.py`)

See [section 2.4](#24-journey-c-sourcing-buyer-one-device) steps 4–7. `normalise_quote` converts every quote to **per piece and total** for comparison; `compute_tags` assigns **Cheapest/Fastest** only from real data; `simulated_reply_script` holds the scripted replies (each run through the real pipeline). Status machine in [section 5.3](#53-thread-lifecycle). Tests: `tests/test_threads.py` (38).

### F16. Single-thread share link and QR (task L3, `app/share.py`, `static/qr.js`)

See [section 2.5](#25-journey-d-a-live-artisan-on-another-phone-task-l3). The QR encoder (byte mode, error-correction level L, versions 1–40, Reed-Solomon, BCH format/version bits, all 8 masks scored) is hand-written (no dependency) and its golden matrices were decoded with an independent decoder. Tests: `tests/test_share.py` (44), `tests/test_qr.js`.
**It is a bearer token**: anyone holding the link can read that one request and send one quote until it expires; there is no per-person invite and no revoke button (changing `SHARE_SECRET` kills all links).

### F17. Scheme passport and My IDs (task K4, `data/schemes.json`)

See [section 2.6](#26-journey-e-schemes-and-my-ids). The page builds from `GET /api/schemes` and writes **no HTML from the data** and **no eligibility logic**. Tests: `tests/test_schemes.py` (16): every scheme has an official `.gov.in` link and `last_checked`, hi/mr/hr/gu/en text, no promises, never "verified", every caution ends *Check eligibility with your local office*.
**Open item:** `india.gov.in` and `handicrafts.gov.in` timed out from the build machine and the facts are not machine-verified; a person must open the five links before release.

### F18. Offline-tolerant PWA

- **What:** installable (manifest + `beforeinstallprompt`), mobile-first (`390×844` keyboard UX), three tabs, primary reviewed languages (hi, mr, hr, gu) plus a collapsible *More languages (beta)*, an online/offline badge fed by `/api/health`.
- **How:** `static/sw.js` is network-first for pages and caches the shell only; **its cache name must be bumped whenever any static file changes** (currently `vyapar-voice-shell-v58`; asset URLs carry `?v=58`). Everything that reads or writes data needs the server.
- **Tests:** `tests/test_pages.py`, `tests/test_release_docs.py` (no stale version quoted).

### F21. Buyer → artisan story (tasks M7 and M8): the **Use the product** experience

- **What:** one short, visible story for a live demo, on **one screen**. **1)** a buyer sees four **sample** artisan profiles in three crafts (Meera and Anju, Madhubani; Lipika, Pattachitra; Rekha, Banarasi silk saree: an **Illustrative image** of the craft, craft, location, typical lead time, styles, a short description, each tagged **SAMPLE DATA**) and chooses one; **2)** picks or writes a short request and reviews what the app understood (the budget question *per piece or in total?* is asked before anything is sent); **3)** sends it (**Request sent to the demo artisan**); **4)** the **artisan pane** opens the request by itself: a **Sample artisan** label, the buyer's message, a **summary in the artisan's language** (hi / mr / hr / gu, with an English caption) and **Listen to request** (read aloud by itself only the first time the request is opened, never again after Back or a reload, and silenced when the page is left); **5)** the artisan replies in the **existing artisan desk, embedded** (in thread mode it is simplified to a mic, a text box, the read-back and **Confirm & send quote to buyer**; the read-back, 3-way verification, floor / deadline guards and the confirm gate are unchanged); **6)** the buyer pane shows the confirmed response (per piece, total, lead time against the deadline, *Terms verified*, receipt ref) and a **counter-offer or question** box whose message reaches the artisan pane as a **Buyer follow-up** (re-summarised in the artisan's language). **7)** when the reader cannot tell what a buyer's numbers mean (*150 for 3*), the artisan pane shows **Ask the buyer** with the English clarifying question already typed in (editable; Send or Copy); it goes to the buyer's pane through `POST /api/threads/{id}/ask-buyer` (task M9), where the buyer sees *Meera asks you* and answers with the box above.
- **Pages:** `static/two-sided-demo.html` (+ `.js`, `.css`) is the one-screen host: two iframes, `buyer.html?pane=1` and `inbox.html?pane=1`, joined by same-origin `postMessage` (`demo_request_ready`, `demo_reset`; the host trusts only our own origin **and** the buyer frame, and checks the ids are integers before building the inbox URL). `static/buyer.html` + `buyer.js` and `static/inbox.html` + `inbox.js` also work **on their own**: the buyer view's **Open artisan inbox** opens the inbox in a second tab (an in-page, same-tab fallback and a one-click way back if the browser blocks it). The story page's **Use the product** buttons open the one-screen host.
- **How (all API-backed, nothing new on the server):** the buyer pane calls `POST /api/brief`, `POST /api/briefs/{id}/resolve-choice`, `GET /api/match` (a fit check), `POST /api/briefs/{id}/send` with **one** artisan as `live_artisan_id`, `POST /api/threads/{id}/question` (the counter-offer) and polls `GET /api/briefs/{id}/threads`, the thread flow the sourcing desk uses. The artisan pane reads `GET /api/threads/{id}`, summarises with `POST /api/translate-buyer`, speaks with `POST /api/tts` (then a browser voice, like the product) and embeds `/app?thread=ID&embedded=1`; when the desk posts the confirmed quote it sends `thread_quote` to the inbox page, which accepts it only from our own origin **and** our own frame. `static/story_common.js` holds the profile and request content, the inbox strings, the pure helpers and the demo state; `static/story.css` the layout (it reuses the product's theme, buttons and language pills).
- **Thread mode in the artisan desk (`static/app.js`, `static/styles.css`, task M8):** opened with `?thread=ID` the desk adds `thread-mode` and `embedded` classes, hides the cards the inbox already shows (buyer message, manual box, deal bar, language switcher, tips), makes the mic the main control, relabels the text button *Create quote from text* and the confirm button *Confirm & send quote to buyer*, starts a fresh local deal (never a stale one), uses the buyer's latest follow-up as the message to answer, and hides the send actions once the quote is sent. **Outside thread mode the desk is unchanged** (its button text, placeholder, header, tabs and language pills; a test pins this).
- **Frontend-only parts, labelled as demo state:** the two profile cards' text (facts copied from `data/sample_artisans.json`, the descriptions written for this page), and the saved "which request is this demo about" (`localStorage` key `vyaparStory`). Nothing claims a real artisan received anything; the pages say the artisans are fictional and that the reply comes from whoever plays the artisan.
- **Limits (see `docs/KNOWN_LIMITATIONS.md`):** both panes must be in the **same browser** (one device id); for a second *device* use the sourcing desk's share link. The pages are served by the static mount (`/static/two-sided-demo.html`, …), so there is no short URL. The buyer view and the follow-up strings are English only; the inbox strings in hi / mr / hr / gu are first drafts that need native review.
- **Tests:** `tests/test_story.js` (profiles equal the data file, inbox strings complete, no markup from data, only documented endpoints, only our own origin and frames trusted, the host's message whitelist, one cache version, files precached, the desk keeps its wording outside thread mode); `tests/test_landing.py` (the story page's main button opens the one-screen demo).

### F22. The artisan's own end (task M14): `/artisan`, **My Work**

- **What:** the artisan's end of the product, separate from the sample demo (which stays as it was). It answers what an artisan opens the app for: *who is waiting for my reply, who are my buyers, what did I confirm?* Three views under four numbers: **Today** (needs your reply, latest orders), **Buyers** (a card per saved negotiation: name, place, what they asked for in their own words, last message, orders and value; open one for the conversation, the orders with them and a small form for what you know about them: name or company, city or country, a private note) and **Orders** (every confirmed order: product, quantity, price, total, lead time, delivery date, receipt reference with a **Receipt checked** badge, the proforma link). The big green **Reply to a buyer by voice** button is always on screen and goes to the desk. **Ways in:** the **📋 My Work** badge in the desk's header, an amber link in the one-screen demo's header (and its footer), **Open My Work** in the artisan inbox once a reply is sent (`target="_top"`, so it leaves the demo's frame), a **My Work** button on every proforma (it says *Back to My Work* when you came from there), and the story page's footer and artisan call to action; **Reply** on a buyer opens that buyer's saved negotiation in the desk (`/app?deal=ID`), and the desk has a **My Work** link back.
- **The four numbers:** *waiting for your reply*, *orders confirmed*, *confirmed value*, *buyers*. They count **real orders only**: a **sample** order is listed and tagged (**SIMULATED**, scripted by a sample artisan, or **SAMPLE**, typed by a person playing a fictional sample artisan: its seller is the sample artisan) and shown as "+N sample", never added to the value or the count. The same holds for buyers: on the one device that is both buyer and artisan (the demo), the desk reads the sourcing request again on every load and saves each read; `GET /api/artisan/overview` recognises those copies by their text, keeps the one that got furthest, marks it **SAMPLE**, and never counts it as someone waiting ("Buyers 0, +1 sample"). The inbox's own summary call sends `record: false` so it saves nothing at all. Waiting = the last message in a saved negotiation is the buyer's and it is not confirmed yet.
- **How:** one read, `GET /api/artisan/overview` (device-scoped like every list; nothing invented: what a buyer asked is read from their own saved message). The only write is `PUT /api/deals/{deal_id}/buyer`, three additive columns on `deals` (`buyer_name`, `buyer_place`, `buyer_note`). A buyer with no name is shown by the deal's title; a title that is only a price (`$2`) is replaced by the buyer's first words. Every receipt is re-checked when the list is read (a changed order shows *Receipt does not match*). An order made from a sourcing request is labelled with that request. The page is built without markup written from data, in hi / mr / hr / gu / en (the desk's own language setting), and is part of the offline shell.
- **What it does not have, on purpose:** no buyer accounts, contact numbers or identity checks (a buyer here is a saved negotiation plus what the artisan typed), no payments, nothing shared between devices.
- **Tests:** `tests/test_artisan.py`. **Limits:** see `docs/KNOWN_LIMITATIONS.md`.

### F23. Validated LLM assist and reword (task U1, `app/llm_assist.py`, `docs/LLM_ASSIST.md`)

- **What:** two optional, **off-by-default** uses of a language model on top of the rules, neither able to change a number. **Assist** (`LLM_ASSIST=1`): a **second opinion on every quote with a number**; when it reads the numbers differently the quote is **locked** (a `second_opinion` hold, also refused by `/api/confirm`) until the artisan picks a reading (when the rules asked the artisan to repeat, the yes / no card below is used). The model is asked for the terms as strict JSON `{quantity, unit, price, currency, price_basis, lead_days, product, intent}`. The answer is checked against what was said, and a surviving suggestion comes back as `assist_suggestion` beside the rules' own, untouched reading. The desk shows a card with a **spoken yes / no question** in hi / mr / hr / gu (tap or voice); only a yes sends one plain sentence built from the confirmed terms (`assist_confirmed: true`) through the normal route, so the read-back, the three-way check, the forced choices and the send gate all apply. **Reword** (`LLM_REWORD=1`): the model's English quote and read-back may replace the plain ones only if the set of numbers, currencies and months is the plain text's and no promise (shipping, free, discount, guarantee, advance, payment terms, in en / hi / mr / gu) was added; one failure keeps both plain texts. The same check guards the buyer-message summary. Header badge: **LLM assist: ON / OFF** (from `/api/health` `llm.assist`).
- **How:** `validate_slots`: exact keys and types; every number must be in the transcript as the engine reads it (digits, seven native scripts, number words, scale words, dozens; weeks and months become days only when said); a currency only if named; `price_basis` `unit` / `total` only if said out loud, else `unknown`. Any failure discards the whole suggestion. The call: temperature 0, 3 s timeout, SHA-256 cache (the answer is re-validated on every use), circuit breaker (3 failures in a row switch it off for 60 s, then one trial), inside the existing `llm` rate-limit bucket (`/api/draft`, `/api/translate-buyer`). Only the spoken text is sent, after removing e-mails, links, UPI ids, phone numbers and long ids; no profile, name field or id. The assist is not offered for a buyer's *which number is the price* doubt (that question belongs to the buyer).
- **Tests:** `tests/test_llm_assist.py` (fake HTTP client only): a valid suggestion, a hallucinated number rejected, a timeout, the breaker, the cache, never auto-applied (the draft is the rules' own and no draft is confirmed), no personal field sent, free shipping and a changed number rejected in a reword, the existing overwrite path guarded, the card and its five-language strings. Run end to end in a real browser against a fake endpoint.
- **Our data in the prompt (U5):** the assist is also shown up to four labelled examples that look like the sentence (from `data/assist_examples.jsonl`, built by `scripts/build_assist_examples.py` from the *train* rows only) and the meaning of its trade words (*kodi = 20*); the checks are unchanged, so a number copied from an example is thrown away. This is in-context learning, **not training**: no model is trained or changed.
- **Limits:** the privacy trade-off (a spoken name cannot be removed), and the model cannot help where the rules' own number reading fails (a number word the engine does not know is not "in the transcript"). See `docs/KNOWN_LIMITATIONS.md`.

### F24. Dev-time expansion and the review queue (task U2, `scripts/llm_expand.py`, `scripts/review_queue.py`)

- **What:** two developer scripts that use the configured model to *propose* material for people to review, with **no runtime code**: nothing under `app/` or `static/` imports or reads any of it. `llm_expand.py glossary` proposes craft / unit / number-word candidates per language (skipping what the product already understands); `paraphrase` makes variants of seed utterances that keep the seed's gold labels (a variant is kept only if its numbers, currency and per-piece / total cue are still said, by the same validator as the assist; the rules' misreads are flagged); `disagree` queues utterances where the rules and the model read the numbers differently, or where the model's reading failed the checks.
- **Where it goes:** only `dataset/review_queue/*.jsonl`, every row `status: pending`, `source: llm_synthetic`, `review: needs_native_review`. `review_queue.py` lists, shows, edits, accepts and rejects. **Accepting** appends one line to `dataset/glossary_additions.jsonl` (a list for a person to apply by hand) or one gold-format line to `dataset/failures.jsonl` (read by `make eval-llm`; a development set, never the held-out set), marks the row, refuses an inconsistent gold block, needs the true reading for a disagreement and never accepts twice. **Never auto-merged**: the language packs, `data/`, the gold set and the held-out set are not touched, and accepted rows stay `needs_native_review` unless a reviewer says a native speaker looked.
- **Safety:** no model configured means nothing is written (exit 2); `--dry-run` calls nothing; a cap on model calls per run; the model sees only the seed utterances or the vocabulary requests the script builds.
- **Tests:** `tests/test_llm_expand.py` (fake model): the three modes, pending / llm_synthetic / needs_native_review, no duplicates on a second run, only the queue directory written, nothing merged, accept / reject / edit rules, and a check that the runtime never mentions any of it.

### F25. A/B evaluation of the assist (task U3, `dataset/eval_llm.py`, `make eval-llm`, `docs/LLM_ASSIST.md`)

- **What:** the rules alone against the rules plus the assist, on `dataset/negotiation_gold.jsonl`, `dataset/failures.jsonl` and `dataset/heldout.jsonl` (validated first). The assist arm uses the app's own decision (`llm_assist.assist_for_draft`) and simulates a yes (every shown suggestion by default, the worst case; `--confirm correct` is a careful artisan, an upper bound). It prints `wrong_total`, `silent_guess` and `over_ask` for both arms, the coverage of previously unknown phrasing (the rows the rules could not read or misread, read correctly after a yes), suggestions shown / right / wrong / refused, and the model's latency p50 / p95.
- **Gate:** exits 1 if the assist increases `wrong_total`; warns if `silent_guess` rises; exits 2 on a bad held-out file; prints `SKIPPED` and exits 0 without a configured model (it never invents a result). Not part of `make test` (it spends model calls; `--max-calls`, default 200).
- **Honest limit:** the gold set is read perfectly by the rules, so the assist is never asked about it (checked by a test); the figures that matter come from `failures.jsonl` and the held-out set, and with none of those rows it says so.
- **Tests:** `tests/test_eval_llm.py` (fake model): the scoring definitions, a skipped run, a covered misread, a wrong suggestion that fails the gate (and passes with `--confirm correct`), a hallucination refused, no call for clean rows, the call cap, latency, a bad held-out file, keys left alone, the rules arm independent of the environment.

### F19. Demo and judge tooling

- **`/landing`** (task M5): a story page for a first-time visitor, with a drawing of the "fifty or fifteen?" moment (labelled *Illustration of the real flow*) and, on screens 900 px or wider, a **Try it live** button that loads the real product (`/app`) in a phone-sized frame only after a tap (so no microphone prompt or autofocus happens unasked). Statistics carry source links; the market funnel's last bar and the pilot targets are labelled *our estimate* and *targets, not results*. `/` opens it everywhere by default (task M6: a plain local run, `make demo`, Docker and Render; set `LANDING_AT_ROOT=false` to make `/` the product). Its main **Use the product** buttons open the **one-screen buyer + artisan demo** (F21, tasks M7 and M8; the link carries `?new=1` so a visitor from the story page starts a fresh demo), and the artisan app stays one click away (**Open the artisan app**, and the installed app still opens `/app`); the stage demo should use `/static/two-sided-demo.html`, `/demo` or `/app`. `tests/test_landing.py` (21).
- **`/demo`**: two-sided split screen: an English buyer's WhatsApp-style chat ↔ the artisan's desk, linked by `postMessage` (origin and frame checked).
- **`/noise-test`**: 20 prompts × (A) Browser mic, (B) typed or pasted text (also where any other speech service is scored) across quiet/medium/loud, with CSV export (`static/noise_prompts.json`, `docs/NOISE_TEST.md`).
- **`DEMO_MODE=true`**: raises per-IP rate limits for back-to-back judge testing without disabling any gate.
- **Docs:** `docs/DEMO_SCRIPT.md` (3-minute stage script plus a 60-second sourcing segment), `docs/BACKUP_PLAN.md` (offline Docker, hotspot, fallback matrix), `docs/PHONE_SETUP.md` (install and use on a phone), `docs/NOISE_TEST.md` (the noise protocol).

### F26. Sanity layer, buyer go-aheads, headers and a non-root container (task V1, `app/sanity.py`)

- **What:** a quote whose numbers do not add up is asked about, never quoted. *"50 pieces, 15 each, 100 total"* gives the forced choice **"₹15 each (₹750 total) or ₹100 total?"** in the artisan's language; the terms are not marked verified and Confirm, order creation and thread quote stay locked (page and server) until it is answered. A **zero**, a **minus**, a quantity over 1,000,000, a per-piece price over ₹1 crore (`SANITY_MAX_QUANTITY`, `SANITY_MAX_UNIT_PRICE`) and **"free" / "muft"** with a quantity each ask "is that right?" instead of quoting. All numbers are exact `Decimal`.
- **Buyer:** *"haan bhej do"*, *"ok bhej do"*, *"yes send"*, *"हो पाठवा"*, *"હા મોકલો"* are acceptance; *"yes, send a sample"* is a sample request, not an order; a terse *"150 for 3"* is a question.
- **Around it:** `X-Content-Type-Options`, `Referrer-Policy` and `X-Frame-Options: SAMEORIGIN` on every response; the image runs as the user `app` with a `HEALTHCHECK` on `/api/health` (a one-shot `data-perms` compose service re-owns an old root-owned data volume); the two f-string `ALTER TABLE` statements take their column names from fixed lists; the demo chips are collapsed by default.
- **Tests:** `tests/test_sanity.py`. **Needs native review:** the hi / mr / hr / gu questions (CHANGES.md item 12).

### F27. The artisan desk in a share link (task W1, `body.thread-standalone`)

- **What:** opened on its own at 390 x 844, a share link shows, top to bottom: the **request card** (heading, the buyer's request in the artisan's language, three big tiles for quantity / price / delivery, a large **Listen**), the **mic** as the primary action (reply language, typed input and the link note are collapsed under "Settings / type instead"), then, once a quote exists, **"Check your quote"** (four big tiles, a deadline pill, a verified pill, the read-back) with the English reply and the term-by-term comparison collapsed, and a **fixed bottom bar** with Confirm & Send and Edit by Voice that respects the phone's safe area.
- **Presentation only:** same elements, same ids, same handlers; the class is set only when `embedded` is not `1` and the page is the top window, so the **two-sided demo is unchanged**.
- **Tests:** `tests/test_thread_desk.py` (static, and a real browser at 390 x 844). **Needs native review:** the hi / mr / hr / gu labels (CHANGES.md item 13).

### F28. A cleaner desk (task X1)

- **The mic silences the room.** In the two-sided demo the artisan inbox reads the buyer's request aloud and the reply desk is a frame inside it. Tapping the mic (or Edit by Voice) now asks the inbox to go quiet: a `stop_speech` message to the parent, same origin only, honoured only by the inbox's own reply frame.
- **A desk opened from My Work leads with the negotiation.** `/app?deal=ID` (`body.deal-mode`): the saved conversation first, then the mic; no first-run registration card stacked on top (a brand-new desk with nothing open still asks once; the name and place are always reachable from My Work and the My Shop tab); the paste box is folded and the sample inquiries are not shown.
- **No call flow on screen.** The noise meter, Start Call and the call panel are not drawn, and the demo tools are off the product screen (`/app?tools=1` brings them back for a rehearsal or a backup). The elements stay in the page: the code and its tests are unchanged.
- **Tests:** `tests/test_desk_cleanup.py` (with `tests/browser_harness.py`).

### F20. Evaluation harness (tasks A and L2)

- **Dataset gate (`make eval`):** `dataset/eval_engine.py` runs `dataset/negotiation_gold.jsonl` (1,500 **synthetic**, template-generated rows, `dataset/gen_dataset.py`) through the engine and fails the build if **wrong-total** or **silent-guess** exceeds 2% (a third metric, *over-ask*, is reported). Currently 0.0000 / 0.0000 / 0.0000 on n=1500. **That shows the parser covers its own templates, not an error rate on real speech.**
- **Held-out set (`make eval-heldout`):** `dataset/heldout.jsonl` is **empty on purpose**; the schema is `dataset/heldout.schema.json`. Rows **must be written by someone who did not tune the parser**, must not be copied from the synthetic set, and must never be used to tune it afterwards. Invalid rows stop the run with line numbers; with no rows it says *"no rows"*, a gate can never pass on zero rows, and **no held-out number should be quoted** until real rows exist.
- **Hand-labelled cases (`make eval-cases`):** `evals/negotiation_cases.jsonl` via `evals/run_eval.py`, informational per-tag scores.
- **Buyer cases (`make eval-buyer`, task M4):** `dataset/buyer_cases.jsonl` holds terse buyer messages and the reading a person says is right (quantity, price, per piece or total, unclear or not, discount, ceiling, intent); `make eval-buyer` is part of `make test`. You grow it yourself: `make add-case` (we show our reading, you say if it is right), `make import-chat FILE=chat.txt` (paste a conversation), `make read MSG="…"`. Messages the reader gets wrong wait in `dataset/buyer_cases_pending.jsonl` (a to-fix queue) until `promote`. **It is a dev set written by the people who tuned the reader, never an accuracy number.**
- **Tests:** `tests/test_heldout.py` (13), `tests/test_price_basis.py` (gate).

---

## 4. API reference

Conventions: all data routes are scoped by the `X-Device-Id` header (≤ 64 characters; missing → 400 where required; another device's ids → 404). Request bodies are JSON (Pydantic models in `app/main.py`). Errors are `{"detail": "..."}`. Rate limits are per client IP (proxy-safe) and return 429.

| Method and path | Purpose | Notes |
|---|---|---|
| `GET /` | the story page by default; the artisan's trade desk (PWA shell) only when `LANDING_AT_ROOT` is explicitly off | a request with a `thread` query parameter (share link, live-artisan frame) is always the trade desk |
| `GET /app` | the artisan's trade desk, always | the installed PWA opens here (`manifest.start_url`) |
| `GET /landing` | the story page, always | English only |
| `GET /sw.js` | service worker | served from root for scope |
| `GET /demo` | split-screen buyer ↔ artisan demo | |
| `GET /noise-test` | 20-prompt noise harness | |
| `GET /sourcing` | buyer sourcing page | |
| `GET /artisan` | the artisan's own end (F22): who is waiting, the buyers, the orders | |
| `GET /schemes` | scheme passport page | |
| `GET /order/{order_id}` | server-rendered proforma order and receipt | 404 if unknown |
| `GET /api/health` | `{status, engine_mode: rules\|llm, tts_available, version, demo_mode, llm:{configured, host}}` | the top-right badge reads this; `host` is the host only, never the key, path or model |
| `GET /api/status` | `{openai_key_set, asr_key_set, supported_languages, engine_label}` | |
| `POST /api/tts` | `{text, lang}` → `audio/mpeg` (edge-tts) | `tts` limit; 502 if unavailable |
| `POST /api/transcribe` | `{audio_b64, mime_type, lang}` → text (optional Whisper) | 400 bad/short audio, 413 too large |
| `GET /api/glossary` | trade terms and product keywords for Flow hints | |
| `GET /api/profile` | shop profile + `declared_ids` | |
| `PUT /api/profile` | shop name, owner, city, UPI, GSTIN, GST %, `price_floor`, `declared_ids` | unknown id → 400 |
| `GET /api/floors` | the device's floor prices | |
| `POST /api/floors` | `{product, amount, currency, lang}` set "never below X" (`product:"*"` = all) | |
| `DELETE /api/floors` | remove one floor (`product`, `currency` query) | |
| `POST /api/draft` | transcript → draft (`DraftResponse`) | `{transcript, lang, reply_lang, buyer_context, deal_id, careful_mode, assist_confirmed}`; empty → 400. With `LLM_ASSIST=1` the answer may carry `assist_suggestion` (a checked suggestion, never applied) and with `LLM_REWORD=1` `llm_reword` (see F23) |
| `POST /api/edit` | voice edit of a previous draft | `{instruction, previous_draft, previous_entities, …}` |
| `POST /api/resolve-choice` | answer a forced-choice card | `{entities, chosen_term, chosen_value, chosen_option, …}` |
| `POST /api/reply` | re-render the buyer-language reply for existing entities | |
| `POST /api/readback` | re-render the native read-back | |
| `POST /api/translate-buyer` | summarise the buyer's message for the artisan | `{message, lang, deal_id, thread_id, record, assist_confirmed}` (`record: false` = only translate, save no negotiation; the demo's inbox uses it; a message in a script the reader cannot read may carry `assist_suggestion`, F23); uses the deal's or thread's last confirmed quote for a bare "yes"; unclear numbers add `buyer_numbers`, `clarify_question_en`, `number_note`; empty → 400 |
| `POST /api/confirm` | mark a draft confirmed (with transcript, engine) | **409** if below the floor and not overridden |
| `GET /api/deals` | list this device's deals | |
| `POST /api/deals` | create a deal `{title}` | |
| `GET /api/deals/{deal_id}` | one deal and its turns | 404 other device |
| `PUT /api/deals/{deal_id}/buyer` | what the artisan knows about this buyer `{buyer_name, buyer_place, buyer_note}` (typed by the artisan, kept on the device, never checked) | 404 other device, 422 too long |
| `GET /api/artisan/overview` | the artisan's home in one read: `profile`, `summary`, `buyers` (waiting first), `orders` (each receipt re-checked, SIMULATED tagged) | device-scoped; the summary counts real orders only |
| `GET /api/history` | `{"items":[…]}` newest 8 quotes, each reloadable | |
| `POST /api/orders` | create an order from a confirmed draft | 400 unconfirmed / basis unanswered / below floor |
| `GET /api/orders/{order_id}/verify` | recompute the receipt fingerprint | |
| `POST /api/brief` | parse a buyer brief → entities, choices | `{text, lang}`; empty → 400 |
| `GET /api/briefs/{brief_id}` | one brief (with `lang`) | 404 other device |
| `POST /api/briefs/{brief_id}/resolve-choice` | `{chosen_option: unit\|total}` answer the budget question | |
| `GET /api/match` | `?brief_id=` ranked sample artisans, reasons, why-first, excluded | while the budget basis is unanswered the budget is **not compared** with any price |
| `POST /api/briefs/{brief_id}/send` | `{artisan_ids (1–6), live_artisan_id}` → one thread each | 409 until basis answered; one live max |
| `GET /api/briefs/{brief_id}/threads` | statuses and quotes for the comparison view | polled ~2 s |
| `GET /api/threads/{thread_id}` | one thread and its brief (the artisan's desk) | |
| `POST /api/threads/{thread_id}/quote` | `{draft_id}` the live artisan's quote | 409 unless confirmed, priced, basis answered, ≥ floor, terms verify |
| `POST /api/threads/{thread_id}/share` | create a share link `{url, expires_at, expires_in_seconds}` | `share` limit; live thread only |
| `GET /api/shared/threads/{thread_id}` | share-token read of the brief summary | `X-Share-Token`; 403 invalid, 410 expired |
| `POST /api/shared/threads/{thread_id}/quote` | share-token quote from the artisan's own device | draft must belong to the caller and post-date the link |
| `POST /api/threads/{thread_id}/simulate` | a sample artisan's scripted reply | simulated threads only |
| `POST /api/threads/{thread_id}/accept` | accept a quoted thread → order and receipt | 409 unless `quoted` |
| `POST /api/threads/{thread_id}/decline` | decline a thread | |
| `POST /api/threads/{thread_id}/question` | `{text}` the buyer's question for the live artisan | |
| `POST /api/threads/{thread_id}/ask-buyer` | `{text}` the live artisan's question for the buyer (task M9), stored as `artisan_question` so nothing mistakes it for a buyer question | live thread only; 409 if a sample artisan, accepted or declined; 404 other device |
| `POST /api/sourcing/reset` | clear this device's briefs and threads | orders/receipts stay |
| `GET /api/schemes` | the static scheme passport | |

Static assets are served under `/static/*` with `Cache-Control: no-cache`. The buyer view and the artisan inbox (F21) are two such assets, `/static/buyer.html` and `/static/inbox.html`: they add **no route**, and they call only the routes above.

**Rate-limit buckets** (per IP per 60 s, env-tunable; `DEMO_MODE` raises them): `tts` 120 (`/api/tts`), `llm` 100 (`/api/draft`, `/api/edit`, `/api/translate-buyer`, `/api/transcribe`, `/api/threads/{id}/simulate`), `share` 30 (creating and using share links), `general` 240 (everything else).

---

## 5. Data model

### 5.1 Tables (SQLite, created in `init_db`)

| Table | Columns (abridged) | Holds |
|---|---|---|
| `drafts` | id, transcript, english_draft, hindi_readback, confirmed, mode, lang, entities (JSON), device_id, deal_id, qty_value, qty_unit, unit_price, currency, product_keyword, lead_time_days, confirmation_transcript, confirmation_engine, confirmed_at_utc/ist, created_at | every quote draft; `confirmed=1` once the artisan confirms |
| `shop_profiles` | device_id, shop_name, owner_name, city, upi_id, gstin, gst_percent | My Shop |
| `deals` | id, device_id, title, status, buyer_entities, latest_entities, latest_draft_id, total_inr, buyer_name, buyer_place, buyer_note | one per buyer negotiation; the last three are typed by the artisan (F22) |
| `deal_turns` | id, deal_id, device_id, role, lang, primary_text, secondary_text, confirmed, draft_id | the conversation log |
| `orders` | order_id (UUID), device_id, draft_id, deal_id, product, quantity, unit_price, currency, total_amount, lead_time, payment_details, confirmation_*, engine_used, device_id_hash, terms_fingerprint, receipt_ref, delivery_by, seller (JSON snapshot, may be empty) | order confirmations |
| `price_floors` | device_id, product, currency, amount, source | floor prices (`product="*"` = all) |
| `declared_ids` | device_id, id_key, declared | My IDs (self-declared) |
| `briefs` | id, device_id, text, lang, entities_json | sourcing briefs |
| `threads` | id, brief_id, artisan_id, status, mode, quote_json, messages_json | one per (brief, sample artisan); `status` CHECK-constrained |
| `app_secrets` | name, value | the persisted share-link signing secret when `SHARE_SECRET` is unset |

Migrations are additive (`ALTER TABLE … ADD COLUMN` guarded by existing-column checks); there is no migration tool.

### 5.2 The `entities` object

Stored in `drafts.entities` and returned by `/api/draft`. Key fields (only additive changes are made; existing keys are never renamed):

| Field(s) | Meaning |
|---|---|
| `product`, `specs` | what is being sold, details |
| `quantity` | amount and unit as text (the numeric `qty_value` / `qty_unit` are columns of `drafts`) |
| `price`, `currency_symbol`, `currency_spoken` | price text and currency (INR/USD) |
| `price_scope` (`unit`\|`total`), `price_basis`, `price_basis_cue`, `needs_price_basis`, `price_basis_confirmed` | the per-piece-or-total state (F6) |
| `timeline`, `timeline_hindi` | lead time as said |
| `deadline_iso`, `deadline_label`, `deadline_kind`, `deadline_key`, `deadline_confirm`, `deadline_note`, `deadline_source`, `urgent` | the delivery deadline (F8) |
| `buyer_need`, `delivery_check` | the buyer's own deadline and the fits / late-by-N verdict |
| `floor_check`, `floor_confirmed_price` | the floor guard's result and override (F7) |
| `stance`, `polite`, `is_moq` | statement / counter / accept wording; tone |
| `buyer_lang`, `buyer_lang_code` | the buyer's detected language |
| `buyer_accepted`, `terms_from_last_quote` | the buyer said yes; the terms came from the last confirmed quote (F11) |
| `total_price`, `formatted_total` | the app-computed order total (also returned as `order_total`, with GST when the profile has it) |

### 5.3 Thread lifecycle

`sent → replied → quoted → accepted | declined` (CHECK-constrained in SQLite; `THREAD_STATUSES` in `app/threads.py`). `mode` is `live` (a human answers, at most one per brief) or `simulated`. A quote may only be posted when the thread is not already accepted/declined; `accept` requires `quoted`.

### 5.4 Reference data (`data/`)

| File | Content |
|---|---|
| `data/sample_artisans.json` | eight fictional artisans (id `sample-01…08`: Meera, Rukmini, Anju, Pushpa, Savitri, Lalita, Lipika, Rekha), craft, styles, price ranges (INR), monthly capacity, usual lead days, self-declared IDs, a `simulation` block that scripts their reply |
| `data/crafts.json` | craft/style/size/use-case keywords in en/hi/mr/gu (needs native review) |
| `data/schemes.json` | the scheme passport: five schemes, tips, `_meta` (last_checked, languages, `not_official`, `check_eligibility`, `link_check`, `verification_notes`) |

---

## 6. Trust, safety and privacy model

**Isolation.** No accounts. `X-Device-Id` is a client-generated random id. Every query that touches user data includes it; cross-device access returns 404 (tested on every route). `POST /api/confirm` for another device's draft returns `{"confirmed": true}` but changes nothing (known, documented).

**Sample data.** No real person's name, phone number, address or photo exists in the repository's data; a test scans the file for contact fields. "Never claim government verification" is a test (`tests/test_schemes.py`): no "verified" wording near schemes or IDs.

**Server-enforced gates (not just UI):**

| Gate | Enforced at |
|---|---|
| unconfirmed draft cannot become an order | `POST /api/orders` → 400 |
| unanswered per-piece-or-total | `POST /api/orders` → 400; `POST /api/threads/{id}/quote` → 409; `POST /api/briefs/{id}/send` → 409 |
| below-floor price not overridden | `POST /api/confirm` → 409; `POST /api/orders` → 400; thread quote → 409 |
| quote whose terms do not verify | `POST /api/threads/{id}/quote` → 409 |
| quote from someone else's draft | thread quote and shared quote → 404/409 |
| status changes | SQLite CHECK on `threads.status` |

**Share token.** HMAC-SHA256, 128-bit tag, version byte, thread id, issued-at and expiry; canonical encoding enforced (a re-encoded or malleable token is rejected); 2 h TTL; scoped to one thread and two actions; sent as a header, never in a response body; constant-time compare; used as an `X-Share-Token` request header (the link returned by `POST /api/threads/{thread_id}/share` contains it by design, and the page removes it from the address bar on load); the signing secret is `SHARE_SECRET`, else a random secret persisted in `app_secrets`. It is a **bearer** credential (see limitations).

**Receipts.** SHA-256 over canonical terms (tamper-evident, not a signature); the device id is stored only as a one-way hash on the order page.

**Rendering.** All server-rendered HTML escapes values; the sourcing and schemes pages build the DOM with text nodes (tests inject hostile strings); `postMessage` checks origin and frame; the Flow client redacts the org key in logs.

**Secrets.** None in git (`.env` is ignored; `.env.example` has empty keys). The optional keys (OpenAI, Whisper) are read on the server only and never sent to the browser.

**Rate limiting.** In-memory per process (single node), proxy-aware client IP.

**No outbound calls without keys.** With no keys the app makes no network call except `edge-tts` for voices (and the browser's own speech service).

---

## 7. Configuration

Nothing is required. All variables are optional:

| Variable | Default | Effect |
|---|---|---|
| `PORT` | `8000` | listen port of the Docker image (Render sets it); not read by the Python code |
| `DB_PATH` | `/app/data/vyapar_voice.db` | SQLite file (the Docker volume is `/app/data`) |
| `VYAPAR_REFERENCE_DIR` | repo `data/`, then `reference_data/` (the Docker image's copy) | where the reference JSON is read from |
| `VYAPAR_TODAY` | today (IST) | pin "today" as `YYYY-MM-DD` when rehearsing deadline demos |
| `DEMO_MODE` | off | `true` raises rate limits for judge testing; no gate is disabled |
| `PUBLIC_BASE_URL` | request host | host inside share links (e.g. `https://vyapar-voice.onrender.com`) |
| `LANDING_AT_ROOT` | on (the Dockerfile and `docker-compose.yml` also set `true` explicitly) | `/` opens the story page unless this is `false`, `0`, `no` or `off`, which makes `/` the product; `/app` is always the product and `/landing` always the story |
| `SHARE_SECRET` | random, persisted | signs share links; change it to revoke every link |
| `LLM_API_KEY` (older name `OPENAI_API_KEY`) | unset | the text model's key; unset = rules only. Read in one place, `app/llm_config.py` |
| `SANITY_MAX_QUANTITY`, `SANITY_MAX_UNIT_PRICE` | `1000000`, `10000000` (one crore) | the sanity layer asks "is that right?" for a quantity or a per-piece price above these (V1, `app/sanity.py`); a bad value falls back to the default |
| `LLM_ASSIST_EXAMPLES` | on (anything but `0` / `false` / `off` / `no`) | with the assist on, a few labelled examples from `data/assist_examples.jsonl` that look like the sentence (and the meaning of its trade words) are added to the model's instructions (U5, `app/assist_context.py`); `0` sends the plain instructions |
| `LLM_ASSIST`, `LLM_REWORD` | off (`0`) | `1` / `true` / `on` / `yes` turn the two LLM features on (and only with a configured model): **assist** suggests a reading of words the rules cannot place, **reword** may replace the English quote and read-back; both are checked (F23, `docs/LLM_ASSIST.md`) |
| `LLM_BASE_URL` (older `OPENAI_BASE_URL`), `LLM_MODEL` (older `OPENAI_MODEL`) | `https://api.openai.com/v1`, `gpt-4o-mini` | the text model's endpoint and name (Gemini: `https://generativelanguage.googleapis.com/v1beta/openai`) |
| `ASR_API_KEY`, `ASR_BASE_URL`, `ASR_MODEL` | unset, `https://api.openai.com/v1`, `whisper-1` | optional server-side transcription. **Its own settings only**: an LLM key or URL is never used for speech and the old `OPENAI_API_KEY` alone no longer switches it on |
| `RATE_LIMIT_TTS` / `_LLM` / `_GENERAL` / `_SHARE` | 120 / 100 / 240 / 30 per minute | per-IP limits |

Run: `docker compose up --build` (port 8000; `/` is the story page, the product is at `/app`) · `make demo` (= `DEMO_MODE=true docker compose up --build`) · locally `pip install -r requirements.txt && DB_PATH=./dev.db uvicorn app.main:app --port 8000` (the default `DB_PATH` is the Docker volume path; `/` is the story page there too, the product is at `/app`).

---

## 8. Languages and voices

| Code | Language | Status | Neural voice |
|---|---|---|---|
| `hi` | Hindi | primary | `hi-IN-SwaraNeural` |
| `mr` | Marathi | primary | `mr-IN-AarohiNeural` |
| `hr` | Haryanvi-aware Hindi | primary (Hindi recognition + voice, Haryanvi flavour in templates; **not** a separate model) | `hi-IN-SwaraNeural` |
| `gu` | Gujarati | primary, pending native review | `gu-IN-DhwaniNeural` |
| `ta` `te` `bn` `kn` `ml` | Tamil, Telugu, Bengali, Kannada, Malayalam | **beta** ("templates pending native review" label) | `ta-IN-PallaviNeural`, `te-IN-ShrutiNeural`, `bn-IN-TanishaaNeural`, `kn-IN-SapnaNeural`, `ml-IN-SobhanaNeural` |
| `en` | English (quote text and the buyer's side) | n/a | `en-IN-NeerjaNeural` |

Buyer-side understanding: English, Hinglish (Roman Hindi), Hindi, Marathi, Gujarati. Maithili is **not** supported. Currency: INR and USD only. Every user-facing string added after the original Hindi/Marathi/Haryanvi templates is listed in `CHANGES.md` → *New Native-Script Strings: Needs Native Review*.

---

## 9. Front end

| File | Role |
|---|---|
| `static/index.html` + `static/app.js` + `static/styles.css` | the trade desk: Negotiate (buyer panel, voice input, draft card, verification table, forced-choice cards, floor/price/deadline banners, WhatsApp/Copy/Quote Sheet), Deals & History, My Shop (profile, floor, My IDs), language pills, Careful-mode toggle, Start Call |
| `static/call_flow.js` | hands-free call state machine (pure, Node-tested) |
| `static/artisan.html` + `artisan.js` + `artisan.css` | the artisan's own end (F22): Today / Buyers / Orders under four numbers, buyer details, the proforma links, hi / mr / hr / gu / en; builds on `styles.css` |
| `static/sourcing.html` + `sourcing.js` + `sourcing.css` | brief, forced choice, ranked table, threads and comparison, live artisan desk, share link and QR |
| `static/qr.js` | dependency-free QR encoder (Node-tested) |
| `static/schemes.html` + `schemes.js` | scheme passport page |
| `static/demo.html` | split-screen demo (`postMessage`) |
| `static/noise-test.html` + `noise_prompts.json` | noise benchmark |
| `static/landing.html` | the story page (English only, no framework): the problem with sourced statistics, how it works, why it is not just a translator, market and risks, install; **Use the product** opens the one-screen demo, a **Try it live** button creates an iframe of `/app` on wide screens, only when tapped |
| `static/two-sided-demo.html` + `two-sided-demo.js` + `two-sided-demo.css` | the one-screen demo host (F21): the buyer view and the artisan inbox side by side in two same-origin frames, joined by two validated messages; stacks on a phone |
| `static/img/crafts/` | three illustrations (`madhubani.jpg`, `pattachitra.jpg`, `banarasi.jpg`, about 150 to 230 KB each, 800×600) made for the demo; precached by `sw.js`; shown on the buyer cards, the `/sourcing` artisan cell and the story page, always labelled *Illustrative image* |
| `static/buyer.html` + `buyer.js` | the buyer view (F21): four sample profiles with a craft picture, sample requests per craft, request, review, the artisan's response and a counter-offer box; on its own it opens the inbox in a second tab (same-tab fallback) |
| `static/inbox.html` + `inbox.js` | the artisan inbox (F21): New request, summary and Listen in hi / mr / hr / gu with English captions, the existing desk embedded for the reply |
| `static/story_common.js` | shared by both: profile and request content, inbox strings, pure helpers (Node-tested), demo state, API helper |
| `static/story.css` | layout for both story pages; reuses the product's theme, buttons and language pills |
| `static/manifest.json`, `static/sw.js` | PWA install (`start_url` is `/app`) and offline shell (cache `vyapar-voice-shell-v58`) |

No framework, no bundler, no build step. Pure logic is kept in small files that run in both the browser and Node so it can be unit-tested.

---

## 10. Code map

| Module | Responsibility |
|---|---|
| `app/main.py` | FastAPI app, all routes, request models, SQLite schema/migrations, rate limiting, device scoping, HTML for `/order/{id}` |
| `app/engine.py` | the zero-key parser, quote wording, order totals, voice edits, buyer reader, optional LLM path |
| `app/languages.py` | 9 language packs, native-digit tables, voice map, `DEFAULT_LANG` |
| `app/verify.py` | 3-way term extraction and comparison |
| `app/confusables.py` (+ `confusables_data.json`) | 13/30…19/90 twin detection and forced-choice builders |
| `app/basis.py` | per-piece vs total cue lexicon, rate-of-one phrases, derived-sentence stripping |
| `app/floor.py` | floor commands, per-product floor rules, spoken pack in 9 languages |
| `app/deadlines.py` | delivery-date parsing (9 scripts), feasibility, buyer need, spoken sentences |
| `app/pricing.py` | per-device price sanity check |
| `app/receipt.py` | canonical terms, SHA-256 fingerprint, device hash, IST stamp |
| `app/buyer_intents.py` | multilingual buyer-intent lexicon and `detect_buyer_intents` |
| `app/buyer_accept.py` | "buyer said yes" packs, `usable_last_quote` |
| `app/buyer_numbers.py` | terse buyer numbers: price / quantity / discount / ceiling by the words around them, dozens, `150/-`, UNCLEAR flags and the English question for the buyer, and the artisan-language sentences (`NUMBER_PACKS`) |
| `app/reply.py` | the reply the **buyer** receives, in the buyer's language (en/hi/mr/gu) plus the English copy, composed from the same structured facts as the draft and read-back so the numbers cannot drift; "Same as buyer" resolves from the buyer's language, Roman-script buyers get English |
| `app/brief.py` | brief parsing, budget basis, artisan matching, reasons |
| `app/matchwhy.py` | "why first" / "why excluded" sentences |
| `app/threads.py` | thread states, quote normalisation, tags, scripted replies |
| `app/share.py` | HMAC share tokens |
| `app/refdata.py` | reference-data loader |
| `app/glossary.py` | trade vocabulary for any speech service (`GET /api/glossary`) |
| `app/llm_config.py` | the one place the LLM and ASR environment variables are read: `LLM_*` (older `OPENAI_*` still work), `ASR_*` only for speech, the two flags `LLM_ASSIST` and `LLM_REWORD`, and `redact` (U0) |
| `app/llm_assist.py` | validated LLM assist and reword (U1, F23): the strict slot extractor with timeout, cache and circuit breaker, `validate_slots`, `validate_reword`, the privacy scrub, the spoken yes / no question in hi / mr / hr / gu and the sentence a yes sends |
| `app/assist_context.py` | what the assist is shown from our own data (U5): the few labelled examples most like the sentence (word and 3-letter overlap, numbers ignored, same phrasing once) from `data/assist_examples.jsonl`, plus the meaning of any trade word in it; in-context learning only, nothing trained or stored; a missing file means none |
| `app/sanity.py` | the sanity layer (V1, F26): a lot total that is not quantity x price, a zero, a minus, an absurd size or "free" becomes a forced choice in the artisan's language; exact `Decimal` numbers; the strings in en / hi / mr / hr / gu |

Other top-level: `Dockerfile` (Python 3.11; `COPY data ./reference_data`; `ENV LANDING_AT_ROOT=true` so the public URL opens on the story page), `docker-compose.yml` (one service, volume `vyapar_data`), `Makefile`, `.github/workflows/ci.yml` (runs exactly `make test`), `requirements.txt` (fastapi, uvicorn, httpx, pydantic, edge-tts), `dataset/`, `evals/`, `docs/`, `tests/`.
The dataset tooling lives in `dataset/`: `eval_engine.py` (the artisan-side gate and held-out report), `eval_buyer.py` (the buyer-message cases and the case tool), `buyer_cases.jsonl`, `buyer_cases_pending.jsonl`, `heldout.jsonl`.

---

## 11. Testing, evaluation and evidence

### 11.1 How to run

```bash
make test             # = Python unittest + 3 Node suites + dataset gate + held-out report (what CI runs)
make eval             # dataset gate alone
make eval-heldout     # held-out set ("no rows" while empty)
make eval-cases       # hand-labelled cases (informational)
make eval-buyer       # the buyer-message cases (terse messages such as "150 for 3"); part of make test
make read MSG="150 for 3"      # how do we read a buyer message?
make add-case         # add a buyer message to the dataset
make import-chat FILE=chat.txt # review every Buyer line of a pasted conversation
```

### 11.2 What is automated

**859 automated tests** across 37 Python files plus 3 Node suites; the README has the per-file list and `tests/test_release_docs.py` keeps it honest. Coverage by area:

| Area | Test files |
|---|---|
| parser, numbers, glossary | `tests/test_engine.py`, `tests/test_indic_numbers.py`, `tests/test_verify.py` |
| forced choices | `tests/test_confusables.py`, `tests/test_price_basis.py`, `tests/test_floor.py` |
| dates and deadlines | `tests/test_deadlines.py`, `tests/test_buyer_deadline.py` |
| buyer reader and acceptance | `tests/test_buyer_language.py`, `tests/test_acceptance.py`, `tests/test_buyer_numbers.py` |
| receipts, price check, who is selling | `tests/test_receipt.py`, `tests/test_pricing.py`, `tests/test_seller.py` |
| the artisan's own end (buyers, orders, buyer details) | `tests/test_artisan.py` |
| API, pages, speech, provider keys, LLM assist | `tests/test_api.py`, `tests/test_pages.py`, `tests/test_glossary.py`, `tests/test_llm_config.py`, `tests/test_llm_assist.py`, `tests/test_assist_context.py`, `tests/test_sanity.py`, `tests/test_number_lock.py`, `tests/test_thread_desk.py`, `tests/test_desk_cleanup.py`, `tests/test_mobile_mic.py`, `tests/test_llm_expand.py`, `tests/test_eval_llm.py`, `tests/test_call_flow.js` |
| sourcing | `tests/test_sourcing_data.py`, `tests/test_crafts.py`, `tests/test_brief.py`, `tests/test_threads.py` |
| share link, QR | `tests/test_share.py`, `tests/test_qr.js` |
| buyer view, artisan inbox | `tests/test_story.js` |
| schemes, IDs | `tests/test_schemes.py` |
| evaluation scaffold | `tests/test_heldout.py` |
| story page and routes | `tests/test_landing.py` |
| documentation honesty | `tests/test_release_docs.py` |

### 11.3 What was only checked by hand (not in CI)

Done with a real headless Chrome (CDP) during development, **not** automated: the Floor Guard card and spoken warning; the sourcing flow (brief → question → ranked table → three threads → accept); the schemes page and My IDs on the quote sheet; the share link opened in a **second browser profile** (the QR rendered on the page was decoded with OpenCV); the "buyer says yes" flow through the API. **Not done:** two physical phones, a real OpenAI key, native-speaker review, noisy-room accuracy, opening the five scheme links.

### 11.4 Evidence of the gate

`make eval` → `OVERALL wrong_total=0.0000 silent_guess=0.0000 over_ask=0.0000 (n=1500, split=all)` and `GATE PASSED`. Reminder: synthetic data; see F20.

---

## 12. Limitations

The authoritative list is [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md). The ones a reviewer most needs:

- Evaluation data is **synthetic**; the held-out set is empty; no real-speech error rate exists.
- Marathi/Gujarati/Haryanvi/beta-language wording written after the original templates is **unreviewed by native speakers**.
- Speech recognition is the browser's (with an optional Whisper backup, never run with a real key); accuracy on real noisy speech is **not measured**; the OpenAI path is untested with a real key.
- Sourcing artisans are **fictional**; two of three replies in the demo are **simulated**.
- **No payments, no accounts**; receipts are proforma records, not contracts.
- A share link is a **bearer token** (2 h, one thread, two actions), tested in two browser profiles rather than two phones; our QR encoder is checked against one independent decoder, not every phone camera.
- IDs are **self-declared**; scheme facts are not machine-verified and two official links were unreachable from the build machine.
- Acceptance detection is **phrase-based and deliberately cautious**; the terms of a bare "yes" come only from the last confirmed quote on that deal and device.
- Terse buyer numbers are read from the words around them, English and Hinglish first (Hindi, Marathi and Gujarati cover the common cues); a bare `150 for 3` is **flagged unclear on purpose**; the artisan's own reply box still reads a bare `150 for 3` as a quantity of 150. `dataset/buyer_cases.jsonl` is a dev set, not an accuracy.
- INR/USD only; Maithili not supported; single-node SQLite; rate limiting is in-process.

### Planned (not built, or built but not enabled)

| Item | Status | What it needs |
|---|---|---|
| **A better speech service** | the browser's recognition is the only one today | the choice of service and its key; the seams are `/api/transcribe`, `GET /api/glossary` (vocabulary hints) and `/noise-test` (to measure it against the browser) |
| Real-speech evaluation | `dataset/heldout.jsonl` empty on purpose | independent rows (F20) |
| Native-speaker review | newer hi / mr / hr / gu strings and all beta languages are first drafts | the `CHANGES.md` list |
| Regional speech for feature phones | idea only | BHASHINI / VoicERA behind the `engine.py` and `/api/tts` seams |
| Two-phone share-link test; open the five scheme links | not done | people and devices |

---

## 13. History: task letters and commits

Newest last. `CHANGES.md` has the full entry for each.

| Task | What | Commit |
|---|---|---|
| Phases 1–6 | 3-way verification, price sanity, `/demo` + order page, Flow-app input, `/noise-test`, health/demo mode | `a4575b8` … `e5d8a06` |
| F1–F5 | an earlier third-party streaming-speech integration (removed completely in M10), the noise A/B harness | `bf66fee` … `578c524` |
| G1–G8 | Flow-app hero mode, phone UX, token cap and guard, statement/counter/MOQ wording, language tiers, demo kit | `b4896dd` … `397b189` |
| H1–H3 | confusable-number choice, hands-free Call Mode, receipts | `36eaf97` … `96970fa` |
| I1–I5 | delivery deadlines, buyer deadline, Marathi/Gujarati numbers, confirm/edit fixes | `4543bcd` |
| A | dataset gate | `3d1938e` |
| B | price basis ("per piece or total?") | `fa24a20` |
| C | buyer language first-class | `7b9ff7a` |
| E | CI runs exactly `make test` | `ef7e080` |
| D | floor price guard | `7375095` |
| K1 / K2 / K3 | sourcing data / brief + matching / threads + comparison | `4ed4191` / `bc5bdc9` / `8feefba` |
| K4 | scheme passport and self-declared IDs | `2123fa4` |
| K5 | release prep; tag `finale-rc1` | `3a7ad68` |
| L1 / L2 / L3 | match tie-breakers and "why first" / held-out scaffold / share link + QR | `5b976b9` / `17f36ad` / `6c33078` |
| M1 | a buyer who says yes without the terms | `9bfc0be` |
| M2 | README rewrite, `FEATURES.md`, drift guards | `44d57ac` |
| M3 | the streaming-speech integration described as planned, not working (removed in M10) | `cf2c531` |
| M4 | terse buyer numbers (`150 for 3`), the buyer-case dataset and its tool | `f2c3e03` |
| M5 | story page at `/landing`, product at `/app`, `LANDING_AT_ROOT` | `184fc7d` |
| M6 | the story page is the default front door everywhere | `d920a32` |
| M7 | buyer → artisan story (buyer and inbox pages) | `7e6bb8e` |
| M8 | one-screen two-sided demo, simplified artisan desk | `116785a` |
| M9 | "total piece 20" read correctly, the artisan can ask the buyer | `bc72674` |
| polish | progressive two-sided demo, auto-speak inbox, quote revision | `ffdc3e1` |
| M10 | Speak-first product, the streaming-speech integration removed completely, first-load scroll fix, landing buttons fix | this change |

`main` is untouched at `563d225` until the branch is reviewed and merged by a human; do not push to `main`.

---

## 14. Glossary

| Term | Meaning |
|---|---|
| **Kodi** | a score: 20 pieces (`2 kodi` = 40) |
| **Darjan** | a dozen (12) |
| **Peti, gaj, thaan** | a box/case, a yard-length, a bolt of cloth |
| **Zari**, **tana bana** | metallic thread; warp and weft |
| **MOQ** | minimum order quantity |
| **Haan, theek hai / manzoor hai** | "yes, it's fine / accepted": spoken confirmation |
| **X se kam nahi** | "not below X": a floor price |
| **Hinglish** | Hindi in Roman script |
| **Entities** | the structured quote object (section 5.2) |
| **Forced choice / confirm card** | a question the artisan must answer before sending (twin number, price basis, floor) |
| **Verification gate** | the 3-way check plus confirm that unlocks sending |
| **Read-back** | the quote spoken to the artisan in their language |
| **Zero-key** | running with no API keys at all |
| **Live vs simulated artisan** | a human answers vs a scripted sample answers |
| **Share link** | single-thread, 2-hour bearer token that lets a live artisan answer from another device |
| **Device id** | random per-browser id in `X-Device-Id`; the only "identity" |
| **ODOP / GI / GeM / PM Vishwakarma / Artisan Card / Udyam** | government schemes and registrations referenced in the scheme passport and My IDs (never verified here) |
| **Proforma** | a preliminary order document, not a contract or tax invoice |

---

## 15. Reviewer checklist: verify the product in ten minutes

```bash
git clone <repo> && cd vyapar-voice && git checkout feat/wispr-flow-engine
python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
make test                                        # everything CI runs; expect every test OK (count in README) + GATE PASSED
DB_PATH=./dev.db uvicorn app.main:app --port 8000   # then open http://localhost:8000
```

| # | Check | Expected |
|---|---|---|
| 1 | `curl localhost:8000/api/health` | `status: ok`, `engine_mode: "rules"` (no keys needed) |
| 2 | Tap **Silk Weave Quote** on `/` | English quote, **MOQ 50 · ₹800 · 2 weeks** highlighted, Hindi read-back, 3-way table, WhatsApp locked until Confirm |
| 3 | Type `3 साड़ी 40000 रुपये` | a 💰 "per piece or total?" card; Confirm locked even after "haan theek hai" |
| 4 | Tap **Floor Guard (₹1500 min)** | floor saved, then a red spoken warning at ₹1200; Confirm locked until answered |
| 5 | In panel 1 paste `Ok sure, I will buy it` and tap Listen | summarised as **agreement** (not an inquiry); after a confirmed quote the terms are restated, never invented |
| 6 | `/sourcing` → **Hindi brief** → answer *total* | ranked **Rukmini, Meera, Anju** with reasons and a **SAMPLE DATA** label; Pushpa and the Sikki artisans under *Not a fit* |
| 7 | Send brief to three, one live | two **SIMULATED** replies appear; **Accept** one → order page says **SIMULATED**, not "voice-confirmed" |
| 8 | Live artisan card → **Share link for another device** | link, expiry, QR; change one character of the link → "not valid" |
| 9 | `/schemes` | five cards, **NOT OFFICIAL** banner, each ending *Check eligibility with your local office.* |
| 10 | `make eval-heldout` | `no rows … nothing to evaluate` (and no held-out number is quoted anywhere) |

If any of 2–9 differs, the behaviour above is specified by the tests named in section 3; check `docs/KNOWN_LIMITATIONS.md` before calling it a bug.
