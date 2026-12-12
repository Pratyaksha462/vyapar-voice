#!/usr/bin/env python3
"""Dev-time expansion of the test data and the vocabulary with a language model. NO RUNTIME CODE: the app never imports this
script and never reads what it writes.

  python3 scripts/llm_expand.py glossary   --langs hi mr gu hr --per-lang 20     # craft / unit / number-word candidates
  python3 scripts/llm_expand.py paraphrase --limit 20 --variants 3               # variants of seed utterances, with their gold labels
  python3 scripts/llm_expand.py disagree   --count 20                            # rules vs the model on generated utterances

Output goes ONLY to dataset/review_queue/*.jsonl, every row `status: pending`, `source: llm_synthetic`,
`review: needs_native_review`. Nothing is merged into the product, the gold set or the held-out set: a person reviews each row
with scripts/review_queue.py, and only an accepted row is written (to dataset/glossary_additions.jsonl or dataset/failures.jsonl),
still marked as needing a native speaker. It needs the same model settings as the app (LLM_API_KEY ...); without one it prints
why and exits 2, writing nothing. It never sends anything but the seed utterances or the vocabulary requests it builds itself.

  --dry-run   show what would be asked, call nothing, write nothing
"""
import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parent.parent
for entry in (str(ROOT), str(ROOT / "scripts")):
    if entry not in sys.path:
        sys.path.insert(0, entry)

from app import llm_assist, llm_config  # noqa: E402
import _review_common as rc  # noqa: E402

LANG_FOR_SCRIPT = {"hi-deva": "hi", "hi-latn": "hi", "en": "hi", "mr-deva": "mr", "gu-gujr": "gu"}
LANG_NAMES = {"hi": "Hindi (Devanagari)", "mr": "Marathi (Devanagari)", "gu": "Gujarati (Gujarati script)",
              "hr": "Haryanvi-aware Hindi (Devanagari)"}
CATEGORIES = {
    "craft": "names of crafts, products and materials that artisans sell (for example a type of saree, painting, basket, fabric or thread)",
    "unit": "units and counting words for goods (piece, set, dozen, pair, metre, bundle and the local words for them)",
    "number_word": "spoken number words, including compound and colloquial forms (for example 'dedh hazaar', 'saade teen sau', 'pachas')",
}
MAX_CALLS = 60


def _default_client():
    import httpx

    return httpx.AsyncClient(timeout=30.0)


async def chat_json(client: Any, system: str, user: str, *, max_tokens: int = 1200, timeout: float = 30.0) -> Optional[Dict[str, Any]]:
    """One JSON-mode request to the configured model. Returns the parsed object or None; never raises."""
    payload = {
        "model": llm_config.llm_model(), "temperature": 0.7, "max_tokens": max_tokens, "response_format": {"type": "json_object"},
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
    }
    try:
        resp = await asyncio.wait_for(
            client.post(f"{llm_config.llm_base_url()}/chat/completions", headers={"Authorization": f"Bearer {llm_config.llm_api_key()}"}, json=payload),
            timeout=timeout,
        )
        resp.raise_for_status()
        content = resp.json()["choices"][0]["message"]["content"]
        data = json.loads(llm_assist._strip_fences(content))
        return data if isinstance(data, dict) else None
    except Exception:  # noqa: BLE001
        return None


# ---------------------------------------------------------------------------
# glossary
# ---------------------------------------------------------------------------
def known_term(term_type: str, lang: str, term: str, meaning: str) -> bool:
    """True when the product already understands this term (best effort: a false 'unknown' costs one review, nothing more)."""
    try:
        if term_type == "number_word":
            wanted = llm_assist.numbers_in(meaning) if meaning else set()
            return bool(wanted) and wanted <= llm_assist.numbers_in(term) and bool(llm_assist.numbers_in(term))
        from app import engine
        from app.languages import LANG_PACKS

        low = term.strip().lower()
        pool = {str(k).lower() for k in getattr(engine, "_CANONICAL_QTY_UNITS", {})}
        pool |= {str(k).lower() for k in getattr(engine, "PRODUCT_KEYWORDS", [])}
        for pack in LANG_PACKS.values():
            pool |= {str(k).lower() for k in (pack.get("products") or {})}
            pool |= {str(k).lower() for k in (pack.get("units") or {})}
        crafts = json.loads((ROOT / "data" / "crafts.json").read_text(encoding="utf-8"))
        for entry in list(crafts.get("crafts", {}).values()) + list(crafts.get("styles", {}).values()) + list(crafts.get("sizes", {}).values()):
            for words in (entry.get("keywords") or {}).values():
                pool |= {str(w).lower() for w in words}
        return low in pool
    except Exception:  # noqa: BLE001
        return False


async def run_glossary(client: Any, args: argparse.Namespace, paths: "rc.Paths", log) -> int:
    langs = [lang for lang in args.langs if lang in LANG_NAMES]
    rows: List[Dict[str, Any]] = []
    asked = skipped = 0
    for lang in langs:
        for category, description in CATEGORIES.items():
            if asked >= args.max_calls:
                break
            system = (
                "You help build the vocabulary list of a voice assistant for Indian artisans who negotiate quotes by voice. "
                f"List up to {args.per_lang} candidate terms in {LANG_NAMES[lang]}: {description}. Use the spelling people normally write, "
                "in the native script. Only list words you are sure exist and are really used; do not invent words. "
                "Return ONLY JSON: {\"candidates\": [{\"term\": \"...\", \"meaning_en\": \"...\"}]}. For number words, meaning_en is the "
                "number in digits (for example \"350\"). For the others it is a short English gloss."
            )
            asked += 1
            data = await chat_json(client, system, f"Language: {LANG_NAMES[lang]}. Category: {category}.")
            for item in (data or {}).get("candidates") or []:
                if not isinstance(item, dict) or not isinstance(item.get("term"), str) or not item["term"].strip():
                    continue
                term, meaning = item["term"].strip(), str(item.get("meaning_en") or "").strip()
                if known_term(category, lang, term, meaning):
                    skipped += 1
                    continue
                reads = sorted(llm_assist.numbers_in(term)) if category == "number_word" else None
                rows.append(rc.queue_row("glossary_candidate", rc.row_id("glos", lang, category, term.lower()), llm_config.llm_model(),
                                         mode="glossary", term_type=category, lang=lang, term=term, meaning_en=meaning,
                                         engine_reads_as=reads, already_known=False))
    added = rc.append_rows(paths.queue_file("glossary_candidate"), rows)
    log(f"glossary: asked {asked} times, {len(rows)} new candidates, {skipped} already understood (skipped), {added} written")
    return added


# ---------------------------------------------------------------------------
# paraphrase
# ---------------------------------------------------------------------------
def _seeds(path: Path, limit: int, script: Optional[str]) -> List[Dict[str, Any]]:
    rows = [r for r in rc.read_rows(path) if r.get("utterance") and isinstance(r.get("gold"), dict)]
    if script:
        rows = [r for r in rows if r.get("script") == script]
    rows.sort(key=lambda r: str(r.get("id")))
    step = max(1, len(rows) // max(1, limit))                      # spread over the file instead of taking the first few
    return rows[::step][:limit]


def _rules_agree(slots: Dict[str, Any], utterance: str) -> bool:
    rules = llm_assist.rules_slots(utterance)
    return all((slots.get(k) is None and rules.get(k) is None) or (slots.get(k) is not None and rules.get(k) is not None
               and abs(float(slots[k]) - float(rules[k])) < 1e-9) for k in ("quantity", "price", "lead_days"))


async def run_paraphrase(client: Any, args: argparse.Namespace, paths: "rc.Paths", log) -> int:
    rows: List[Dict[str, Any]] = []
    asked = dropped = same = 0
    for seed in _seeds(Path(args.seeds or paths.seeds), args.limit, args.script):
        if asked >= args.max_calls:
            break
        script = seed.get("script", "hi-deva")
        system = (
            "You rewrite one utterance of an Indian artisan or buyer quoting a price, in other natural ways a real person would say it. "
            f"Give {args.variants} different versions in the SAME language and script. Keep every number and the meaning exactly the same "
            "(quantity, price, currency, per-piece or total, delivery time); change the wording, the word order, the filler words, and "
            "whether numbers are said as digits or as words. Return ONLY JSON: {\"variants\": [\"...\"]}."
        )
        asked += 1
        data = await chat_json(client, system, json.dumps({"script": script, "utterance": seed["utterance"]}, ensure_ascii=False))
        slots = rc.gold_to_slots(seed["gold"])
        for variant in (data or {}).get("variants") or []:
            if not isinstance(variant, str) or not variant.strip():
                continue
            variant = variant.strip()
            if variant == seed["utterance"].strip():
                same += 1
                continue
            ok, _why, _clean = llm_assist.validate_slots(slots if any(slots.get(k) is not None for k in ("quantity", "price", "lead_days")) else {**slots, "product": "x"}, variant)
            if not ok:
                dropped += 1                      # the variant lost or changed a number or a cue: a label would be wrong
                continue
            rows.append(rc.queue_row("paraphrase", rc.row_id("para", seed["id"], variant), llm_config.llm_model(), mode="paraphrase",
                                     seed_id=seed["id"], script=script, utterance=variant, gold=seed["gold"],
                                     rules_agree=_rules_agree(slots, variant)))
    added = rc.append_rows(paths.queue_file("paraphrase"), rows)
    log(f"paraphrase: {asked} seeds asked, {len(rows)} variants kept, {dropped} dropped (the numbers or the cue did not survive), "
        f"{same} identical to the seed, {added} written; {sum(1 for r in rows if not r['rules_agree'])} of the kept ones the rules misread")
    return added


# ---------------------------------------------------------------------------
# disagree
# ---------------------------------------------------------------------------
async def _generate_utterances(client: Any, scripts: List[str], count: int, max_calls: int, log) -> List[Dict[str, str]]:
    out: List[Dict[str, str]] = []
    names = {"hi-deva": "Hindi in Devanagari", "hi-latn": "Hindi written in Roman letters (Hinglish)", "mr-deva": "Marathi in Devanagari",
             "gu-gujr": "Gujarati in Gujarati script", "en": "English"}
    for script in scripts[:max_calls]:
        system = (
            "You write realistic test utterances for a voice assistant used by Indian artisans quoting prices to buyers. "
            f"Write {count} different short utterances in {names.get(script, script)}: each states a quantity, a price and often a delivery "
            "time, in varied, natural, sometimes unusual phrasing (colloquial number words, fillers, odd word order, per-piece or total "
            "said in different ways). Use only fictional situations and no names. Return ONLY JSON: {\"utterances\": [\"...\"]}."
        )
        data = await chat_json(client, system, f"Script: {script}")
        for u in (data or {}).get("utterances") or []:
            if isinstance(u, str) and u.strip():
                out.append({"script": script, "utterance": u.strip()})
    log(f"disagree: generated {len(out)} utterances")
    return out


async def run_disagree(client: Any, args: argparse.Namespace, paths: "rc.Paths", log) -> int:
    if args.utterances:
        items = [{"script": r.get("script", "hi-deva"), "utterance": r["utterance"]} for r in rc.read_rows(Path(args.utterances)) if r.get("utterance")]
    else:
        items = await _generate_utterances(client, args.scripts, args.count, args.max_calls, log)
    rows: List[Dict[str, Any]] = []
    agree = unbacked = failed = 0
    for item in items[: args.max_calls * 10]:
        lang = LANG_FOR_SCRIPT.get(item["script"], "hi")
        rules = llm_assist.rules_slots(item["utterance"])
        out = await llm_assist.extract_slots_detailed(item["utterance"], lang, client=client, force=True)
        if out.status not in ("ok", "rejected"):
            failed += 1
            continue
        seen = out.slots if out.slots is not None else None
        compare = seen if seen is not None else None
        differs = [k for k in ("quantity", "price", "lead_days", "currency")
                   if compare is not None and compare.get(k) is not None and compare.get(k) != rules.get(k)]
        if seen is None:
            unbacked += 1
            outcome = "llm_unbacked"
        elif differs:
            outcome = "llm_differs_validated"
        else:
            agree += 1
            continue
        rows.append(rc.queue_row("disagreement", rc.row_id("disa", item["script"], item["utterance"]), llm_config.llm_model(), mode="disagree",
                                 script=item["script"], utterance=item["utterance"], lang=lang, outcome=outcome, rules=rules, llm=seen,
                                 llm_raw=out.raw, llm_status=out.status, reasons=out.reasons, differs=differs, gold=None))
    added = rc.append_rows(paths.queue_file("disagreement"), rows)
    log(f"disagree: {len(items)} utterances, {agree} agree, {sum(1 for r in rows if r['outcome'] == 'llm_differs_validated')} differ (the model's "
        f"reading passed the checks), {unbacked} unbacked (the model's reading failed the checks), {failed} model calls failed, {added} written")
    return added


# ---------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="Dev-time LLM expansion. Writes only to dataset/review_queue/*.jsonl, as pending rows.")
    ap.add_argument("--queue-dir", help="where the pending rows go (default dataset/review_queue)")
    ap.add_argument("--max-calls", type=int, default=MAX_CALLS, help="safety cap on model calls per run (default 60)")
    ap.add_argument("--dry-run", action="store_true", help="show what would be asked; call nothing, write nothing")
    sub = ap.add_subparsers(dest="mode", required=True)
    g = sub.add_parser("glossary", help="craft / unit / number-word candidates per language")
    g.add_argument("--langs", nargs="+", default=["hi", "mr", "gu", "hr"])
    g.add_argument("--per-lang", type=int, default=20)
    p = sub.add_parser("paraphrase", help="variants of seed utterances, labelled with the seed's gold")
    p.add_argument("--seeds", help="a gold-format jsonl (default dataset/negotiation_gold.jsonl)")
    p.add_argument("--script", help="only seeds of this script, e.g. hi-deva")
    p.add_argument("--limit", type=int, default=20, help="number of seed utterances")
    p.add_argument("--variants", type=int, default=3, help="variants asked per seed")
    d = sub.add_parser("disagree", help="rules vs the model on generated (or supplied) utterances")
    d.add_argument("--utterances", help="a jsonl with an `utterance` (and `script`) per row instead of generating them")
    d.add_argument("--scripts", nargs="+", default=["hi-deva", "hi-latn", "mr-deva", "gu-gujr", "en"])
    d.add_argument("--count", type=int, default=15, help="utterances generated per script")
    return ap


def main(argv: Optional[List[str]] = None, client: Any = None, out=print) -> int:
    args = build_parser().parse_args(argv)
    paths = rc.Paths()
    if args.queue_dir:
        paths.queue_dir = Path(args.queue_dir)
    log = lambda text: out(llm_config.redact(text))  # noqa: E731
    if args.dry_run:
        log(f"dry run: mode {args.mode}, would write only under {paths.queue_dir}, at most {args.max_calls} model calls; nothing was called or written")
        return 0
    if client is None and not llm_config.llm_configured():
        log("No LLM configured: set LLM_API_KEY (and LLM_BASE_URL, LLM_MODEL). Nothing was written.")
        return 2

    async def go() -> int:
        owned = client is None
        http = client if client is not None else _default_client()
        try:
            llm_assist.reset()
            if args.mode == "glossary":
                return await run_glossary(http, args, paths, log)
            if args.mode == "paraphrase":
                return await run_paraphrase(http, args, paths, log)
            return await run_disagree(http, args, paths, log)
        finally:
            if owned:
                await http.aclose()

    asyncio.run(go())
    log(f"review the new rows with:  python3 scripts/review_queue.py list --status pending   (queue: {paths.queue_dir})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
