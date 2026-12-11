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
