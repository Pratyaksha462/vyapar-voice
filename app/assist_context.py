"""What the LLM assist is shown from OUR data (in-context learning: nothing is trained, nothing is stored).

For the sentence being read, `context_block` picks the few labelled examples that look most like it, from `data/assist_examples.jsonl`
(built by `scripts/build_assist_examples.py` from the TRAIN rows of the synthetic gold set and from reviewed failures, never from the
dev / test / held-out rows), and adds the meaning of any trade word in the sentence from our own glossary (kodi, darjan ...).
The model sees "this kind of phrase -> these terms" and can read a similar new phrase the same way.

What does NOT change: every answer is still checked against what was actually said (app/llm_assist.validate_slots), so an example's
numbers can never reach the artisan: a number copied from an example is not in the transcript and discards the suggestion.
The examples are synthetic rows from this repository. Nothing about the user, the shop or the deal is added to the request.
A missing or broken file means no examples, never an error. Switch off with LLM_ASSIST_EXAMPLES=0.
"""

import json
import math
import re
from collections import Counter
from functools import lru_cache
from typing import Any, Dict, List, Optional, Set, Tuple

from app import llm_config, refdata

FILENAME = "assist_examples.jsonl"
MAX_EXAMPLES = 4
MAX_BLOCK_CHARS = 1500
SLOT_ORDER = ("quantity", "unit", "price", "currency", "price_basis", "lead_days", "product", "intent")

_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
_SPLIT = re.compile(r"[\s,.;:!?()\[\]{}\"'/\\|\-_=+*&^%$#@~`<>₹।॥]+")


def tokens(text: str) -> List[str]:
    """Lower-case words with every number removed (the numbers differ, the phrasing is what is being matched)."""
    return [t for t in _SPLIT.split(_NUMBER.sub(" ", (text or "").lower())) if t]


def _features(text: str) -> Counter:
    """Whole words plus 3-letter pieces of longer words, so spelling variants (hafte / hafta, rupaye / rupay) still overlap."""
    feats: Counter = Counter()
    for tok in tokens(text):
        feats["w:" + tok] += 1
        if len(tok) >= 4:
            padded = f"^{tok}$"
            for i in range(len(padded) - 2):
                feats["g:" + padded[i:i + 3]] += 1
    return feats


class _Index:
    def __init__(self, rows: List[Dict[str, Any]]) -> None:
        self.rows = rows
        feats = [_features(r["utterance"]) for r in rows]
        df: Counter = Counter()
        for f in feats:
            df.update(f.keys())
        n = max(1, len(rows))
        self.idf = {k: math.log((n + 1) / (c + 1)) + 1.0 for k, c in df.items()}
        self.vecs: List[Tuple[Dict[str, float], float]] = []
        for f in feats:
            vec = {k: v * self.idf[k] for k, v in f.items()}
            self.vecs.append((vec, math.sqrt(sum(x * x for x in vec.values())) or 1.0))

    def rank(self, text: str) -> List[Tuple[float, int]]:
        q = {k: v * self.idf[k] for k, v in _features(text).items() if k in self.idf}
        qn = math.sqrt(sum(x * x for x in q.values())) or 1.0
        scored = []
        for i, (vec, vn) in enumerate(self.vecs):
            small, big = (q, vec) if len(q) <= len(vec) else (vec, q)
            dot = sum(v * big.get(k, 0.0) for k, v in small.items())
            if dot > 0:
                scored.append((dot / (qn * vn), i))
        scored.sort(key=lambda t: (-t[0], t[1]))
        return scored


def _valid_row(r: Any) -> bool:
    return (isinstance(r, dict) and isinstance(r.get("id"), str) and isinstance(r.get("utterance"), str) and r["utterance"].strip()
            and isinstance(r.get("slots"), dict) and set(r["slots"]) == set(SLOT_ORDER))


@lru_cache(maxsize=1)
def _load() -> Tuple[Optional[_Index], Tuple[str, ...]]:
    path = refdata.reference_path(FILENAME)
    if path is None:
        return None, ()
    rows: List[Dict[str, Any]] = []
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                if _valid_row(row):
                    rows.append(row)
    except Exception:  # noqa: BLE001  a broken file means no examples, never an error
        return None, ()
    if not rows:
        return None, ()
    return _Index(rows), tuple(r["id"] for r in rows)


def clear_cache() -> None:
    _load.cache_clear()


def example_count() -> int:
    return len(_load()[1])


def example_ids() -> Set[str]:
    """Ids of the rows used as examples (the evaluation leaves these out so it never marks its own homework)."""
    return set(_load()[1])


def similar_examples(transcript: str, k: int = MAX_EXAMPLES) -> List[Dict[str, Any]]:
    index, _ = _load()
    if index is None or not tokens(transcript):
        return []
    chosen: List[Dict[str, Any]] = []
    seen: Set[Tuple[str, ...]] = set()
    for score, i in index.rank(transcript):
        if score < 0.15:
            break
        row = index.rows[i]
        shape = tuple(tokens(row["utterance"]))
        if shape in seen:                                  # the same phrasing with other numbers adds nothing
            continue
        seen.add(shape)
        chosen.append(row)
        if len(chosen) >= k:
            break
    return chosen


def trade_word_lines(transcript: str) -> List[str]:
    """What the trade words in this sentence mean (from the engine's own glossary: the rules read them the same way)."""
    from app import engine
    words = set(tokens(transcript))
    lines = []
    for term, info in engine.TRADE_GLOSSARY.items():
        if term.lower() not in words:
            continue
        if info.get("multiply"):
            lines.append(f'"{term}" is a count: 1 {term} = {info["multiply"]} {info.get("replace", "pieces")} (so 2 {term} = {2 * int(info["multiply"])})')
        elif info.get("replace"):
            lines.append(f'"{term}" means {info["replace"]}')
    return lines


def _slots_json(slots: Dict[str, Any]) -> str:
    return json.dumps({k: slots.get(k) for k in SLOT_ORDER}, ensure_ascii=False, separators=(",", ":"))


def context_block(transcript: str) -> str:
    """Text appended to the fixed instructions for THIS sentence; "" when there is nothing to add (or the switch is off)."""
    if not llm_config.examples_enabled():
        return ""
    examples = similar_examples(transcript)
    words = trade_word_lines(transcript)

    def build(n: int) -> str:
        parts: List[str] = []
        if n:
            parts.append("Solved examples from our own labelled data (same kind of sentence; these numbers are NOT in the sentence you are reading, "
                         "never copy a number from here):")
            parts += [f'"{r["utterance"]}" -> {_slots_json(r["slots"])}' for r in examples[:n]]
        if words:
            parts.append("Trade words in the sentence you are reading: " + "; ".join(words) + ".")
        return "\n".join(parts)

    n = len(examples)
    block = build(n)
    while n and len(block) > MAX_BLOCK_CHARS:               # drop the least similar example rather than cut one in half
        n -= 1
        block = build(n)
    return block
