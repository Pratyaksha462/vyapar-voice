"""Per-device price sanity checks against recent confirmed quotes in SQLite."""

from __future__ import annotations

import sqlite3
import statistics
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.languages import DEFAULT_LANG, SUPPORTED_LANGS

_CURRENCY_WORDS: Dict[str, Dict[str, str]] = {
    "hi": {"INR": "रुपये", "USD": "डॉलर", "EUR": "यूरो", "GBP": "पाउंड"},
    "mr": {"INR": "रुपये", "USD": "डॉलर", "EUR": "युरो", "GBP": "पाउंड"},
    "hr": {"INR": "रुपये", "USD": "डॉलर", "EUR": "यूरो", "GBP": "पाउंड"},
    "gu": {"INR": "રૂપિયા", "USD": "ડૉલર", "EUR": "યુરો", "GBP": "પાઉન્ડ"},
    "ta": {"INR": "ரூபாய்", "USD": "டாலர்", "EUR": "யூரோ", "GBP": "பவுண்ட்"},
    "te": {"INR": "రూపాయలు", "USD": "డాలర్లు", "EUR": "యూరో", "GBP": "పౌండ్"},
    "bn": {"INR": "টাকা", "USD": "ডলার", "EUR": "ইউরো", "GBP": "পাউন্ড"},
    "kn": {"INR": "ರೂಪಾಯಿ", "USD": "ಡಾಲರ್", "EUR": "ಯೂರೋ", "GBP": "ಪೌಂಡ್"},
    "ml": {"INR": "രൂപ", "USD": "ഡോളർ", "EUR": "യൂറോ", "GBP": "പൗണ്ട്"},
}

_UNUSUAL_PRICE_TEMPLATES: Dict[str, str] = {
    "hi": "आपका सामान्य भाव लगभग {usual} है। यहाँ {current} लिखा है। क्या यह सही है?",
    "mr": "तुमचा नेहमीचा दर सुमारे {usual} आहे. इथे {current} लिहिले आहे. हे बरोबर आहे का?",
    "hr": "थारा आम भाव लगभग {usual} सै। अड़े {current} लिख्या सै। के यो सही सै?",
    "gu": "તમારો સામાન્ય ભાવ લગભગ {usual} છે. અહીં {current} લખ્યું છે. શું આ બરાબર છે?",
    "ta": "உங்கள் வழக்கமான விலை சுமார் {usual}. இங்கே {current} என்று உள்ளது. இது சரியா?",
    "te": "మీ సాధారణ ధర సుమారు {usual}. ఇక్కడ {current} అని ఉంది. ఇది సరైనదేనా?",
    "bn": "আপনার সাধারণ দাম প্রায় {usual}। এখানে {current} লেখা আছে। এটা কি ঠিক?",
    "kn": "ನಿಮ್ಮ ಸಾಮಾನ್ಯ ಬೆಲೆ ಸುಮಾರು {usual}. ಇಲ್ಲಿ {current} ಎಂದು ಇದೆ. ಇದು ಸರಿಯೇ?",
    "ml": "നിങ്ങളുടെ സാധാരണ വില ഏകദേശം {usual} ആണ്. ഇവിടെ {current} എന്ന് ഉണ്ട്. ഇത് ശരിയാണോ?",
}


def _fmt_num(val: float | int) -> str:
    f = float(val)
    if f.is_integer():
        return str(int(f))
    return f"{round(f, 2):g}"


def _norm_lang(lang: Optional[str]) -> str:
    code = (lang or "").strip().lower()
    return code if code in SUPPORTED_LANGS else DEFAULT_LANG


def _native_amount(val: float | int, currency: str, lang: str) -> str:
    words = _CURRENCY_WORDS.get(_norm_lang(lang), _CURRENCY_WORDS["hi"])
    cur_word = words.get(currency, words["INR"])
    return f"{_fmt_num(val)} {cur_word}"


def _spoken_question(usual_val: float | int, usual_cur: str, cur_val: float | int, cur_cur: str, lang: str) -> str:
    norm = _norm_lang(lang)
    tmpl = _UNUSUAL_PRICE_TEMPLATES.get(norm, _UNUSUAL_PRICE_TEMPLATES["hi"])
    return tmpl.format(
        usual=_native_amount(usual_val, usual_cur, norm),
        current=_native_amount(cur_val, cur_cur, norm),
    )


def evaluate_price_sanity(
    db_path: Path | str,
    *,
    device_id: str,
    product_keyword: Optional[str],
    unit_price: Optional[float],
    currency: Optional[str],
    lang: str = DEFAULT_LANG,
    history_limit: int = 10,
) -> Dict[str, Any]:
    """Compare a new quote against the device's last N confirmed quotes for the same product."""
    clean_device = (device_id or "").strip()
    clean_product = (product_keyword or "").strip().lower()
    clean_currency = (currency or "").strip().upper() or None

    if not clean_device or not clean_product or unit_price is None or unit_price <= 0 or not clean_currency:
        return {
            "status": "no_history",
            "median": None,
            "currency": clean_currency,
            "reason": None,
            "spoken_question": None,
        }

    with sqlite3.connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT unit_price, currency
            FROM drafts
            WHERE device_id = ?
              AND confirmed = 1
              AND product_keyword = ?
              AND unit_price IS NOT NULL
              AND unit_price > 0
              AND currency IS NOT NULL
              AND currency != ''
            ORDER BY id DESC
            LIMIT ?
            """,
            (clean_device, clean_product, int(history_limit)),
        ).fetchall()

    if not rows:
        return {
            "status": "no_history",
            "median": None,
            "currency": clean_currency,
            "reason": None,
            "spoken_question": None,
        }

    all_currencies = [str(r[1]).upper() for r in rows]
    usual_currency = Counter(all_currencies).most_common(1)[0][0]

    # Flag currency switch against this device's usual currency for this product
    if clean_currency != usual_currency:
        usual_prices = [float(r[0]) for r in rows if str(r[1]).upper() == usual_currency]
        med = round(statistics.median(usual_prices), 4)
        med_out: float | int = int(med) if float(med).is_integer() else med
        return {
            "status": "unusual",
            "median": med_out,
            "currency": usual_currency,
            "reason": (
                f"Currency {clean_currency} differs from your usual {usual_currency} "
                f"(about {_fmt_num(med_out)} {usual_currency} for {clean_product})."
            ),
            "spoken_question": _spoken_question(med_out, usual_currency, unit_price, clean_currency, lang),
        }

    same_cur_prices: List[float] = [
        float(r[0]) for r in rows if str(r[1]).upper() == clean_currency
    ]
    if not same_cur_prices:
        return {
            "status": "no_history",
            "median": None,
            "currency": clean_currency,
            "reason": None,
            "spoken_question": None,
        }

    med = round(statistics.median(same_cur_prices), 4)
    med_out = int(med) if float(med).is_integer() else med
    ratio = float(unit_price) / float(med)
    if ratio < (1.0 / 3.0) or ratio > 3.0:
        return {
            "status": "unusual",
            "median": med_out,
            "currency": clean_currency,
            "reason": (
                f"Your usual price for {clean_product} is about {_fmt_num(med_out)} {clean_currency}, "
                f"whereas this quote says {_fmt_num(unit_price)} {clean_currency}."
            ),
            "spoken_question": _spoken_question(med_out, clean_currency, unit_price, clean_currency, lang),
        }

    return {
        "status": "ok",
        "median": med_out,
        "currency": clean_currency,
        "reason": f"Matches usual range (median {_fmt_num(med_out)} {clean_currency}).",
        "spoken_question": None,
    }
