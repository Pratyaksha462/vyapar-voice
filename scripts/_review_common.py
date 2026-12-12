"""Shared by scripts/llm_expand.py and scripts/review_queue.py (and read by dataset/eval_llm.py). DEV-TIME ONLY.

Nothing under app/ imports this or reads the files it manages: the runtime never sees an LLM-made row. A row enters the product
only when a person accepts it AND then copies it into the code or the data by hand (nothing here merges anything).

A queue row, always:
  id, kind (glossary_candidate | paraphrase | disagreement), status (pending | accepted | rejected), source "llm_synthetic",
  review "needs_native_review", created_at, model, plus the fields of its kind.
"""

import hashlib
import json
import os
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

ROOT = Path(__file__).resolve().parent.parent

STATUS_PENDING, STATUS_ACCEPTED, STATUS_REJECTED = "pending", "accepted", "rejected"
SOURCE = "llm_synthetic"
REVIEW = "needs_native_review"
KINDS = {"glossary": "glossary_candidate", "paraphrase": "paraphrase", "disagree": "disagreement"}
QUEUE_FILES = {"glossary_candidate": "glossary_candidates.jsonl", "paraphrase": "paraphrases.jsonl", "disagreement": "disagreements.jsonl"}


@dataclass
class Paths:
    queue_dir: Path = ROOT / "dataset" / "review_queue"
    failures: Path = ROOT / "dataset" / "failures.jsonl"
    additions: Path = ROOT / "dataset" / "glossary_additions.jsonl"
    seeds: Path = ROOT / "dataset" / "negotiation_gold.jsonl"

    def queue_file(self, kind: str) -> Path:
        return self.queue_dir / QUEUE_FILES[kind]


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def row_id(kind: str, *parts: Any) -> str:
    digest = hashlib.sha1("\x1f".join(str(p) for p in parts).encode("utf-8")).hexdigest()[:10]
    return f"q-{kind[:4]}-{digest}"


def read_rows(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def write_rows(path: Path, rows: Iterable[Dict[str, Any]]) -> None:
    """Rewrite a file atomically (a crash never leaves half a queue)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            for row in rows:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def append_rows(path: Path, rows: List[Dict[str, Any]]) -> int:
    """Append rows whose id is not already in the file. Returns how many were added."""
    existing = read_rows(path)
    seen = {r.get("id") for r in existing}
    fresh = [r for r in rows if r.get("id") not in seen]
    if fresh:
        write_rows(path, existing + fresh)
    return len(fresh)


def queue_row(kind: str, rid: str, model: str, **fields: Any) -> Dict[str, Any]:
    """The common part of every queue row: pending, from the LLM, and in need of a native speaker."""
    return {"id": rid, "kind": kind, "status": STATUS_PENDING, "source": SOURCE, "review": REVIEW,
            "created_at": now_iso(), "model": model, **fields}


# ---------------------------------------------------------------------------
# The model's slot schema <-> the dataset's gold block
# ---------------------------------------------------------------------------
_BASIS_TO_GOLD = {"unit": "per_unit", "total": "total", "unknown": "unknown"}
_BASIS_FROM_GOLD = {v: k for k, v in _BASIS_TO_GOLD.items()}


def gold_to_slots(gold: Dict[str, Any]) -> Dict[str, Any]:
    """A gold block as slots (what the validator and the comparison speak)."""
    return {
        "quantity": gold.get("quantity"), "unit": gold.get("unit") if gold.get("unit") in
        ("piece", "saree", "meter", "set", "kg", "yard", "box", "pair", "painting", "basket") else None,
        "price": gold.get("price_value"), "currency": gold.get("currency"),
        "price_basis": _BASIS_FROM_GOLD.get(gold.get("price_basis"), "unknown"), "lead_days": gold.get("lead_days"),
        "product": None, "intent": "unknown",
    }


def slots_to_gold(slots: Dict[str, Any]) -> Dict[str, Any]:
    """Slots as a gold block, with the total and the expected action worked out from the basis (the dataset's own rule)."""
    basis = _BASIS_TO_GOLD.get(slots.get("price_basis"), "unknown")
    q, p = slots.get("quantity"), slots.get("price")
    total: Optional[float] = None
    if basis == "total":
        total = p
    elif basis == "per_unit" and q is not None and p is not None:
        total = q * p
    return {
        "unit": slots.get("unit") or "piece", "quantity": q, "price_value": p, "currency": slots.get("currency") or "INR",
        "price_basis": basis, "lead_days": slots.get("lead_days"),
        "expected_total": total, "expected_action": "ask_basis" if basis == "unknown" else "accept",
    }
