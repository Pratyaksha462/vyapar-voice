"""Sourcing briefs (K2): read a buyer's brief and rank the SAMPLE artisans against it.

`parse_brief` turns free text (Hindi, English, Hinglish, Marathi, Gujarati; typed, browser voice or Flow-app
dictation) into: craft, style, quantity, size, budget {value, currency, basis}, deadline and use-case words.
It reuses the engine's number normalisation, the delivery-deadline finder and the price-basis logic
(a budget for several pieces with no "each" / "total" is a forced-choice QUESTION, never a guess).

`match_artisans` is deterministic and explains itself: every score is a list of human-readable reasons.
It only uses what is in the brief and in data/sample_artisans.json: nothing is invented, and a missing
fact is reported as missing rather than assumed. The artisans are fictional sample data, always labelled.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Any, Dict, List, Optional, Tuple

from app.basis import price_basis_cue
from app.confusables import apply_chosen_term
from app.deadlines import buyer_need_from_entities, find_deadline, today_ist
from app.matchwhy import excluded_line_texts, why_first_texts
from app.engine import (
    _NATIVE_DIGITS,
    _apply_scale_words,
    _extract_entities,
    _preprocess_transcript,
    build_price_basis_choice,
)
from app.refdata import load_crafts, load_sample_artisans

SAMPLE_LABEL = "SAMPLE DATA"
ID_LABELS = {
    "artisan_card": "DC Handicrafts Artisan Card",
    "pm_vishwakarma": "PM Vishwakarma",
    "gi_craft": "GI-tagged craft",
    "udyam": "Udyam registration",
}

# Points per criterion. A criterion the brief does not mention is simply not scored (and says so).
WEIGHTS = {"craft": 40, "style": 10, "capacity": 20, "lead": 15, "budget": 15}

_CURRENCY_SYMBOL = {"INR": "₹", "USD": "$"}


# ---------------------------------------------------------------------------------------------
# Reading the brief
# ---------------------------------------------------------------------------------------------
def _keyword_regex(keyword: str) -> str:
    kw = keyword.lower().strip()
    esc = re.escape(kw).replace(r"\ ", r"\s+")
    if re.fullmatch(r"[a-z0-9 *\-]+", kw):
        return rf"(?<![a-z0-9]){esc}(?![a-z0-9])"
    return esc


def _first_hit(
    lower: str, entries: Dict[str, Dict[str, Any]], only: Optional[List[str]] = None
) -> Optional[Tuple[str, str, int]]:
    """(key, matched keyword, position) of the entry whose keyword appears EARLIEST in the text."""
    best: Optional[Tuple[str, str, int]] = None
    for key, entry in entries.items():
        if only is not None and "crafts" in entry and not set(entry["crafts"]) & set(only):
            continue
        for words in entry["keywords"].values():
            for kw in words:
                m = re.search(_keyword_regex(kw), lower)
                if m and (best is None or m.start() < best[2] or (m.start() == best[2] and len(kw) > len(best[1]))):
                    best = (key, kw, m.start())
    return best


def _normalise(text: str) -> Tuple[str, str]:
    """(engine-processed text, lower-cased text with native digits, scale words and commas resolved)."""
    processed, _ = _preprocess_transcript(text)
    lower = _apply_scale_words(re.sub(r"(?<=\d),(?=\d)", "", processed.lower().translate(_NATIVE_DIGITS)))
    return processed, lower.replace("×", "x")


_QTY_UNITS = (
    r"pieces?|pcs?|pc|units?|nos?\.?|items?|prints?|paintings?|pictures?|canvas(?:es)?|artworks?|baskets?|boxes|"
    r"mats?|coasters?|sets?|sarees?|saris?|sarris?|नग|पीस|साड़ी\w*|साडी\w*|साड्या\w*|पेंटिंग\w*|पेन्टिंग\w*|चित्र\w*|टोकर\w*|टोकऱ्या|सेट|બાસ્કેટ\w*|ટોકરી\w*|નંગ|પીસ|"
    r"પેઇન્ટિંગ\w*|પેઈન્ટિંગ\w*|ચિત્ર\w*|સેટ|સાડી\w*"
)
_QTY_UNIT_RE = re.compile(rf"(?<![\w.])(\d+)\s*(?:{_QTY_UNITS})(?![a-z])", re.I)
_QTY_AFTER_VERB_RE = re.compile(
    r"(?:need|want|require|order|looking\s+for|chahiye|chahie|चाहिए|चाहिये|हवे\w*|हवी\w*|हवा|જોઈએ|जरूरत)\s*(?:of\s*)?(\d+)(?![\d\w])",
    re.I,
)
_TIME_UNIT_AFTER = (
    r"(?!\s*(?:weeks?|days?|months?|hafte|hafta|din|mahine|हफ्ते|हफ़्ते|दिन|महीने|आठवडे|दिवस|महिने|"
    r"અઠવાડિયા|દિવસ|મહિના))"
)
_BUDGET_LABEL_RE = re.compile(
    r"(?:budget|बजट|बजेट|બજેટ|bajat|bajet)\s*(?:is|of|hai|है|आहे|છે|around|about|approx\.?|लगभग|सुमारे|:|=|-)?\s*"
    rf"(?:₹|rs\.?|inr|\$|usd)?\s*(\d+(?:\.\d+)?){_TIME_UNIT_AFTER}",
    re.I,
)
_BUDGET_UPTO_RE = re.compile(
    r"(?:under|up\s*to|upto|max(?:imum)?|not\s+more\s+than|at\s+most)\s*(?:₹|rs\.?|inr|\$|usd)?\s*(\d+(?:\.\d+)?)"
    rf"{_TIME_UNIT_AFTER}(?!\s*(?:pieces?|pcs?))",
    re.I,
)
_MONEY_BEFORE_RE = re.compile(r"(?<![a-z])(₹|rs\.?|inr|\$|usd)\s*(\d+(?:\.\d+)?)", re.I)
_MONEY_AFTER_RE = re.compile(r"(?<![\w.])(\d+(?:\.\d+)?)\s*(rupees?|rupaye|rs\.?|inr|dollars?|usd)(?![a-z])", re.I)
_DIMENSION_RE = re.compile(
    r"(?<![\w.])(\d{1,2})\s*(?:x|\*|by|बाई|बाय|બાય)\s*(\d{1,2})\s*(?:feet|foot|ft|फीट|फुट|फूट|ફૂટ|')?(?![\w])", re.I
)


def _mask(text: str, spans: List[Tuple[int, int]]) -> str:
    chars = list(text)
    for start, end in spans:
        for i in range(max(0, start), min(len(chars), end)):
            chars[i] = " "
    return "".join(chars)


def _find_size(
    lower: str, craft_key: Optional[str], crafts: Dict[str, Any]
) -> Tuple[Optional[Dict[str, Any]], Optional[Tuple[int, int]]]:
    """Size words are only read for the craft that uses them; with no craft named only A-sizes and
    dimensions ("2 x 3 feet") are read, so a stray "large order" is never taken as a size."""
    sizes = crafts["sizes"]
    allowed = [craft_key] if craft_key else ["madhubani"]
    m = _DIMENSION_RE.search(lower)
    if m:
        key = f"{m.group(1)}x{m.group(2)}ft"
        if key in sizes:
            return {"key": key, "label": sizes[key]["label"], "matched": m.group(0).strip()}, m.span()
        return {"key": None, "label": f"{m.group(1)} x {m.group(2)} feet", "matched": m.group(0).strip()}, m.span()
    best: Optional[Tuple[str, str, int, Tuple[int, int]]] = None
    for key, entry in sizes.items():
        if not set(entry.get("crafts") or []) & set(allowed):
            continue
        for words in entry["keywords"].values():
            for kw in words:
                m2 = re.search(_keyword_regex(kw), lower)
                if m2 and (best is None or m2.start() < best[2] or (m2.start() == best[2] and len(kw) > len(best[1]))):
                    best = (key, kw, m2.start(), m2.span())
    if best:
        return {"key": best[0], "label": sizes[best[0]]["label"], "matched": best[1]}, best[3]
    return None, None


def _currency_of(token: str) -> str:
    t = (token or "").lower()
    return "USD" if ("$" in t or "usd" in t or "dollar" in t) else "INR"


def _find_budget(lower: str, engine_entities: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Optional[Tuple[int, int]]]:
    """(budget {value, currency}, span of the money words). Currency is only INR or USD; nothing is converted."""
    m = _BUDGET_LABEL_RE.search(lower)
    if m:
        tail = lower[m.end(): m.end() + 10]
        return {"value": float(m.group(1)), "currency": _currency_of(m.group(0) + " " + tail)}, m.span()
    m = _MONEY_BEFORE_RE.search(lower)
    if m:
        return {"value": float(m.group(2)), "currency": _currency_of(m.group(1))}, m.span()
    m = _MONEY_AFTER_RE.search(lower)
    if m:
        return {"value": float(m.group(1)), "currency": _currency_of(m.group(2))}, m.span()
    m = _BUDGET_UPTO_RE.search(lower)
    if m:
        return {"value": float(m.group(1)), "currency": _currency_of(m.group(0))}, m.span()
    price = engine_entities.get("price")
    if price:
        pm = re.match(r"([₹$])\s*(\d+(?:\.\d+)?)", str(price))
        if pm:
            return {"value": float(pm.group(2)), "currency": "USD" if pm.group(1) == "$" else "INR"}, None
    return None, None


def _find_quantity(masked: str, craft_hit: Optional[Tuple[str, str, int]]) -> Optional[Dict[str, Any]]:
    m = _QTY_UNIT_RE.search(masked)
    if m:
        return {"value": int(m.group(1)), "unit": "pieces", "matched": m.group(0).strip()}
    m = _QTY_AFTER_VERB_RE.search(masked)
    if m:
        return {"value": int(m.group(1)), "unit": "pieces", "matched": m.group(0).strip()}
    if craft_hit:  # "50 madhubani ...": a number straight before the craft word
        m = re.search(rf"(?<![\w.])(\d+)\s*(?:{_keyword_regex(craft_hit[1])})", masked)
        if m:
            return {"value": int(m.group(1)), "unit": "pieces", "matched": m.group(0).strip()}
    return None


def _budget_basis(cue: Optional[str], quantity: Optional[Dict[str, Any]]) -> str:
    """'per_unit' | 'total' | 'unknown'. One piece, or a stated cue, is unambiguous; several pieces with no cue are not."""
    if cue == "total":
        return "total"
    if cue == "unit":
        return "per_unit"
    if quantity and quantity["value"] <= 1:
        return "per_unit"
    return "unknown"


def parse_brief(
    text: str,
    lang: str = "hi",
    today: Optional[date] = None,
    price_basis: Optional[str] = None,
) -> Dict[str, Any]:
    """Read a buyer brief. `price_basis` ('unit' | 'total') is the answer to the forced-choice question."""
    crafts = load_crafts()
    today = today or today_ist()
    processed, lower = _normalise(text or "")
    engine = _extract_entities(processed)

    craft_hit = _first_hit(lower, crafts["crafts"])
    craft_key = craft_hit[0] if craft_hit else None
    craft = (
        {"key": craft_key, "label": crafts["crafts"][craft_key]["label"], "matched": craft_hit[1]} if craft_hit else None
    )
    style_hit = _first_hit(lower, crafts["styles"], only=[craft_key] if craft_key else None)
    style = (
        {"key": style_hit[0], "label": crafts["styles"][style_hit[0]]["label"], "matched": style_hit[1]} if style_hit else None
    )
    use_cases: List[Dict[str, str]] = []
    for key, entry in crafts["use_cases"].items():
        if any(re.search(_keyword_regex(kw), lower) for words in entry["keywords"].values() for kw in words):
            use_cases.append({"key": key, "label": entry["label"]})

    dl_spans = [tuple(s) for s in find_deadline(lower, today).get("spans", [])]
    size, size_span = _find_size(_mask(lower, dl_spans), craft_key, crafts)
    if size is None and craft_key:
        # A craft with one standard size (a saree is about 6 m) needs no size from the buyer: that size is the craft's own,
        # not a guess about the buyer. It is marked `assumed` so it is never shown as something the buyer said.
        default_key = crafts["crafts"][craft_key].get("default_size")
        if default_key and default_key in crafts["sizes"]:
            size = {"key": default_key, "label": crafts["sizes"][default_key]["label"], "matched": None, "assumed": True}
    spans = list(dl_spans) + ([size_span] if size_span else [])
    budget_core, budget_span = _find_budget(_mask(lower, spans), engine)
    if budget_span:
        spans.append(budget_span)
    quantity = _find_quantity(_mask(lower, spans), craft_hit)

    need = buyer_need_from_entities(engine, today)

    cue = price_basis_cue(lower)
    if price_basis in ("unit", "total"):
        cue = price_basis
    confirmed = price_basis in ("unit", "total")
    basis = _budget_basis(cue, quantity)
    budget = None
    if budget_core:
        budget = {"value": budget_core["value"], "currency": budget_core["currency"], "basis": basis}
    needs_basis = bool(budget and quantity and quantity["value"] > 1 and basis == "unknown")

    sym = _CURRENCY_SYMBOL.get(budget["currency"], "₹") if budget else "₹"
    amount = budget["value"] if budget else None
    amount_text = None if amount is None else (str(int(amount)) if float(amount).is_integer() else str(amount))
    entities: Dict[str, Any] = {
        "price": f"{sym}{amount_text}" if budget else None,
        "currency_symbol": sym,
        "quantity": f"{quantity['value']} pieces" if quantity else None,
        "price_scope": "total" if basis == "total" else "unit",
        "price_basis_cue": cue if cue in ("unit", "total") else None,
        "price_basis_confirmed": confirmed,
        "needs_price_basis": needs_basis,
        "timeline": engine.get("timeline"),
        "urgent": bool(engine.get("urgent")),
        "buyer_need": need,
        **{k: engine.get(k) for k in (
            "deadline_iso", "deadline_label", "deadline_kind", "deadline_key",
            "deadline_confirm", "deadline_note", "deadline_source",
        )},
    }

    deadline = None
    if need:
        deadline = {
            "kind": need.get("kind"), "iso": need.get("iso"), "label": need.get("label"),
            "within_days": need.get("within_days"), "urgent": bool(need.get("urgent")),
            "confirm": bool(need.get("confirm")), "note": need.get("note"),
        }

    missing = [name for name, val in (
        ("craft", craft), ("quantity", quantity), ("size", size), ("budget", budget), ("deadline", deadline),
    ) if not val]

    brief = {
        "craft": craft,
        "style": style,
        "quantity": quantity,
        "size": size,
        "budget": budget,
        "deadline": deadline,
        "use_cases": use_cases,
        "needs_price_basis": needs_basis,
        "missing": missing,
    }
    return {"brief": brief, "entities": entities, "confirm_choices": brief_choices(entities, lang)}


def brief_choices(entities: Dict[str, Any], lang: str = "hi") -> List[Dict[str, Any]]:
    """The forced-choice question, built by the engine ("₹40,000 per piece, or total for 50 pieces?")."""
    if not entities.get("needs_price_basis"):
        return []
    choice = build_price_basis_choice(entities, lang)
    return [choice] if choice else []


def apply_basis_answer(entities: Dict[str, Any], option: str) -> Dict[str, Any]:
    """Resolve the price-basis question with the engine's own logic."""
    updated = apply_chosen_term(entities, "price_basis", 0, "total" if str(option).lower() == "total" else "unit")
    updated["needs_price_basis"] = False
    return updated


def budget_with_basis(brief: Dict[str, Any], entities: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    b = brief.get("budget")
    if not b:
        return None
    if entities.get("price_basis_confirmed") or entities.get("price_basis_cue"):
        basis = "total" if entities.get("price_scope") == "total" else "per_unit"
    else:
        basis = b.get("basis", "unknown")
    return {**b, "basis": basis}


def buyer_message_en(brief: Dict[str, Any]) -> str:
    """The brief re-stated in plain English from the fields that were READ (nothing added): this is what the
    artisan's reader (/api/translate-buyer) summarises in the artisan's own language."""
    qty, craft, size, style = brief.get("quantity"), brief.get("craft"), brief.get("size"), brief.get("style")
    what = craft["label"] if craft else "handcrafted pieces"
    head = f"Hello, we would like {qty['value']} pieces of {what}" if qty else f"Hello, we are looking for {what}"
    if style:
        head += f" in {style['label']} style"
    if size and not size.get("assumed"):
        head += f", size {size['label']}"
    parts: List[str] = [head + "."]
    budget = brief.get("budget")
    if budget:
        sym = _CURRENCY_SYMBOL.get(budget["currency"], "₹")
        val = budget["value"]
        amount = f"{sym}{int(val) if float(val).is_integer() else val}"
        if budget["basis"] == "per_unit":
            parts.append(f"Our budget is {amount} per piece.")
        elif budget["basis"] == "total":
            parts.append(f"Our budget is {amount} in total for all {qty['value']} pieces." if qty else f"Our budget is {amount} in total.")
        else:
            parts.append(f"Our budget is {amount}.")
    deadline = brief.get("deadline")
    if deadline:
        if deadline.get("iso"):
            parts.append(f"We need delivery by {deadline['label']}.")
        elif deadline.get("urgent"):
            parts.append("We need it as soon as possible.")
        elif deadline.get("label"):
            parts.append(f"We need delivery {deadline['label']}.")
    uses = [u["label"] for u in brief.get("use_cases") or []]
    if uses:
        parts.append(f"It is for {', '.join(uses)}.")
    parts.append("Please share your price and lead time.")  # no "per piece" here: it would override a total budget
    return " ".join(parts)


def budget_summary(brief: Dict[str, Any], entities: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The buyer's budget stated BOTH ways (per piece and total) when the basis is known; None otherwise.
    This is shown to the artisan as plain facts, so a budget is never misread as per piece or total."""
    b = budget_with_basis(brief, entities)
    qty = (brief.get("quantity") or {}).get("value")
    if not b or b["basis"] == "unknown":
        return None
    value = float(b["value"])
    per_piece = value if b["basis"] == "per_unit" else (value / qty if qty else None)
    total = value if b["basis"] == "total" else (value * qty if qty else None)
    return {
        "currency": b["currency"], "symbol": _CURRENCY_SYMBOL.get(b["currency"], "₹"), "basis": b["basis"],
        "per_piece": None if per_piece is None else round(per_piece, 2),
        "total": None if total is None else round(total, 2), "quantity": qty,
    }


# ---------------------------------------------------------------------------------------------
# Matching
# ---------------------------------------------------------------------------------------------
def _money(value: float) -> str:
    n = int(round(value)) if abs(value - round(value)) < 0.005 else value
    if isinstance(n, int) and n >= 1000:
        head, tail = str(n)[:-3], str(n)[-3:]
        groups: List[str] = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        return "₹" + ",".join(groups + [tail])
    return f"₹{n}"


def _illustration_of(craft_label: str) -> Dict[str, Any]:
    """The picture that goes with a CRAFT (never with a person): an illustration made for this demo, labelled as such."""
    crafts = load_crafts()
    entry = next((c for c in crafts["crafts"].values() if c["label"] == craft_label), None) or {}
    return {
        "illustration": entry.get("illustration"),
        "illustration_alt": entry.get("illustration_alt"),
        "illustration_note": crafts["_meta"].get("illustration_note"),
    }


def _public_artisan(a: Dict[str, Any], size_key: Optional[str]) -> Dict[str, Any]:
    """Only whitelisted, non-personal fields ever leave the server."""
    ranges = a.get("price_ranges_inr") or {}
    declared = [f"{ID_LABELS[k]} (self-declared)" for k, v in (a.get("self_declared_ids") or {}).items() if v and k in ID_LABELS]
    return {
        "id": a["id"],
        "name": a["name"],
        "sample": True,
        "craft": a["craft"],
        "styles": list(a.get("styles") or []),
        "cluster": a.get("cluster"),
        "languages": list(a.get("languages") or []),
        "monthly_capacity": a.get("monthly_capacity"),
        "usual_lead_days": a.get("usual_lead_days"),
        "price_ranges_inr": ranges,
        "price_range_for_size": ranges.get(size_key) if size_key else None,
        "self_declared_ids": dict(a.get("self_declared_ids") or {}),
        "declared_ids": declared,
        "ids_note": "self-declared by the artisan; not verified",
        **_illustration_of(a["craft"]),
    }


def _reason(code: str, ok: Optional[bool], text: str, **params: Any) -> Dict[str, Any]:
    return {"code": code, "ok": ok, "text": text, "params": params}


def _s(n: float) -> str:
    return "" if n == 1 else "s"


def _more_is_better(value: Optional[float]) -> Tuple[int, float]:
    """Sort key part: a bigger margin sorts first; a missing margin sorts after every real one."""
    return (0, -float(value)) if value is not None else (1, 0.0)


def _rank_key(entry: Dict[str, Any]) -> Tuple[Any, ...]:
    """Fit first (exactly the explained score), then the tie-breakers in a fixed order: budget headroom, lead-time
    margin against the deadline, capacity headroom; then the shorter usual lead time; finally the id, so the order is
    always the same for the same brief."""
    tb = entry["tiebreak"]
    return (
        -entry["score_pct"], -entry["score"],
        _more_is_better(tb["budget_headroom"]), _more_is_better(tb["lead_margin_days"]), _more_is_better(tb["capacity_headroom"]),
        entry["artisan"]["usual_lead_days"] or 9999, entry["artisan"]["id"],
    )


def _explain_first(ranked: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """One plain sentence (in every language) for why the first artisan is first, naming the criterion that decided it."""
    if not ranked:
        return None
    first = ranked[0]
    name = first["artisan"]["name"]
    base: Dict[str, Any] = {"name": name}
    code = "only_match"
    if len(ranked) > 1:
        second = ranked[1]
        base.update(next_name=second["artisan"]["name"], pct=first["score_pct"], next_pct=second["score_pct"])
        if (first["score_pct"], first["score"]) != (second["score_pct"], second["score"]):
            code = "score_lead"
        else:
            base["tied"] = [e["artisan"]["name"] for e in ranked[1:]
                            if (e["score_pct"], e["score"]) == (first["score_pct"], first["score"])]
            code = "tie_order"
            for key, why, fmt in (
                ("budget_headroom", "tie_budget", _money),
                ("lead_margin_days", "tie_lead", lambda v: str(int(v))),
                ("capacity_headroom", "tie_capacity", lambda v: str(int(v))),
            ):
                mine, theirs = first["tiebreak"][key], second["tiebreak"][key]
                if mine is not None and theirs is not None and mine != theirs:
                    code, base["margin"], base["other_margin"] = why, fmt(mine), fmt(theirs)
                    break
            else:
                lead, other = first["artisan"]["usual_lead_days"], second["artisan"]["usual_lead_days"]
                if lead is not None and other is not None and lead != other:
                    code, base["lead"], base["other_lead"] = "tie_lead_days", lead, other
    return {"artisan_id": first["artisan"]["id"], "artisan_name": name, "code": code, "params": base,
            "text": why_first_texts(code, base)}


def match_artisans(
    brief: Dict[str, Any],
    entities: Optional[Dict[str, Any]] = None,
    today: Optional[date] = None,
    artisans: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Rank the sample artisans for a brief. Deterministic: same brief, same order, same reasons."""
    data = load_sample_artisans()
    artisans = artisans if artisans is not None else data["artisans"]
    today = today or today_ist()
    entities = entities or {}
    craft, style, size = brief.get("craft"), brief.get("style"), brief.get("size")
    qty = (brief.get("quantity") or {}).get("value")
    budget = budget_with_basis(brief, entities)
    deadline = brief.get("deadline") or {}
    days_available = (date.fromisoformat(deadline["iso"]) - today).days if deadline.get("iso") else None

    budget_per_piece: Optional[float] = None
    budget_note: Optional[str] = None
    if budget:
        if budget["currency"] != "INR":
            budget_note = f"The budget is in {budget['currency']}; the sample price ranges are in INR and nothing is converted."
        elif budget["basis"] == "per_unit":
            budget_per_piece = float(budget["value"])
        elif budget["basis"] == "total" and qty:
            budget_per_piece = float(budget["value"]) / qty
        elif budget["basis"] == "total":
            budget_note = "Total budget but no quantity, so a per-piece budget cannot be worked out."
        else:
            budget_note = "Per piece or total is not answered yet, so the budget is not compared."

    ranked: List[Dict[str, Any]] = []
    excluded: List[Dict[str, Any]] = []
    for a in artisans:
        reasons: List[Dict[str, Any]] = []
        blockers: List[Dict[str, Any]] = []
        score = max_score = 0

        if craft:  # craft ------------------------------------------------------------------
            max_score += WEIGHTS["craft"]
            if a["craft"] == craft["label"]:
                score += WEIGHTS["craft"]
                reasons.append(_reason("craft_match", True, f"Makes {a['craft']}, as asked.", craft=a["craft"]))
            else:
                reasons.append(_reason("craft_mismatch", False, f"Makes {a['craft']}, not {craft['label']}.", craft=a["craft"], wanted=craft["label"]))
                blockers.append(reasons[-1])
        else:
            reasons.append(_reason("craft_unspecified", None, "No craft named in the brief, so craft is not scored."))

        if style:  # style -------------------------------------------------------------------
            max_score += WEIGHTS["style"]
            if style["label"] in (a.get("styles") or []):
                score += WEIGHTS["style"]
                reasons.append(_reason("style_match", True, f"Works in {style['label']} style.", style=style["label"]))
            else:
                listed = ", ".join(a.get("styles") or []) or "none"
                reasons.append(_reason("style_missing", False, f"Does not list {style['label']} style (lists {listed}).", style=style["label"]))

        if qty:  # capacity ----------------------------------------------------------------
            max_score += WEIGHTS["capacity"]
            cap = a.get("monthly_capacity") or 0
            if cap >= qty:
                score += WEIGHTS["capacity"]
                reasons.append(_reason("capacity_ok", True, f"Monthly capacity {cap} covers the {qty} pieces asked.", capacity=cap, quantity=qty))
            else:
                reasons.append(_reason("capacity_short", False, f"Monthly capacity is {cap} pieces, less than the {qty} asked.", capacity=cap, quantity=qty))
                blockers.append(reasons[-1])
        else:
            reasons.append(_reason("capacity_unspecified", None, "No quantity in the brief, so capacity is not checked."))

        lead = a.get("usual_lead_days")  # lead time vs deadline ------------------------------
        if days_available is not None and lead is not None:
            max_score += WEIGHTS["lead"]
            if lead <= days_available:
                score += WEIGHTS["lead"]
                slack = days_available - lead
                reasons.append(_reason("lead_ok", True, f"Usual lead time {lead} days fits the deadline ({deadline.get('label')}), {slack} day{_s(slack)} to spare.", lead=lead, slack=slack))
            else:
                late = lead - days_available
                reasons.append(_reason("lead_late", False, f"Usual lead time {lead} days is {late} day{_s(late)} too long for the deadline ({deadline.get('label')}).", lead=lead, late=late))
                blockers.append(reasons[-1])
        elif deadline:
            reasons.append(_reason("lead_unclear", None, f"The deadline is not a firm date ({deadline.get('label') or 'as soon as possible'}); usual lead time is {lead} days.", lead=lead))
        else:
            reasons.append(_reason("lead_unspecified", None, f"No deadline in the brief; usual lead time is {lead} days.", lead=lead))

        size_key = size["key"] if size else None  # budget vs the size's range ----------------
        rng = (a.get("price_ranges_inr") or {}).get(size_key) if size_key else None
        if not budget:
            reasons.append(_reason("budget_unspecified", None, "No budget in the brief, so price is not scored."))
        elif budget_per_piece is None:
            reasons.append(_reason("budget_unknown", None, budget_note or "The budget cannot be compared."))
        elif not size:
            reasons.append(_reason("budget_no_size", None, "No size in the brief, so the budget cannot be compared with a price range."))
        elif not rng:
            reasons.append(_reason("budget_no_range", None, f"No price range listed for size {size['label']}, so the budget is not compared.", size=size["label"]))
        else:
            max_score += WEIGHTS["budget"]
            lo, hi = rng["min"], rng["max"]
            if budget_per_piece < lo:
                reasons.append(_reason("budget_below_range", False, f"Budget {_money(budget_per_piece)} per piece is below this artisan's usual {_money(lo)}-{_money(hi)} for {size['label']}.", budget=budget_per_piece, low=lo, high=hi))
            else:
                score += WEIGHTS["budget"]
                inside = budget_per_piece <= hi
                reasons.append(_reason(
                    "budget_in_range" if inside else "budget_above_range", True,
                    f"Budget {_money(budget_per_piece)} per piece is {'within' if inside else 'above'} this artisan's usual {_money(lo)}-{_money(hi)} for {size['label']}.",
                    budget=budget_per_piece, low=lo, high=hi,
                ))

        # Tie-breakers (L1): used ONLY between artisans whose score is exactly equal, and always shown.
        #   budget_headroom   = budget per piece minus this artisan's usual lowest price for the size (more room = better)
        #   lead_margin_days  = days to the firm deadline minus the artisan's usual lead time (more slack = better)
        #   capacity_headroom = monthly capacity minus the quantity asked (more spare pieces = better)
        tiebreak = {
            "budget_headroom": round(budget_per_piece - rng["min"], 2) if (budget_per_piece is not None and rng) else None,
            "lead_margin_days": (days_available - lead) if (days_available is not None and lead is not None) else None,
            "capacity_headroom": ((a.get("monthly_capacity") or 0) - qty) if qty else None,
        }
        entry = {
            "artisan": _public_artisan(a, size_key),
            "score": score,
            "max_score": max_score,
            "score_pct": round(100 * score / max_score) if max_score else 0,
            "reasons": reasons,
            "tiebreak": tiebreak,
            "sample": True,
            "excluded": bool(blockers),
        }
        if blockers:
            entry["excluded_because"] = [r["text"] for r in blockers]
            entry["excluded_line"] = excluded_line_texts(blockers)
            excluded.append(entry)
        else:
            ranked.append(entry)

    ranked.sort(key=_rank_key)
    for i, e in enumerate(ranked, start=1):
        e["rank"] = i
    excluded.sort(key=lambda e: e["artisan"]["id"])
    return {
        "sample_data": True,
        "label": SAMPLE_LABEL,
        "notice": data["_meta"]["notice"],
        "criteria": {
            "weights": dict(WEIGHTS),
            "days_until_deadline": days_available,
            "budget_per_piece_inr": budget_per_piece,
            "budget_note": budget_note,
        },
        "why_first": _explain_first(ranked),
        "matches": ranked,
        "excluded": excluded,
    }
