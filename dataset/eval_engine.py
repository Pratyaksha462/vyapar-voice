#!/usr/bin/env python3
"""Evaluate the Vyapar-Voice parser against negotiation_gold.jsonl (the "dataset gate").

Run from the REPO ROOT:
  python3 dataset/eval_engine.py dataset/negotiation_gold.jsonl
  python3 dataset/eval_engine.py dataset/negotiation_gold.jsonl --split test --max-wrong-total 0.02 --max-silent-guess 0.02

What is measured (the ones that cost the artisan money are marked $):
  $ WRONG TOTAL   the engine produced an order total that differs from the true total (basis was known)
  $ SILENT GUESS  the price basis was genuinely unclear (per piece vs total) and the engine picked
                  one instead of asking
    OVER-ASK      the basis was clear but the engine asked anyway (annoying, not a money error)
    qty/price/cur/lead  slot accuracy

The engine's REAL fields are read (nothing is inferred by this script):
  entities["needs_price_basis"]  True  -> the engine asked "per piece or total?" (no total is produced)
  entities["price_scope"]        "total" | "unit"  -> how the engine priced the order when it did not ask

HELD-OUT MODE (`--heldout`, used by `make eval-heldout`): scores dataset/heldout.jsonl with exactly the same metrics,
reported separately from the synthetic set. Before scoring it validates every row against
dataset/heldout.schema.json, refuses rows that were copied from the synthetic set, and rejects any row whose author
says they tuned the parser. An empty file prints "no rows" and exits 0.

Exit code is 1 when a gate flag is breached, so it can run in CI (and 1 if a gate is requested but there are no rows):
  --max-wrong-total 0.02     overall wrong-total rate must be <= 2%
  --max-silent-guess 0.02    overall silent-guess rate must be <= 2%
  --max-over-ask 0.10        (optional) overall over-ask rate
  --fail-under 0.98          (legacy) total accuracy = 1 - wrong_total_rate
"""
import argparse
import asyncio
import collections
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
[os.environ.pop(_k, None) for _k in ("OPENAI_API_KEY", "LLM_API_KEY", "ASR_API_KEY")]  # always score the deterministic zero-key engine
from app.engine import generate_b2b_draft  # noqa: E402

# which artisan-language pack reads each script (the utterance language, not the buyer's)
LANG_FOR_SCRIPT = {"hi-deva": "hi", "hi-latn": "hi", "en": "hi", "mr-deva": "mr", "gu-gujr": "gu"}


def num(s):
    m = re.search(r"\d+(?:\.\d+)?", (s or "").replace(",", ""))
    return float(m.group(0)) if m else None


def lead_days(tl):
    if not tl:
        return None
    n = num(tl)
    t = tl.lower()
    return None if n is None else int(n * (7 if "week" in t else 30 if "month" in t else 1))


def run(loop, row):
    lang = LANG_FOR_SCRIPT.get(row["script"], "hi")
    res = loop.run_until_complete(generate_b2b_draft(row["utterance"], lang))
    e = res["entities"]
    q, p = num(e.get("quantity")), num(e.get("price"))
    cur = "USD" if (e.get("price") or "").startswith("$") else "INR"
    asked = bool(e.get("needs_price_basis"))
    basis = "unknown" if asked else ("total" if (e.get("price_scope") or "unit") == "total" else "per_unit")
    total = None
    if not asked and p is not None:
        if basis == "total":
            total = p
        elif q:
            total = q * p
    return {"q": q, "p": p, "cur": cur, "lead": lead_days(e.get("timeline")), "basis": basis, "asked": asked, "total": total}


def pct(a, b):
    return "  n/a" if not b else f"{100 * a / b:5.1f}%"


# ---------------------------------------------------------------------------
# Held-out rows: a small, dependency-free validator for dataset/heldout.schema.json
# ---------------------------------------------------------------------------
_JSON_TYPES = {
    "string": lambda v: isinstance(v, str),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
    "null": lambda v: v is None,
    "boolean": lambda v: isinstance(v, bool),
    "object": lambda v: isinstance(v, dict),
    "array": lambda v: isinstance(v, list),
}


def schema_problems(schema, value, path="row"):
    """Problems of `value` against the subset of JSON Schema the held-out schema uses: type, enum, const,
    required, properties, additionalProperties, minLength, minimum, pattern, items."""
    out = []
    types = schema.get("type")
    if types is not None:
        wanted = types if isinstance(types, list) else [types]
        if not any(_JSON_TYPES[t](value) for t in wanted):
            return [f"{path}: expected {'/'.join(wanted)}, got {type(value).__name__}"]
    if "const" in schema and value != schema["const"]:
        out.append(f"{path}: must be {schema['const']!r}, got {value!r}")
    if "enum" in schema and value not in schema["enum"]:
        out.append(f"{path}: must be one of {schema['enum']}, got {value!r}")
    if isinstance(value, str):
        if "minLength" in schema and len(value.strip()) < schema["minLength"]:
            out.append(f"{path}: too short (needs at least {schema['minLength']} characters)")
        if "pattern" in schema and not re.search(schema["pattern"], value):
            out.append(f"{path}: {value!r} does not match {schema['pattern']}")
    if isinstance(value, (int, float)) and not isinstance(value, bool) and "minimum" in schema and value < schema["minimum"]:
        out.append(f"{path}: {value} is below the minimum {schema['minimum']}")
    if isinstance(value, dict):
        for key in schema.get("required", []):
            if key not in value:
                out.append(f"{path}: missing required field '{key}'")
        props = schema.get("properties", {})
        if schema.get("additionalProperties") is False:
            out.extend(f"{path}: unexpected field '{k}'" for k in value if k not in props)
        for key, sub in props.items():
            if key in value:
                out.extend(schema_problems(sub, value[key], f"{path}.{key}"))
    if isinstance(value, list) and "items" in schema:
        for i, item in enumerate(value):
            out.extend(schema_problems(schema["items"], item, f"{path}[{i}]"))
    return out


def gold_consistency_problems(gold):
    """The gold block must agree with itself (a mislabelled row would corrupt the metrics)."""
    out = []
    basis, total, q, p = gold.get("price_basis"), gold.get("expected_total"), gold.get("quantity"), gold.get("price_value")
    if basis == "unknown":
        if total is not None:
            out.append("gold: price_basis 'unknown' needs expected_total null")
        if gold.get("expected_action", "ask_basis") != "ask_basis":
            out.append("gold: price_basis 'unknown' needs expected_action 'ask_basis'")
    else:
        if total is None:
            out.append(f"gold: price_basis '{basis}' needs a numeric expected_total")
        elif basis == "total" and p is not None and total != p:
            out.append("gold: for a total price, expected_total must equal price_value")
        elif basis == "per_unit" and q is not None and p is not None and total != q * p:
            out.append("gold: for a per-piece price, expected_total must equal quantity x price_value")
        if gold.get("expected_action", "accept") != "accept":
            out.append(f"gold: price_basis '{basis}' needs expected_action 'accept'")
    return out


def load_heldout_rows(path, schema_path, synthetic_path):
    """(rows, problems). Problems carry the line number so the person adding rows can fix them."""
    problems, rows, seen_ids = [], [], set()
    schema = json.loads(Path(schema_path).read_text(encoding="utf-8"))
    synthetic = set()
    if Path(synthetic_path).exists():
        synthetic = {json.loads(l)["utterance"].strip().lower() for l in open(synthetic_path, encoding="utf-8") if l.strip()}
    for n, line in enumerate(open(path, encoding="utf-8"), start=1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except ValueError as exc:
            problems.append(f"line {n}: not valid JSON ({exc})")
            continue
        found = schema_problems(schema, row)
        if isinstance(row, dict) and isinstance(row.get("gold"), dict) and not found:
            found.extend(gold_consistency_problems(row["gold"]))
        if isinstance(row, dict):
            if row.get("id") in seen_ids:
                found.append(f"row.id: '{row.get('id')}' is used twice")
            seen_ids.add(row.get("id"))
            if str(row.get("utterance", "")).strip().lower() in synthetic:
                found.append("row.utterance: copied from the synthetic set (held-out rows must be new)")
        problems.extend(f"line {n}: {p}" for p in found)
        if not found:
            rows.append(row)
    return rows, problems


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--split", default="all", help="all | train | dev | test")
    ap.add_argument("--max-wrong-total", type=float, default=None, help="exit 1 if overall wrong-total rate exceeds this")
    ap.add_argument("--max-silent-guess", type=float, default=None, help="exit 1 if overall silent-guess rate exceeds this")
    ap.add_argument("--max-over-ask", type=float, default=None, help="exit 1 if overall over-ask rate exceeds this")
    ap.add_argument("--fail-under", type=float, default=None, help="legacy: exit 1 if (1 - wrong_total_rate) is below this")
    ap.add_argument("--show-failures", type=int, default=0, metavar="N", help="print up to N misread rows")
    ap.add_argument("--heldout", action="store_true",
                    help="score a held-out file: validate every row first, report separately from the synthetic set")
    ap.add_argument("--schema", default=str(ROOT / "dataset" / "heldout.schema.json"), help="held-out row schema")
    ap.add_argument("--synthetic", default=str(ROOT / "dataset" / "negotiation_gold.jsonl"),
                    help="the synthetic set that held-out rows must not be copied from")
    a = ap.parse_args()
    gated = any(x is not None for x in (a.max_wrong_total, a.max_silent_guess, a.max_over_ask, a.fail_under))

    if a.heldout:
        rows, problems = load_heldout_rows(a.path, a.schema, a.synthetic)
        if problems:
            print(f"HELD-OUT SET {a.path}: {len(problems)} problem(s), nothing was scored:")
            for p in problems[:50]:
                print(f"  {p}")
            if len(problems) > 50:
                print(f"  ... and {len(problems) - 50} more")
            sys.exit(2)
    else:
        rows = [json.loads(l) for l in open(a.path, encoding="utf-8") if l.strip()]
    if a.split != "all":
        rows = [r for r in rows if r["split"] == a.split]

    if not rows:
        label = "HELD-OUT SET" if a.heldout else "DATASET"
        print(f"{label}: no rows in {a.path} (split={a.split}); nothing to evaluate.")
        if a.heldout:
            print("Held-out rows must be written by someone who did not tune the parser; see dataset/README.md.")
        if gated:
            print("GATE FAILED: there are no rows, so no rate can be measured")
            sys.exit(1)
        return
    if a.heldout:
        print(f"HELD-OUT SET (never used for tuning): {a.path}\n")

    M = collections.defaultdict(collections.Counter)
    bad = []
    loop = asyncio.new_event_loop()
    for r in rows:
        g, o = r["gold"], run(loop, r)
        for key in ("ALL", r["script"], "basis:" + g["price_basis"]):
            c = M[key]
            c["n"] += 1
            c["qty_ok"] += o["q"] == g["quantity"]
            c["price_ok"] += o["p"] == g["price_value"]
            c["cur_ok"] += o["cur"] == g["currency"]
            if g["lead_days"] is not None:
                c["lead_n"] += 1
                c["lead_ok"] += o["lead"] == g["lead_days"]
            if g["price_basis"] == "unknown":
                c["unk_n"] += 1
                c["silent"] += not o["asked"]
            else:
                c["known_n"] += 1
                c["over_ask"] += o["asked"]
                if not o["asked"]:
                    c["answered"] += 1
                    c["wrong_total"] += o["total"] != g["expected_total"]
        if g["price_basis"] == "unknown" and not o["asked"]:
            bad.append((r, o, "SILENT GUESS"))
        elif g["price_basis"] != "unknown" and not o["asked"] and o["total"] != g["expected_total"]:
            bad.append((r, o, "WRONG TOTAL"))
    loop.close()

    print(f"{'slice':16}{'n':>6}{'qty':>8}{'price':>8}{'cur':>8}{'lead':>8}{'WRONG TOTAL':>13}{'SILENT GUESS':>14}{'OVER-ASK':>10}")
    for k in sorted(M, key=lambda x: (x != "ALL", x)):
        c = M[k]
        print(
            f"{k:16}{c['n']:>6}{pct(c['qty_ok'], c['n']):>8}{pct(c['price_ok'], c['n']):>8}{pct(c['cur_ok'], c['n']):>8}"
            f"{pct(c['lead_ok'], c['lead_n']):>8}{pct(c['wrong_total'], c['answered']):>13}"
            f"{pct(c['silent'], c['unk_n']):>14}{pct(c['over_ask'], c['known_n']):>10}"
        )

    c = M["ALL"]
    rates = {
        "wrong_total": c["wrong_total"] / c["answered"] if c["answered"] else 0.0,
        "silent_guess": c["silent"] / c["unk_n"] if c["unk_n"] else 0.0,
        "over_ask": c["over_ask"] / c["known_n"] if c["known_n"] else 0.0,
    }
    print(f"\n{'HELD-OUT ' if a.heldout else ''}OVERALL  wrong_total={rates['wrong_total']:.4f}  silent_guess={rates['silent_guess']:.4f}  "
          f"over_ask={rates['over_ask']:.4f}  (n={c['n']}, split={a.split})")

    if a.show_failures:
        print(f"\nFirst {a.show_failures} misreads:")
        for r, o, why in bad[:a.show_failures]:
            print(f"  [{why}] {r['id']} ({r['script']}): {r['utterance']}")
            print(f"      gold: qty={r['gold']['quantity']} price={r['gold']['price_value']} basis={r['gold']['price_basis']} "
                  f"total={r['gold']['expected_total']} | engine: qty={o['q']} price={o['p']} basis={o['basis']} total={o['total']}")

    breaches = []
    if a.max_wrong_total is not None and rates["wrong_total"] > a.max_wrong_total:
        breaches.append(f"wrong-total rate {rates['wrong_total']:.4f} > allowed {a.max_wrong_total}")
    if a.max_silent_guess is not None and rates["silent_guess"] > a.max_silent_guess:
        breaches.append(f"silent-guess rate {rates['silent_guess']:.4f} > allowed {a.max_silent_guess}")
    if a.max_over_ask is not None and rates["over_ask"] > a.max_over_ask:
        breaches.append(f"over-ask rate {rates['over_ask']:.4f} > allowed {a.max_over_ask}")
    if a.fail_under is not None and (1 - rates["wrong_total"]) < a.fail_under:
        breaches.append(f"total accuracy {1 - rates['wrong_total']:.4f} < required {a.fail_under}")
    if breaches:
        print("GATE FAILED: " + "; ".join(breaches))
        sys.exit(1)
    if gated:
        print("GATE PASSED")


if __name__ == "__main__":
    main()
