"""What the BUYER means, in any language: haggling, discount, acceptance, samples, questions.

The buyer reader used to understand these only in English. A Hindi / Marathi / Gujarati buyer asking
"दाम थोड़ा ज़्यादा है, 700 में हो जाएगा?" was therefore read as a plain inquiry at ₹800, i.e. as if
they had accepted the price, which is the worst possible misunderstanding in a negotiation.

Principles
  * Matching works on the text as written, so it covers native script, Roman-script Hinglish
    ("kam karo", "mein ho jayega", "jast aahe") and the other four regional scripts.
  * No \\b in Indic scripts (combining marks break it): use script-aware lookarounds.
  * Weak agreement words ("ठीक है") only count when nothing in the message pushes back: a buyer
    who says "ठीक है, पर दाम कम करो" is haggling, not agreeing.
  * Everything here is a lexicon of everyday trade words and needs native-speaker review.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any, Dict, List, Optional, Tuple

_INDIC = "\u0900-\u0DFF"
_NOT_LETTER_BEFORE = rf"(?<![A-Za-z{_INDIC}])"
_NOT_LETTER_AFTER = rf"(?![A-Za-z{_INDIC}])"


def _words(*alts: str, whole: bool = True) -> "re.Pattern[str]":
    """Compile alternatives. Latin words must stand alone; Indic stems may take suffixes."""
    body = "|".join(alts)
    if whole:
        return re.compile(rf"{_NOT_LETTER_BEFORE}(?:{body}){_NOT_LETTER_AFTER}", re.I)
    return re.compile(rf"(?:{body})", re.I)


# ---------------------------------------------------------------------------
# Vocabulary
# ---------------------------------------------------------------------------
_PRICE = (
    r"दाम|कीमत|किमत|किंमत|रेट|भाव|दर|ભાવ|કિંમત|રેટ|விலை|ధర|দাম|ಬೆಲೆ|വില|"
    r"dam|daam|keemat|kimat|kimmat|rate|rates|bhav|bhaav|price|cost"
)
_HIGH = (
    r"ज़्यादा|ज्यादा|जास्त|जादा|ज्यादा|महंगा|महंगी|महँगा|महाग|वधारे|વધારે|વધુ|અધિક|"
    r"அதிகம்|ఎక్కువ|বেশি|ಹೆಚ್ಚು|ಜಾಸ್ತಿ|കൂടുതൽ|അധികം|"
    r"zyada|jyada|jada|jaada|jast|jasti|vadhare|vadhu|mehenga|mehnga|mahag|mongha|expensive|costly|high"
)
_STRONG_EXPENSIVE = (
    r"महंगा|महंगी|महँगा|महाग|मोंघा|મોંઘ|"
    r"mehenga|mehnga|mehngi|mahag|mongha|mongu|too\s+expensive|"
    r"बहुत\s+ज़?्?यादा|बहुत\s+ज्यादा|खूप\s+जास्त|ખૂબ\s+વધારે|bahut\s+(?:zyada|jyada)|khup\s+jast"
)

_HAGGLE = (
    # Hindi
    r"कम\s*(?:कर|करो|कीजिए|कीजिये|करिए|करना|कर\s+सकते|कर\s+दो|कर\s+दीजिए)|और\s+कम|थोड़ा\s+कम|कुछ\s+कम|"
    r"(?<=\d)\s*(?:में|मे)\s*(?:हो\s*जाएगा|हो\s*जायेगा|दे\s*दो|दे\s*दीजिए|दीजिए|दोगे|दे\s*सकते|देंगे|मिलेगा|चलेगा|बनेगा|हो\s*सकता)|"
    # Marathi
    r"कमी\s*(?:करा|करू\s+शकता|करून|करता\s+का)|थोडे\s+कमी|कमी\s+किंमत|"
    r"(?<=\d)\s*मध्ये\s*(?:जमेल|देता|देणार|मिळेल|चालेल|होईल|द्या|देऊ\s+शकता)|"
    # Gujarati
    r"ઓછ[ુોાી]\s*(?:કરો|કરી|કરજો|કરશો)|ઓછો\s*ભાવ|ઓછા\s*ભાવ|ભાવ\s*ઘટાડ|"
    r"(?<=\d)\s*માં\s*(?:થશે|આપશો|આપી\s*દો|મળશે|ચાલશે|ફાવશે|આપો)|"
    # Roman-script Hindi / Marathi / Gujarati
    r"kam\s*(?:kar|karo|kijiye|kijiey|kar\s+sakte|kar\s+do)|kami\s*(?:kara|karu\s+shakta)|ochh?u\s*karo|"
    r"(?<=\d)\s*(?:mein|me|madhye|ma)\s*(?:ho\s*jayega|ho\s*jaega|milega|de\s*do|dedo|chalega|jamel|dya|milel|chalel|thase|apso|malse)|"
    # Tamil / Telugu / Bengali / Kannada / Malayalam
    r"குறைக்க|குறைவாக|குறைத்து|తగ్గించ|తక్కువ|কমান|কম\s*করুন|কমে|ಕಡಿಮೆ\s*ಮಾಡಿ|ಕಡಿಮೆ|(?<=\d)\s*ಕ್ಕೆ\s*(?:ಕೊಡ್ತೀರಾ|ಆಗುತ್ತಾ|ನಡೆಯುತ್ತಾ)|കുറയ്ക്ക|കുറവ്|"
    # English (kept here so one place answers "is this haggling?")
    r"can\s+you\s+do|could\s+you\s+(?:do|reduce|lower)|how\s+about|reduce\s+to|lower\s+to|last\s+price|best\s+price|if\s+we\s+order"
)
_DISCOUNT = (
    r"छूट|डिस्काउंट|सवलत|ડિસ્કાઉન્ટ|છૂટ|રાહત|தள்ளுபடி|డిస్కౌంట్|ছাড়|ಡಿಸ್ಕೌಂಟ್|കിഴിവ്|"
    r"chhoot|chhut|chut|discount|sawlat|savlat|cheaper|lower\s+price"
)
_AGREE_STRONG = (
    r"मंज़ूर|मंजूर|पक्का|कन्फर्म|कंफर्म|सौदा\s+पक्का|ले\s+लेंगे|हम\s+लेंगे|मान्य|होकार|घेऊ|"
    r"ઓર્ડર\s+કન્ફર્મ|કન્ફર્મ|પાક્કું|મંજૂર|લઈશું|"
    r"manzoor|manzur|pakka|confirm|done\s+deal|le\s+lenge|gheu|"
    r"ஒப்புக்கொள்|சரி\s+ஆர்டர்|అంగీకరిస్తున్నాము|অনুমোদন|ಒಪ್ಪಿದ್ದೇವೆ|ಒಪ್ಪಿದ್ದೇನೆ|ಆರ್ಡರ್\s+ಕನ್ಫರ್ಮ್|ಕನ್ಫರ್ಮ್\s+ಮಾಡಿ|സമ്മതിക്കുന്നു"
)
_AGREE_WEAK = (
    r"ठीक\s+है|ठीक\s+रहेगा|ठीक\s+आहे|बरोबर\s+आहे|ઠીક\s+છે|સારું|ચાલશે|theek\s+hai|thik\s+hai|chalega|aahe\s+theek"
)
# "Ok sure, I will buy it": agreement that arrives as a decision to buy, not as a word like "yes" or "deal".
# These only count when nothing in the message pushes back (see _GUARDS) and it is not a question.
_AGREE_PURCHASE = re.compile(
    # English: an agreement word then "I / we will buy | take | order", or "I will buy it / them / this ..."
    r"\b(?:ok(?:ay)?|sure|alright|all\s+right|fine|great|perfect|cool|yes|yeah|yep)\b[^.?!\n]{0,24}?"
    r"\b(?:i|we)(?:\s+will|'ll|\s+shall)\s+(?:buy|take|purchase|order|go\s+for|proceed|do\s+it)|"
    r"\b(?:i|we)(?:\s+will|'ll|\s+shall)\s+(?:buy|take|purchase|order)\s+(?:it|them|this|that|these|those|all|everything)\b|"
    r"\b(?:let'?s|lets)\s+(?:do\s+it|proceed|finali[sz]e|book\s+it|go\s+for\s+it)\b|"
    r"\b(?:sounds|looks)\s+(?:good|great|fine|perfect)\b|\b(?:that|this)\s+works(?:\s+for\s+(?:me|us))?\b|"
    r"\bworks\s+for\s+(?:me|us)\b|\bwe\s+have\s+a\s+deal\b|"
    # Hindi
    r"ले\s+लूँगा|ले\s+लूंगा|ले\s+लूँगी|ले\s+लूंगी|ले\s+लेंगे|ले\s+लेते\s+हैं|खरीद\s+लूँगा|खरीद\s+लूंगा|खरीद\s+लूँगी|"
    r"खरीद\s+लेंगे|खरीदूँगा|खरीदूंगा|खरीदेंगे|ऑर्डर\s+(?:कर|दे)\s+दूँगा|ऑर्डर\s+(?:कर|दे)\s+दूंगा|ऑर्डर\s+(?:कर|दे)\s+देंगे|"
    r"मँगवा\s+लूँगा|मंगवा\s+लूंगा|मंगवा\s+लेंगे|"
    # Marathi
    r"घेईन|घेतो(?![A-Za-z\u0900-\u0DFF])|घेतोय|घेऊन\s+टाकतो|घेणार|खरेदी\s+करतो|खरेदी\s+करेन|खरेदी\s+करू|ऑर्डर\s+(?:देतो|देईन|देऊ)|"
    # Gujarati
    r"લઈ\s+લઈશ|લઈશ(?![A-Za-z\u0900-\u0DFF])|લઈ\s+લઈએ|લેશું|ખરીદી\s+લઈશ|ખરીદીશ|ઓર્ડર\s+(?:આપીશ|આપી\s+દઈશ|આપું\s+છું)|"
    # Roman-script Hindi / Marathi / Gujarati
    r"\ble\s+l(?:unga|ungi|enge|ete\s+hain)\b|\bkharid\s+l(?:unga|ungi|enge)\b|\bkharidunga\b|\border\s+(?:kar|de)\s+(?:dunga|dungi|denge)\b|"
    r"\bmangwa\s+l(?:unga|enge)\b|\bgh?e(?:yin|ein|ito|to|tho)\b|\bkharedi\s+kar(?:to|en|u)\b|\blai\s+l(?:ish|eshu)\b|\bkharidish\b|"
    r"\border\s+aapish\b",
    re.I,
)
# "yes send" / "ok bhej do" / "haan bhej do" / "हो पाठवा" / "હા મોકલો": a yes followed by a send. This is acceptance (the buyer says go ahead).
# It is not acceptance when what is to be sent is a sample, a price, a catalogue ... (a sample request or a question), and the same
# guards apply (a condition, a doubt, a question or a refusal in the message).
_AGREE_SEND = re.compile(
    rf"{_NOT_LETTER_BEFORE}(?:yes|yeah|yep|ok(?:ay)?|sure|haan|han|haa|ji\s+haan|ho|hoy|हाँ|हां|हा|हो|होय|हो\s+जी|જી\s+હા|હા){_NOT_LETTER_AFTER}"
    rf"[\s,.!\-]*(?:please\s+|plz\s+|jaldi\s+|अभी\s+|लगेच\s+|હમણાં\s+)?"
    rf"(?:send|bhej(?:o|\s*do|\s*dijiye|\s*dena|\s*dijiyega)?|भेज(?:ो|\s*दो|\s*दीजिए|\s*दें|\s*देना)?|"
    rf"pathva|pathav(?:un\s+dya)?|पाठवा|पाठव(?:ून\s+द्या)?|mokalo|mokli\s+do|મોકલો|મોકલી\s+દો){_NOT_LETTER_AFTER}"
    # ... but "send me the price / details / a catalogue / a sample" asks for something, it does not agree to anything
    rf"(?!(?:\W+(?:me|us|the|a|your|some|full|more))*\W+(?:price|rate|quote|quotation|details|catalog|catalogue|photos?|pics?|pictures|samples?|"
    rf"नमूना|सैंपल|कीमत|रेट|दाम|ભાવ|નમૂનો))",
    re.I,
)

# Anything that turns "I will buy it" into a condition, a doubt, a question or a refusal.
_GUARDS = re.compile(
    r"\b(?:if|unless|provided|only\s+if|but|however|although|though|maybe|perhaps|not\s+sure|think\s+about|get\s+back|"
    r"let\s+you\s+know|not|never|won'?t|wont|don'?t|dont|can'?t|cant|cannot|no\s+longer)\b|n't\b|"
    r"अगर|यदि|लेकिन|मगर|परंतु|बशर्ते|नहीं|नही|जर(?![A-Za-z\u0900-\u0DFF])|नाही|नको|જો(?![A-Za-z\u0900-\u0DFF])|પરંતુ|નથી|નહીં|નહિ|"
    r"\bagar\b|\bjar\b|\blekin\b|\bmagar\b|\bnahi\b|\bnahin\b|\bnako\b|\bnathi\b",
    re.I,
)

_SAMPLE = (
    r"सैंपल|सैम्पल|नमूना|नमूने|नमुना|नमुने|નમૂનો|નમૂના|સેમ્પલ|"
    r"namuna|namoona|namune|sample|samples|மாதிரி|నమూనా|নমুনা|ಮಾದರಿ|സാമ്പിൾ"
)

_ASK_PRICE = (
    r"(?:kya|क्या)\s+(?:rate|dam|daam|bhav|bhaav|keemat|kimmat|रेट|दाम|कीमत|भाव)|(?:rate|dam|daam|bhav|keemat)\s+kya|"
    rf"(?:{_PRICE})\s+(?:kiti|kitna|kitni|ketla|ketlo|कितना|कितनी|कितने|किती|કેટલો|કેટલી|કેટલા)|"
    r"કેટલા\s*(?:માં|નું|ની|નો)|ketla\s*(?:ma|nu|no|ni)\b|"
    r"(?:kiti|kitna|kitne|ketla|ketlo|कितना|कितने|किती|કેટલો|કેટલા)\s+(?:bhav|bhaav|rate|dam|daam|kimmat|keemat|dar|भाव|रेट|दाम|कीमत|किंमत|दर|ભાવ|રેટ|કિંમત)|"
    r"कीमत\s+(?:क्या|बताइए|बताओ|बताएं)|रेट\s+(?:क्या|बताइए|बताओ|बताएं)|दाम\s+(?:क्या|बताइए|बताओ|बताएं)|कितने\s+का|कितना\s+(?:होगा|पड़ेगा|दाम)|"
    r"किंमत\s+(?:काय|सांगा|सांगाल)|भाव\s+सांगा|दर\s+(?:काय|सांगा)|किती\s+(?:रुपये|ला\s+पडेल|पडेल)|"
    r"ભાવ\s+(?:શું|જણાવો|કહો)|કિંમત\s+(?:શું|જણાવો)|કેટલા\s+નો|કેટલો\s+(?:ભાવ|થશે)|"
    r"rate\s+batao|rate\s+kya|kimmat\s+kay|kitne\s+ka|kitna\s+hoga|kiti\s+padel|"
    r"விலை\s+என்ன|ధర\s+ఎంత|দাম\s+কত|ಬೆಲೆ\s+ಎಷ್ಟು|വില\s+എത്ര"
)
_ASK_DELIVERY = (
    r"कब\s+तक|कब\s+मिलेगा|कितने\s+(?:दिन|हफ्ते|हफ़्ते)|डिलीवरी\s+कब|केव्हा|कधी\s+मिळेल|किती\s+दिवस|ક્યારે|કેટલા\s+(?:દિવસ|અઠવાડિયા)|"
    r"kab\s+tak|kab\s+milega|kitne\s+din|kitne\s+hafte|kevha|kadhi|kiti\s+divas|kyare"
)
_ASK_MOQ = (
    r"न्यूनतम|मिनिमम|कम\s+से\s+कम\s+(?:ऑर्डर|कितना)|किमान|ન્યૂનતમ|ન્યુનતમ|ઓછામાં\s+ઓછ[ુો]\s+ઓર્ડર|minimum\s+order|moq"
)
_ASK_DETAILS = (
    r"बैंक|अकाउंट|खाता|यूपीआई|पेमेंट\s+(?:डिटेल|की\s+जानकारी)|बँक|खाते|બેંક|ખાતું|યુપીઆઈ|"
    r"bank|upi|account\s+(?:number|details)|payment\s+details"
)
_SHARED_ADDRESS = (
    r"(?:मेरा|हमारा|आमचा|माझा|माझे|મારું|અમારું|हमारे)\s*(?:पता|पत्ता|સરનામું)|"
    r"(?:पता|पत्ता|સરનામું)\s*(?:है|आहे|છે|:)|this\s+is\s+(?:the|my|our)\s+address|address\s*(?:is|:)"
)

_PATTERNS: Dict[str, "re.Pattern[str]"] = {
    "price_near_high": re.compile(
        rf"(?:{_PRICE})[^.?!।\n]{{0,30}}(?:{_HIGH})|(?:{_HIGH})[^.?!।\n]{{0,30}}(?:{_PRICE})", re.I
    ),
    "strong_expensive": _words(_STRONG_EXPENSIVE, whole=False),
    "haggle": _words(_HAGGLE, whole=False),
    "discount": _words(_DISCOUNT),
    "agree_strong": _words(_AGREE_STRONG),
    "agree_weak": _words(_AGREE_WEAK, whole=False),
    "sample": _words(_SAMPLE),
    "ask_price": _words(_ASK_PRICE, whole=False),
    "ask_delivery": _words(_ASK_DELIVERY, whole=False),
    "ask_moq": _words(_ASK_MOQ, whole=False),
    "ask_details": _words(_ASK_DETAILS),
    "shared_address": _words(_SHARED_ADDRESS, whole=False),
}
_SAMPLE_COUNT = re.compile(rf"(\d+)\s*(?:{_SAMPLE})", re.I)


def detect_buyer_intents(text: str) -> Dict[str, Any]:
    """Language-independent intent flags for a buyer message (digits already ASCII)."""
    lower = (text or "").lower()
    hit = {name: bool(rx.search(lower)) for name, rx in _PATTERNS.items()}
    too_expensive = hit["price_near_high"] or hit["strong_expensive"]
    haggling = too_expensive or hit["haggle"] or hit["discount"]
    asked = "?" in lower or "？" in lower
    # "ठीक है" alone is agreement; "ठीक है, पर दाम कम करो" or "ठीक है?" is not.
    agreed = hit["agree_strong"] or (hit["agree_weak"] and not haggling and not asked)
    # "Ok sure, I will buy it" / "ले लूँगा": agreement as a decision to buy; never with a condition, a doubt, a question,
    # a refusal or any haggling in the same message.
    if not agreed and not haggling and not asked and _AGREE_PURCHASE.search(lower) and not _GUARDS.search(lower):
        agreed = True
    # "haan bhej do" / "yes send": a go-ahead. Never when it is a sample, a price or details that are to be sent.
    if (not agreed and not haggling and not asked and _AGREE_SEND.search(lower) and not _GUARDS.search(lower)
            and not hit["sample"] and not hit["ask_price"] and not hit["ask_details"]):
        agreed = True
    sample_n = _SAMPLE_COUNT.search(lower)
    return {
        "too_expensive": too_expensive,
        "haggling": haggling,
        "counter": too_expensive or hit["haggle"],
        "discount": hit["discount"],
        "agreed": agreed,
        "wants_sample": hit["sample"],
        "sample_count": sample_n.group(1) if sample_n else None,
        "asks_price": hit["ask_price"],
        "asks_delivery": hit["ask_delivery"],
        "asks_moq": hit["ask_moq"],
        "asks_details": hit["ask_details"],
        "shared_address": hit["shared_address"],
    }


# ---------------------------------------------------------------------------
# Which price is the buyer's PROPOSAL? ("we need 50 at 800 ... can you do 700?")
# ---------------------------------------------------------------------------
_SYM = {"₹": "₹", "$": "$", "€": "€", "£": "£"}
_PRICE_MENTIONS = [
    re.compile(r"(?P<sym>[₹$€£])\s*(?P<n>\d+(?:\.\d+)?)"),
    re.compile(r"(?<![\d.])(?P<n>\d+(?:\.\d+)?)\s*(?P<cur>dollars?|usd|डॉलर\S*|डालर\S*|ડૉલર|ડોલર|டாலர்|డాలర్\S*|ডলার|ಡಾಲರ್|ഡോളർ)", re.I),
    re.compile(
        r"(?<![\d.])(?P<n>\d+(?:\.\d+)?)\s*(?P<inr>rupees?|rupaye|rs\.?|inr|रुपय\S*|रूपय\S*|रुपए|रु\b|રૂપિ\S*|રૂ\b|ரூபாய்|రూపాయ\S*|টাকা|ರೂಪಾಯಿ|രൂപ)",
        re.I,
    ),
    # "700 में हो जाएगा" / "700 madhye jamel" / "700 માં થશે" / "700ಕ್ಕೆ ಕೊಡ್ತೀರಾ": a bare price before a haggling postposition
    re.compile(r"(?<![\d.])(?P<n>\d+(?:\.\d+)?)\s*(?:में|मे|मध्ये|માં|mein|madhye|ಕ್ಕೆ)(?![A-Za-z\u0900-\u0DFF])", re.I),
]


# "can you do 700?" / "how about 650" / "reduce to 600": a bare number right after a bargaining phrase is the offer
# Words that may follow an offered price ("700 per piece", "700 for 50 pieces", "700 only"). Any OTHER word right after the number
# is a product, so the number is a QUANTITY: "can you do 100 scarves for 2 dollars each" asks for 100 pieces, it does not offer 100.
_AFTER_A_PRICE = (
    r"each|per|only|final|rupees?|rupaye|rs|inr|usd|dollars?|euros?|eur|pounds?|gbp|total|please|pls|then|now|and|but|just|okay|maybe|also|too|"
    r"instead|thanks?|kindly|sir|madam|mam|bhai|for|the|you|can|will|would|could|our|are|not|buy|deal|price|offer|rate|work|works"
)
_BARE_PROPOSAL = re.compile(
    r"(?:can\s+you\s+do|could\s+you\s+do|how\s+about|reduce\s+(?:it\s+)?to|lower\s+(?:it\s+)?to|do\s+it\s+(?:for|at)|"
    r"last\s+price|best\s+price)\s*(?:is\s*)?(?:at\s*|for\s*)?(?P<n>\d+(?:\.\d+)?)(?!\d)(?![\d.]*\s*(?:%|pieces?|pcs?|sarees?|stoles?|dupatt(?:as?|e|aa|ey)|shawls?|shaals?|kurt(?:as?|e|is?|ies)|स्टोल|दुपट्ट[ाे]|शॉल|शाल|कुर्त[ाेी]|units?|days?|weeks?))"
    r"(?!\s+(?!(?:" + _AFTER_A_PRICE + r")\b)[a-z]{3,}\b)",
    re.I,
)


def price_mentions(text: str) -> List[Tuple[int, str, float]]:
    """(position, symbol, amount) for every price-like number, in reading order."""
    lower = re.sub(r"(?<=\d),(?=\d)", "", (text or "").lower())
    found: Dict[int, Tuple[int, str, float]] = {}
    for idx, rx in enumerate(_PRICE_MENTIONS):
        for m in rx.finditer(lower):
            sym = _SYM.get(m.groupdict().get("sym") or "")
            if not sym:
                sym = "$" if m.groupdict().get("cur") else "₹"
            start = m.start("n")
            found.setdefault(start, (start, sym, float(m.group("n"))))
    default_sym = next(iter(sorted(found.values())), (0, "₹", 0.0))[1]
    for m in _BARE_PROPOSAL.finditer(lower):
        found.setdefault(m.start("n"), (m.start("n"), default_sym, float(m.group("n"))))
    return sorted(found.values())


def proposed_price(text: str, haggling: bool) -> Optional[Tuple[str, float, Optional[float]]]:
    """(symbol, proposal, previous) when a haggling buyer names two prices.

    A buyer who pushes back on a price proposes a LOWER one, so with two or more amounts in the same
    currency the proposal is the lowest and the other is the price being pushed back on. This is
    order-independent ("can you do 700? we saw 800" and "800 is high, 700 mein ho jayega?").
    """
    if not haggling:
        return None
    lower = re.sub(r"(?<=\d),(?=\d)", "", (text or "").lower())
    bare = list(_BARE_PROPOSAL.finditer(lower))
    mentions = price_mentions(text)
    if bare:  # "can you do 700?" is the offer even when it is the only amount in the message
        amount = float(bare[-1].group("n"))
        sym = next((m[1] for m in mentions if m[0] != bare[-1].start("n")), "₹")
        others = sorted({a for pos, sy, a in mentions if sy == sym and a != amount and pos != bare[-1].start("n")})
        return sym, amount, (others[-1] if others else None)
    by_symbol: Dict[str, List[float]] = {}
    for _, sym, amount in mentions:
        by_symbol.setdefault(sym, []).append(amount)
    for sym in (mentions[0][1],) if mentions else ():
        amounts = sorted(set(by_symbol.get(sym, [])))
        if len(amounts) >= 2:
            return sym, amounts[0], amounts[-1]
    return None


# ---------------------------------------------------------------------------
# Languages we cannot read at all: say so instead of guessing
# ---------------------------------------------------------------------------
_SUPPORTED_SCRIPT_RANGES = (
    ("Latin", 0x0041, 0x024F), ("Devanagari", 0x0900, 0x097F), ("Bengali", 0x0980, 0x09FF),
    ("Gujarati", 0x0A80, 0x0AFF), ("Tamil", 0x0B80, 0x0BFF), ("Telugu", 0x0C00, 0x0C7F),
    ("Kannada", 0x0C80, 0x0CFF), ("Malayalam", 0x0D00, 0x0D7F),
)
_SCRIPT_NAMES = (
    (0x0A00, 0x0A7F, "Gurmukhi (Punjabi)"), (0x0B00, 0x0B7F, "Odia"), (0x0600, 0x06FF, "Arabic/Urdu"),
    (0x0750, 0x077F, "Arabic"), (0xFB50, 0xFDFF, "Arabic"), (0xFE70, 0xFEFF, "Arabic"),
    (0x0D80, 0x0DFF, "Sinhala"), (0x0400, 0x04FF, "Cyrillic"), (0x4E00, 0x9FFF, "Chinese/Japanese"),
    (0x3040, 0x30FF, "Japanese"), (0xAC00, 0xD7AF, "Korean"), (0x0E00, 0x0E7F, "Thai"), (0x0590, 0x05FF, "Hebrew"),
)


def unsupported_script(text: str) -> Optional[str]:
    """Name of a script we cannot read, if it makes up a meaningful part of the message."""
    counts: Dict[str, int] = {}
    letters = 0
    for ch in text or "":
        if not unicodedata.category(ch).startswith("L"):
            continue
        letters += 1
        cp = ord(ch)
        if any(lo <= cp <= hi for _, lo, hi in _SUPPORTED_SCRIPT_RANGES):
            continue
        for lo, hi, name in _SCRIPT_NAMES:
            if lo <= cp <= hi:
                counts[name] = counts.get(name, 0) + 1
                break
        else:
            counts["another script"] = counts.get("another script", 0) + 1
    if not counts or letters == 0:
        return None
    name, n = max(counts.items(), key=lambda kv: kv[1])
    return name if n >= 3 and n / letters >= 0.25 else None


UNREADABLE_MESSAGE: Dict[str, str] = {
    "hi": "ग्राहक का संदेश ऐसी भाषा में है जो मैं पूरी तरह नहीं समझ पाया। संदेश में ये आँकड़े मिले: {numbers}। कृपया मूल संदेश खुद पढ़ें।",
    "mr": "ग्राहकाचा संदेश अशा भाषेत आहे जी मला पूर्ण समजली नाही. संदेशात हे आकडे सापडले: {numbers}. कृपया मूळ संदेश स्वतः वाचा.",
    "hr": "ग्राहक का संदेश ईसी भाषा में सै जो मन्नै पूरा समझ कोनी आया। संदेश में ये आंकड़े मिले: {numbers}। मूल संदेश खुद पढ़ लो।",
    "gu": "ગ્રાહકનો સંદેશ એવી ભાષામાં છે જે મને પૂરી સમજાઈ નથી. સંદેશમાં આ આંકડા મળ્યા: {numbers}. કૃપા કરીને મૂળ સંદેશ જાતે વાંચો.",
    "ta": "வாடிக்கையாளரின் செய்தி எனக்கு முழுமையாகப் புரியாத மொழியில் உள்ளது. செய்தியில் கிடைத்த எண்கள்: {numbers}. தயவுசெய்து அசல் செய்தியை நீங்களே படியுங்கள்.",
    "te": "కస్టమర్ సందేశం నాకు పూర్తిగా అర్థం కాని భాషలో ఉంది. సందేశంలో దొరికిన సంఖ్యలు: {numbers}. దయచేసి అసలు సందేశాన్ని మీరే చదవండి.",
    "bn": "ক্রেতার বার্তাটি এমন ভাষায় যা আমি পুরোপুরি বুঝতে পারিনি। বার্তায় পাওয়া সংখ্যা: {numbers}। অনুগ্রহ করে মূল বার্তাটি নিজে পড়ুন।",
    "kn": "ಗ್ರಾಹಕರ ಸಂದೇಶ ನನಗೆ ಪೂರ್ಣವಾಗಿ ಅರ್ಥವಾಗದ ಭಾಷೆಯಲ್ಲಿದೆ. ಸಂದೇಶದಲ್ಲಿ ಸಿಕ್ಕ ಸಂಖ್ಯೆಗಳು: {numbers}. ದಯವಿಟ್ಟು ಮೂಲ ಸಂದೇಶವನ್ನು ನೀವೇ ಓದಿ.",
    "ml": "ഉപഭോക്താവിന്റെ സന്ദേശം എനിക്ക് പൂർണ്ണമായി മനസ്സിലാകാത്ത ഭാഷയിലാണ്. സന്ദേശത്തിൽ കണ്ട സംഖ്യകൾ: {numbers}. ദയവായി യഥാർത്ഥ സന്ദേശം നിങ്ങൾ തന്നെ വായിക്കുക.",
}
NO_NUMBERS_TEXT: Dict[str, str] = {
    "hi": "कोई नहीं", "mr": "काहीही नाही", "hr": "कोई कोनी", "gu": "કોઈ નથી", "ta": "எதுவும் இல்லை",
    "te": "ఏమీ లేవు", "bn": "কিছু নেই", "kn": "ಯಾವುದೂ ಇಲ್ಲ", "ml": "ഒന്നുമില്ല",
}


# ---------------------------------------------------------------------------
# Which language / script did the buyer write in?
#   en | hi-deva (Hindi, Devanagari) | hi-latn (Hinglish) | mr (Marathi, any script) | gu (Gujarati, any script)
#   | ta | te | bn | kn | ml | other (a script we cannot read)
# ---------------------------------------------------------------------------
_SCRIPT_OF = (
    ("devanagari", 0x0900, 0x097F), ("bengali", 0x0980, 0x09FF), ("gujarati", 0x0A80, 0x0AFF),
    ("tamil", 0x0B80, 0x0BFF), ("telugu", 0x0C00, 0x0C7F), ("kannada", 0x0C80, 0x0CFF), ("malayalam", 0x0D00, 0x0D7F),
)
_CODE_FOR_SCRIPT = {"gujarati": "gu", "tamil": "ta", "telugu": "te", "bengali": "bn", "kannada": "kn", "malayalam": "ml"}

# Marker words. Only words that are SPECIFIC to a language (ambiguous ones like "do", "ka", "hi", "nahi" are left out).
_MR_DEVA = set("""आहे आहेत आहोत नाही आम्हाला मला तुम्हाला हवे हवी हवा हव्या हव्यात पाहिजे पाहिजेत किती काय लागेल लागतील मध्ये
आणि पण कधी कुठे म्हणजे तुमचे तुमचा तुमची आमचे आमचा जास्त कमी थोडे थोडा थोडी करा द्या पाठवा सांगा होईल जमेल घ्या साड्या
पर्यंत ह्या हे ही या""".split())
_HI_DEVA = set("""है हैं हूँ हमें मुझे चाहिए चाहिये कितना कितने कितनी क्या नहीं में और पर लेकिन दीजिए कीजिए करो दो जाएगा होगा आप हम
आपका आपकी आपके हमारा हमारी ज़्यादा ज्यादा कम थोड़ा थोड़ी मिलेगा भेज भेजो साड़ी साड़ियां साड़ियाँ बताइए बताओ तक कल परसों आज""".split())
_HI_LATN = set("""hai hain hum hume humein humko mujhe chahiye chahie kitna kitne kitni kya nahi nahin mein aap aapka aapki bhej bhejo
bhejna kam zyada jyada thoda thodi kal parso jaldi theek accha achha bhai milega jayega hoga lagega karo kijiye dijiye batao
bataiye tak wala wali rupaye namaste""".split())
_MR_LATN = set("""aahe aahet ahet mala amhala tumhala havya havi pahije pahijet kiti lagel lagtil madhye jast kami kara dya sanga pathva
aani kadhi kuthe mhanje saadya sadya changla hoy namaskar tumcha amcha""".split())
_GU_LATN = set("""chhe joiye joie ketla ketlo thase tamne amne mane ane nathi aapo aapjo ochhu ochha vadhare saru kyare kem majama
kemcho""".split())
_EN = set("""the is are we you can please need needs would could for and of to your our hello thanks thank what how much when
send share within about with this that have has want like love interested by if it be will do does did any some""".split())
_TOKEN = re.compile(r"[A-Za-z\u0900-\u097F]+")


def detect_buyer_language(text: str) -> Dict[str, Any]:
    """Detect the buyer's language and script. Never raises; defaults to English with low confidence."""
    letters: Dict[str, int] = {}
    latin = 0
    for ch in text or "":
        if not unicodedata.category(ch).startswith("L"):
            continue
        cp = ord(ch)
        if cp < 0x0250:
            latin += 1
            continue
        for name, lo, hi in _SCRIPT_OF:
            if lo <= cp <= hi:
                letters[name] = letters.get(name, 0) + 1
                break
    total = latin + sum(letters.values())
    result = {"lang": "en", "code": "en", "script": "latin", "confidence": "low"}

    unreadable = unsupported_script(text)
    if unreadable:
        return {"lang": "other", "code": "other", "script": unreadable.lower(), "confidence": "high"}
    if total == 0:
        return result

    if letters:
        script, n = max(letters.items(), key=lambda kv: kv[1])
        if n >= 2 and n >= latin * 0.5:
            if script == "devanagari":
                words = _TOKEN.findall(text)
                mr = sum(w in _MR_DEVA for w in words)
                hi = sum(w in _HI_DEVA for w in words)
                lang = "mr" if mr > hi else "hi-deva"
                return {"lang": lang, "code": "mr" if lang == "mr" else "hi", "script": "devanagari",
                        "confidence": "high" if abs(mr - hi) >= 1 else "low"}
            code = _CODE_FOR_SCRIPT[script]
            return {"lang": code, "code": code, "script": script, "confidence": "high"}

    words = [w.lower() for w in re.findall(r"[A-Za-z]+", text or "")]
    scores = {
        "hi-latn": sum(w in _HI_LATN for w in words),
        "mr": sum(w in _MR_LATN for w in words),
        "gu": sum(w in _GU_LATN for w in words),
        "en": sum(w in _EN for w in words),
    }
    best = max(scores, key=lambda k: scores[k])
    indic_best = max(("hi-latn", "mr", "gu"), key=lambda k: scores[k])
    # Roman-script Indic wins when it has clear markers and is not outnumbered by English words
    if scores[indic_best] >= 1 and scores[indic_best] >= scores["en"]:
        best = indic_best
    elif scores["en"] == 0 and scores[indic_best] == 0:
        best = "en"
    code = {"hi-latn": "hi", "mr": "mr", "gu": "gu", "en": "en"}[best]
    conf = "high" if scores[best] >= 2 else ("medium" if scores[best] == 1 else "low")
    return {"lang": best, "code": code, "script": "latin", "confidence": conf}
