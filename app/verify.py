"""Deterministic three-way term verification across spoken input, English draft, and native read-back."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

from app.basis import one_ka_spans, strip_app_derived, unit_rate_reference_spans
from app.deadlines import find_deadline
from app.engine import _LETTER_AFTER, _LETTER_BEFORE, _ONE_KA_PRICE_RE, _overlaps, _preprocess_transcript
from app.languages import DEFAULT_LANG, NATIVE_DIGIT_TRANS, SUPPORTED_LANGS

# Extra colloquial spellings beyond engine.py defaults
_EXTRA_NUM_REPLACEMENTS: Tuple[Tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bpachaas\b", re.I), "pachas"),
    (re.compile(r"\bpandra\b|\bpandhra\b", re.I), "pandrah"),
    (re.compile(r"\bhazaar\b|\bhajaar\b", re.I), "hajar"),
    (re.compile(r"\blaakh\b|\blaakhs\b", re.I), "lakh"),
    (re.compile(r"\b(?:kori|kaudi)\b", re.I), "kodi"),
    (re.compile(r"\bdozens?\b", re.I), "darjan"),
)

_TOTAL_CLAUSE_RE = re.compile(
    r"(?:"
    r"estimated\s+order\s+total\s*:[^\n•]*"
    r"|total\s+order\s+price\s*:[^\n•]*"
    r"|order\s+total\s*:[^\n•]*"
    r"|कुल\s+ऑर्डर\s+कीमत[^।\n.]*"
    r"|एकूण\s+ऑर्डर\s+रक्कम[^।\n.]*"
    r"|कुल\s+रकम[^।\n.]*"
    r"|કુલ\s+ઓર્ડર\s+કિંમત[^।\n.]*"
    r"|மொத்த\s+ஆர்டர்\s+தொகை[^।\n.]*"
    r"|మొత్తం\s+ఆర్డర్\s+ధర[^।\n.]*"
    r"|মোট\s+অর্ডার\s+মূল্য[^।\n.]*"
    r"|ಒಟ್ಟು\s+ಆರ್ಡರ್\s+ಬೆಲೆ[^।\n.]*"
    r"|ആകെ\s+ഓർഡർ\s+തുക[^।\n.]*"
    r")",
    re.I,
)

_UNIT_MAP: Dict[str, str] = {
    "पीस": "piece", "पीसेस": "piece", "पीसेज": "piece", "नग": "piece",
    "પીસ": "piece", "નંગ": "piece",
    "பீஸ்": "piece", "பீஸ்கள்": "piece",
    "పీస్": "piece", "పీసులు": "piece",
    "পিস": "piece", "ಪೀಸ್": "piece", "പീസ്": "piece",
    "piece": "piece", "pieces": "piece", "pc": "piece", "pcs": "piece", "unit": "piece", "units": "piece",
    "साड़ी": "saree", "साड़ियाँ": "saree", "साड़ियां": "saree", "साड़ियों": "saree",
    "साडी": "saree", "साड्या": "saree",
    "સાડી": "saree", "સાડીઓ": "saree",
    "சேலை": "saree", "சேலைகள்": "saree",
    "చీర": "saree", "చీరలు": "saree",
    "শাড়ি": "saree", "ಸೀರೆ": "saree", "ಸೀರೆಗಳು": "saree", "സാരി": "saree", "സാരികൾ": "saree",
    "saree": "saree", "sarees": "saree",
    "मीटर": "meter", "મીટર": "meter", "meter": "meter", "meters": "meter", "metre": "meter", "metres": "meter",
    "सेट": "set", "સેટ": "set", "set": "set", "sets": "set",
    "किलो": "kg", "કિલો": "kg", "kg": "kg",
    "गज": "yard", "ગજ": "yard", "yard": "yard", "yards": "yard",
    "export carton": "export carton", "export cartons": "export carton",
    "fabric bolt": "fabric bolt", "fabric bolts": "fabric bolt",
}

# Native-script mismatch speech warnings (strictly zero Latin letters)
_MISMATCH_TERM_NAMES: Dict[str, Dict[str, str]] = {
    "hi": {"quantity": "मात्रा", "price": "कीमत", "currency": "मुद्रा", "lead_time": "समय", "deadline": "तारीख"},
    "mr": {"quantity": "संख्या", "price": "किंमत", "currency": "चलन", "lead_time": "वेळ", "deadline": "तारीख"},
    "hr": {"quantity": "गिनती", "price": "भाव", "currency": "मुद्रा", "lead_time": "टेम", "deadline": "तारीख"},
    "gu": {"quantity": "જથ્થો", "price": "ભાવ", "currency": "ચલણ", "lead_time": "સમય", "deadline": "તારીખ"},
    "ta": {"quantity": "எண்ணிக்கை", "price": "விலை", "currency": "நாணயம்", "lead_time": "நேரம்", "deadline": "தேதி"},
    "te": {"quantity": "పరిమాణం", "price": "ధర", "currency": "కరెన్సీ", "lead_time": "సమయం", "deadline": "తేదీ"},
    "bn": {"quantity": "পরিমাণ", "price": "দাম", "currency": "মুদ্রা", "lead_time": "সময়", "deadline": "তারিখ"},
    "kn": {"quantity": "ಪ್ರಮಾಣ", "price": "ಬೆಲೆ", "currency": "ಕರೆನ್ಸಿ", "lead_time": "ಸಮಯ", "deadline": "ದಿನಾಂಕ"},
    "ml": {"quantity": "അളവ്", "price": "വില", "currency": "കറൻസി", "lead_time": "സമയം", "deadline": "തീയതി"},
}

_MISMATCH_SPEECH_TEMPLATES: Dict[str, str] = {
    "hi": "सावधान! {terms} मेल नहीं खा रहे हैं। कृपया दोबारा बोलें।",
    "mr": "सावधान! {terms} जुळत नाहीत. कृपया पुन्हा बोला.",
    "hr": "सावधान! {terms} मेल कोनी खांदे। कृपया फेर तै बोलो।",
    "gu": "સાવધાન! {terms} મળતા નથી. મહેરબાની કરીને ફરીથી બોલો.",
    "ta": "கவனம்! {terms} பொருந்தவில்லை. தயவுசெய்து மீண்டும் சொல்லுங்கள்.",
    "te": "జాగ్రత్త! {terms} సరిపోలడం లేదు. దయచేసి మళ్లీ చెప్పండి.",
    "bn": "সাবধান! {terms} মিলছে না। অনুগ্রহ করে আবার বলুন।",
    "kn": "ಎಚ್ಚರಿಕೆ! {terms} ಹೊಂದಿಕೆಯಾಗುತ್ತಿಲ್ಲ. ದಯವಿಟ್ಟು ಮತ್ತೆ ಹೇಳಿ.",
    "ml": "ശ്രദ്ധിക്കുക! {terms} പൊരുത്തപ്പെടുന്നില്ല. ദയവായി വീണ്ടും പറയുക.",
}


def _num_val(raw: str) -> int | float:
    val = float(raw)
    return int(val) if val.is_integer() else round(val, 4)


def _fmt_num(val: Optional[int | float]) -> str:
    if val is None:
        return "—"
    if isinstance(val, float) and val.is_integer():
        return str(int(val))
    return f"{val:g}" if isinstance(val, float) else str(val)


def _norm_lang(lang: Optional[str]) -> str:
    code = (lang or "").strip().lower()
    return code if code in SUPPORTED_LANGS else DEFAULT_LANG


def _preprocess_for_verification(text: str) -> str:
    cleaned = (text or "").translate(NATIVE_DIGIT_TRANS)
    cleaned = re.sub(r"(?<=\d),(?=\d)", "", cleaned)
    cleaned = re.sub(r"(?<=\d)/-(?=\s|$|[.,!?;:।])", "", cleaned)
    cleaned = re.sub(
        r"(?<=\d)-(?=(?:weeks?|wks?|days?|months?|pcs|pieces?|units?|sarees?|stoles?|dupatt(?:as?|e|aa|ey)|shawls?|shaals?|kurt(?:as?|e|is?|ies)|स्टोल|दुपट्ट[ाे]|शॉल|शाल|कुर्त[ाेी]|meters?|sets?|"
        r"hafte|hafta|din|mahine|हफ्ते|हफ़्ते|दिन|पीस|साड़ी)\b)",
        " ",
        cleaned,
        flags=re.I,
    )
    for pat, repl in _EXTRA_NUM_REPLACEMENTS:
        cleaned = pat.sub(repl, cleaned)
    processed, _ = _preprocess_transcript(cleaned)
    return processed


# stoles, dupattas, shawls and kurtas are counted in pieces, as in the engine
_GARMENT_UNIT = r"stoles?|dupatt(?:as?|e|aa|ey)|shawls?|shaals?|kurt(?:as?|e|is?|ies)|स्टोल|दुपट्ट[ाे]|शॉल|शाल|कुर्त[ाेी]"


def _canon_unit(raw: str) -> str:
    low = re.sub(r"\s+", " ", (raw or "").strip().lower())
    if low in _UNIT_MAP:
        return _UNIT_MAP[low]
    if low.startswith("पीस") or low == "नंग":
        return "piece"
    if low.startswith("साड") or low.startswith("સાડી"):
        return "saree"
    if re.fullmatch(_GARMENT_UNIT, low):
        return "piece"
    return low.rstrip("s") or "piece"


def _extract_prices_from_segment(
    lower: str, excluded_spans: List[Tuple[int, int]]
) -> List[Dict[str, Any]]:
    prices: List[Dict[str, Any]] = []
    seen_spans: List[Tuple[int, int]] = []

    currency_patterns = [
        (
            "USD",
            re.compile(
                rf"(?:\$\s*(\d+(?:\.\d+)?)|{_LETTER_BEFORE}usd\s*\.?\s*(\d+(?:\.\d+)?)|"
                rf"(\d+(?:\.\d+)?)\s*(?:डॉलर[्सलामध्येचाचीचे]*|डालर[ला]*|ડૉલર|ડોલર|"
                rf"டாலர்|డాలర్లు|ডলার|ಡಾಲರ್|ഡോളർ|dollars?|usd){_LETTER_AFTER})",
                re.I,
            ),
        ),
        (
            "EUR",
            re.compile(
                rf"(?:€\s*(\d+(?:\.\d+)?)|{_LETTER_BEFORE}eur\s*\.?\s*(\d+(?:\.\d+)?)|"
                rf"(\d+(?:\.\d+)?)\s*(?:यूरो|युरो|યુરો|euros?|eur){_LETTER_AFTER})",
                re.I,
            ),
        ),
        (
            "GBP",
            re.compile(
                rf"(?:£\s*(\d+(?:\.\d+)?)|{_LETTER_BEFORE}gbp\s*\.?\s*(\d+(?:\.\d+)?)|"
                rf"(\d+(?:\.\d+)?)\s*(?:पाउंड|પાઉન્ડ|pounds?|gbp){_LETTER_AFTER})",
                re.I,
            ),
        ),
        (
            "INR",
            re.compile(
                rf"(?:₹\s*(\d+(?:\.\d+)?)|{_LETTER_BEFORE}(?:rs\.?|inr|रु\.?|રૂ\.?)\s*(\d+(?:\.\d+)?)|"
                rf"(\d+(?:\.\d+)?)\s*(?:रुपय[ेएािों]*|रूपय[ेएािों]*|रुपया[ंच्तलमां]*|रुपि[याये]*|रु\.?|"
                rf"રૂપિ[યાયેનાનીનુંમાં]*|રૂ\.?|ரூபாய்|రూపాయలు|টাকা|ರೂಪಾಯಿ|രൂപ|rupees?|rupaye|rs\.?|inr){_LETTER_AFTER})",
                re.I,
            ),
        ),
    ]

    matches: List[Tuple[int, int, float | int, str]] = []
    for cur, pat in currency_patterns:
        for m in pat.finditer(lower):
            if _overlaps(m.span(), excluded_spans) or _overlaps(m.span(), seen_spans):
                continue
            raw_num = next((g for g in m.groups() if g is not None), None)
            if raw_num is None:
                continue
            matches.append((m.start(), m.end(), _num_val(raw_num), cur))
            seen_spans.append(m.span())

    matches.sort(key=lambda item: item[0])
    for start, end, val, cur in matches:
        excluded_spans.append((start, end))
        prices.append({"value": val, "currency": cur})

    if prices:
        return prices

    kw_before = re.search(
        rf"{_LETTER_BEFORE}(?:रेट|rate|कीमत|किमत|किंमत|दाम|दर|price|cost|भाव|प्राइस|કિંમત|રેટ)"
        rf"\s*(?:है|सै|आहे|is|of|:|₹|rs\.?)?\s*(\d+(?:\.\d+)?)"
        rf"(?!\.\d|\s*(?:पीस|पीसेस|नग|साड़ी|साड़ियाँ|साड़ियां|साडी|साड्या|मीटर|सेट|हफ्ते|हफ़्ते|हफ्ता|हप्ते|आठवडा|आठवडे|दिन|दिवस|महीने|महीना|"
        rf"pieces?|pcs?|units?|sarees?|stoles?|dupatt(?:as?|e|aa|ey)|shawls?|shaals?|kurt(?:as?|e|is?|ies)|स्टोल|दुपट्ट[ाे]|शॉल|शाल|कुर्त[ाेी]|meters?|metres?|sets?|kg|weeks?|days?|months?){_LETTER_AFTER})",
        lower,
    )
    if kw_before and not _overlaps(kw_before.span(1), excluded_spans):
        excluded_spans.append(kw_before.span())
        prices.append({"value": _num_val(kw_before.group(1)), "currency": "INR"})
        return prices

    kw_after = re.search(
        rf"(\d+(?:\.\d+)?)\s*(?:रेट|rate|कीमत|किमत|किंमत|दाम|दर|price|cost|भाव|प्राइस|કિંમત|રેટ){_LETTER_AFTER}",
        lower,
    )
    if kw_after and not _overlaps(kw_after.span(1), excluded_spans):
        excluded_spans.append(kw_after.span())
        prices.append({"value": _num_val(kw_after.group(1)), "currency": "INR"})
        return prices

    at_or_each = re.search(
        rf"(?:@\s*(\d+(?:\.\d+)?)|(\d+(?:\.\d+)?)\s*(?:per\s+(?:piece|pc|unit|saree)|each){_LETTER_AFTER})",
        lower,
    )
    if at_or_each and not _overlaps(at_or_each.span(), excluded_spans):
        raw_num = next(g for g in at_or_each.groups() if g is not None)
        excluded_spans.append(at_or_each.span())
        prices.append({"value": _num_val(raw_num), "currency": "INR"})
        return prices

    connector = re.search(
        rf"(\d+(?:\.\d+)?)\s*(?:का|की|के|में|म|च्या|चा|ची|चे|ला|मध्ये|वाला|वाली|वाले|ના|ની|નું|માં|ka|ki|ke|mein|me|wala|wali|wale){_LETTER_AFTER}"
        rf"(?!\s*(?:रेट|rate|कीमत|किमत|किंमत|दाम|दर|price|cost|भाव|प्राइस|કિંમત|રેટ){_LETTER_AFTER})",
        lower,
    )
    if connector and not _overlaps(connector.span(1), excluded_spans):
        excluded_spans.append(connector.span())
        prices.append({"value": _num_val(connector.group(1)), "currency": "INR"})

    return prices


def extract_terms(text: str, lang: str = DEFAULT_LANG) -> Dict[str, Any]:
    """Extract normalized commercial terms (quantity, unit price, currency, lead_time_days) from any script."""
    _ = _norm_lang(lang)
    processed = _preprocess_for_verification(strip_app_derived(text))
    lower = processed.lower()

    # The delivery date's digits ("1" of "1 Jan") must never be mistaken for a quantity or price.
    deadline = find_deadline(lower)
    excluded_spans: List[Tuple[int, int]] = list(deadline["spans"])
    # "एक पीस का दाम 800" / "એક પીસનો ભાવ 800": the "1 piece" is the unit the rate refers to, not a quantity
    excluded_spans.extend(unit_rate_reference_spans(lower))

    # 1. Lead time normalized to days
    time_re = re.compile(
        rf"(\d+(?:\.\d+)?)\s*(weeks?|wks?|days?|months?|hafte|hafta|hafton|din|dinon|mahine|mahinon|mahina|mahino|"
        rf"हफ्ते|हफ़्ते|हफ्ता|हफ़्ता|हफ्तों|हफ़्तों|हप्ते|हप्ता|हप्त्यांत|हप्त्यात|हप्त्यामध्ये|हप्त्यांमधे|सप्ताह|सप्ताहों|"
        rf"दिन|दिनों|दिनां|महीने|महीना|महीनों|"
        rf"आठवडा|आठवडे|आठवड्यात|आठवड्यांत|आठवड्यामध्ये|आठवड्यांमधे|दिवस|दिवसांत|दिवसात|दिवसांमध्ये|दिवसांमधे|"
        rf"महिना|महिने|महिन्यात|महिन्यांत|महिन्यामध्ये|महिन्यांमधे|"
        rf"અઠવાડિયા|અઠવાડિયું|અઠવાડિયામાં|દિવસ|દિવસો|દિવસમાં|મહિના|મહિનો|મહિનામાં|"
        rf"வாரம்|வாரங்கள்|நாள்|நாட்கள்|மாதம்|மாதங்கள்|"
        rf"వారం|వారాలు|రోజు|రోజులు|నెల|నెలలు|"
        rf"সপ্তাহ|দিন|মাস|"
        rf"ವಾರ|ವಾರಗಳು|ವಾರದಲ್ಲಿ|ವಾರಗಳಲ್ಲಿ|ದಿನ|ದಿನಗಳು|ದಿನದಲ್ಲಿ|ದಿನಗಳಲ್ಲಿ|ತಿಂಗಳು|ತಿಂಗಳುಗಳು|ತಿಂಗಳಲ್ಲಿ|"
        rf"ആഴ്ച|ആഴ്ചകൾ|ദിവസം|ദിവസങ്ങൾ|മാസം){_LETTER_AFTER}",
        re.I,
    )
    lead_time_days: Optional[int | float] = None
    time_match = time_re.search(lower)
    # A quote often states the lead time twice ("delivery in 2 weeks" and "Production Time: 2 weeks"). Every
    # mention is a lead time, never a quantity: otherwise the second "2" becomes a phantom "2 pieces".
    for later in time_re.finditer(lower):
        excluded_spans.append(later.span())
    if time_match:
        excluded_spans.append(time_match.span())
        num = float(time_match.group(1))
        unit = time_match.group(2)
        if unit in (
            "hafte", "hafta", "hafton", "week", "weeks", "wk", "wks",
            "हफ्ते", "हफ़्ते", "हफ्ता", "हफ़्ता", "हफ्तों", "हफ़्तों", "सप्ताह", "सप्ताहों",
            "हप्ते", "हप्ता", "हप्त्यांत", "हप्त्यात", "हप्त्यामध्ये", "हप्त्यांमधे",
            "आठवडा", "आठवडे", "आठवड्यात", "आठवड्यांत", "आठवड्यामध्ये", "आठवड्यांमधे",
            "અઠવાડિયા", "અઠવાડિયું", "અઠવાડિયામાં",
            "வாரம்", "வாரங்கள்", "వారం", "వారాలు", "সপ্তাহ", "ವಾರ", "ವಾರಗಳು", "ವಾರದಲ್ಲಿ", "ವಾರಗಳಲ್ಲಿ", "ആഴ്ച", "ആഴ്ചകൾ",
        ):
            days_val = num * 7
        elif unit in (
            "din", "dinon", "day", "days", "दिन", "दिनों", "दिनां",
            "दिवस", "दिवसांत", "दिवसात", "दिवसांमध्ये", "दिवसांमधे",
            "દિવસ", "દિવસો", "દિવસમાં",
            "நாள்", "நாட்கள்", "రోజు", "రోజులు", "দিন", "ದಿನ", "ದಿನಗಳು", "ದಿನದಲ್ಲಿ", "ದಿನಗಳಲ್ಲಿ", "ദിവസം", "ദിവസങ്ങൾ",
        ):
            days_val = num
        else:
            days_val = num * 30
        lead_time_days = int(days_val) if days_val.is_integer() else round(days_val, 2)

    # Ignore order-total clauses when extracting primary unit price, falling back if none found
    for tm in _TOTAL_CLAUSE_RE.finditer(lower):
        excluded_spans.append(tm.span())

    # 2. Explicit quantities
    qty_re = re.compile(
        rf"(?:minimum\s+order|moq|min\s+order|quantity|order)?\s*(\d+(?:\.\d+)?)\s*"
        rf"(?:(?:banarasi|silk|handloom)\s+)?"
        rf"(पीस(?:ेस|ेज|ांच[ाीे]?)?|नग|साड(?:ी|्या|्यांच[ाीे]|्यांना|ियां|ियाँ|ियों)|मीटर|सेट|"
        rf"પીસ|નંગ|સાડીઓ?|મીટર|સેટ|"
        rf"பீஸ்கள்|பீஸ்|சேலைகள்|சேலை|పీసులు|పీస్|చీరలు|చీర|পিস|শাড়ি|ಪೀಸ್|ಸೀರೆಗಳು|ಸೀರೆ|പീസ്|സാരികൾ|സാരി|"
        rf"pieces?|pcs?|units?|sarees?|stoles?|dupatt(?:as?|e|aa|ey)|shawls?|shaals?|kurt(?:as?|e|is?|ies)|स्टोल|दुपट्ट[ाे]|शॉल|शाल|कुर्त[ाेी]|meters?|metres?|sets?|kg|export\s+cartons?|yards?|fabric\s+bolts?)"
        rf"{_LETTER_AFTER}",
        re.I,
    )

    # Extract explicit currency prices before connector/implicit numbers
    prices = _extract_prices_from_segment(lower, excluded_spans)
    if not prices and _TOTAL_CLAUSE_RE.search(lower):
        # Fallback if text only stated a total price
        prices = _extract_prices_from_segment(lower, [])

    # "1 saree ka 2500" / "3500 1 piece ka": the number beside "one ... ka" is the price of one piece
    if not prices:
        one_ka_price = next((m for m in _ONE_KA_PRICE_RE.finditer(lower)
                             if not _overlaps(m.span(m.lastindex or 1), excluded_spans)), None)
        if one_ka_price:
            prices = [{"value": _num_val(one_ka_price.group(one_ka_price.lastindex or 1)), "currency": "INR"}]
            excluded_spans.append(one_ka_price.span(one_ka_price.lastindex or 1))

    quantities: List[Dict[str, Any]] = []
    one_ka = one_ka_spans(lower)
    one_ka_quantities: List[Dict[str, Any]] = []
    size_quantities: List[Dict[str, Any]] = []
    for qm in qty_re.finditer(lower):
        if _overlaps(qm.span(1), excluded_spans):
            continue
        excluded_spans.append(qm.span())
        found_qty = {"value": _num_val(qm.group(1)), "unit": _canon_unit(qm.group(2))}
        # "ek saree ka 2500, pachees saree": the "1 saree" is the rate's unit, so any other quantity comes first
        if _overlaps(qm.span(1), one_ka):
            one_ka_quantities.append(found_qty)
        elif found_qty["unit"] in ("meter", "yard", "kg"):
            size_quantities.append(found_qty)  # "dupatta 2 meter ka hai, 40 dupatte": a size yields to a count
        else:
            quantities.append(found_qty)
    # only "1 saree ka" was said: in a reply that carries the buyer's quantity, it is the rate's unit, not the quantity
    rate_unit_only = bool(one_ka_quantities) and not quantities and not size_quantities
    quantities.extend(size_quantities)
    quantities.extend(one_ka_quantities)

    # Implicit quantity fallback (standalone number like "सिल्क साड़ी 25 है")
    if not quantities:
        for nm in re.finditer(r"(?<!\d\.)\b\d+\b(?!\.\d)", lower):
            if not _overlaps(nm.span(), excluded_spans):
                quantities.append({"value": _num_val(nm.group(0)), "unit": "piece"})
                break

    all_numbers = [_num_val(m.group(0)) for m in re.finditer(r"\b\d+(?:\.\d+)?\b", lower)]

    return {
        "quantities": quantities,
        "prices": prices,
        "quantity": quantities[0] if quantities else None,
        "quantity_rate_unit_only": rate_unit_only,
        "price": prices[0] if prices else None,
        "currency": prices[0]["currency"] if prices else None,
        "lead_time_days": lead_time_days,
        "deadline_iso": deadline["iso"],
        "numbers": all_numbers,
    }


def _same_number(a: Optional[int | float], b: Optional[int | float]) -> bool:
    if a is None or b is None:
        return a is None and b is None
    return abs(float(a) - float(b)) < 1e-6


def _format_qty(q: Optional[Dict[str, Any]]) -> str:
    if not q:
        return "—"
    unit = q.get("unit") or "piece"
    val = _fmt_num(q.get("value"))
    plural = unit if val == "1" or unit == "kg" else f"{unit}s"
    return f"{val} {plural}"


def _format_price_val(p: Optional[Dict[str, Any]]) -> str:
    return _fmt_num(p.get("value")) if p else "—"


def _format_currency(c: Optional[str]) -> str:
    return c or "—"


def _format_date(iso: Optional[str]) -> str:
    if not iso:
        return "—"
    try:
        y, m, d = iso.split("-")
        return f"{int(d)} {['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][int(m) - 1]} {y}"
    except (ValueError, IndexError):
        return iso


def _format_days(d: Optional[int | float]) -> str:
    if d is None:
        return "—"
    return f"{_fmt_num(d)} days"


def _build_mismatch_speech(mismatches: List[Dict[str, Any]], lang: str) -> Optional[str]:
    if not mismatches:
        return None
    norm = _norm_lang(lang)
    names = _MISMATCH_TERM_NAMES.get(norm, _MISMATCH_TERM_NAMES["hi"])
    term_labels = [names.get(m["key"], names["price"]) for m in mismatches]
    joined = ", ".join(dict.fromkeys(term_labels))
    template = _MISMATCH_SPEECH_TEMPLATES.get(norm, _MISMATCH_SPEECH_TEMPLATES["hi"])
    return template.format(terms=joined)


def verify_terms(
    spoken_text: str,
    english_draft: str,
    local_readback: str,
    lang: str = DEFAULT_LANG,
    carried_terms: Optional[Dict[str, Any]] = None,
    ignore_snippets: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Compare quantity, price, currency, lead time and delivery date across spoken, draft, and readback texts.

    `ignore_snippets` are removed from the draft and read-back first: they are the BUYER's requested
    dates ("Buyer's Requested Delivery: by 1 January 2027"), not terms the artisan spoke.
    """
    norm_lang = _norm_lang(lang)
    for snippet in ignore_snippets or []:
        if snippet:
            english_draft = english_draft.replace(snippet, " ")
            local_readback = local_readback.replace(snippet, " ")
    spoken = extract_terms(spoken_text, norm_lang)
    draft = extract_terms(english_draft, "hi")
    readback = extract_terms(local_readback, norm_lang)

    # When multi-turn context/voice-edit legitimately supplies an unchanged term missing from the
    # latest utterance, resolve the expected term from carried_terms so we still catch drift
    # between carried -> draft -> readback.
    carried = extract_terms(_carried_to_text(carried_terms), norm_lang) if carried_terms else None

    def _effective_spoken(key: str):
        val = spoken.get(key)
        if key == "quantity" and spoken.get("quantity_rate_unit_only") and carried is not None and carried.get(key) is not None:
            return carried.get(key)
        if val is not None:
            return val
        if carried is not None and carried.get(key) is not None:
            return carried.get(key)
        return None

    checks: List[Dict[str, Any]] = []
    mismatches: List[Dict[str, Any]] = []

    # 1. Quantity check
    sq = _effective_spoken("quantity")
    dq = draft.get("quantity")
    rq = readback.get("quantity")
    if sq is not None or dq is not None or rq is not None:
        match = (
            sq is not None
            and dq is not None
            and rq is not None
            and _same_number(sq["value"], dq["value"])
            and _same_number(sq["value"], rq["value"])
            and sq["unit"] == dq["unit"] == rq["unit"]
        )
        row = {
            "key": "quantity",
            "label": "Quantity",
            "spoken": _format_qty(sq),
            "draft": _format_qty(dq),
            "readback": _format_qty(rq),
            "match": match,
        }
        checks.append(row)
        if not match:
            mismatches.append(row)

    # 2. Price numeric check
    sp = _effective_spoken("price")
    dp = draft.get("price")
    rp = readback.get("price")
    if sp is not None or dp is not None or rp is not None:
        match = (
            sp is not None
            and dp is not None
            and rp is not None
            and _same_number(sp["value"], dp["value"])
            and _same_number(sp["value"], rp["value"])
        )
        row = {
            "key": "price",
            "label": "Price",
            "spoken": _format_price_val(sp),
            "draft": _format_price_val(dp),
            "readback": _format_price_val(rp),
            "match": match,
        }
        checks.append(row)
        if not match:
            mismatches.append(row)

    # 3. Currency check
    sc = _effective_spoken("currency")
    dc = draft.get("currency")
    rc = readback.get("currency")
    if sc is not None or dc is not None or rc is not None:
        match = sc is not None and dc is not None and rc is not None and (sc == dc == rc)
        row = {
            "key": "currency",
            "label": "Currency",
            "spoken": _format_currency(sc),
            "draft": _format_currency(dc),
            "readback": _format_currency(rc),
            "match": match,
        }
        checks.append(row)
        if not match:
            mismatches.append(row)

    # 4. Lead time check
    st = _effective_spoken("lead_time_days")
    dt = draft.get("lead_time_days")
    rt = readback.get("lead_time_days")
    if st is not None or dt is not None or rt is not None:
        match = (
            st is not None
            and dt is not None
            and rt is not None
            and _same_number(st, dt)
            and _same_number(st, rt)
        )
        row = {
            "key": "lead_time",
            "label": "Lead Time",
            "spoken": _format_days(st),
            "draft": _format_days(dt),
            "readback": _format_days(rt),
            "match": match,
        }
        checks.append(row)
        if not match:
            mismatches.append(row)

    # 5. Delivery date check (only when a concrete date is involved)
    sdl = _effective_spoken("deadline_iso")
    ddl = draft.get("deadline_iso")
    rdl = readback.get("deadline_iso")
    if sdl is not None or ddl is not None or rdl is not None:
        match = sdl is not None and sdl == ddl == rdl
        row = {
            "key": "deadline",
            "label": "Delivery Date",
            "spoken": _format_date(sdl),
            "draft": _format_date(ddl),
            "readback": _format_date(rdl),
            "match": match,
        }
        checks.append(row)
        if not match:
            mismatches.append(row)

    total = len(checks)
    matched = sum(1 for c in checks if c["match"])
    verified = len(mismatches) == 0

    if total == 0:
        summary = "No numeric terms detected"
    elif verified:
        summary = f"{matched} of {total} terms match"
    else:
        first_label = mismatches[0]["label"]
        summary = f"{first_label} does not match — say it again"

    return {
        "verified": verified,
        "checks": checks,
        "mismatches": mismatches,
        "matched_count": matched,
        "total_checks": total,
        "summary": summary,
        "spoken_warning": _build_mismatch_speech(mismatches, norm_lang),
    }


def _carried_to_text(entities: Dict[str, Any]) -> str:
    parts: List[str] = []
    if entities.get("quantity"):
        parts.append(str(entities["quantity"]))
    if entities.get("price"):
        parts.append(str(entities["price"]))
    if entities.get("timeline"):
        parts.append(str(entities["timeline"]))
    if entities.get("deadline_iso") and entities.get("deadline_label"):
        parts.append(f"by {entities['deadline_label']}")
    return " ".join(parts)
