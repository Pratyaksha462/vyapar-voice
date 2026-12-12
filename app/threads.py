"""Threads (K3): a brief sent to artisans, their quotes, and the comparison between them.

Pure helpers (no database): normalising a quote to per-piece AND total using the price basis, judging the
lead time against the brief's deadline, computing "cheapest" / "fastest" tags only from data, and writing
the scripted-but-realistic text a SAMPLE artisan "says" for a simulated reply.

A simulated reply is only the INPUT text. It is then run through the same draft and verification pipeline
as a human's reply (see POST /api/threads/{id}/simulate); the quote that comes out is whatever the engine
read, never a hard-coded result.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Any, Dict, List, Optional

from app.deadlines import assess_delivery, timeline_to_days, today_ist

THREAD_STATUSES = ("sent", "replied", "quoted", "accepted", "declined")
THREAD_MODES = ("live", "simulated")
MAX_THREADS_PER_SEND = 6
SIMULATED_ENGINE = "SIMULATED (sample artisan, not a human confirmation)"

# What the engine calls each craft ("madhubani painting" is a recognised product keyword).
CRAFT_PRODUCT = {"madhubani": "madhubani painting", "sikki": "sikki craft", "pattachitra": "pattachitra painting", "banarasi": "banarasi saree"}

_MONEY_RE = re.compile(r"([₹$])\s*(\d+(?:\.\d+)?)")


def mode_label(mode: str) -> str:
    return "LIVE" if mode == "live" else "SIMULATED"


def _qty_number(text: Any) -> Optional[float]:
    m = re.match(r"\s*(\d+(?:\.\d+)?)", str(text or ""))
    return float(m.group(1)) if m else None


def _round(value: float) -> float:
    return round(float(value), 2)


def engine_context(brief: Dict[str, Any], brief_entities: Dict[str, Any]) -> Dict[str, Any]:
    """The buyer context the draft engine expects, built from the brief (what the buyer reader would hand over)."""
    craft = brief.get("craft") or {}
    qty = brief.get("quantity") or {}
    return {
        "product": CRAFT_PRODUCT.get(craft.get("key"), "handcrafted order"),
        "quantity": f"{qty['value']} pieces" if qty.get("value") else None,
        "buyer_need": brief_entities.get("buyer_need"),
        "buyer_lang": "en",
        "buyer_lang_code": "en",
    }


def normalise_quote(
    entities: Dict[str, Any],
    brief: Dict[str, Any],
    brief_entities: Optional[Dict[str, Any]] = None,
    today: Optional[date] = None,
) -> Dict[str, Any]:
    """Per-piece price AND total, whatever the artisan said ("₹800 each" or "₹40,000 total"), plus the lead
    time judged against the brief's deadline. Missing facts stay None: nothing is assumed."""
    today = today or today_ist()
    brief_entities = brief_entities or {}
    out: Dict[str, Any] = {
        "currency": None, "symbol": None, "per_piece": None, "total": None, "basis": None, "derived": None,
        "quantity": None, "quantity_from_brief": False, "lead_days": None, "delivery": None, "comparable": False,
    }
    if entities.get("needs_price_basis"):
        out["basis"] = "unknown"
        return out
    pm = _MONEY_RE.match(str(entities.get("price") or ""))
    qty = _qty_number(entities.get("quantity"))
    if qty is None and (brief.get("quantity") or {}).get("value"):
        qty, out["quantity_from_brief"] = float(brief["quantity"]["value"]), True
    out["quantity"] = int(qty) if qty is not None and float(qty).is_integer() else qty
    lead = timeline_to_days(entities.get("timeline"))
    out["lead_days"] = lead
    need = brief_entities.get("buyer_need")
    if need and lead is not None:
        out["delivery"] = assess_delivery(need, lead, entities.get("deadline_iso") or None, today)
    elif need:
        out["delivery"] = assess_delivery(need, None, None, today)
    if not pm:
        return out
    symbol, amount = pm.group(1), float(pm.group(2))
    out["symbol"], out["currency"] = symbol, "USD" if symbol == "$" else "INR"
    if entities.get("price_scope") == "total":
        out["basis"], out["total"], out["derived"] = "total", _round(amount), "per_piece"
        if qty and qty >= 1:
            out["per_piece"] = _round(amount / qty)
    else:
        out["basis"], out["per_piece"], out["derived"] = "per_unit", _round(amount), "total"
        if qty and qty >= 1:
            out["total"] = _round(amount * qty)
    out["comparable"] = out["per_piece"] is not None and out["total"] is not None
    return out


def compute_tags(rows: List[Dict[str, Any]]) -> Dict[int, List[str]]:
    """{thread_id: ["cheapest", "fastest"]}, only among quotes that can really be compared.

    A tag needs at least two comparable quotes in the same currency (one quote is not "the cheapest of"
    anything). Ties are tagged together. Nothing is tagged from missing data."""
    live = [r for r in rows if r.get("status") in ("quoted", "accepted") and r.get("normalised")]
    tags: Dict[int, List[str]] = {r["id"]: [] for r in rows}
    priced = [r for r in live if r["normalised"].get("comparable")]
    for currency in {r["normalised"]["currency"] for r in priced}:
        group = [r for r in priced if r["normalised"]["currency"] == currency]
        if len(group) < 2:
            continue
        totals_same_qty = len({r["normalised"]["quantity"] for r in group}) == 1
        key = "total" if totals_same_qty else "per_piece"
        best = min(r["normalised"][key] for r in group)
        for r in group:
            if abs(r["normalised"][key] - best) < 0.005:
                tags[r["id"]].append("cheapest")
    timed = [r for r in live if r["normalised"].get("lead_days") is not None]
    if len(timed) >= 2:
        best_days = min(r["normalised"]["lead_days"] for r in timed)
        for r in timed:
            if abs(r["normalised"]["lead_days"] - best_days) < 1e-9:
                tags[r["id"]].append("fastest")
    return tags


# ---------------------------------------------------------------------------------------------
# Simulated replies (the scripted INPUT; the output is made by the real pipeline)
# ---------------------------------------------------------------------------------------------
def _round_to_50(value: float) -> int:
    return int(round(value / 50.0)) * 50


def simulated_reply_script(artisan: Dict[str, Any], brief: Dict[str, Any]) -> Dict[str, Any]:
    """What a sample artisan "says", derived from the artisan's own sample data and the brief.

    {"text", "can_quote", "reason", "price_per_piece", "quote_as"}. A reply that cannot quote (not enough
    capacity, no price range for the size) is a polite refusal with no numbers: the pipeline then reports
    "no quote", it does not make one up.
    """
    qty = (brief.get("quantity") or {}).get("value")
    size_key = (brief.get("size") or {}).get("key")
    craft_key = (brief.get("craft") or {}).get("key")
    product = CRAFT_PRODUCT.get(craft_key, "")
    ranges = artisan.get("price_ranges_inr") or {}
    rng = ranges.get(size_key) if size_key else None
    sim = artisan.get("simulation") or {}
    if qty and (artisan.get("monthly_capacity") or 0) < qty:
        return {"text": "Maaf kijiye, itne piece hum abhi nahi bana payenge.", "can_quote": False,
                "reason": "capacity", "price_per_piece": None, "quote_as": None}
    if not rng:
        return {"text": "Maaf kijiye, is size ka bhav hum abhi nahi bata sakte.", "can_quote": False,
                "reason": "no_price_range", "price_per_piece": None, "quote_as": None}
    pos = float(sim.get("price_position", 0.5))
    price = max(rng["min"], min(rng["max"], _round_to_50(rng["min"] + pos * (rng["max"] - rng["min"]))))
    lead = int(artisan.get("usual_lead_days") or 0)
    quote_as = "total" if sim.get("quote_as") == "total" and qty else "per_piece"
    head = f"{qty} pieces " if qty else ""
    name = f"{product} " if product else ""
    if quote_as == "total":
        text = f"{head}{name}total {price * int(qty)} rupees, {lead} din mein ready"
    else:
        text = f"{head}{name}{price} rupees each, {lead} din mein ready"
    return {"text": text.strip(), "can_quote": True, "reason": None, "price_per_piece": price, "quote_as": quote_as}
