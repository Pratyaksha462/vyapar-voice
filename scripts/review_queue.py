#!/usr/bin/env python3
"""Review what scripts/llm_expand.py produced. A person decides every row; nothing is ever merged automatically. DEV-TIME ONLY.

  python3 scripts/review_queue.py list [--kind K] [--status pending|accepted|rejected|all] [--limit N]
  python3 scripts/review_queue.py show ID
  python3 scripts/review_queue.py edit ID --set term=... --set meaning_en=...     # fix a row, it stays pending
  python3 scripts/review_queue.py accept ID [--set k=v ...] [--gold quantity=50 price=1200 basis=unit lead_days=14 currency=INR]
  python3 scripts/review_queue.py reject ID --reason "not a real word"

What `accept` does, and all it does:
  glossary_candidate  -> one line appended to dataset/glossary_additions.jsonl (a list for a person to add to the language packs by hand)
  paraphrase          -> one gold-format line appended to dataset/failures.jsonl (the seed's gold labels; `make eval-llm` reads it)
  disagreement        -> the same, but the person must give the TRUE reading with --gold (the model and the rules disagreed: only a
                         person can say who was right); a gold block that contradicts itself is refused
and marks the queue row `accepted`. Accepted rows keep `review: needs_native_review` unless you pass --native-reviewed (only say that
when a native speaker has looked). Nothing here edits app/, data/, the gold set or the held-out set.
"""
import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
for entry in (str(ROOT), str(ROOT / "scripts"), str(ROOT / "dataset")):
    if entry not in sys.path:
        sys.path.insert(0, entry)

import _review_common as rc  # noqa: E402


def _all_queue_rows(paths: "rc.Paths") -> List[Tuple[Path, List[Dict[str, Any]]]]:
    files = sorted(paths.queue_dir.glob("*.jsonl")) if paths.queue_dir.exists() else []
    return [(f, rc.read_rows(f)) for f in files]


def _find(paths: "rc.Paths", rid: str) -> Tuple[Optional[Path], List[Dict[str, Any]], Optional[Dict[str, Any]]]:
    for path, rows in _all_queue_rows(paths):
        for row in rows:
            if row.get("id") == rid:
                return path, rows, row
    return None, [], None


def _short(row: Dict[str, Any]) -> str:
    kind = row.get("kind")
    if kind == "glossary_candidate":
        return f"[{row.get('lang')}/{row.get('term_type')}] {row.get('term')}  =  {row.get('meaning_en')}"
    if kind == "paraphrase":
        return f"[{row.get('script')}] {row.get('utterance')}   (seed {row.get('seed_id')}, rules {'agree' if row.get('rules_agree') else 'MISREAD it'})"
    return f"[{row.get('script')}] {row.get('utterance')}   ({row.get('outcome')}: {', '.join(row.get('differs') or []) or 'unbacked'})"


def _set_path(row: Dict[str, Any], dotted: str, raw: str) -> None:
    """--set a.b=value  (the value is JSON if it parses, else text)."""
    try:
        value: Any = json.loads(raw)
    except ValueError:
        value = raw
    cur = row
    parts = dotted.split(".")
    for key in parts[:-1]:
        cur = cur.setdefault(key, {})
        if not isinstance(cur, dict):
            raise ValueError(f"{dotted}: {key} is not an object")
    if parts[-1] in ("id", "kind", "status", "source", "created_at"):
        raise ValueError(f"{parts[-1]} cannot be edited")
    cur[parts[-1]] = value


def _gold_from_args(pairs: List[str], current: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    fields: Dict[str, Any] = {}
    for pair in pairs:
        if "=" not in pair:
            raise ValueError(f"--gold wants key=value, got {pair!r}")
        key, raw = pair.split("=", 1)
        key = {"basis": "price_basis", "price": "price_value"}.get(key, key)
        if raw.lower() in ("none", "null", ""):
            fields[key] = None
        elif key == "price_basis":
            fields[key] = {"unit": "per_unit", "per_unit": "per_unit", "total": "total", "unknown": "unknown"}.get(raw.lower(), raw)
        elif key in ("currency", "unit"):
            fields[key] = raw.upper() if key == "currency" else raw.lower()
        else:
            number = float(raw)
            fields[key] = int(number) if number.is_integer() else number
    base = dict(current or {})
    base.update(fields)
    return base


def _failures_row(row: Dict[str, Any], gold: Dict[str, Any], native: bool) -> Dict[str, Any]:
    """A gold-format row (the same shape as dataset/negotiation_gold.jsonl) from an accepted paraphrase or disagreement."""
    slots = rc.gold_to_slots(gold)
    slots["price_basis"] = {"per_unit": "unit", "total": "total", "unknown": "unknown"}.get(gold.get("price_basis"), "unknown")
    block = rc.slots_to_gold({**slots, "unit": gold.get("unit")})
    block["unit"] = gold.get("unit") or "piece"
    return {
        "id": "fail-" + row["id"][2:], "script": row.get("script", "hi-deva"), "utterance": row["utterance"], "gold": block,
        "noise": ["llm_" + str(row.get("kind"))], "source": rc.SOURCE, "review": "native_reviewed" if native else rc.REVIEW,
        "split": "failures", "from_queue": row["id"],
    }


def _gold_problems(gold: Dict[str, Any]) -> List[str]:
    from eval_engine import gold_consistency_problems  # the dataset's own rule for a self-consistent gold block

    problems = list(gold_consistency_problems(gold))
    if gold.get("currency") not in ("INR", "USD"):
        problems.append(f"gold: currency must be INR or USD, got {gold.get('currency')!r}")
    if gold.get("quantity") is None and gold.get("price_value") is None:
        problems.append("gold: needs at least a quantity or a price")
    return problems


def main(argv: Optional[List[str]] = None, out=print) -> int:
    ap = argparse.ArgumentParser(description="Review the LLM-made rows. Nothing is merged automatically.")
    ap.add_argument("--queue-dir")
    ap.add_argument("--failures")
    ap.add_argument("--additions")
    sub = ap.add_subparsers(dest="cmd", required=True)
    ls = sub.add_parser("list")
    ls.add_argument("--kind", choices=sorted(rc.QUEUE_FILES))
    ls.add_argument("--status", default="pending", choices=["pending", "accepted", "rejected", "all"])
    ls.add_argument("--limit", type=int, default=50)
    sh = sub.add_parser("show")
    sh.add_argument("id")
    ed = sub.add_parser("edit")
    ed.add_argument("id")
    ed.add_argument("--set", action="append", default=[], metavar="field=value")
    ac = sub.add_parser("accept")
    ac.add_argument("id")
    ac.add_argument("--set", action="append", default=[], metavar="field=value", help="edit the row first")
    ac.add_argument("--gold", nargs="*", default=[], metavar="key=value", help="the TRUE reading (needed for a disagreement)")
    ac.add_argument("--note", default="")
    ac.add_argument("--by", default="reviewer", help="a handle for the audit trail (default: reviewer)")
    ac.add_argument("--native-reviewed", action="store_true", help="say so ONLY if a native speaker reviewed it")
    rj = sub.add_parser("reject")
    rj.add_argument("id")
    rj.add_argument("--reason", required=True)
    rj.add_argument("--by", default="reviewer")
    args = ap.parse_args(argv)

    paths = rc.Paths()
    if args.queue_dir:
        paths.queue_dir = Path(args.queue_dir)
    if args.failures:
        paths.failures = Path(args.failures)
    if args.additions:
        paths.additions = Path(args.additions)

    if args.cmd == "list":
        shown = 0
        for _path, rows in _all_queue_rows(paths):
            for row in rows:
                if args.kind and row.get("kind") != args.kind:
                    continue
                if args.status != "all" and row.get("status") != args.status:
                    continue
                out(f"{row['id']}  {row.get('status'):8} {_short(row)}")
                shown += 1
                if shown >= args.limit:
                    return 0
        if not shown:
            out("nothing to show")
        return 0

    path, rows, row = _find(paths, args.id)
    if row is None:
        out(f"no row with id {args.id}")
        return 1
    if args.cmd == "show":
        out(json.dumps(row, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "reject":
        if row["status"] != rc.STATUS_PENDING:
            out(f"{args.id} is already {row['status']}")
            return 1
        row.update(status=rc.STATUS_REJECTED, reject_reason=args.reason, reviewed_by=args.by, reviewed_at=rc.now_iso())
        rc.write_rows(path, rows)
        out(f"rejected {args.id}: {args.reason}")
        return 0

    if row["status"] != rc.STATUS_PENDING:
        out(f"{args.id} is already {row['status']}; a decided row is not changed")
        return 1
    try:
        for assignment in args.set:
            if "=" not in assignment:
                raise ValueError(f"--set wants field=value, got {assignment!r}")
            _set_path(row, *assignment.split("=", 1))
    except ValueError as exc:
        out(f"cannot edit: {exc}")
        return 1
    if args.cmd == "edit":
        row["edited"] = True
        rc.write_rows(path, rows)
        out(f"edited {args.id} (still pending)")
        return 0

    # accept
    native = args.native_reviewed
    target: Path
    line: Dict[str, Any]
    if row["kind"] == "glossary_candidate":
        target = paths.additions
        line = {"id": "add-" + row["id"][2:], "term_type": row["term_type"], "lang": row["lang"], "term": row["term"], "meaning_en": row.get("meaning_en"),
                "source": rc.SOURCE, "review": "native_reviewed" if native else rc.REVIEW, "from_queue": row["id"]}
    else:
        try:
            gold = _gold_from_args(args.gold, row.get("gold"))
        except ValueError as exc:
            out(f"cannot accept: {exc}")
            return 1
        if not gold:
            out("cannot accept: this row has no gold labels; give the true reading with --gold quantity=... price=... basis=unit|total|unknown "
                "[lead_days=...] [currency=INR|USD] [unit=...]")
            return 1
        gold.setdefault("currency", "INR")
        gold.pop("expected_total", None), gold.pop("expected_action", None)
        line = _failures_row(row, gold, native)
        problems = _gold_problems(line["gold"])
        if problems:
            out("cannot accept: " + "; ".join(problems))
            return 1
        target = paths.failures
    existing = rc.read_rows(target)
    if any(r.get("from_queue") == row["id"] for r in existing):
        out(f"{args.id} is already in {target.name}")
        return 1
    rc.write_rows(target, existing + [line])
    row.update(status=rc.STATUS_ACCEPTED, reviewed_by=args.by, reviewed_at=rc.now_iso(), accepted_into=target.name, note=args.note)
    rc.write_rows(path, rows)
    out(f"accepted {args.id} -> {target.name} (review: {line['review']}). Nothing was merged into the product: add it by hand if it is right.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
