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

Exit code is 1 when a gate flag is breached, so it can run in CI:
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
os.environ.pop("OPENAI_API_KEY", None)  # always score the deterministic zero-key engine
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--split", default="all", help="all | train | dev | test")
    ap.add_argument("--max-wrong-total", type=float, default=None, help="exit 1 if overall wrong-total rate exceeds this")
    ap.add_argument("--max-silent-guess", type=float, default=None, help="exit 1 if overall silent-guess rate exceeds this")
    ap.add_argument("--max-over-ask", type=float, default=None, help="exit 1 if overall over-ask rate exceeds this")
    ap.add_argument("--fail-under", type=float, default=None, help="legacy: exit 1 if (1 - wrong_total_rate) is below this")
    ap.add_argument("--show-failures", type=int, default=0, metavar="N", help="print up to N misread rows")
    a = ap.parse_args()

    rows = [json.loads(l) for l in open(a.path, encoding="utf-8") if l.strip()]
    if a.split != "all":
        rows = [r for r in rows if r["split"] == a.split]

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
    print(f"\nOVERALL  wrong_total={rates['wrong_total']:.4f}  silent_guess={rates['silent_guess']:.4f}  "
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
    gated = any(x is not None for x in (a.max_wrong_total, a.max_silent_guess, a.max_over_ask, a.fail_under))
    if breaches:
        print("GATE FAILED: " + "; ".join(breaches))
        sys.exit(1)
    if gated:
        print("GATE PASSED")


if __name__ == "__main__":
    main()
