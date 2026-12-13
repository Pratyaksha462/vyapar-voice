"""Terse buyer numbers: "150 for 3", "150 ruppes per piece", "3 x 150", "reduce by 50", "under 150", "need 150".

THE PROBLEM. The shared extractor used to turn any bare number in a buyer's message into "N pieces". So "150 for 3"
became "150 pieces", "reduce by 50" became "50 pieces" and "10% off" became "10 pieces": a silent guess, the one thing this
product promises never to do.

WHAT THIS MODULE DOES. It decides what each leftover number IS from the words around it, and says so honestly:

  * price, with a per-piece or total hint:   "can you do 150?"  "150 final"  "3 pieces at 150" (each)  "150 for 3 pieces" (total)
  * quantity:                                "need 150"  "150 nos"  "₹150 for 3" (the 3)
  * a discount, not a price:                 "reduce by 50"  "50 off"  "10% off"
  * a ceiling, not a price:                  "under 150"  "max 150"  "up to ₹150"
  * not a number about the deal (ignored):   "5 samples"  "order #1234"  "5pm"  "2nd"  a phone number
  * UNCLEAR (never guessed):                 "150"  "150 for 3"  "3 x 150"  "₹150, 3" -> flagged, and the artisan gets a
    ready-to-send English question for the buyer ("is that ₹150 per piece or the total for 3?")

Everything here is deterministic. The numbers are English / Hinglish first; Hindi, Marathi and Gujarati get the common
cues (see _QTY_AFTER, _FOR and app/basis.py for per-piece and total).

NEEDS NATIVE REVIEW: the NUMBER_PACKS strings below are first drafts by the development team (hi / mr / hr / gu), and
beta for ta / te / bn / kn / ml (see CHANGES.md, "Needs native review").
"""
from __future__ import annotations

import re
import unicodedata
from typing import Any, Dict, List, Optional, Tuple

from app.basis import price_basis_cue

Span = Tuple[int, int]

# ---------------------------------------------------------------------------
# Dozens ("a dozen sarees", "2 dozen at 150", "half dozen") become plain counts before the extractor runs
# ---------------------------------------------------------------------------
_DOZEN = re.compile(
    r"\b(?:(?P<n>\d+(?:\.\d+)?)|(?P<half>half(?:\s+a)?)|(?:an?|one))\s*[- ]?\s*(?:dozens?|dzn|dz)\b"
    r"(?P<unit>\s+(?:pieces?|pcs?|units?|sarees?|stoles?|dupatt(?:as?|e|aa|ey)|shawls?|shaals?|kurt(?:as?|e|is?|ies)|स्टोल|दुपट्ट[ाे]|शॉल|शाल|कुर्त[ाेी]|sets?|meters?|metres?))?",
    re.I,
)


def prepare_buyer_text(text: str) -> str:
    """Spellings the shared extractor would lose: "150/-" (an Indian price mark) and dozens."""
    return expand_dozens(re.sub(r"(\d)\s*/-", r"\1 rupees", text or ""))


def expand_dozens(text: str) -> str:
    def sub(m: "re.Match[str]") -> str:
        if m.group("n"):
            count = float(m.group("n")) * 12
        elif m.group("half"):
            count = 6.0
        else:
            count = 12.0
        shown = str(int(count)) if count == int(count) else f"{count:g}"
        return f"{shown}{m.group('unit') or ' pieces'}"

    return _DOZEN.sub(sub, text)


# ---------------------------------------------------------------------------
# Words around a number
# ---------------------------------------------------------------------------
_L = r"(?![A-Za-z\u0900-\u0DFF])"          # not followed by another letter (\b fails after Devanagari vowel signs)
_CUR_OPT = r"(?:rs\.?|₹|\$)?\s*"

_PERCENT_AFTER = re.compile(r"(?:%|percent\b|per\s*cent\b|pct\b|प्रतिशत|टक्के|ટકા)")
_RELATIVE_BEFORE = re.compile(
    r"(?:reduce[ds]?|reduction|lower(?:ed|ing)?|cut|cuts|drop|knock(?:ed)?(?:\s+off)?|take\s+off|minus|less|rebate|"
    r"discount(?:\s+of)?)\s*(?:it\s+|the\s+price\s+|price\s+|rate\s+)?(?:by|of|:|-)\s*" + _CUR_OPT + r"$"
)
_RELATIVE_BEFORE_NOUN = re.compile(r"(?:discount|rebate)\s*(?:of|:)?\s*" + _CUR_OPT + r"$")
_RELATIVE_AFTER = re.compile(
    r"(?:rs\.?|₹|\$|rupees?|ruppees?|ruppes?|rupes?|rupaye|dollars?|usd|inr)?\s*"
    r"(?:off\b|less\b|discount\b|cheaper\b|lower\b|kam\b|कम|छूट|सूट|ઓછા|ઓછું)"
)
_CEILING_BEFORE = re.compile(
    r"(?:under|below|less\s+than|lesser\s+than|upto|up\s+to|max(?:imum)?(?:\s+of|\s+is)?|at\s+most|not\s+more\s+than|"
    r"no\s+more\s+than|within|not\s+above|can(?:'|no)?t\s+go\s+above|cannot\s+go\s+above)\s*" + _CUR_OPT + r"$"
)
_CEILING_AFTER = re.compile(r"(?:max\b|maximum\b|or\s+less\b|or\s+below\b|or\s+under\b|and\s+below\b|tops\b)")
_QTY_BEFORE = re.compile(
    r"(?:need|needs|needed|want|wants|wanted|require[sd]?|requirement(?:\s+is)?|order(?:ing)?|buy(?:ing)?|purchase|"
    r"looking\s+(?:for|to\s+buy)|send(?:\s+me)?|supply|get\s+me|give\s+me|qty|quantity|moq|minimum\s+order|min\s+order|"
    # "total piece 20", "total pieces: 20", "number of pieces 20", "pieces: 20": the count of pieces, said before the number
    r"total\s+(?:pieces?|pcs?|qty|quantity|units?|items?|nos?)|(?:number|no\.?|count)\s+of\s+(?:pieces?|pcs?|units?|items?|sarees?|stoles?|dupatt(?:as?|e|aa|ey)|shawls?|shaals?|kurt(?:as?|e|is?|ies)|स्टोल|दुपट्ट[ाे]|शॉल|शाल|कुर्त[ाेी])|"
    r"(?:pieces?|pcs?|units?)\s*[:=]|"
    r"hame|hamein|mujhe|mala|mane)\s*(?:is|of|:|=)?\s*(?:about|around|approx\.?|approximately|total|of|at\s+least)?\s*$"
)
_QTY_AFTER = re.compile(
    r"(?:nos?\b\.?|numbers?\b|nag\b|नग|qty\b|ct\b|count\b|"
    r"(?:\w+\s+)?(?:chahiye|chahie|chahiyen|havya|havi|pahije|joiye|joie|चाहिए|चाहिये|चाहीए|हवे|हव्या|हवेत|पाहिजे|જોઈએ))"
)
_PRICE_BEFORE = re.compile(
    r"(?:pay(?:ing)?|offer(?:ing)?|bid(?:ding)?|price|rate|cost|quote[d]?|make\s+it|do\s+it|(?:can|could|will|would)\s+(?:you|u)\s+do|"
    r"we\s+can\s+do|i\s+can\s+do|let(?:'|’)?s\s+do|how\s+about|what\s+about|final|last|best|lowest|reduce\s+to|lower\s+to|down\s+to|"
    r"come\s+down\s+to|settle\s+(?:at|for|on)|(?:can|will)\s+(?:pay|give|offer)|ready\s+to\s+pay|"
    r"my\s+(?:price|offer|budget)\s+is|do|rs\.?|₹|\$)\s*(?:is|of|:|=|to)?\s*(?:about|around|approx\.?|approximately|just|only)?\s*"
    + _CUR_OPT + r"$"
)
_PRICE_AFTER = re.compile(
    r"(?:/-|final\b|last\s+price|last\b|only\b|ok\b|okay\b|best\b|lowest\b|offer\b|is\s+my\b|"
    r"(?:mein|me|main|madhye|madhe|maddhe|मध्ये|में|માં)\s+(?:ho\b|hoga\b|chalega\b|chaltay\b|jamel\b|jamnar\b|milega\b|ok\b|dena\b|de\b|होगा|हो\s+जाएगा|चलेगा|जमेल|जमणार|मिलेगा))"
)
_A_PIECE_AFTER = re.compile(r"(?:a|per|one|1|for\s+each|each)\s*(?:p(?:ie|ei)ce|pc|pcs|unit|saree|nag|painting|stole|dupatta|shawl|kurta)\b")
_TOTAL_AFTER = re.compile(r"(?:in\s+)?total\b|overall\b|altogether\b|all\s+together\b")
_TOTAL_BEFORE = re.compile(r"total(?:\s+(?:price|amount|cost|order))?\s*(?:is|of|:|=)?\s*" + _CUR_OPT + r"$")
# the price being pushed back on or compared with ("700 is high", "we saw 800 on your site"): a reference, not the offer
_REFERENCE_AFTER = re.compile(r"(?:is|are|seems|looks|feels)\s+(?:a\s+bit\s+|bit\s+|too\s+|very\s+|quite\s+|little\s+)?(?:high|much|expensive|costly|steep|more|heavy)")
_REFERENCE_BEFORE = re.compile(r"(?:was|saw|seen|see|quoted|said|earlier|before|currently|listed|website|site|catalog(?:ue)?)\s*(?:at|is|on|of|for)?\s*" + _CUR_OPT + r"$")
_HAGGLE_WORDS = re.compile(r"make\s+it|do\s+it|let(?:'|’)?s\s+do|final|last|best|lowest|reduce\s+to|lower\s+to|down\s+to|come\s+down|settle|bid")
_APPROX_BEFORE = re.compile(r"(?:about|around|approx\.?|approximately|roughly|nearly|almost|maybe|~)\s*" + _CUR_OPT + r"$")
_UNIT_AFTER = re.compile(
    r"(?:p(?:ie|ei)ces?|pcs?|units?|sarees?|stoles?|dupatt(?:as?|e|aa|ey)|shawls?|shaals?|kurt(?:as?|e|is?|ies)|स्टोल|दुपट्ट[ाे]|शॉल|शाल|कुर्त[ाेी]|sets?|meters?|metres?|yards?|kg|nos?\b|पीस|नग|साड़ी|साडी|साड्या|મીટર|નંગ|પીસ|સાડી)"
)
_IGNORE_BEFORE = re.compile(r"(?:#|no\.?|ref\.?|id|invoice|bill|tracking|pincode|pin|phone|mobile|call|whatsapp)\s*:?\s*$")
_IGNORE_AFTER = re.compile(
    r"(?:samples?\b|st\b|nd\b|rd\b|th\b|am\b|pm\b|a\.m|p\.m|o'?clock\b|hrs?\b|hours?\b|mins?\b|minutes?\b|"
    r"people\b|persons?\b|stores?\b|shops?\b|branch(?:es)?\b|customers?\b|times\b|years?\b|yrs?\b|cm\b|mm\b|inch(?:es)?\b|ft\b)"
)

_FOR = r"(?:for|ke\s+liye|के\s+लिए|साठी|માટે|=|mein|me|में|madhye|मध्ये|માં)"
_AT = r"(?:at|@|ke\s+rate\s+se|के\s+हिसाब\s+से)"
_TIMES = r"(?:x|×|\*|into)"


def _connector(between: str) -> Optional[str]:
    """What joins two things: for / at / times / adjacent (nothing but punctuation) / None (other words)."""
    text = between.strip().lower()
    if re.fullmatch(rf"(?:(?:in\s+)?total\s+)?{_FOR}(?:\s+(?:the|all|all\s+the|total|only))?", text):
        return "for"
    if re.fullmatch(_AT, text):
        return "at"
    if re.fullmatch(_TIMES, text):
        return "times"
    if re.fullmatch(r"[,;:\-–/]*", text):
        return "adjacent"
    return None


def _ctx(lower: str, start: int, end: int) -> Tuple[str, str]:
    return lower[max(0, start - 48):start].rstrip(), lower[end:end + 48].lstrip()


def _between(lower: str, a: Span, b: Span) -> str:
    lo, hi = (a, b) if a[1] <= b[0] else (b, a)
    return lower[lo[1]:hi[0]]


def _relative_or_ceiling(before: str, after: str) -> Optional[str]:
    if _PERCENT_AFTER.match(after):
        return "discount_percent"
    if _RELATIVE_BEFORE.search(before) or _RELATIVE_BEFORE_NOUN.search(before) or _RELATIVE_AFTER.match(after):
        return "discount_amount"
    if _CEILING_BEFORE.search(before) or _CEILING_AFTER.match(after):
        return "ceiling"
    return None


def _typed_numbers(message: str) -> set:
    """The numbers the buyer actually typed as digits (any Indian script), commas removed."""
    ascii_text = "".join(
        str(unicodedata.digit(ch)) if ch.isdigit() and not ch.isascii() else ch for ch in message
    )
    return set(re.findall(r"\d+(?:\.\d+)?", re.sub(r"(?<=\d),(?=\d)", "", ascii_text)))


def _num(text: str) -> float:
    return float(text.replace(",", ""))


def _clean(value: float) -> str:
    return str(int(value)) if value == int(value) else f"{value:g}"


def _qty_text(value: float) -> str:
    n = _clean(value)
    return f"{n} {'piece' if n == '1' else 'pieces'}"


# ---------------------------------------------------------------------------
# The resolver
# ---------------------------------------------------------------------------
def resolve_buyer_numbers(
    trace: Dict[str, Any],
    entities: Dict[str, Any],
    message: str,
    known_amounts: Tuple[float, ...] = (),
    ignore_unclear: bool = False,
    ignore_numbers: Tuple[float, ...] = (),
) -> Dict[str, Any]:
    """Decide what the numbers the extractor could not place mean. See the module docstring.

    `trace` is filled by engine._extract_entities(trace=...): the normalised text, the spans of the numbers that were
    left over, and the spans of the explicit price and quantity. `known_amounts` are prices the haggling logic already
    placed (a buyer who names two prices); `ignore_unclear` is for messages where bare numbers are not about the deal
    (a delivery address); `ignore_numbers` are numbers already used (the count of samples asked for).
    """
    lower: str = trace.get("lower", "")
    price_span: Optional[Span] = trace.get("price_span")
    qty_span: Optional[Span] = trace.get("qty_span")
    cue = price_basis_cue(lower)                      # "unit" | "total" | None: what the buyer actually said
    typed = _typed_numbers(message)
    scaled = bool(re.search(r"\b(?:lakhs?|lacs?|crores?|thousand|hazaa?r|hajar|k)\b|सौ|हज़ार|हजार|लाख|करोड़|hundred", message.lower()))

    quantity: Optional[str] = entities.get("quantity")
    price: Optional[str] = entities.get("price")
    symbol: str = entities.get("currency_symbol") or "₹"
    spoken: str = entities.get("currency_spoken") or "rupaye"
    price_value: Optional[float] = None
    if price:
        try:
            price_value = _num(re.sub(r"[^\d.]", "", price))
        except ValueError:
            price_value = None

    scope_hint: Optional[str] = None
    discount: Optional[Dict[str, Any]] = None
    ceiling: Optional[Dict[str, Any]] = None
    approx = False
    haggle = False
    unresolved: List[Tuple[Span, str]] = []
    readings: List[str] = []

    # 1. The explicit price may itself be a discount or a ceiling: "reduce by 50 rupees", "under ₹150".
    if price and price_span:
        before, after = _ctx(lower, *price_span)
        kind = _relative_or_ceiling(before, after)
        if kind in ("discount_amount", "discount_percent"):
            discount = {"kind": "percent" if kind == "discount_percent" else "amount", "value": _clean(price_value or 0), "symbol": symbol}
            price, price_value = None, None
            readings.append(f"discount {discount['value']}")
        elif kind == "ceiling":
            ceiling = {"value": _clean(price_value or 0), "symbol": symbol}
            price, price_value = None, None
            readings.append(f"ceiling {ceiling['value']}")
        elif _APPROX_BEFORE.search(before):
            approx = True
        if price and _A_PIECE_AFTER.match(after):
            scope_hint = "unit"

    # 2. Explicit price next to an explicit quantity: "3 pieces for ₹450" (total), "3 pieces at ₹150" (each).
    if price and quantity and price_span and qty_span:
        if re.match(r"\s*(?:@|at\b)", lower[price_span[0]:price_span[1]]):
            scope_hint = "unit"                        # the extractor's own match began with "at" / "@"
        joined = _connector(_between(lower, price_span, qty_span))
        if joined == "for":
            scope_hint = "total"
        elif joined in ("at", "times"):
            scope_hint = "unit"

    # 3. Every leftover number, by the words around it.
    for span in trace.get("leftover", []):
        start, end = span
        raw = lower[start:end]
        digits = re.sub(r"\D", "", raw)
        if len(digits) >= 6:                           # phone number, pincode, invoice id: not about the deal
            continue
        value = _num(raw)
        if not scaled and raw not in typed:
            continue                                   # came from a WORD ("do you make..." = 2), not typed digits
        before, after = _ctx(lower, start, end)

        if _IGNORE_BEFORE.search(before) or _IGNORE_AFTER.match(after):
            continue
        if any(abs(value - known) < 1e-9 for known in tuple(known_amounts) + tuple(ignore_numbers)):
            continue                                   # already placed as the proposal / the price pushed back on

        kind = _relative_or_ceiling(before, after)
        if kind == "discount_percent":
            discount = {"kind": "percent", "value": _clean(value), "symbol": None}
            readings.append(f"discount {_clean(value)}%")
            continue
        if kind == "discount_amount":
            discount = {"kind": "amount", "value": _clean(value), "symbol": symbol}
            readings.append(f"discount {_clean(value)}")
            continue
        if kind == "ceiling":
            ceiling = {"value": _clean(value), "symbol": symbol}
            readings.append(f"ceiling {_clean(value)}")
            continue

        if _UNIT_AFTER.match(after) and quantity:
            continue                                   # the same quantity said again ("20 pieces ... for all 20 pieces")

        if _QTY_AFTER.match(after) or _QTY_BEFORE.search(before) or _UNIT_AFTER.match(after):
            if not quantity:
                quantity = _qty_text(value)
                readings.append(f"quantity {_clean(value)}")
                continue

        if price is None and (_A_PIECE_AFTER.match(after) or _TOTAL_AFTER.match(after) or _TOTAL_BEFORE.search(before)):
            price, price_value, price_span = f"{symbol}{_clean(value)}", value, span
            scope_hint = "unit" if _A_PIECE_AFTER.match(after) else "total"
            readings.append(f"price {_clean(value)} ({scope_hint})")
            continue

        if price is not None and (_REFERENCE_AFTER.match(after) or _REFERENCE_BEFORE.search(before)):
            readings.append(f"reference price {_clean(value)}")
            continue

        if _PRICE_BEFORE.search(before) or _PRICE_AFTER.match(after):
            if price is None:
                price, price_value, price_span = f"{symbol}{_clean(value)}", value, span
                cue_match = _PRICE_BEFORE.search(before) or _PRICE_AFTER.match(after)
                haggle = haggle or bool(cue_match and _HAGGLE_WORDS.search(cue_match.group(0)))
                approx = approx or bool(_APPROX_BEFORE.search(before))
                readings.append(f"price {_clean(value)}")
                if quantity and qty_span:
                    joined = _connector(_between(lower, span, qty_span))
                    scope_hint = "total" if joined == "for" else ("unit" if joined in ("at", "times") else scope_hint)
                continue

        if quantity and qty_span and price is None:    # "3 pieces at 150" / "150 for 3 pieces" / "3 pieces, 150"
            joined = _connector(_between(lower, span, qty_span))
            if joined in ("for", "at", "times", "adjacent"):
                price, price_value, price_span = f"{symbol}{_clean(value)}", value, span
                scope_hint = {"for": "total", "at": "unit", "times": "unit"}.get(joined, scope_hint)
                readings.append(f"price {_clean(value)} ({joined})")
                continue

        if price and price_span and quantity is None:  # "₹150 for 3" -> the 3 is the quantity; "₹150 x 3" -> each
            joined = _connector(_between(lower, span, price_span))
            if joined in ("for", "times"):
                quantity = _qty_text(value)
                scope_hint = "total" if joined == "for" else "unit"
                readings.append(f"quantity {_clean(value)} ({joined})")
                continue

        unresolved.append((span, raw))

    # 3-ref. The price a buyer pushes back on ("15000 is too much, lets do 12000") comes BEFORE the offer in the sentence, so
    # the loop above saw it while no price was known yet. Now that the offer is placed, a leftover number that reads as the
    # price being pushed back on (or "we saw N on your site") is a reference, not something unclear.
    if unresolved and (price is not None or known_amounts):
        remaining: List[Tuple[Span, str]] = []
        for span, raw in unresolved:
            before, after = _ctx(lower, *span)
            if _REFERENCE_AFTER.match(after) or _REFERENCE_BEFORE.search(before):
                readings.append(f"reference price {raw}")
            else:
                remaining.append((span, raw))
        unresolved = remaining

    # 3b. "150 total for 3" / "3 for 150 total": two bare numbers joined by "for" where the word total sits next to one of them.
    if cue == "total" and len(unresolved) == 2 and price is None and quantity is None:
        (first, first_raw), (second, second_raw) = unresolved
        if _connector(_between(lower, first, second)) == "for":
            near_first = bool(re.match(r"\s*(?:in\s+)?total\b|\s*overall\b|\s*altogether\b", lower[first[1]:first[1] + 14])) or bool(re.search(r"total\s*(?:is|of|:)?\s*$", lower[max(0, first[0] - 12):first[0]]))
            near_second = bool(re.match(r"\s*(?:in\s+)?total\b|\s*overall\b|\s*altogether\b", lower[second[1]:second[1] + 14])) or bool(re.search(r"total\s*(?:is|of|:)?\s*$", lower[max(0, second[0] - 12):second[0]]))
            if near_first != near_second:
                money_raw, count_raw = (first_raw, second_raw) if near_first else (second_raw, first_raw)
                price, price_value, scope_hint = f"{symbol}{_clean(_num(money_raw))}", _num(money_raw), "total"
                quantity = _qty_text(_num(count_raw))
                readings.append(f"price {money_raw} total, quantity {count_raw}")
                unresolved = []

    # 3a. Numbers placed later can place earlier ones: "3 for 150 total" (the 150 is the price, so the 3 is the quantity).
    if unresolved and price and price_span and quantity is None:
        still: List[Tuple[Span, str]] = []
        for span, raw in unresolved:
            joined = _connector(_between(lower, span, price_span))
            if joined in ("for", "times"):
                quantity = _qty_text(_num(raw))
                scope_hint = scope_hint or ("total" if joined == "for" else "unit")
                readings.append(f"quantity {raw} ({joined})")
            else:
                still.append((span, raw))
        unresolved = still

    if len(unresolved) == 1 and price is None and cue in ("unit", "total"):
        (only_span, only_raw) = unresolved[0]
        price, price_value, price_span = f"{symbol}{_clean(_num(only_raw))}", _num(only_raw), only_span
        scope_hint = cue
        readings.append(f"price {only_raw} ({cue} cue)")
        unresolved = []

    # 4. Whatever is left is NOT guessed.
    unclear: Optional[Dict[str, Any]] = None
    if unresolved and not ignore_unclear:
        unclear = {
            "numbers": [raw for _, raw in unresolved],
            "text": " ".join(message.split())[:70],
            "reason": "role",
        }
        readings.append("unclear " + ", ".join(unclear["numbers"]))

    # 5. Per piece or total?
    scope: Optional[str] = cue or scope_hint
    qty_number: Optional[float] = None
    if quantity:
        found = re.match(r"\d+(?:\.\d+)?", quantity)
        qty_number = float(found.group(0)) if found else None
    basis_unclear = bool(price and qty_number and qty_number > 1 and scope is None and unclear is None)
    if basis_unclear:
        unclear = {"numbers": [], "text": " ".join(message.split())[:70], "reason": "basis"}
    scope_known = scope if (price and scope in ("unit", "total")) else None

    updates: Dict[str, Any] = {
        "quantity": quantity,
        "price": price,
        "currency_symbol": symbol,
        "currency_spoken": spoken,
        "price_scope": "total" if scope == "total" else "unit",
        "needs_price_basis": bool(basis_unclear),
    }
    return {
        "entity_updates": updates,
        "scope": scope_known,
        "discount": discount,
        "ceiling": ceiling,
        "approx": approx,
        "haggle": haggle,
        "unclear": unclear,
        "readings": readings,
        "question_en": clarifying_question(unclear, price, symbol, quantity, message),
    }


# ---------------------------------------------------------------------------
# The English question the artisan can send back (the BUYER reads it, so it is English)
# ---------------------------------------------------------------------------
def clarifying_question(
    unclear: Optional[Dict[str, Any]], price: Optional[str], symbol: str, quantity: Optional[str], message: str
) -> Optional[str]:
    if not unclear:
        return None
    text = unclear.get("text") or " ".join(message.split())[:70]
    if unclear["reason"] == "basis" and price:
        qty = quantity or "the order"
        return f"Just to confirm: is {price} the price per piece, or the total for {qty}?"
    numbers = unclear.get("numbers") or []
    if len(numbers) == 1 and text.strip().strip("?.!").replace(",", "") == numbers[0]:
        return f"Just to confirm: is {numbers[0]} the price, or the number of pieces you need? And is the price per piece or the total?"
    return (
        f'Just to confirm what you meant by "{text}": which number is the price and which is the quantity, '
        "and is the price per piece or the total?"
    )


# ---------------------------------------------------------------------------
# What the artisan hears (each is a sentence or clause, in the artisan's language)
# ---------------------------------------------------------------------------
NUMBER_PACKS: Dict[str, Dict[str, str]] = {
    "hi": {
        "unclear": 'ग्राहक ने {numbers} लिखा है, पर मतलब साफ़ नहीं है: यह कीमत है या मात्रा, और कीमत एक पीस की है या पूरे ऑर्डर की। पहले ग्राहक से पूछ लें',
        "basis_unclear": "पर साफ़ नहीं है कि यह कीमत एक पीस की है या पूरे ऑर्डर की। पहले ग्राहक से पूछ लें",
        "discount_amount": "वे {amount} कम करने को कह रहे हैं",
        "discount_percent": "वे {percent} प्रतिशत छूट माँग रहे हैं",
        "ceiling": "वे {amount} से ज़्यादा नहीं देना चाहते",
        "approx": "लगभग",
    },
    "mr": {
        "unclear": 'ग्राहकाने {numbers} असे लिहिले आहे, पण अर्थ स्पष्ट नाही: ही किंमत आहे की संख्या, आणि किंमत एका नगाची आहे की पूर्ण ऑर्डरची. आधी ग्राहकाला विचारा',
        "basis_unclear": "पण ही किंमत एका नगाची आहे की पूर्ण ऑर्डरची हे स्पष्ट नाही. आधी ग्राहकाला विचारा",
        "discount_amount": "ते {amount} कमी करायला सांगत आहेत",
        "discount_percent": "ते {percent} टक्के सूट मागत आहेत",
        "ceiling": "ते {amount} पेक्षा जास्त देऊ इच्छित नाहीत",
        "approx": "सुमारे",
    },
    "hr": {
        "unclear": 'ग्राहक नै {numbers} लिख्या सै, पर मतलब साफ ना सै: यो भाव सै अक गिनती, अर भाव एक पीस का सै अक पूरे ऑर्डर का। पहल्यां ग्राहक तै पूछ ल्यो',
        "basis_unclear": "पर साफ ना सै अक यो भाव एक पीस का सै अक पूरे ऑर्डर का। पहल्यां ग्राहक तै पूछ ल्यो",
        "discount_amount": "वो {amount} घटाण की कहण लाग रह्या सै",
        "discount_percent": "वो {percent} प्रतिशत छूट मांग रह्या सै",
        "ceiling": "वो {amount} तै घणा ना देणा चाहता",
        "approx": "लगभग",
    },
    "gu": {
        "unclear": 'ગ્રાહકે {numbers} લખ્યું છે, પણ અર્થ સ્પષ્ટ નથી: આ ભાવ છે કે જથ્થો, અને ભાવ એક પીસનો છે કે આખા ઓર્ડરનો. પહેલા ગ્રાહકને પૂછી લો',
        "basis_unclear": "પણ આ ભાવ એક પીસનો છે કે આખા ઓર્ડરનો તે સ્પષ્ટ નથી. પહેલા ગ્રાહકને પૂછી લો",
        "discount_amount": "તેઓ {amount} ઓછા કરવાનું કહે છે",
        "discount_percent": "તેઓ {percent} ટકા છૂટ માંગે છે",
        "ceiling": "તેઓ {amount} થી વધુ આપવા માંગતા નથી",
        "approx": "લગભગ",
    },
    "ta": {
        "unclear": 'வாங்குபவர் {numbers} என்று எழுதியுள்ளார், ஆனால் பொருள் தெளிவாக இல்லை: இது விலையா அல்லது எண்ணிக்கையா, விலை ஒரு பீஸுக்கா அல்லது முழு ஆர்டருக்கா. முதலில் வாங்குபவரிடம் கேளுங்கள்',
        "basis_unclear": "ஆனால் இந்த விலை ஒரு பீஸுக்கா அல்லது முழு ஆர்டருக்கா என்பது தெளிவாக இல்லை. முதலில் வாங்குபவரிடம் கேளுங்கள்",
        "discount_amount": "அவர்கள் {amount} குறைக்க கேட்கிறார்கள்",
        "discount_percent": "அவர்கள் {percent} சதவீத தள்ளுபடி கேட்கிறார்கள்",
        "ceiling": "அவர்கள் {amount}க்கு மேல் கொடுக்க விரும்பவில்லை",
        "approx": "சுமார்",
    },
    "te": {
        "unclear": 'కొనుగోలుదారు {numbers} అని రాశారు, కానీ అర్థం స్పష్టంగా లేదు: ఇది ధరా లేదా సంఖ్యా, ధర ఒక్క పీస్‌కా లేదా మొత్తం ఆర్డర్‌కా. ముందు కొనుగోలుదారును అడగండి',
        "basis_unclear": "కానీ ఈ ధర ఒక్క పీస్‌కా లేదా మొత్తం ఆర్డర్‌కా అనేది స్పష్టంగా లేదు. ముందు కొనుగోలుదారును అడగండి",
        "discount_amount": "వారు {amount} తగ్గించమని అడుగుతున్నారు",
        "discount_percent": "వారు {percent} శాతం తగ్గింపు అడుగుతున్నారు",
        "ceiling": "వారు {amount} కంటే ఎక్కువ ఇవ్వాలనుకోవడం లేదు",
        "approx": "సుమారు",
    },
    "bn": {
        "unclear": 'ক্রেতা {numbers} লিখেছেন, কিন্তু মানে স্পষ্ট নয়: এটি দাম না পরিমাণ, আর দাম এক পিসের না পুরো অর্ডারের। আগে ক্রেতাকে জিজ্ঞাসা করুন',
        "basis_unclear": "কিন্তু এই দাম এক পিসের না পুরো অর্ডারের তা স্পষ্ট নয়। আগে ক্রেতাকে জিজ্ঞাসা করুন",
        "discount_amount": "তারা {amount} কমাতে বলছেন",
        "discount_percent": "তারা {percent} শতাংশ ছাড় চাইছেন",
        "ceiling": "তারা {amount} এর বেশি দিতে চান না",
        "approx": "প্রায়",
    },
    "kn": {
        "unclear": 'ಖರೀದಿದಾರರು {numbers} ಎಂದು ಬರೆದಿದ್ದಾರೆ, ಆದರೆ ಅರ್ಥ ಸ್ಪಷ್ಟವಿಲ್ಲ: ಇದು ಬೆಲೆಯೇ ಅಥವಾ ಪ್ರಮಾಣವೇ, ಬೆಲೆ ಒಂದು ಪೀಸ್‌ಗೋ ಅಥವಾ ಪೂರ್ಣ ಆರ್ಡರ್‌ಗೋ. ಮೊದಲು ಖರೀದಿದಾರರನ್ನು ಕೇಳಿ',
        "basis_unclear": "ಆದರೆ ಈ ಬೆಲೆ ಒಂದು ಪೀಸ್‌ಗೋ ಅಥವಾ ಪೂರ್ಣ ಆರ್ಡರ್‌ಗೋ ಎಂಬುದು ಸ್ಪಷ್ಟವಿಲ್ಲ. ಮೊದಲು ಖರೀದಿದಾರರನ್ನು ಕೇಳಿ",
        "discount_amount": "ಅವರು {amount} ಕಡಿಮೆ ಮಾಡಲು ಕೇಳುತ್ತಿದ್ದಾರೆ",
        "discount_percent": "ಅವರು {percent} ಶೇಕಡಾ ರಿಯಾಯಿತಿ ಕೇಳುತ್ತಿದ್ದಾರೆ",
        "ceiling": "ಅವರು {amount} ಕ್ಕಿಂತ ಹೆಚ್ಚು ಕೊಡಲು ಬಯಸುವುದಿಲ್ಲ",
        "approx": "ಸುಮಾರು",
    },
    "ml": {
        "unclear": 'വാങ്ങുന്നയാൾ {numbers} എന്ന് എഴുതി, പക്ഷേ അർത്ഥം വ്യക്തമല്ല: ഇത് വിലയാണോ എണ്ണമാണോ, വില ഒരു പീസിനാണോ മുഴുവൻ ഓർഡറിനാണോ. ആദ്യം വാങ്ങുന്നയാളോട് ചോദിക്കുക',
        "basis_unclear": "പക്ഷേ ഈ വില ഒരു പീസിനാണോ മുഴുവൻ ഓർഡറിനാണോ എന്നത് വ്യക്തമല്ല. ആദ്യം വാങ്ങുന്നയാളോട് ചോദിക്കുക",
        "discount_amount": "അവർ {amount} കുറയ്ക്കാൻ ആവശ്യപ്പെടുന്നു",
        "discount_percent": "അവർ {percent} ശതമാനം കിഴിവ് ആവശ്യപ്പെടുന്നു",
        "ceiling": "അവർ {amount}ൽ കൂടുതൽ നൽകാൻ ആഗ്രഹിക്കുന്നില്ല",
        "approx": "ഏകദേശം",
    },
}
