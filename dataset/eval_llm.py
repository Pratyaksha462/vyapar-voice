#!/usr/bin/env python3
"""A/B evaluation: the rules alone against the rules plus the LLM assist (U3).   make eval-llm

Rows come from three files, scored with the same gold labels the rest of the dataset tooling uses:
  dataset/negotiation_gold.jsonl   the synthetic set (the rules read it perfectly, so the assist has almost nothing to do here)
  dataset/failures.jsonl           rows the rules got wrong, accepted by a person through scripts/review_queue.py (if the file exists)
  dataset/heldout.jsonl            the held-out set, validated first exactly as `make eval-heldout` does (if it has rows)

ARM A  rules only: what the deterministic engine says (LLM_REWORD is forced off, LLM_ASSIST is not used).
ARM B  rules + assist: the SAME decision the app makes (llm_assist.assist_for_draft): the model is asked only where the rules asked
       the artisan to repeat or said a number they could not place, only a validated suggestion that reads the numbers differently
       is shown, and then a yes is simulated. By default EVERY shown suggestion is confirmed (--confirm all): the worst case, an
       artisan who says yes to anything. --confirm correct models a careful artisan who only confirms a right suggestion (an upper
       bound, never the number to trust). The confirmed sentence goes through the rules exactly as in the product.

Printed for each arm: wrong_total, silent_guess and over_ask (the dataset gate's three measures; a request to repeat is not an
answer, so it is "asked" here, which differs from eval_engine.py where it counts as a wrong total), then for the rows the rules could
not read or misread ("previously unknown phrasing"): how many the assist read correctly after a yes (coverage), how many suggestions
were shown, right, wrong, or refused by the checks, and the model's latency p50 / p95.

Exit code 1 when the assist INCREASES wrong_total (the count of confirmed readings that give a wrong order total); 2 on a bad held-out
file or usage; 0 otherwise, and 0 with "SKIPPED" when no model is configured (it never invents a result). Needs the same settings as
the app (LLM_API_KEY, LLM_BASE_URL, LLM_MODEL). A real run spends model calls: --max-calls caps them (default 200).
"""
import argparse
import asyncio
import json
import os
import statistics
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
for entry in (str(ROOT), str(ROOT / "dataset")):
    if entry not in sys.path:
        sys.path.insert(0, entry)

# the rules arm must be the deterministic engine whatever the environment says
os.environ["LLM_REWORD"] = "0"
os.environ["LLM_ASSIST"] = "0"

from app import assist_context, llm_assist, llm_config  # noqa: E402
from app.engine import generate_b2b_draft  # noqa: E402

LANG_FOR_SCRIPT = {"hi-deva": "hi", "hi-latn": "hi", "en": "hi", "mr-deva": "mr", "gu-gujr": "gu"}
KEY_NAMES = ("OPENAI_API_KEY", "LLM_API_KEY", "ASR_API_KEY", "LLM_ASSIST", "LLM_REWORD")


def _num(s: Any) -> Optional[float]:
    import re

    m = re.search(r"\d+(?:\.\d+)?", str(s or "").replace(",", ""))
    return float(m.group(0)) if m else None


def _lead(tl: Any) -> Optional[int]:
    n, t = _num(tl), str(tl or "").lower()
    return None if n is None else int(n * (7 if "week" in t else 30 if "month" in t else 1))


def read(result: Dict[str, Any]) -> Dict[str, Any]:
    """The reading of one draft, in the harness's terms. A request to repeat is `asked`, not an answer."""
    e = result["entities"]
    q, p = _num(e.get("quantity")), _num(e.get("price"))
    asked = bool(e.get("needs_price_basis")) or bool(result.get("needs_clarification"))
    basis = "unknown" if asked else ("total" if (e.get("price_scope") or "unit") == "total" else "per_unit")
    total = None
    if not asked and p is not None:
        total = p if basis == "total" else (q * p if q else None)
    return {"q": q, "p": p, "cur": "USD" if str(e.get("price") or "").startswith("$") else "INR", "lead": _lead(e.get("timeline")),
            "basis": basis, "asked": asked, "clarify": bool(result.get("needs_clarification")), "total": total}


def correct(o: Dict[str, Any], g: Dict[str, Any]) -> bool:
    """Did the engine end up with the right reading? A basis that is genuinely unknown must be ASKED, not guessed."""
    if o["q"] != g["quantity"] or o["p"] != g["price_value"] or o["cur"] != g["currency"]:
        return False
    if g["lead_days"] is not None and o["lead"] != g["lead_days"]:
        return False
    if g["price_basis"] == "unknown":
        return o["asked"]
    return (not o["asked"]) and o["total"] == g["expected_total"]


def load_rows(dataset_dir: Path, split: str, limit: int) -> Tuple[List[Dict[str, Any]], Dict[str, int], List[str]]:
    rows: List[Dict[str, Any]] = []
    counts: Dict[str, int] = {}
    problems: List[str] = []
    for name in ("negotiation_gold.jsonl", "failures.jsonl"):
        path = dataset_dir / name
        if path.exists():
            part = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
            if name == "negotiation_gold.jsonl" and split != "all":
                part = [r for r in part if r.get("split") == split]
            if limit and name == "negotiation_gold.jsonl":
                part = part[:limit]
            for r in part:
                r["_file"] = name
            rows += part
            counts[name] = len(part)
    held = dataset_dir / "heldout.jsonl"
    if held.exists() and held.read_text(encoding="utf-8").strip():
        saved = {k: os.environ.get(k) for k in KEY_NAMES}
        try:
            from eval_engine import load_heldout_rows       # importing it clears the key variables; they are restored below

            part, problems = load_heldout_rows(held, dataset_dir / "heldout.schema.json", dataset_dir / "negotiation_gold.jsonl")
        finally:
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
        for r in part:
            r["_file"] = "heldout.jsonl"
        rows += part
        counts["heldout.jsonl"] = len(part)
    return rows, counts, problems


def percentile(values: List[float], pct: float) -> Optional[float]:
    if not values:
        return None
    ordered = sorted(values)
    k = max(0, min(len(ordered) - 1, int(round(pct / 100 * (len(ordered) - 1)))))
    return ordered[k]


def score(outcomes: List[Tuple[Dict[str, Any], Dict[str, Any]]]) -> Dict[str, Any]:
    """wrong_total, silent_guess, over_ask exactly as the dataset gate defines them (counts and rates)."""
    c = {"n": 0, "answered": 0, "wrong_total": 0, "unk_n": 0, "silent": 0, "known_n": 0, "over_ask": 0}
    for o, g in outcomes:
        c["n"] += 1
        if g["price_basis"] == "unknown":
            c["unk_n"] += 1
            c["silent"] += not o["asked"]
        else:
            c["known_n"] += 1
            c["over_ask"] += o["asked"]
            if not o["asked"]:
                c["answered"] += 1
                c["wrong_total"] += o["total"] != g["expected_total"]
    c["wrong_total_rate"] = c["wrong_total"] / c["answered"] if c["answered"] else 0.0
    c["silent_guess_rate"] = c["silent"] / c["unk_n"] if c["unk_n"] else 0.0
    c["over_ask_rate"] = c["over_ask"] / c["known_n"] if c["known_n"] else 0.0
    return c


async def evaluate(rows: List[Dict[str, Any]], *, client: Any = None, confirm: str = "all", max_calls: int = 200) -> Dict[str, Any]:
    """Score both arms. `client` is an injected model (tests); otherwise the configured endpoint is used."""
    llm_assist.reset()
    a: List[Tuple[Dict[str, Any], Dict[str, Any]]] = []
    b: List[Tuple[Dict[str, Any], Dict[str, Any]]] = []
    latencies: List[float] = []
    stats = {"asked": 0, "shown": 0, "shown_right": 0, "shown_wrong": 0, "refused": 0, "failed": 0, "agrees": 0, "calls_skipped_cap": 0,
             "unknown_rows": 0, "unknown_read_by_assist": 0}
    wrong_rows: List[str] = []
    for row in rows:
        g = row["gold"]
        lang = LANG_FOR_SCRIPT.get(row.get("script", "hi-deva"), "hi")
        result = await generate_b2b_draft(row["utterance"], lang)
        base = read(result)
        a.append((base, g))
        after, changed = base, False
        if stats["asked"] < max_calls:
            decision = await llm_assist.assist_for_draft(row["utterance"], lang, result, client=client, force=True)
            if decision.outcome is not None:
                stats["asked"] += 1
                if decision.outcome.latency_ms and not decision.outcome.cached:
                    latencies.append(decision.outcome.latency_ms)
            if decision.reason == "agrees_with_rules":
                stats["agrees"] += 1
            if decision.outcome is not None and decision.outcome.status == "rejected":
                stats["refused"] += 1
            elif decision.outcome is not None and decision.outcome.status not in ("ok",):
                stats["failed"] += 1
            if decision.suggestion is not None:
                stats["shown"] += 1
                confirmed_read = read(await generate_b2b_draft(decision.suggestion["canonical_text"], lang))
                right = correct(confirmed_read, g)
                stats["shown_right" if right else "shown_wrong"] += 1
                if confirm == "all" or right:
                    after, changed = confirmed_read, True
        else:
            stats["calls_skipped_cap"] += 1
        b.append((after, g))
        if base["clarify"] or not correct(base, g):                 # the rules could not read it, or read it wrongly: unknown phrasing
            stats["unknown_rows"] += 1
            stats["unknown_read_by_assist"] += correct(after, g)
        if changed and after["total"] != g["expected_total"] and g["price_basis"] != "unknown" and not after["asked"]:
            wrong_rows.append(row["id"])
    return {"rules": score(a), "assist": score(b), "stats": stats, "latencies": latencies, "wrong_after_yes": wrong_rows,
            "rows": len(rows)}


def render(result: Dict[str, Any], counts: Dict[str, int], confirm: str, model: str, out=print) -> None:
    ra, rb, st = result["rules"], result["assist"], result["stats"]
    files = ", ".join(f"{n.replace('.jsonl', '')} {c}" for n, c in counts.items()) or "no rows"
    out(f"A/B evaluation: rules only vs rules + assist   rows: {result['rows']} ({files})")
    out(f"model: {model}   confirmation: {'every shown suggestion is confirmed (worst case)' if confirm == 'all' else 'only a right suggestion is confirmed (upper bound)'}\n")
    out(f"{'':26}{'rules only':>16}{'rules + assist':>18}")
    for label, key in (("wrong_total", "wrong_total"), ("silent_guess", "silent"), ("over_ask", "over_ask")):
        rate = {"wrong_total": "wrong_total_rate", "silent": "silent_guess_rate", "over_ask": "over_ask_rate"}[key]
        out(f"{label:26}{ra[rate]:>9.4f} ({ra[key]:>3}){rb[rate]:>11.4f} ({rb[key]:>3})")
    out(f"\nrows the rules could not read or misread ('previously unknown phrasing'): {st['unknown_rows']}")
    cov = (f"{st['unknown_read_by_assist']}/{st['unknown_rows']} = {100 * st['unknown_read_by_assist'] / st['unknown_rows']:.1f}%"
           if st["unknown_rows"] else "n/a (no such rows: add some with scripts/review_queue.py accept, or use the held-out set)")
    out(f"  coverage (read correctly after a yes): {cov}")
    out(f"  the model was asked {st['asked']} times; shown {st['shown']} suggestion(s): {st['shown_right']} right, {st['shown_wrong']} wrong "
        f"(passed the checks but the reading is wrong); refused by the checks {st['refused']}; model failed {st['failed']}; agreed with the rules {st['agrees']}")
    if st["calls_skipped_cap"]:
        out(f"  {st['calls_skipped_cap']} rows were not asked because of the --max-calls cap")
    lat = result["latencies"]
    out(f"latency of the model's answers: p50 {percentile(lat, 50):.0f} ms, p95 {percentile(lat, 95):.0f} ms over {len(lat)} calls" if lat
        else "latency: no model call was made")
    if result["wrong_after_yes"]:
        out(f"rows whose confirmed reading gave a wrong total: {', '.join(result['wrong_after_yes'][:10])}")


def main(argv: Optional[List[str]] = None, client: Any = None, out=print, dataset_dir: Optional[Path] = None) -> int:
    ap = argparse.ArgumentParser(description="A/B: rules only vs rules + LLM assist.")
    ap.add_argument("--split", default="all", help="gold split: all | train | dev | test")
    ap.add_argument("--limit", type=int, default=0, help="at most N rows of the gold file (0 = all)")
    ap.add_argument("--confirm", choices=["all", "correct"], default="all", help="all = the worst case (default); correct = a careful artisan")
    ap.add_argument("--max-calls", type=int, default=200, help="cap on model calls (default 200)")
    ap.add_argument("--dataset-dir", help="a folder with the three files (tests)")
    args = ap.parse_args(argv)

    if client is None and not llm_config.llm_configured():
        out("SKIPPED: no LLM configured (set LLM_API_KEY, LLM_BASE_URL, LLM_MODEL). Nothing was measured, nothing is claimed.")
        return 0
    folder = Path(args.dataset_dir) if args.dataset_dir else (dataset_dir or ROOT / "dataset")
    rows, counts, problems = load_rows(folder, args.split, args.limit)
    if llm_config.examples_enabled():                          # the assist is shown these rows as examples: it must not be marked on them
        shown_as_examples = assist_context.example_ids()
        left_out = [r for r in rows if r.get("id") in shown_as_examples]
        if left_out:
            rows = [r for r in rows if r.get("id") not in shown_as_examples]
            for r in left_out:
                counts[r["_file"]] = counts.get(r["_file"], 1) - 1
            out(f"left out of the scoring: {len(left_out)} rows the assist is shown as in-context examples (LLM_ASSIST_EXAMPLES=0 keeps them in)")
    if problems:
        out(f"HELD-OUT SET: {len(problems)} problem(s), nothing was scored:")
        for p in problems[:20]:
            out(f"  {p}")
        return 2
    if not rows:
        out("no rows to evaluate")
        return 0

    async def go() -> Dict[str, Any]:
        owned = client is None
        http = client
        if owned:
            import httpx

            http = httpx.AsyncClient(timeout=30.0)
        try:
            return await evaluate(rows, client=http, confirm=args.confirm, max_calls=args.max_calls)
        finally:
            if owned:
                await http.aclose()

    result = asyncio.run(go())
    render(result, counts, args.confirm, llm_config.llm_model(), out=lambda t: out(llm_config.redact(t)))
    ra, rb = result["rules"], result["assist"]
    if rb["wrong_total"] > ra["wrong_total"]:
        out(f"GATE FAILED: the assist raised wrong_total from {ra['wrong_total']} to {rb['wrong_total']} (rate {ra['wrong_total_rate']:.4f} -> {rb['wrong_total_rate']:.4f})")
        return 1
    if rb["silent"] > ra["silent"]:
        out(f"warning: silent_guess went up from {ra['silent']} to {rb['silent']} (not a gate, but look at it)")
    out("GATE PASSED: the assist did not increase wrong_total")
    return 0


if __name__ == "__main__":
    sys.exit(main())
