"""Price basis: is "₹40,000" per piece, or the total for the whole order?

"3 sarees 40000" is genuinely ambiguous. The app used to silently assume "per piece", turning a
₹40,000 order into ₹1,20,000. Now:

  * a per-unit cue ("प्रति पीस", "har piece", "each", "प्रत्येकी", "દરેક" ...) settles it as per piece,
  * a total cue ("टोटल", "कुल", "सब मिलाकर", "एकूण", "કુલ", "altogether" ...) settles it as a total,
  * with quantity > 1 and NO cue the engine sets entities.needs_price_basis and ASKS
    ("₹40,000 per piece, or total for 3 sarees?") before anything can be sent.

It also detects the *rate of one piece* phrase ("एक पीस का दाम 800, आठ साड़ियां",
"ek piece ka rate ₹500, 2 sarees"): that "1 piece" is a reference unit for the rate, never the
quantity, and it counts as a per-unit cue.

The lexicons are everyday trade words and need native-speaker review.
"""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple

_INDIC = "\u0900-\u0DFF"
_NO_INDIC_BEFORE = rf"(?<![{_INDIC}])"
_NO_INDIC_AFTER = rf"(?![{_INDIC}])"
_QTY_UNIT_WORDS = (
    r"pieces?|pcs?|units?|sarees?|stoles?|dupatt(?:as?|e|aa|ey)|shawls?|shaals?|kurt(?:as?|e|is?|ies)|स्टोल|दुपट्ट[ाे]|शॉल|शाल|कुर्त[ाेी]|meters?|metres?|sets?|kg|"
    r"पीस|साड़ी|साड़ियाँ|साड़ियां|साड़ियों|साडी|साड्या|नग|मीटर|सेट|किलो|"
    r"પીસ|નંગ|સાડી|મીટર|સેટ|"
    r"பீஸ்|சேலை|పీస్|చీర|পিস|শাড়ি|ಪೀಸ್|ಸೀರೆ|പീസ്|സാരി"
)

# ---------------------------------------------------------------------------
# Per-unit cues
# ---------------------------------------------------------------------------
_UNIT_UNITWORD = r"(?:पीस|नग|साड़ी|साडी|साड्या|मीटर|यूनिट|सेट|किलो|गज|p(?:ie|ei)ce|pc|pcs|saree|sarees|unit|meter|metre|nag)"
_UNIT_CUES = [
    # English / Hinglish
    r"\bper\s*(?:p(?:ie|ei)ce|pcs?|unit|saree|item|meter|metre|yard|kg|set)s?\b",
    r"\beach\b", r"\bapiece\b", r"/\s*(?:pc|pcs|p(?:ie|ei)ce|unit)\b",
    r"\bhar\s*(?:ek\b|1\b|p(?:ie|ei)ce|pcs?|saree|nag|unit|meter|set)\b", r"\bprati\b", r"\bpratyek(?:i)?\b",
    r"\b1\s*(?:p(?:ie|ei)ce|pc|saree|unit|nag)\s*(?:ka|ki|ke|cha|chi|che|no)\b",
    # Hindi
    rf"प्रति\s*{_UNIT_UNITWORD}", rf"प्रति{_NO_INDIC_AFTER}", r"प्रत्येक(?:ी)?",
    rf"{_NO_INDIC_BEFORE}हर\s*(?:1|एक|{_UNIT_UNITWORD})",
    r"1\s*(?:पीस|साड़ी|साडी|नग)\s*(?:का|की|के)",
    # Marathi
    r"एका\s*(?:पीस|नग|साडी|साड़ी)\s*(?:चा|ची|चे)", r"नगामागे", r"नगा(?:चा|ची)",
    # Gujarati
    r"દરેક(?:નો|ની|નું|ના)?", rf"પ્રતિ{_NO_INDIC_AFTER}", r"દીઠ",
    r"1\s*(?:પીસ|નંગ|સાડી)(?:નો|ની|નું|ના)",
    # Tamil / Telugu / Bengali / Kannada / Malayalam: "each / per"
    r"ஒவ்வொரு", r"ఒక్కో", r"ప్రతి", r"প্রতি", r"ಪ್ರತಿ", r"ಒಂದಕ್ಕೆ", r"ഓരോ",
]
UNIT_CUE_RE = re.compile("|".join(_UNIT_CUES), re.I)

# ---------------------------------------------------------------------------
# Total cues
# ("total 12 sarees" / "कुल 5 साड़ियां" is a TOTAL QUANTITY, not a total price, so those are excluded)
# ---------------------------------------------------------------------------
_TOTAL_CUES = [
    # English
    rf"\btotal(?!\s*(?:order\s*)?\d+\s*(?:{_QTY_UNIT_WORDS})\b)(?!\s*(?:order|orders)\s+\d)",
    r"\ball\s+together\b", r"\baltogether\b", r"\bin\s+(?:all|total)\b", r"\bfor\s+(?:all|everything)\b",
    r"\b(?:full|whole)\s+(?:order|lot)\b", r"\blot\b", r"\bpackage\b", r"\bbulk\s+price\b",
    # Hindi
    rf"टोटल(?!\s*(?:आर्डर|ऑर्डर)\s*\d)(?!\s*\d+\s*(?:{_QTY_UNIT_WORDS}))",
    rf"कुल(?!\s*\d+\s*(?:{_QTY_UNIT_WORDS}))", r"सबका", r"सब\s*(?:का\s*)?मिलाकर", r"मिलाकर",
    r"पैकेज", r"लॉट", r"पूरे\s*(?:ऑर्डर|आर्डर|माल|लॉट)", r"पूरा\s*(?:ऑर्डर|आर्डर|लॉट|माल)",
    # Roman Hindi / Marathi
    r"\bkul\b", r"\bsabka\b", r"\bmilakar\b", r"\bpoora\s+(?:order|lot)\b", r"\bekun\b", r"\bekoon\b",
    # Marathi
    r"एकूण", r"सगळ्याचे", r"सर्व\s*मिळून", r"मिळून", r"एकत्र", r"पॅकेज",
    # Gujarati
    r"કુલ", r"ટોટલ", r"બધું\s*મળીને", r"બધા\s*મળીને", r"મળીને", r"પેકેજ", r"લોટ",
    # Tamil / Telugu / Bengali / Kannada / Malayalam: "total"
    r"மொத்தம்", r"మొత్తం", r"মোট", r"ಒಟ್ಟು", r"ആകെ",
]
TOTAL_CUE_RE = re.compile("|".join(_TOTAL_CUES), re.I)

# ---------------------------------------------------------------------------
# "the rate of ONE piece": "1 पीस का दाम 800", "ek piece ka rate ₹500", "एका पीसचा दर", "એક પીસનો રેટ"
# The number 1 here is a reference unit, not the quantity. Matches everything up to (not including)
# the price digits, so the price itself stays readable.
# ---------------------------------------------------------------------------
_RATE_WORD = r"(?:दाम|रेट|rate|price|भाव|कीमत|किमत|किंमत|दर|ભાવ|રેટ|કિંમત|cost|vilai|விலை)"
_ONE_UNIT = r"(?:pieces?|pcs?|sarees?|stoles?|dupatt(?:as?|e|aa|ey)|shawls?|shaals?|kurt(?:as?|e|is?|ies)|स्टोल|दुपट्ट[ाे]|शॉल|शाल|कुर्त[ाेी]|units?|nag|पीस|नग|साड़ी|साडी|સાડી|પીસ|નંગ)"
_RATE_OF_ONE = re.compile(
    rf"(?<![\d.])(?:1|एक|એક|ek|एका)\s*{_ONE_UNIT}(?:\s*(?:का|की|के|ka|ki|ke|चा|ची|चे|cha|chi|che|નો|ની|નું|ના))?"
    rf"\s*{_RATE_WORD}\s*(?:है|hai|आहे|छे|છે|:|=)?\s*(?:₹|rs\.?|inr|\$)?\s*(?=\d)",
    re.I,
)
# Marathi/Gujarati attach the possessive to the unit: "पीसचा दर", "પીસનો રેટ"
_RATE_OF_ONE_FUSED = re.compile(
    rf"(?:1|एक|એક|एका)\s*(?:पीस|नग|साडी|પીસ|નંગ|સાડી)(?:चा|ची|चे|નો|ની|નું)\s*{_RATE_WORD}\s*(?:है|आहे|છે|:|=)?\s*(?:₹|rs\.?|inr|\$)?\s*(?=\d)",
    re.I,
)


# Everyday Hinglish with no rate word: "ek saree ka 2500", "ek ka 2500" (the price follows the "1 ... ka")
_ONE_KA = rf"(?:1|एक|ek)\s*(?:{_ONE_UNIT}\s*)?(?:का|की|के|ka|ki|ke)"
_ONE_KA_THEN_PRICE = re.compile(
    rf"(?<![\d.])({_ONE_KA})\s*(?:{_RATE_WORD}\s*)?(?:₹|rs\.?|inr|\$)?\s*(?=\d)", re.I)
# ...and the price first: "2500 rupaye ek saree ka", "2500 ek ka" (group 1 is the "1 ... ka" part only)
_PRICE_THEN_ONE_KA = re.compile(
    rf"\d\s*(?:₹|rs\.?|inr|rupees?|rupaye|rupaiye|rupay|रुपये|रुपए|रूपये|रुपया)?\s+({_ONE_KA})(?![A-Za-z\u0900-\u0DFF\d])",
    re.I)

# "ek saree 2500 ki" / "एक साड़ी बारह सौ की": one unit, then its price, then "ki" (group 1 is the "1 saree" part only)
_ONE_UNIT_PRICE_KA = re.compile(
    rf"(?<![\d.])((?:1|एक|ek)\s*{_ONE_UNIT})\s+\d+(?:\.\d+)?\s*(?:rupaye|rupees?|rs|रुपये|रुपए)?\s*(?:का|की|के|ka|ki|ke|wala|wali|वाला|वाली)(?![A-Za-z\u0900-\u0DFF\d])",
    re.I)

def unit_rate_reference_spans(text: str) -> List[Tuple[int, int]]:
    """Spans of "1 piece ka rate"-style phrases (never a quantity; a per-unit cue)."""
    lower = (text or "").lower()
    spans = [m.span() for m in _RATE_OF_ONE.finditer(lower)]
    spans += [m.span() for m in _RATE_OF_ONE_FUSED.finditer(lower)]
    return spans


def one_ka_spans(text: str) -> List[Tuple[int, int]]:
    """Spans of the everyday "ek saree ka 2500" / "2500 ek ka" / "ek saree 2500 ki" phrases: a per-unit cue, and not the quantity
    when another quantity is said ("pachees saree"). Alone ("ek piece ka 150") the 1 may still be the quantity."""
    lower = (text or "").lower()
    spans = [m.span(1) for m in _ONE_KA_THEN_PRICE.finditer(lower)]
    spans += [m.span(1) for m in _PRICE_THEN_ONE_KA.finditer(lower)]
    spans += [m.span(1) for m in _ONE_UNIT_PRICE_KA.finditer(lower)]
    return spans


def price_basis_cue(text: str) -> Optional[str]:
    """'unit' | 'total' | None.  A per-unit cue beats a total cue ("कुल 5 साड़ी, हर पीस 800")."""
    lower = (text or "").lower()
    if UNIT_CUE_RE.search(lower) or unit_rate_reference_spans(lower) or one_ka_spans(lower):
        return "unit"
    if TOTAL_CUE_RE.search(lower):
        return "total"
    return None


# Words an artisan may SAY to answer "per piece or total?" (matched on the spoken reply)
SPOKEN_UNIT_RE = re.compile(
    "|".join([
        r"\bper\s*piece\b", r"\beach\b", r"\bper\s*unit\b", r"\bone\s+piece\b", r"\bper\b",
        r"प्रति", r"हर\s*(?:एक|पीस|साड़ी|नग)?", r"प्रत्येक", r"एक\s*(?:पीस|साड़ी|नग)", r"पीस\s*का", r"नग",
        r"દરેક", r"પ્રતિ", r"એક\s*પીસ", r"પીસ\s*દીઠ", r"દીઠ", r"\bprati\b", r"\bhar\b", r"\bek\s*piece\b",
    ]),
    re.I,
)
SPOKEN_TOTAL_RE = re.compile(
    "|".join([
        r"\btotal\b", r"\ball\s+together\b", r"\baltogether\b", r"\bin\s+(?:all|total)\b", r"\bwhole\b", r"\blot\b",
        r"टोटल", r"कुल", r"सब\s*मिलाकर", r"मिलाकर", r"सबका", r"पूरा", r"पूरे",
        r"एकूण", r"मिळून", r"सगळे", r"સર્વે", r"કુલ", r"ટોટલ", r"મળીને", r"બધું", r"\bkul\b", r"\bsabka\b", r"\bekun\b",
    ]),
    re.I,
)


def spoken_basis_choice(spoken: str) -> Optional[str]:
    """Which option did the artisan say? Returns 'unit', 'total' or None when unclear / both."""
    unit = bool(SPOKEN_UNIT_RE.search(spoken or ""))
    total = bool(SPOKEN_TOTAL_RE.search(spoken or ""))
    if unit and not total:
        return "unit"
    if total and not unit:
        return "total"
    return None


# ---------------------------------------------------------------------------
# Spoken text (native script; no Latin letters apart from digits).  New strings: pending native review.
#   pending      read-back while the basis is still unknown
#   total_for    "this is the total for N sarees"
#   per_one      derived per-piece price, said to be calculated by the app
#   derived_total  the order total was calculated by the app
#   question / opt_unit / opt_total  the forced-choice question and its two answers
# ---------------------------------------------------------------------------
BASIS_PACKS: Dict[str, Dict[str, str]] = {
    "hi": {
        "pending": "कीमत {price} है, पर यह प्रति पीस है या कुल, यह अभी तय करना है",
        "total_for": "यह {qty} के लिए कुल राशि है",
        "per_one": "{one} के लगभग {price} बैठता है, यह ऐप ने गिनकर निकाला है",
        "derived_total": "कुल राशि ऐप ने गिनकर निकाली है",
        "question": "{price} प्रति पीस है, या {qty} का कुल?",
        "opt_unit": "{price} प्रति पीस",
        "opt_total": "{price} कुल, {qty} के लिए",
    },
    "mr": {
        "pending": "किंमत {price} आहे, पण ती प्रति नग आहे की एकूण, हे अजून ठरवायचे आहे",
        "total_for": "ही {qty} साठीची एकूण रक्कम आहे",
        "per_one": "{one} चे सुमारे {price} पडतात, हे ॲपने मोजून काढले आहे",
        "derived_total": "एकूण रक्कम ॲपने मोजून काढली आहे",
        "question": "{price} प्रति नग आहे, की {qty} चे एकूण?",
        "opt_unit": "{price} प्रति नग",
        "opt_total": "{price} एकूण, {qty} साठी",
    },
    "hr": {
        "pending": "भाव {price} सै, पर यो प्रति पीस सै कै कुल, यो अभी तय करणा सै",
        "total_for": "यो {qty} खातर कुल रकम सै",
        "per_one": "{one} के लगभग {price} बणै सै, यो ऐप नै गिण कै काढ्या सै",
        "derived_total": "कुल रकम ऐप नै गिण कै काढी सै",
        "question": "{price} प्रति पीस सै, कै {qty} का कुल?",
        "opt_unit": "{price} प्रति पीस",
        "opt_total": "{price} कुल, {qty} खातर",
    },
    "gu": {
        "pending": "ભાવ {price} છે, પણ તે પ્રતિ પીસ છે કે કુલ, તે હજુ નક્કી કરવાનું છે",
        "total_for": "આ {qty} માટેની કુલ રકમ છે",
        "per_one": "{one} ના લગભગ {price} થાય, આ એપે ગણતરી કરીને કાઢ્યું છે",
        "derived_total": "કુલ રકમ એપે ગણતરી કરીને કાઢી છે",
        "question": "{price} પ્રતિ પીસ છે, કે {qty} નો કુલ?",
        "opt_unit": "{price} પ્રતિ પીસ",
        "opt_total": "{price} કુલ, {qty} માટે",
    },
    "ta": {
        "pending": "விலை {price}, ஆனால் இது ஒரு பீஸுக்கா அல்லது மொத்தத்துக்கா என்பதை இன்னும் முடிவு செய்ய வேண்டும்",
        "total_for": "இது {qty}க்கான மொத்தத் தொகை",
        "per_one": "{one}க்கு சுமார் {price} வரும், இதை ஆப் கணக்கிட்டது",
        "derived_total": "மொத்தத் தொகையை ஆப் கணக்கிட்டது",
        "question": "{price} ஒரு பீஸுக்கா, அல்லது {qty}க்கு மொத்தமா?",
        "opt_unit": "{price} ஒரு பீஸுக்கு",
        "opt_total": "{price} மொத்தம், {qty}க்கு",
    },
    "te": {
        "pending": "ధర {price}, కానీ ఇది ఒక్కో పీస్‌కా లేక మొత్తానికా అనేది ఇంకా నిర్ణయించాలి",
        "total_for": "ఇది {qty}కు మొత్తం మొత్తం",
        "per_one": "{one}కు సుమారు {price} వస్తుంది, దీన్ని యాప్ లెక్కించింది",
        "derived_total": "మొత్తం మొత్తాన్ని యాప్ లెక్కించింది",
        "question": "{price} ఒక్కో పీస్‌కా, లేక {qty}కు మొత్తమా?",
        "opt_unit": "{price} ఒక్కో పీస్‌కు",
        "opt_total": "{price} మొత్తం, {qty}కు",
    },
    "bn": {
        "pending": "দাম {price}, কিন্তু এটা প্রতি পিস না মোট, সেটা এখনও ঠিক করতে হবে",
        "total_for": "এটি {qty} এর মোট দাম",
        "per_one": "{one} এর প্রায় {price} পড়ে, এটি অ্যাপ হিসাব করে বের করেছে",
        "derived_total": "মোট টাকা অ্যাপ হিসাব করে বের করেছে",
        "question": "{price} প্রতি পিস, নাকি {qty} এর মোট?",
        "opt_unit": "{price} প্রতি পিস",
        "opt_total": "{price} মোট, {qty} এর জন্য",
    },
    "kn": {
        "pending": "ಬೆಲೆ {price}, ಆದರೆ ಇದು ಪ್ರತಿ ಪೀಸ್‌ಗೋ ಅಥವಾ ಒಟ್ಟಿಗೋ ಎಂಬುದನ್ನು ಇನ್ನೂ ನಿರ್ಧರಿಸಬೇಕು",
        "total_for": "ಇದು {qty}ಕ್ಕೆ ಒಟ್ಟು ಮೊತ್ತ",
        "per_one": "{one}ಕ್ಕೆ ಸುಮಾರು {price} ಬರುತ್ತದೆ, ಇದನ್ನು ಆ್ಯಪ್ ಲೆಕ್ಕ ಹಾಕಿದೆ",
        "derived_total": "ಒಟ್ಟು ಮೊತ್ತವನ್ನು ಆ್ಯಪ್ ಲೆಕ್ಕ ಹಾಕಿದೆ",
        "question": "{price} ಪ್ರತಿ ಪೀಸ್‌ಗೆ, ಅಥವಾ {qty}ಕ್ಕೆ ಒಟ್ಟು?",
        "opt_unit": "{price} ಪ್ರತಿ ಪೀಸ್‌ಗೆ",
        "opt_total": "{price} ಒಟ್ಟು, {qty}ಕ್ಕೆ",
    },
    "ml": {
        "pending": "വില {price}, എന്നാൽ ഇത് ഒരു പീസിനാണോ ആകെയാണോ എന്ന് ഇനിയും തീരുമാനിക്കണം",
        "total_for": "ഇത് {qty}ന്റെ ആകെ തുകയാണ്",
        "per_one": "{one}ന് ഏകദേശം {price} വരും, ഇത് ആപ്പ് കണക്കാക്കിയതാണ്",
        "derived_total": "ആകെ തുക ആപ്പ് കണക്കാക്കിയതാണ്",
        "question": "{price} ഒരു പീസിനാണോ, അതോ {qty}ന് ആകെയാണോ?",
        "opt_unit": "{price} ഒരു പീസിന്",
        "opt_total": "{price} ആകെ, {qty}ന്",
    },
}


# Sentences the app adds to the read-back that contain NUMBERS IT CALCULATED itself (e.g. "about 13333 for one
# saree"). Each one ends with the app-calculated phrase below, so any verifier can drop it reliably.
DERIVED_MARKERS = (
    "ऐप ने गिनकर निकाल", "ॲपने मोजून काढल", "ऐप नै गिण कै काढ", "એપે ગણતરી કરીને કાઢ",
    "ஆப் கணக்கிட்டது", "యాప్ లెక్కించింది", "অ্যাপ হিসাব করে বের করেছে", "ಆ್ಯಪ್ ಲೆಕ್ಕ ಹಾಕಿದೆ", "ആപ്പ് കണക്കാക്കിയതാണ്",
)
_DERIVED_SENTENCE_RE = re.compile(
    r"[^।.\n]*(?:" + "|".join(re.escape(m) for m in DERIVED_MARKERS) + r")[^।.\n]*[।.]?"
)


def strip_app_derived(text: str) -> str:
    """Remove the read-back sentences whose numbers the app derived (they are not what anyone said)."""
    return _DERIVED_SENTENCE_RE.sub(" ", text or "")


def basis_pack(lang: str) -> Dict[str, str]:
    return BASIS_PACKS.get(lang) or BASIS_PACKS["hi"]
