"""A buyer says yes without repeating the terms ("Ok sure, I will buy it").

What the app does about it:
  * the buyer reader recognises the acceptance (see buyer_intents.py: the lexicon and its guards);
  * if this deal has an earlier quote that the artisan CONFIRMED, the reader restates those terms to the artisan in
    their own language and passes them on as the context of the reply: the artisan hears exactly what is being
    accepted, the reply draft restates it, and the usual 3-way verification and confirm gate still apply.
    Nothing is guessed: an unconfirmed draft, a quote whose "per piece or total?" was never answered, or a quote from
    another device is never used;
  * if there is no such quote, the artisan is told so plainly (and is asked to say the quantity, price and lead time)
    instead of hitting the generic "I could not understand that message".

NEEDS NATIVE REVIEW: the hi / mr / hr / gu strings below are first drafts by the development team; ta / te / bn / kn /
ml are beta (see CHANGES.md, "Needs native review").
"""
from __future__ import annotations

from typing import Any, Dict, Optional

# {terms} is the artisan's own last quote, written out in their language (quantity, price, lead time).
ACCEPT_PACKS: Dict[str, Dict[str, str]] = {
    "hi": {
        "last_quote": "ये शर्तें आपके पिछले पक्के भाव से ली गई हैं: {terms}",
        "no_terms": "पर इस सौदे में आपका कोई पक्का भाव मेरे पास नहीं है, इसलिए जवाब में मात्रा, भाव और समय खुद बोलें",
        "need_terms": "ग्राहक ने हाँ कह दी है, पर मेरे पास पक्की शर्तें नहीं हैं। कृपया मात्रा, भाव और तैयारी का समय बोलें।",
    },
    "mr": {
        "last_quote": "या अटी तुमच्या मागील पक्क्या भावातून घेतल्या आहेत: {terms}",
        "no_terms": "पण या व्यवहारात तुमचा कोणताही पक्का भाव माझ्याकडे नाही, म्हणून उत्तरात संख्या, भाव आणि वेळ स्वतः सांगा",
        "need_terms": "ग्राहकाने होकार दिला आहे, पण माझ्याकडे पक्क्या अटी नाहीत. कृपया संख्या, भाव आणि तयारीची वेळ सांगा.",
    },
    "hr": {
        "last_quote": "ये शर्त थारे पिछले पक्के भाव तै ली गई सैं: {terms}",
        "no_terms": "पर इस सौदे मैं थारा कोय पक्का भाव मेरै धोरै कोनी, इस खातर जवाब मैं गिनती, भाव अर टेम खुद बोल",
        "need_terms": "ग्राहक नै हाँ बोल दी, पर मेरै धोरै पक्की शर्त कोनी। कृपया गिनती, भाव अर तैयारी का टेम बोल।",
    },
    "gu": {
        "last_quote": "આ શરતો તમારા છેલ્લા પાક્કા ભાવમાંથી લીધી છે: {terms}",
        "no_terms": "પણ આ સોદામાં તમારો કોઈ પાક્કો ભાવ મારી પાસે નથી, તેથી જવાબમાં જથ્થો, ભાવ અને સમય જાતે બોલો",
        "need_terms": "ગ્રાહકે હા કહી છે, પણ મારી પાસે પાક્કી શરતો નથી. કૃપા કરીને જથ્થો, ભાવ અને તૈયારીનો સમય બોલો.",
    },
    "ta": {
        "last_quote": "இந்த நிபந்தனைகள் உங்கள் முந்தைய உறுதியான விலையிலிருந்து எடுக்கப்பட்டவை: {terms}",
        "no_terms": "ஆனால் இந்த ஒப்பந்தத்தில் உங்கள் உறுதியான விலை என்னிடம் இல்லை, எனவே பதிலில் அளவு, விலை, நேரத்தை நீங்களே சொல்லுங்கள்",
        "need_terms": "வாங்குபவர் சம்மதம் சொல்லிவிட்டார், ஆனால் உறுதியான நிபந்தனைகள் என்னிடம் இல்லை. தயவுசெய்து அளவு, விலை, தயாரிப்பு நேரத்தைச் சொல்லுங்கள்.",
    },
    "te": {
        "last_quote": "ఈ షరతులు మీ గత ఖరారు ధర నుండి తీసుకున్నవి: {terms}",
        "no_terms": "కానీ ఈ ఒప్పందంలో మీ ఖరారు ధర నా దగ్గర లేదు, కాబట్టి జవాబులో పరిమాణం, ధర, సమయం మీరే చెప్పండి",
        "need_terms": "కొనుగోలుదారు సరే అన్నారు, కానీ నా దగ్గర ఖరారు షరతులు లేవు. దయచేసి పరిమాణం, ధర, తయారీ సమయం చెప్పండి.",
    },
    "bn": {
        "last_quote": "এই শর্তগুলো আপনার আগের চূড়ান্ত দাম থেকে নেওয়া: {terms}",
        "no_terms": "কিন্তু এই চুক্তিতে আপনার কোনো চূড়ান্ত দাম আমার কাছে নেই, তাই উত্তরে পরিমাণ, দাম ও সময় নিজে বলুন",
        "need_terms": "ক্রেতা হ্যাঁ বলেছেন, কিন্তু আমার কাছে চূড়ান্ত শর্ত নেই। অনুগ্রহ করে পরিমাণ, দাম ও তৈরির সময় বলুন।",
    },
    "kn": {
        "last_quote": "ಈ ಷರತ್ತುಗಳು ನಿಮ್ಮ ಹಿಂದಿನ ಖಚಿತ ಬೆಲೆಯಿಂದ ತೆಗೆದುಕೊಂಡವು: {terms}",
        "no_terms": "ಆದರೆ ಈ ಒಪ್ಪಂದದಲ್ಲಿ ನಿಮ್ಮ ಖಚಿತ ಬೆಲೆ ನನ್ನ ಬಳಿ ಇಲ್ಲ, ಆದ್ದರಿಂದ ಉತ್ತರದಲ್ಲಿ ಪ್ರಮಾಣ, ಬೆಲೆ ಮತ್ತು ಸಮಯವನ್ನು ನೀವೇ ಹೇಳಿ",
        "need_terms": "ಖರೀದಿದಾರರು ಹೌದು ಎಂದಿದ್ದಾರೆ, ಆದರೆ ನನ್ನ ಬಳಿ ಖಚಿತ ಷರತ್ತುಗಳಿಲ್ಲ. ದಯವಿಟ್ಟು ಪ್ರಮಾಣ, ಬೆಲೆ ಮತ್ತು ತಯಾರಿ ಸಮಯ ಹೇಳಿ.",
    },
    "ml": {
        "last_quote": "ഈ വ്യവസ്ഥകൾ നിങ്ങളുടെ മുൻ ഉറപ്പായ വിലയിൽ നിന്നാണ്: {terms}",
        "no_terms": "പക്ഷേ ഈ ഇടപാടിൽ നിങ്ങളുടെ ഉറപ്പായ വില എന്റെ പക്കലില്ല, അതിനാൽ മറുപടിയിൽ അളവ്, വില, സമയം എന്നിവ നിങ്ങൾ തന്നെ പറയുക",
        "need_terms": "വാങ്ങുന്നയാൾ സമ്മതം പറഞ്ഞു, പക്ഷേ എന്റെ പക്കൽ ഉറപ്പായ വ്യവസ്ഥകളില്ല. ദയവായി അളവ്, വില, നിർമ്മാണ സമയം എന്നിവ പറയുക.",
    },
}

NEED_TERMS_EN = (
    "The buyer has said yes, but there are no confirmed terms on this deal. "
    "Please say the quantity, price and lead time."
)

# The price and everything that says what it MEANS (per piece or total): copied together, never separately.
PRICE_GROUP = ("price", "currency_symbol", "currency_spoken", "price_scope", "price_basis_cue", "price_basis_confirmed")

# The fields a bare "yes" borrows from the last confirmed quote (only where the buyer's own message has none).
CARRIED_FIELDS = ("product", "specs", "quantity", "timeline", "timeline_hindi") + PRICE_GROUP


def usable_last_quote(quote: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """The last confirmed quote, only if it really is a complete quote: it has a price in a known currency, its
    "per piece or total?" was answered, and it did not need a floor-price override that was never given."""
    if not isinstance(quote, dict):
        return None
    price = str(quote.get("price") or "")
    if price[:1] not in ("₹", "$"):
        return None
    if quote.get("needs_price_basis"):
        return None
    if (quote.get("floor_check") or {}).get("needs_confirm"):
        return None
    return quote
