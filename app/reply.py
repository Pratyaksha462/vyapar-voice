"""The reply the BUYER receives, in the buyer's language, plus the English copy.

A Marathi buyer who does not read English should not be sent an English quote. The artisan speaks in
their own language; the reply is composed from the SAME structured facts (quantity, price, total, lead
time, dates) as the English draft and the spoken read-back, so the numbers cannot drift between the
three, and all three are verified.

Reply languages: English, Hindi, Marathi, Gujarati. "Same as buyer" (default) resolves from the language
the buyer wrote in. Roman-script buyers (Hinglish) get English: replying to someone who types Roman
letters in Devanagari would be less readable, and there are no Roman-script templates.
Unsupported languages fall back to English and say so.

All strings are pending native-speaker review (see CHANGES.md).
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

REPLY_LANGS = ("en", "hi", "mr", "gu", "kn")
REPLY_LANG_NAMES = {"en": "English", "hi": "Hindi", "mr": "Marathi", "gu": "Gujarati", "kn": "Kannada"}

REPLY_PACKS: Dict[str, Dict[str, Any]] = {
    "hi": {
        "greeting": {
            "default": "नमस्ते,\n\nहमारे काम में रुचि दिखाने के लिए धन्यवाद।",
            "polite": "आदरणीय महोदय/महोदया,\n\nहमारी कारीगरी में रुचि दिखाने के लिए आपका बहुत धन्यवाद।",
            "accept": "नमस्ते,\n\nपुष्टि के लिए धन्यवाद। हमें ये शर्तें स्वीकार हैं और हम आपका ऑर्डर आगे बढ़ाने के लिए तैयार हैं।",
            "counter": "नमस्ते,\n\nआपके प्रस्ताव के लिए धन्यवाद। हाथ की कारीगरी को देखते हुए, यह हमारा सबसे अच्छा प्रस्ताव है:",
            "payment": "नमस्ते,\n\nऑर्डर की पुष्टि और पता भेजने के लिए धन्यवाद। नीचे हमारा ऑर्डर सारांश है, हम बैंक/यूपीआई भुगतान विवरण साझा करने के लिए तैयार हैं:",
        },
        "details": "ऑर्डर का विवरण:",
        "no_details": "आपके संदेश के संबंध में: {text}",
        "product": "उत्पाद", "spec": "विशेषता", "qty": "मात्रा", "moq": "न्यूनतम ऑर्डर मात्रा",
        "unit_price": "प्रति पीस कीमत", "price": "कीमत", "tbc": "प्रति पीस या कुल: पुष्टि बाकी",
        "total_est": "अनुमानित कुल ऑर्डर कीमत", "total": "कुल ऑर्डर कीमत", "gst": "{sub} + {pct}% जीएसटी = {total}",
        "time": "अनुमानित निर्माण समय", "delivery_by": "डिलीवरी की तारीख", "date_tbc": "{label} (सही तारीख पक्की होनी बाकी)",
        "buyer_req": "आपकी मांगी गई डिलीवरी", "ready": "हमारी अनुमानित तैयारी की तारीख",
        "priority": "प्राथमिकता", "urgent": "ज़रूरी (जल्द से जल्द)", "upi": "यूपीआई आईडी", "gstin": "जीएसटीआईएन",
        "per_piece": "प्रति पीस",
        "closing": {
            "default": "\nकृपया बताइए कि आप आगे कैसे बढ़ना चाहेंगे या और कोई जानकारी चाहिए।",
            "polite": "\nहमें आपके साथ काम करके खुशी होगी। ऑर्डर पक्का करने या सैंपल के लिए बताइए।",
            "accept": "\nकृपया अपना शिपिंग विवरण भेज दें ताकि हम तुरंत काम शुरू कर सकें।",
            "counter": "\nकृपया बताइए कि ये संशोधित शर्तें आपको मंज़ूर हैं, ताकि हम काम शुरू कर सकें।",
            "payment": "\nभुगतान विवरण मिलने की पुष्टि करें ताकि हम आपका ऑर्डर आगे बढ़ा सकें।",
        },
        "regards": "सादर",
    },
    "mr": {
        "greeting": {
            "default": "नमस्कार,\n\nआमच्या कामात रस दाखवल्याबद्दल धन्यवाद.",
            "polite": "आदरणीय महोदय/महोदया,\n\nआमच्या कलेत रस दाखवल्याबद्दल आपले मनःपूर्वक आभार.",
            "accept": "नमस्कार,\n\nपुष्टीबद्दल धन्यवाद. आम्हाला या अटी मान्य आहेत आणि आम्ही तुमची ऑर्डर पुढे नेण्यास तयार आहोत.",
            "counter": "नमस्कार,\n\nतुमच्या प्रस्तावाबद्दल धन्यवाद. हाताच्या कारागिरीचा विचार करता, हा आमचा सर्वोत्तम प्रस्ताव आहे:",
            "payment": "नमस्कार,\n\nऑर्डरची पुष्टी आणि पत्ता पाठवल्याबद्दल धन्यवाद. खाली आमचा ऑर्डर सारांश आहे; आम्ही बँक/यूपीआय पेमेंट तपशील देण्यास तयार आहोत:",
        },
        "details": "ऑर्डरचा तपशील:",
        "no_details": "तुमच्या संदेशाबाबत: {text}",
        "product": "उत्पादन", "spec": "वैशिष्ट्य", "qty": "संख्या", "moq": "किमान ऑर्डर संख्या",
        "unit_price": "प्रति नग किंमत", "price": "किंमत", "tbc": "प्रति नग की एकूण: पुष्टी बाकी",
        "total_est": "अंदाजे एकूण ऑर्डर रक्कम", "total": "एकूण ऑर्डर रक्कम", "gst": "{sub} + {pct}% जीएसटी = {total}",
        "time": "अंदाजे उत्पादन वेळ", "delivery_by": "डिलिव्हरीची तारीख", "date_tbc": "{label} (नेमकी तारीख ठरायची आहे)",
        "buyer_req": "तुम्ही मागितलेली डिलिव्हरी", "ready": "आमची अंदाजे तयारीची तारीख",
        "priority": "प्राधान्य", "urgent": "तातडीचे (लवकरात लवकर)", "upi": "यूपीआय आयडी", "gstin": "जीएसटीआयएन",
        "per_piece": "प्रति नग",
        "closing": {
            "default": "\nकृपया पुढे कसे जायचे ते कळवा किंवा आणखी माहिती हवी असल्यास सांगा.",
            "polite": "\nतुमच्यासोबत काम करायला आम्हाला आनंद होईल. ऑर्डर पक्की करण्यासाठी किंवा नमुन्यासाठी कळवा.",
            "accept": "\nकृपया तुमचा शिपिंग तपशील पाठवा, म्हणजे आम्ही लगेच काम सुरू करू शकू.",
            "counter": "\nकृपया या सुधारित अटी तुम्हाला मान्य आहेत का ते कळवा, म्हणजे आम्ही काम सुरू करू.",
            "payment": "\nपेमेंट तपशील मिळाल्याची पुष्टी करा, म्हणजे आम्ही तुमची ऑर्डर पुढे नेऊ.",
        },
        "regards": "शुभेच्छांसह",
    },
    "gu": {
        "greeting": {
            "default": "નમસ્તે,\n\nઅમારા કામમાં રસ દાખવવા બદલ આભાર.",
            "polite": "માનનીય સાહેબ/મેડમ,\n\nઅમારી કારીગરીમાં રસ દાખવવા બદલ આપનો ખૂબ આભાર.",
            "accept": "નમસ્તે,\n\nપુષ્ટિ બદલ આભાર. અમને આ શરતો મંજૂર છે અને અમે તમારો ઓર્ડર આગળ વધારવા તૈયાર છીએ.",
            "counter": "નમસ્તે,\n\nતમારા પ્રસ્તાવ બદલ આભાર. હાથની કારીગરીને ધ્યાનમાં લેતાં, આ અમારો શ્રેષ્ઠ પ્રસ્તાવ છે:",
            "payment": "નમસ્તે,\n\nઓર્ડરની પુષ્ટિ અને સરનામું મોકલવા બદલ આભાર. નીચે અમારો ઓર્ડર સારાંશ છે; અમે બેંક/યુપીઆઈ ચુકવણી વિગતો આપવા તૈયાર છીએ:",
        },
        "details": "ઓર્ડરની વિગતો:",
        "no_details": "તમારા સંદેશ વિશે: {text}",
        "product": "ઉત્પાદન", "spec": "વિશેષતા", "qty": "જથ્થો", "moq": "ઓછામાં ઓછો ઓર્ડર જથ્થો",
        "unit_price": "પ્રતિ પીસ ભાવ", "price": "ભાવ", "tbc": "પ્રતિ પીસ કે કુલ: પુષ્ટિ બાકી",
        "total_est": "અંદાજિત કુલ ઓર્ડર કિંમત", "total": "કુલ ઓર્ડર કિંમત", "gst": "{sub} + {pct}% જીએસટી = {total}",
        "time": "અંદાજિત ઉત્પાદન સમય", "delivery_by": "ડિલિવરીની તારીખ", "date_tbc": "{label} (ચોક્કસ તારીખ નક્કી થવાની બાકી)",
        "buyer_req": "તમે માંગેલી ડિલિવરી", "ready": "અમારી અંદાજિત તૈયારીની તારીખ",
        "priority": "પ્રાથમિકતા", "urgent": "તાત્કાલિક (જલ્દીથી જલ્દી)", "upi": "યુપીઆઈ આઈડી", "gstin": "જીએસટીઆઈએન",
        "per_piece": "પ્રતિ પીસ",
        "closing": {
            "default": "\nકૃપા કરીને જણાવો કે આપ કેવી રીતે આગળ વધવા માંગો છો અથવા વધુ માહિતી જોઈએ તો કહો.",
            "polite": "\nઅમને તમારી સાથે કામ કરવાની ખુશી થશે. ઓર્ડર પાક્કો કરવા કે નમૂના માટે જણાવો.",
            "accept": "\nકૃપા કરીને તમારી શિપિંગ વિગતો મોકલો જેથી અમે તરત કામ શરૂ કરી શકીએ.",
            "counter": "\nકૃપા કરીને જણાવો કે આ સુધારેલી શરતો તમને મંજૂર છે કે નહીં, જેથી અમે કામ શરૂ કરીએ.",
            "payment": "\nચુકવણીની વિગતો મળ્યાની પુષ્ટિ કરો જેથી અમે તમારો ઓર્ડર આગળ વધારી શકીએ.",
        },
        "regards": "સાદર",
    },
    "kn": {
        "greeting": {
            "default": "ನಮಸ್ಕಾರ,\n\nನಮ್ಮ ಕೆಲಸದಲ್ಲಿ ಆಸಕ್ತಿ ತೋರಿಸಿದ್ದಕ್ಕಾಗಿ ಧನ್ಯವಾದಗಳು.",
            "polite": "ಮಾನ್ಯರೇ,\n\nನಮ್ಮ ಕರಕುಶಲ ಕೆಲಸದಲ್ಲಿ ಆಸಕ್ತಿ ತೋರಿಸಿದ್ದಕ್ಕಾಗಿ ಹೃತ್ಪೂರ್ವಕ ಧನ್ಯವಾದಗಳು.",
            "accept": "ನಮಸ್ಕಾರ,\n\nದೃಢೀಕರಣಕ್ಕಾಗಿ ಧನ್ಯವಾದಗಳು. ನಮಗೆ ಈ ನಿಯಮಗಳು ಸಮ್ಮತವಾಗಿದ್ದು, ನಿಮ್ಮ ಆರ್ಡರ್ ಅನ್ನು ಮುಂದುವರಿಸಲು ಸಿದ್ಧರಾಗಿದ್ದೇವೆ.",
            "counter": "ನಮಸ್ಕಾರ,\n\nನಿಮ್ಮ ಪ್ರಸ್ತಾವಕ್ಕೆ ಧನ್ಯವಾದಗಳು. ಕೈಕೆಲಸದ ಗುಣಮಟ್ಟವನ್ನು ಗಮನದಲ್ಲಿಟ್ಟುಕೊಂಡು, ಇದು ನಮ್ಮ ಉತ್ತಮ ಪ್ರಸ್ತಾವವಾಗಿದೆ:",
            "payment": "ನಮಸ್ಕಾರ,\n\nಆರ್ಡರ್ ದೃಢೀಕರಣ ಮತ್ತು ವಿಳಾಸ ಕಳುಹಿಸಿದ್ದಕ್ಕಾಗಿ ಧನ್ಯವಾದಗಳು. ಕೆಳಗೆ ನಮ್ಮ ಆರ್ಡರ್ ವಿವರವಿದೆ; ಬ್ಯಾಂಕ್ ಅಥವಾ ಯುಪಿಐ ಪಾವತಿ ವಿವರಗಳನ್ನು ಹಂಚಿಕೊಳ್ಳಲು ಸಿದ್ಧರಾಗಿದ್ದೇವೆ:",
        },
        "details": "ಆರ್ಡರ್ ವಿವರಗಳು:",
        "no_details": "ನಿಮ್ಮ ಸಂದೇಶದ ಕುರಿತು: {text}",
        "product": "ಉತ್ಪನ್ನ", "spec": "ವಿಶೇಷತೆ", "qty": "ಪ್ರಮಾಣ", "moq": "ಕನಿಷ್ಠ ಆರ್ಡರ್ ಪ್ರಮಾಣ",
        "unit_price": "ಪ್ರತಿ ಪೀಸ್ ಬೆಲೆ", "price": "ಬೆಲೆ", "tbc": "ಪ್ರತಿ ಪೀಸ್ ಅಥವಾ ಒಟ್ಟು: ದೃಢೀಕರಣ ಬಾಕಿ",
        "total_est": "ಅಂದಾಜು ಒಟ್ಟು ಆರ್ಡರ್ ಮೊತ್ತ", "total": "ಒಟ್ಟು ಆರ್ಡರ್ ಮೊತ್ತ", "gst": "{sub} + {pct}% ಜಿಎಸ್‌ಟಿ = {total}",
        "time": "ಅಂದಾಜು ತಯಾರಿಕೆ ಸಮಯ", "delivery_by": "ಡೆಲಿವರಿ ದಿನಾಂಕ", "date_tbc": "{label} (ನಿಖರ ದಿನಾಂಕ ದೃಢೀಕರಣ ಬಾಕಿ)",
        "buyer_req": "ನೀವು ಕೇಳಿದ ಡೆಲಿವರಿ", "ready": "ನಮ್ಮ ಅಂದಾಜು ಸಿದ್ಧತೆ ದಿನಾಂಕ",
        "priority": "ಆದ್ಯತೆ", "urgent": "ತುರ್ತು (ಶೀಘ್ರವಾಗಿ)", "upi": "ಯುಪಿಐ ಐಡಿ", "gstin": "ಜಿಎಸ್‌ಟಿಐಎನ್",
        "per_piece": "ಪ್ರತಿ ಪೀಸ್",
        "closing": {
            "default": "\nಮುಂದೆ ಹೇಗೆ ಮುಂದುವರಿಯಬೇಕು ಅಥವಾ ಬೇರೆ ಮಾಹಿತಿ ಬೇಕಿದ್ದರೆ ದಯವಿಟ್ಟು ತಿಳಿಸಿ.",
            "polite": "\nನಿಮ್ಮೊಂದಿಗೆ ಕೆಲಸ ಮಾಡಲು ನಮಗೆ ಸಂತೋಷವಾಗುತ್ತದೆ. ಆರ್ಡರ್ ಪಕ್ಕಾ ಮಾಡಲು ಅಥವಾ ಸ್ಯಾಂಪಲ್ ಬೇಕಿದ್ದರೆ ತಿಳಿಸಿ.",
            "accept": "\nದಯವಿಟ್ಟು ನಿಮ್ಮ ಶಿಪ್ಪಿಂಗ್ ವಿವರಗಳನ್ನು ಕಳುಹಿಸಿ, ನಾವು ತಕ್ಷಣ ಕೆಲಸ ಪ್ರಾರಂಭಿಸಬಹುದು.",
            "counter": "\nಈ ಪರಿಷ್ಕೃತ ನಿಯಮಗಳು ನಿಮಗೆ ಸಮ್ಮತವಾಗಿದ್ದರೆ ತಿಳಿಸಿ, ನಾವು ಕೆಲಸ ಪ್ರಾರಂಭಿಸುತ್ತೇವೆ.",
            "payment": "\nಪಾವತಿ ವಿವರಗಳು ತಲುಪಿದ ಬಗ್ಗೆ ದೃಢಪಡಿಸಿ, ಇದರಿಂದ ನಾವು ನಿಮ್ಮ ಆರ್ಡರ್ ಮುಂದುವರಿಸಬಹುದು.",
        },
        "regards": "ಧನ್ಯವಾದಗಳೊಂದಿಗೆ",
    },
}


def resolve_reply_lang(requested: Optional[str], entities: Optional[Dict[str, Any]]) -> Tuple[str, Optional[str]]:
    """(language code, note) for the buyer reply.

    requested: "buyer" / None / "" = same as buyer, or "en" | "hi" | "mr" | "gu" | "hr".
    The note is set when the choice was not simply honoured (so the UI can say why).
    """
    req = (requested or "buyer").strip().lower()
    if req in ("", "buyer", "same", "auto"):
        ent = entities or {}
        tag, code = ent.get("buyer_lang"), ent.get("buyer_lang_code")
        if not code or code == "en":
            return "en", None
        if tag == "hi-latn":
            return "en", "The buyer writes Hindi in Roman letters, so the reply is in English (no Roman-script template)."
        if code in REPLY_LANGS:
            return code, None
        name = {"ta": "Tamil", "te": "Telugu", "bn": "Bengali", "kn": "Kannada", "ml": "Malayalam"}.get(code, "this language")
        return "en", f"The buyer wrote in {name}; there is no reply template for it yet, so the reply is in English."
    if req == "hr":
        return "hi", None
    return (req, None) if req in REPLY_LANGS else ("en", None)


def compose_reply(
    entities: Dict[str, Any],
    lang: str,
    shop_profile: Optional[Dict[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    """Compose the buyer reply in `lang` (hi | mr | gu). Returns {"text", "highlights", "ignore"} or None for English.

    `ignore` lists the lines that carry the BUYER's dates / app-estimated dates, which verification must not
    mistake for terms the artisan spoke.
    """
    if lang not in REPLY_PACKS:
        return None
    # Imported here: engine owns the number/date localisers, and this module is imported by main only.
    from app.deadlines import assess_delivery, format_date_local
    from app.engine import (
        DEFAULT_PRODUCT,
        LANG_PACKS,
        _localize_price,
        _localize_quantity,
        _localize_timeline,
        _with_defaults,
        _price_basis_pending,
        compute_order_total,
        timeline_to_days,
    )

    e = _with_defaults(entities)
    t = REPLY_PACKS[lang]
    pack = LANG_PACKS[lang]
    profile = shop_profile or {}
    gst = float(profile.get("gst_percent") or 0.0)

    pending = _price_basis_pending(e)
    is_total = e.get("price_scope") == "total" and not pending
    order_total = None if pending else compute_order_total(
        e["quantity"], e["price"], gst_percent=gst, price_scope="total" if is_total else "unit"
    )

    stance = e.get("stance")
    tone = stance if stance in ("accept", "counter", "payment_details") else ("polite" if e.get("polite") else "default")
    tone = "payment" if tone == "payment_details" else tone

    lines: List[str] = [t["greeting"][tone], "", t["details"]]
    highlights: List[str] = []
    ignore: List[str] = []

    def add(label: str, value: str, highlight: Optional[str] = None, bullet: bool = True) -> str:
        line = f"{label}: {value}"
        lines.append(f"• {line}" if bullet else line)
        if highlight:
            highlights.append(highlight)
        return line

    n_before = len(lines)
    if e["product"] != DEFAULT_PRODUCT:
        add(t["product"], pack["products"].get(e["product"], e["product"]))
    if e["specs"]:
        add(t["spec"], ", ".join(pack["specs"].get(s, s) for s in e["specs"]))
    if e["quantity"]:
        qty = _localize_quantity(e["quantity"], pack)
        add(t["moq"] if e.get("is_moq") else t["qty"], qty, qty)
    if e["price"]:
        price = _localize_price(e["price"], pack)
        if pending:
            add(t["price"], f"{price} ({t['tbc']})", price)
        elif not is_total:
            add(t["unit_price"], price, price)
    if order_total:
        total_txt = _localize_price(order_total["plain_total"], pack)
        label = t["total"] if is_total else t["total_est"]
        if order_total["gst_percent"] > 0:
            sub_val = float(order_total["subtotal"])
            sub = _localize_price(f"{order_total['currency_symbol']}{int(sub_val) if sub_val.is_integer() else f'{sub_val:g}'}", pack)
            add(label, t["gst"].format(sub=sub, pct=f"{order_total['gst_percent']:g}", total=total_txt), total_txt)
        else:
            add(label, total_txt, total_txt)
    if e["timeline"]:
        tl = _localize_timeline(e["timeline"], pack)
        add(t["time"], tl, tl)
    if e.get("deadline_kind") and e.get("deadline_iso"):
        date_txt = format_date_local(e["deadline_iso"], lang)
        add(t["delivery_by"], date_txt, date_txt)

    # The buyer's own deadline and our estimate, so the reply addresses it. Verification ignores these lines.
    need = e.get("buyer_need")
    check = assess_delivery(need, timeline_to_days(e.get("timeline")), e.get("deadline_iso")) if need else None
    if need and need.get("iso"):
        txt = format_date_local(need["iso"], lang)
        ignore.append(add(t["buyer_req"], txt, txt))
        if check and check.get("basis") == "lead_time" and check.get("ready_iso"):
            ready = format_date_local(check["ready_iso"], lang)
            ignore.append(add(t["ready"], ready, ready))
    if e.get("urgent"):
        add(t["priority"], t["urgent"])
    if tone == "payment":
        if profile.get("upi_id"):
            add(t["upi"], profile["upi_id"])
        if profile.get("gstin"):
            add(t["gstin"], profile["gstin"])
    if len(lines) == n_before:  # nothing to list: drop the empty "order details:" header
        del lines[-2:]

    name = (profile.get("shop_name") or "").strip()
    city = (profile.get("city") or "").strip()
    sign = f"\n{name}{f' ({city})' if city else ''}" if name else ""
    lines.append(t["closing"][tone])
    lines.append("")
    lines.append(f"{t['regards']}{sign}")
    return {"text": "\n".join(lines), "highlights": list(dict.fromkeys(highlights)), "ignore": ignore}
