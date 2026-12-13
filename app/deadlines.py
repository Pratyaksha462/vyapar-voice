"""Delivery-deadline understanding for artisan quotes and buyer messages.

A *deadline* ("12 sarees 1 Jan tak chahiye") is different from a *lead time* ("2 weeks lagega"):
the lead time is how long production takes, the deadline is the calendar date the order is
needed by. Both can appear, either, or neither, and every case is handled explicitly:

  kind="date"   -> a concrete calendar date (1 Jan, 15 तारीख, kal, Monday, end of month ...)
  kind="vague"  -> "next week", "this week", "next month" (no exact date: ask to confirm)
  kind="event"  -> Diwali / Holi / Eid / Rakhi (dates move every year: ask to confirm)
  urgent=True   -> "jaldi" / "urgent" / "ASAP" (priority, not a date)
  nothing found -> nothing is invented

Rules that keep it safe for real use:
  * Never guess silently. Ambiguous readings (`kal` = tomorrow or yesterday, a date that just
    passed, 3/4 = 3 April or 4 March, an impossible date like 31 Feb) set confirm=True with a note.
  * Years are inferred from "today" (IST). A day-month that has already passed this year rolls to
    next year; if it passed only recently it asks instead of assuming.
  * The matched spans are returned so quantity / price / lead-time parsing can ignore the digits
    of a date (the "1" of "1 Jan" must never become a quantity).

This module is standalone (no imports from engine/verify) so every layer can share it.
"""

from __future__ import annotations

import os
import re
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

IST = timezone(timedelta(hours=5, minutes=30))
_JUST_PASSED_DAYS = 45  # a day-month that passed this recently is probably a slip, so ask

EN_MONTHS = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]


def today_ist() -> date:
    """Today in IST. `VYAPAR_TODAY=YYYY-MM-DD` pins it for tests and rehearsed demos."""
    raw = os.getenv("VYAPAR_TODAY", "").strip()
    if raw:
        try:
            return date.fromisoformat(raw)
        except ValueError:
            pass
    return datetime.now(IST).date()


# ---------------------------------------------------------------------------
# Month names (parsing: many spellings; display: one clean name per language)
# ---------------------------------------------------------------------------
_NUKTA_FARWARI = "\u092b\u093c\u0930\u0935\u0930\u0940"  # फ + nukta
_PRECOMPOSED_FARWARI = "\u095e\u0930\u0935\u0930\u0940"  # फ़ precomposed

_MONTH_SPELLINGS: Dict[int, List[str]] = {
    1: ["january", "jan", "janwari", "जनवरी", "जानेवारी", "જાન્યુઆરી", "ஜனவரி", "జనవరి", "জানুয়ারি", "ಜನವರಿ", "ജനുവരി"],
    2: ["february", "feb", "farwari", "pharwari", "फरवरी", _NUKTA_FARWARI, _PRECOMPOSED_FARWARI, "फेब्रुवारी",
        "ફેબ્રુઆરી", "பிப்ரவரி", "ఫిబ్రవరి", "ফেব্রুয়ারি", "ಫೆಬ್ರವರಿ", "ഫെബ്രുവരി"],
    3: ["march", "mar", "मार्च", "માર્ચ", "மார்ச்", "మార్చి", "মার্চ", "ಮಾರ್ಚ್", "മാർച്ച്"],
    4: ["april", "apr", "aprail", "अप्रैल", "अप्रेल", "एप्रिल", "એપ્રિલ", "ஏப்ரல்", "ఏప్రిల్", "এপ্রিল", "ಏಪ್ರಿಲ್", "ഏപ്രിൽ"],
    5: ["may", "मई", "मे", "મે", "மே", "మే", "মে", "ಮೇ", "മേയ്"],
    6: ["june", "jun", "joon", "जून", "જૂન", "ஜூன்", "జూన్", "জুন", "ಜೂನ್", "ജൂൺ"],
    7: ["july", "jul", "julai", "जुलाई", "जुलै", "જુલાઈ", "ஜூலை", "జూలై", "জুলাই", "ಜುಲೈ", "ജൂലൈ"],
    8: ["august", "aug", "agast", "अगस्त", "ऑगस्ट", "ઑગસ્ટ", "ઓગસ્ટ", "ஆகஸ்ட்", "ఆగస్టు", "আগস্ট", "ಆಗಸ್ಟ್", "ഓഗസ്റ്റ്"],
    9: ["september", "sept", "sep", "sitambar", "सितंबर", "सितम्बर", "सप्टेंबर", "સપ્ટેમ્બર", "செப்டம்பர்",
        "సెప్టెంబర్", "সেপ্টেম্বর", "ಸೆಪ್ಟೆಂಬರ್", "സെപ്റ്റംബർ"],
    10: ["october", "oct", "aktubar", "अक्टूबर", "अक्तूबर", "ऑक्टोबर", "ઑક્ટોબર", "ઓક્ટોબર", "அக்டோபர்",
         "అక్టోబర్", "অক্টোবর", "ಅಕ್ಟೋಬರ್", "ഒക്ടോബർ"],
    11: ["november", "nov", "navambar", "नवंबर", "नवम्बर", "नोव्हेंबर", "નવેમ્બર", "நவம்பர்", "నవంబర్",
         "নভেম্বর", "ನವೆಂಬರ್", "നവംബർ"],
    12: ["december", "dec", "disambar", "दिसंबर", "दिसम्बर", "डिसेंबर", "ડિસેમ્બર", "டிசம்பர்", "డిసెంబర్",
         "ডিসেম্বর", "ಡಿಸೆಂಬರ್", "ഡിസംബർ"],
}

_MONTH_LOOKUP: Dict[str, int] = {}
_latin_alts: List[str] = []
_indic_alts: List[str] = []
for _m, _names in _MONTH_SPELLINGS.items():
    for _n in _names:
        _key = _n.lower()
        _MONTH_LOOKUP[_key] = _m
        if _n.isascii():
            _latin_alts.append(re.escape(_key))
        elif len(_key) <= 2:
            # Very short Indic month names (मे / મે / மே ...) are also ordinary words or suffixes:
            # only accept them as a whole word.
            _indic_alts.append(re.escape(_key) + r"(?![\u0900-\u0DFF])")
        else:
            _indic_alts.append(re.escape(_key))
_latin_alts.sort(key=len, reverse=True)
_indic_alts.sort(key=len, reverse=True)
_MONTH_RX = rf"(?:(?<![a-z])(?:{'|'.join(_latin_alts)})(?![a-z])|(?:{'|'.join(_indic_alts)}))"

_LOCAL_MONTHS: Dict[str, List[str]] = {
    "hi": ["जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर"],
    "mr": ["जानेवारी", "फेब्रुवारी", "मार्च", "एप्रिल", "मे", "जून", "जुलै", "ऑगस्ट", "सप्टेंबर", "ऑक्टोबर", "नोव्हेंबर", "डिसेंबर"],
    "gu": ["જાન્યુઆરી", "ફેબ્રુઆરી", "માર્ચ", "એપ્રિલ", "મે", "જૂન", "જુલાઈ", "ઑગસ્ટ", "સપ્ટેમ્બર", "ઑક્ટોબર", "નવેમ્બર", "ડિસેમ્બર"],
    "ta": ["ஜனவரி", "பிப்ரவரி", "மார்ச்", "ஏப்ரல்", "மே", "ஜூன்", "ஜூலை", "ஆகஸ்ட்", "செப்டம்பர்", "அக்டோபர்", "நவம்பர்", "டிசம்பர்"],
    "te": ["జనవరి", "ఫిబ్రవరి", "మార్చి", "ఏప్రిల్", "మే", "జూన్", "జూలై", "ఆగస్టు", "సెప్టెంబర్", "అక్టోబర్", "నవంబర్", "డిసెంబర్"],
    "bn": ["জানুয়ারি", "ফেব্রুয়ারি", "মার্চ", "এপ্রিল", "মে", "জুন", "জুলাই", "আগস্ট", "সেপ্টেম্বর", "অক্টোবর", "নভেম্বর", "ডিসেম্বর"],
    "kn": ["ಜನವರಿ", "ಫೆಬ್ರವರಿ", "ಮಾರ್ಚ್", "ಏಪ್ರಿಲ್", "ಮೇ", "ಜೂನ್", "ಜುಲೈ", "ಆಗಸ್ಟ್", "ಸೆಪ್ಟೆಂಬರ್", "ಅಕ್ಟೋಬರ್", "ನವೆಂಬರ್", "ಡಿಸೆಂಬರ್"],
    "ml": ["ജനുവരി", "ഫെബ്രുവരി", "മാർച്ച്", "ഏപ്രിൽ", "മേയ്", "ജൂൺ", "ജൂലൈ", "ഓഗസ്റ്റ്", "സെപ്റ്റംബർ", "ഒക്ടോബർ", "നവംബർ", "ഡിസംബർ"],
}
_LOCAL_MONTHS["hr"] = _LOCAL_MONTHS["hi"]

# ---------------------------------------------------------------------------
# Patterns
# ---------------------------------------------------------------------------
_YEAR = r"(20\d{2})(?!\d)"
# A number followed by one of these is a price / quantity, not a day or a year.
_QTY_OR_CUR_AFTER = (
    r"(?!\s*(?:rupees?|rupaye|rs\b|inr|usd|dollars?|euros?|pcs?\b|pieces?|sarees?|stoles?|dupatt(?:as?|e|aa|ey)|shawls?|shaals?|kurt(?:as?|e|is?|ies)|स्टोल|दुपट्ट[ाे]|शॉल|शाल|कुर्त[ाेी]|units?|meters?|metres?|sets?|kg\b|"
    r"per\b|each\b|रुपय|रूपय|रुपए|रूपए|डॉलर|पीस|नग|साड|मीटर|सेट|રૂપિ|ડૉલર|ડોલર|પીસ|સાડી|મીટર|સેટ|"
    r"ரூபாய்|டாலர்|பீஸ்|சேலை|చీర|రూపాయ|డాలర్|పీస్|টাকা|ডলার|পিস|ರೂಪಾಯಿ|ಡಾಲರ್|ಪೀಸ್|രൂപ|ഡോളർ|പീസ്))"
)
_DAY = r"(?<![\d.,/])(\d{1,2})(?![\d])"

_DM_RE = re.compile(
    rf"{_DAY}(?:st|nd|rd|th)?\s*(?:of\s+|को\s+)?(?P<month>{_MONTH_RX})(?:[\s,]*(?P<year>{_YEAR}){_QTY_OR_CUR_AFTER})?"
)
_MD_RE = re.compile(
    rf"(?P<month>{_MONTH_RX})\s*(?P<day>\d{{1,2}})(?:st|nd|rd|th)?(?![\d/]){_QTY_OR_CUR_AFTER}"
    rf"(?:[\s,]*(?P<year>{_YEAR}){_QTY_OR_CUR_AFTER})?"
)
_NUM_FULL_RE = re.compile(r"(?<![\d.,/])(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4}|\d{2})(?![\d/])")
_CUE_AFTER = r"(?:tak|तक|by|before|till|until|पर्यंत|પહેલા|સુધી|se\s+pehle|से\s+पहले)(?![a-z\u0900-\u0DFF])"
_NUM_SHORT_AFTER_RE = re.compile(
    rf"(?<![\d.,/])(\d{{1,2}})[/\-](\d{{1,2}})(?![\d/\-.])(?=\s*(?:को\s+|ko\s+|on\s+)?{_CUE_AFTER})"
)
_NUM_SHORT_BEFORE_RE = re.compile(
    r"\b(?:by|before|till|until|on)\s+(\d{1,2})[/\-](\d{1,2})(?![\d/\-.])"
)
_TARIKH_RE = re.compile(
    rf"{_DAY}(?:st|nd|rd|th)?\s*(?:तारीख|तारिख|तरीख|तारखे|તારીખ|tarikh|tareekh|tarik|(?<![a-z])date(?![a-z]))"
)
_EN_ORD_RE = re.compile(
    r"\b(?:by|before|till|until|on)\s+(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)\b"
    r"|(?<![\d.])(\d{1,2})(?:st|nd|rd|th)\s+(?:tak|तक|se\s+pehle|से\s+पहले)(?![a-z])"
)

_CUE_ANYWHERE = re.compile(
    r"(?:\btak\b|तक|पर्यंत|पर्यन्त|સુધી|સુધીમાં|\bby\b|\bbefore\b|\buntil\b|\btill\b|se\s+pehle|से\s+पहले|પહેલા|પહેલાં|"
    r"chahiye|chaiye|चाहिए|चाहिये|हवे|हव्यात|हवी|જોઈએ|જોઇએ|needed|required|need\b|deliver|delivery|dispatch|ship|"
    r"डिलीवरी|डिलिव्हरी|ડિલિવરી|भेज|bhej|mil\s*jaye|मिल\s*जाए|मिळावे|મળી)",
    re.I,
)

_WEEKDAYS: Dict[str, int] = {}
for _wd, _names in enumerate([
    ["monday", "somvar", "somwar", "सोमवार", "સોમવાર"],
    ["tuesday", "mangalvar", "mangalwar", "मंगलवार", "मंगळवार", "મંગળવાર"],
    ["wednesday", "budhvar", "budhwar", "बुधवार", "બુધવાર"],
    ["thursday", "guruvar", "guruwar", "veervar", "गुरुवार", "बृहस्पतिवार", "वीरवार", "ગુરુવાર"],
    ["friday", "shukravar", "shukrawar", "शुक्रवार", "શુક્રવાર"],
    ["saturday", "shanivar", "shaniwar", "शनिवार", "શનિવાર"],
    ["sunday", "ravivar", "raviwar", "itwar", "रविवार", "इतवार", "રવિવાર"],
]):
    for _n in _names:
        _WEEKDAYS[_n] = _wd
_WEEKDAY_RE = re.compile(
    rf"(?:(?<![a-z])(?:{'|'.join(sorted((re.escape(n) for n in _WEEKDAYS if n.isascii()), key=len, reverse=True))})(?![a-z])"
    rf"|(?:{'|'.join(sorted((re.escape(n) for n in _WEEKDAYS if not n.isascii()), key=len, reverse=True))}))"
)

_END_OF_MONTH_RE = re.compile(
    r"end\s+of\s+(?:the\s+)?month|month[\s\-]*end|mahine\s+ke\s+(?:end|ant|akhir)|"
    r"महीने\s*के\s*(?:अंत|आखिर|अंतिम|आख़िर)|महिन्याच्या\s*(?:शेवटी|अखेर)|મહિનાના\s*(?:અંત|છેડે|છેલ્લે)"
)

# (key, English label, regex) for "no exact date" requests
_VAGUE: List[Tuple[str, str, "re.Pattern[str]"]] = [
    ("next_week", "next week", re.compile(
        r"next\s+week|agle\s+(?:hafte|hafta)|अगले\s*(?:हफ्ते|हफ़्ते|हफ्ता|सप्ताह)|आने\s*वाले\s*(?:हफ्ते|हफ़्ते)|"
        r"पुढच्या\s*आठवड्यात|पुढील\s*आठवड्यात|આવતા\s*અઠવાડિયે|આવતા\s*અઠવાડિયામાં")),
    ("this_week", "this week", re.compile(
        r"this\s+week|\bis\s+(?:hafte|hafta)\b|इस\s*(?:हफ्ते|हफ़्ते|हफ्ता)|या\s*आठवड्यात|આ\s*અઠવાડિયે")),
    ("next_month", "next month", re.compile(
        r"next\s+month|agle\s+mahine|अगले\s*(?:महीने|महीना)|पुढच्या\s*महिन्यात|આવતા\s*મહિને")),
]
_EVENTS: List[Tuple[str, str, "re.Pattern[str]"]] = [
    ("diwali", "Diwali", re.compile(
        r"diwali|deepavali|dipawali|दिवाली|दीपावली|दिवाळी|દિવાળી|தீபாவளி|దీపావళి|দীপাবলি|ದೀಪಾವಳಿ|ദീപാവലി")),
    ("holi", "Holi", re.compile(r"(?<![a-z])holi(?![a-z])|होली|होळी|હોળી|ஹோலி|హోలీ|হোলি|ಹೋಳಿ|ഹോളി")),
    ("eid", "Eid", re.compile(r"(?<![a-z])eid(?![a-z])|ईद|ઈદ|ஈத்|ఈద్|ঈদ|ಈದ್|ഈദ്")),
    ("rakhi", "Rakhi", re.compile(
        r"rakhi|raksha\s*bandhan|राखी|रक्षाबंधन|રાખી|ராக்கி|రాఖీ|রাখি|ರಾಖಿ|രാഖി")),
]
_VAGUE_LABEL = {k: label for k, label, _ in _VAGUE}
_EVENT_LABEL = {k: label for k, label, _ in _EVENTS}

_URGENT_RE = re.compile(
    r"\burgent(?:ly)?\b|\basap\b|as\s+soon\s+as\s+possible|\bimmediately\b|\bjaldi\b|\bturant\b|\bturat\b|\bfauran\b|"
    r"जल्दी|तुरंत|फौरन|फ़ौरन|लवकर|तातडीने|तातडी|ताबडतोब|જલ્દી|ઝડપથી|તાત્કાલિક|તરત"
)

_REL_DAYS: List[Tuple[str, int, bool, "re.Pattern[str]"]] = [
    # (name, offset_days, ambiguous_past_future, regex): the longest phrase first
    ("day after tomorrow", 2, False, re.compile(r"day\s+after\s+tomorrow")),
    ("parso", 2, True, re.compile(r"(?<![a-z])pars[oa]n?(?![a-z])|परसों|परसो|परवा|પરમદિવસે?|પરમ\s*દિવસે")),
    ("tomorrow", 1, False, re.compile(r"\btomorrow\b|उद्या|કાલે")),
    ("kal", 1, True, re.compile(r"(?<![a-z])kal(?![a-z])|(?<![\u0900-\u097f])कल(?![\u0900-\u097f])|(?<![\u0A80-\u0AFF])કાલ(?![\u0A80-\u0AFF])")),
    ("today", 0, False, re.compile(r"\btoday\b|(?<![a-z])aaj(?![a-z])|(?<![\u0900-\u097f])आज(?:च)?(?![\u0900-\u097f])|આજે|(?<![\u0A80-\u0AFF])આજ(?![\u0A80-\u0AFF])")),
]


def _overlaps(span: Tuple[int, int], spans: List[Tuple[int, int]]) -> bool:
    return any(not (span[1] <= s or span[0] >= e) for s, e in spans)


def _safe_date(year: int, month: int, day: int) -> Optional[date]:
    try:
        return date(year, month, day)
    except ValueError:
        return None


def english_label(d: date) -> str:
    return f"{d.day} {EN_MONTHS[d.month - 1]} {d.year}"


def _last_day_of_month(d: date) -> date:
    nxt = date(d.year + (d.month == 12), (d.month % 12) + 1, 1)
    return nxt - timedelta(days=1)


# ---------------------------------------------------------------------------
# Resolving a day + month (+ optional year) against today
# ---------------------------------------------------------------------------
def _resolve_day_month(day: int, month: int, year: Optional[int], today: date) -> Tuple[Optional[date], bool, Optional[str]]:
    """Return (date | None, needs_confirm, note)."""
    name = f"{day} {EN_MONTHS[month - 1]}"
    if year is not None:
        d = _safe_date(year, month, day)
        if d is None:
            return None, True, f"{name} {year} is not a real date"
        if d < today:
            return d, True, f"{english_label(d)} has already passed"
        return d, False, None

    this_year = _safe_date(today.year, month, day)
    if this_year is not None and this_year >= today:
        return this_year, False, None
    nxt: Optional[date] = None
    for y in range(today.year + 1, today.year + 6):  # 29 Feb needs a leap year
        nxt = _safe_date(y, month, day)
        if nxt is not None:
            break
    if nxt is None:
        return None, True, f"{name} is not a real date"
    if this_year is not None and (today - this_year).days <= _JUST_PASSED_DAYS:
        return nxt, True, f"{name} has just passed this year; read as {english_label(nxt)}"
    return nxt, False, None


def _resolve_day_only(day: int, today: date) -> Tuple[Optional[date], bool, Optional[str]]:
    if not 1 <= day <= 31:
        return None, True, f"day {day} is not valid"
    y, m = today.year, today.month
    for _ in range(14):
        d = _safe_date(y, m, day)
        if d is not None and d >= today:
            return d, False, None
        m += 1
        if m == 13:
            y, m = y + 1, 1
    return None, True, f"day {day} is not valid"


def _next_weekday(target: int, today: date) -> date:
    delta = (target - today.weekday()) % 7
    return today + timedelta(days=delta or 7)  # "Monday tak" said on a Monday = next Monday


# ---------------------------------------------------------------------------
# Public parser
# ---------------------------------------------------------------------------
def _empty() -> Dict[str, Any]:
    return {
        "found": False, "kind": None, "iso": None, "label": None, "key": None,
        "confirm": False, "note": None, "urgent": False, "spans": [],
    }


def find_deadline(text: str, today: Optional[date] = None) -> Dict[str, Any]:
    """Find the delivery deadline in free text (any supported script). Never raises."""
    out = _empty()
    lower = (text or "").lower()
    if not lower.strip():
        return out
    today = today or today_ist()

    spans: List[Tuple[int, int]] = []
    found: List[Tuple[int, Optional[date], bool, Optional[str], Tuple[int, int]]] = []
    # (position, date, confirm, note, span)

    def _take(span: Tuple[int, int], d: Optional[date], confirm: bool, note: Optional[str], raw: str) -> None:
        if _overlaps(span, spans):
            return
        spans.append(span)
        found.append((span[0], d, confirm, note if d is not None or note else f"could not read the date '{raw}'", span))

    for m in _NUM_FULL_RE.finditer(lower):
        day, mon, yr = int(m.group(1)), int(m.group(2)), int(m.group(3))
        yr = yr + 2000 if yr < 100 else yr
        if 1 <= mon <= 12 and 1 <= day <= 31:
            d, confirm, note = _resolve_day_month(day, mon, yr, today)
            _take(m.span(), d, confirm, note, m.group(0))
    for m in _DM_RE.finditer(lower):
        day = int(m.group(1))
        mon = _MONTH_LOOKUP.get(m.group("month"))
        if mon is None or not 1 <= day <= 31:
            continue
        yr = int(m.group("year")) if m.group("year") else None
        d, confirm, note = _resolve_day_month(day, mon, yr, today)
        _take(m.span(), d, confirm, note, m.group(0))
    for m in _MD_RE.finditer(lower):
        day = int(m.group("day"))
        mon = _MONTH_LOOKUP.get(m.group("month"))
        if mon is None or not 1 <= day <= 31:
            continue
        yr = int(m.group("year")) if m.group("year") else None
        d, confirm, note = _resolve_day_month(day, mon, yr, today)
        _take(m.span(), d, confirm, note, m.group(0))
    for rx in (_NUM_SHORT_AFTER_RE, _NUM_SHORT_BEFORE_RE):
        for m in rx.finditer(lower):
            day, mon = int(m.group(1)), int(m.group(2))
            if not (1 <= day <= 31 and 1 <= mon <= 12):
                continue
            d, confirm, note = _resolve_day_month(day, mon, None, today)
            if d is not None and day <= 12 and day != mon:
                confirm = True
                note = f"{day}/{mon} read as day/month: {english_label(d)}"
            _take(m.span(), d, confirm, note, m.group(0))
    for m in _TARIKH_RE.finditer(lower):
        d, confirm, note = _resolve_day_only(int(m.group(1)), today)
        _take(m.span(), d, confirm, note, m.group(0))
    for m in _EN_ORD_RE.finditer(lower):
        day = int(m.group(1) or m.group(2))
        d, confirm, note = _resolve_day_only(day, today)
        _take(m.span(), d, confirm, note, m.group(0))

    has_cue = bool(_CUE_ANYWHERE.search(lower))
    chosen: Optional[Tuple[Optional[date], bool, Optional[str]]] = None
    kind: Optional[str] = None
    key: Optional[str] = None
    label: Optional[str] = None

    if found:
        found.sort(key=lambda item: item[0])
        distinct = {f[1] for f in found if f[1] is not None}
        pick = found[-1]  # "from X to Y": the later date is the deadline
        d, confirm, note = pick[1], pick[2], pick[3]
        if len(distinct) > 1 or (len(found) > 1 and len(distinct) == 0):
            confirm = True
            note = f"more than one date heard; using {english_label(d)}" if d else note
        chosen = (d, confirm, note)
        kind = "date"
        if d is None:
            kind, key, label = "vague", "invalid", lower[pick[4][0]:pick[4][1]].strip()
    else:
        # Concrete relative dates
        for name, offset, ambiguous, rx in _REL_DAYS:
            m = rx.search(lower)
            if m and has_cue and not _overlaps(m.span(), spans):
                spans.append(m.span())
                d = today + timedelta(days=offset)
                note = f"'{name}' can mean {'tomorrow or yesterday' if offset == 1 else 'the day after tomorrow or the day before yesterday'}; read as {english_label(d)}" if ambiguous else None
                chosen = (d, ambiguous, note)
                kind = "date"
                break
        if kind is None:
            m = _END_OF_MONTH_RE.search(lower)
            if m:
                spans.append(m.span())
                chosen = (_last_day_of_month(today), False, None)
                kind = "date"
        if kind is None and has_cue:
            m = _WEEKDAY_RE.search(lower)
            if m and m.group(0) in _WEEKDAYS:
                spans.append(m.span())
                chosen = (_next_weekday(_WEEKDAYS[m.group(0)], today), False, None)
                kind = "date"
        if kind is None:
            for k, lab, rx in _VAGUE:
                m = rx.search(lower)
                if m and not _overlaps(m.span(), spans):
                    spans.append(m.span())
                    kind, key, label = "vague", k, lab
                    chosen = (None, True, f"'{lab}' is not an exact date")
                    break
        if kind is None and has_cue:
            for k, lab, rx in _EVENTS:
                m = rx.search(lower)
                if m and not _overlaps(m.span(), spans):
                    spans.append(m.span())
                    kind, key, label = "event", k, lab
                    chosen = (None, True, f"{lab} falls on a different date every year; please give the exact date")
                    break

    if kind is not None and chosen is not None:
        d, confirm, note = chosen
        out.update(found=True, kind=kind, confirm=bool(confirm), note=note)
        if d is not None:
            out["iso"] = d.isoformat()
            out["label"] = english_label(d)
        else:
            out["key"] = key
            out["label"] = label

    urgent = _URGENT_RE.search(lower)
    if urgent:
        out["urgent"] = True
        out["found"] = True
        spans.append(urgent.span())
    out["spans"] = list(spans)
    return out


# ---------------------------------------------------------------------------
# Entity helpers
# ---------------------------------------------------------------------------
DEADLINE_DEFAULTS: Dict[str, Any] = {
    "deadline_iso": None,
    "deadline_label": None,
    "deadline_kind": None,
    "deadline_key": None,
    "deadline_confirm": False,
    "deadline_note": None,
    "deadline_source": None,
    "urgent": False,
}


def deadline_entities(info: Dict[str, Any], source: str = "spoken") -> Dict[str, Any]:
    """Map find_deadline() output onto the entity fields."""
    ent = dict(DEADLINE_DEFAULTS)
    if info.get("kind"):
        ent.update(
            deadline_iso=info.get("iso"),
            deadline_label=info.get("label"),
            deadline_kind=info.get("kind"),
            deadline_key=info.get("key"),
            deadline_confirm=bool(info.get("confirm")),
            deadline_note=info.get("note"),
            deadline_source=source,
        )
    ent["urgent"] = bool(info.get("urgent"))
    return ent


def has_deadline(entities: Dict[str, Any]) -> bool:
    return bool((entities or {}).get("deadline_kind"))


def deadline_date(entities: Dict[str, Any]) -> Optional[date]:
    iso = (entities or {}).get("deadline_iso")
    if not iso:
        return None
    try:
        return date.fromisoformat(str(iso))
    except ValueError:
        return None


def check_feasibility(entities: Dict[str, Any], lead_days: Optional[float], today: Optional[date] = None) -> Optional[Dict[str, Any]]:
    """Can production (lead time) finish before the deadline? None when not comparable."""
    d = deadline_date(entities)
    if d is None or lead_days is None:
        return None
    today = today or today_ist()
    available = (d - today).days
    return {"available_days": available, "lead_days": float(lead_days), "fits": float(lead_days) <= available}


# ---------------------------------------------------------------------------
# The BUYER's requirement vs. what the ARTISAN offers
# ---------------------------------------------------------------------------
def timeline_to_days(timeline: Optional[str]) -> Optional[float]:
    """'2 weeks' -> 14.0, '10 days' -> 10.0, '1 month' -> 30.0 (None when unreadable)."""
    m = re.match(r"\s*(\d+(?:\.\d+)?)\s*(week|day|month)s?\s*$", str(timeline or "").lower())
    if not m:
        return None
    return float(m.group(1)) * {"week": 7, "day": 1, "month": 30}[m.group(2)]


def buyer_need_from_entities(entities: Optional[Dict[str, Any]], today: Optional[date] = None) -> Optional[Dict[str, Any]]:
    """What the buyer REQUIRES, read from the entities of the buyer's own message.

    A requirement can be an exact date ("by 1 January"), a duration ("within 1 week" / "delivery in
    10 days"), something vague ("next week", "Diwali"), or just "urgent". A duration is resolved to a
    FIXED date now (the day the message is read) and that date is stored with the deal, so it does
    not drift: "in 10 days" said three days ago is 7 days away today, not 10.
    Returns None when the buyer gave no requirement.
    """
    ent = entities or {}
    today = today or today_ist()
    need: Optional[Dict[str, Any]] = None
    kind = ent.get("deadline_kind")
    if kind == "date" and deadline_date(ent):
        d = deadline_date(ent)
        need = {"kind": "date", "iso": d.isoformat(), "label": english_label(d), "within_days": None, "key": None,
                "text": ent.get("deadline_label")}
    elif kind in ("vague", "event"):
        need = {"kind": kind, "iso": None, "label": ent.get("deadline_label"), "within_days": None,
                "key": ent.get("deadline_key"), "text": ent.get("deadline_label")}
    else:
        days = timeline_to_days(ent.get("timeline"))
        if days:
            d = today + timedelta(days=int(round(days)))
            need = {"kind": "relative", "iso": d.isoformat(), "label": english_label(d), "within_days": days,
                    "key": None, "text": ent.get("timeline")}
    urgent = bool(ent.get("urgent"))
    if need is None and not urgent:
        return None
    if need is None:
        need = {"kind": "urgent", "iso": None, "label": None, "within_days": None, "key": None, "text": None}
    need["urgent"] = urgent
    need["confirm"] = bool(ent.get("deadline_confirm")) and need["kind"] in ("date", "vague", "event")
    need["note"] = ent.get("deadline_note") if need["confirm"] else None
    need["resolved_on"] = today.isoformat()
    return need


def assess_delivery(
    need: Optional[Dict[str, Any]],
    lead_days: Optional[float],
    promised_iso: Optional[str] = None,
    today: Optional[date] = None,
) -> Optional[Dict[str, Any]]:
    """Judge the artisan's offer (lead time, or an explicit promised date) against the buyer's need.

    status: "fits" | "late" | "unknown" (artisan gave no time) | "vague" | "urgent"
    """
    if not need:
        return None
    today = today or today_ist()
    ready: Optional[date] = None
    basis: Optional[str] = None
    if promised_iso:
        try:
            ready, basis = date.fromisoformat(str(promised_iso)), "promised"
        except ValueError:
            ready = None
    if ready is None and lead_days is not None:
        ready, basis = today + timedelta(days=int(-(-float(lead_days) // 1))), "lead_time"  # round up whole days

    check: Dict[str, Any] = {
        "need_kind": need.get("kind"), "need_iso": need.get("iso"), "need_label": need.get("label"),
        "ready_iso": ready.isoformat() if ready else None,
        "ready_label": english_label(ready) if ready else None,
        "basis": basis, "late_days": None, "slack_days": None,
    }
    if not need.get("iso"):
        check["status"] = "vague" if need.get("kind") in ("vague", "event") else "urgent"
        return check
    if ready is None:
        check["status"] = "unknown"
        return check
    need_d = date.fromisoformat(need["iso"])
    delta = (need_d - ready).days
    if delta >= 0:
        check.update(status="fits", slack_days=delta)
    else:
        check.update(status="late", late_days=-delta)
    return check


def need_english_lines(need: Optional[Dict[str, Any]], check: Optional[Dict[str, Any]]) -> List[str]:
    """Detail lines for the English quote (also what verification must ignore)."""
    if not need:
        return []
    lines: List[str] = []
    if need.get("iso"):
        lines.append(f"Buyer's Requested Delivery: by {need['label']}")
    elif need.get("kind") in ("vague", "event") and need.get("label"):
        lines.append(f"Buyer's Requested Delivery: {need['label']} (exact date not given)")
    elif need.get("urgent"):
        lines.append("Buyer's Requested Delivery: as soon as possible")
    if check and check.get("basis") == "lead_time" and check.get("ready_label"):
        lines.append(f"Our Estimated Ready Date: {check['ready_label']}")
    return lines


def need_english_warning(need: Optional[Dict[str, Any]], check: Optional[Dict[str, Any]], lead_text: Optional[str]) -> Optional[str]:
    """Warning for the artisan's screen about the buyer's deadline (None when all is well)."""
    if not need or not check:
        return None
    status = check.get("status")
    label = need.get("label")
    if status == "late":
        what = f"your {lead_text} lead time" if check.get("basis") == "lead_time" and lead_text else "your delivery date"
        return (
            f"Buyer's deadline: they need it by {label}, but {what} means ready around {check['ready_label']} "
            f"({check['late_days']} day{'s' if check['late_days'] != 1 else ''} late). "
            "Say a shorter lead time with 'Edit by Voice', or tell the buyer."
        )
    if status == "unknown":
        return (
            f"Buyer's deadline: they need it by {label}, but you have not said when you can deliver. "
            "Add your lead time with 'Edit by Voice'."
        )
    if status == "vague" and need.get("label"):
        return f"Buyer's deadline: they said '{need['label']}' without an exact date. Ask them for the date."
    return None


# ---------------------------------------------------------------------------
# Localized sentences (native script only: these are spoken aloud)
# New strings: pending native-speaker review (see CHANGES.md).
# ---------------------------------------------------------------------------
_PHRASES = ("next_week", "this_week", "next_month", "diwali", "holi", "eid", "rakhi")

DEADLINE_PACKS: Dict[str, Dict[str, Any]] = {
    "hi": {
        "date": "डिलीवरी की अंतिम तारीख {date} है",
        "vague": "डिलीवरी {when} चाहिए, पक्की तारीख अभी तय नहीं है",
        "urgent": "यह ऑर्डर जल्दी चाहिए",
        "unclear": "डिलीवरी की तारीख साफ़ नहीं सुनी, कृपया तारीख दोबारा बताएँ",
        "buyer_date": "उन्हें यह {date} तक चाहिए",
        "buyer_vague": "उन्हें यह {when} चाहिए, पक्की तारीख नहीं बताई",
        "pt_deadline": "आख़िरी तारीख: {date}",
        "when": dict(zip(_PHRASES, ["अगले हफ्ते तक", "इस हफ्ते तक", "अगले महीने तक", "दिवाली तक", "होली तक", "ईद तक", "राखी तक"])),
    },
    "mr": {
        "date": "डिलिव्हरीची अंतिम तारीख {date} आहे",
        "vague": "डिलिव्हरी {when} हवी आहे, नेमकी तारीख अजून ठरलेली नाही",
        "urgent": "ही ऑर्डर तातडीने हवी आहे",
        "unclear": "डिलिव्हरीची तारीख स्पष्ट ऐकू आली नाही, कृपया तारीख पुन्हा सांगा",
        "buyer_date": "त्यांना ही ऑर्डर {date} पर्यंत हवी आहे",
        "buyer_vague": "त्यांना ही ऑर्डर {when} हवी आहे, नेमकी तारीख सांगितली नाही",
        "pt_deadline": "अंतिम तारीख: {date}",
        "when": dict(zip(_PHRASES, ["पुढच्या आठवड्यापर्यंत", "या आठवड्यापर्यंत", "पुढच्या महिन्यापर्यंत", "दिवाळीपर्यंत", "होळीपर्यंत", "ईदपर्यंत", "राखीपर्यंत"])),
    },
    "hr": {
        "date": "डिलीवरी की आखिरी तारीख {date} सै",
        "vague": "डिलीवरी {when} चाहिए, पक्की तारीख अभी तय कोनी",
        "urgent": "यो ऑर्डर जल्दी चाहिए",
        "unclear": "डिलीवरी की तारीख साफ़ कोनी सुणी, फेर तै बताओ",
        "buyer_date": "उननैं यो {date} तक चाहिए",
        "buyer_vague": "उननैं यो {when} चाहिए, पक्की तारीख कोनी बताई",
        "pt_deadline": "आखिरी तारीख: {date}",
        "when": dict(zip(_PHRASES, ["अगले हफ्ते तक", "इस हफ्ते तक", "अगले महीने तक", "दिवाली तक", "होली तक", "ईद तक", "राखी तक"])),
    },
    "gu": {
        "date": "ડિલિવરીની છેલ્લી તારીખ {date} છે",
        "vague": "ડિલિવરી {when} જોઈએ છે, પાક્કી તારીખ હજુ નક્કી નથી",
        "urgent": "આ ઓર્ડર જલ્દી જોઈએ છે",
        "unclear": "ડિલિવરીની તારીખ સ્પષ્ટ સંભળાઈ નથી, કૃપા કરીને ફરીથી કહો",
        "buyer_date": "તેમને આ {date} સુધી જોઈએ છે",
        "buyer_vague": "તેમને આ {when} જોઈએ છે, પાક્કી તારીખ કહી નથી",
        "pt_deadline": "છેલ્લી તારીખ: {date}",
        "when": dict(zip(_PHRASES, ["આવતા અઠવાડિયા સુધી", "આ અઠવાડિયા સુધી", "આવતા મહિના સુધી", "દિવાળી સુધી", "હોળી સુધી", "ઈદ સુધી", "રાખી સુધી"])),
    },
    "ta": {
        "date": "டெலிவரி கடைசி தேதி {date}",
        "vague": "டெலிவரி {when} வேண்டும், உறுதியான தேதி இன்னும் முடிவாகவில்லை",
        "urgent": "இந்த ஆர்டர் அவசரமாக வேண்டும்",
        "unclear": "டெலிவரி தேதி தெளிவாகக் கேட்கவில்லை, தயவுசெய்து மீண்டும் சொல்லுங்கள்",
        "buyer_date": "அவர்களுக்கு இது {date} தேதிக்குள் வேண்டும்",
        "buyer_vague": "அவர்களுக்கு இது {when} வேண்டும், உறுதியான தேதி சொல்லவில்லை",
        "pt_deadline": "கடைசி தேதி: {date}",
        "when": dict(zip(_PHRASES, ["அடுத்த வாரம் வரை", "இந்த வாரம் வரை", "அடுத்த மாதம் வரை", "தீபாவளி வரை", "ஹோலி வரை", "ஈத் வரை", "ராக்கி வரை"])),
    },
    "te": {
        "date": "డెలివరీ చివరి తేదీ {date}",
        "vague": "డెలివరీ {when} కావాలి, ఖచ్చితమైన తేదీ ఇంకా నిర్ణయం కాలేదు",
        "urgent": "ఈ ఆర్డర్ అత్యవసరంగా కావాలి",
        "unclear": "డెలివరీ తేదీ స్పష్టంగా వినబడలేదు, దయచేసి మళ్లీ చెప్పండి",
        "buyer_date": "వారికి ఇది {date} లోపు కావాలి",
        "buyer_vague": "వారికి ఇది {when} కావాలి, ఖచ్చితమైన తేదీ చెప్పలేదు",
        "pt_deadline": "చివరి తేదీ: {date}",
        "when": dict(zip(_PHRASES, ["వచ్చే వారం వరకు", "ఈ వారం వరకు", "వచ్చే నెల వరకు", "దీపావళి వరకు", "హోలీ వరకు", "ఈద్ వరకు", "రాఖీ వరకు"])),
    },
    "bn": {
        "date": "ডেলিভারির শেষ তারিখ {date}",
        "vague": "ডেলিভারি {when} দরকার, নির্দিষ্ট তারিখ এখনও ঠিক হয়নি",
        "urgent": "এই অর্ডার জরুরি ভিত্তিতে দরকার",
        "unclear": "ডেলিভারির তারিখ স্পষ্ট শোনা যায়নি, অনুগ্রহ করে আবার বলুন",
        "buyer_date": "তাদের এটি {date} এর মধ্যে দরকার",
        "buyer_vague": "তাদের এটি {when} দরকার, নির্দিষ্ট তারিখ বলেননি",
        "pt_deadline": "শেষ তারিখ: {date}",
        "when": dict(zip(_PHRASES, ["পরের সপ্তাহ পর্যন্ত", "এই সপ্তাহ পর্যন্ত", "পরের মাস পর্যন্ত", "দীপাবলি পর্যন্ত", "হোলি পর্যন্ত", "ঈদ পর্যন্ত", "রাখি পর্যন্ত"])),
    },
    "kn": {
        "date": "ಡೆಲಿವರಿಯ ಕೊನೆಯ ದಿನಾಂಕ {date}",
        "vague": "ಡೆಲಿವರಿ {when} ಬೇಕು, ನಿಖರ ದಿನಾಂಕ ಇನ್ನೂ ನಿಗದಿಯಾಗಿಲ್ಲ",
        "urgent": "ಈ ಆರ್ಡರ್ ತುರ್ತಾಗಿ ಬೇಕು",
        "unclear": "ಡೆಲಿವರಿ ದಿನಾಂಕ ಸ್ಪಷ್ಟವಾಗಿ ಕೇಳಿಸಲಿಲ್ಲ, ದಯವಿಟ್ಟು ಮತ್ತೆ ಹೇಳಿ",
        "buyer_date": "ಅವರಿಗೆ ಇದು {date} ರೊಳಗೆ ಬೇಕು",
        "buyer_vague": "ಅವರಿಗೆ ಇದು {when} ಬೇಕು, ನಿಖರ ದಿನಾಂಕ ಹೇಳಿಲ್ಲ",
        "pt_deadline": "ಕೊನೆಯ ದಿನಾಂಕ: {date}",
        "when": dict(zip(_PHRASES, ["ಮುಂದಿನ ವಾರದವರೆಗೆ", "ಈ ವಾರದವರೆಗೆ", "ಮುಂದಿನ ತಿಂಗಳವರೆಗೆ", "ದೀಪಾವಳಿಯವರೆಗೆ", "ಹೋಳಿಯವರೆಗೆ", "ಈದ್ ವರೆಗೆ", "ರಾಖಿಯವರೆಗೆ"])),
    },
    "ml": {
        "date": "ഡെലിവറിയുടെ അവസാന തീയതി {date}",
        "vague": "ഡെലിവറി {when} വേണം, കൃത്യമായ തീയതി ഇതുവരെ തീരുമാനിച്ചിട്ടില്ല",
        "urgent": "ഈ ഓർഡർ അടിയന്തരമായി വേണം",
        "unclear": "ഡെലിവറി തീയതി വ്യക്തമായി കേട്ടില്ല, ദയവായി വീണ്ടും പറയുക",
        "buyer_date": "അവർക്ക് ഇത് {date} നകം വേണം",
        "buyer_vague": "അവർക്ക് ഇത് {when} വേണം, കൃത്യമായ തീയതി പറഞ്ഞിട്ടില്ല",
        "pt_deadline": "അവസാന തീയതി: {date}",
        "when": dict(zip(_PHRASES, ["അടുത്ത ആഴ്ച വരെ", "ഈ ആഴ്ച വരെ", "അടുത്ത മാസം വരെ", "ദീപാവലി വരെ", "ഹോളി വരെ", "ഈദ് വരെ", "രാഖി വരെ"])),
    },
}


def _pack(lang: str) -> Dict[str, Any]:
    return DEADLINE_PACKS.get(lang) or DEADLINE_PACKS["hi"]


def format_date_local(iso: str, lang: str) -> str:
    """'2027-01-01' -> '1 जनवरी 2027' (native month name, ASCII digits)."""
    d = date.fromisoformat(iso)
    months = _LOCAL_MONTHS.get(lang) or _LOCAL_MONTHS["hi"]
    return f"{d.day} {months[d.month - 1]} {d.year}"


def _when_phrase(entities: Dict[str, Any], lang: str) -> Optional[str]:
    return _pack(lang)["when"].get(entities.get("deadline_key") or "")


def localize_deadline_sentence(entities: Dict[str, Any], lang: str) -> Optional[str]:
    """Spoken sentence for the deadline (or None). Native script, no Latin letters."""
    kind = (entities or {}).get("deadline_kind")
    if not kind:
        return None
    pack = _pack(lang)
    if kind == "date" and entities.get("deadline_iso"):
        return pack["date"].format(date=format_date_local(entities["deadline_iso"], lang))
    when = _when_phrase(entities, lang)
    if kind in ("vague", "event") and when:
        return pack["vague"].format(when=when)
    return pack["unclear"]


def localize_urgent_sentence(lang: str) -> str:
    return _pack(lang)["urgent"]


def buyer_deadline_text(entities: Dict[str, Any], lang: str) -> Optional[Tuple[str, str]]:
    """(clause, summary point) describing the buyer's deadline in the artisan's language."""
    kind = (entities or {}).get("deadline_kind")
    if not kind:
        return None
    pack = _pack(lang)
    if kind == "date" and entities.get("deadline_iso"):
        date_txt = format_date_local(entities["deadline_iso"], lang)
        return pack["buyer_date"].format(date=date_txt), pack["pt_deadline"].format(date=date_txt)
    when = _when_phrase(entities, lang)
    if kind in ("vague", "event") and when:
        return pack["buyer_vague"].format(when=when), pack["pt_deadline"].format(date=when)
    return None


# Spoken verdict on the buyer's requirement. New strings: pending native-speaker review.
NEED_SENTENCES: Dict[str, Dict[str, str]] = {
    "hi": {"fits": "ग्राहक को यह {date} तक चाहिए। आपका समय ठीक है, समय पर पहुँच जाएगा", "late": "ग्राहक को यह {date} तक चाहिए। आपका माल {days} दिन देर से तैयार होगा", "unknown": "ग्राहक को यह {date} तक चाहिए। आपने अपना समय अभी नहीं बताया"},
    "mr": {"fits": "ग्राहकाला हे {date} पर्यंत हवे आहे. तुमचा वेळ पुरेसा आहे, वेळेवर पोहोचेल", "late": "ग्राहकाला हे {date} पर्यंत हवे आहे. तुमचा माल {days} दिवस उशिरा तयार होईल", "unknown": "ग्राहकाला हे {date} पर्यंत हवे आहे. तुम्ही तुमचा वेळ अजून सांगितला नाही"},
    "hr": {"fits": "ग्राहक नैं यो {date} तक चाहिए। थारा टेम ठीक सै, टेम पै पहुंच ज्यागा", "late": "ग्राहक नैं यो {date} तक चाहिए। थारा माल {days} दिन देर तै तैयार होगा", "unknown": "ग्राहक नैं यो {date} तक चाहिए। थमनैं अपणा टेम कोनी बताया"},
    "gu": {"fits": "ગ્રાહકને આ {date} સુધી જોઈએ છે. તમારો સમય બરાબર છે, સમયસર પહોંચી જશે", "late": "ગ્રાહકને આ {date} સુધી જોઈએ છે. તમારો માલ {days} દિવસ મોડો તૈયાર થશે", "unknown": "ગ્રાહકને આ {date} સુધી જોઈએ છે. તમે તમારો સમય હજુ કહ્યો નથી"},
    "ta": {"fits": "வாடிக்கையாளருக்கு இது {date} தேதிக்குள் வேண்டும். உங்கள் நேரம் சரியாக உள்ளது, சரியான நேரத்தில் சென்றடையும்", "late": "வாடிக்கையாளருக்கு இது {date} தேதிக்குள் வேண்டும். உங்கள் பொருள் {days} நாள் தாமதமாக தயாராகும்", "unknown": "வாடிக்கையாளருக்கு இது {date} தேதிக்குள் வேண்டும். உங்கள் நேரத்தை இன்னும் சொல்லவில்லை"},
    "te": {"fits": "కస్టమర్‌కు ఇది {date} లోపు కావాలి. మీ సమయం సరిపోతుంది, సమయానికి చేరుతుంది", "late": "కస్టమర్‌కు ఇది {date} లోపు కావాలి. మీ సరుకు {days} రోజులు ఆలస్యంగా సిద్ధమవుతుంది", "unknown": "కస్టమర్‌కు ఇది {date} లోపు కావాలి. మీరు మీ సమయం ఇంకా చెప్పలేదు"},
    "bn": {"fits": "ক্রেতার এটি {date} এর মধ্যে দরকার। আপনার সময় ঠিক আছে, সময়মতো পৌঁছে যাবে", "late": "ক্রেতার এটি {date} এর মধ্যে দরকার। আপনার মাল {days} দিন দেরিতে তৈরি হবে", "unknown": "ক্রেতার এটি {date} এর মধ্যে দরকার। আপনি আপনার সময় এখনও বলেননি"},
    "kn": {"fits": "ಗ್ರಾಹಕರಿಗೆ ಇದು {date} ರೊಳಗೆ ಬೇಕು. ನಿಮ್ಮ ಸಮಯ ಸರಿಯಾಗಿದೆ, ಸಮಯಕ್ಕೆ ತಲುಪುತ್ತದೆ", "late": "ಗ್ರಾಹಕರಿಗೆ ಇದು {date} ರೊಳಗೆ ಬೇಕು. ನಿಮ್ಮ ಸರಕು {days} ದಿನ ತಡವಾಗಿ ಸಿದ್ಧವಾಗುತ್ತದೆ", "unknown": "ಗ್ರಾಹಕರಿಗೆ ಇದು {date} ರೊಳಗೆ ಬೇಕು. ನೀವು ನಿಮ್ಮ ಸಮಯವನ್ನು ಇನ್ನೂ ಹೇಳಿಲ್ಲ"},
    "ml": {"fits": "ഉപഭോക്താവിന് ഇത് {date} നകം വേണം. നിങ്ങളുടെ സമയം ശരിയാണ്, സമയത്ത് എത്തും", "late": "ഉപഭോക്താവിന് ഇത് {date} നകം വേണം. നിങ്ങളുടെ സാധനം {days} ദിവസം വൈകി തയ്യാറാകും", "unknown": "ഉപഭോക്താവിന് ഇത് {date} നകം വേണം. നിങ്ങൾ നിങ്ങളുടെ സമയം ഇതുവരെ പറഞ്ഞിട്ടില്ല"},
}


def localize_buyer_need_sentence(need: Optional[Dict[str, Any]], check: Optional[Dict[str, Any]], lang: str) -> Optional[str]:
    """What the artisan HEARS about the buyer's deadline, in their own language (no Latin letters)."""
    if not need or not check:
        return None
    pack = _pack(lang)
    sentences = NEED_SENTENCES.get(lang) or NEED_SENTENCES["hi"]
    status = check.get("status")
    if status in ("fits", "late", "unknown") and need.get("iso"):
        date_txt = format_date_local(need["iso"], lang)
        if status == "late":
            return sentences["late"].format(date=date_txt, days=check["late_days"])
        return sentences[status].format(date=date_txt)
    if status == "vague":
        when = pack["when"].get(need.get("key") or "")
        return pack["buyer_vague"].format(when=when) if when else None
    if status == "urgent":
        return pack["urgent"]
    return None


def buyer_need_text(need: Optional[Dict[str, Any]], lang: str) -> Optional[Tuple[Optional[str], str]]:
    """(clause | None, summary point) for the Buyer Message Reader. A duration like "in 1 week"
    already has its own clause there, so only the resolved date is added as a point."""
    if not need:
        return None
    pack = _pack(lang)
    if need.get("iso"):
        date_txt = format_date_local(need["iso"], lang)
        clause = pack["buyer_date"].format(date=date_txt) if need.get("kind") == "date" else None
        return clause, pack["pt_deadline"].format(date=date_txt)
    when = pack["when"].get(need.get("key") or "")
    if need.get("kind") in ("vague", "event") and when:
        return pack["buyer_vague"].format(when=when), pack["pt_deadline"].format(date=when)
    return None
