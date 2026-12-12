# The review queue (dev time only)

`scripts/llm_expand.py` writes here, and nowhere else: `glossary_candidates.jsonl`, `paraphrases.jsonl`, `disagreements.jsonl`.
Every row is `status: pending`, `source: llm_synthetic`, `review: needs_native_review`. The folder is empty until someone runs the script
with a model configured.

* **The product never reads this folder.** Nothing under `app/` or `static/` opens, imports or mentions it (a test checks).
* **Nothing is merged automatically.** A person decides each row with `python3 scripts/review_queue.py` (`list`, `show`, `edit`,
  `accept`, `reject`). An accepted glossary candidate becomes one line in `dataset/glossary_additions.jsonl`; an accepted paraphrase or
  disagreement becomes one gold-format line in `dataset/failures.jsonl`. Both still say `needs_native_review` until a native speaker
  has looked and the reviewer says so (`--native-reviewed`). Adding a word to the language packs is then a hand edit.
* `failures.jsonl` is a **development** set: it is never the held-out set (`dataset/heldout.jsonl` is written by someone who did not
  tune the parser), and rows from it must not be copied there.

See `docs/LLM_ASSIST.md`.
