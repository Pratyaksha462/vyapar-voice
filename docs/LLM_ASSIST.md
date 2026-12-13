# LLM assist: what it does, what it never does, and how it is measured

Vyapar-Voice reads what an artisan says with **rules**. They are deterministic, they run with no key and no network, and every
number they read is checked three ways before anything is sent. A language model (any OpenAI-compatible endpoint: OpenAI, Gemini's
compatible URL, a local server) can be added **on top**, in two narrow, optional ways. Both are **off by default**, both need a
configured model, and neither can change a number.

| Flag | Default | What the model may do |
|---|---|---|
| `LLM_ASSIST=1` | off | **Second opinion** on every quote with a number. If it reads the quantity, price or lead time differently, the quote is **locked** until the artisan picks a reading. Nothing is applied without a yes. |
| `LLM_REWORD=1` | off | **Reword** the English quote or the read-back, only if every number, currency and month is exactly the plain draft's and no promise was added. |

The model is configured with `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL` (the older `OPENAI_*` names still work) and checked with
`python3 scripts/llm_ping.py`. Speech-to-text has **its own** `ASR_*` settings and never uses these. The header shows
**LLM assist: ON / OFF** (ON only when the flag is on *and* a model is configured).

## 1. Assist: a checked suggestion, never an action

**When it is asked.** Only inside `POST /api/draft` and `POST /api/translate-buyer`, which already
sit behind the `llm` rate-limit bucket, and only when the words contain at least one number the rules can see.

**Second opinion (the artisan's quote).** `POST /api/draft` asks the model on **every** quote with a number
(`assist_for_draft(..., always=True)`), so it is an independent second reader, not only a fallback:

* it **agrees** with the rules: the verification says so (`verification.second_opinion = "agrees"`, badge *"Second check (Gemini) agrees"*);
* it reads the quantity, price or lead time **differently** (and its reading survives validation): the quote is **locked**, a
  `second_opinion` sanity hold saved with the draft, so the screen *and* `POST /api/confirm` (409) refuse to send it. The artisan
  hears *"A second check read it differently: 25 sarees, ₹2500 each, 21 days. Is that right?"* A **yes** re-drafts from that
  sentence through every normal check (`assist_confirmed: true`); a **no** keeps the artisan's own quote. The rules' draft is never
  changed silently. Example: *"tu 1200 bol aur 50 bhej"* is read by the rules as 1200 pieces with no price.

**Second opinion (the buyer's message).** `POST /api/translate-buyer` asks the model on every readable buyer message with a number
(unless the reader is already asking the buyer something). It compares quantity, budget and relative delivery days with the rules'
reading (`differs_from_buyer`):

* it **agrees**: `buyer_second_opinion = "agrees"`, nothing changes;
* it **differs**: `buyer_second_opinion = "differs"`, the buyer card shows the second reading, and the pending reading is saved on the
  deal. Every reply drafted on that deal gets a `buyer_second_opinion` hold, so the screen and `POST /api/confirm` (409) refuse to send
  until the artisan picks. **Yes** re-reads the buyer from the confirmed sentence; **No** re-reads the original with the model skipped
  (`assist_confirmed: true`). Either way the pending mark is cleared and the reply is re-drafted, and the re-read adds no duplicate
  buyer turn. Example: *"We need 40 lanterns, budget 90000 total, delivery in 3 weeks"*. The rules don't know "lanterns" and miss the
  40; the second reading has 40, and the reply becomes 40 × ₹2,250 = ₹90,000.

When the rules asked the artisan to repeat (`needs_clarification`), the old yes / no suggestion card is used. The offline evaluation
(`dataset/eval_llm.py`) still measures the narrower trigger (rules stuck, or a number left unplaced).

**Without a model, the spoken-number lock still holds.** Every number the artisan said must be used in the quote (quantity, price,
lead time, date, stated total or a spec such as *6 meter*); otherwise the quote is held with one question, *"You also said 25. What is
it?"* (quantity / price / ignore). It compares the raw numbers in the words with the numbers in the terms, so it does not depend on
the parser's own reading (`app/sanity.py`, `unused_numbers`). For a buyer, the yes / no suggestion card (not a lock) is still used
for a message in a script the reader cannot read. The model is **never** asked when the reader's doubt is *which number is the price* (`150 for 3`): that
is a question for the **buyer**, and a guess confirmed by the artisan would skip it.

**What is sent.** The spoken text only, with e-mail addresses, links, UPI ids, phone numbers and long ids removed first, the language
code and fixed instructions. No names field, no shop profile, no device id, no deal id. Temperature 0, 3 second timeout, strict JSON:
`{quantity, unit, price, currency, price_basis, lead_days, product, intent}`.

**How it is checked** (`app/llm_assist.py`, `validate_slots`). Any failure discards the **whole** suggestion:

* the JSON has exactly those keys, with the right types and only allowed values;
* every number (quantity, price, lead days) is in the transcript, read the way the engine reads it: ASCII digits, native digits in
  seven scripts, number words, scale words (*lakh*, *hazaar*), dozens, and weeks / months turned into days only when those words were said;
* a currency is accepted only if a symbol or word for it was said (₹, rupees, रुपये, રૂપિયા, $, dollars, ...);
* a lead time is accepted only if a **day / week / month word** was said (*days, din, दिन, हफ्ते, महीने, 天, días, jours, Tage ...*): a lone "7" is not "7 days", so the unit is never the model's choice;
* `price_basis` is `unit` or `total` only if *each / per piece / ek ka / pe piece / प्रति / દરેક* or *total / कुल / एकूण / કુલ* was actually said; otherwise it must be `unknown`
  (the app then asks *per piece or total?* as usual);
* a product name is plain text with no digits, links or promises.

**What the artisan sees.** A card above the rules' own reading (which stays untouched): *"The assistant thinks you said ... (a
suggestion, not applied)"*, the terms in their language and in English, and a **spoken** question in hi / mr / hr / gu (the beta
languages see the written card). They answer by tap or by voice. Only a **yes** sends one plain sentence built from the confirmed terms
(*"50 pieces 1200 rupees"*) to `/api/draft` with `assist_confirmed: true`, where the read-back, the three-way verification, the forced
choices (*fifty or fifteen?*, *per piece or total?*) and the send gate all apply exactly as for anything else. The model's own fields
are never used.

**When it fails.** A timeout, an error, bad JSON, a rejected suggestion, an open breaker: the artisan sees the normal draft and nothing
else. 3 failures in a row switch the model off for 60 seconds (then one trial request). The same words are answered from a cache
(still re-checked each time).

### 1b. The assist is shown our data (in-context, not training)

`app/assist_context.py` adds to the model's instructions, for each sentence, up to **four labelled examples that look like it** (same script
first; word and 3-letter overlap with the numbers ignored; the same phrasing with other numbers once) and the **meaning of any trade word**
in it (*"kodi" is a count: 1 kodi = 20 pieces*). The examples live in `data/assist_examples.jsonl`, built by
`python3 scripts/build_assist_examples.py` (`--check` says whether it is up to date) from the **train** rows of the synthetic gold set and from
reviewed failures (`dataset/failures.jsonl`): never the dev, test or held-out rows. A row becomes an example only if the app's own checks accept
its labels against its own sentence, so the model is never taught something the checks would throw away (a currency nobody said becomes `null`).

What this is **not**: no model is trained or changed, and nothing about the user is stored. It is in-context learning with synthetic rows from
this repository, and the answer is checked exactly as before, so a number copied from an example is not in the transcript and discards the
suggestion. `LLM_ASSIST_EXAMPLES=0` sends the plain instructions. `make eval-llm` leaves the example rows out of the scoring.
**Measured so far:** on 14 awkward phrases against a real model, examples off and on gave the same result (5 of 5 shown suggestions right, none wrong);
that is a smoke test that cannot tell them apart. The way it should grow: every reviewed failure (`scripts/review_queue.py accept`) joins the
examples on the next build.

## 2. Reword: only the words may change

With `LLM_REWORD=1` the model's `english_draft` and `local_readback` may replace the plain ones, but only if (`validate_reword`):

* the **set of numbers** is the plain text's (so no changed price, no new quantity, no dropped date),
* the **currencies** and the **months** are the same,
* no **promise** word appears that the plain text did not already contain: shipping, free, discount, guarantee / warranty, refund,
  advance / deposit, payment terms, cash on delivery, in English and in Hindi, Marathi and Gujarati.

One failure keeps **both** plain texts (all or nothing). The model's own highlights and warning are never used. The response says what
happened in `llm_reword: {applied, rejected}`. The same check guards the buyer-message summary. Before this change, a configured key
silently replaced the plain draft with the model's wording; now that happens only with `LLM_REWORD=1` and only if it passes.

## 3. The privacy trade-off (read before switching it on)

With `LLM_ASSIST=1` (or `LLM_REWORD=1`) the words an artisan speaks leave the server for the model provider you configured. The
product removes phone numbers, e-mail addresses, links, UPI ids and long ids first, and sends no profile, name field or id, but it
**cannot remove a name that is spoken inside the sentence**, and the provider sees the quantity, price and product being discussed.
Check the provider's data-use terms; use a provider you trust, or leave the flags off: the rules work without any of this. Keys are
read from the environment only, never logged, never returned by the API, and never committed (`.env` is git-ignored).

## 4. Growing the test data and the vocabulary (dev time only, no runtime code)

Two scripts use the same model settings to propose material **for people to review**. The product never reads their output.

```
python3 scripts/llm_expand.py glossary   --langs hi mr gu hr --per-lang 20   # craft / unit / number-word candidates per language
python3 scripts/llm_expand.py paraphrase --limit 20 --variants 3             # variants of seed utterances, each with the seed's gold labels
python3 scripts/llm_expand.py disagree   --count 15                          # the rules vs the model on generated utterances
python3 scripts/review_queue.py list                                         # then decide, row by row
python3 scripts/review_queue.py accept ID    |  reject ID --reason "..."  |  edit ID --set field=value
```

* They write **only** to `dataset/review_queue/*.jsonl`, every row `status: pending`, `source: llm_synthetic`,
  `review: needs_native_review`. Without a configured model they say so and write nothing; `--dry-run` shows what they would ask.
* **glossary** skips terms the product already understands (an existing number word, a known product or unit), so a reviewer sees only
  what is new. **paraphrase** keeps a variant only if the seed's own numbers, currency and per-piece / total cue are still *said* in it
  (the same validator as the assist), and records whether the rules read it correctly: the ones they misread are the interesting rows.
  **disagree** queues an utterance only where the rules and the model read a quantity, price, lead time or currency differently (or where
  the model's reading failed the checks, which is how hallucinations are found).
* `review_queue.py accept` writes one line to `dataset/glossary_additions.jsonl` (a list for a person to add to the language packs by
  hand) or one gold-format line to `dataset/failures.jsonl` (what `make eval-llm` reads), refuses a gold block that contradicts itself,
  asks for the true reading of a disagreement (only a person can say who was right) and never accepts a row twice. It does **not** edit
  `app/`, `data/`, the gold set or the held-out set. Accepted rows stay `needs_native_review` unless `--native-reviewed` is given.
* `failures.jsonl` is a development set, never the held-out set.

## 5. Measuring it: `make eval-llm`

```
make eval-llm                              # worst case: every suggestion that is shown is confirmed
make eval-llm ARGS="--confirm correct"     # a careful artisan who only confirms a right suggestion (an upper bound, never the number to trust)
make eval-llm ARGS="--split test --limit 300 --max-calls 100"
```

It scores **the rules alone** against **the rules plus the assist** on `dataset/negotiation_gold.jsonl`, `dataset/failures.jsonl` (rows a
person accepted through `scripts/review_queue.py`, if the file exists) and `dataset/heldout.jsonl` (validated first, exactly as
`make eval-heldout` does; a bad file stops it with exit 2). The assist arm makes **the same decision the app makes**
(`llm_assist.assist_for_draft`: asked only when the rules asked the artisan to repeat or left a number unplaced, and only a validated
suggestion that reads the numbers differently is shown), then simulates the yes and runs the confirmed sentence through the rules.

It prints, for both arms: **wrong_total**, **silent_guess** and **over_ask** as the dataset gate defines them (a request to repeat counts
as *asked*, not as a wrong total, which differs from `eval_engine.py`); then, for the rows the rules could not read or misread
("previously unknown phrasing"), the **coverage**: how many the assist read correctly after a yes; how many suggestions were shown, right,
wrong (they passed the checks but the reading is wrong: the dangerous kind) or refused by the checks; and the model's **latency p50 / p95**.

* **Exit 1 if the assist increases wrong_total** (the count of confirmed readings that give a wrong order total). It also warns if
  silent_guess goes up. Exit 2 for a bad held-out file. **Without a configured model it prints `SKIPPED` and exits 0**: it never invents a
  number. It spends model calls (`--max-calls`, default 200), so it is **not** part of `make test`.
* **Read it honestly.** The synthetic gold set is read perfectly by the rules, so the assist is asked about none of its rows (a test
  checks that the whole set costs zero model calls) and the table is all zeros there. The result that matters comes from
  `failures.jsonl` and the held-out set: **until those hold real rows the coverage line says "no such rows" and nothing is claimed.**
  With the default worst case the gate fails the moment one wrong suggestion would be confirmed, which is deliberately strict.
* The numbers only mean something for the model you configured: the report names it.
