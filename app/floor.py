"""Floor price guard (J2).

The artisan can say "never below 650" / "650 se kam nahi" (or type it in My Shop). The floor is stored
per device and product. Whenever a drafted reply, an edit, or an accepted counter-offer would quote a
unit price UNDER that floor, the app speaks a warning in the artisan's language and will not unlock
sending until they explicitly confirm or change the price.

This module is pure (no database, no engine import): parsing the spoken command, picking the floor
that applies to a product, deciding whether a price is under it, and the 9-language strings.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

ALL_PRODUCTS = "*"  # a floor that applies to every product without a more specific floor
MAX_FLOOR = 10_000_000.0

# ---------------------------------------------------------------------------------------------
# Spoken / typed command: "never below 650", "650 se kam nahi", "650 से कम नहीं", ...
# ---------------------------------------------------------------------------------------------
_NUM = r"(\d[\d,]*(?:\.\d+)?)(?!\d)"
_CUR_BEFORE = r"(?:₹|rs\.?|inr|\$|usd)?\s*"
_CUR_AFTER = (
    r"(?:\s*(?:rupees?|rupaye|rupay|rupaiye|rs\.?|inr|रुपये|रुपए|रुपया|रु\.?|रू\.?|₹|dollars?|usd|\$|"
    r"ડોલર|રૂપિયા|રૂ\.?))?"
)
_PRICE_WORD = (
    r"(?:price|rate|bhav|bhaav|bhaw|daam|dam|kimat|kimmat|भाव|दाम|कीमत|किंमत|दर|रेट|प्राइस|ભાવ|કિંમત|દર|રેટ|પ્રાઇસ)"
)
_THAN = r"(?:se|से|तै|तैं|peksha|pexa|पेक्षा|पेक्शा|पासून|च्या|thi|karta|karata|થી|કરતાં|કરતા|than)"
_LESS = (
    r"(?:kam|kum|कम|कमी|kami|neeche|niche|नीचे|खाली|khali|ochh[uioa]{1,2}|ઓછ[ુીો]ં?|ઓછા|નીચે|"
    r"less|lower|below|under)"
)
_NOT = r"(?:nahi|nahin|nahee|नहीं|नही|नइ|mat|मत|nako|नको|naahi|नाही|નહીં|નહિ|નથી|never|not|na|ना|no)"
_IN = r"(?:mein|me|में|मैं|मध्ये|माँ|मां)"
_END = r"(?![A-Za-z])"  # \b is unreliable after Indic combining marks
_NOT_QTY = (
    r"(?!\s*(?:pieces?|pcs?|pc|units?|sarees?|stoles?|dupatt(?:as?|e|aa|ey)|shawls?|shaals?|kurt(?:as?|e|is?|ies)|स्टोल|दुपट्ट[ाे]|शॉल|शाल|कुर्त[ाेी]|saris?|nos?|kgs?|kg|meters?|metres?|yards?|dozens?|"
    r"पीस|नग|साड़ी|साडी|साड्या|साडया|મીટર|પીસ|નંગ|સાડી)(?![A-Za-z]))"
)

_NUM_FIRST = re.compile(
    rf"(?<![A-Za-z0-9]){_CUR_BEFORE}{_NUM}{_CUR_AFTER}\s*{_THAN}\s*{_LESS}\s*(?:{_PRICE_WORD}\s*)?"
    rf"(?:{_IN}\s*)?(?:(?:bechna|dena|देना|बेचना|देणे|विकणे|વેચવું|આપવું)\s*)?{_NOT}{_END}",
    re.IGNORECASE,
)
_EN_BEFORE = re.compile(
    rf"(?:never|not|no|nothing|don'?t|do\s+not|can'?t|cannot|won'?t|will\s+not)\s+"
    rf"(?:(?:go|sell|accept|quote|give|drop|come|offer)\s+)*(?:for\s+)?"
    rf"(?:below|under|beneath|less\s+than|lower\s+than)\s+(?:the\s+)?{_CUR_BEFORE}{_NUM}{_NOT_QTY}",
    re.IGNORECASE,
)
_AT_LEAST_MONEY = re.compile(
    rf"at\s+least\s+(?:(?:₹|rs\.?|\$)\s*{_NUM}|{_NUM}\s*(?:rupees?|rs\.?|dollars?|usd)){_END}", re.IGNORECASE
)
_LABELLED = re.compile(
    rf"(?:(?:price\s+)?floor|bottom|lowest|minimum|min|least|न्यूनतम|किमान|सबसे\s*कम|कम\s*से\s*कम|"
    rf"kam\s*se\s*kam|sabse\s*kam|nyunatam|ઓછામાં\s*ઓછ[ુોી]|સૌથી\s*ઓછ[ુોી])\s*"
    rf"(?:selling\s+)?(?:{_PRICE_WORD}\s*)(?:is|hai|है|आहे|છે|ho|=|:|-)?\s*{_CUR_BEFORE}{_NUM}{_NOT_QTY}",
    re.IGNORECASE,
)
_PRICE_FLOOR = re.compile(
    rf"(?:price\s+)?floor(?:\s+price|\s+rate)?\s*(?:is|hai|है|=|:|-)?\s*{_CUR_BEFORE}{_NUM}{_NOT_QTY}", re.IGNORECASE
)
_NUM_IS_FLOOR = re.compile(
    rf"{_CUR_BEFORE}{_NUM}{_CUR_AFTER}\s*(?:is\s+)?(?:my\s+|the\s+|our\s+)?"
    rf"(?:floor|lowest|minimum\s+(?:price|rate)|bottom\s+price|rock\s+bottom){_END}",
    re.IGNORECASE,
)
_PATTERNS = (_NUM_FIRST, _EN_BEFORE, _AT_LEAST_MONEY, _LABELLED, _PRICE_FLOOR, _NUM_IS_FLOOR)
_USD_HINT = re.compile(r"\$|\busd\b|dollars?|ડોલર", re.IGNORECASE)


def parse_floor_command(text: str) -> Optional[Dict[str, Any]]:
    """Find a floor-price command in already number-normalised text (None when there is none).

    Returns {"amount", "currency", "span": (start, end)}. A bare quantity rule ("minimum order 50
    pieces", "कम से कम 50 पीस") is NOT a floor: a floor needs "se kam nahi" wording or a price word.
    """
    if not text:
        return None
    best: Optional[Tuple[int, re.Match]] = None
    for pattern in _PATTERNS:
        m = pattern.search(text)
        if m and (best is None or m.start() < best[0]):
            best = (m.start(), m)
    if not best:
        return None
    m = best[1]
    amount_text = next((g for g in m.groups() if g and re.match(r"\d", g)), None)
    if not amount_text:
        return None
    try:
        amount = float(amount_text.replace(",", ""))
    except ValueError:
        return None
    if not (0 < amount <= MAX_FLOOR):
        return None
    return {
        "amount": amount,
        "currency": "USD" if _USD_HINT.search(m.group(0)) else "INR",
        "span": (m.start(), m.end()),
    }


def strip_floor_command(text: str) -> Tuple[Optional[Dict[str, Any]], str]:
    """(command, rest): the text with the floor command cut out, so the rest can be parsed as a normal quote."""
    cmd = parse_floor_command(text)
    if not cmd:
        return None, text
    start, end = cmd["span"]
    rest = f"{text[:start]} {text[end:]}"
    rest = re.sub(r"\s+", " ", rest).strip(" ,;.-–—।")
    rest = re.sub(r"^(?:and|aur|और|ani|आणि|ane|અને)\s+|\s+(?:and|aur|और|ani|आणि|ane|અને)$", "", rest, flags=re.IGNORECASE)
    return cmd, rest.strip()


# ---------------------------------------------------------------------------------------------
# Which floor applies, and is a price under it?
# ---------------------------------------------------------------------------------------------
def norm_product(product: Optional[str]) -> str:
    p = re.sub(r"\s+", " ", str(product or "").strip().lower())
    return ALL_PRODUCTS if p in ("", "*", "all", "handcrafted order") else p


def _applies(floor_product: str, product: str) -> bool:
    if floor_product == ALL_PRODUCTS:
        return True
    if product == ALL_PRODUCTS:
        return False
    return floor_product == product or f" {floor_product} " in f" {product} " or f" {product} " in f" {floor_product} "


def floor_for(floors: Optional[List[Dict[str, Any]]], product: Optional[str], currency: str) -> Optional[Dict[str, Any]]:
    """The most specific floor (exact/longer product match beats the all-products floor) in this currency."""
    prod = norm_product(product)
    candidates = [
        f for f in (floors or [])
        if str(f.get("currency") or "INR").upper() == currency.upper()
        and float(f.get("amount") or 0) > 0
        and _applies(norm_product(f.get("product")), prod)
    ]
    if not candidates:
        return None
    return max(candidates, key=lambda f: (norm_product(f.get("product")) != ALL_PRODUCTS, len(norm_product(f.get("product")))))


def evaluate_floor(
    floors: Optional[List[Dict[str, Any]]],
    product: Optional[str],
    currency: str,
    unit_price: Optional[float],
    confirmed_price: Optional[float] = None,
) -> Optional[Dict[str, Any]]:
    """None when there is no floor or the price is at/above it, otherwise the facts for the warning."""
    if unit_price is None or unit_price <= 0:
        return None
    f = floor_for(floors, product, currency)
    if not f:
        return None
    floor_amount = float(f["amount"])
    if unit_price + 1e-9 >= floor_amount:
        return None
    price = round(float(unit_price), 2)
    confirmed = confirmed_price is not None and abs(float(confirmed_price) - price) < 0.005
    return {
        "below": True,
        "price": price,
        "floor": floor_amount,
        "currency": currency.upper(),
        "product": norm_product(f.get("product")),
        "source": f.get("source") or "voice",
        "needs_confirm": not confirmed,
        "confirmed": confirmed,
    }


# ---------------------------------------------------------------------------------------------
# Strings (all 9 app languages). Needs native review: see CHANGES.md.
#   warn / ask are spoken; opt_* are the two tap/say answers; saved confirms a new floor.
# ---------------------------------------------------------------------------------------------
FLOOR_PACKS: Dict[str, Dict[str, str]] = {
    "hi": {
        "warn": "सावधान! {price} आपके तय किए न्यूनतम भाव {floor} से कम है।",
        "ask": "क्या फिर भी इसी भाव पर देना है? हाँ या नहीं बोलिए।",
        "opt_override": "हाँ, {price} में ही दूँगा",
        "opt_edit": "नहीं, भाव बदलूँगा",
        "saved": "ठीक है, {product} का भाव {floor} से कम नहीं बताऊँगा।",
        "all": "सभी माल",
    },
    "mr": {
        "warn": "सावधान! {price} हा तुम्ही ठरवलेल्या किमान भाव {floor} पेक्षा कमी आहे.",
        "ask": "तरीही याच भावाने द्यायचे आहे का? होय किंवा नाही म्हणा.",
        "opt_override": "होय, {price} मध्येच देईन",
        "opt_edit": "नाही, भाव बदलेन",
        "saved": "ठीक आहे, {product} चा भाव {floor} पेक्षा कमी सांगणार नाही.",
        "all": "सर्व माल",
    },
    "hr": {
        "warn": "सावधान! {price} तेरे तय करे न्यूनतम भाव {floor} तै कम सै।",
        "ask": "के फेर भी इसे भाव पै देणा सै? हाँ या ना बोल।",
        "opt_override": "हाँ, {price} में ए दे दूँगा",
        "opt_edit": "ना, भाव बदलूँगा",
        "saved": "ठीक सै, {product} का भाव {floor} तै कम ना बताऊँगा।",
        "all": "सारा माल",
    },
    "gu": {
        "warn": "સાવધાન! {price} તમે નક્કી કરેલા ઓછામાં ઓછા ભાવ {floor} કરતાં ઓછો છે.",
        "ask": "શું તો પણ આ જ ભાવે આપવો છે? હા કે ના કહો.",
        "opt_override": "હા, {price}માં જ આપીશ",
        "opt_edit": "ના, ભાવ બદલીશ",
        "saved": "ઠીક છે, {product}નો ભાવ {floor} કરતાં ઓછો નહીં કહું.",
        "all": "બધો માલ",
    },
    "ta": {
        "warn": "எச்சரிக்கை! {price} நீங்கள் நிர்ணயித்த குறைந்தபட்ச விலை {floor}-ஐ விடக் குறைவு.",
        "ask": "இருந்தாலும் இந்த விலைக்கே கொடுக்கவா? ஆம் அல்லது இல்லை என்று சொல்லுங்கள்.",
        "opt_override": "ஆம், {price}-க்கே கொடுப்பேன்",
        "opt_edit": "இல்லை, விலையை மாற்றுவேன்",
        "saved": "சரி, {product} விலையை {floor}-க்குக் குறைவாகச் சொல்ல மாட்டேன்.",
        "all": "எல்லாப் பொருட்களும்",
    },
    "te": {
        "warn": "జాగ్రత్త! {price} మీరు నిర్ణయించిన కనీస ధర {floor} కంటే తక్కువ.",
        "ask": "అయినా ఇదే ధరకు ఇవ్వాలా? అవును లేదా కాదు అని చెప్పండి.",
        "opt_override": "అవును, {price}కే ఇస్తాను",
        "opt_edit": "కాదు, ధర మారుస్తాను",
        "saved": "సరే, {product} ధరను {floor} కంటే తక్కువగా చెప్పను.",
        "all": "అన్ని వస్తువులు",
    },
    "bn": {
        "warn": "সাবধান! {price} আপনার ঠিক করা সর্বনিম্ন দাম {floor}-এর চেয়ে কম।",
        "ask": "তবুও কি এই দামেই দেবেন? হ্যাঁ বা না বলুন।",
        "opt_override": "হ্যাঁ, {price}-এই দেব",
        "opt_edit": "না, দাম বদলাব",
        "saved": "ঠিক আছে, {product}-এর দাম {floor}-এর কম বলব না।",
        "all": "সব পণ্য",
    },
    "kn": {
        "warn": "ಎಚ್ಚರಿಕೆ! {price} ನೀವು ನಿಗದಿಪಡಿಸಿದ ಕನಿಷ್ಠ ಬೆಲೆ {floor}ಕ್ಕಿಂತ ಕಡಿಮೆ.",
        "ask": "ಆದರೂ ಇದೇ ಬೆಲೆಗೆ ಕೊಡಬೇಕೇ? ಹೌದು ಅಥವಾ ಇಲ್ಲ ಎನ್ನಿ.",
        "opt_override": "ಹೌದು, {price}ಕ್ಕೇ ಕೊಡುತ್ತೇನೆ",
        "opt_edit": "ಇಲ್ಲ, ಬೆಲೆ ಬದಲಾಯಿಸುತ್ತೇನೆ",
        "saved": "ಸರಿ, {product} ಬೆಲೆಯನ್ನು {floor}ಕ್ಕಿಂತ ಕಡಿಮೆ ಹೇಳುವುದಿಲ್ಲ.",
        "all": "ಎಲ್ಲಾ ವಸ್ತುಗಳು",
    },
    "ml": {
        "warn": "ശ്രദ്ധിക്കൂ! {price} നിങ്ങൾ നിശ്ചയിച്ച കുറഞ്ഞ വില {floor}-നേക്കാൾ കുറവാണ്.",
        "ask": "എന്നാലും ഇതേ വിലയ്ക്ക് കൊടുക്കണോ? അതെ അല്ലെങ്കിൽ ഇല്ല എന്ന് പറയൂ.",
        "opt_override": "അതെ, {price}-ന് തന്നെ കൊടുക്കും",
        "opt_edit": "ഇല്ല, വില മാറ്റും",
        "saved": "ശരി, {product}-ന്റെ വില {floor}-ൽ കുറച്ച് പറയില്ല.",
        "all": "എല്ലാ സാധനങ്ങളും",
    },
}


def floor_pack(lang: str) -> Dict[str, str]:
    return FLOOR_PACKS.get(lang) or FLOOR_PACKS["hi"]


def money_text(symbol: str, amount: float) -> str:
    """₹1,500 / ₹13,333.33 / $12 (Indian grouping for rupees)."""
    value = round(float(amount), 2)
    whole = f"{int(value):d}" if value == int(value) else f"{value:.2f}"
    head, _, tail = whole.partition(".")
    if symbol == "₹" and len(head) > 3:
        body, last3 = head[:-3], head[-3:]
        groups: List[str] = []
        while len(body) > 2:
            groups.insert(0, body[-2:])
            body = body[:-2]
        if body:
            groups.insert(0, body)
        head = ",".join(groups + [last3])
    elif len(head) > 3:
        head = f"{int(head):,}"
    return f"{symbol}{head}{'.' + tail if tail else ''}"


def english_warning(check: Dict[str, Any], symbol: str, derived_note: str = "") -> str:
    where = "all products" if check["product"] == ALL_PRODUCTS else check["product"]
    price, floor = money_text(symbol, check["price"]), money_text(symbol, check["floor"])
    if check.get("confirmed"):
        return f"Selling below your floor: {price} per piece{derived_note} is under the {floor} minimum you set for {where}. You confirmed this."
    return (
        f"Below your floor price: {price} per piece{derived_note} is under the {floor} minimum you set for {where}. "
        "Confirm it, or change the price, before sending."
    )
