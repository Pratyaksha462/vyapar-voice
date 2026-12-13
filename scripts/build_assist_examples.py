#!/usr/bin/env python3
"""Build data/assist_examples.jsonl: the labelled examples the LLM assist is shown (see app/assist_context.py). Dev-time only.

Sources (and nothing else):
  dataset/negotiation_gold.jsonl   only rows with split == "train" (dev, test and the held-out set are never read)
  dataset/failures.jsonl           rows a person accepted through scripts/review_queue.py (if the file exists)

A row becomes an example only if the app's own checks would accept its labels against its own sentence (llm_assist.validate_slots):
a currency that was not said becomes null (that is what the sentence says), and a row whose labels the checks would refuse is left out,
so the model is never taught something the checks would later throw away. Same phrasing with other numbers is kept once.
The result is deterministic. `--check` exits 1 if the committed file is out of date.

    python3 scripts/build_assist_examples.py            # write data/assist_examples.jsonl
    python3 scripts/build_assist_examples.py --check
"""

import argparse
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import assist_context, llm_assist  # noqa: E402

PER_BUCKET = 24
BASIS = {"per_unit": "unit", "total": "total", "unknown": "unknown"}


def to_slots(gold: Dict[str, Any]) -> Dict[str, Any]:
    unit = llm_assist.UNIT_ALIASES.get(str(gold.get("unit") or "").lower(), str(gold.get("unit") or "").lower()) or None
    return {
        "quantity": gold.get("quantity"),
        "unit": unit if unit in llm_assist.UNITS else None,
        "price": gold.get("price_value"),
        "currency": gold.get("currency"),
        "price_basis": BASIS.get(gold.get("price_basis"), "unknown"),
        "lead_days": gold.get("lead_days"),
        "product": None,
        "intent": "quote",
    }


def checked_slots(slots: Dict[str, Any], utterance: str) -> Optional[Dict[str, Any]]:
    ok, reasons, clean = llm_assist.validate_slots(slots, utterance)
    if ok:
        return {k: clean.get(k) for k in assist_context.SLOT_ORDER}
    if all(r.startswith("currency_not_named") for r in reasons):
        slots = {**slots, "currency": None}
        ok, _, clean = llm_assist.validate_slots(slots, utterance)
        if ok:
            return {k: clean.get(k) for k in assist_context.SLOT_ORDER}
    return None


def _order(row_id: str) -> str:
    return hashlib.sha1(row_id.encode("utf-8")).hexdigest()


def candidates(dataset_dir: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    gold = dataset_dir / "negotiation_gold.jsonl"
    if gold.exists():
        for line in gold.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                if r.get("split") == "train":
                    rows.append({**r, "_source": "synthetic_train"})
    failures = dataset_dir / "failures.jsonl"
    if failures.exists():
        for line in failures.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rows.append({**json.loads(line), "_source": "reviewed_failure"})
    return rows


def build(dataset_dir: Path, per_bucket: int = PER_BUCKET) -> List[Dict[str, Any]]:
    buckets: Dict[tuple, List[Dict[str, Any]]] = defaultdict(list)
    for r in sorted(candidates(dataset_dir), key=lambda r: _order(r["id"])):
        slots = checked_slots(to_slots(r["gold"]), r["utterance"])
        if slots is None:
            continue
        buckets[(r["_source"], r.get("script"), slots["price_basis"])].append(
            {"id": r["id"], "script": r.get("script"), "utterance": r["utterance"], "slots": slots, "source": r["_source"]})
    out: List[Dict[str, Any]] = []
    for key in sorted(buckets, key=lambda k: tuple(str(x) for x in k)):
        seen = set()
        taken = 0
        for row in buckets[key]:
            shape = tuple(assist_context.tokens(row["utterance"]))
            if shape in seen:
                continue
            seen.add(shape)
            out.append(row)
            taken += 1
            if key[0] == "synthetic_train" and taken >= per_bucket:     # a reviewed failure is always kept
                break
    return sorted(out, key=lambda r: r["id"])


def render(rows: List[Dict[str, Any]]) -> str:
    return "".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n" for r in rows)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dataset-dir", default=str(ROOT / "dataset"))
    ap.add_argument("--out", default=str(ROOT / "data" / assist_context.FILENAME))
    ap.add_argument("--per-bucket", type=int, default=PER_BUCKET)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)
    text = render(build(Path(args.dataset_dir), args.per_bucket))
    out = Path(args.out)
    if args.check:
        if out.exists() and out.read_text(encoding="utf-8") == text:
            print(f"OK: {out} is up to date")
            return 0
        print(f"OUT OF DATE: run python3 scripts/build_assist_examples.py ({out})")
        return 1
    out.write_text(text, encoding="utf-8")
    by: Dict[str, int] = defaultdict(int)
    for line in text.splitlines():
        r = json.loads(line)
        by[f"{r['script']}/{r['slots']['price_basis']}"] += 1
    print(f"wrote {len(text.splitlines())} examples to {out}")
    for k in sorted(by):
        print(f"  {k}: {by[k]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
