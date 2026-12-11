# Vyapar-Voice negotiation dataset + evaluator

Copy this folder into the repo as `dataset/` and run from the repo root:

    python3 dataset/gen_dataset.py --n 1500 --seed 7 --out dataset/negotiation_gold.jsonl
    python3 dataset/eval_engine.py dataset/negotiation_gold.jsonl --split test

Each row: utterance + gold slots (quantity, unit, price, currency, **price_basis: per_unit | total | unknown**,
lead_days, expected_total, expected_action). Metrics that matter for money:
- WRONG TOTAL: engine's order total differs from the true total
- SILENT GUESS: price basis genuinely unclear, engine picked one instead of asking

All Indic templates are SYNTHETIC and need native-speaker review. Next: add real utterances
(consented), buyer-side messages (Hindi/Marathi/Gujarati), ASR-noise variants, and every
"Edit by Voice" correction from the app as a free label.


## Held-out set (`heldout.jsonl`): the only honest number

`negotiation_gold.jsonl` is **synthetic**: it was generated from templates written by the same people who tuned the
parser, so a 0.0% wrong-total there shows the lexicon covers those phrasings, not that real speech works.
`heldout.jsonl` is the scaffold for a number that can be trusted. **It is empty today**, so there is no held-out
result to quote yet.

    make eval-heldout          # = python3 dataset/eval_engine.py dataset/heldout.jsonl --heldout

It reports exactly the same metrics as `make eval` (wrong-total, silent-guess, over-ask, quantity / price / currency /
lead-time accuracy, by script and by price basis) but **separately**, under a `HELD-OUT` banner. With no rows it prints
`no rows` and exits 0; asking it for a gate (`--max-wrong-total ...`) while it is empty fails, because no rate can be
measured. It is informational: it has no threshold in `make test`, but `make test` runs it, so an invalid row breaks CI.

**The rules (the evaluator checks the ones a program can check):**

1. **Rows must be written by someone who did not tune the parser**: not the people who edited `app/engine.py`,
   `app/basis.py`, `app/deadlines.py`, `app/buyer_intents.py` or `dataset/gen_dataset.py`, and not by anything that
   was trained or prompted on them. Each row says who wrote it (`author`) and attests `"author_tuned_parser": false`;
   a row that says `true` is refused.
2. **Real or hand-written, never synthetic**: `source` is `hand_written` or `real_consented` (a real, consented
   recording or message). Rows copied from `negotiation_gold.jsonl` are refused.
3. **Never tune on it.** The moment someone reads these failures in order to change the parser, those rows are burned for
   measurement: move them to a dev set and write fresh rows. Do not add held-out phrasings to the parser's lexicon.
4. **Say how few there are.** A rate over 30 rows is a hint, not a result; quote `n` with every number.
5. Marathi and Gujarati rows should be written (or at least reviewed) by native speakers.

**Row format** (one JSON object per line; `dataset/heldout.schema.json` is the full schema and the evaluator validates
against it before scoring anything):

```json
{"id":"ho-001","script":"hi-latn","utterance":"bhaiya 4 sarees hain, 15000 each, delivery 2 hafte","gold":{"unit":"saree","quantity":4,"price_value":15000,"currency":"INR","price_basis":"per_unit","lead_days":14,"expected_total":60000,"expected_action":"accept"},"split":"heldout","source":"hand_written","author":"<who wrote it>","author_tuned_parser":false,"written_on":"2026-12-11"}
```

`price_basis` is `per_unit`, `total`, or `unknown` (a person could not tell: the parser must **ask**; then
`expected_total` is `null` and `expected_action` is `ask_basis`). The gold block must agree with itself (a per-piece
price needs `expected_total = quantity x price_value`), otherwise the row is refused.


## Buyer cases (`buyer_cases.jsonl`): the dataset you grow yourself

Terse buyer messages ("150 for 3", "150 ruppes per piece", "reduce by 50", "under 150") are where a reader is most tempted
to guess. `dataset/buyer_cases.jsonl` keeps such messages together with **what a person says they mean**, and
`make eval-buyer` (part of `make test`, so CI) fails if the buyer reader gets any of them wrong. Add every conversation
that surprises you and the next change cannot quietly break it again.

    make read MSG="150 for 3"          # what do we read? (and the question we would ask the buyer)
    make add-case                      # type a buyer message; we show our reading; you say if it is right
    make add-case MSG="150 for 3"
    make import-chat FILE=chat.txt     # paste a whole conversation into a file; every "Buyer" line is reviewed
    make eval-buyer                    # run every case (this is what `make test` runs)
    python3 dataset/eval_buyer.py review    # label messages you saved without reviewing (`import-chat --no-review`)
    python3 dataset/eval_buyer.py promote   # move pending cases that now pass into the regression set

A pasted conversation looks like this (a header line, then the message; "Buyer: message" on one line works too):

    Buyer (English)
    150 for 3
    Buyer (English)
    150 ruppes per piece

**Two files.** `buyer_cases.jsonl` is the regression set (all must pass). `buyer_cases_pending.jsonl` is a to-fix queue:
messages the reader gets wrong today, or that nobody has labelled yet. It never fails the build. When a fix makes a
pending case pass, `promote` moves it across.

**A row** is one JSON object per line; list only the keys you care about (each is checked, the rest ignored):

    {"id": "u-0001", "message": "150 for 3", "lang": "hi", "tags": ["bare-numbers"], "author": "you",
     "expect": {"quantity": null, "price": null, "basis": "unknown", "unclear": "role"}}

| key | values |
|---|---|
| `quantity` | `"3 pieces"`, or `null` for none |
| `price` | `"₹150"`, `"$20"`, or `null` |
| `basis` | `"unit"` (per piece), `"total"` (for the whole order), `"unknown"` (not said) |
| `unclear` | `"none"`, `"role"` (cannot tell price from quantity), `"basis"` (per piece or total? not said) |
| `discount` | `"amount:50"`, `"percent:10"`, or `null` |
| `ceiling` | `"150"` (the most the buyer will pay), or `null` |
| `intent` | `inquiry`, `haggling`, `accept`, `question`, `sample_request`, `unreadable` |

`lang` is the language the **artisan** hears the summary in (default `hi`).

**What this set is not: it is not an accuracy number.** These rows were written by the team that tuned the reader, so
passing them shows the reader handles these phrasings, nothing about how it does on real buyers. It is a regression set
(a dev set). The honest, held-out measurement is still `heldout.jsonl` (above), written by someone who did not tune the
parser. Never quote "122 of 122" as accuracy.
