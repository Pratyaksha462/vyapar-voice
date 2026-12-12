# Known limitations (honest list)

Last updated `2026-12-11` for release candidate `finale-rc1`. This is what Vyapar-Voice does **not** do, or has **not** been shown to do. Please read it before you rely on a number, a translation or a claim from the demo.

## Speech and language

- **Speech recognition is the browser's** (the Web Speech API, in practice Chrome) or the free **Wispr Flow app** typing into the box. Vyapar-Voice does not ship a speech model, and its accuracy on a noisy workshop floor has **not been measured**: `/noise-test` is a harness for doing that by hand, not a result.
- **The Wispr Flow API is not enabled, and its client was tested only against a fake server.** Wispr grants API access by approval only (its docs call it "exclusive access"), and we do not have a key; it is a roadmap item. The Node suite drives `static/flow_asr.js` against a fake WebSocket that follows the documented protocol, and the Python suite mocks the token endpoint. It has **not** been run against the real Wispr Flow service in CI, and nothing here is a statement about its real-world latency or accuracy. It is off unless `WISPR_FLOW_API_KEY` is set (see `docs/FLOW_KEY_DAY_OF.md`).
- **Gujarati and every new template are pending native review.** All Marathi, Haryanvi, Gujarati, Tamil, Telugu, Bengali, Kannada and Malayalam wording was written by the development team with an AI coding assistant, **not by native speakers**. That covers the read-backs, the floor-price, deadline and per-piece prompts, the sourcing page, the scheme passport and the craft keyword lists. The full list is in `CHANGES.md` under "New Native-Script Strings — Needs Native Review". The original Hindi, Marathi and Haryanvi-aware Hindi read-back templates were reviewed by the team (see the README language note); **everything added since is a first draft**, and Gujarati, Tamil, Telugu, Bengali, Kannada and Malayalam are **beta**. "Haryanvi" is Hindi with Haryanvi flavour, not a separate speech or translation model.
- **Maithili is not supported** (it is on the roadmap in the sample data only). Roman-script Hinglish buyers get an English reply, and languages without a reply template (Tamil, Telugu, Bengali, Kannada, Malayalam) get English with a note.
- **"Ok sure, I will buy it" is understood from a list of phrases, not from meaning.** The acceptance phrases (English, Hinglish, Hindi, Marathi, Gujarati) were written by the development team and are deliberately cautious: a yes with any condition, doubt, refusal, question or haggling in the same message is **not** treated as a yes, so an unusual way of agreeing is read as an inquiry (the artisan still sees the message). The terms of a bare yes come only from the last quote the artisan **confirmed on that deal on this device**; a quote made on paper, by phone or on another device is not known to the app, and the artisan is then asked to say the terms.
- **Terse buyer numbers are read from the words around them, not from meaning.** `150 ruppes per piece`, `3 pieces at 150`, `450 for 3 pieces`, `reduce by 50` and `under 150` are understood; a bare `150 for 3` is **flagged as unclear on purpose** (it could be ₹150 for 3 pieces, or 150 pieces at ₹3) and the artisan is given a question to send the buyer. English and Hinglish are covered most; Hindi, Marathi and Gujarati cover the common cues only, so an unusual phrasing is flagged unclear rather than read wrongly. The artisan's **own** reply box is different: it still reads a bare `150 for 3` as a quantity of 150 and relies on its "double-check" warning about the missing price. The labelled cases in `dataset/buyer_cases.jsonl` were written by the team that tuned the reader: they are a regression set, **not an accuracy**.
- Spoken floor-price commands ("650 se kam nahi") are understood in Hindi, Hinglish, Marathi, Gujarati and English; in other languages set the floor in My Shop.

## Data and evaluation

- **The evaluation dataset is synthetic.** `dataset/negotiation_gold.jsonl` has 1,500 template-generated rows. Reaching 0.0% wrong-total and 0.0% silent-guess on it shows the parser covers those phrasings; it is **not** an error rate on real speech, and the Marathi and Gujarati templates need native review too.
- **The artisans in sourcing are fictional sample data.** The six artisans, their prices, capacities and lead times were made up to be plausible. The matches, rankings and quotes are an illustration of the flow, not a market. Every response and page says **SAMPLE DATA**.
- **Two of the three replies in the demo are simulated.** A simulated reply is a scripted input that goes through the real draft and verification pipeline; it is labelled **SIMULATED** in the thread, the quote, the order page and the receipt, and it is never described as a human confirmation.

## What the product is not

- **No payments.** No money moves. An order sheet can print a UPI ID or bank placeholder; there is no escrow, no payment link and no reconciliation.
- **No accounts.** Everything is scoped to a browser's random device id (`X-Device-Id`). Clearing site data loses the history; nothing syncs between devices.
- **A share link is a bearer token, not a login.** To let a live artisan answer from **another phone**, the buyer makes a single-thread share link (also shown as a QR code): valid for 2 hours, signed (HMAC-SHA256, 128-bit tag), and good for exactly two things: reading that one brief and sending a quote for it. **Anyone who has the link can do those two things until it expires**, so send it only to the artisan; there is no per-person invitation and no revoke button (a thread that is accepted or declined stops taking quotes, and changing `SHARE_SECRET` kills every link). The link is in the page address when it is opened (it is removed from the address bar immediately and sent only as a header, but the first page load is in the server's access log). Without `SHARE_SECRET` the signing secret is generated once and stored in the database, so on a host with a disposable disk (a free Render instance) a redeploy invalidates all links. The share link and QR code were tested in a real browser with the artisan in a separate browser profile, **not on two physical phones**, and the QR encoder is our own small implementation (checked against an independent decoder, not against every phone's camera app).
- **IDs are self-declared.** The Artisan Card, PM Vishwakarma, GI and Udyam ticks are claims the artisan makes in My Shop. Vyapar-Voice never checks them with any government body and never calls them verified.
- **Orders and receipts are proforma records, not contracts.** The SHA-256 terms fingerprint makes later edits detectable; it is not a signature, not legally binding and not an e-invoice.
- Budgets and quotes are understood in **INR and USD only**, with no currency conversion.

## Schemes

- The scheme passport is **static, sourced and non-authoritative**, last checked `2026-12-11`. It decides **no eligibility** and promises nothing; every card says to check eligibility with your local office.
- **Not every link was opened by the build machine.** `myscheme.gov.in`, `gem.gov.in` and `ipindia.gov.in` returned HTTP 200; **`india.gov.in` (ODOP) and `handicrafts.gov.in` timed out**, and `myscheme.gov.in` draws the scheme details in the browser, so **no script re-read the figures** (`link_check` in `data/schemes.json` says so). A person must open all five links and compare the amounts before release.
- The GI-tag card links to the IP India site because no deeper official page was supplied.

## The story page (`/landing`)

- **The statistics were not re-read by a script.** The weaver, income, education, artisan-count and export figures cite PIB and PARI pages (source links on the page). The PIB page refused an automated fetch (HTTP 403), so a person must open sources [1] to [4] and compare the numbers before quoting them aloud. The "10 to 15 lakh" reachable market, the revenue idea and the 90-day pilot targets are **our estimate, a hypothesis and targets, not results**, and the page says so.
- **English only.** No Hindi, Marathi, Haryanvi or Gujarati version of the page exists; it is written for reviewers and first-time visitors, not for artisans (`CHANGES.md`, M5 and "Needs native review").
- **The phone drawing is an illustration**, labelled as such. **Try it live** shows the real product but is offered on screens 900 px wide or more only.
- **The public URL is only as new as the last deploy from `main`.** The page appears on Render only after `main` is merged and redeployed.

## The buyer → artisan story (`/static/buyer.html`, `/static/inbox.html`)

- **The two artisans are fictional** (Meera and Anju, `sample: true` in `data/sample_artisans.json`). The cards' facts (craft, styles, lead time, capacity) are copied from that file and a test keeps them equal; the **short descriptions are written for the page**, not data. "Madhubani, Bihar" names the sample cluster only.
- **"Sent" means saved as a thread in this browser's sample sourcing desk.** The inbox tab reads that thread. Nothing is delivered to a person, there are no notifications, and **both tabs must be in the same browser** (they share one device id). For a second *device* use the sourcing desk's share link. The reply comes from whoever plays the artisan in the inbox tab.
- **The "opened" tick is a frontend demo signal** between two tabs of the same browser (`localStorage`), shown as *demo signal*. It is not a delivery or read receipt, and the thread's real status stays *sent* until a quote is confirmed.
- **The pages are static files, so the URLs are `/static/buyer.html` and `/static/inbox.html`** (no short route: adding one would be a backend change). The story page's buttons carry the link.
- **English buyer view; inbox in hi / mr / hr / gu.** The inbox strings (with an English caption beside them) are first drafts that need native review (`CHANGES.md`, "Needs native review", item 18). The buyer view has no Indian-language version.
- **The reply box is the existing artisan desk in a frame.** It brings its own wording and its own *fifty or fifteen?* confirmation card, so a reply may take one extra tap; the frame needs a screen about a laptop tall (on a phone use **Open the reply box full screen**). Changing the language restarts that box.
- **Listen needs a voice.** The neural voice (`/api/tts`) needs internet that allows it; offline the browser's voice is used, and if the device has none for the language the page says so and shows the summary on screen. On a network that re-signs HTTPS (some offices), the neural voice fails and the browser voice is used.
- **No automated browser test.** The story was walked through in a real headless Chrome (two tabs, the blocked-popup fallback, phone width, the reply through the composer); `tests/test_story.js` checks the static pages, strings and endpoints, not the clicks.

## Engineering

- The optional OpenAI path was not exercised with a real key; the zero-key local engine is the tested path.
- SQLite in one file (a Docker volume at `/app/data`), no migration tool, and rate limiting that lives in the memory of one process. The sample data ships in the image at `/app/reference_data` because the volume hides `/app/data`.
- Neural voices (`edge-tts`) need internet; offline, the browser's own voices are used, and a language with no installed voice stays silent with a notice instead of speaking in the wrong language.
- The offline service worker caches the app shell only; every feature that reads or writes data needs the server.
- Host Python 3.13 is used for local runs and Python 3.11 for the Docker image and CI. The live Render deployment is only as new as its last deploy from `main`.
