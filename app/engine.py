import json
import os
import re
from typing import Any, Dict, List, Optional, Tuple
import httpx

WORD_NUMBERS = {
    "ek": "1", "one": "1",
    "do": "2", "two": "2",
    "teen": "3", "three": "3",
    "char": "4", "four": "4",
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
    "pandrah": "15", "fifteen": "15",
    "solah": "16", "sixteen": "16",
    "satrah": "17", "seventeen": "17",
    "atharah": "18", "eighteen": "18",
    "unnis": "19", "nineteen": "19",
    "bees": "20", "twenty": "20",
    "pachees": "25", "pachis": "25",
    "tees": "30", "thirty": "30",
    "chalis": "40", "forty": "40",
    "pachas": "50", "fifty": "50",
    "saath": "60", "sixty": "60",
    "sattar": "70", "seventy": "70",
    "assi": "80", "eighty": "80",
    "nabbe": "90", "ninety": "90",
}

_TENS_NUMBERS = {"20", "30", "40", "50", "60", "70", "80", "90"}
_UNIT_NUMBERS = {"1", "2", "3", "4", "5", "6", "7", "8", "9"}

DEFAULT_PRODUCT = "handcrafted order"

PRODUCT_KEYWORDS = [
    "silk weave", "banarasi silk", "banarasi saree", "silk saree",
    "handloom saree", "cotton kurta", "brass lamp", "brassware",
    "pashmina shawl", "block print fabric", "handloom fabric",
    "carpet", "rug", "dupatta", "kurta", "saree", "silk", "cotton",
    "fabric", "brass", "shawl", "scarf", "cushion cover",
    "metallic zari thread",
]

# ---------------------------------------------------------------------------
# Indian craft-trade glossary
# ---------------------------------------------------------------------------
# "multiply": "<n> <term>" becomes "<n * multiply> <replace>"   (e.g. 2 kodi -> 40 pieces)
# otherwise : the term is swapped for "replace" (or "plural" when preceded by a count > 1)
TRADE_GLOSSARY: Dict[str, Dict[str, Any]] = {
    "kodi": {"multiply": 20, "replace": "pieces"},
    "darjan": {"multiply": 12, "replace": "pieces"},
    "peti": {"replace": "export carton", "plural": "export cartons"},
    "gaj": {"replace": "yard", "plural": "yards"},
    "thaan": {"replace": "fabric bolt", "plural": "fabric bolts"},
    "zari": {"replace": "metallic zari thread"},
    "tana bana": {"replace": "warp and weft"},
}

# ---------------------------------------------------------------------------
# Native-script INPUT understanding (best effort, Zero-Key Local Engine)
# ---------------------------------------------------------------------------
# Chrome's SpeechRecognition returns Devanagari / Tamil / Gujarati script for
# hi-IN / ta-IN / gu-IN. These maps turn the common commercial words back into
# the canonical Latin tokens the parser understands. Anything outside this
# vocabulary is simply not recognised (and triggers the clarification prompt).
DEVANAGARI_TOKENS = {
    "एक": "1", "दो": "2", "बे": "2", "दू": "2", "तीन": "3", "चार": "4", "पांच": "5", "पाँच": "5",
    "छह": "6", "सात": "7", "आठ": "8", "नौ": "9", "दस": "10",
    "ग्यारह": "11", "बारह": "12", "तेरह": "13", "चौदह": "14", "पंद्रह": "15",
    "सोलह": "16", "सत्रह": "17", "अठारह": "18", "उन्नीस": "19",
    "बीस": "20", "इक्कीस": "21", "बाईस": "22", "तेईस": "23", "चौबीस": "24",
    "पच्चीस": "25", "छब्बीस": "26", "सत्ताईस": "27", "अट्ठाईस": "28", "उनतीस": "29",
    "तीस": "30", "इकतीस": "31", "बत्तीस": "32", "तैंतीस": "33", "चौंतीस": "34",
    "पैंतीस": "35", "छत्तीस": "36", "सैंतीस": "37", "अड़तीस": "38", "उनतालीस": "39",
    "चालीस": "40", "इकतालीस": "41", "बयालीस": "42", "तैंतालीस": "43", "चवालीस": "44",
    "पैंतालीस": "45", "छियालीस": "46", "सैंतालीस": "47", "अड़तालीस": "48", "उनचास": "49",
    "पचास": "50", "इक्यावन": "51", "बावन": "52", "तिरपन": "53", "चौवन": "54",
    "पचपन": "55", "छप्पन": "56", "सत्तावन": "57", "अट्ठावन": "58", "उनसठ": "59",
    "साठ": "60", "इकसठ": "61", "बासठ": "62", "तिरसठ": "63", "चौंसठ": "64",
    "पैंसठ": "65", "छियासठ": "66", "सड़सठ": "67", "अड़सठ": "68", "उनहत्तर": "69",
    "सत्तर": "70", "इकहत्तर": "71", "बहत्तर": "72", "तिहत्तर": "73", "चौहत्तर": "74",
    "पचहत्तर": "75", "छिहत्तर": "76", "सतहत्तर": "77", "अठहत्तर": "78", "उन्यासी": "79",
    "अस्सी": "80", "इक्यासी": "81", "बयासी": "82", "तिरासी": "83", "चौरासी": "84",
    "पचासी": "85", "छियासी": "86", "सत्तासी": "87", "अट्ठासी": "88", "नवासी": "89",
    "नब्बे": "90", "इक्यानवे": "91", "बानवे": "92", "तिरानवे": "93", "चौरानवे": "94",
    "पचानवे": "95", "छियानवे": "96", "सत्तानवे": "97", "अट्ठानवे": "98", "निन्यानवे": "99",
    "डेढ़": "1.5", "ढाई": "2.5",
    "पीस": "pieces", "पीसेस": "pieces", "पीसेज": "pieces", "नग": "pieces",
    "डॉलर": "dollars", "डालर": "dollars",
    "रुपये": "rupees", "रुपए": "rupees", "रुपया": "rupees", "रुपयों": "rupees",
    "रूपये": "rupees", "रूपए": "rupees", "रु": "rupees",
    "हफ्ते": "weeks", "हफ़्ते": "weeks", "हफ्ता": "weeks", "हफ़्ता": "weeks",
    "हप्तों": "weeks", "सप्ताह": "weeks", "सप्ताहों": "weeks",
    "दिन": "days", "दिनों": "days", "महीने": "months", "महीना": "months", "महीनों": "months",
    "कोड़ी": "kodi", "कोडी": "kodi", "दर्जन": "darjan", "पेटी": "peti",
    "गज": "gaj", "थान": "thaan", "ज़री": "zari", "जरी": "zari",
    "सिल्क": "silk", "रेशम": "silk", "रेशमी": "silk", "वीव": "weave",
    "साड़ी": "saree", "साड़ियाँ": "saree", "साड़ियां": "saree", "साड़ियों": "saree",
    "बनारसी": "banarasi", "कुर्ता": "kurta", "कुर्ते": "kurta",
    "दुपट्टा": "dupatta", "दुपट्टे": "dupatta",
    "शॉल": "pashmina shawl", "शॉलें": "pashmina shawl",
    "कालीन": "carpet", "कालीनें": "carpet",
    "कपड़ा": "handloom fabric", "कपड़े": "handloom fabric",
    "कॉटन": "cotton", "सूती": "cotton", "ब्रास": "brass", "पीतल": "brassware",
    "किलो": "kg", "मीटर": "meters", "सेट": "sets",
}

# Multi-word Devanagari (Hindi / Marathi / Haryanvi) product phrases replaced before token-by-token mapping
DEVANAGARI_PHRASES = [
    ("ब्लॉक प्रिंट कपड़ा", "block print fabric"),
    ("ब्लॉक प्रिंट कापड", "block print fabric"),
    ("हथकरघा कपड़ा", "handloom fabric"),
    ("हातमाग कापड", "handloom fabric"),
    ("हथकरघा साड़ी", "handloom saree"),
    ("हातमाग साडी", "handloom saree"),
    ("पश्मीना शॉल", "pashmina shawl"),
    ("बनारसी सिल्क", "banarasi silk"),
    ("बनारसी साड़ी", "banarasi saree"),
    ("बनारसी साडी", "banarasi saree"),
    ("सिल्क साड़ी", "silk saree"),
    ("सिल्क साडी", "silk saree"),
    ("रेशम साड़ी", "silk saree"),
    ("रेशीम साडी", "silk saree"),
    ("सिल्क वीव", "silk weave"),
    ("कॉटन कुर्ता", "cotton kurta"),
]

MARATHI_TOKENS = {
    "दोन": "2", "पाच": "5", "सहा": "6", "नऊ": "9", "दहा": "10",
    "अकरा": "11", "बारा": "12", "तेरा": "13", "चौदा": "14", "पंधरा": "15",
    "सोळा": "16", "सतरा": "17", "अठरा": "18", "वीस": "20", "पंचवीस": "25",
    "तीस": "30", "चाळीस": "40", "पन्नास": "50", "साठ": "60", "सत्तर": "70", "ऐंशी": "80", "नव्वद": "90",
    "दीड": "1.5", "अडीच": "2.5",
    "एकशे": "100", "दोनशे": "200", "तीनशे": "300", "चारशे": "400", "पाचशे": "500",
    "सहाशे": "600", "सातशे": "700", "आठशे": "800", "नऊशे": "900",
    "आठवडा": "weeks", "आठवडे": "weeks", "आठवड्यात": "weeks",
    "महिना": "months", "महिन्यात": "months", "महिन्यांत": "months",
    "रुपया": "rupees", "रुपयात": "rupees", "रुपयांत": "rupees", "रुपयांची": "rupees",
    "साडी": "saree", "साड्या": "saree", "कापड": "handloom fabric",
    "पितळ": "brassware", "रेशीम": "silk", "हातमाग": "handloom",
    "कोडी": "kodi", "डझन": "darjan", "पेटी": "peti", "थान": "thaan",
}

HARYANVI_TOKENS = {
    "इक": "1", "तिन": "3",
    "रुपिया": "rupees", "रुपिये": "rupees", "टका": "rupees",
    "साल": "months", "महीना": "months", "महीने": "months",
    "लुगड़ी": "saree", "लत्ता": "handloom fabric",
}

GUJARATI_TOKENS = {
    "એક": "1", "બે": "2", "ત્રણ": "3", "ચાર": "4", "પાંચ": "5", "છ": "6",
    "સાત": "7", "આઠ": "8", "નવ": "9", "દસ": "10", "અગિયાર": "11", "બાર": "12",
    "પંદર": "15", "વીસ": "20", "પચીસ": "25", "ત્રીસ": "30", "ચાલીસ": "40",
    "પચાસ": "50", "સાઠ": "60", "સિત્તેર": "70", "એંસી": "80", "નેવું": "90",
    "પીસ": "pieces", "ડૉલર": "dollars", "ડોલર": "dollars",
    "રૂપિયા": "rupees", "રૂપિયે": "rupees",
    "અઠવાડિયા": "weeks", "અઠવાડિયું": "weeks", "દિવસ": "days", "દિવસો": "days",
    "મહિના": "months", "મહિનો": "months",
    "કોડી": "kodi", "ડઝન": "darjan", "દર્જન": "darjan", "પેટી": "peti",
    "ગજ": "gaj", "થાન": "thaan", "ઝરી": "zari",
    "સાડી": "saree", "સાડીઓ": "saree", "સિલ્ક": "silk", "બનારસી": "banarasi",
    "વીવ": "weave", "કોટન": "cotton", "કાપડ": "fabric", "પિત્તળ": "brass",
    "ગાલીચો": "carpet", "કુર્તા": "kurta", "દુપટ્ટો": "dupatta", "શાલ": "shawl",
    "હાથશાળ": "handloom", "કિલો": "kg", "મીટર": "meters", "સેટ": "sets",
}

NATIVE_TOKENS = {**DEVANAGARI_TOKENS, **MARATHI_TOKENS, **HARYANVI_TOKENS, **GUJARATI_TOKENS}
_NATIVE_DIGITS = str.maketrans("०१२३४५६७८९૦૧૨૩૪૫૬૭૮૯", "0123456789" * 2)

# Explicit "I could not hear / understand this" markers from the speech layer.
_UNCLEAR_MARKER = re.compile(r"\[(?:inaudible|unclear)\]|\binaudible\b|\bunclear\b|\?{3,}", re.I)

# ---------------------------------------------------------------------------
# OUTPUT language packs: spoken read-back + clarification prompt per language.
# Everything an artisan HEARS is in their own script (no Latin words), so the
# regional neural voices can pronounce it.
# ---------------------------------------------------------------------------
SUPPORTED_LANGS = ("hi", "mr", "hr", "gu")
DEFAULT_LANG = "hi"

LANG_PACKS: Dict[str, Dict[str, Any]] = {
    "hi": {
        "name": "Hindi",
        "script": "Devanagari",
        "intro": "मैंने आपके ग्राहक के लिए यह संदेश तैयार किया है: {joined}। ",
        "sep": "। ",
        "product": "उत्पाद {} है",
        "spec": "विशेषता {} है",
        "qty": "न्यूनतम ऑर्डर {} है",
        "price": "कीमत {} प्रति पीस है",
        "time": "तैयार होने में {} लगेंगे",
        "confirm": "क्या यह बिल्कुल सही है? भेजने के लिए 'हाँ, ठीक है' बोलें, या बदलाव बताएँ।",
        "no_parts": (
            "मैंने आपका संदेश इंग्लिश में तैयार कर दिया है। "
            "कृपया सुनकर जाँच लें और सही होने पर 'हाँ, ठीक है' बोलें।"
        ),
        "clarify": (
            "मुझे आपका पूरा संदेश समझ नहीं आया। "
            "कृपया उत्पाद, मात्रा और कीमत आसान शब्दों में दोबारा बताएँ।"
        ),
        "dollars": "डॉलर",
        "rupees": "रुपये",
        "units": {
            "piece": "पीस", "unit": "यूनिट", "saree": "साड़ी", "meter": "मीटर", "set": "सेट",
            "kg": "किलो", "export carton": "एक्सपोर्ट कार्टन", "yard": "यार्ड", "fabric bolt": "कपड़े का थान",
        },
        "time_units": {  # (singular, plural)
            "week": ("हफ्ता", "हफ्ते"), "day": ("दिन", "दिन"), "month": ("महीना", "महीने"),
        },
        "products": {
            "silk weave": "सिल्क वीव", "banarasi silk": "बनारसी सिल्क", "banarasi saree": "बनारसी साड़ी",
            "silk saree": "सिल्क साड़ी", "handloom saree": "हथकरघा साड़ी", "cotton kurta": "कॉटन कुर्ता",
            "brass lamp": "पीतल का दीया", "brassware": "पीतल के बर्तन", "pashmina shawl": "पश्मीना शॉल",
            "block print fabric": "ब्लॉक प्रिंट कपड़ा", "handloom fabric": "हथकरघा कपड़ा", "carpet": "कालीन",
            "rug": "दरी", "dupatta": "दुपट्टा", "kurta": "कुर्ता", "saree": "साड़ी", "silk": "सिल्क",
            "cotton": "कॉटन", "fabric": "कपड़ा", "brass": "पीतल", "shawl": "शॉल", "scarf": "स्कार्फ़",
            "cushion cover": "कुशन कवर", "metallic zari thread": "ज़री का धागा",
        },
        "specs": {"Metallic zari thread": "ज़री का धागा", "Warp and weft construction": "ताना-बाना बुनाई"},
    },
    "mr": {
        "name": "Marathi",
        "script": "Devanagari",
        "intro": "मी तुमच्या ग्राहकासाठी हा संदेश तयार केला आहे: {joined}. ",
        "sep": ". ",
        "product": "उत्पादन {} आहे",
        "spec": "वैशिष्ट्य {} आहे",
        "qty": "किमान ऑर्डर {} आहे",
        "price": "किंमत प्रति पीस {} आहे",
        "time": "तयार होण्यासाठी {} लागतील",
        "confirm": "हे बरोबर आहे का? पाठवण्यासाठी 'हो, बरोबर आहे' बोला, किंवा बदल सांगा.",
        "no_parts": (
            "मी तुमचा संदेश इंग्रजीत तयार केला आहे. "
            "कृपया ऐकून तपासा आणि बरोबर असल्यास 'हो, बरोबर आहे' बोला."
        ),
        "clarify": (
            "मला तुमचा पूर्ण संदेश समजला नाही. "
            "कृपया उत्पादन, संख्या आणि किंमत सोप्या शब्दांत पुन्हा सांगा."
        ),
        "dollars": "डॉलर",
        "rupees": "रुपये",
        "units": {
            "piece": "पीस", "unit": "युनिट", "saree": "साडी", "meter": "मीटर", "set": "सेट",
            "kg": "किलो", "export carton": "एक्सपोर्ट कार्टन", "yard": "यार्ड", "fabric bolt": "कापडाचा तागा",
        },
        "time_units": {
            "week": ("आठवडा", "आठवडे"), "day": ("दिवस", "दिवस"), "month": ("महिना", "महिने"),
        },
        "products": {
            "silk weave": "सिल्क वीव", "banarasi silk": "बनारसी सिल्क", "banarasi saree": "बनारसी साडी",
            "silk saree": "सिल्क साडी", "handloom saree": "हातमाग साडी", "cotton kurta": "कॉटन कुर्ता",
            "brass lamp": "पितळेचा दिवा", "brassware": "पितळेची भांडी", "pashmina shawl": "पश्मीना शाल",
            "block print fabric": "ब्लॉक प्रिंट कापड", "handloom fabric": "हातमाग कापड", "carpet": "गालिचा",
            "rug": "सतरंजी", "dupatta": "दुपट्टा", "kurta": "कुर्ता", "saree": "साडी", "silk": "सिल्क",
            "cotton": "कॉटन", "fabric": "कापड", "brass": "पितळ", "shawl": "शाल", "scarf": "स्कार्फ",
            "cushion cover": "कुशन कव्हर", "metallic zari thread": "जरीचा धागा",
        },
        "specs": {"Metallic zari thread": "जरीचा धागा", "Warp and weft construction": "ताना-बाना विणकाम"},
    },
    "hr": {
        "name": "Haryanvi-aware Hindi",
        "script": "Devanagari",
        "intro": "मैंनैं थारे ग्राहक खातर यो संदेश बणाया सै: {joined}। ",
        "sep": "। ",
        "product": "सामान {} सै",
        "spec": "खासियत {} सै",
        "qty": "कम तै कम ऑर्डर {} सै",
        "price": "एक पीस का भाव {} सै",
        "time": "तैयार होण म {} लागैंगे",
        "confirm": "यो बिल्कुल ठीक सै के? भेजण खातर 'हाँ, ठीक सै' बोलो, या बदलाव बताओ।",
        "no_parts": (
            "मैंनैं थारा संदेश इंग्लिश म तैयार कर दिया सै। "
            "सुणकै देख ल्यो अर ठीक होवै तो 'हाँ, ठीक सै' बोलो।"
        ),
        "clarify": (
            "मनैं थारी पूरी बात समझ कोनी आई। "
            "कृपा करकै सामान, गिनती अर भाव सादा बातां म दोबारा बताओ।"
        ),
        "dollars": "डॉलर",
        "rupees": "रुपये",
        "units": {
            "piece": "पीस", "unit": "यूनिट", "saree": "साड़ी", "meter": "मीटर", "set": "सेट",
            "kg": "किलो", "export carton": "एक्सपोर्ट कार्टन", "yard": "गज", "fabric bolt": "कपड़े का थान",
        },
        "time_units": {
            "week": ("हफ्ता", "हफ्ते"), "day": ("दिन", "दिन"), "month": ("महीना", "महीने"),
        },
        "products": {
            "silk weave": "सिल्क वीव", "banarasi silk": "बनारसी सिल्क", "banarasi saree": "बनारसी साड़ी",
            "silk saree": "सिल्क साड़ी", "handloom saree": "हथकरघा साड़ी", "cotton kurta": "कॉटन कुर्ता",
            "brass lamp": "पीतल का दीया", "brassware": "पीतल के बर्तन", "pashmina shawl": "पश्मीना शॉल",
            "block print fabric": "ब्लॉक प्रिंट कपड़ा", "handloom fabric": "हथकरघा कपड़ा", "carpet": "कालीन",
            "rug": "दरी", "dupatta": "दुपट्टा", "kurta": "कुर्ता", "saree": "साड़ी", "silk": "सिल्क",
            "cotton": "कॉटन", "fabric": "कपड़ा", "brass": "पीतल", "shawl": "शॉल", "scarf": "स्कार्फ",
            "cushion cover": "कुशन कवर", "metallic zari thread": "जरी का धागा",
        },
        "specs": {"Metallic zari thread": "जरी का धागा", "Warp and weft construction": "ताना-बाना बुनाई"},
    },
    "gu": {
        "name": "Gujarati",
        "script": "Gujarati",
        "intro": "તમારા ગ્રાહક માટે સંદેશ તૈયાર છે: {joined}. ",
        "sep": ". ",
        "product": "ઉત્પાદન {}",
        "spec": "વિશેષતા {}",
        "qty": "ઓછામાં ઓછો ઓર્ડર {}",
        "price": "પ્રતિ પીસ કિંમત {}",
        "time": "તૈયાર થવામાં {} લાગશે",
        "confirm": "શું આ બરાબર છે? મોકલવા માટે 'હા, બરાબર છે' બોલો, અથવા ફેરફાર જણાવો.",
        "no_parts": (
            "મેં તમારો સંદેશ અંગ્રેજીમાં તૈયાર કરી દીધો છે. "
            "કૃપા કરીને સાંભળીને તપાસો અને બરાબર હોય તો 'હા, બરાબર છે' બોલો."
        ),
        "clarify": (
            "મને તમારો પૂરો સંદેશ સમજાયો નથી. "
            "કૃપા કરીને ઉત્પાદન, જથ્થો અને કિંમત સરળ શબ્દોમાં ફરીથી જણાવો."
        ),
        "dollars": "ડૉલર",
        "rupees": "રૂપિયા",
        "units": {
            "piece": "પીસ", "unit": "યુનિટ", "saree": "સાડી", "meter": "મીટર", "set": "સેટ",
            "kg": "કિલો", "export carton": "એક્સપોર્ટ કાર્ટન", "yard": "યાર્ડ", "fabric bolt": "કાપડનો તાકો",
        },
        "time_units": {
            "week": ("અઠવાડિયું", "અઠવાડિયા"), "day": ("દિવસ", "દિવસ"), "month": ("મહિનો", "મહિના"),
        },
        "products": {
            "silk weave": "સિલ્ક વીવ", "banarasi silk": "બનારસી સિલ્ક", "banarasi saree": "બનારસી સાડી",
            "silk saree": "સિલ્ક સાડી", "handloom saree": "હાથશાળ સાડી", "cotton kurta": "કોટન કુર્તા",
            "brass lamp": "પિત્તળનો દીવો", "brassware": "પિત્તળના વાસણો", "pashmina shawl": "પશ્મિના શાલ",
            "block print fabric": "બ્લોક પ્રિન્ટ કાપડ", "handloom fabric": "હાથશાળ કાપડ", "carpet": "ગાલીચો",
            "rug": "ગાલીચો", "dupatta": "દુપટ્ટો", "kurta": "કુર્તા", "saree": "સાડી", "silk": "સિલ્ક",
            "cotton": "કોટન", "fabric": "કાપડ", "brass": "પિત્તળ", "shawl": "શાલ", "scarf": "સ્કાર્ફ",
            "cushion cover": "કુશન કવર", "metallic zari thread": "ઝરીનો દોરો",
        },
        "specs": {"Metallic zari thread": "ઝરીનો દોરો", "Warp and weft construction": "તાણા-વાણા વણાટ"},
    },
}

# Back-compat names (Hindi)
CLARIFY_HINDI = LANG_PACKS["hi"]["clarify"]
CLARIFY_ENGLISH = (
    "I couldn't understand that message. Please repeat the product, "
    "quantity and price in simple words."
)


def _normalize_lang(lang: Optional[str]) -> str:
    code = (lang or "").strip().lower()
    return code if code in SUPPORTED_LANGS else DEFAULT_LANG


def _active_mode() -> str:
    return "openai_live" if os.getenv("OPENAI_API_KEY", "").strip() else "local_fallback"


# ---------------------------------------------------------------------------
# Pre-processing (runs BEFORE entity extraction)
# ---------------------------------------------------------------------------
_DO_VERB_STEMS = {
    "kar", "bol", "bhej", "de", "rakh", "likh", "bana", "karwa", "bata",
    "कर", "बोल", "भेज", "दे", "रख", "लिख", "बना", "करवा", "बता",
}


_SCALE_TIERS = [
    (
        re.compile(
            r"(\d+(?:\.\d+)?)\s*(?:सौ|शंभर|સો|sau|hundreds?|hundred)"
            r"(च्या|ची|चे|चा|त|मध्ये|ના|ની|નું|માં)?(?![A-Za-z\u0900-\u097F\u0A80-\u0AFF])",
            re.I,
        ),
        {"sau", "hundred", "सौ", "शंभर", "સો"},
        100,
    ),
    (
        re.compile(
            r"(\d+(?:\.\d+)?)\s*(?:हजारां|हजारा|हजार|हज़ार|હજાર|hajar|hazar|thousands?|thousand)"
            r"(च्या|ची|चे|चा|ला|त|मध्ये|ों|ो|ના|ની|નું|માં)?(?![A-Za-z\u0900-\u097F\u0A80-\u0AFF])",
            re.I,
        ),
        {"hajar", "hazar", "thousand", "हजार", "हज़ार", "હજાર"},
        1_000,
    ),
    (
        re.compile(
            r"(\d+(?:\.\d+)?)\s*(?:लाखां|लाखा|लाख|લાખ|lakhs?|lakh)"
            r"(च्या|ची|चे|चा|ला|त|मध्ये|ों|ो|ના|ની|નું|માં)?(?![A-Za-z\u0900-\u097F\u0A80-\u0AFF])",
            re.I,
        ),
        {"lakh", "lakhs", "लाख", "લાખ"},
        100_000,
    ),
    (
        re.compile(
            r"(\d+(?:\.\d+)?)\s*(?:millions?|million)"
            r"(?![A-Za-z\u0900-\u097F\u0A80-\u0AFF])",
            re.I,
        ),
        {"million", "millions"},
        1_000_000,
    ),
    (
        re.compile(
            r"(\d+(?:\.\d+)?)\s*(?:करोड़ों|करोड़|करोड़|करोड|करोडा|કરોડ|crores?|crore|karod)"
            r"(च्या|ची|चे|चा|ला|त|मध्ये|ों|ो|ના|ની|નું|માં)?(?![A-Za-z\u0900-\u097F\u0A80-\u0AFF])",
            re.I,
        ),
        {"crore", "crores", "karod", "करोड़", "करोड़", "करोड", "કરોડ"},
        10_000_000,
    ),
    (
        re.compile(
            r"(\d+(?:\.\d+)?)\s*(?:अरबों|अरब|અરબ|arabs?|arab|billions?|billion)"
            r"(च्या|ची|चे|चा|ला|त|मध्ये|ों|ो|ના|ની|નું|માં)?(?![A-Za-z\u0900-\u097F\u0A80-\u0AFF])",
            re.I,
        ),
        {"arab", "billion", "billions", "अरब", "અરબ"},
        1_000_000_000,
    ),
]

_DESC_SCALE_QTY_GUARD = (
    r"(?!\s*(?:pieces?|pcs?|units?|sarees?|meters?|metres?|sets?|kg|yards?|export|fabric|"
    r"weeks?|wks?|days?|months?|hafte|hafta|hafton|din|dinon|mahine|mahinon|"
    r"पीस|नग|साड़|साड|मीटर|सेट|हफ्ते|हफ़्ते|हफ्ता|हप्ते|आठवड|दिन|दिवस|महीने|महीना|"
    r"પીસ|નંગ|સાડી|મીટર|સેટ|અઠવાડિયા|દિવસ|મહિના))"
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


def _apply_scale_words(text: str, *, expand_standalone: bool = False) -> str:
    """Turn '25 हजार' / '10 करोड़' / '5 hundred' into expanded digits across Indian & Western scales."""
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


def _normalize_spoken_numbers(text: str) -> str:
    text = text.translate(_NATIVE_DIGITS)
    # Strip Indian / standard numeric commas (e.g. 25,000 or 10,00,00,000 -> 25000 / 100000000)
    text = re.sub(r"(?<=\d),(?=\d)", "", text)
    text = re.sub(r"ताना[\s\-]*बाना", "tana bana", text)
    # Regional Hindi/Gujarati-accented "be" (= 2) when used directly before an Indian scale/unit.
    text = re.sub(
        r"\bbe(?=\s+(?:sau|hajar|hazar|lakh|crore|karod|arab|million|billion|hafte|hafta|din|mahine|mahina|"
        r"pieces?|pcs?|sarees?|rupees?|rupaye|सौ|हजार|हज़ार|लाख|करोड़|पीस|हफ्ते|दिन|रुपये|रुपए|रूपये|रूपए)\b)",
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
    for tok in tokens:
        bare = re.sub(r"[^\w]", "", tok.lower())
        stripped = tok.strip(".,!?;:।\"'()[]")
        is_verb_do = (stripped == "दो" or bare == "do") and prev_stripped in _DO_VERB_STEMS
        mapped_val = None
        is_tens = False
        is_unit = False
        if not is_verb_do:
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
        else:
            converted.append(mapped_val if mapped_val is not None else tok)
            prev_from_tens = is_tens
        prev_stripped = stripped.lower()

    joined = " ".join(converted)
    # Handle "साढ़े 3 हजार" -> "3.5 हजार" / "साढ़े 3 हफ्ते" -> "3.5 हफ्ते" before scaling.
    joined = re.sub(
        r"साढ़े\s+(\d+(?:\.\d+)?)\b",
        lambda m: f"{float(m.group(1)) + 0.5:g}",
        joined,
    )
    return _apply_scale_words(joined, expand_standalone=True)


def _apply_trade_glossary(text: str) -> Tuple[str, List[str]]:
    applied: List[str] = []

    for term, rule in TRADE_GLOSSARY.items():
        # "tana bana", "tana-bana" and "tana  bana" are all the same term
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

    unique = list(dict.fromkeys(applied))  # de-duplicate, keep order
    return text, unique


def _preprocess_transcript(transcript: str) -> Tuple[str, List[str]]:
    """Spoken numbers / native script -> canonical text, then Indian trade glossary."""
    return _apply_trade_glossary(_normalize_spoken_numbers(transcript))


# ---------------------------------------------------------------------------
# Entity extraction (expects pre-processed text)
# ---------------------------------------------------------------------------
_LETTER_BEFORE = r"(?<![A-Za-z\u0900-\u097F\u0B80-\u0BFF\u0A80-\u0AFF\d])"
_LETTER_AFTER = r"(?![A-Za-z\u0900-\u097F\u0B80-\u0BFF\u0A80-\u0AFF])"

_CANONICAL_QTY_UNITS = {
    "पीस": ("piece", "pieces"),
    "पीसेस": ("piece", "pieces"),
    "नग": ("piece", "pieces"),
    "પીસ": ("piece", "pieces"),
    "સાડી": ("saree", "sarees"),
    "સાડીઓ": ("saree", "sarees"),
    "साड़ी": ("saree", "sarees"),
    "साड़ियाँ": ("saree", "sarees"),
    "साड़ियां": ("saree", "sarees"),
    "साडी": ("saree", "sarees"),
    "साड्या": ("saree", "sarees"),
    "मीटर": ("meter", "meters"),
    "મીટર": ("meter", "meters"),
    "सेट": ("set", "sets"),
    "સેટ": ("set", "sets"),
}


def _overlaps(span: Tuple[int, int], spans: List[Tuple[int, int]]) -> bool:
    return any(not (span[1] <= s or span[0] >= e) for s, e in spans)


_PRODUCT_STEMS: List[Tuple[str, str]] = [
    ("बनारसी", "banarasi saree"),
    ("सिल्क", "silk"),
    ("रेशम", "silk"),
    ("रेशीम", "silk"),
    ("साड्या", "saree"),
    ("साड़ि", "saree"),
    ("साड़ी", "saree"),
    ("साडी", "saree"),
    ("लुगड़ी", "saree"),
    ("कुर्त", "kurta"),
    ("दुपट्ट", "dupatta"),
    ("शॉल", "pashmina shawl"),
    ("शाल", "pashmina shawl"),
    ("कापड", "handloom fabric"),
    ("कपड़", "handloom fabric"),
    ("पितळ", "brassware"),
    ("पीतल", "brassware"),
    ("गालिच", "carpet"),
    ("कालीन", "carpet"),
]


def _extract_entities(processed_text: str) -> Dict[str, Any]:
    lower = processed_text.lower()
    # Normalize Indian/standard numeric commas & scale words even if _extract_entities is called directly.
    lower = _apply_scale_words(re.sub(r"(?<=\d),(?=\d)", "", lower.translate(_NATIVE_DIGITS)))

    # Product detection (English keywords first, then Devanagari phrase/word/stem fallback)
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
        for tok, mapped in DEVANAGARI_TOKENS.items():
            if mapped in PRODUCT_KEYWORDS and tok in lower:
                product = mapped
                break
    if product == DEFAULT_PRODUCT:
        for stem, mapped in _PRODUCT_STEMS:
            if stem in lower:
                product = mapped
                break

    excluded_spans: List[Tuple[int, int]] = []

    # Lead time / delivery timeline detection (English, Hinglish, Devanagari/Marathi/Haryanvi, Gujarati)
    time_match = re.search(
        rf"(\d+(?:\.\d+)?)\s*(weeks?|wks?|days?|months?|hafte|hafta|hafton|din|dinon|mahine|mahinon|"
        rf"हफ्ते|हफ़्ते|हफ्ता|हफ़्ता|हफ्तों|हफ़्तों|हप्ते|हप्ता|हप्त्यांत|हप्त्यात|हप्त्यामध्ये|हप्त्यांमधे|सप्ताह|"
        rf"दिन|दिनों|दिनां|महीने|महीना|महीनों|"
        rf"आठवडा|आठवडे|आठवड्यात|आठवड्यांत|आठवड्यामध्ये|आठवड्यांमधे|दिवस|दिवसांत|दिवसात|दिवसांमध्ये|दिवसांमधे|"
        rf"महिना|महिने|महिन्यात|महिन्यांत|महिन्यामध्ये|महिन्यांमधे|"
        rf"અઠવાડિયા|અઠવાડિયું|અઠવાડિયામાં|દિવસ|દિવસો|દિવસમાં|મહિના|મહિનો|મહિનામાં){_LETTER_AFTER}",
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
            "हफ्ते", "हफ़्ते", "हफ्ता", "हफ़्ता", "हफ्तों", "हफ़्तों", "सप्ताह",
            "हप्ते", "हप्ता", "हप्त्यांत", "हप्त्यात", "हप्त्यामध्ये", "हप्त्यांमधे",
            "आठवडा", "आठवडे", "आठवड्यात", "आठवड्यांत", "आठवड्यामध्ये", "आठवड्यांमधे",
            "અઠવાડિયા", "અઠવાડિયું", "અઠવાડિયામાં",
        ):
            timeline = f"{num} {'week' if num == '1' else 'weeks'}"
            timeline_hindi = f"{num} hafte"
        elif unit in (
            "din", "dinon", "day", "days", "दिन", "दिनों", "दिनां",
            "दिवस", "दिवसांत", "दिवसात", "दिवसांमध्ये", "दिवसांमधे",
            "દિવસ", "દિવસો", "દિવસમાં",
        ):
            timeline = f"{num} {'day' if num == '1' else 'days'}"
            timeline_hindi = f"{num} din"
        else:
            timeline = f"{num} {'month' if num == '1' else 'months'}"
            timeline_hindi = f"{num} mahine"

    # Price & currency detection (explicit ₹ / rupees / $ / dollars, defaulting to India-first INR)
    price = None
    currency_symbol = "₹"
    currency_spoken = "rupaye"

    dollar_match = re.search(
        rf"(?:\$\s*(\d+(?:\.\d+)?)|(\d+(?:\.\d+)?)\s*(?:डॉलर[्सलामध्येचाचीचे]*|डालर[ला]*|ડૉલર|ડોલર|dollars?|usd){_LETTER_AFTER})",
        lower,
    )
    rupee_match = re.search(
        rf"(?:₹\s*(\d+(?:\.\d+)?)|{_LETTER_BEFORE}rs\.?\s*(\d+(?:\.\d+)?)|"
        rf"(\d+(?:\.\d+)?)\s*(?:रुपय[ेएािों]*|रूपय[ेएािों]*|रुपया[ंच्तलमां]*|रुपि[याये]*|रु\.?|રૂપિ[યાયેનાનીનુંમાં]*|rupees?|rupaye|rs\.?|inr){_LETTER_AFTER})",
        lower,
    )
    price_kw_before = re.search(
        rf"{_LETTER_BEFORE}(?:रेट|rate|कीमत|किमत|किंमत|दाम|दर|price|cost|भाव|प्राइस|કિંમત|રેટ)"
        rf"\s*(?:है|सै|आहे|is|of|:|₹|rs\.?)?\s*(\d+(?:\.\d+)?)"
        rf"(?!\.\d|\s*(?:पीस|पीसेस|नग|साड़ी|साड़ियाँ|साड़ियां|साडी|साड्या|मीटर|सेट|हफ्ते|हफ़्ते|हफ्ता|हप्ते|आठवडा|आठवडे|दिन|दिवस|महीने|महीना|"
        rf"pieces?|pcs?|units?|sarees?|meters?|metres?|sets?|kg|weeks?|days?|months?){_LETTER_AFTER})",
        lower,
    )
    price_kw_after = re.search(
        rf"(\d+(?:\.\d+)?)\s*(?:रेट|rate|कीमत|किमत|किंमत|दाम|दर|price|cost|भाव|प्राइस|કિંમત|રેટ){_LETTER_AFTER}",
        lower,
    )

    if dollar_match:
        val = dollar_match.group(1) or dollar_match.group(2)
        price = f"${val}"
        currency_symbol = "$"
        currency_spoken = "dollars"
        excluded_spans.append(dollar_match.span())
    elif rupee_match:
        val = rupee_match.group(1) or rupee_match.group(2) or rupee_match.group(3)
        price = f"₹{val}"
        currency_symbol = "₹"
        currency_spoken = "rupaye"
        excluded_spans.append(rupee_match.span())
    elif price_kw_before and not _overlaps(price_kw_before.span(1), excluded_spans):
        val = price_kw_before.group(1)
        price = f"₹{val}"
        currency_symbol = "₹"
        currency_spoken = "rupaye"
        excluded_spans.append(price_kw_before.span())
    elif price_kw_after and not _overlaps(price_kw_after.span(1), excluded_spans):
        val = price_kw_after.group(1)
        price = f"₹{val}"
        currency_symbol = "₹"
        currency_spoken = "rupaye"
        excluded_spans.append(price_kw_after.span())

    # Quantity / MOQ detection (explicit units first, including Marathi/Hindi/Gujarati inflections)
    qty_match = re.search(
        rf"(?:minimum\s+order|moq|min\s+order|quantity|order)?\s*(\d+)\s*"
        rf"(?:(?:banarasi|silk|handloom)\s+)?"
        rf"(पीस(?:ेस|ेज|ांच[ाीे]?)?|नग|साड(?:ी|्या|्यांच[ाीे]|्यांना|ियां|ियाँ|ियों)|मीटर|सेट|"
        rf"પીસ|નંગ|સાડીઓ?|મીટર|સેટ|"
        rf"pieces?|pcs?|units?|sarees?|meters?|metres?|sets?|kg|export\s+cartons?|yards?|fabric\s+bolts?)"
        rf"{_LETTER_AFTER}",
        lower,
    )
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
        elif q_num != "1" and q_unit in ("piece", "unit", "saree", "meter", "metre", "set", "yard"):
            q_unit = f"{q_unit}s"
        quantity = f"{q_num} {q_unit}"
        excluded_spans.append(qty_match.span())

    # Implicit connector-based INR price (e.g. "10000 की पांच साड़ियां है", "25000 च्या", "50000 मध्ये")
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

    # Implicit Quantity fallback: standalone integer not part of timeline, price, or explicit unit
    if quantity is None:
        for num_match in re.finditer(r"(?<!\d\.)\b\d+\b(?!\.\d)", lower):
            if not _overlaps(num_match.span(), excluded_spans):
                q_num = num_match.group(0)
                quantity = f"{q_num} {'piece' if q_num == '1' else 'pieces'}"
                break

    # Specifications that came from the trade glossary
    specs: List[str] = []
    if "metallic zari thread" in lower and product != "metallic zari thread":
        specs.append("Metallic zari thread")
    if "warp and weft" in lower:
        specs.append("Warp and weft construction")

    # Tone & negotiation stance detection (Hindi / Hinglish / Marathi / Haryanvi)
    polite = any(w in lower for w in ["polite", "formal", "respect", "warm", "namaste", "please"])
    stance: Optional[str] = None
    if any(k in lower for k in ("bank", "बैंक", "upi", "यूपीआई", "account", "खाता", "gpay", "phonepe", "payment details")):
        stance = "payment_details"
    elif any(k in lower for k in ("kam se kam", "कम से कम", "कम तै कम", "कमीत कमी", "is se kam", "इससे कम", "से कम नहीं", "से कम नही", "कम नहीं होगा", "कम नही होगा", "या तै कम", "यापेक्षा कमी", "final price", "फाइनल", "last price", "discount", "डिस्काउंट", "nahi hoga", "नहीं होगा", "नही होगा", "nahi chalega", "नहीं चलेगा", "नही चलेगा", "कोनी होवै", "नाही जमणार", "best price")):
        stance = "counter"
    elif any(k in lower for k in ("manzoor", "मंजूर", "मंज़ूर", "मंजूर आहे", "मंज़ूर सै", "ok deal", "order confirm", "ऑर्डर पक्का", "हम तैयार हैं", "तैयार हैं", "तयार आहे", "तैयार सूं", "पक्का है", "सही है", "बरोबर आहे", "ठीक सै", "deal ok", "accept")):
        stance = "accept"

    return {
        "product": product,
        "quantity": quantity,
        "price": price,
        "currency_symbol": currency_symbol,
        "currency_spoken": currency_spoken,
        "timeline": timeline,
        "timeline_hindi": timeline_hindi,
        "specs": specs,
        "polite": polite,
        "stance": stance,
    }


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
    }
    base.update({k: v for k, v in (entities or {}).items() if k in base})
    if not isinstance(base["specs"], list):
        base["specs"] = []
    return base


def _merge_entities(previous: Dict[str, Any], new: Dict[str, Any]) -> Dict[str, Any]:
    merged = _with_defaults(previous)
    if new["product"] != DEFAULT_PRODUCT:
        merged["product"] = new["product"]
    if new["quantity"]:
        merged["quantity"] = new["quantity"]
    if new["price"]:
        merged["price"] = new["price"]
        merged["currency_symbol"] = new["currency_symbol"]
        merged["currency_spoken"] = new["currency_spoken"]
    if new["timeline"]:
        merged["timeline"] = new["timeline"]
        merged["timeline_hindi"] = new["timeline_hindi"]
    merged["specs"] = list(dict.fromkeys(merged["specs"] + new["specs"]))
    if new["polite"]:
        merged["polite"] = True
    if new.get("stance"):
        merged["stance"] = new["stance"]
    return merged


# ---------------------------------------------------------------------------
# Unknown-slang / unclear-input gate
# ---------------------------------------------------------------------------
def _has_commercial_entities(entities: Dict[str, Any]) -> bool:
    return bool(
        entities["product"] != DEFAULT_PRODUCT
        or entities["quantity"]
        or entities["price"]
        or entities["timeline"]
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
        or (is_edit and entities["polite"])
        or (has_ctx and bool(entities.get("stance")))
    )
    if not recognized:
        return True
    # An explicit "unclear" flag with nothing solid (no quantity, no price) to hold on to.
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
    word = pack["units"].get(_unit_key(m.group(2)))
    return f"{m.group(1)} {word}" if word else quantity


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


def _build_readback(entities: Dict[str, Any], lang: str) -> str:
    """Spoken verification read-back in the artisan's native script."""
    pack = LANG_PACKS[_normalize_lang(lang)]
    e = _with_defaults(entities)
    parts: List[str] = []

    if e["product"] != DEFAULT_PRODUCT:
        parts.append(pack["product"].format(pack["products"].get(e["product"], e["product"])))
    if e["specs"]:
        parts.append(pack["spec"].format(", ".join(pack["specs"].get(s, s) for s in e["specs"])))
    if e["quantity"]:
        parts.append(pack["qty"].format(_localize_quantity(e["quantity"], pack)))
    if e["price"]:
        parts.append(pack["price"].format(_localize_price(e["price"], pack)))
    if e["timeline"]:
        parts.append(pack["time"].format(_localize_timeline(e["timeline"], pack)))

    if not parts:
        return pack["no_parts"]
    return pack["intro"].format(joined=pack["sep"].join(parts)) + pack["confirm"]


def render_readback(entities: Dict[str, Any], lang: str = DEFAULT_LANG) -> str:
    """Public helper: re-render the read-back for existing entities in another language."""
    return _build_readback(entities, lang)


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
) -> Dict[str, Any]:
    return {
        "english_draft": english_draft,
        "local_readback": readback,
        "hindi_readback": readback,  # alias kept so existing clients keep working
        "highlights": highlights,
        "entities": entities,
        "confidence_warning": confidence_warning,
        "mode": mode,
        "glossary_applied": glossary_applied,
        "needs_clarification": needs_clarification,
        "lang": lang,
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
) -> Dict[str, Any]:
    lang = _normalize_lang(lang)
    entities = _with_defaults(entities)
    product = entities["product"]
    quantity = entities["quantity"]
    price = entities["price"]
    timeline = entities["timeline"]
    specs = entities["specs"]
    polite = entities["polite"]
    stance = entities.get("stance")

    if stance == "accept":
        greeting = "Hello,\n\nThank you for confirming. We are pleased to accept these terms and proceed with your order."
    elif stance == "counter":
        greeting = "Hello,\n\nThank you for your offer. Considering the handcrafted work involved, here is the best quote we can offer:"
    elif stance == "payment_details":
        greeting = "Hello,\n\nThank you for confirming the order and sharing your address. Please find our order summary below — we are ready to share our bank/UPI payment details:"
    elif polite:
        greeting = "Dear Sir/Madam,\n\nThank you very much for reaching out and showing interest in our craft."
    else:
        greeting = "Hello,\n\nThank you for your inquiry regarding our work."

    lines = [greeting]
    details = []
    highlights: List[str] = []

    if product != DEFAULT_PRODUCT:
        details.append(f"Product: {product.title()}")

    if specs:
        details.append(f"Specification: {', '.join(specs)}")

    if quantity:
        details.append(f"Minimum Order Quantity (MOQ): {quantity}")
        highlights.append(quantity)

    if price:
        details.append(f"Unit Price: {price} per piece")
        highlights.append(price)

    if timeline:
        details.append(f"Estimated Production Time: {timeline}")
        highlights.append(timeline)

    if details:
        lines.append("\nHere are the order details:")
        lines.extend([f"• {d}" for d in details])
    else:
        lines.append(f"\nRegarding your message: {raw_transcript.strip()}")

    if stance == "accept":
        closing = "\nPlease share your shipping details if not already sent so we can start production right away.\n\nWarm regards"
    elif stance == "counter":
        closing = "\nPlease let us know if these revised terms work for you so we can begin right away.\n\nBest regards"
    elif stance == "payment_details":
        closing = "\nKindly confirm once you receive our payment details so we can begin processing your order.\n\nWarm regards"
    elif polite:
        closing = "\nWe would be honoured to work with you. Please let us know if you would like to confirm the order or request samples.\n\nWarm regards"
    else:
        closing = "\nPlease let us know how you would like to proceed or if you need any further details.\n\nBest regards"
    lines.append(closing)

    english_draft = "\n".join(lines)

    missing = []
    if not quantity:
        missing.append("quantity")
    if not price:
        missing.append("price")
    if not timeline:
        missing.append("lead time")

    confidence_warning = None
    if missing:
        joined = (
            missing[0]
            if len(missing) == 1
            else f"{', '.join(missing[:-1])} and {missing[-1]}"
        )
        confidence_warning = (
            f"Double-check needed: {joined} not clearly detected. "
            "You can add it using 'Edit by Voice'."
        )

    return _build_result(
        english_draft=english_draft,
        readback=_build_readback(entities, lang),
        highlights=highlights,
        entities=entities,
        confidence_warning=confidence_warning,
        mode=mode,
        glossary_applied=glossary_applied or [],
        needs_clarification=False,
        lang=lang,
    )


# ---------------------------------------------------------------------------
# OpenAI Live Mode (optional)
# ---------------------------------------------------------------------------
def _system_prompt(lang: str) -> str:
    pack = LANG_PACKS[lang]
    return (
        "You are Vyapar-Voice, an AI assistant for Indian artisans negotiating with global B2B buyers. "
        "Convert spoken Hindi/Marathi/Haryanvi/Gujarati/Hinglish/regional English into a polished, concise B2B English reply. "
        "The input has already been normalised with an Indian craft-trade glossary "
        "(kodi = 20 pieces, darjan = 12 pieces, peti = export carton, gaj = yard, thaan = fabric bolt, "
        "zari = metallic zari thread, tana bana = warp and weft); keep those converted terms as given. "
        "Never invent a product, quantity, price or lead time that was not said. "
        "If the input contains no identifiable product, quantity, price or timeline, or you cannot "
        "understand it, set 'needs_clarification' to true and 'english_draft' to an empty string. "
        "Return ONLY valid JSON with keys: "
        "'english_draft' (string, always English), "
        f"'local_readback' (string in natural {pack['script']}-script {pack['name']}, never romanized and with no "
        "Latin letters, that explicitly reads back the product, the minimum order quantity (MOQ), "
        f"the price with its currency spoken as {pack['rupees']} or {pack['dollars']} (number first, "
        f"e.g. '1500 {pack['rupees']}'), and the delivery timeline, "
        f"ending with a confirmation prompt such as \"{pack['confirm']}\"), "
        "'highlights' (array of exact number/price/timeline strings from english_draft that the user must verify), "
        "'confidence_warning' (string or null), "
        "'needs_clarification' (boolean)."
    )


async def _call_openai_llm(
    processed_text: str,
    glossary_applied: List[str],
    lang: str = DEFAULT_LANG,
    previous_draft: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Returns the model's parsed JSON object, or None on any failure / no key."""
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        return None

    glossary_note = (
        f"\nTrade terms already converted: {'; '.join(glossary_applied)}" if glossary_applied else ""
    )
    user_content = (
        f"Previous English draft:\n{previous_draft}\n\nUser voice edit instruction: {processed_text}{glossary_note}"
        if previous_draft
        else f"Artisan spoken input: {processed_text}{glossary_note}"
    )

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": "gpt-4o-mini",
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
) -> Dict[str, Any]:
    """Coerce whatever the model returned into the exact same schema as the local engine."""
    if data.get("needs_clarification") is True:
        return _clarification_result(entities, glossary_applied, "openai_live", lang)

    # Start from the deterministic local result, then overlay only well-typed model fields.
    result = _compose_from_entities(entities, processed_text, glossary_applied, mode="openai_live", lang=lang)

    english = data.get("english_draft")
    if isinstance(english, str) and english.strip():
        result["english_draft"] = english.strip()

    readback = data.get("local_readback")
    if not (isinstance(readback, str) and readback.strip()):
        readback = data.get("hindi_readback")  # older prompt / model habit
    if isinstance(readback, str) and readback.strip():
        result["local_readback"] = result["hindi_readback"] = readback.strip()

    highlights = data.get("highlights")
    if isinstance(highlights, list):
        result["highlights"] = [str(h) for h in highlights if isinstance(h, (str, int, float)) and str(h).strip()]

    if "confidence_warning" in data and (data["confidence_warning"] is None or isinstance(data["confidence_warning"], str)):
        result["confidence_warning"] = data["confidence_warning"] or None

    return result


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
def _apply_buyer_context(entities: Dict[str, Any], buyer_context: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Inherit product/quantity (and agreed terms on acceptance) from the active buyer inquiry."""
    if not buyer_context:
        return entities
    ctx = _with_defaults(buyer_context)
    merged = dict(entities)
    if merged["product"] == DEFAULT_PRODUCT and ctx["product"] != DEFAULT_PRODUCT:
        merged["product"] = ctx["product"]
    if not merged["specs"] and ctx["specs"]:
        merged["specs"] = list(ctx["specs"])
    if not merged["quantity"] and ctx["quantity"]:
        merged["quantity"] = ctx["quantity"]
    if merged.get("stance") == "accept":
        if not merged["price"] and ctx["price"]:
            merged["price"] = ctx["price"]
            merged["currency_symbol"] = ctx["currency_symbol"]
            merged["currency_spoken"] = ctx["currency_spoken"]
        if not merged["timeline"] and ctx["timeline"]:
            merged["timeline"] = ctx["timeline"]
            merged["timeline_hindi"] = ctx["timeline_hindi"]
    return merged


async def generate_b2b_draft(
    transcript: str,
    lang: str = DEFAULT_LANG,
    buyer_context: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    lang = _normalize_lang(lang)
    processed, applied = _preprocess_transcript(transcript)
    entities = _extract_entities(processed)

    # Gate first: never spend an LLM call (or risk a hallucinated quote) on unclear input.
    if _needs_clarification(entities, processed, buyer_context=buyer_context):
        return _clarification_result(entities, applied, _active_mode(), lang)

    entities = _apply_buyer_context(entities, buyer_context)

    llm_data = await _call_openai_llm(processed, applied, lang)
    if llm_data is not None:
        return _finalize_llm_result(llm_data, entities, processed, applied, lang)

    return _compose_from_entities(entities, processed, applied, lang=lang)


async def apply_voice_edit(
    edit_instruction: str,
    previous_entities: Dict[str, Any],
    previous_draft: str,
    lang: str = DEFAULT_LANG,
) -> Dict[str, Any]:
    lang = _normalize_lang(lang)
    processed, applied = _preprocess_transcript(edit_instruction)
    new_entities = _extract_entities(processed)

    if _needs_clarification(new_entities, processed, is_edit=True):
        # Leave the existing draft's facts untouched; just ask again.
        return _clarification_result(_with_defaults(previous_entities), applied, _active_mode(), lang)

    merged = _merge_entities(previous_entities, new_entities)

    llm_data = await _call_openai_llm(processed, applied, lang, previous_draft=previous_draft)
    if llm_data is not None:
        return _finalize_llm_result(llm_data, merged, processed, applied, lang)

    return _compose_from_entities(merged, processed, applied, lang=lang)


# ---------------------------------------------------------------------------
# Incoming Buyer Message reader (English Buyer -> Local Audio)
# ---------------------------------------------------------------------------
_BUYER_PACKS: Dict[str, Dict[str, Any]] = {
    "hi": {
        "prefix": "ग्राहक ने इंग्लिश में पूछा है: ",
        "prefix_agreed": "ग्राहक ऑर्डर के लिए तैयार हैं: ",
        "prefix_counter": "ग्राहक मोलभाव कर रहे हैं: ",
        "agreed_only": "उन्होंने ऑर्डर पक्का कर दिया है",
        "price_too_high": "उन्हें कीमत ज़्यादा लग रही है",
        "propose_price": "वे {amount} का प्रस्ताव रख रहे हैं",
        "faster_delivery": "वे जल्दी डिलीवरी चाहते हैं",
        "pt_counter": "स्थिति: ग्राहक मोलभाव / नया प्रस्ताव दे रहे हैं",
        "pay_total": "वे सभी पीस के लिए कुल {amount} देने को तैयार हैं",
        "pay_order": "वे {amount} का भुगतान करने को तैयार हैं",
        "at_price_agreed": "वे {amount} की कीमत पर खरीदने को तैयार हैं",
        "at_price_quoted": "उन्होंने कीमत {amount} बताई है",
        "address_shared": "उन्होंने अपना पता भेजा है",
        "product": "उन्हें {product} चाहिए",
        "qty": "मात्रा {qty} है",
        "sample_qty": "वे {n} सैंपल मँगवाना चाहते हैं",
        "sample": "वे सैंपल मँगवाना चाहते हैं",
        "timeline": "डिलीवरी समय {timeline} बताया है",
        "urgent": "उन्हें अर्जेंट डिलीवरी चाहिए",
        "discount": "वे कम कीमत या डिस्काउंट चाहते हैं",
        "asks_prefix": "वे ",
        "asks_suffix": " जानना चाहते हैं",
        "ask_moq": "न्यूनतम ऑर्डर",
        "ask_price_usd": "डॉलर में कीमत",
        "ask_price": "कीमत",
        "ask_delivery": "डिलीवरी टाइम",
        "ask_details": "आपकी पेमेंट व संपर्क जानकारी",
        "and_word": " और ",
        "fallback_body": "ग्राहक ने आपके उत्पाद के बारे में पूछताछ की है",
        "reply_cta": "। जवाब देने के लिए नीचे माइक दबाएँ।",
        "sep": ", ",
        "pt_agreed": "स्थिति: ग्राहक ऑर्डर के लिए तैयार हैं",
        "pt_pay_total": "भुगतान: सभी पीस के लिए {amount} देने को तैयार",
        "pt_pay_order": "भुगतान: {amount} देने को तैयार",
        "pt_price": "कीमत: {amount}",
        "pt_address": "पता: ग्राहक ने डिलीवरी का पता भेजा है",
        "pt_product": "उत्पाद: {product}",
        "pt_qty": "मात्रा: {qty}",
        "pt_timeline": "समय: {timeline}",
        "pt_sample": "अनुरोध: सैंपल चाहिए",
        "pt_discount": "अनुरोध: डिस्काउंट / बेहतर कीमत",
        "pt_urgent": "प्राथमिकता: अर्जेंट डिलीवरी",
        "pt_asks": "जानना चाहते हैं: {asks}",
    },
    "mr": {
        "prefix": "ग्राहकाने इंग्रजीत विचारले आहे: ",
        "prefix_agreed": "ग्राहक ऑर्डरसाठी तयार आहे: ",
        "prefix_counter": "ग्राहक भाव कमी करण्याची चर्चा करत आहे: ",
        "agreed_only": "त्यांनी ऑर्डर निश्चित केली आहे",
        "price_too_high": "त्यांना किंमत जास्त वाटत आहे",
        "propose_price": "ते {amount} चा प्रस्ताव देत आहेत",
        "faster_delivery": "त्यांना लवकर डिलिव्हरी हवी आहे",
        "pt_counter": "स्थिती: ग्राहक दराबाबत चर्चा करत आहे",
        "pay_total": "ते सर्व पीससाठी एकूण {amount} द्यायला तयार आहेत",
        "pay_order": "ते {amount} द्यायला तयार आहेत",
        "at_price_agreed": "ते {amount} किमतीत खरेदी करायला तयार आहेत",
        "at_price_quoted": "त्यांनी किंमत {amount} सांगितली आहे",
        "address_shared": "त्यांनी त्यांचा पत्ता पाठवला आहे",
        "product": "त्यांना {product} हवे आहे",
        "qty": "संख्या {qty} आहे",
        "sample_qty": "त्यांना {n} सॅम्पल हवे आहेत",
        "sample": "त्यांना सॅम्पल हवे आहेत",
        "timeline": "डिलिव्हरी वेळ {timeline} सांगितली आहे",
        "urgent": "त्यांना तातडीने डिलिव्हरी हवी आहे",
        "discount": "त्यांना कमी किंमत किंवा सूट हवी आहे",
        "asks_prefix": "त्यांना ",
        "asks_suffix": " जाणून घ्यायचे आहे",
        "ask_moq": "किमान ऑर्डर",
        "ask_price_usd": "डॉलरमधील किंमत",
        "ask_price": "किंमत",
        "ask_delivery": "डिलिव्हरी वेळ",
        "ask_details": "तुमचे पेमेंट आणि संपर्क तपशील",
        "and_word": " आणि ",
        "fallback_body": "ग्राहकाने तुमच्या उत्पादनाबाबत विचारपूस केली आहे",
        "reply_cta": ". उत्तर देण्यासाठी खालील माइक दाबा.",
        "sep": ", ",
        "pt_agreed": "स्थिती: ग्राहक ऑर्डरसाठी तयार आहे",
        "pt_pay_total": "पेमेंट: सर्व पीससाठी {amount} द्यायला तयार",
        "pt_pay_order": "पेमेंट: {amount} द्यायला तयार",
        "pt_price": "किंमत: {amount}",
        "pt_address": "पत्ता: ग्राहकाने डिलिव्हरीचा पत्ता पाठवला आहे",
        "pt_product": "उत्पादन: {product}",
        "pt_qty": "संख्या: {qty}",
        "pt_timeline": "वेळ: {timeline}",
        "pt_sample": "विनंती: सॅम्पल हवे आहेत",
        "pt_discount": "विनंती: सूट / कमी किंमत",
        "pt_urgent": "प्राधान्य: तातडीची डिलिव्हरी",
        "pt_asks": "जाणून घ्यायचे आहे: {asks}",
    },
    "hr": {
        "prefix": "ग्राहक नैं इंग्लिश म बूझ्या सै: ",
        "prefix_agreed": "ग्राहक ऑर्डर खातर तैयार सै: ",
        "prefix_counter": "ग्राहक मोलभाव करै सै: ",
        "agreed_only": "उन्नैं ऑर्डर पक्का कर दिया सै",
        "price_too_high": "उननै भाव घणा लागै सै",
        "propose_price": "वे {amount} का भाव बतावै सैं",
        "faster_delivery": "वे जल्दी डिलीवरी चाहवै सैं",
        "pt_counter": "हाल: ग्राहक मोलभाव / नया भाव बतावै सै",
        "pay_total": "वे सारे पीसां खातर कुल {amount} देण नै तैयार सैं",
        "pay_order": "वे {amount} देण नै तैयार सैं",
        "at_price_agreed": "वे {amount} के भाव पै खरीदण नै तैयार सैं",
        "at_price_quoted": "उन्नैं भाव {amount} बताया सै",
        "address_shared": "उन्नैं अपणा पता भेज्या सै",
        "product": "उननै {product} चाहिए सै",
        "qty": "गिनती {qty} सै",
        "sample_qty": "वे {n} सैंपल मंगवाणा चाहवै सैं",
        "sample": "वे सैंपल मंगवाणा चाहवै सैं",
        "timeline": "डिलीवरी टेम {timeline} बताया सै",
        "urgent": "उननै जल्दी डिलीवरी चाहिए सै",
        "discount": "वे थोड़ा कम भाव या छूट चाहवै सैं",
        "asks_prefix": "वे ",
        "asks_suffix": " पूछणा चाहवै सैं",
        "ask_moq": "कम तै कम ऑर्डर",
        "ask_price_usd": "डॉलर म भाव",
        "ask_price": "भाव",
        "ask_delivery": "डिलीवरी टेम",
        "ask_details": "थारी पेमेंट अर बैंक की जानकारी",
        "and_word": " अर ",
        "fallback_body": "ग्राहक नैं थारे सामान के बारे म बूझ्या सै",
        "reply_cta": "। जवाब देण खातर नीचे माइक दबाओ।",
        "sep": ", ",
        "pt_agreed": "हाल: ग्राहक ऑर्डर खातर तैयार सै",
        "pt_pay_total": "पेमेंट: सारे पीसां खातर {amount} देण नै तैयार",
        "pt_pay_order": "पेमेंट: {amount} देण नै तैयार",
        "pt_price": "भाव: {amount}",
        "pt_address": "पता: ग्राहक नैं डिलीवरी का पता भेज्या सै",
        "pt_product": "सामान: {product}",
        "pt_qty": "गिनती: {qty}",
        "pt_timeline": "टेम: {timeline}",
        "pt_sample": "माँग: सैंपल चाहिए",
        "pt_discount": "माँग: छूट / कम भाव",
        "pt_urgent": "खास: अर्जेंट डिलीवरी",
        "pt_asks": "पूछणा चाहवै सैं: {asks}",
    },
    "gu": {
        "prefix": "ગ્રાહકે અંગ્રેજીમાં પૂછ્યું છે: ",
        "prefix_agreed": "ગ્રાહક ઓર્ડર માટે તૈયાર છે: ",
        "prefix_counter": "ગ્રાહક ભાવતાલ કરી રહ્યા છે: ",
        "agreed_only": "તેમણે ઓર્ડર પાક્કો કરી દીધો છે",
        "price_too_high": "તેમને કિંમત વધારે લાગે છે",
        "propose_price": "તેઓ {amount} નો પ્રસ્તાવ મૂકે છે",
        "faster_delivery": "તેઓ વહેલી ડિલિવરી માંગે છે",
        "pt_counter": "સ્થિતિ: ગ્રાહક ભાવતાલ / નવો પ્રસ્તાવ મૂકે છે",
        "pay_total": "તેઓ બધા પીસ માટે કુલ {amount} ચૂકવવા તૈયાર છે",
        "pay_order": "તેઓ {amount} ચૂકવવા તૈયાર છે",
        "at_price_agreed": "તેઓ {amount} ની કિંમતે ખરીદવા તૈયાર છે",
        "at_price_quoted": "તેમણે કિંમત {amount} જણાવી છે",
        "address_shared": "તેમણે પોતાનું સરનામું મોકલ્યું છે",
        "product": "તેમને {product} જોઈએ છે",
        "qty": "જથ્થો {qty} છે",
        "sample_qty": "તેઓ {n} સેમ્પલ મંગાવવા માંગે છે",
        "sample": "તેઓ સેમ્પલ મંગાવવા માંગે છે",
        "timeline": "ડિલિવરી સમય {timeline} છે",
        "urgent": "તેમને તાત્કાલિક ડિલિવરી જોઈએ છે",
        "discount": "તેઓ ઓછી કિંમત અથવા ડિસ્કાઉન્ટ માંગે છે",
        "asks_prefix": "તેઓ ",
        "asks_suffix": " જાણવા માંગે છે",
        "ask_moq": "ઓછામાં ઓછો ઓર્ડર",
        "ask_price_usd": "ડૉલરમાં કિંમત",
        "ask_price": "કિંમત",
        "ask_delivery": "ડિલિવરી સમય",
        "ask_details": "તમારી પેમેન્ટ અને સંપર્ક વિગતો",
        "and_word": " અને ",
        "fallback_body": "ગ્રાહકે તમારા ઉત્પાદન વિશે પૂછપરછ કરી છે",
        "reply_cta": ". જવાબ આપવા માટે નીચેનું માઇક દબાવો.",
        "sep": ", ",
        "pt_agreed": "સ્થિતિ: ગ્રાહક ઓર્ડર માટે તૈયાર છે",
        "pt_pay_total": "ચુકવણી: બધા પીસ માટે {amount} આપવા તૈયાર",
        "pt_pay_order": "ચુકવણી: {amount} આપવા તૈયાર",
        "pt_price": "કિંમત: {amount}",
        "pt_address": "સરનામું: ગ્રાહકે ડિલિવરી સરનામું મોકલ્યું છે",
        "pt_product": "ઉત્પાદન: {product}",
        "pt_qty": "જથ્થો: {qty}",
        "pt_timeline": "સમય: {timeline}",
        "pt_sample": "વિનંતી: સેમ્પલ જોઈએ છે",
        "pt_discount": "વિનંતી: ડિસ્કાઉન્ટ / ઓછી કિંમત",
        "pt_urgent": "પ્રાથમિકતા: તાત્કાલિક ડિલિવરી",
        "pt_asks": "જાણવા માંગે છે: {asks}",
    },
}


def _join_natural(items: List[str], sep: str, and_word: str) -> str:
    if len(items) <= 1:
        return items[0] if items else ""
    if len(items) == 2:
        return f"{items[0]}{and_word}{items[1]}"
    return f"{sep.join(items[:-1])}{and_word}{items[-1]}"


def _local_translate_buyer_message(message: str, lang: str) -> Dict[str, Any]:
    lang = _normalize_lang(lang)
    pack = LANG_PACKS[lang]
    bp = _BUYER_PACKS[lang]

    processed, _ = _preprocess_transcript(message)
    entities = _extract_entities(processed)
    lower = re.sub(r"(?<=\d),(?=\d)", "", message.lower().translate(_NATIVE_DIGITS))

    # Payment / agreement / fulfillment intents (e.g. "Yes I am ready to pay 2000 for all the pieces, this is the address, kindly share your details")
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

    # If a number came from "pay 2000 ..." without an explicit unit after it, don't mislabel 2000 as piece quantity.
    has_explicit_qty = bool(
        re.search(
            r"\b\d+\s*(?:pieces?|pcs?|units?|sarees?|meters?|metres?|sets?|kg|export\s+cartons?|yards?|fabric\s+bolts?)\b",
            processed.lower(),
        )
    )
    if pay_match and not has_explicit_qty:
        entities["quantity"] = None

    # Localize product + any trade spec (e.g. zari fabric -> कपड़ा (ज़री का धागा))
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
            clauses.append((bp["pay_total"] if is_total_order else bp["pay_order"]).format(amount=amount_local))
            points.append((bp["pt_pay_total"] if is_total_order else bp["pt_pay_order"]).format(amount=amount_local))
    elif entities["price"]:
        price_local = _localize_price(entities["price"], pack)
        if is_counter_offer and not is_agreed:
            clauses.append(bp["propose_price"].format(amount=price_local))
        else:
            clauses.append((bp["at_price_agreed"] if is_agreed else bp["at_price_quoted"]).format(amount=price_local))
        points.append(bp["pt_price"].format(amount=price_local))

    if wants_sample:
        if sample_match:
            clauses.append(bp["sample_qty"].format(n=sample_match.group(1)))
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

    if is_urgent:
        clauses.append(bp["urgent"])
        points.append(bp["pt_urgent"])

    if wants_discount:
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

    if not clauses and is_agreed:
        clauses.append(bp["agreed_only"])

    prefix = bp["prefix_agreed"] if is_agreed else (bp["prefix_counter"] if is_counter_offer else bp["prefix"])
    body = _join_natural(clauses, bp["sep"], bp["and_word"]) if clauses else bp["fallback_body"]
    translated_text = f"{prefix}{body}{bp['reply_cta']}"

    return {
        "translated_text": translated_text,
        "buyer_summary_points": points,
        "buyer_entities": entities,
        "buyer_intent": "acceptance" if is_agreed else ("counter_offer" if is_counter_offer else "inquiry"),
        "mode": "local_fallback",
    }


async def _call_openai_buyer_translator(message: str, lang: str) -> Optional[Dict[str, Any]]:
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        return None

    pack = LANG_PACKS[_normalize_lang(lang)]
    bp = _BUYER_PACKS[_normalize_lang(lang)]
    system_prompt = (
        "You are Vyapar-Voice, helping an Indian craftsperson understand an incoming English B2B buyer message. "
        f"Translate and summarize the buyer's message into simple, warm, natural {pack['script']}-script "
        f"{pack['name']} (never romanized and with no Latin letters) so a regional neural voice can read it aloud. "
        "Accurately capture whether the buyer is asking a question, negotiating a price, or confirming/ready to pay "
        "(do not confuse a payment amount like 'pay 2000' with piece quantity), and mention if they shared an address "
        "or asked for bank/payment details. "
        f"End 'translated_text' with a friendly instruction like \"{bp['reply_cta'].lstrip('।. ')}\". "
        "Return ONLY valid JSON with keys: "
        "'translated_text' (string in native script) and "
        "'buyer_summary_points' (array of 2-5 concise strings in the same native script)."
    )

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": "gpt-4o-mini",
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


async def translate_buyer_message(message: str, lang: str = DEFAULT_LANG) -> Dict[str, Any]:
    """Translate/summarize an incoming English buyer message into the artisan's language."""
    lang = _normalize_lang(lang)
    cleaned = message.strip()
    local_result = _local_translate_buyer_message(cleaned, lang)
    llm_result = await _call_openai_buyer_translator(cleaned, lang)
    if llm_result is not None:
        llm_result["buyer_entities"] = local_result["buyer_entities"]
        llm_result["buyer_intent"] = local_result["buyer_intent"]
        return llm_result
    return local_result


# ---------------------------------------------------------------------------
# History helpers (reload a saved quote so it can be replayed / edited by voice)
# ---------------------------------------------------------------------------
EDIT_PREFIX = "[EDIT]"


def highlights_for(entities: Optional[Dict[str, Any]]) -> List[str]:
    """The numbers the artisan must verify: same terms the draft composer highlights."""
    ent = _with_defaults(entities)
    return [v for v in (ent["quantity"], ent["price"], ent["timeline"]) if v]


def recover_history_context(transcript: str, english_draft: str) -> Dict[str, Any]:
    """Rebuild entities (+ glossary notes) for a saved quote that has no stored entities.

    Original drafts are re-extracted from the artisan's spoken transcript. Voice-edit rows
    only store the edit instruction, so those are re-extracted from the English quote
    instead (it states product / MOQ / price / lead time in plain text). Returns
    {"entities": dict | None, "glossary_applied": [...]}; entities is None if nothing
    commercial could be recovered, so the caller can disable voice edit instead of guessing.
    """
    is_edit = transcript.strip().startswith(EDIT_PREFIX)
    source = english_draft if is_edit else transcript
    processed, applied = _preprocess_transcript(source)
    entities = _extract_entities(processed)
    if not _has_commercial_entities(entities) and not is_edit:
        # Last resort for odd rows: the written quote.
        processed, applied = _preprocess_transcript(english_draft)
        entities = _extract_entities(processed)
    if not _has_commercial_entities(entities):
        return {"entities": None, "glossary_applied": []}
    return {"entities": entities, "glossary_applied": applied if not is_edit else []}
