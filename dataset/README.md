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
