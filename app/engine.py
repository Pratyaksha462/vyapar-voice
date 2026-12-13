import json
import os
import re
from typing import Any, Dict, List, Optional, Tuple
import httpx

from decimal import Decimal

from app import llm_assist, llm_config, sanity
from app.buyer_intents import (
    NO_NUMBERS_TEXT,
    UNREADABLE_MESSAGE,
    detect_buyer_intents,
    detect_buyer_language,
    proposed_price,
)
from app.basis import (
    basis_pack,
    price_basis_cue,
    unit_rate_reference_spans,
    one_ka_spans,
)
from app.deadlines import (
    DEADLINE_DEFAULTS,
    assess_delivery,
    buyer_deadline_text,
    buyer_need_from_entities,
    buyer_need_text,
    check_feasibility,
    deadline_date,
    deadline_entities,
    find_deadline,
    has_deadline,
    localize_buyer_need_sentence,
    localize_deadline_sentence,
    localize_urgent_sentence,
    need_english_lines,
    need_english_warning,
    timeline_to_days,
    today_ist,
)
from app.buyer_accept import ACCEPT_PACKS, CARRIED_FIELDS, NEED_TERMS_EN, PRICE_GROUP, usable_last_quote
from app.buyer_numbers import NUMBER_PACKS, prepare_buyer_text, resolve_buyer_numbers
from app.floor import (
    english_warning as floor_english_warning,
    evaluate_floor,
    floor_pack,
    money_text as floor_money_text,
    norm_product as floor_norm_product,
    strip_floor_command,
    ALL_PRODUCTS as FLOOR_ALL_PRODUCTS,
)
from app.languages import (  # noqa: F401
    BENGALI_TOKENS,
    BUYER_PACKS as _BUYER_PACKS,
    DEFAULT_LANG,
    DEVANAGARI_TOKENS,
    GUJARATI_TOKENS,
    HARYANVI_TOKENS,
    KANNADA_TOKENS,
    LANG_PACKS,
    MALAYALAM_TOKENS,
    MARATHI_TOKENS,
    NATIVE_DIGIT_TRANS as _NATIVE_DIGITS,
    NATIVE_PHRASES as DEVANAGARI_PHRASES,
    NATIVE_TOKENS,
    SUPPORTED_LANGS,
    TAMIL_TOKENS,
    TELUGU_TOKENS,
)

WORD_NUMBERS = {
    "ek": "1", "one": "1",
    "do": "2", "two": "2",
    "teen": "3", "three": "3",
    "char": "4", "chaar": "4", "four": "4",
    "paanch": "5", "panch": "5", "five": "5",
    "chhe": "6", "six": "6",
    "saat": "7", "seven": "7",
    "aath": "8", "eight": "8",
    "nau": "9", "nine": "9",
    "das": "10", "ten": "10",
    "gyarah": "11", "eleven": "11",
    "barah": "12", "twelve": "12",
    "terah": "13", "thirteen": "13",
    "chaudah": "14", "fourteen": "14",
    "pandrah": "15", "pandhra": "15", "fifteen": "15",
    "solah": "16", "sixteen": "16",
    "satrah": "17", "seventeen": "17",
    "atharah": "18", "eighteen": "18",
    "unnis": "19", "nineteen": "19",
    "bees": "20", "twenty": "20",
    "pachees": "25", "pachis": "25",
    "tees": "30", "thirty": "30",
    "chalis": "40", "chaalis": "40", "chaalees": "40", "chalees": "40", "forty": "40",
    "pachas": "50", "pachaas": "50", "fifty": "50",
    "saath": "60", "sixty": "60",
    "sattar": "70", "seventy": "70",
    "assi": "80", "eighty": "80",
    "nabbe": "90", "ninety": "90",
}

_TENS_NUMBERS = {"20", "30", "40", "50", "60", "70", "80", "90"}
_UNIT_NUMBERS = {"1", "2", "3", "4", "5", "6", "7", "8", "9"}

DEFAULT_PRODUCT = "handcrafted order"

PRODUCT_KEYWORDS = [
    "madhubani painting", "madhubani", "sikki craft", "sikki", "pattachitra painting", "pattachitra",
    "silk weave", "banarasi silk", "banarasi saree", "silk saree",
    "handloom saree", "cotton kurta", "brass lamp", "brassware",
    "pashmina shawl", "block print fabric", "handloom fabric",
    "carpet", "rug", "dupatta", "kurta", "kurti", "stole", "saree", "silk", "cotton",
    "fabric", "brass", "shawl", "scarf", "cushion cover",
    "metallic zari thread",
]

# "multiply": "<n> <term>" becomes "<n * multiply> <replace>" (e.g. 2 kodi -> 40 pieces)
TRADE_GLOSSARY: Dict[str, Dict[str, Any]] = {
    "kodi": {"multiply": 20, "replace": "pieces"},
    "darjan": {"multiply": 12, "replace": "pieces"},
    "peti": {"replace": "export carton", "plural": "export cartons"},
    "gaj": {"replace": "yard", "plural": "yards"},
    "thaan": {"replace": "fabric bolt", "plural": "fabric bolts"},
    "zari": {"replace": "metallic zari thread"},
    "tana bana": {"replace": "warp and weft"},
}

# Explicit "I could not hear / understand this" markers from the speech layer.
_UNCLEAR_MARKER = re.compile(r"\[(?:inaudible|unclear)\]|\binaudible\b|\bunclear\b|\?{3,}", re.I)

CLARIFY_HINDI = LANG_PACKS["hi"]["clarify"]
CLARIFY_ENGLISH = (
    "I couldn't understand that message. Please repeat the product, "
    "quantity and price in simple words."
)


def _normalize_lang(lang: Optional[str]) -> str:
    code = (lang or "").strip().lower()
    return code if code in SUPPORTED_LANGS else DEFAULT_LANG


def _active_mode() -> str:
    """"openai_live" only when the LLM is really used for drafts (LLM_REWORD on); the rules alone are "local_fallback"."""
    return "openai_live" if llm_config.reword_enabled() else "local_fallback"


def _llm_api_key() -> str:
    """The text model's key: LLM_API_KEY, else OPENAI_API_KEY (app/llm_config.py is the one place that reads them)."""
    return llm_config.llm_api_key()


def _asr_api_key() -> str:
    """The speech endpoint's OWN key (ASR_API_KEY). Never the LLM key: a Gemini key must not reach a speech endpoint."""
    return llm_config.asr_api_key()


def _openai_base_url() -> str:
    """The text model's endpoint (LLM_BASE_URL, else OPENAI_BASE_URL). The speech endpoint has its own: asr_base_url()."""
    return llm_config.llm_base_url()


# ---------------------------------------------------------------------------
# Pre-processing (runs BEFORE entity extraction)
# ---------------------------------------------------------------------------
_DO_VERB_STEMS = {
    "kar", "bol", "bhej", "de", "rakh", "likh", "bana", "karwa", "bata",
    "कर", "बोल", "भेज", "दे", "रख", "लिख", "बना", "करवा", "बता",
}
_EN_DO_PREFIXES = {
    "can", "could", "will", "would", "shall", "should", "may", "might", "must",
    "to", "let", "lets", "let's", "please", "kindly", "we", "i", "you", "they",
    "dont", "don't",
}


def _clean_num_str(raw: str) -> str:
    try:
        val = float(raw)
        if val.is_integer():
            return str(int(val))
        return f"{val:g}"
    except (TypeError, ValueError):
        return raw

_INDIC_BLOCK = r"\u0900-\u0DFF"
_LETTER_BEFORE = rf"(?<![A-Za-z{_INDIC_BLOCK}\d])"
_LETTER_AFTER = rf"(?![A-Za-z{_INDIC_BLOCK}])"

_SCALE_TIERS = [
    (
        re.compile(
            rf"(\d+(?:\.\d+)?)\s*(?:सौ|शंभर|સો|நூறு|వంద|వందల|শো|নೂರು|നൂറ്|sau|hundreds?|hundred)"
            rf"(च्या|ची|चे|चा|त|मध्ये|ના|ની|નું|માં)?(?![A-Za-z{_INDIC_BLOCK}])",
            re.I,
        ),
        {"sau", "hundred", "सौ", "शंभर", "સો", "நூறு", "వంద", "নೂರು", "നൂറ്"},
        100,
    ),
    (
        re.compile(
            rf"(\d+(?:\.\d+)?)\s*(?:हजारां|हजारा|हजार|हज़ार|હજાર|ஆயிரம்|వెయ్యి|వేయి|వేల|হাজার|ಸಾವಿರ|ആയിരം|hajaar|hazaar|hajar|hazar|thousands?|thousand)"
            rf"(च्या|ची|चे|चा|ला|त|मध्ये|ों|ो|ના|ની|નું|માં)?(?![A-Za-z{_INDIC_BLOCK}])",
            re.I,
        ),
        {"hajaar", "hazaar", "hajar", "hazar", "thousand", "हजार", "हज़ार", "હજાર", "ஆயிரம்", "వెయ్యి", "వేయి", "হাজার", "ಸಾವಿರ", "ആയിരം"},
        1_000,
    ),
    (
        re.compile(
            rf"(\d+(?:\.\d+)?)\s*(?:लाखां|लाखा|लाख|લાખ|லட்சம்|లక్ష|లక్షల|লক্ষ|লাখ|ಲಕ್ಷ|ലക്ഷം|laakhs?|laakh|lakhs?|lakh)"
            rf"(च्या|ची|चे|चा|ला|त|मध्ये|ों|ो|ના|ની|નું|માં)?(?![A-Za-z{_INDIC_BLOCK}])",
            re.I,
        ),
        {"laakh", "laakhs", "lakh", "lakhs", "लाख", "લાખ", "லட்சம்", "లక్ష", "লক্ষ", "লাখ", "ಲಕ್ಷ", "ലക്ഷം"},
        100_000,
    ),
    (
        re.compile(
            rf"(\d+(?:\.\d+)?)\s*(?:millions?|million)(?![A-Za-z{_INDIC_BLOCK}])",
            re.I,
        ),
        {"million", "millions"},
        1_000_000,
    ),
    (
        re.compile(
            rf"(\d+(?:\.\d+)?)\s*(?:करोड़ों|करोड़|करोड़|करोड|करोडा|કરોડ|கோடி|కోటి|కోట్లు|কোটি|ಕೋಟಿ|കോടി|crores?|crore|karod)"
            rf"(च्या|ची|चे|चा|ला|त|मध्ये|ों|ो|ના|ની|નું|માં)?(?![A-Za-z{_INDIC_BLOCK}])",
            re.I,
        ),
        {"crore", "crores", "karod", "करोड़", "करोड़", "करोड", "કરોડ", "கோடி", "కోటి", "কোটি", "ಕೋಟಿ", "കോടി"},
        10_000_000,
    ),
    (
        re.compile(
            rf"(\d+(?:\.\d+)?)\s*(?:अरबों|अरब|અરબ|arabs?|arab|billions?|billion)"
            rf"(च्या|ची|चे|चा|ला|त|मध्ये|ों|ो|ના|ની|નું|માં)?(?![A-Za-z{_INDIC_BLOCK}])",
            re.I,
        ),
        {"arab", "billion", "billions", "अरब", "અરબ"},
        1_000_000_000,
    ),
]

_DESC_SCALE_QTY_GUARD = (
    r"(?!\s*(?:pieces?|pcs?|units?|sarees?|stoles?|dupatt(?:as?|e|aa|ey)|shawls?|shaals?|kurt(?:as?|e|is?|ies)|स्टोल|दुपट्ट[ाे]|शॉल|शाल|कुर्त[ाेी]|meters?|metres?|sets?|kg|yards?|export|fabric|"
    r"weeks?|wks?|days?|months?|hafte|hafta|hafton|din|dinon|mahine|mahinon|"
    r"पीस|नग|साड़|साड|मीटर|सेट|हफ्ते|हफ़्ते|हफ्ता|हप्ते|आठवड|दिन|दिवस|महीने|महीना|"
    r"પીસ|નંગ|સાડી|મીટર|સેટ|અઠવાડિયા|દિવસ|મહિના|"
    r"பீஸ்|சேலை|மீட்டர்|வாரம்|நாள்|மாதம்|పీసులు|చీర|వారాలు|రోజులు|"
    r"পিস|শাড়ি|সপ্তাহ|দিন|মাস|ಪೀಸ್|ಸೀರೆ|ವಾರ|ದಿನ|പീസ്|സാരി|ആഴ്ച|ദിവസം))"
)
_DESC_SCALE_PAIR_PAT = re.compile(rf"\b([1-9]\d*00)\s+([1-9]\d*00)\b{_DESC_SCALE_QTY_GUARD}", re.I)


def _trailing_zero_power(n: int) -> int:
    p = 1
    while n > 0 and n % 10 == 0:
        p *= 10
        n //= 10
    return p


def _fold_descending_scales(text: str) -> str:
    """Fold adjacent descending scale chunks like '10000000 2500000 30000 500' -> '12530500'."""
    while True:
        changed = False

        def _merge(m: "re.Match[str]") -> str:
            nonlocal changed
            a, b = int(m.group(1)), int(m.group(2))
            if b < _trailing_zero_power(a):
                changed = True
                return str(a + b)
            return m.group(0)

        text = _DESC_SCALE_PAIR_PAT.sub(_merge, text)
        if not changed:
            return text


_SPOKEN_SCALE_WORDS = (
    r"(?:सौ|शंभर|સો|हजार|हज़ार|હજાર|लाख|લાખ|करोड़|करोड|કરોડ|"
    r"hundred|thousand|lakh|laakh|sau|hajaar|hazaar|hajar|crore)"
)
# "एक सौ पचास" / "दो सौ 25" -> 150 / 225 (a spelled-out hundred followed by 1-99 is ONE number)
_HUNDRED_THEN_SMALL = re.compile(r"(?<![\d.])(\d+)\s*(?:सौ|शंभर|સો|sau|hundred)\s+(\d{1,2})(?![\d.])", re.I)


def _apply_scale_words(text: str, *, expand_standalone: bool = False) -> str:
    """Turn '25 हजार' / '10 करोड़' / '5 hundred' into expanded digits across Indian & Western scales."""
    text = _HUNDRED_THEN_SMALL.sub(lambda m: str(int(m.group(1)) * 100 + int(m.group(2))), text)
    for pat, standalone_words, mult in _SCALE_TIERS:
        def _repl(m: "re.Match[str]", mult: int = mult) -> str:
            val = float(m.group(1)) * mult
            num_str = str(int(val)) if val.is_integer() else f"{val:g}"
            suffix = m.group(2) if m.lastindex and m.lastindex >= 2 and m.group(2) else ""
            return f"{num_str} {suffix}".strip()

        text = pat.sub(_repl, text)
        if expand_standalone:
            text = " ".join(
                str(mult) if t.strip(".,!?;:।\"'()[]").lower() in standalone_words else t
                for t in text.split()
            )
    return _fold_descending_scales(text)


_ONE_KA_UNIT = r"(?:pieces?|pcs?|pc|sarees?|units?|nag|पीस|नग|साड़ी|साडी|stoles?|dupatt(?:as?|e|aa|ey)|shawls?|shaals?|kurt(?:as?|e|is?|ies)|स्टोल|दुपट्ट[ाे]|शॉल|शाल|कुर्त[ाेी])"
_ONE_KA_NOT_AFTER = (r"(?!\.\d|\d|\s*(?:pieces?|pcs?|units?|sarees?|stoles?|dupatt(?:as?|e|aa|ey)|shawls?|shaals?|kurt(?:as?|e|is?|ies)|स्टोल|दुपट्ट[ाे]|शॉल|शाल|कुर्त[ाेी]|meters?|sets?|weeks?|days?|months?|hafte|hafta|din|mahine|mahina|"
                     r"पीस|नग|साड़|हफ्ते|दिन|महीन|jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\b)")
_ONE_KA_PRICE_RE = re.compile(
    rf"(?<![\d.])1\s*(?:{_ONE_KA_UNIT}\s*)?(?:का|की|के|ka|ki|ke)\s*(?:rate|price|daam|dam|bhav|दाम|रेट|भाव|कीमत)?\s*(\d+(?:\.\d+)?){_ONE_KA_NOT_AFTER}"
    rf"|(?<![\d.])(\d+(?:\.\d+)?)\s+1\s*(?:{_ONE_KA_UNIT}\s*)?(?:का|की|के|ka|ki|ke)(?![A-Za-z\u0900-\u0DFF\d])"
    rf"|(?<![\d.])1\s*{_ONE_KA_UNIT}\s+(\d+(?:\.\d+)?)\s*(?:rupaye|rupees?|rs|रुपये|रुपए)?\s*(?:का|की|के|ka|ki|ke|wala|wali|वाला|वाली)(?![A-Za-z\u0900-\u0DFF\d])",
    re.I,
)

_SAATH_WITH_BEFORE = {"ke", "ki", "ka", "mere", "tere", "uske", "unke", "hamare", "humare", "aapke", "apke", "iske", "sabke", "unhi", "inke"}

_ROMAN_FRACTIONS = [
    (re.compile(r"\b(?:dhai|dhaai|adhai|adhaai|dhaayi)\b", re.I), "ढाई"),
    (re.compile(r"\b(?:dedh|dedhh|derh|dhedh)\b", re.I), "डेढ़"),
    (re.compile(rf"\b(?:sava|savaa|sawa|sawaa|savva)\b(?=\s+(?:\d+\s+|\w+\s+)?{_SPOKEN_SCALE_WORDS})", re.I), "सवा"),
    (re.compile(r"\b(?:saadhe|sadhe|saade|sade|saarhe)\b(?=\s+\w)", re.I), "साढ़े"),
    (re.compile(rf"\b(?:paune|paone|pone)\b(?=\s+\w+\s+{_SPOKEN_SCALE_WORDS})", re.I), "पौने"),
]


def _normalize_spoken_numbers(text: str) -> str:
    text = text.translate(_NATIVE_DIGITS)
    text = re.sub(r"(?<=\d),(?=\d)", "", text)
    text = re.sub(r"(?<=\d)/-(?=\s|$|[.,!?;:।])", "", text)
    text = re.sub(
        r"(?<=\d)-(?=(?:weeks?|wks?|days?|months?|pcs|pieces?|units?|sarees?|stoles?|dupatt(?:as?|e|aa|ey)|shawls?|shaals?|kurt(?:as?|e|is?|ies)|स्टोल|दुपट्ट[ाे]|शॉल|शाल|कुर्त[ाेी]|meters?|sets?|"
        r"hafte|hafta|din|mahine|हफ्ते|हफ़्ते|दिन|पीस|साड़ी)\b)",
        " ",
        text,
        flags=re.I,
    )
    text = re.sub(r"ताना[\s\-]*बाना", "tana bana", text)
    # Roman Hinglish fractions -> the Devanagari words the rules below already resolve ("dhai sau" = 250, "sava sau" = 125)
    for pat, word in _ROMAN_FRACTIONS:
        text = pat.sub(word, text)
    # Regional Hindi/Gujarati-accented "be" (= 2) when used directly before an Indian scale/unit.
    text = re.sub(
        r"\bbe(?=\s+(?:sau|hajaar|hazaar|hajar|hazar|laakh|lakh|crore|karod|arab|million|billion|hafte|hafta|din|mahine|mahina|"
        r"pieces?|pcs?|sarees?|stoles?|dupatt(?:as?|e|aa|ey)|shawls?|shaals?|kurt(?:as?|e|is?|ies)|स्टोल|दुपट्ट[ाे]|शॉल|शाल|कुर्त[ाेी]|rupees?|rupaye|सौ|हजार|हज़ार|लाख|करोड़|पीस|हफ्ते|दिन|रुपये|रुपए|रूपये|रूपए)\b)",
        "2",
        text,
        flags=re.I,
    )
    for phrase, replacement in DEVANAGARI_PHRASES:
        if phrase in text:
            text = text.replace(phrase, f" {replacement} ")
    tokens = text.split()
    converted: List[str] = []
    prev_stripped = ""
    prev_from_tens = False
    prev_fused_hundred = False  # previous token was a spelled hundreds word (एकशे / એકસો / दोनशे ...)
    for idx, tok in enumerate(tokens):
        bare = re.sub(r"[^\w]", "", tok.lower())
        stripped = tok.strip(".,!?;:।\"'()[]")
        next_bare = re.sub(r"[^\w]", "", tokens[idx + 1].lower()) if idx + 1 < len(tokens) else ""
        is_verb_do = (stripped == "दो" or bare == "do") and (
            prev_stripped in _DO_VERB_STEMS
            or (bare == "do" and (prev_stripped in _EN_DO_PREFIXES or bool(re.match(r"^[₹$€£]?\d", tokens[idx + 1] if idx + 1 < len(tokens) else "")) or next_bare in ("it", "this", "that", "for", "at")))
        )
        # "ke saath" / "mere saath" is "with", not sixty
        is_with = bare in ("saath", "sath") and prev_stripped.lower() in _SAATH_WITH_BEFORE
        mapped_val = None
        is_tens = False
        is_unit = False
        if not is_verb_do and not is_with:
            if stripped in NATIVE_TOKENS:
                mapped_val = NATIVE_TOKENS[stripped]
                is_tens = mapped_val in _TENS_NUMBERS
                is_unit = mapped_val in _UNIT_NUMBERS
            elif bare in WORD_NUMBERS:
                mapped_val = tok.lower().replace(bare, WORD_NUMBERS[bare])
                is_tens = WORD_NUMBERS[bare] in _TENS_NUMBERS
                is_unit = WORD_NUMBERS[bare] in _UNIT_NUMBERS

        if prev_from_tens and is_unit and converted and converted[-1] in _TENS_NUMBERS:
            converted[-1] = str(int(converted[-1]) + int(mapped_val))
            prev_from_tens = False
            prev_fused_hundred = False
        elif (
            prev_fused_hundred
            and converted
            and mapped_val is not None
            and mapped_val.isdigit()
            and 1 <= int(mapped_val) <= 99
        ):
            # "एकशे पन्नास" (100 + 50) is ONE number: 150
            converted[-1] = str(int(converted[-1]) + int(mapped_val))
            prev_fused_hundred = False
            prev_from_tens = False
        else:
            converted.append(mapped_val if mapped_val is not None else tok)
            prev_from_tens = is_tens
            prev_fused_hundred = bool(
                mapped_val is not None
                and mapped_val.isdigit()
                and 100 <= int(mapped_val) <= 900
                and int(mapped_val) % 100 == 0
                and stripped in NATIVE_TOKENS
            )
        prev_stripped = stripped.lower()

    joined = " ".join(converted)
    # Indian fraction words, resolved before scaling:
    #   साढ़े/साडे/સાડા 3 हजार -> 3.5 हजार      सवा/सव्वा/સવા लाख -> 1.25 लाख (सवा 3 लाख -> 3.25 लाख)
    #   पौने/पावणे/પોણા 2 लाख -> 1.75 लाख
    joined = re.sub(
        r"(?:साढ़े|साढे|साडे|સાડા)\s+(\d+(?:\.\d+)?)\b",
        lambda m: f"{float(m.group(1)) + 0.5:g}",
        joined,
    )
    joined = re.sub(
        rf"(?:सवा|सव्वा|સવા)\s+(?:(\d+(?:\.\d+)?)\s+)?(?={_SPOKEN_SCALE_WORDS})",
        lambda m: f"{(float(m.group(1)) if m.group(1) else 1.0) + 0.25:g} ",
        joined,
    )
    joined = re.sub(
        rf"(?:पौने|पावणे|પોણા)\s+(\d+(?:\.\d+)?)\s+(?={_SPOKEN_SCALE_WORDS})",
        lambda m: f"{float(m.group(1)) - 0.25:g} ",
        joined,
    )
    return _apply_scale_words(joined, expand_standalone=True)


def _apply_trade_glossary(text: str) -> Tuple[str, List[str]]:
    applied: List[str] = []

    for term, rule in TRADE_GLOSSARY.items():
        pat = r"[\s\-]+".join(re.escape(part) for part in term.split())

        if "multiply" in rule:
            def to_pieces(m: "re.Match[str]", term=term, rule=rule) -> str:
                n = int(m.group(1))
                result = f"{n * rule['multiply']} {rule['replace']}"
                applied.append(f"{n} {term} → {result}")
                return result

            text = re.sub(rf"\b(\d+)\s*{pat}\b", to_pieces, text, flags=re.I)
            continue

        plural = rule.get("plural", rule["replace"])

        def counted(m: "re.Match[str]", term=term, rule=rule, plural=plural) -> str:
            n = int(m.group(1))
            result = f"{n} {rule['replace'] if n == 1 else plural}"
            applied.append(f"{n} {term} → {result}")
            return result

        def bare(m: "re.Match[str]", term=term, rule=rule) -> str:
            applied.append(f"{term} → {rule['replace']}")
            return rule["replace"]

        text = re.sub(rf"\b(\d+)\s*{pat}\b", counted, text, flags=re.I)
        text = re.sub(rf"\b{pat}\b", bare, text, flags=re.I)

    unique = list(dict.fromkeys(applied))
    return text, unique


def _preprocess_transcript(transcript: str) -> Tuple[str, List[str]]:
    """Spoken numbers / native script -> canonical text, then Indian trade glossary."""
    return _apply_trade_glossary(_normalize_spoken_numbers(transcript))


# ---------------------------------------------------------------------------
# Entity extraction (expects pre-processed text)
# ---------------------------------------------------------------------------
# stoles, dupattas, shawls and kurtas are counted in pieces (the product name keeps the garment)
_GARMENT_UNIT = r"stoles?|dupatt(?:as?|e|aa|ey)|shawls?|shaals?|kurt(?:as?|e|is?|ies)|स्टोल|दुपट्ट[ाे]|शॉल|शाल|कुर्त[ाेी]"

_CANONICAL_QTY_UNITS = {
    "pc": ("piece", "pieces"), "pcs": ("piece", "pieces"),
    "पीस": ("piece", "pieces"), "पीसेस": ("piece", "pieces"), "नग": ("piece", "pieces"),
    "પીસ": ("piece", "pieces"),
    "பீஸ்": ("piece", "pieces"), "பீஸ்கள்": ("piece", "pieces"),
    "పీస్": ("piece", "pieces"), "పీసులు": ("piece", "pieces"),
    "পিস": ("piece", "pieces"), "ಪೀಸ್": ("piece", "pieces"), "പീസ്": ("piece", "pieces"),
    "સાડી": ("saree", "sarees"), "સાડીઓ": ("saree", "sarees"),
    "साड़ी": ("saree", "sarees"), "साड़ियाँ": ("saree", "sarees"), "साड़ियां": ("saree", "sarees"),
    "साडी": ("saree", "sarees"), "साड्या": ("saree", "sarees"),
    "சேலை": ("saree", "sarees"), "சேலைகள்": ("saree", "sarees"),
    "చీర": ("saree", "sarees"), "చీరలు": ("saree", "sarees"),
    "শাড়ি": ("saree", "sarees"), "ಸೀರೆ": ("saree", "sarees"), "ಸೀರೆಗಳು": ("saree", "sarees"),
    "സാരി": ("saree", "sarees"), "സാരികൾ": ("saree", "sarees"),
    "मीटर": ("meter", "meters"), "મીટર": ("meter", "meters"),
    "सेट": ("set", "sets"), "સેટ": ("set", "sets"),
}


def _is_measure_unit(unit: str) -> bool:
    return bool(re.match(r"(?:meters?|metres?|yards?|kg|मीटर|મીટર|गज|किलो)", (unit or "").lower()))


def _overlaps(span: Tuple[int, int], spans: List[Tuple[int, int]]) -> bool:
    return any(not (span[1] <= s or span[0] >= e) for s, e in spans)


_PRODUCT_STEMS: List[Tuple[str, str]] = [
    ("मधुबनी", "madhubani painting"), ("पट्टचित्र", "pattachitra painting"), ("પટ્ટચિત્ર", "pattachitra painting"), ("સિક્કી", "sikki craft"), ("सिक्की", "sikki craft"), ("મધુબની", "madhubani painting"),
    ("बनारसी", "banarasi saree"), ("सिल्क", "silk"), ("रेशम", "silk"), ("रेशीम", "silk"),
    ("साड्या", "saree"), ("साड़ि", "saree"), ("साड़ी", "saree"), ("साडी", "saree"), ("लुगड़ी", "saree"),
    ("कुर्त", "kurta"), ("दुपट्ट", "dupatta"), ("शॉल", "pashmina shawl"), ("शाल", "pashmina shawl"), ("स्टोल", "stole"),
    ("dupatt", "dupatta"), ("kurte", "kurta"), ("shaal", "shawl"),
    ("कापड", "handloom fabric"), ("कपड़", "handloom fabric"), ("पितळ", "brassware"), ("पीतल", "brassware"),
    ("गालिच", "carpet"), ("कालीन", "carpet"),
    ("பனாரசி", "banarasi saree"), ("பட்டு", "silk"), ("சேலை", "saree"),
    ("బనారసీ", "banarasi saree"), ("పట్టు", "silk"), ("చీర", "saree"),
    ("বেনারসি", "banarasi saree"), ("শাড়ি", "saree"),
    ("ಬನಾರಸಿ", "banarasi saree"), ("ರೇಷ್ಮೆ", "silk"), ("ಸೀರೆ", "saree"),
    ("ബനാറസി", "banarasi saree"), ("പട്ട്", "silk"), ("സാരി", "saree"),
]


def _extract_entities(processed_text: str, trace: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """`trace` (buyer reader only): when given, a bare number is NOT silently turned into "N pieces". The numbers that
    could not be placed are handed back in `trace` for app/buyer_numbers.py to decide, or to flag as unclear."""
    lower = processed_text.lower()
    lower = _apply_scale_words(re.sub(r"(?<=\d),(?=\d)", "", lower.translate(_NATIVE_DIGITS)))

    product = DEFAULT_PRODUCT
    for item in PRODUCT_KEYWORDS:
        if item in lower:
            product = item
            break
    if product == DEFAULT_PRODUCT:
        for phrase, mapped in DEVANAGARI_PHRASES:
            if phrase in lower:
                product = mapped
                break
    if product == DEFAULT_PRODUCT:
        for tok, mapped in NATIVE_TOKENS.items():
            if mapped in PRODUCT_KEYWORDS and tok in lower:
                product = mapped
                break
    if product == DEFAULT_PRODUCT:
        for stem, mapped in _PRODUCT_STEMS:
            if stem in lower:
                product = mapped
                break

    excluded_spans: List[Tuple[int, int]] = []

    # Delivery deadline ("1 Jan tak", "15 तारीख", "kal", "Diwali") is parsed first and its digits are
    # excluded below, so the "1" of "1 Jan" can never be read as a quantity, price or lead time.
    deadline_info = find_deadline(lower)
    excluded_spans.extend(deadline_info["spans"])

    # Lead time / delivery timeline detection across all 9 languages
    time_match = re.search(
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
        lower,
    )
    timeline = None
    timeline_hindi = None
    if time_match:
        excluded_spans.append(time_match.span())
        num = time_match.group(1)
        unit = time_match.group(2)
        if unit in (
            "hafte", "hafta", "hafton", "week", "weeks", "wk", "wks",
            "हफ्ते", "हफ़्ते", "हफ्ता", "हफ़्ता", "हफ्तों", "हफ़्तों", "सप्ताह", "सप्ताहों",
            "हप्ते", "हप्ता", "हप्त्यांत", "हप्त्यात", "हप्त्यामध्ये", "हप्त्यांमधे",
            "आठवडा", "आठवडे", "आठवड्यात", "आठवड्यांत", "आठवड्यामध्ये", "आठवड्यांमधे",
            "અઠવાડિયા", "અઠવાડિયું", "અઠવાડિયામાં",
            "வாரம்", "வாரங்கள்", "వారం", "వారాలు", "সপ্তাহ", "ವಾರ", "ವಾರಗಳು", "ವಾರದಲ್ಲಿ", "ವಾರಗಳಲ್ಲಿ", "ആഴ്ച", "ആഴ്ചകൾ",
        ):
            timeline = f"{num} {'week' if num == '1' else 'weeks'}"
            timeline_hindi = f"{num} hafte"
        elif unit in (
            "din", "dinon", "day", "days", "दिन", "दिनों", "दिनां",
            "दिवस", "दिवसांत", "दिवसात", "दिवसांमध्ये", "दिवसांमधे",
            "દિવસ", "દિવસો", "દિવસમાં",
            "நாள்", "நாட்கள்", "రోజు", "రోజులు", "দিন", "ದಿನ", "ದಿನಗಳು", "ದಿನದಲ್ಲಿ", "ದಿನಗಳಲ್ಲಿ", "ദിവസം", "ദിവസങ്ങൾ",
        ):
            timeline = f"{num} {'day' if num == '1' else 'days'}"
            timeline_hindi = f"{num} din"
        else:
            timeline = f"{num} {'month' if num == '1' else 'months'}"
            timeline_hindi = f"{num} mahine"

    # Price & currency detection (India-first INR default)
    price = None
    currency_symbol = "₹"
    currency_spoken = "rupaye"

    dollar_match = re.search(
        rf"(?:\$\s*(\d+(?:\.\d+)?)|{_LETTER_BEFORE}usd\s*\.?\s*(\d+(?:\.\d+)?)|"
        rf"(\d+(?:\.\d+)?)\s*(?:डॉलर[्सलामध्येचाचीचे]*|डालर[ला]*|ડૉલર|ડોલર|"
        rf"டாலர்|డాలర్లు|ডলার|ಡಾಲರ್|ഡോളർ|dollars?|dolars?|dollors?|dollers?|usd){_LETTER_AFTER})",
        lower,
    )
    rupee_match = re.search(
        rf"(?:₹\s*(\d+(?:\.\d+)?)|{_LETTER_BEFORE}(?:rs\.?|inr|rupees?|ruppees?|ruppes?|rupes?|रु\.?|રૂ\.?)\s*(\d+(?:\.\d+)?)|"
        rf"(\d+(?:\.\d+)?)\s*(?:रुपय[ेएािों]*|रूपय[ेएािों]*|रुपया[ंच्तलमां]*|रुपि[याये]*|रु\.?|"
        rf"રૂપિ[યાયેનાનીનુંમાં]*|રૂ\.?|ரூபாய்|రూపాయలు|টাকা|ರೂಪಾಯಿ|രൂപ|rupees?|ruppees?|ruppes?|rupes?|rupess|rupeess|rupaye|rupaiye|rupay|rupaya|rupiya|rupiye|rupyaa?|roopaye|roopay|roopees?|rs\.?|inr){_LETTER_AFTER})",
        lower,
    )
    price_kw_before = re.search(
        rf"{_LETTER_BEFORE}(?:रेट|rate|कीमत|किमत|किंमत|दाम|दर|price|cost|भाव|प्राइस|કિંમત|રેટ)"
        rf"\s*(?:है|सै|आहे|is|of|:|₹|rs\.?)?\s*(\d+(?:\.\d+)?)"
        rf"(?!\.\d|\s*(?:पीस|पीसेस|नग|साड़ी|साड़ियाँ|साड़ियां|साडी|साड्या|मीटर|सेट|हफ्ते|हफ़्ते|हफ्ता|हप्ते|आठवडा|आठवडे|दिन|दिवस|महीने|महीना|"
        rf"pieces?|pcs?|units?|sarees?|stoles?|dupatt(?:as?|e|aa|ey)|shawls?|shaals?|kurt(?:as?|e|is?|ies)|स्टोल|दुपट्ट[ाे]|शॉल|शाल|कुर्त[ाेी]|meters?|metres?|sets?|kg|weeks?|days?|months?){_LETTER_AFTER})",
        lower,
    )
    price_kw_after = re.search(
        rf"(\d+(?:\.\d+)?)\s*(?:रेट|rate|कीमत|किमत|किंमत|दाम|दर|price|cost|भाव|प्राइस|કિંમત|રેટ){_LETTER_AFTER}",
        lower,
    )
    price_at_or_each = re.search(
        rf"(?:@\s*(\d+(?:\.\d+)?)|(\d+(?:\.\d+)?)\s*(?:per\s+(?:p(?:ie|ei)ce|pc|unit|saree|painting)|(?:for\s+)?each){_LETTER_AFTER}|"
        # "3 pieces at 150" (a unit word, then "at", then a number that is not a time or a duration)
        rf"(?<=pieces )at\s+(\d+(?:\.\d+)?)(?!\s*(?:am|pm|weeks?|days?|months?|hafte|din)\b){_LETTER_AFTER}|"
        rf"(?<=piece )at\s+(\d+(?:\.\d+)?)(?!\s*(?:am|pm|weeks?|days?|months?|hafte|din)\b){_LETTER_AFTER}|"
        rf"(?<=pcs )at\s+(\d+(?:\.\d+)?)(?!\s*(?:am|pm|weeks?|days?|months?|hafte|din)\b){_LETTER_AFTER}|"
        rf"(?<=sarees )at\s+(\d+(?:\.\d+)?)(?!\s*(?:am|pm|weeks?|days?|months?|hafte|din)\b){_LETTER_AFTER})",
        lower,
    )

    price_span = None
    qty_span = None
    if dollar_match:
        val = _clean_num_str(next(g for g in dollar_match.groups() if g is not None))
        price = f"${val}"
        currency_symbol = "$"
        currency_spoken = "dollars"
        excluded_spans.append(dollar_match.span())
        price_span = dollar_match.span()
    elif rupee_match:
        val = _clean_num_str(next(g for g in rupee_match.groups() if g is not None))
        price = f"₹{val}"
        currency_symbol = "₹"
        currency_spoken = "rupaye"
        excluded_spans.append(rupee_match.span())
        price_span = rupee_match.span()
    elif price_kw_before and not _overlaps(price_kw_before.span(1), excluded_spans):
        val = _clean_num_str(price_kw_before.group(1))
        price = f"₹{val}"
        currency_symbol = "₹"
        currency_spoken = "rupaye"
        excluded_spans.append(price_kw_before.span())
        price_span = price_kw_before.span()
    elif price_kw_after and not _overlaps(price_kw_after.span(1), excluded_spans):
        val = _clean_num_str(price_kw_after.group(1))
        price = f"₹{val}"
        currency_symbol = "₹"
        currency_spoken = "rupaye"
        excluded_spans.append(price_kw_after.span())
        price_span = price_kw_after.span()
    elif price_at_or_each and not _overlaps(price_at_or_each.span(), excluded_spans):
        val = _clean_num_str(next(g for g in price_at_or_each.groups() if g is not None))
        price = f"₹{val}"
        currency_symbol = "₹"
        currency_spoken = "rupaye"
        excluded_spans.append(price_at_or_each.span())
        price_span = price_at_or_each.span()
    else:
        # "1 saree ka 2500" / "1 ka 2500" / "3500 1 piece ka": the number beside "one ... ka" is the price of ONE piece
        one_ka = next((m for m in _ONE_KA_PRICE_RE.finditer(lower)
                       if not _overlaps(m.span(m.lastindex or 1), excluded_spans)), None)
        if one_ka:
            price = f"₹{_clean_num_str(next(g for g in one_ka.groups() if g is not None))}"
            excluded_spans.append(one_ka.span(one_ka.lastindex or 1))
            price_span = one_ka.span(one_ka.lastindex or 1)

    # "एक पीस का दाम 800, आठ साड़ियां" / "ek piece ka rate 500, 2 sarees": the "1 piece" is the unit the
    # RATE refers to, not the quantity. Exclude it so the real quantity (8 / 2) is found.
    excluded_spans.extend(unit_rate_reference_spans(lower))

    # Quantity / MOQ detection across all scripts
    qty_re = re.compile(
        rf"(?:minimum\s+order|moq|min\s+order|quantity|order)?\s*(\d+)\s*"
        rf"(?:(?:banarasi|silk|handloom)\s+)?"
        rf"(पीस(?:ेस|ेज|ांच[ाीे]?)?|नग|साड(?:ी|्या|्यांच[ाीे]|्यांना|ियां|ियाँ|ियों)|मीटर|सेट|"
        rf"પીસ|નંગ|સાડીઓ?|મીટર|સેટ|"
        rf"பீஸ்கள்|பீஸ்|சேலைகள்|சேலை|పీసులు|పీస్|చీరలు|చీర|পিস|শাড়ি|ಪೀಸ್|ಸೀರೆಗಳು|ಸೀರೆ|പീസ്|സാരികൾ|സാരി|"
        rf"pieces?|pcs?|units?|sarees?|stoles?|dupatt(?:as?|e|aa|ey)|shawls?|shaals?|kurt(?:as?|e|is?|ies)|स्टोल|दुपट्ट[ाे]|शॉल|शाल|कुर्त[ाेी]|meters?|metres?|sets?|kg|export\s+cartons?|yards?|fabric\s+bolts?)"
        rf"{_LETTER_AFTER}",
    )
    # "ek saree ka 2500, pachees saree": the "1 saree" is the rate's unit, so prefer any other quantity; alone it may be the quantity
    one_ka = one_ka_spans(lower)
    # "dupatta 2 meter ka hai, 40 dupatte": a size (meter / yard / kg) yields to a count said elsewhere
    qty_candidates = [m for m in qty_re.finditer(lower) if not _overlaps(m.span(1), excluded_spans)]
    qty_match = next((m for m in qty_candidates if not _overlaps(m.span(1), one_ka) and not _is_measure_unit(m.group(2))), None) or next(
        (m for m in qty_candidates if not _overlaps(m.span(1), one_ka)), None) or next(iter(qty_candidates), None)
    # A reply may carry the buyer's quantity: then "1 stole ka" is only the rate's unit (see _apply_buyer_context)
    qty_from_rate_unit = bool(qty_match and _overlaps(qty_match.span(1), one_ka))
    quantity = None
    if qty_match and not _overlaps(qty_match.span(1), excluded_spans):
        q_num = qty_match.group(1)
        q_unit = qty_match.group(2)
        if q_unit in _CANONICAL_QTY_UNITS:
            singular, plural = _CANONICAL_QTY_UNITS[q_unit]
            q_unit = singular if q_num == "1" else plural
        elif q_unit.startswith("पीस") or q_unit == "नंग":
            q_unit = "piece" if q_num == "1" else "pieces"
        elif q_unit.startswith("साड") or q_unit.startswith("સાડી"):
            q_unit = "saree" if q_num == "1" else "sarees"
        elif re.fullmatch(_GARMENT_UNIT, q_unit):
            q_unit = "piece" if q_num == "1" else "pieces"
        elif q_num != "1" and q_unit in ("piece", "unit", "saree", "meter", "metre", "set", "yard"):
            q_unit = f"{q_unit}s"
        quantity = f"{q_num} {q_unit}"
        excluded_spans.append(qty_match.span())
        qty_span = qty_match.span()

    # Implicit connector-based INR price
    if price is None:
        price_connector = re.search(
            rf"(\d+(?:\.\d+)?)\s*(?:का|की|के|में|म|च्या|चा|ची|चे|ला|मध्ये|वाला|वाली|वाले|ના|ની|નું|માં|ka|ki|ke|mein|me|wala|wali|wale){_LETTER_AFTER}"
            rf"(?!\s*(?:रेट|rate|कीमत|किमत|किंमत|दाम|दर|price|cost|भाव|प्राइस|કિંમત|રેટ){_LETTER_AFTER})",
            lower,
        )
        if price_connector and not _overlaps(price_connector.span(1), excluded_spans):
            val = price_connector.group(1)
            price = f"₹{val}"
            currency_symbol = "₹"
            currency_spoken = "rupaye"
            excluded_spans.append(price_connector.span())
            price_span = price_connector.span()

    # Implicit Quantity fallback (skip stray numbers inside pure slang without commercial units/terms)
    has_slang_noise = any(
        w in lower
        for w in ("jhakas", "zhakas", "झकास", "bakwas", "बकवास", "fokat", "फोकट", "timepass", "टाइमपास", "ek number")
    )
    if trace is None and quantity is None and not (has_slang_noise and price is None and timeline is None and product == DEFAULT_PRODUCT):
        for num_match in re.finditer(r"(?<!\d\.)\b\d+\b(?!\.\d)", lower):
            if not _overlaps(num_match.span(), excluded_spans):
                q_num = num_match.group(0)
                quantity = f"{q_num} {'piece' if q_num == '1' else 'pieces'}"
                break

    if trace is not None:
        trace.update({
            "lower": lower, "price_span": price_span, "qty_span": qty_span, "excluded": list(excluded_spans),
            "leftover": [m.span() for m in re.finditer(r"(?<!\d\.)\b\d+(?:\.\d+)?\b(?!\.\d)", lower)
                         if not _overlaps(m.span(), excluded_spans)],
        })

    # Is the price per piece or for the whole order? (app/basis.py has the lexicon.) With quantity > 1 and no
    # cue either way it is genuinely unclear: flag it and let the API ask, never silently pick one.
    basis_cue = price_basis_cue(lower)
    price_scope = "total" if (price and quantity and basis_cue == "total") else "unit"
    _qty_num = re.match(r"\d+(?:\.\d+)?", quantity or "")
    needs_price_basis = bool(price and _qty_num and float(_qty_num.group(0)) > 1 and basis_cue is None)

    specs: List[str] = []
    if "metallic zari thread" in lower and product != "metallic zari thread":
        specs.append("Metallic zari thread")
    if "warp and weft" in lower:
        specs.append("Warp and weft construction")

    polite = any(w in lower for w in ["polite", "formal", "respect", "warm", "namaste", "please"])
    is_moq = bool(
        re.search(
            r"(?:\bmoq\b|minimum\s+(?:order|qty|quantity|pieces|pcs|units?|sarees?|stoles?|dupatt(?:as?|e|aa|ey)|shawls?|shaals?|kurt(?:as?|e|is?|ies)|स्टोल|दुपट्ट[ाे]|शॉल|शाल|कुर्त[ाेी]|items?)|"
            r"min\.?\s*(?:order|qty|quantity)|\bminimum\s+\d+\s*(?:पीस|नग|साड़ी|साडी|પીસ|pieces?|pcs?|units?|sarees?|stoles?|dupatt(?:as?|e|aa|ey)|shawls?|shaals?|kurt(?:as?|e|is?|ies)|स्टोल|दुपट्ट[ाे]|शॉल|शाल|कुर्त[ाेी])?|"
            r"(?:न्यूनतम|कम[\s\-]*से[\s\-]*कम|कम\s+तै\s+कम|किमान|कमीत[\s\-]*कमी|ન્યૂનતમ|ન્યુનતમ|ઓછામાં\s+ઓછ[ાોીું])\s+"
            r"(?:ऑर्डर|आर्डर|गिनती|मात्रा|संख्या|જથ્થો|ઓર્ડર|\d+\s*(?:पीस|नग|साड़ी|साडी|સાડી|પીસ|pieces?|pcs?|units?|sarees?)))",
            lower,
            re.I,
        )
    )
    stance: Optional[str] = None
    if any(k in lower for k in ("bank", "बैंक", "upi", "यूपीआई", "account", "खाता", "gpay", "phonepe", "payment details")):
        stance = "payment_details"
    elif any(
        k in lower
        for k in (
            "kam se kam", "कम से कम", "कम तै कम", "कमीत कमी", "is se kam", "इससे कम",
            "से कम नहीं", "से कम नही", "कम नहीं होगा", "कम नही होगा", "या तै कम", "यापेक्षा कमी",
            "final price", "फाइनल", "last price", "discount", "डिस्काउंट", "nahi hoga",
            "नहीं होगा", "नही होगा", "nahi chalega", "नहीं चलेगा", "नही चलेगा",
            "कोनी होवै", "नाही जमणार", "best price",
            "ઓછું નહીં", "છેલ્લો ભાવ", "આનાથી ઓછું", "મળશે નહીં",
        )
    ):
        stance = "counter"
    elif any(
        k in lower
        for k in (
            "manzoor", "मंजूर", "मंज़ूर", "मंजूर आहे", "मंज़ूर सै", "ok deal", "order confirm",
            "ऑर्डर पक्का", "हम तैयार हैं", "तैयार हैं", "तयार आहे", "तैयार सूं",
            "पक्का है", "सही है", "बरोबर आहे", "ठीक सै", "deal ok", "accept",
            "મંજૂર છે", "તૈયાર છીએ", "બરાબર છે", "પાક્કું છે",
        )
    ):
        stance = "accept"

    extracted = {
        "product": product,
        "quantity": quantity,
        "quantity_from_rate_unit": qty_from_rate_unit,
        "price": price,
        "currency_symbol": currency_symbol,
        "currency_spoken": currency_spoken,
        "timeline": timeline,
        "timeline_hindi": timeline_hindi,
        "specs": specs,
        "polite": polite,
        "stance": stance,
        "is_moq": is_moq,
        "price_scope": price_scope,
        "price_basis_cue": basis_cue,
        "price_basis_confirmed": False,
        "needs_price_basis": needs_price_basis,
        **sanity.scan_amounts(lower),      # stated unit price + lot total, a minus sign, a "free" word (V1: app/sanity.py)
        **deadline_entities(deadline_info),
    }
    # Spoken-number lock: numbers said but not used anywhere in the terms (checked against the raw words, not the parse)
    extracted["unused_numbers"] = sanity.unused_numbers(lower, extracted)
    return extracted


def _with_defaults(entities: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Make client-supplied entities safe to compose from (missing keys -> defaults)."""
    base: Dict[str, Any] = {
        "product": DEFAULT_PRODUCT,
        "quantity": None,
        "price": None,
        "currency_symbol": "₹",
        "currency_spoken": "rupaye",
        "timeline": None,
        "timeline_hindi": None,
        "specs": [],
        "polite": False,
        "stance": None,
        "is_moq": False,
        "price_scope": "unit",
        "price_basis_cue": None,        # "unit" | "total" | None: what the artisan actually said
        "price_basis_confirmed": False,  # True once the artisan answered "per piece or total?"
        "needs_price_basis": False,
        "price_basis": None,            # "per_unit" | "total" | "unknown"
        "buyer_lang": None,             # en | hi-deva | hi-latn | mr | gu | ta | te | bn | kn | ml | other
        "buyer_lang_code": None,        # en | hi | mr | gu | ... (what "reply in the buyer's language" resolves to)
        **DEADLINE_DEFAULTS,
        "buyer_need": None,  # what the BUYER requires (date / duration / urgent): never the artisan's own promise
        "floor_check": None,            # set when the unit price is under the artisan's floor (app/floor.py)
        "floor_confirmed_price": None,  # the unit price the artisan explicitly agreed to sell below the floor
        "stated_unit_price": None,      # V1: the per-piece price, when a lot total was ALSO said (digits as spoken)
        "stated_total": None,           # V1: the lot total that was said next to a per-piece price
        "negative_number": False,       # V1: a minus sign or "minus" was said
        "free_words": False,            # V1: "free" / "muft" was said
        "sanity_check": None,           # V1: the first thing that does not add up (app/sanity.py), None when all is well
        "sanity_confirmed": [],         # V1: the kinds the artisan confirmed ("yes, that is right") for the current numbers
        "unused_numbers": [],           # spoken-number lock: numbers said that the terms do not use (app/sanity.py)
        "second_opinion": None,         # a disagreeing independent reading (LLM_ASSIST) awaiting the artisan's pick
        "buyer_second_opinion": None,   # the same for the BUYER's message this reply answers (kept through edits)
        "is_question": False,           # clarifying question from artisan (not a binding quote)
        "question_text": "",
    }
    base.update({k: v for k, v in (entities or {}).items() if k in base})
    if not isinstance(base["specs"], list):
        base["specs"] = []
    if not isinstance(base["sanity_confirmed"], list):
        base["sanity_confirmed"] = []
    return base


def _merge_entities(previous: Dict[str, Any], new: Dict[str, Any]) -> Dict[str, Any]:
    merged = _with_defaults(previous)
    if new["product"] != DEFAULT_PRODUCT:
        merged["product"] = new["product"]
    merged["unused_numbers"] = list(new.get("unused_numbers") or [])   # only what THIS edit said and did not use
    merged["second_opinion"] = None     # a spoken edit replaces the reading the second opinion was about
    if new["quantity"] or new["price"]:
        # new numbers are checked afresh: what was confirmed for the old ones no longer counts
        merged["sanity_confirmed"] = []
        merged["stated_unit_price"], merged["stated_total"] = new.get("stated_unit_price"), new.get("stated_total")
        merged["negative_number"], merged["free_words"] = bool(new.get("negative_number")), bool(new.get("free_words"))
    if new["quantity"]:
        merged["quantity"] = new["quantity"]
    if new["price"]:
        merged["price"] = new["price"]
        merged["currency_symbol"] = new["currency_symbol"]
        merged["currency_spoken"] = new["currency_spoken"]
        if new.get("price_basis_cue"):  # only re-decide the basis when the edit actually says it
            merged["price_scope"] = new.get("price_scope", "unit")
            merged["price_basis_cue"] = new["price_basis_cue"]
            merged["price_basis_confirmed"] = False
    if new["timeline"]:
        merged["timeline"] = new["timeline"]
        merged["timeline_hindi"] = new["timeline_hindi"]
    merged["specs"] = list(dict.fromkeys(merged["specs"] + new["specs"]))
    if new["polite"]:
        merged["polite"] = True
    if new.get("stance"):
        merged["stance"] = new["stance"]
    if new.get("is_moq"):
        merged["is_moq"] = True
    if new.get("deadline_kind"):  # a newly spoken deadline replaces the old one
        for key in DEADLINE_DEFAULTS:
            if key != "urgent":
                merged[key] = new.get(key, DEADLINE_DEFAULTS[key])
    if new.get("urgent"):
        merged["urgent"] = True
    return merged


# ---------------------------------------------------------------------------
# Order total calculation (Quantity x Unit Price + optional GST)
# ---------------------------------------------------------------------------
def _format_number(val: Any, indian: bool = False) -> str:
    """Thousands-grouped text of a number. A Decimal stays exact (the spoken digits are never rounded through a float)."""
    whole = val == val.to_integral_value() if isinstance(val, Decimal) else val.is_integer()
    if whole:
        n = int(val)
        s = str(n)
        if not indian or len(s) <= 3:
            return s
        last3 = s[-3:]
        rest = s[:-3]
        groups = []
        while len(rest) > 2:
            groups.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.append(rest)
        return ",".join(reversed(groups)) + "," + last3
    return f"{val:,.2f}"


def compute_order_total(
    quantity: Optional[str],
    price: Optional[str],
    gst_percent: float = 0.0,
    price_scope: str = "unit",
) -> Optional[Dict[str, Any]]:
    """Compute Quantity x Unit Price (or direct lot total if price_scope == 'total') + optional GST."""
    if not price:
        return None
    pm = re.match(r"([₹$])\s*(\d+(?:\.\d+)?)", price.strip())
    if not pm:
        return None
    sym = pm.group(1)
    unit_val = Decimal(pm.group(2))                      # Decimal, never float: the digits that were spoken are the digits used
    if price_scope == "total":
        subtotal = unit_val
    else:
        if not quantity:
            return None
        qm = re.match(r"(\d+(?:\.\d+)?)\s*(.+)", quantity.strip())
        if not qm:
            return None
        subtotal = Decimal(qm.group(1)) * unit_val
    gst_pct = max(0.0, min(28.0, float(gst_percent or 0.0)))
    gst_dec = Decimal(str(gst_pct))
    cents = Decimal("0.01")
    gst_amount = (subtotal * gst_dec / Decimal(100)).quantize(cents, rounding="ROUND_HALF_UP") if gst_pct > 0 else Decimal(0)
    grand_total = (subtotal + gst_amount).quantize(cents, rounding="ROUND_HALF_UP")
    indian = sym == "₹"
    return {
        "currency_symbol": sym,
        "subtotal": float(subtotal),                     # the numbers stay floats in the JSON (unchanged shape) ...
        "gst_percent": gst_pct,
        "gst_amount": float(gst_amount),
        "grand_total": float(grand_total),
        "plain_total": f"{sym}{sanity.plain(grand_total)}",       # ... the TEXT is built from the exact Decimal
        "formatted_subtotal": f"{sym}{_format_number(subtotal, indian=indian)}",
        "formatted_total": f"{sym}{_format_number(grand_total, indian=indian)}",
    }


# ---------------------------------------------------------------------------
# Unknown-slang / unclear-input gate
# ---------------------------------------------------------------------------
def _has_commercial_entities(entities: Dict[str, Any]) -> bool:
    return bool(
        entities["product"] != DEFAULT_PRODUCT
        or entities["quantity"]
        or entities["price"]
        or entities["timeline"]
        or entities.get("deadline_kind")
    )


def _needs_clarification(
    entities: Dict[str, Any],
    processed_text: str,
    is_edit: bool = False,
    buyer_context: Optional[Dict[str, Any]] = None,
) -> bool:
    """True when we must NOT draft a quote and should ask the artisan to repeat."""
    has_ctx = bool(buyer_context and _has_commercial_entities(_with_defaults(buyer_context)))
    recognized = (
        _has_commercial_entities(entities)
        or (is_edit and (entities["polite"] or entities.get("urgent")))
        or (has_ctx and bool(entities.get("stance")))
    )
    if not recognized:
        return True
    flagged = bool(_UNCLEAR_MARKER.search(processed_text))
    return flagged and not (entities["quantity"] or entities["price"])


# ---------------------------------------------------------------------------
# Localized read-back (what the artisan HEARS), built from structured entities
# ---------------------------------------------------------------------------
def _unit_key(raw: str) -> str:
    unit = re.sub(r"\s+", " ", raw.strip().lower())
    unit = {"pcs": "piece", "pc": "piece", "metre": "meter", "metres": "meter"}.get(unit, unit)
    return unit if unit == "kg" else unit.rstrip("s")


def _localize_quantity(quantity: str, pack: Dict[str, Any]) -> str:
    m = re.match(r"(\d+)\s+(.+)", quantity.strip())
    if not m:
        return quantity
    n = m.group(1)
    unit_map = pack.get("units") or pack.get("qty_units") or {}
    entry = unit_map.get(_unit_key(m.group(2)))
    if isinstance(entry, tuple):
        word = entry[0] if n == "1" else entry[1]
    else:
        word = entry
    return f"{n} {word}" if word else quantity


def _localize_price(price: str, pack: Dict[str, Any]) -> str:
    if price.startswith("$"):
        return f"{price[1:]} {pack['dollars']}"
    if price.startswith("₹"):
        return f"{price[1:]} {pack['rupees']}"
    return price


def _localize_timeline(timeline: str, pack: Dict[str, Any]) -> str:
    m = re.match(r"(\d+(?:\.\d+)?)\s+(week|day|month)s?$", timeline.strip().lower())
    if not m:
        return timeline
    singular, plural = pack["time_units"][m.group(2)]
    return f"{m.group(1)} {singular if m.group(1) == '1' else plural}"


def _price_basis_pending(e: Dict[str, Any]) -> bool:
    """True when a price with quantity > 1 has no per-piece / total cue and has not been answered yet."""
    qty = re.match(r"\d+(?:\.\d+)?", str(e.get("quantity") or ""))
    return bool(
        e.get("price")
        and qty
        and float(qty.group(0)) > 1
        and not e.get("price_basis_cue")
        and not e.get("price_basis_confirmed")
    )


def _short_amount(value: float) -> str:
    return str(int(round(value))) if value >= 100 else f"{value:.2f}".rstrip("0").rstrip(".")


def _basis_sentences(e: Dict[str, Any], lang: str) -> List[str]:
    """Spoken sentences that make the basis explicit and say the DERIVED numbers were calculated by the app.

    total quote  -> "this is the total for 3 sarees" + "about X for one saree: the app calculated this"
    per-piece    -> "the total was calculated by the app"
    """
    lang = _normalize_lang(lang)
    qty = re.match(r"(\d+(?:\.\d+)?)\s+(.+)", str(e.get("quantity") or "").strip())
    if not e.get("price") or not qty or float(qty.group(1)) <= 1 or _price_basis_pending(e):
        return []
    pack, bp = LANG_PACKS[lang], basis_pack(lang)
    if e.get("price_scope") == "total":
        out = [bp["total_for"].format(qty=_localize_quantity(e["quantity"], pack))]
        pm = re.match(r"([₹$€£])\s*(\d+(?:\.\d+)?)", e["price"])
        if pm:
            per = float(pm.group(2)) / float(qty.group(1))
            out.append(
                bp["per_one"].format(
                    one=_localize_quantity(f"1 {qty.group(2)}", pack),
                    price=_localize_price(f"{pm.group(1)}{_short_amount(per)}", pack),
                )
            )
        return out
    return [bp["derived_total"]]


def basis_snippets(entities: Optional[Dict[str, Any]], lang: str = DEFAULT_LANG) -> List[str]:
    """Read-back sentences that contain app-derived numbers; verification must ignore them."""
    return _basis_sentences(_with_defaults(entities), lang)


def build_price_basis_choice(entities: Optional[Dict[str, Any]], lang: str = DEFAULT_LANG) -> Optional[Dict[str, Any]]:
    """The forced-choice question: "₹40,000 per piece, or total for 3 sarees?" (None when not needed)."""
    e = _with_defaults(entities)
    if not _price_basis_pending(e):
        return None
    lang = _normalize_lang(lang)
    pack, bp = LANG_PACKS[lang], basis_pack(lang)
    pm = re.match(r"([₹$€£])\s*(\d+(?:\.\d+)?)", e["price"])
    qm = re.match(r"(\d+(?:\.\d+)?)", e["quantity"])
    amount, qty_n = float(pm.group(2)), float(qm.group(1))
    price_en = f"{pm.group(1)}{_format_number(amount, indian=pm.group(1) == '₹')}"
    price_local = _localize_price(e["price"], pack)
    qty_local = _localize_quantity(e["quantity"], pack)
    return {
        "term": "price_basis",
        "kind": "price_basis",
        "heard_value": int(amount) if amount.is_integer() else amount,
        "twin_value": int(qty_n) if qty_n.is_integer() else qty_n,
        "spoken_question": bp["question"].format(price=price_local, qty=qty_local),
        "question_en": f"{price_en} per piece, or total for {e['quantity']}?",
        "options": [
            {"value": "unit", "label": bp["opt_unit"].format(price=price_local, qty=qty_local), "label_en": f"{price_en} per piece"},
            {"value": "total", "label": bp["opt_total"].format(price=price_local, qty=qty_local), "label_en": f"{price_en} total for {e['quantity']}"},
        ],
    }


def _plain_amount(value: float) -> str:
    return str(int(value)) if float(value).is_integer() else f"{float(value):.2f}"


def _evaluate_entity_floor(
    e: Dict[str, Any], floors: Optional[List[Dict[str, Any]]], pending: bool, is_lot_total: bool
) -> Optional[Dict[str, Any]]:
    """The floor facts when this quote's UNIT price is under the artisan's floor (None otherwise).

    A lot total is divided by the quantity first; while "per piece or total?" is still open nothing is
    compared (the question comes first), so a floor warning is never based on a guess.
    """
    if not floors or pending:
        return None
    pm = re.match(r"([₹$])\s*(\d+(?:\.\d+)?)", str(e.get("price") or ""))
    if not pm:
        return None
    symbol, amount, derived = pm.group(1), float(pm.group(2)), False
    if is_lot_total:
        qm = re.match(r"\d+(?:\.\d+)?", str(e.get("quantity") or ""))
        qty = float(qm.group(0)) if qm else 0.0
        if qty < 1:
            return None
        amount, derived = amount / qty, qty > 1
    info = evaluate_floor(floors, e.get("product"), "INR" if symbol == "₹" else "USD", amount, e.get("floor_confirmed_price"))
    if info:
        info.update({"symbol": symbol, "derived": derived})
    return info


def floor_warning_sentence(entities: Optional[Dict[str, Any]], lang: str = DEFAULT_LANG) -> str:
    """The spoken floor warning ("careful! ₹600 is under your ₹650 minimum"); empty when nothing to confirm."""
    fc = (entities or {}).get("floor_check")
    if not fc or not fc.get("needs_confirm"):
        return ""
    lang = _normalize_lang(lang)
    pack, fp = LANG_PACKS[lang], floor_pack(lang)
    sym = fc.get("symbol") or ("₹" if fc.get("currency") == "INR" else "$")
    return fp["warn"].format(
        price=_localize_price(f"{sym}{_plain_amount(fc['price'])}", pack),
        floor=_localize_price(f"{sym}{_plain_amount(fc['floor'])}", pack),
    )


def build_floor_choice(entities: Optional[Dict[str, Any]], lang: str = DEFAULT_LANG) -> Optional[Dict[str, Any]]:
    """The forced choice for a below-floor price: sell anyway (explicit yes) or change the price."""
    fc = (entities or {}).get("floor_check")
    if not fc or not fc.get("needs_confirm"):
        return None
    lang = _normalize_lang(lang)
    pack, fp = LANG_PACKS[lang], floor_pack(lang)
    sym = fc.get("symbol") or ("₹" if fc.get("currency") == "INR" else "$")
    price_local = _localize_price(f"{sym}{_plain_amount(fc['price'])}", pack)
    price_en, floor_en = floor_money_text(sym, fc["price"]), floor_money_text(sym, fc["floor"])
    return {
        "term": "floor_guard",
        "kind": "floor_guard",
        "heard_value": fc["price"],
        "twin_value": fc["floor"],
        "spoken_question": f"{floor_warning_sentence(entities, lang)} {fp['ask']}",
        "question_en": f"{price_en} is below your {floor_en} floor. Sell at this price anyway?",
        "options": [
            {"value": "override", "label": fp["opt_override"].format(price=price_local), "label_en": f"Yes, sell at {price_en}"},
            {"value": "edit", "label": fp["opt_edit"], "label_en": "No, I will change the price"},
        ],
    }


def floor_snippets(entities: Optional[Dict[str, Any]], lang: str = DEFAULT_LANG) -> List[str]:
    """The floor warning sentence mentions the artisan's own floor: verification must not read it as a quote term."""
    line = floor_warning_sentence(entities, lang)
    return [line] if line else []


def floor_saved_text(product: Optional[str], amount: float, currency: str, lang: str = DEFAULT_LANG) -> Dict[str, str]:
    """Spoken + English confirmation that a floor was stored."""
    lang = _normalize_lang(lang)
    pack, fp = LANG_PACKS[lang], floor_pack(lang)
    key = floor_norm_product(product)
    sym = "$" if currency.upper() == "USD" else "₹"
    name_local = fp["all"] if key == FLOOR_ALL_PRODUCTS else pack["products"].get(key, key)
    spoken = fp["saved"].format(product=name_local, floor=_localize_price(f"{sym}{_plain_amount(amount)}", pack))
    name_en = "all products" if key == FLOOR_ALL_PRODUCTS else key
    return {"spoken": spoken, "english": f"Floor saved: never below {floor_money_text(sym, amount)} for {name_en}."}


def split_floor_command(text: str) -> Optional[Dict[str, Any]]:
    """Detect "never below 650" / "650 se kam nahi" BEFORE normal parsing (otherwise 650 reads as a quantity).

    Returns None when the text is not a floor command, else the amount/currency, the product named in the
    command (or None), the text left over, and whether that leftover is itself a quote or an edit.
    """
    processed, _ = _preprocess_transcript(text)
    cmd, rest = strip_floor_command(processed)
    if not cmd:
        return None
    ents = _extract_entities(rest) if rest else None
    has_terms = bool(
        ents and (ents["quantity"] or ents["price"] or ents["timeline"] or ents.get("deadline_kind") or ents.get("stance"))
    )
    product = ents["product"] if ents and ents["product"] != DEFAULT_PRODUCT else None
    return {
        "amount": cmd["amount"],
        "currency": cmd["currency"],
        "product": product,
        "rest": rest,
        "has_terms": has_terms,
    }


_QUESTION_READBACK_END = {
    "en": "This is a question for the buyer, not a final quote. Use Ask the buyer to send it.",
    "hi": "यह खरीदार से पूछने का सवाल है, पक्का भाव नहीं। भेजने के लिए ऊपर खरीदार से पूछें दबाएँ।",
    "mr": "हा खरेदीदाराला विचारण्याचा प्रश्न आहे, पक्के कोटेशन नाही. पाठवण्यासाठी वर खरेदीदाराला विचारा दाबा.",
    "hr": "यो खरीदार तै पूछण का सवाल सै, पक्का भाव कोनी। भेजण खातर ऊपर खरीदार तै पूछो दबाओ।",
    "gu": "આ ખરીદનારને પૂછવાનો પ્રશ્ન છે, પાકું કોટેશન નથી. મોકલવા ઉપર ખરીદનારને પૂછો દબાવો.",
    "kn": "ಇದು ಖರೀದಿದಾರರನ್ನು ಕೇಳುವ ಪ್ರಶ್ನೆಯಾಗಿದೆ, ಅಂತಿಮ ಬೆಲೆಯಲ್ಲ. ಕಳುಹಿಸಲು ಮೇಲೆ ಖರೀದಿದಾರರನ್ನು ಕೇಳಿ ಒತ್ತಿ.",
}


def _build_readback(entities: Dict[str, Any], lang: str, gst_percent: float = 0.0) -> str:
    """Spoken verification read-back in the artisan's native script (including order total)."""
    pack = LANG_PACKS[_normalize_lang(lang)]
    e = _with_defaults(entities)
    parts: List[str] = []

    if e["product"] != DEFAULT_PRODUCT:
        parts.append(pack["product"].format(pack["products"].get(e["product"], e["product"])))
    if e["specs"]:
        parts.append(pack["spec"].format(", ".join(pack["specs"].get(s, s) for s in e["specs"])))
    if e["quantity"]:
        qty_template = pack.get("moq_qty", pack["qty"]) if e.get("is_moq") else pack["qty"]
        parts.append(qty_template.format(_localize_quantity(e["quantity"], pack)))
    is_lot_total = e.get("price_scope") == "total"
    pending = _price_basis_pending(e)
    if pending:
        is_lot_total = False
    if e["price"] and pending:
        # never claim "per piece" or compute a total while it is genuinely unclear
        parts.append(basis_pack(_normalize_lang(lang))["pending"].format(price=_localize_price(e["price"], pack)))
    elif e["price"] and not is_lot_total:
        parts.append(pack["price"].format(_localize_price(e["price"], pack)))
    total_info = None if pending else compute_order_total(
        e["quantity"],
        e["price"],
        gst_percent=gst_percent,
        price_scope="total" if is_lot_total else "unit",
    )
    if total_info and "total" in pack:
        parts.append(pack["total"].format(_localize_price(total_info["plain_total"], pack)))
    if total_info:
        parts.extend(_basis_sentences(e, lang))
    if e["timeline"]:
        parts.append(pack["time"].format(_localize_timeline(e["timeline"], pack)))
    deadline_sentence = localize_deadline_sentence(e, _normalize_lang(lang))
    if deadline_sentence:
        parts.append(deadline_sentence)
    if e.get("urgent"):
        parts.append(localize_urgent_sentence(_normalize_lang(lang)))
    need = e.get("buyer_need")
    if need:
        verdict = localize_buyer_need_sentence(
            need,
            assess_delivery(need, timeline_to_days(e.get("timeline")), e.get("deadline_iso")),
            _normalize_lang(lang),
        )
        if verdict:
            parts.append(verdict)
    floor_line = floor_warning_sentence(e, lang)
    if floor_line:
        parts.append(floor_line)

    if not parts:
        return pack["no_parts"]
    if e.get("is_question"):
        end = _QUESTION_READBACK_END.get(_normalize_lang(lang), _QUESTION_READBACK_END["en"])
        return pack["intro"].format(joined=pack["sep"].join(parts)) + end
    return pack["intro"].format(joined=pack["sep"].join(parts)) + pack["confirm"]


def render_readback(entities: Dict[str, Any], lang: str = DEFAULT_LANG, gst_percent: float = 0.0) -> str:
    """Public helper: re-render the read-back for existing entities in another language."""
    return _build_readback(entities, lang, gst_percent=gst_percent)


def regenerate_draft_from_entities(
    entities: Dict[str, Any],
    raw_transcript: str = "",
    lang: str = DEFAULT_LANG,
    shop_profile: Optional[Dict[str, Any]] = None,
    glossary_applied: Optional[List[str]] = None,
    mode: str = "local_fallback",
) -> Dict[str, Any]:
    """Re-compose English draft, readback, highlights, and order total from updated entities."""
    return _compose_from_entities(
        entities,
        raw_transcript,
        glossary_applied=glossary_applied or [],
        mode=mode,
        lang=lang,
        shop_profile=shop_profile,
    )


# ---------------------------------------------------------------------------
# One result builder => identical JSON schema from every engine / code path
# ---------------------------------------------------------------------------
def _build_result(
    *,
    english_draft: str,
    readback: str,
    highlights: List[str],
    entities: Dict[str, Any],
    confidence_warning: Optional[str],
    mode: str,
    glossary_applied: List[str],
    needs_clarification: bool,
    lang: str,
    order_total: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    return {
        "english_draft": english_draft,
        "local_readback": readback,
        "hindi_readback": readback,
        "highlights": highlights,
        "entities": entities,
        "order_total": order_total,
        "confidence_warning": confidence_warning,
        "mode": mode,
        "glossary_applied": glossary_applied,
        "needs_clarification": needs_clarification,
        "lang": lang,
        "is_question": bool(entities.get("is_question")),
    }


def _clarification_result(
    entities: Dict[str, Any], glossary_applied: List[str], mode: str, lang: str
) -> Dict[str, Any]:
    lang = _normalize_lang(lang)
    return _build_result(
        english_draft="",
        readback=LANG_PACKS[lang]["clarify"],
        highlights=[],
        entities=entities,
        confidence_warning=CLARIFY_ENGLISH,
        mode=mode,
        glossary_applied=glossary_applied,
        needs_clarification=True,
        lang=lang,
    )


def _compose_from_entities(
    entities: Dict[str, Any],
    raw_transcript: str,
    glossary_applied: Optional[List[str]] = None,
    mode: str = "local_fallback",
    lang: str = DEFAULT_LANG,
    shop_profile: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    lang = _normalize_lang(lang)
    entities = _with_defaults(entities)
    profile = shop_profile or {}
    gst_percent = float(profile.get("gst_percent") or 0.0)
    product = entities["product"]
    quantity = entities["quantity"]
    price = entities["price"]
    timeline = entities["timeline"]
    specs = entities["specs"]
    polite = entities["polite"]
    stance = entities.get("stance")
    is_moq = bool(entities.get("is_moq"))
    is_lot_total = entities.get("price_scope") == "total"

    # Per piece or total? Decided here for every path (fresh quote, edit, carried-over buyer price).
    needs_basis = _price_basis_pending(entities)
    entities["needs_price_basis"] = needs_basis
    if needs_basis:
        is_lot_total = False
    entities["price_basis"] = (
        None if not price else ("unknown" if needs_basis else ("total" if is_lot_total else "per_unit"))
    )

    is_question = bool(entities.get("is_question"))
    order_total = None if (needs_basis or is_question) else compute_order_total(
        quantity,
        price,
        gst_percent=gst_percent,
        price_scope="total" if is_lot_total else "unit",
    )

    # Floor price guard: a unit price under the artisan's own minimum must be confirmed, never sent silently.
    floor_info = None if is_question else _evaluate_entity_floor(entities, profile.get("floors"), needs_basis, is_lot_total)
    entities["floor_check"] = floor_info

    # V1 sanity layer: a total that does not add up, a zero, a minus, an absurd size, or "free": asked about, never quoted.
    entities["sanity_check"] = None if is_question else sanity.evaluate(entities)

    if is_question:
        greeting = "Hello,\n\nQuick question to confirm before sending our final quote:"
    elif stance == "accept":
        greeting = "Hello,\n\nThank you for confirming. We are pleased to accept these terms and proceed with your order."
    elif stance == "counter":
        greeting = "Hello,\n\nThank you for your offer. Considering the handcrafted work involved, here is the best quote we can offer:"
    elif stance == "payment_details":
        greeting = "Hello,\n\nThank you for confirming the order and sharing your address. Please find our order summary below — we are ready to share our bank/UPI payment details:"
    elif polite:
        greeting = "Dear Sir/Madam,\n\nThank you very much for reaching out and showing interest in our craft."
    else:
        greeting = "Hello,\n\nThank you for your inquiry regarding our work."

    # Delivery wording: lead time ("in 2 weeks") and deadline ("by 1 January 2027") are different facts.
    dl_kind = entities.get("deadline_kind")
    dl_label = entities.get("deadline_label")
    dl_readable = bool(dl_kind and dl_label and entities.get("deadline_key") != "invalid")
    if timeline and dl_readable:
        delivery_phrase = f"delivery in {timeline}, required by {dl_label}"
    elif timeline:
        delivery_phrase = f"delivery in {timeline}"
    elif dl_readable:
        delivery_phrase = f"delivery by {dl_label}"
    else:
        delivery_phrase = ""
    tail = f", {delivery_phrase}" if delivery_phrase else ""

    lines = [greeting]
    if is_question:
        q_txt = (entities.get("question_text") or raw_transcript or "").strip().rstrip(".। ")
        if q_txt and not q_txt.endswith("?"):
            q_txt = f"{q_txt}?"
        if q_txt:
            lines.append(f"\n• Question: {q_txt}")
    elif stance is None and not is_moq and (quantity or price):
        if needs_basis:
            lines.append(f"\nWe can supply {quantity}; our price is {price} (per piece or total: to be confirmed){tail}.")
        elif is_lot_total and order_total:
            tot_disp = order_total["formatted_total"]
            if quantity:
                lines.append(f"\nWe can supply {quantity} for a total price of {tot_disp}{tail}.")
            else:
                lines.append(f"\nTotal order price is {tot_disp}{tail}.")
        elif quantity and price:
            lines.append(f"\nWe can supply {quantity} at {price} per piece{tail}.")
        elif quantity:
            lines.append(f"\nWe can supply {quantity}{tail}.")
        else:
            lines.append(f"\nWe can quote {price} per piece{tail}.")

    details = []
    highlights: List[str] = []

    if product != DEFAULT_PRODUCT:
        details.append(f"Product: {product.title()}")

    if specs:
        details.append(f"Specification: {', '.join(specs)}")

    if quantity:
        qty_label = "Minimum Order Quantity (MOQ)" if is_moq else "Quantity"
        details.append(f"{qty_label}: {quantity}")
        highlights.append(quantity)

    if price and needs_basis:
        details.append(f"Price: {price} (per piece or total: to be confirmed)")
        highlights.append(price)
    elif price and not is_lot_total:
        details.append(f"Unit Price: {price} per piece")
        highlights.append(price)

    if order_total:
        if is_lot_total:
            if order_total["gst_percent"] > 0:
                details.append(
                    f"Total Order Price: {order_total['formatted_subtotal']} + {order_total['gst_percent']:g}% GST = {order_total['formatted_total']}"
                )
            else:
                details.append(f"Total Order Price: {order_total['formatted_total']}")
        elif order_total["gst_percent"] > 0:
            details.append(
                f"Estimated Order Total: {order_total['formatted_subtotal']} + {order_total['gst_percent']:g}% GST = {order_total['formatted_total']}"
            )
        else:
            details.append(f"Estimated Order Total: {order_total['formatted_total']}")
        highlights.append(order_total["formatted_total"])
        entities["total_price"] = order_total["plain_total"]
        entities["formatted_total"] = order_total["formatted_total"]

    if timeline:
        details.append(f"Estimated Production Time: {timeline}")
        highlights.append(timeline)

    if dl_kind and dl_label:
        if dl_kind == "date":
            line = f"Delivery By: {dl_label}"
        elif entities.get("deadline_key") == "invalid":
            line = f"Delivery By: {dl_label} (date not clear, to be confirmed)"
        else:
            line = f"Delivery By: {dl_label} (exact date to be confirmed)"
        details.append(line)
        if dl_readable:
            highlights.append(dl_label)
    if entities.get("urgent"):
        details.append("Priority: Urgent (as soon as possible)")

    # The buyer's own deadline, and how our lead time measures up against it.
    buyer_need = entities.get("buyer_need")
    delivery_check = assess_delivery(buyer_need, timeline_to_days(timeline), entities.get("deadline_iso"))
    if delivery_check:
        entities["delivery_check"] = delivery_check
        details.extend(need_english_lines(buyer_need, delivery_check))
        if buyer_need and buyer_need.get("iso") and delivery_check.get("need_label"):
            highlights.append(delivery_check["need_label"])
        if delivery_check.get("basis") == "lead_time" and delivery_check.get("ready_label"):
            highlights.append(delivery_check["ready_label"])

    if stance == "payment_details":
        if profile.get("upi_id"):
            details.append(f"UPI ID: {profile['upi_id']}")
        if profile.get("gstin"):
            details.append(f"GSTIN: {profile['gstin']}")

    if details:
        lines.append("\nHere are the order details:")
        lines.extend([f"• {d}" for d in details])
    else:
        lines.append(f"\nRegarding your message: {raw_transcript.strip()}")

    sign_name = (profile.get("shop_name") or "").strip()
    sign_city = (profile.get("city") or "").strip()
    sign_suffix = f"\n{sign_name}{f' ({sign_city})' if sign_city else ''}" if sign_name else ""

    if is_question:
        closing = f"\nPlease let us know so we can confirm the final quote.\n\nBest regards{sign_suffix}"
    elif stance == "accept":
        closing = f"\nPlease share your shipping details if not already sent so we can start production right away.\n\nWarm regards{sign_suffix}"
    elif stance == "counter":
        closing = f"\nPlease let us know if these revised terms work for you so we can begin right away.\n\nBest regards{sign_suffix}"
    elif stance == "payment_details":
        closing = f"\nKindly confirm once you receive our payment details so we can begin processing your order.\n\nWarm regards{sign_suffix}"
    elif polite:
        closing = f"\nWe would be honoured to work with you. Please let us know if you would like to confirm the order or request samples.\n\nWarm regards{sign_suffix}"
    else:
        closing = f"\nPlease let us know how you would like to proceed or if you need any further details.\n\nBest regards{sign_suffix}"
    lines.append(closing)

    english_draft = "\n".join(lines)

    missing = []
    if not quantity:
        missing.append("quantity")
    if not price:
        missing.append("price")
    if not timeline and not dl_kind and not buyer_need:
        missing.append("lead time or delivery date")

    warnings: List[str] = []
    if needs_basis:
        warnings.append(
            f"Price basis unclear: is {price} per piece, or the total for {quantity}? "
            "Answer the question first; the quote cannot be sent until you do."
        )
    if floor_info:
        warnings.append(
            floor_english_warning(
                floor_info, floor_info["symbol"], " (worked out from the lot total)" if floor_info["derived"] else ""
            )
        )
    if missing:
        joined = missing[0] if len(missing) == 1 else f"{', '.join(missing[:-1])} and {missing[-1]}"
        warnings.append(
            f"Double-check needed: {joined} not clearly detected. "
            "You can add it using 'Edit by Voice'."
        )
    feasibility = check_feasibility(entities, timeline_to_days(timeline))
    if feasibility and not feasibility["fits"]:
        avail = feasibility["available_days"]
        when = "is today or already past" if avail <= 0 else f"is only {avail} day{'s' if avail != 1 else ''} away"
        warnings.append(
            f"Deadline check: delivery is needed by {dl_label}, which {when}, "
            f"but production takes about {feasibility['lead_days']:g} days."
        )
    if entities.get("deadline_confirm") and entities.get("deadline_note"):
        warnings.append(f"Please confirm the delivery date: {entities['deadline_note']}.")
    need_warning = need_english_warning(buyer_need, delivery_check, timeline)
    if need_warning:
        warnings.append(need_warning)
    if is_question:
        confidence_warning = "💬 Question detected (not a final quote) — send via 'Ask the buyer' above instead of confirming a final quote card."
    else:
        confidence_warning = " ".join(warnings) if warnings else None

    return _build_result(
        english_draft=english_draft,
        readback=_build_readback(entities, lang, gst_percent=gst_percent),
        highlights=highlights,
        entities=entities,
        confidence_warning=confidence_warning,
        mode=mode,
        glossary_applied=glossary_applied or [],
        needs_clarification=False,
        lang=lang,
        order_total=order_total,
    )


# ---------------------------------------------------------------------------
# Optional Live LLM & Whisper ASR (strictly optional; Zero-Key fallback always active)
# ---------------------------------------------------------------------------
def _system_prompt(lang: str) -> str:
    pack = LANG_PACKS[lang]
    return (
        "You are Vyapar-Voice, an AI assistant for Indian artisans negotiating with global B2B buyers. "
        "Convert spoken regional Indian input into a polished, concise B2B English reply. "
        "Keep already-normalised Indian trade glossary terms as given (kodi = 20 pieces, darjan = 12 pieces). "
        "Never invent a product, quantity, price or lead time that was not said. "
        "If no identifiable commercial terms exist, set 'needs_clarification' to true and 'english_draft' to ''. "
        "Return ONLY valid JSON with keys: 'english_draft', "
        f"'local_readback' (strictly {pack['script']}-script {pack['name']} with zero Latin letters, reading back stated quantity (or MOQ only if explicitly mentioned), unit price, total order price, and timeline, ending with \"{pack['confirm']}\"), "
        "'highlights' (array), 'confidence_warning' (string or null), 'needs_clarification' (boolean)."
    )


async def _call_openai_llm(
    processed_text: str,
    glossary_applied: List[str],
    lang: str = DEFAULT_LANG,
    previous_draft: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Returns parsed JSON from optional LLM endpoint, or None on missing key / error."""
    api_key = _llm_api_key()
    if not api_key:
        return None

    glossary_note = f"\nTrade terms already converted: {'; '.join(glossary_applied)}" if glossary_applied else ""
    user_content = (
        f"Previous English draft:\n{previous_draft}\n\nUser voice edit instruction: {processed_text}{glossary_note}"
        if previous_draft
        else f"Artisan spoken input: {processed_text}{glossary_note}"
    )

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(
                f"{_openai_base_url()}/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": llm_config.llm_model(),
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {"role": "system", "content": _system_prompt(_normalize_lang(lang))},
                        {"role": "user", "content": user_content},
                    ],
                    "temperature": 0.2,
                },
            )
            resp.raise_for_status()
            data = json.loads(resp.json()["choices"][0]["message"]["content"])
            return data if isinstance(data, dict) else None
    except Exception:
        return None


def _finalize_llm_result(
    data: Dict[str, Any],
    entities: Dict[str, Any],
    processed_text: str,
    glossary_applied: List[str],
    lang: str,
    shop_profile: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    if data.get("needs_clarification") is True:
        return _clarification_result(entities, glossary_applied, "openai_live", lang)

    result = _compose_from_entities(
        entities, processed_text, glossary_applied, mode="openai_live", lang=lang, shop_profile=shop_profile
    )
    # The deterministic draft above is what the artisan is shown unless the model's wording passes the SAME check that guards
    # every reword (app/llm_assist.py validate_reword): the numbers, the currencies and the months are exactly the same and no
    # promise (shipping, discount, guarantee, advance, payment terms) was added. All or nothing: one failure keeps the
    # deterministic draft and read-back, and the model's highlights and warning are never used.
    english = data.get("english_draft")
    readback = data.get("local_readback") or data.get("hindi_readback")
    rejected: List[str] = []
    for label, candidate, deterministic in (
        ("english_draft", english, result["english_draft"]),
        ("local_readback", readback, result["local_readback"]),
    ):
        if candidate is None or (isinstance(candidate, str) and not candidate.strip()):
            continue
        ok, why = llm_assist.validate_reword(deterministic, candidate)
        if not ok:
            rejected.extend(f"{label}: {w}" for w in why)
    if rejected:
        result["mode"] = "local_fallback"
        result["llm_reword"] = {"applied": False, "rejected": rejected}
        return result
    if isinstance(english, str) and english.strip():
        result["english_draft"] = english.strip()
    if isinstance(readback, str) and readback.strip():
        result["local_readback"] = result["hindi_readback"] = readback.strip()
    result["llm_reword"] = {"applied": True, "rejected": []}
    return result


async def transcribe_audio_bytes(
    audio_bytes: bytes,
    mime_type: str = "audio/webm",
    lang: str = DEFAULT_LANG,
) -> Dict[str, Any]:
    """Venue-proof server ASR via Whisper when ASR_API_KEY is set; safe Zero-Key fallback. It reads ONLY the ASR_* settings."""
    api_key = _asr_api_key()
    if not api_key:
        return {
            "ok": False,
            "needs_key_fallback": True,
            "transcript": "",
            "mode": "local_fallback",
            "message": "No ASR API key set — Zero-Key mode uses browser Chrome Web Speech or manual/Quick Test input.",
        }

    ext = "mp4" if "mp4" in mime_type else ("ogg" if "ogg" in mime_type else "webm")
    norm_lang = _normalize_lang(lang)
    whisper_lang = "hi" if norm_lang == "hr" else norm_lang
    try:
        async with httpx.AsyncClient(timeout=25.0) as client:
            resp = await client.post(
                f"{llm_config.asr_base_url()}/audio/transcriptions",
                headers={"Authorization": f"Bearer {api_key}"},
                data={"model": llm_config.asr_model(), "language": whisper_lang},
                files={"file": (f"voice.{ext}", audio_bytes, mime_type)},
            )
            resp.raise_for_status()
            text = (resp.json().get("text") or "").strip()
            if not text:
                return {
                    "ok": False,
                    "needs_key_fallback": True,
                    "transcript": "",
                    "mode": "whisper_live",
                    "message": "Audio was too quiet to transcribe. Please speak closer to the mic.",
                }
            return {"ok": True, "needs_key_fallback": False, "transcript": text, "mode": "whisper_live"}
    except Exception:
        return {
            "ok": False,
            "needs_key_fallback": True,
            "transcript": "",
            "mode": "local_fallback",
            "message": "Live ASR endpoint unreachable — falling back to Zero-Key browser mic / manual input.",
        }


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
def _apply_buyer_context(entities: Dict[str, Any], buyer_context: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if not buyer_context:
        return entities
    ctx = _with_defaults(buyer_context)
    merged = dict(entities)
    if merged["product"] == DEFAULT_PRODUCT and ctx["product"] != DEFAULT_PRODUCT:
        merged["product"] = ctx["product"]
    if not merged["specs"] and ctx["specs"]:
        merged["specs"] = list(ctx["specs"])
    if (not merged["quantity"] or merged.get("quantity_from_rate_unit")) and ctx["quantity"]:
        merged["quantity"] = ctx["quantity"]
        merged["quantity_from_rate_unit"] = False
    # The buyer's deadline is a REQUIREMENT, not something the artisan promised. Keep it separate so
    # every reply is judged against it (see assess_delivery) without it ever looking like our own date.
    need = ctx.get("buyer_need") or buyer_need_from_entities(ctx)
    if need and not merged.get("buyer_need"):
        merged["buyer_need"] = need
    if ctx.get("buyer_lang_code") and not merged.get("buyer_lang_code"):
        merged["buyer_lang"] = ctx.get("buyer_lang")
        merged["buyer_lang_code"] = ctx["buyer_lang_code"]
    if merged.get("stance") == "accept":
        if not merged["price"] and ctx["price"]:
            merged["price"] = ctx["price"]
            merged["currency_symbol"] = ctx["currency_symbol"]
            merged["currency_spoken"] = ctx["currency_spoken"]
            merged["price_scope"] = ctx.get("price_scope", "unit")
            merged["price_basis_cue"] = ctx.get("price_basis_cue")
            merged["price_basis_confirmed"] = bool(ctx.get("price_basis_confirmed"))
        if not merged["timeline"] and ctx["timeline"]:
            merged["timeline"] = ctx["timeline"]
            merged["timeline_hindi"] = ctx["timeline_hindi"]
    return merged


_ARTISAN_QUESTION_RE = re.compile(
    r"^\s*(?:is\s+(?:it|this|that)|are\s+(?:these|they)|do\s+you\s+(?:mean|need|want)|did\s+you\s+(?:mean|say)|will\s+it\s+be|should\s+i|"
    r"kya\s+(?:ye|yeh|yah|vo|woh|aap|it|price|dam|daam))\b|"
    r"(?:\?\s*$|hai\s+kya\b|kya\s+hai\b|है\s+क्या|आहे\s+का|છે\s+કે|ಆಗುತ್ತಾ|ಅಲ್ಲವಾ)",
    re.I,
)


def _looks_like_artisan_question(text: str) -> bool:
    clean = (text or "").strip()
    return len(clean.split()) >= 2 and bool(_ARTISAN_QUESTION_RE.search(clean))


async def generate_b2b_draft(
    transcript: str,
    lang: str = DEFAULT_LANG,
    buyer_context: Optional[Dict[str, Any]] = None,
    shop_profile: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    lang = _normalize_lang(lang)
    processed, applied = _preprocess_transcript(transcript)
    entities = _extract_entities(processed)
    if _looks_like_artisan_question(transcript) and entities.get("stance") != "accept":
        entities["is_question"] = True
        q_clean = transcript.strip().rstrip(".। ")
        if any(ord(c) > 127 for c in q_clean) and (entities.get("price") or entities.get("quantity")):
            parts_en = []
            if entities.get("quantity"):
                parts_en.append(entities["quantity"])
            if entities.get("price"):
                basis_en = "in total" if entities.get("price_scope") == "total" else "per piece"
                parts_en.append(f"{entities['price']} {basis_en}")
            entities["question_text"] = f"Just to confirm: is it {', '.join(parts_en)}?"
        else:
            entities["question_text"] = q_clean if q_clean.endswith("?") else f"{q_clean}?"

    if _needs_clarification(entities, processed, buyer_context=buyer_context):
        if buyer_context and buyer_context.get("buyer_accepted") and not buyer_context.get("price"):
            # the buyer said yes but this deal has no confirmed terms: say what is missing, not "I could not understand"
            return _build_result(
                english_draft="", readback=ACCEPT_PACKS[lang]["need_terms"], highlights=[], entities=entities,
                confidence_warning=NEED_TERMS_EN, mode=_active_mode(), glossary_applied=applied,
                needs_clarification=True, lang=lang,
            )
        return _clarification_result(entities, applied, _active_mode(), lang)

    entities = _apply_buyer_context(entities, buyer_context)

    llm_data = await _call_openai_llm(processed, applied, lang) if llm_config.reword_enabled() else None
    if llm_data is not None:
        return _finalize_llm_result(llm_data, entities, processed, applied, lang, shop_profile=shop_profile)

    return _compose_from_entities(entities, processed, applied, lang=lang, shop_profile=shop_profile)


async def apply_voice_edit(
    edit_instruction: str,
    previous_entities: Dict[str, Any],
    previous_draft: str,
    lang: str = DEFAULT_LANG,
    shop_profile: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    lang = _normalize_lang(lang)
    processed, applied = _preprocess_transcript(edit_instruction)
    new_entities = _extract_entities(processed)

    if _needs_clarification(new_entities, processed, is_edit=True):
        return _clarification_result(_with_defaults(previous_entities), applied, _active_mode(), lang)

    merged = _merge_entities(previous_entities, new_entities)

    llm_data = await _call_openai_llm(processed, applied, lang, previous_draft=previous_draft) if llm_config.reword_enabled() else None
    if llm_data is not None:
        return _finalize_llm_result(llm_data, merged, processed, applied, lang, shop_profile=shop_profile)

    return _compose_from_entities(merged, processed, applied, lang=lang, shop_profile=shop_profile)


# ---------------------------------------------------------------------------
# Incoming Buyer Message reader (English Buyer -> Local Audio)
# ---------------------------------------------------------------------------
def _join_natural(items: List[str], sep: str, and_word: str) -> str:
    if len(items) <= 1:
        return items[0] if items else ""
    # The "asks" clause already starts with the word for "and" ("और वे ..."): don't double it.
    connector = sep if items[-1].lstrip().startswith(and_word.strip()) else and_word
    if len(items) == 2:
        return f"{items[0]}{connector}{items[1]}"
    return f"{sep.join(items[:-1])}{connector}{items[-1]}"


def _deadline_unclear_clause(lang: str) -> str:
    return localize_deadline_sentence({"deadline_kind": "vague", "deadline_key": "invalid"}, _normalize_lang(lang)) or ""


def _classify_buyer_intent(
    *, is_agreed: bool, haggling: bool, wants_sample: bool, asks_price: bool, asks_delivery: bool, asks_moq: bool,
    asks_details: bool, shared_address: bool, urgent: bool, need_stated: bool,
) -> Tuple[str, List[str]]:
    """One primary intent (accept | haggling | sample_request | question | inquiry) plus descriptive tags."""
    questions = asks_price or asks_delivery or asks_moq or asks_details
    if is_agreed and wants_sample and not haggling:
        primary = "sample_request"       # "yes, send a sample": the buyer wants to see it first, which is not an order
    elif is_agreed:
        primary = "accept"
    elif haggling:
        primary = "haggling"
    elif wants_sample:
        primary = "sample_request"
    elif questions and not need_stated:
        primary = "question"
    else:
        primary = "inquiry"
    tags = [primary]
    for flag, tag in (
        (asks_price, "price_question"), (asks_delivery, "delivery_question"), (asks_moq, "moq_question"),
        (asks_details, "details_request"), (wants_sample and primary != "sample_request", "sample_request"),
        (haggling and primary != "haggling", "haggling"), (shared_address, "address_shared"), (urgent, "urgent"),
    ):
        if flag and tag not in tags:
            tags.append(tag)
    return primary, tags


def _unreadable_buyer_result(message: str, lower: str, lang: str, lang_info: Dict[str, Any], entities: Dict[str, Any]) -> Dict[str, Any]:
    """The message is in a script we cannot read: say so instead of guessing what it means."""
    lang = _normalize_lang(lang)
    numbers = list(dict.fromkeys(re.findall(r"\d+(?:\.\d+)?", lower)))
    entities["buyer_lang"], entities["buyer_lang_code"] = "other", "other"
    return {
        "translated_text": UNREADABLE_MESSAGE[lang].format(numbers=", ".join(numbers) or NO_NUMBERS_TEXT[lang]),
        "buyer_summary_points": numbers[:6],
        "buyer_entities": entities,
        "buyer_intent": "inquiry",
        "buyer_intent_primary": "unreadable",
        "buyer_intents": ["unreadable"],
        "buyer_lang": "other",
        "buyer_lang_code": "other",
        "buyer_script": lang_info["script"],
        "buyer_lang_confidence": lang_info["confidence"],
        "buyer_warnings": [f"This message is in {lang_info['script']} script, which Vyapar-Voice cannot read. Read it yourself."],
        "mode": "local_fallback",
    }


def _local_translate_buyer_message(message: str, lang: str, last_quote: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    lang = _normalize_lang(lang)
    pack = LANG_PACKS[lang]
    bp = _BUYER_PACKS[lang]

    processed, _ = _preprocess_transcript(prepare_buyer_text(message))
    trace: Dict[str, Any] = {}
    entities = _extract_entities(processed, trace=trace)
    lower = re.sub(r"(?<=\d),(?=\d)", "", message.lower().translate(_NATIVE_DIGITS))

    pay_match = re.search(
        r"\b(?:pay|paying|paid|offer|offering|budget)\s*(?:is|of|:|around|about)?\s*"
        r"(?:(\$|₹|rs\.?)\s*)?(\d+(?:\.\d+)?)(?:\s*(dollars?|usd|rupees?|rupaye|inr))?\b",
        lower,
    )
    is_total_order = bool(re.search(r"\b(?:for\s+all(?:\s+the)?\s*(?:pieces?|items?|sarees?|units?)?|in\s+total|total\s+amount)\b", lower))
    is_agreed = bool(
        re.search(
            r"\b(?:yes|agreed?|ready\s+to\s+(?:pay|buy|order|proceed|confirm)|"
            r"we\s+(?:accept|agree|confirm)|confirm(?:ing|ed)?\s+(?:the\s+)?order|go\s+ahead|deal)\b",
            lower,
        )
    )
    shared_address = bool(
        re.search(
            r"\b(?:this\s+is\s+(?:the|my|our)\s+address|address\s*(?:is|:)|"
            r"(?:shipping|delivery)\s+address|(?:ship|deliver)\s+to\s+this)\b",
            lower,
        )
    )
    asks_details = bool(
        re.search(
            r"\b(?:(?:share|send)\s+(?:your\s+)?(?:details|account|bank|upi|payment|info|information|invoice|bill)|"
            r"(?:bank|payment)\s+details|upi)\b",
            lower,
        )
    )

    wants_sample = bool(re.search(r"\bsamples?\b", lower))
    sample_match = re.search(r"\b(\d+)\s*samples?\b", lower)
    too_expensive = bool(re.search(r"\b(?:too\s+(?:expensive|high|much)|(?:a\s+)?bit\s+high|over\s+budget)\b", lower))
    wants_faster = bool(re.search(r"\b(?:too\s+long|faster|earlier|sooner|less\s+time)\b", lower))
    is_counter_offer = bool(
        too_expensive
        or wants_faster
        or re.search(
            r"\b(?:can\s+you\s+do|could\s+you\s+(?:do|reduce|lower)|how\s+about|instead\s+of|"
            r"counter|reduce\s+to|lower\s+to|if\s+we\s+order)\b",
            lower,
        )
    )
    wants_discount = (not is_counter_offer) and any(k in lower for k in ("discount", "lower price", "cheaper", "best price", "reduce"))
    is_urgent = any(k in lower for k in ("urgent", "asap", "immediately", "rush"))
    asks_delivery = any(k in lower for k in ("delivery", "deliver", "ship", "shipping", "lead time"))
    asks_moq = any(k in lower for k in ("minimum order", "moq"))
    stated_price = bool(pay_match or entities["price"])
    asks_price = (not stated_price) and any(k in lower for k in ("quote", "price", "cost", "rate"))
    wants_usd = any(k in lower for k in ("usd", "dollar", "dollars", "$"))

    # Other languages (Hindi / Hinglish / Marathi / Gujarati / regional scripts): what does the buyer MEAN?
    # Everything is OR-ed onto the English reading, so English messages behave exactly as before.
    lang_info = detect_buyer_language(message)
    ml = detect_buyer_intents(lower)
    too_expensive = too_expensive or ml["too_expensive"]
    is_counter_offer = is_counter_offer or ml["counter"]
    wants_discount = (not is_counter_offer) and (wants_discount or ml["discount"])
    is_agreed = is_agreed or (ml["agreed"] and not is_counter_offer)  # "ठीक है, पर दाम कम करो" is haggling
    wants_sample = wants_sample or ml["wants_sample"]
    sample_count = sample_match.group(1) if sample_match else ml["sample_count"]
    shared_address = shared_address or ml["shared_address"]
    asks_details = asks_details or ml["asks_details"]
    asks_moq = asks_moq or ml["asks_moq"]
    asks_delivery = asks_delivery or ml["asks_delivery"]
    asks_price = asks_price or ((not stated_price) and ml["asks_price"])

    # A buyer who pushes back on a price proposes a lower one: when two amounts are named, THAT is the offer.
    proposal = proposed_price(lower, is_counter_offer or wants_discount)
    if proposal:
        _sym, _amount, _previous = proposal
        entities["price"] = f"{_sym}{_clean_num_str(str(_amount))}"
        entities["currency_symbol"] = _sym
        entities["currency_spoken"] = {"$": "dollars", "€": "euros", "£": "pounds"}.get(_sym, "rupaye")
        if _previous is not None:
            entities["previous_price"] = f"{_sym}{_clean_num_str(str(_previous))}"
        stated_price = True

    if lang_info["lang"] == "other":
        return _unreadable_buyer_result(message, lower, lang, lang_info, entities)

    # Numbers the extractor could not place ("150 for 3", "reduce by 50", "under 150"): decide from the words around
    # them, or say plainly that it is unclear. NEVER "N pieces" by default (app/buyer_numbers.py).
    if proposal:
        trace["price_span"] = None  # the proposal replaced the extracted price: its position no longer applies
    known_amounts = tuple(float(x) for x in ((proposal[1], proposal[2]) if proposal else ()) if x is not None)
    samples_asked = (float(sample_count),) if (wants_sample and str(sample_count or "").isdigit()) else ()
    numbers = resolve_buyer_numbers(
        trace, entities, message, known_amounts=known_amounts, ignore_unclear=shared_address, ignore_numbers=samples_asked
    )
    entities.update(numbers["entity_updates"])
    if numbers["discount"] and not is_counter_offer:
        wants_discount = True
    if numbers["ceiling"] or (numbers["haggle"] and not is_agreed):
        is_counter_offer = True  # "150 final", "make it 150", "under 150": a buyer bargaining
    stated_price = bool(pay_match or entities["price"])
    asks_price = asks_price and not stated_price
    npack = NUMBER_PACKS[lang]

    has_explicit_qty = bool(
        re.search(
            r"\b\d+\s*(?:pieces?|pcs?|units?|sarees?|stoles?|dupatt(?:as?|e|aa|ey)|shawls?|shaals?|kurt(?:as?|e|is?|ies)|स्टोल|दुपट्ट[ाे]|शॉल|शाल|कुर्त[ाेी]|meters?|metres?|sets?|kg|export\s+cartons?|yards?|fabric\s+bolts?)\b",
            processed.lower(),
        )
    )
    if pay_match and not has_explicit_qty:
        entities["quantity"] = None

    product_local = ""
    if entities["product"] != DEFAULT_PRODUCT:
        product_local = pack["products"].get(entities["product"], entities["product"])
    if entities["specs"]:
        spec_local = ", ".join(pack["specs"].get(s, s) for s in entities["specs"])
        product_local = f"{product_local} ({spec_local})" if product_local else spec_local

    clauses: List[str] = []
    points: List[str] = []

    if is_agreed:
        points.append(bp["pt_agreed"])
    elif is_counter_offer:
        points.append(bp["pt_counter"])

    if too_expensive:
        clauses.append(bp["price_too_high"])

    if product_local:
        clauses.append(bp["product"].format(product=product_local))
        points.append(bp["pt_product"].format(product=product_local))

    if pay_match:
        sym = pay_match.group(1) or ""
        num = pay_match.group(2)
        cur = (pay_match.group(3) or "").lower()
        if sym == "$" or cur in ("dollar", "dollars", "usd"):
            amount_local = f"{num} {pack['dollars']}"
        elif sym in ("₹", "rs", "rs.") or cur in ("rupee", "rupees", "rupaye", "inr"):
            amount_local = f"{num} {pack['rupees']}"
        else:
            amount_local = num
        if is_counter_offer and not is_agreed:
            clauses.append(bp["propose_price"].format(amount=amount_local))
            points.append(bp["pt_price"].format(amount=amount_local))
        else:
            # "₹1500 per piece" must not be read out as "₹1500 for the order": say per piece when the buyer did.
            kind = "pay_total" if is_total_order else (
                "pay_unit" if price_basis_cue(lower) == "unit" and "pay_unit" in bp else "pay_order"
            )
            clauses.append(bp[kind].format(amount=amount_local))
            points.append(bp[kind.replace("pay_", "pt_pay_")].format(amount=amount_local))
    elif entities["price"]:
        price_local = _localize_price(entities["price"], pack)
        if numbers["approx"]:
            price_local = f"{npack['approx']} {price_local}"
        if is_counter_offer and not is_agreed:
            clauses.append(bp["propose_price"].format(amount=price_local))
        elif numbers["scope"] in ("unit", "total") and not is_agreed:
            # "₹150 per piece" and "₹150 for all 3" are very different: say which, in the artisan's own words
            clauses.append((pack["price"] if numbers["scope"] == "unit" else pack["total"]).format(price_local))
        else:
            clauses.append((bp["at_price_agreed"] if is_agreed else bp["at_price_quoted"]).format(amount=price_local))
        points.append(bp["pt_price"].format(amount=price_local))

    if numbers["ceiling"]:
        ceiling_local = _localize_price(f"{numbers['ceiling']['symbol']}{numbers['ceiling']['value']}", pack)
        clauses.append(npack["ceiling"].format(amount=ceiling_local))
        points.append(npack["ceiling"].format(amount=ceiling_local))

    if wants_sample:
        if sample_count:
            clauses.append(bp["sample_qty"].format(n=sample_count))
        else:
            clauses.append(bp["sample"])
        points.append(bp["pt_sample"])
    elif entities["quantity"]:
        qty_local = _localize_quantity(entities["quantity"], pack)
        clauses.append(bp["qty"].format(qty=qty_local))
        points.append(bp["pt_qty"].format(qty=qty_local))

    if shared_address:
        clauses.append(bp["address_shared"])
        points.append(bp["pt_address"])

    if entities["timeline"]:
        time_local = _localize_timeline(entities["timeline"], pack)
        clauses.append(bp["timeline"].format(timeline=time_local))
        points.append(bp["pt_timeline"].format(timeline=time_local))
    elif wants_faster:
        clauses.append(bp["faster_delivery"])

    entities["buyer_need"] = buyer_need_from_entities(entities)
    buyer_deadline = buyer_need_text(entities["buyer_need"], lang)
    if buyer_deadline:
        if buyer_deadline[0]:
            clauses.append(buyer_deadline[0])
        points.append(buyer_deadline[1])
    elif entities.get("deadline_kind") and entities.get("deadline_key") == "invalid":
        clauses.append(_deadline_unclear_clause(lang))

    if is_urgent or entities.get("urgent"):
        clauses.append(bp["urgent"])
        points.append(bp["pt_urgent"])

    if numbers["discount"]:
        disc = numbers["discount"]
        if disc["kind"] == "percent":
            line = npack["discount_percent"].format(percent=disc["value"])
        else:
            line = npack["discount_amount"].format(amount=_localize_price(f"{disc['symbol'] or '₹'}{disc['value']}", pack))
        clauses.append(line)
        points.append(line)
    elif wants_discount:
        clauses.append(bp["discount"])
        points.append(bp["pt_discount"])
    elif (ml["counter"] or ml["discount"]) and not too_expensive and not entities["price"] and not pay_match:
        # "ठीक है, पर दाम कम करो": bargaining with no number named
        clauses.append(bp["discount"])
        points.append(bp["pt_discount"])

    asks: List[str] = []
    if asks_moq:
        asks.append(bp["ask_moq"])
    if asks_price:
        asks.append(bp["ask_price_usd"] if wants_usd else bp["ask_price"])
    if asks_delivery and not entities["timeline"] and not shared_address and not wants_faster:
        asks.append(bp["ask_delivery"])
    if asks_details:
        asks.append(bp["ask_details"])

    if asks:
        joined_asks = _join_natural(asks, bp["sep"], bp["and_word"])
        clauses.append(f"{bp['asks_prefix']}{joined_asks}{bp['asks_suffix']}")
        points.append(bp["pt_asks"].format(asks=", ".join(asks)))

    accept_note = ""
    if is_agreed and not stated_price and not entities["quantity"] and not wants_sample and not shared_address:
        # "Ok sure, I will buy it": a yes with no terms. Use the deal's last CONFIRMED quote (never a guess), and
        # say out loud which terms those are; with no such quote, say that instead of leaving a dead end.
        quote = usable_last_quote(last_quote)
        if quote:
            # The price travels WITH its basis: a "₹40,000 total" must never arrive as "₹40,000 per piece"
            for key in PRICE_GROUP:
                entities[key] = quote.get(key, entities.get(key))
            for key in CARRIED_FIELDS:
                value = quote.get(key)
                if key not in PRICE_GROUP and value not in (None, "", [], False) and (not entities.get(key) or entities.get(key) == DEFAULT_PRODUCT):
                    entities[key] = value
            entities["terms_from_last_quote"] = True
            accept_note = ACCEPT_PACKS[lang]["last_quote"].format(terms=_quote_terms_sentence(entities, lang))
        else:
            accept_note = ACCEPT_PACKS[lang]["no_terms"]
        if not clauses:
            clauses.append(bp["agreed_only"])
    entities["buyer_accepted"] = bool(is_agreed)

    if not clauses and is_agreed:
        clauses.append(bp["agreed_only"])

    prefix = bp["prefix_agreed"] if is_agreed else (bp["prefix_counter"] if is_counter_offer else bp["prefix"])
    body = _join_natural(clauses, bp["sep"], bp["and_word"]) if clauses else bp["fallback_body"]
    number_note = ""
    unclear = numbers["unclear"]
    if unclear:
        number_note = (
            npack["basis_unclear"] if unclear["reason"] == "basis"
            else npack["unclear"].format(numbers=bp["and_word"].join(unclear["numbers"]) or NO_NUMBERS_TEXT[lang])
        )
    notes = [n for n in (accept_note, number_note) if n]
    if notes:  # its own sentence: "... ने ऑर्डर पक्का कर दिया है। ये शर्तें आपके पिछले पक्के भाव से ली गई हैं: ..."
        joined_notes = f"{bp['reply_cta'][:1]} ".join(notes)
        if clauses or accept_note:
            translated_text = f"{prefix}{body}{bp['reply_cta'][:1]} {joined_notes}{bp['reply_cta']}"
        else:  # only the numbers were written and they are unclear: say that, not "they enquired about your work"
            translated_text = f"{joined_notes}{bp['reply_cta']}"
    else:
        translated_text = f"{prefix}{body}{bp['reply_cta']}"

    entities["buyer_lang"] = lang_info["lang"]
    entities["buyer_lang_code"] = lang_info["code"]
    primary, tags = _classify_buyer_intent(
        is_agreed=is_agreed, haggling=(is_counter_offer or wants_discount), wants_sample=wants_sample,
        asks_price=asks_price, asks_delivery=asks_delivery, asks_moq=asks_moq, asks_details=asks_details,
        shared_address=shared_address, urgent=bool(is_urgent or entities.get("urgent")),
        need_stated=bool(entities["quantity"] or entities["product"] != DEFAULT_PRODUCT),
    )
    if numbers["unclear"] and "unclear_numbers" not in tags:
        tags.append("unclear_numbers")
    warnings: List[str] = []
    if numbers["question_en"]:
        warnings.append(f"Ask the buyer: {numbers['question_en']}")
    need = entities.get("buyer_need") or {}
    if need.get("confirm") and need.get("note"):
        warnings.append(f"Please confirm the buyer's date: {need['note']}.")

    return {
        "translated_text": translated_text,
        "buyer_summary_points": points,
        "buyer_entities": entities,
        "buyer_intent": "acceptance" if is_agreed else ("counter_offer" if is_counter_offer else "inquiry"),
        "buyer_intent_primary": primary,
        "buyer_intents": tags,
        "buyer_lang": lang_info["lang"],
        "buyer_lang_code": lang_info["code"],
        "buyer_script": lang_info["script"],
        "buyer_lang_confidence": lang_info["confidence"],
        "buyer_warnings": warnings,
        "accept_note": accept_note,
        "terms_from_last_quote": bool(entities.get("terms_from_last_quote")),
        "number_note": number_note,
        "clarify_question_en": numbers["question_en"],
        "buyer_numbers": {
            "readings": numbers["readings"], "scope": numbers["scope"], "unclear": numbers["unclear"],
            "discount": numbers["discount"], "ceiling": numbers["ceiling"], "approx": numbers["approx"],
        },
        "mode": "local_fallback",
    }


def _quote_terms_sentence(entities: Dict[str, Any], lang: str) -> str:
    """The artisan's own quote, written out in their language: "मात्रा 50 पीस है, कीमत 800 रुपये प्रति पीस है, ..."."""
    pack = LANG_PACKS[_normalize_lang(lang)]
    parts: List[str] = []
    if entities.get("product") and entities["product"] != DEFAULT_PRODUCT:
        parts.append(pack["product"].format(pack["products"].get(entities["product"], entities["product"])))
    if entities.get("quantity"):
        parts.append(pack["qty"].format(_localize_quantity(entities["quantity"], pack)))
    if entities.get("price"):
        local_price = _localize_price(entities["price"], pack)
        parts.append((pack["total"] if entities.get("price_scope") == "total" and "total" in pack else pack["price"]).format(local_price))
    if entities.get("timeline"):
        parts.append(pack["time"].format(_localize_timeline(entities["timeline"], pack)))
    return pack["sep"].join(parts)


async def _call_openai_buyer_translator(message: str, lang: str) -> Optional[Dict[str, Any]]:
    api_key = _llm_api_key()
    if not api_key:
        return None

    pack = LANG_PACKS[_normalize_lang(lang)]
    bp = _BUYER_PACKS[_normalize_lang(lang)]
    system_prompt = (
        "You are Vyapar-Voice, helping an Indian craftsperson understand an incoming English B2B buyer message. "
        f"Translate and summarize the buyer's message into simple, warm, natural {pack['script']}-script "
        f"{pack['name']} (never romanized and with no Latin letters) so a regional neural voice can read it aloud. "
        "Accurately capture whether the buyer is asking a question, negotiating a price, or confirming/ready to pay "
        "(do not confuse a payment amount like 'pay 2000' with piece quantity). "
        f"End 'translated_text' with a friendly instruction like \"{bp['reply_cta'].lstrip('।. ')}\". "
        "Return ONLY valid JSON with keys: 'translated_text' and 'buyer_summary_points'."
    )

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(
                f"{_openai_base_url()}/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": llm_config.llm_model(),
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": f"Buyer's English message:\n{message}"},
                    ],
                    "temperature": 0.2,
                },
            )
            resp.raise_for_status()
            data = json.loads(resp.json()["choices"][0]["message"]["content"])
            if not isinstance(data, dict):
                return None
            translated = data.get("translated_text")
            if not (isinstance(translated, str) and translated.strip()):
                return None
            points = data.get("buyer_summary_points")
            clean_points = (
                [str(p).strip() for p in points if isinstance(p, (str, int, float)) and str(p).strip()]
                if isinstance(points, list)
                else []
            )
            return {
                "translated_text": translated.strip(),
                "buyer_summary_points": clean_points,
                "mode": "openai_live",
            }
    except Exception:
        return None


async def translate_buyer_message(
    message: str, lang: str = DEFAULT_LANG, last_quote: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """Translate/summarize an incoming English buyer message into the artisan's language.

    `last_quote` is the entities of the deal's last quote the artisan CONFIRMED (or None): a buyer who just says yes
    ("Ok sure, I will buy it") is answered with those terms, restated, instead of a dead end."""
    lang = _normalize_lang(lang)
    cleaned = message.strip()
    local_result = _local_translate_buyer_message(cleaned, lang, last_quote)
    llm_result = await _call_openai_buyer_translator(cleaned, lang) if llm_config.reword_enabled() else None
    if llm_result is not None:
        # the model's summary replaces the deterministic one only if it keeps every number, currency and date and adds no promise
        base = local_result.get("translated_text", "")
        for note_key in ("accept_note", "number_note"):          # the notes are appended to the model's text afterwards, in both paths
            if local_result.get(note_key):
                base = base.replace(local_result[note_key], "")
        ok, _why = llm_assist.validate_reword(base, llm_result.get("translated_text"))
        if not ok:
            llm_result = None
    if llm_result is not None:
        llm_result["buyer_entities"] = local_result["buyer_entities"]
        llm_result["buyer_intent"] = local_result["buyer_intent"]
        for key in ("buyer_intent_primary", "buyer_intents", "buyer_lang", "buyer_lang_code", "buyer_script",
                    "buyer_lang_confidence", "buyer_warnings", "accept_note", "terms_from_last_quote",
                    "number_note", "clarify_question_en", "buyer_numbers"):
            if key in local_result:
                llm_result[key] = local_result[key]
        for note_key in ("accept_note", "number_note"):
            if local_result.get(note_key):
                llm_result["translated_text"] = f"{llm_result['translated_text']} {local_result[note_key]}".strip()
        return llm_result
    return local_result


# ---------------------------------------------------------------------------
# History helpers (reload a saved quote so it can be replayed / edited by voice)
# ---------------------------------------------------------------------------
EDIT_PREFIX = "[EDIT]"


def highlights_for(entities: Optional[Dict[str, Any]], gst_percent: float = 0.0) -> List[str]:
    """The numbers the artisan must verify: same terms the draft composer highlights."""
    ent = _with_defaults(entities)
    items = [v for v in (ent["quantity"], ent["price"]) if v]
    tot = compute_order_total(ent["quantity"], ent["price"], gst_percent=gst_percent)
    if tot:
        items.append(tot["formatted_total"])
    if ent["timeline"]:
        items.append(ent["timeline"])
    if ent.get("deadline_label") and ent.get("deadline_key") != "invalid":
        items.append(ent["deadline_label"])
    return items


def recover_history_context(transcript: str, english_draft: str) -> Dict[str, Any]:
    is_edit = transcript.strip().startswith(EDIT_PREFIX)
    source = english_draft if is_edit else transcript
    processed, applied = _preprocess_transcript(source)
    entities = _extract_entities(processed)
    if not _has_commercial_entities(entities) and not is_edit:
        processed, applied = _preprocess_transcript(english_draft)
        entities = _extract_entities(processed)
    if not _has_commercial_entities(entities):
        return {"entities": None, "glossary_applied": []}
    return {"entities": entities, "glossary_applied": applied if not is_edit else []}


# ---------------------------------------------------------------------------
# Buyer-deadline helpers used by the API layer
# ---------------------------------------------------------------------------
def buyer_need_snippets(entities: Optional[Dict[str, Any]], lang: str = DEFAULT_LANG) -> List[str]:
    """Exact text the draft / read-back contain about the BUYER's deadline.

    Verification must ignore these: they are the buyer's dates, not terms the artisan spoke, and
    must not be mistaken for the artisan's own lead time or delivery date.
    """
    ent = _with_defaults(entities)
    need = ent.get("buyer_need")
    if not need:
        return []
    check = assess_delivery(need, timeline_to_days(ent.get("timeline")), ent.get("deadline_iso"))
    snippets = list(need_english_lines(need, check))
    verdict = localize_buyer_need_sentence(need, check, _normalize_lang(lang))
    if verdict:
        snippets.append(verdict)
    return [x for x in snippets if x]


def verification_ignore_snippets(entities: Optional[Dict[str, Any]], lang: str = DEFAULT_LANG) -> List[str]:
    """Everything in the draft / read-back that verification must not treat as something the artisan said:
    the buyer's requested dates and the numbers the app derived itself."""
    return buyer_need_snippets(entities, lang) + basis_snippets(entities, lang) + floor_snippets(entities, lang)


def carried_for_verification(buyer_context: Optional[Dict[str, Any]], entities: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """The terms a buyer's message legitimately hands to the artisan's reply (for 3-way verification).

    Only what `_apply_buyer_context` really inherits is expected back: product/quantity always, price
    and lead time only when the artisan's reply is an acceptance. The buyer's own deadline or
    timeline is a requirement, so it must never be treated as something the artisan said.
    """
    if not buyer_context:
        return buyer_context
    ctx = dict(buyer_context)
    accepted = (entities or {}).get("stance") == "accept"
    for key in ("deadline_iso", "deadline_label", "deadline_kind", "deadline_key", "deadline_confirm", "deadline_note",
                "deadline_source", "buyer_need", "urgent"):
        ctx.pop(key, None)
    if not accepted:
        for key in ("price", "timeline", "timeline_hindi"):
            ctx[key] = None
    return ctx


def delivery_terms_for_order(entities: Optional[Dict[str, Any]]) -> str:
    """Delivery wording for the order record / receipt: the artisan's date, the buyer's requirement,
    and any gap between them, so the contract states what was actually agreed."""
    ent = _with_defaults(entities)
    own = ""
    if ent.get("deadline_label") and ent.get("deadline_kind"):
        own = ent["deadline_label"] if ent["deadline_kind"] == "date" else f"{ent['deadline_label']} (exact date to be confirmed)"
    need = ent.get("buyer_need")
    check = assess_delivery(need, timeline_to_days(ent.get("timeline")), ent.get("deadline_iso")) if need else None
    if not need or not check:
        return own
    need_label = need.get("label") or ("as soon as possible" if need.get("urgent") else "")
    if own:
        if need.get("iso") and ent.get("deadline_iso") and ent["deadline_iso"] != need["iso"]:
            return f"{own} (buyer requested {need_label})"
        return own
    status = check.get("status")
    if status == "fits":
        return f"{need_label} (as requested by buyer)"
    if status == "late":
        return f"Ready by {check['ready_label']} (buyer requested {need_label})"
    return f"Buyer requested {need_label} (not yet confirmed)" if need_label else ""
