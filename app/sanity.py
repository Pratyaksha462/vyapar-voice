"""V1 sanity layer: numbers that do not add up, or cannot be right, are asked about; they are never quoted.

Every check here reads the spoken digits with `Decimal` (never `float`), so what was said is what is compared and printed.

What it catches, and what the artisan is asked (a forced choice that locks the send gate, like the floor guard):
  total_mismatch   quantity x unit price is not the lot total that was also said ("50 pieces, 15 each, 100 total"):
                   "₹15 each (₹750 total) or ₹100 total?"
  zero_quantity / zero_price / negative_number    a 0, or a minus, where a quantity or a price should be
  huge_quantity / huge_price                      quantity over SANITY_MAX_QUANTITY (default 1,000,000) or a per-piece price over
                                                  SANITY_MAX_UNIT_PRICE (default ₹1 crore = 10,000,000)
  free_price       "free" / "muft" with a quantity and no price: is the price really zero?

An answer is remembered in `sanity_confirmed` (a list of kinds) until the quantity or the price changes. Strings: en, hi, mr, hr, gu.
"""

from __future__ import annotations

import os
import re
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List, Optional

DEFAULT_MAX_QUANTITY = Decimal(1_000_000)
DEFAULT_MAX_UNIT_PRICE = Decimal(10_000_000)  # one crore rupees
ROUNDING_FLOOR = Decimal(1)                      # a stated total may differ from quantity x price by up to 1 unit of money ...
ROUNDING_RATIO = Decimal("0.01")                 # ... or 1 per cent, whichever is larger

_NUM = re.compile(r"\d+(?:\.\d+)?")


def dec(value: Any) -> Optional[Decimal]:
    """The first number in `value` as an exact Decimal (None when there is none). Never goes through float."""
    m = _NUM.search(str(value if value is not None else ""))
    if not m:
        return None
    try:
        return Decimal(m.group(0))
    except InvalidOperation:
        return None


def _env_limit(raw: Optional[str], default: Decimal) -> Decimal:
    try:
        value = Decimal((raw or "").strip())
    except InvalidOperation:
        return default
    return value if value > 0 else default


def max_quantity() -> Decimal:
    return _env_limit(os.getenv("SANITY_MAX_QUANTITY"), DEFAULT_MAX_QUANTITY)


def max_unit_price() -> Decimal:
    return _env_limit(os.getenv("SANITY_MAX_UNIT_PRICE"), DEFAULT_MAX_UNIT_PRICE)


def plain(d: Decimal) -> str:
    """Exact text of a Decimal without exponent or trailing zeros: 750, 12.5, 123456789012."""
    if d == d.to_integral_value():
        return str(int(d))
    return format(d.normalize(), "f")


def money(d: Decimal, symbol: str = "₹") -> str:
    """₹1,20,000 style for rupees (Indian grouping), thousands grouping for other symbols."""
    text = plain(d)
    whole, _, frac = text.partition(".")
    if symbol == "₹" and len(whole) > 3:
        head, tail, groups = whole[:-3], whole[-3:], []
        while len(head) > 2:
            groups.append(head[-2:])
            head = head[:-2]
        if head:
            groups.append(head)
        whole = ",".join(reversed(groups)) + "," + tail
    elif symbol != "₹":
        whole = f"{int(whole):,}"
    return f"{symbol}{whole}{'.' + frac if frac else ''}"


# ---------------------------------------------------------------------------
# What was said (called by the engine on the lower-cased, ASCII-digit text)
# ---------------------------------------------------------------------------
_CUR = r"(?:₹|rs\.?|inr|rupees?|rupaye|rupay|rupiya|रुपये|रुपए|रुपया|रु\.?|રૂપિયા|રૂ\.?|\$|dollars?|usd)?"
_NOT_A_COUNT = (r"(?!\s*(?:pieces?|pcs?|units?|sarees?|stoles?|dupatt(?:as?|e|aa|ey)|shawls?|shaals?|kurt(?:as?|e|is?|ies)|स्टोल|दुपट्ट[ाे]|शॉल|शाल|कुर्त[ाेी]|sets?|meters?|metres?|nag|नग|पीस|साड़ी|साडी|સાડી|પીસ|weeks?|days?|months?|din|hafte|"
                r"दिन|हफ्ते|महीने|दिवस|આઠવાડિયા|દિવસ))")
_TOTAL = (r"(?:total|kul|kull|कुल|एकूण|કુલ|टोटल|ટોટલ|sab\s*milakar|सब\s*मिलाकर|in\s*all|altogether|poora|पूरा|पूरे)")
_UNIT = (r"(?:each|apiece|per\s*(?:piece|pc|pcs|unit|saree|item|meter|metre|set|nag)|prati|pratyek|प्रति|प्रत्येक|प्रत्येकी|"
         r"हर\s*(?:एक|पीस|नग|साड़ी)|एक\s*पीस\s*का|दरेक|દરેક|પ્રતિ|દીઠ|ek\s*piece\s*ka)")
_AMOUNT = r"(\d+(?:\.\d+)?)(?!\d|\.\d)"        # a whole number: never "5" out of "50"

_TOTAL_AFTER = re.compile(
    rf"(?<![a-z\u0900-\u0dff]){_TOTAL}\s*(?:price|amount|bill|rakam|रकम|कीमत|किंमत)?\s*(?:of|is|hai|है|आहे|છે|[:=])?\s*{_CUR}\s*{_AMOUNT}{_NOT_A_COUNT}", re.I)
_TOTAL_BEFORE = re.compile(rf"{_AMOUNT}\s*{_CUR}\s*{_TOTAL}(?![a-z\u0900-\u0dff])", re.I)
_UNIT_BEFORE = re.compile(rf"{_AMOUNT}\s*{_CUR}\s*{_UNIT}(?![a-z\u0900-\u0dff])", re.I)
_UNIT_AFTER = re.compile(rf"{_UNIT}\s*(?:price|rate|का|के|की)?\s*{_CUR}\s*{_AMOUNT}{_NOT_A_COUNT}", re.I)

_NEGATIVE = re.compile(r"(?<![\w.])[-\u2212]\d|(?<![a-z])(?:minus|negative)(?![a-z])|माइनस|ऋण|उणे|માઇનસ|ઋણ", re.I)
_FREE = re.compile(
    r"(?<![a-z\u0900-\u0dff])(?:free(?:\s+of\s+cost)?|muft|mufat|fokat|mofat|bina\s+paise|no\s+charge)(?![a-z\u0900-\u0dff])|"
    r"मुफ्त|मुफ़्त|फ्री|फोकट|मोफत|बिना\s+पैसे|મફત|ફ્રી", re.I)


def scan_amounts(lower: str) -> Dict[str, Any]:
    """The unit price and the lot total when BOTH were said (None otherwise), a minus sign, and a "free" word.

    `lower` is the engine's lower-cased text with ASCII digits. The numbers come back as the digit text that was said."""
    text = lower or ""
    unit = _UNIT_BEFORE.search(text) or _UNIT_AFTER.search(text)
    total = _TOTAL_AFTER.search(text) or _TOTAL_BEFORE.search(text)
    unit_amt = total_amt = None
    if unit and total and unit.group(1) != total.group(1):
        unit_amt, total_amt = unit.group(1), total.group(1)
    return {
        "stated_unit_price": unit_amt,
        "stated_total": total_amt,
        "negative_number": bool(_NEGATIVE.search(text)),
        "free_words": bool(_FREE.search(text)),
    }


_SPOKEN_NUM = re.compile(r"(?<![\w.])\d+(?:\.\d+)?(?![\w.]*\d)")
# a measurement ("6 meter", "40 inch", "120 gsm", "5% GST") describes the product, it is not a quote number
_MEASURE_AFTER = re.compile(
    r"\s*(?:%|percent|per\s*cent|meters?|metres?|mtrs?|m\b|inch(?:es)?|cm|mm|kgs?|kilo|grams?|gms?|gsm|yards?|feet|foot|ft|ply|count|"
    r"x\s*\d|मीटर|इंच|किलो|ग्राम|प्रतिशत|टक्के|ટકા|મીટર)", re.I)
_PLACED_KEYS = ("quantity", "price", "timeline", "deadline_label", "deadline_iso", "stated_unit_price", "stated_total")


def unused_numbers(lower: str, entities: Optional[Dict[str, Any]]) -> List[str]:
    """Spoken-number lock: every number the artisan said that the quote does not use (not the quantity, price, lead time, date,
    stated total or a spec such as "6 meter"). This does not trust the parser's reading: it compares the raw numbers in the words
    with the numbers in the terms, so "do hazaar paanch sau ek saree ka, pachees saree" read as 1 saree leaves 25 unused.
    A lone "1" is ignored ("ek order", "ek saree ka rate"): it is never a missed quantity or price on its own."""
    e = entities or {}
    placed = set()
    texts = [str(e.get(k) or "") for k in _PLACED_KEYS] + [str(x) for x in (e.get("specs") or [])]
    for text in texts:
        for m in re.finditer(r"\d+(?:\.\d+)?", text.replace(",", "")):
            placed.add(dec(m.group(0)))
    out: List[str] = []
    for m in _SPOKEN_NUM.finditer(lower or ""):
        value = dec(m.group(0))
        if value is None or value == 1 or value in placed or _MEASURE_AFTER.match(lower, m.end()):
            continue
        text = plain(value)
        if text not in out:
            out.append(text)
    return out


# ---------------------------------------------------------------------------
# The check
# ---------------------------------------------------------------------------
def _close(expected: Decimal, stated: Decimal) -> bool:
    tolerance = max(ROUNDING_FLOOR, expected * ROUNDING_RATIO)
    return abs(expected - stated) <= tolerance


def evaluate(entities: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """The first thing that does not add up (and was not already confirmed), or None. Everything in it is exact text."""
    e = entities or {}
    confirmed = set(e.get("sanity_confirmed") or [])
    qty, price = dec(e.get("quantity")), dec(e.get("price"))
    symbol = str(e.get("currency_symbol") or "₹")
    is_lot_total = e.get("price_scope") == "total"
    unit_amt, total_amt = dec(e.get("stated_unit_price")), dec(e.get("stated_total"))

    def found(kind: str, **facts: Any) -> Dict[str, Any]:
        return {"kind": kind, "needs_confirm": True, "symbol": symbol, **{k: (plain(v) if isinstance(v, Decimal) else v) for k, v in facts.items()}}

    if qty is not None and unit_amt is not None and total_amt is not None and "total_mismatch" not in confirmed:
        expected = qty * unit_amt
        if not _close(expected, total_amt):
            return found("total_mismatch", quantity=qty, unit_price=unit_amt, computed_total=expected, stated_total=total_amt)
    if e.get("negative_number") and "negative_number" not in confirmed:
        return found("negative_number")
    if qty is not None and qty == 0 and "zero_quantity" not in confirmed:
        return found("zero_quantity")
    if price is not None and price == 0 and "zero_price" not in confirmed:
        return found("zero_price")
    if qty is not None and qty > max_quantity() and "huge_quantity" not in confirmed:
        return found("huge_quantity", quantity=qty, limit=max_quantity())
    if price is not None:
        per_piece = price / qty if (is_lot_total and qty is not None and qty > 0) else price
        if per_piece > max_unit_price() and "huge_price" not in confirmed:
            return found("huge_price", unit_price=per_piece, limit=max_unit_price())
    if e.get("free_words") and (price is None or price == 0) and "free_price" not in confirmed and "zero_price" not in confirmed:
        if qty is None or qty > 0:
            return found("free_price", quantity=qty if qty is not None else "")
    buyer = e.get("buyer_second_opinion")
    if isinstance(buyer, dict) and buyer.get("canonical_text") and "buyer_second_opinion" not in confirmed:
        # the second reader read the BUYER's numbers differently: the reply waits until the artisan picks a reading of the buyer
        return found("buyer_second_opinion", assist=str(buyer.get("summary_local") or buyer.get("summary_en") or ""),
                     assist_en=str(buyer.get("summary_en") or ""), canonical_text=str(buyer["canonical_text"]),
                     message=str(buyer.get("message") or ""))
    second = e.get("second_opinion")
    if isinstance(second, dict) and second.get("canonical_text") and "second_opinion" not in confirmed:
        # the independent reader (Gemini, LLM_ASSIST) read the numbers differently: the artisan picks one before anything is sent
        return found("second_opinion", assist=str(second.get("summary_local") or second.get("summary_en") or ""),
                     assist_en=str(second.get("summary_en") or ""), canonical_text=str(second["canonical_text"]))
    unused = [u for u in (e.get("unused_numbers") or []) if dec(u) is not None]
    if unused and "unused_number" not in confirmed:
        number = dec(unused[0])
        # the likelier role for the leftover number: the price when the quote has a quantity but no price, else the quantity
        role = "price" if (price is None and qty is not None) else "quantity"
        return found("unused_number", number=number, role=role)
    return None


# ---------------------------------------------------------------------------
# What the artisan hears and taps (needs native review for hi / mr / hr / gu: listed in CHANGES.md)
# ---------------------------------------------------------------------------
PACKS: Dict[str, Dict[str, str]] = {
    "en": {
        "total_mismatch": "{unit} each ({computed} total) or {stated} total? Which one is right?",
        "opt_unit": "{unit} each ({computed} total)", "opt_total": "{stated} total",
        "zero_quantity": "I heard a quantity of zero. Is that right?",
        "zero_price": "I heard a price of zero (₹0). Is that right?",
        "negative_number": "I heard a minus number. Is that right?",
        "huge_quantity": "{quantity} pieces is very large. Is that right?",
        "huge_price": "{unit} per piece is very large. Is that right?",
        "free_price": "You said free. Is the price really zero?",
        "opt_confirm": "Yes, that is right", "opt_edit": "No, I will say it again",
        "second_opinion": "A second check read it differently: {assist}. Is that right?",
        "opt_use_assist": "Yes: {assist}", "opt_keep_rules": "No, my quote is right",
        "buyer_second_opinion": "A second check read the BUYER's message as: {assist}. Is that right?",
        "opt_keep_buyer": "No, keep the app's reading of the buyer",
        "unused_number": "You also said {number}. The quote does not use it. What is {number}?",
        "opt_as_quantity": "{number} is the quantity", "opt_as_price": "₹{number} is the price per piece", "opt_ignore": "Ignore {number}, the quote is right",
    },
    "hi": {
        "total_mismatch": "{unit} प्रति पीस (कुल {computed}) या कुल {stated}? कौन सा सही है?",
        "opt_unit": "{unit} प्रति पीस (कुल {computed})", "opt_total": "कुल {stated}",
        "zero_quantity": "मात्रा शून्य सुनाई दी। क्या यह सही है?",
        "zero_price": "कीमत शून्य (₹0) सुनाई दी। क्या यह सही है?",
        "negative_number": "माइनस संख्या सुनाई दी। क्या यह सही है?",
        "huge_quantity": "{quantity} पीस बहुत ज़्यादा है। क्या यह सही है?",
        "huge_price": "{unit} प्रति पीस बहुत ज़्यादा है। क्या यह सही है?",
        "free_price": "आपने मुफ़्त कहा। क्या कीमत सच में शून्य है?",
        "opt_confirm": "हाँ, सही है", "opt_edit": "नहीं, मैं दोबारा बोलूँगा",
        "second_opinion": "दूसरी जाँच ने अलग पढ़ा: {assist}। क्या यही सही है?",
        "opt_use_assist": "हाँ: {assist}", "opt_keep_rules": "नहीं, मेरा कोटेशन सही है",
        "buyer_second_opinion": "दूसरी जाँच ने खरीदार का संदेश ऐसे पढ़ा: {assist}। क्या यही सही है?",
        "opt_keep_buyer": "नहीं, ऐप ने जो पढ़ा वही सही है",
        "unused_number": "आपने {number} भी कहा। कोटेशन में यह नहीं है। {number} क्या है?",
        "opt_as_quantity": "{number} मात्रा है", "opt_as_price": "₹{number} प्रति पीस दाम है", "opt_ignore": "{number} छोड़ दो, कोटेशन सही है",
    },
    "mr": {
        "total_mismatch": "{unit} प्रत्येकी (एकूण {computed}) की एकूण {stated}? कोणते बरोबर आहे?",
        "opt_unit": "{unit} प्रत्येकी (एकूण {computed})", "opt_total": "एकूण {stated}",
        "zero_quantity": "संख्या शून्य ऐकू आली. हे बरोबर आहे का?",
        "zero_price": "किंमत शून्य (₹0) ऐकू आली. हे बरोबर आहे का?",
        "negative_number": "उणे संख्या ऐकू आली. हे बरोबर आहे का?",
        "huge_quantity": "{quantity} नग खूप जास्त आहेत. हे बरोबर आहे का?",
        "huge_price": "{unit} प्रति नग खूप जास्त आहे. हे बरोबर आहे का?",
        "free_price": "तुम्ही मोफत म्हणालात. किंमत खरंच शून्य आहे का?",
        "opt_confirm": "हो, बरोबर आहे", "opt_edit": "नाही, मी पुन्हा सांगतो",
        "second_opinion": "दुसऱ्या तपासणीने वेगळे वाचले: {assist}. हेच बरोबर आहे का?",
        "opt_use_assist": "हो: {assist}", "opt_keep_rules": "नाही, माझे कोटेशन बरोबर आहे",
        "buyer_second_opinion": "दुसऱ्या तपासणीने खरेदीदाराचा संदेश असा वाचला: {assist}. हेच बरोबर आहे का?",
        "opt_keep_buyer": "नाही, ॲपने वाचलेले बरोबर आहे",
        "unused_number": "तुम्ही {number} पण म्हणालात. कोटेशनमध्ये ते नाही. {number} काय आहे?",
        "opt_as_quantity": "{number} नग आहेत", "opt_as_price": "₹{number} प्रति नग किंमत आहे", "opt_ignore": "{number} सोडा, कोटेशन बरोबर आहे",
    },
    "hr": {
        "total_mismatch": "{unit} एक पीस का (कुल {computed}) या कुल {stated}? कौनसा सही सै?",
        "opt_unit": "{unit} एक पीस का (कुल {computed})", "opt_total": "कुल {stated}",
        "zero_quantity": "गिनती सून्न सुणी। के यो सही सै?",
        "zero_price": "भाव सून्न (₹0) सुण्या। के यो सही सै?",
        "negative_number": "माइनस गिनती सुणी। के यो सही सै?",
        "huge_quantity": "{quantity} पीस घणे ज्यादा सैं। के यो सही सै?",
        "huge_price": "{unit} एक पीस का घणा ज्यादा सै। के यो सही सै?",
        "free_price": "तन्नै फोकट कह्या। के भाव सच्चें सून्न सै?",
        "opt_confirm": "हाँ, सही सै", "opt_edit": "ना, मैं फेर बोल्लूँगा",
        "second_opinion": "दूसरी जाँच नै न्यारा पढ़्या: {assist}। के योए सही सै?",
        "opt_use_assist": "हाँ: {assist}", "opt_keep_rules": "ना, मेरा कोटेशन सही सै",
        "buyer_second_opinion": "दूसरी जाँच नै खरीदार का संदेस न्यूं पढ़्या: {assist}। के योए सही सै?",
        "opt_keep_buyer": "ना, ऐप नै जो पढ़्या वोए सही सै",
        "unused_number": "तन्नै {number} भी कह्या। कोटेशन म्ह यो कोनी। {number} के सै?",
        "opt_as_quantity": "{number} गिनती सै", "opt_as_price": "₹{number} एक पीस का भाव सै", "opt_ignore": "{number} छोड़ दे, कोटेशन सही सै",
    },
    "gu": {
        "total_mismatch": "{unit} દરેકના (કુલ {computed}) કે કુલ {stated}? કયું સાચું છે?",
        "opt_unit": "{unit} દરેકના (કુલ {computed})", "opt_total": "કુલ {stated}",
        "zero_quantity": "જથ્થો શૂન્ય સંભળાયો. શું આ સાચું છે?",
        "zero_price": "ભાવ શૂન્ય (₹0) સંભળાયો. શું આ સાચું છે?",
        "negative_number": "માઇનસ સંખ્યા સંભળાઈ. શું આ સાચું છે?",
        "huge_quantity": "{quantity} પીસ ખૂબ વધારે છે. શું આ સાચું છે?",
        "huge_price": "{unit} દરેકના ખૂબ વધારે છે. શું આ સાચું છે?",
        "free_price": "તમે મફત કહ્યું. શું ભાવ ખરેખર શૂન્ય છે?",
        "opt_confirm": "હા, સાચું છે", "opt_edit": "ના, હું ફરીથી કહીશ",
        "second_opinion": "બીજી તપાસે અલગ વાંચ્યું: {assist}. શું આ જ સાચું છે?",
        "opt_use_assist": "હા: {assist}", "opt_keep_rules": "ના, મારું ક્વોટેશન સાચું છે",
        "buyer_second_opinion": "બીજી તપાસે ખરીદનારનો સંદેશ આમ વાંચ્યો: {assist}. શું આ જ સાચું છે?",
        "opt_keep_buyer": "ના, ઍપે વાંચ્યું તે જ સાચું છે",
        "unused_number": "તમે {number} પણ કહ્યું. ક્વોટેશનમાં તે નથી. {number} શું છે?",
        "opt_as_quantity": "{number} જથ્થો છે", "opt_as_price": "₹{number} દરેકનો ભાવ છે", "opt_ignore": "{number} છોડો, ક્વોટેશન સાચું છે",
    },
}


def pack(lang: str) -> Dict[str, str]:
    return PACKS.get(lang) or PACKS["hi"]


def _facts(check: Dict[str, Any]) -> Dict[str, str]:
    sym = check.get("symbol") or "₹"
    out = {"quantity": check.get("quantity", ""), "number": check.get("number", ""), "assist": check.get("assist", "")}
    for key in ("unit_price", "computed_total", "stated_total"):
        value = dec(check.get(key))
        if value is not None:
            out[{"unit_price": "unit", "computed_total": "computed", "stated_total": "stated"}[key]] = money(value, sym)
    return out


def build_choice(entities: Optional[Dict[str, Any]], lang: str = "hi") -> Optional[Dict[str, Any]]:
    """The forced choice for the pending check (None when nothing is pending): two labelled answers, like "per piece or total?"."""
    check = (entities or {}).get("sanity_check")
    if not check or not check.get("needs_confirm"):
        return None
    kind = check["kind"]
    facts = _facts(check)
    p, en = pack(lang), PACKS["en"]
    if kind in ("second_opinion", "buyer_second_opinion"):
        en_facts = {**facts, "assist": check.get("assist_en") or facts["assist"]}
        keep = "opt_keep_buyer" if kind == "buyer_second_opinion" else "opt_keep_rules"
        options = [
            {"value": "use_assist", "label": p["opt_use_assist"].format(**facts), "label_en": en["opt_use_assist"].format(**en_facts)},
            {"value": "keep_rules", "label": p[keep], "label_en": en[keep]},
        ]
    elif kind == "unused_number":
        role = "as_quantity" if check.get("role") == "quantity" else "as_price"
        options = [
            {"value": role, "label": p[f"opt_{role}"].format(**facts), "label_en": en[f"opt_{role}"].format(**facts)},
            {"value": "ignore", "label": p["opt_ignore"].format(**facts), "label_en": en["opt_ignore"].format(**facts)},
        ]
    elif kind == "total_mismatch":
        options = [
            {"value": "unit", "label": p["opt_unit"].format(**facts), "label_en": en["opt_unit"].format(**facts)},
            {"value": "total", "label": p["opt_total"].format(**facts), "label_en": en["opt_total"].format(**facts)},
        ]
    else:
        options = [
            {"value": "confirm", "label": p["opt_confirm"], "label_en": en["opt_confirm"]},
            {"value": "edit", "label": p["opt_edit"], "label_en": en["opt_edit"]},
        ]
    heard = dec(check.get("unit_price") or check.get("quantity") or check.get("number")) or Decimal(0)
    twin = dec(check.get("stated_total")) or Decimal(0)
    choice = {
        "term": "sanity",
        "kind": "sanity",
        "sanity_kind": kind,
        "heard_value": int(heard) if heard == heard.to_integral_value() else plain(heard),     # exact text, never a float
        "twin_value": int(twin) if twin == twin.to_integral_value() else plain(twin),
        "spoken_question": p[kind].format(**facts),
        "question_en": en[kind].format(**({**facts, "assist": check.get("assist_en") or facts.get("assist", "")})),
        "options": options,
    }
    if kind in ("second_opinion", "buyer_second_opinion"):
        choice["canonical_text"] = check.get("canonical_text")   # "use_assist" re-drafts / re-reads from these words, through every check
    if kind == "buyer_second_opinion":
        choice["buyer_message"] = check.get("message")           # "keep_rules" re-reads the buyer's own words (the model not asked)
    return choice


def spoken_question(entities: Optional[Dict[str, Any]], lang: str = "hi") -> str:
    choice = build_choice(entities, lang)
    return choice["spoken_question"] if choice else ""


def apply_answer(entities: Optional[Dict[str, Any]], option: Optional[str]) -> Dict[str, Any]:
    """The entities after the artisan answered the pending check. "edit" changes nothing (the question stays open)."""
    updated = dict(entities or {})
    check = updated.get("sanity_check") or {}
    kind = check.get("kind")
    choice = str(option or "").lower()
    if not kind or choice == "edit":
        return updated
    sym = str(updated.get("currency_symbol") or "₹").strip() or "₹"
    if kind == "total_mismatch":
        if choice == "total":
            updated["price"] = f"{sym}{check['stated_total']}"
            updated["price_scope"], updated["price_basis_cue"] = "total", "total"
        elif choice == "unit":
            updated["price"] = f"{sym}{check['unit_price']}"
            updated["price_scope"], updated["price_basis_cue"] = "unit", "unit"
        else:
            return updated
        updated["price_basis_confirmed"], updated["needs_price_basis"] = True, False
        updated["stated_unit_price"] = updated["stated_total"] = None
    elif kind == "buyer_second_opinion":
        if choice != "keep_rules":      # "use_assist" is a new reading of the buyer from the suggestion's words (the client re-reads)
            return updated
        updated["buyer_second_opinion"] = None
    elif kind == "second_opinion":
        if choice != "keep_rules":      # "use_assist" is a new draft from the suggestion's words (the client re-drafts)
            return updated
        updated["second_opinion"] = None
    elif kind == "unused_number":
        number = check.get("number")
        if choice == "as_quantity":
            old_qty = str(updated.get("quantity") or "")
            unit = old_qty.split(" ", 1)[1] if " " in old_qty else "pieces"
            singular = {"pieces": "piece", "sarees": "saree", "units": "unit", "sets": "set", "meters": "meter", "yards": "yard"}
            plural = {v: k for k, v in singular.items()}
            unit = plural.get(unit, unit) if str(number) != "1" else singular.get(unit, unit)
            updated["quantity"] = f"{number} {unit}"
        elif choice == "as_price":
            updated["price"] = f"{sym}{number}"
            updated["price_scope"], updated["price_basis_cue"] = "unit", "unit"
            updated["price_basis_confirmed"], updated["needs_price_basis"] = True, False
        elif choice != "ignore":
            return updated
        updated["unused_numbers"] = []
    elif choice != "confirm":
        return updated
    updated["sanity_confirmed"] = list(dict.fromkeys(list(updated.get("sanity_confirmed") or []) + [kind]))
    return updated
