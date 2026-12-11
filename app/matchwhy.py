"""Plain-language explanations for the artisan ranking (L1): "why is this artisan first?" and, for an
artisan who does not fit, a one-line reason. Every sentence is built from numbers the matcher already
computed, in English, Hindi, Marathi, Haryanvi-flavoured Hindi and Gujarati.

NEEDS NATIVE REVIEW: the hi / mr / hr / gu sentences below are first drafts by the development team (see
CHANGES.md, "Needs native review"). Artisan names and craft names stay as they are in the sample data.
"""
from __future__ import annotations

from typing import Any, Dict, List

LANGS = ("en", "hi", "mr", "hr", "gu")

_AND = {"en": "and", "hi": "और", "mr": "आणि", "hr": "अर", "gu": "અને"}

# code -> language -> template. {tied} is the list of artisans who fit equally well.
WHY_FIRST: Dict[str, Dict[str, str]] = {
    "only_match": {
        "en": "{name} is first because it is the only sample artisan that fits this brief.",
        "hi": "{name} सबसे ऊपर हैं क्योंकि इस ब्रीफ़ पर सिर्फ़ इन्हीं का मेल बैठता है।",
        "mr": "{name} पहिले आहेत कारण या ब्रीफशी फक्त त्यांचाच मेळ बसतो.",
        "hr": "{name} सबतै ऊप्पर सै, क्यूँके इस ब्रीफ पै बस इसका ए मेल बैठै सै।",
        "gu": "{name} પહેલા છે કારણ કે આ બ્રીફ સાથે ફક્ત તેમનો જ મેળ બેસે છે.",
    },
    "score_lead": {
        "en": "{name} is first because it fits {pct}% of what you asked, ahead of {next_name} at {next_pct}%.",
        "hi": "{name} पहले नंबर पर हैं: आपकी ज़रूरत से {pct}% मेल, {next_name} के {next_pct}% से आगे।",
        "mr": "{name} पहिल्या क्रमांकावर आहेत: तुमच्या गरजेशी {pct}% जुळणी, {next_name} च्या {next_pct}% पेक्षा पुढे.",
        "hr": "{name} पहले नम्बर पै सै: थारी ज़रूरत तै {pct}% मेल, {next_name} के {next_pct}% तै आगै।",
        "gu": "{name} પહેલા નંબરે છે: તમારી જરૂરિયાત સાથે {pct}% મેળ, {next_name} ના {next_pct}% કરતાં આગળ.",
    },
    "tie_budget": {
        "en": "{name} is first: tied with {tied} at {pct}% fit, but your budget sits {margin} per piece above {name}'s usual lowest price, against {other_margin} for {next_name}.",
        "hi": "{name} पहले नंबर पर हैं: {tied} के साथ {pct}% मेल बराबर है, पर आपका बजट इनके आम सबसे कम भाव से प्रति पीस {margin} ऊपर है, जबकि {next_name} के लिए {other_margin}।",
        "mr": "{name} पहिल्या क्रमांकावर आहेत: {tied} यांच्याशी {pct}% जुळणी सारखी आहे, पण तुमचे बजेट त्यांच्या नेहमीच्या सर्वात कमी दरापेक्षा प्रति नग {margin} जास्त आहे, तर {next_name} साठी {other_margin}.",
        "hr": "{name} पहले नम्बर पै सै: {tied} कै साथ {pct}% मेल बराबर सै, पर थारा बजट इसके आम सबतै कम भाव तै प्रति पीस {margin} ऊप्पर सै, जबकि {next_name} खातर {other_margin}।",
        "gu": "{name} પહેલા નંબરે છે: {tied} સાથે {pct}% મેળ સરખો છે, પણ તમારું બજેટ તેમના સામાન્ય સૌથી ઓછા ભાવથી પ્રતિ નંગ {margin} ઉપર છે, જ્યારે {next_name} માટે {other_margin}.",
    },
    "tie_lead": {
        "en": "{name} is first: tied with {tied} at {pct}% fit, but {name} can finish {margin} days before your deadline, against {other_margin} days for {next_name}.",
        "hi": "{name} पहले नंबर पर हैं: {tied} के साथ {pct}% मेल बराबर है, पर ये आपकी आख़िरी तारीख से {margin} दिन पहले तैयार कर सकते हैं, जबकि {next_name} {other_margin} दिन पहले।",
        "mr": "{name} पहिल्या क्रमांकावर आहेत: {tied} यांच्याशी {pct}% जुळणी सारखी आहे, पण ते तुमच्या अंतिम तारखेच्या {margin} दिवस आधी तयार करू शकतात, तर {next_name} {other_margin} दिवस आधी.",
        "hr": "{name} पहले नम्बर पै सै: {tied} कै साथ {pct}% मेल बराबर सै, पर यो थारी आखिरी तारीख तै {margin} दिन पहलां तैयार कर सकै सै, जबकि {next_name} {other_margin} दिन पहलां।",
        "gu": "{name} પહેલા નંબરે છે: {tied} સાથે {pct}% મેળ સરખો છે, પણ તેઓ તમારી છેલ્લી તારીખથી {margin} દિવસ પહેલાં તૈયાર કરી શકે છે, જ્યારે {next_name} {other_margin} દિવસ પહેલાં.",
    },
    "tie_capacity": {
        "en": "{name} is first: tied with {tied} at {pct}% fit, but {name}'s monthly capacity is {margin} pieces above what you asked, against {other_margin} for {next_name}.",
        "hi": "{name} पहले नंबर पर हैं: {tied} के साथ {pct}% मेल बराबर है, पर इनकी महीने की क्षमता माँगी गई संख्या से {margin} पीस ज़्यादा है, जबकि {next_name} की {other_margin} पीस।",
        "mr": "{name} पहिल्या क्रमांकावर आहेत: {tied} यांच्याशी {pct}% जुळणी सारखी आहे, पण त्यांची महिन्याची क्षमता मागितलेल्या संख्येपेक्षा {margin} नग जास्त आहे, तर {next_name} ची {other_margin} नग.",
        "hr": "{name} पहले नम्बर पै सै: {tied} कै साथ {pct}% मेल बराबर सै, पर इसकी महीने की क्षमता माँगे होए तै {margin} पीस ज्यादा सै, जबकि {next_name} की {other_margin} पीस।",
        "gu": "{name} પહેલા નંબરે છે: {tied} સાથે {pct}% મેળ સરખો છે, પણ તેમની મહિનાની ક્ષમતા માંગેલા કરતાં {margin} નંગ વધુ છે, જ્યારે {next_name} ની {other_margin} નંગ.",
    },
    "tie_lead_days": {
        "en": "{name} is first: tied with {tied} at {pct}% fit, and {name}'s usual lead time of {lead} days is shorter than {next_name}'s {other_lead} days.",
        "hi": "{name} पहले नंबर पर हैं: {tied} के साथ {pct}% मेल बराबर है, और इनका आम तैयारी समय {lead} दिन है, जो {next_name} के {other_lead} दिन से कम है।",
        "mr": "{name} पहिल्या क्रमांकावर आहेत: {tied} यांच्याशी {pct}% जुळणी सारखी आहे, आणि त्यांचा नेहमीचा कालावधी {lead} दिवस आहे, जो {next_name} च्या {other_lead} दिवसांपेक्षा कमी आहे.",
        "hr": "{name} पहले नम्बर पै सै: {tied} कै साथ {pct}% मेल बराबर सै, अर इसका आम टेम {lead} दिन सै, जो {next_name} कै {other_lead} दिन तै कम सै।",
        "gu": "{name} પહેલા નંબરે છે: {tied} સાથે {pct}% મેળ સરખો છે, અને તેમનો સામાન્ય સમય {lead} દિવસ છે, જે {next_name} ના {other_lead} દિવસ કરતાં ઓછો છે.",
    },
    "tie_order": {
        "en": "{name} is first: tied with {tied} at {pct}% fit, and nothing in the brief separates them, so the fixed list order decides.",
        "hi": "{name} पहले नंबर पर हैं: {tied} के साथ {pct}% मेल बराबर है और ब्रीफ़ में कुछ ऐसा नहीं जो इन्हें अलग करे, इसलिए तय क्रम से यही पहले हैं।",
        "mr": "{name} पहिल्या क्रमांकावर आहेत: {tied} यांच्याशी {pct}% जुळणी सारखी आहे आणि ब्रीफमध्ये त्यांना वेगळे करणारे काही नाही, म्हणून ठरलेल्या क्रमाने तेच पहिले.",
        "hr": "{name} पहले नम्बर पै सै: {tied} कै साथ {pct}% मेल बराबर सै अर ब्रीफ मैं किमे कोनी जो इननै न्यारा करै, इस खातर तय क्रम तै यो पहले सै।",
        "gu": "{name} પહેલા નંબરે છે: {tied} સાથે {pct}% મેળ સરખો છે અને બ્રીફમાં એવું કંઈ નથી જે તેમને જુદા પાડે, તેથી નક્કી ક્રમ પ્રમાણે તેઓ પહેલા છે.",
    },
}

# One line for an artisan who does not fit: "<head> <reason>; <reason>."
EXCLUDED_HEAD: Dict[str, str] = {
    "en": "Not a fit: ", "hi": "मेल नहीं: ", "mr": "जुळत नाही: ", "hr": "मेल कोनी: ", "gu": "મેળ ખાતા નથી: ",
}
EXCLUDED_END: Dict[str, str] = {"en": ".", "hi": "।", "mr": ".", "hr": "।", "gu": "."}
EXCLUDED_PART: Dict[str, Dict[str, str]] = {
    "craft_mismatch": {
        "en": "makes {craft}, not {wanted}",
        "hi": "{craft} बनाते हैं, {wanted} नहीं",
        "mr": "{craft} बनवतात, {wanted} नाही",
        "hr": "{craft} बणावै सै, {wanted} कोनी",
        "gu": "{craft} બનાવે છે, {wanted} નહીં",
    },
    "capacity_short": {
        "en": "monthly capacity is {capacity} pieces, below the {quantity} asked",
        "hi": "महीने की क्षमता {capacity} पीस है, माँगे गए {quantity} से कम",
        "mr": "महिन्याची क्षमता {capacity} नग आहे, मागितलेल्या {quantity} पेक्षा कमी",
        "hr": "महीने की क्षमता {capacity} पीस सै, माँगे होए {quantity} तै कम",
        "gu": "મહિનાની ક્ષમતા {capacity} નંગ છે, માંગેલા {quantity} કરતાં ઓછી",
    },
    "lead_late": {
        "en": "usual lead time {lead} days is {late} days too long for your deadline",
        "hi": "आम तैयारी समय {lead} दिन है, आपकी आख़िरी तारीख से {late} दिन ज़्यादा",
        "mr": "नेहमीचा कालावधी {lead} दिवस, तुमच्या अंतिम तारखेपेक्षा {late} दिवस जास्त",
        "hr": "आम टेम {lead} दिन सै, थारी आखिरी तारीख तै {late} दिन ज्यादा",
        "gu": "સામાન્ય સમય {lead} દિવસ, તમારી છેલ્લી તારીખ કરતાં {late} દિવસ વધુ",
    },
}


def _join_names(names: List[str], lang: str) -> str:
    if len(names) <= 1:
        return names[0] if names else ""
    return f"{', '.join(names[:-1])} {_AND[lang]} {names[-1]}"


def why_first_texts(code: str, params: Dict[str, Any]) -> Dict[str, str]:
    """The one-sentence "why this artisan is first", in every language."""
    out: Dict[str, str] = {}
    for lang in LANGS:
        filled = {k: v for k, v in params.items() if k != "tied"}
        filled["tied"] = _join_names(list(params.get("tied") or []), lang)
        out[lang] = WHY_FIRST[code][lang].format(**filled)
    return out


def excluded_line_texts(blockers: List[Dict[str, Any]]) -> Dict[str, str]:
    """The one-line reason an artisan is not a fit, in every language (built from the blocking reasons)."""
    out: Dict[str, str] = {}
    for lang in LANGS:
        parts = [EXCLUDED_PART[b["code"]][lang].format(**(b.get("params") or {})) for b in blockers if b["code"] in EXCLUDED_PART]
        out[lang] = f"{EXCLUDED_HEAD[lang]}{'; '.join(parts)}{EXCLUDED_END[lang]}" if parts else ""
    return out
