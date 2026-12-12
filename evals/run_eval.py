"""Score the engine on evals/negotiation_cases.jsonl (does NOT run in `make test`).

    python evals/run_eval.py            # summary + every failure
    python evals/run_eval.py --tag basis_total
    python evals/run_eval.py --json out.json

Each case lists only the fields it cares about. `scope: "ask"` means the correct behaviour is
to ASK the artisan (per piece or total?) because the utterance is genuinely ambiguous. The
engine passes it only if it sets entities["needs_price_basis"] = True.
A failure is flagged DANGEROUS when the order total the artisan would hear is >2x off.
"""
import argparse, asyncio, json, os, re, sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
[os.environ.pop(_k, None) for _k in ("OPENAI_API_KEY", "LLM_API_KEY", "ASR_API_KEY")]  # always score the deterministic zero-key engine
os.environ["VYAPAR_TODAY"] = "2026-12-10"  # deadlines resolve against a fixed "today"
from app.engine import generate_b2b_draft  # noqa: E402

_CUR = {"₹": "INR", "$": "USD", "€": "EUR", "£": "GBP"}


def _num(s):
    m = re.search(r"\d[\d,]*(?:\.\d+)?", s or "")
    return float(m.group(0).replace(",", "")) if m else None


def _days(timeline):
    m = re.search(r"([\d.]+)\s*(week|day|month)", timeline or "")
    if not m:
        return None
    return float(m.group(1)) * {"week": 7, "day": 1, "month": 30}[m.group(2)]


def observe(res):
    e = res["entities"]
    price = e.get("price")
    return {
        "clarify": res["needs_clarification"],
        "qty": _num(e.get("quantity")),
        "price": _num(price),
        "currency": _CUR.get((price or "")[:1]),
        "scope": "ask" if e.get("needs_price_basis") else e.get("price_scope"),
        "total": _num(e.get("total_price")) if e.get("total_price") else None,
        "lead_days": _days(e.get("timeline")),
        "deadline": e.get("deadline_iso"),
        "deadline_kind": e.get("deadline_kind"),
        "deadline_confirm": bool(e.get("deadline_confirm")),
        "urgent": bool(e.get("urgent")),
    }


def same(a, b):
    if a is None or b is None:
        return a is None and b is None
    if isinstance(a, (str, bool)) or isinstance(b, (str, bool)):
        return a == b
    return abs(float(a) - float(b)) < 1e-6


async def run(cases):
    out = []
    for c in cases:
        lang = c["lang"] if c["lang"] in ("hi", "mr", "hr", "gu", "ta", "te", "bn", "kn", "ml") else "hi"
        obs = observe(await generate_b2b_draft(c["text"], lang))
        bad = [k for k, v in c["expect"].items() if not same(obs.get(k), v)]
        exp_total = c["expect"].get("total")
        danger = bool(bad and exp_total and obs.get("total") and not (0.5 <= obs["total"] / exp_total <= 2))
        out.append({"case": c, "obs": obs, "bad": bad, "danger": danger})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag")
    ap.add_argument("--json")
    args = ap.parse_args()
    cases = [json.loads(l) for l in (ROOT / "evals/negotiation_cases.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    if args.tag:
        cases = [c for c in cases if args.tag in c["tags"]]
    results = asyncio.run(run(cases))

    by_tag = defaultdict(lambda: [0, 0])
    for r in results:
        for t in r["case"]["tags"]:
            by_tag[t][1] += 1
            by_tag[t][0] += not r["bad"]
    passed = sum(not r["bad"] for r in results)
    print(f"\nOVERALL  {passed}/{len(results)} passed ({100*passed//max(1,len(results))}%)   "
          f"dangerous (total >2x off): {sum(r['danger'] for r in results)}\n")
    print(f"{'tag':<20}{'pass':>8}")
    for t, (p, n) in sorted(by_tag.items(), key=lambda kv: kv[1][0] / kv[1][1]):
        print(f"{t:<20}{p:>4}/{n:<3}")
    print("\nFAILURES")
    for r in results:
        if not r["bad"]:
            continue
        c, o = r["case"], r["obs"]
        flag = "  !! DANGEROUS" if r["danger"] else ""
        print(f"\n[{c['id']}] {c['text']}{flag}")
        for k in r["bad"]:
            print(f"    {k}: expected {c['expect'][k]!r}, got {o.get(k)!r}")
        if c.get("note"):
            print(f"    note: {c['note']}")
    if args.json:
        Path(args.json).write_text(json.dumps([{**r["case"], "obs": r["obs"], "bad": r["bad"]} for r in results], ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
