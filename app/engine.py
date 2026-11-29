import json
import os
import re
from typing import Any, Dict, List, Optional
import httpx

WORD_NUMBERS = {
    "ek": "1", "one": "1",
    "do": "2", "two": "2",
    "teen": "3", "three": "3",
    "char": "4", "four": "4",
    "paanch": "5", "five": "5",
    "chhe": "6", "six": "6",
    "saat": "7", "seven": "7",
    "aath": "8", "eight": "8",
    "das": "10", "ten": "10",
    "pandrah": "15", "fifteen": "15",
    "bees": "20", "twenty": "20",
    "pachas": "50", "fifty": "50",
    "sau": "100", "hundred": "100",
}

PRODUCT_KEYWORDS = [
    "silk weave", "banarasi silk", "banarasi saree", "silk saree",
    "handloom saree", "cotton kurta", "brass lamp", "brassware",
    "pashmina shawl", "block print fabric", "handloom fabric",
    "carpet", "rug", "dupatta", "kurta", "saree", "silk", "cotton",
    "fabric", "brass", "shawl", "scarf", "cushion cover",
]


def _normalize_spoken_numbers(text: str) -> str:
    tokens = text.split()
    converted = []
    for tok in tokens:
        clean = re.sub(r"[^\w]", "", tok.lower())
        if clean in WORD_NUMBERS:
            converted.append(tok.lower().replace(clean, WORD_NUMBERS[clean]))
        else:
            converted.append(tok)
    return " ".join(converted)


def _extract_entities(transcript: str) -> Dict[str, Any]:
    norm = _normalize_spoken_numbers(transcript)
    lower = norm.lower()

    # Product detection
    product = "handcrafted order"
    for item in PRODUCT_KEYWORDS:
        if item in lower:
            product = item
            break

    # Quantity / MOQ detection
    qty_match = re.search(
        r"(?:minimum\s+order|moq|min\s+order|quantity|order)?\s*(\d+)\s*(pieces?|pcs?|units?|sarees?|meters?|metres?|sets?|kg)",
        lower,
    )
    quantity = f"{qty_match.group(1)} {qty_match.group(2)}" if qty_match else None

    # Price & currency detection
    price = None
    currency_symbol = "$"
    currency_spoken = "dollars"

    dollar_match = re.search(r"(?:\$\s*(\d+(?:\.\d+)?)|(\d+(?:\.\d+)?)\s*(?:dollars?|usd))", lower)
    rupee_match = re.search(r"(?:₹\s*(\d+(?:\.\d+)?)|rs\.?\s*(\d+(?:\.\d+)?)|(\d+(?:\.\d+)?)\s*(?:rupees?|rupaye|inr))", lower)

    if dollar_match:
        val = dollar_match.group(1) or dollar_match.group(2)
        price = f"${val}"
        currency_symbol = "$"
        currency_spoken = "dollars"
    elif rupee_match:
        val = rupee_match.group(1) or rupee_match.group(2) or rupee_match.group(3)
        price = f"₹{val}"
        currency_symbol = "₹"
        currency_spoken = "rupaye"

    # Lead time / delivery timeline detection
    time_match = re.search(r"(\d+)\s*(weeks?|days?|months?|hafte|hafta|din|mahine)", lower)
    timeline = None
    timeline_hindi = None
    if time_match:
        num = time_match.group(1)
        unit = time_match.group(2)
        if unit in ("hafte", "hafta", "week", "weeks"):
            timeline = f"{num} {'week' if num == '1' else 'weeks'}"
            timeline_hindi = f"{num} hafte"
        elif unit in ("din", "day", "days"):
            timeline = f"{num} {'day' if num == '1' else 'days'}"
            timeline_hindi = f"{num} din"
        else:
            timeline = f"{num} {'month' if num == '1' else 'months'}"
            timeline_hindi = f"{num} mahine"

    # Tone detection
    polite = any(w in lower for w in ["polite", "formal", "respect", "warm", "namaste", "please"])

    return {
        "product": product,
        "quantity": quantity,
        "price": price,
        "currency_symbol": currency_symbol,
        "currency_spoken": currency_spoken,
        "timeline": timeline,
        "timeline_hindi": timeline_hindi,
        "polite": polite,
    }


def _compose_from_entities(entities: Dict[str, Any], raw_transcript: str) -> Dict[str, Any]:
    product = entities["product"]
    quantity = entities["quantity"]
    price = entities["price"]
    timeline = entities["timeline"]
    timeline_hindi = entities["timeline_hindi"]
    polite = entities["polite"]

    greeting = (
        "Dear Sir/Madam,\n\nThank you very much for reaching out and showing interest in our craft."
        if polite
        else "Hello,\n\nThank you for your inquiry regarding our work."
    )

    lines = [greeting]
    details = []
    hindi_parts = []
    highlights: List[str] = []

    if product != "handcrafted order":
        details.append(f"Product: {product.title()}")
        hindi_parts.append(f"उत्पाद {product} है")

    if quantity:
        details.append(f"Minimum Order Quantity (MOQ): {quantity}")
        hindi_parts.append(f"न्यूनतम ऑर्डर {quantity} है")
        highlights.append(quantity)

    if price:
        details.append(f"Unit Price: {price} per piece")
        if price.startswith("$"):
            hindi_price = f"{price[1:]} डॉलर"
        elif price.startswith("₹"):
            hindi_price = f"{price[1:]} रुपये"
        else:
            hindi_price = price
        hindi_parts.append(f"कीमत {hindi_price} प्रति पीस है")
        highlights.append(price)

    if timeline:
        details.append(f"Estimated Production Time: {timeline}")
        hindi_time = (
            timeline_hindi.replace("hafte", "हफ्ते")
            .replace("din", "दिन")
            .replace("mahine", "महीने")
        )
        hindi_parts.append(f"तैयार होने में {hindi_time} लगेंगे")
        highlights.append(timeline)

    if details:
        lines.append("\nHere are the order details:")
        lines.extend([f"• {d}" for d in details])
    else:
        lines.append(f"\nRegarding your message: {raw_transcript.strip()}")

    closing = (
        "\nWe would be honoured to work with you. Please let us know if you would like to confirm the order or request samples.\n\nWarm regards"
        if polite
        else "\nPlease let us know how you would like to proceed or if you need any further details.\n\nBest regards"
    )
    lines.append(closing)

    english_draft = "\n".join(lines)

    if hindi_parts:
        joined = "। ".join(hindi_parts)
        hindi_summary = (
            f"मैंने आपके ग्राहक के लिए यह संदेश तैयार किया है: {joined}। "
            "क्या यह बिल्कुल सही है? भेजने के लिए 'हाँ, ठीक है' बोलें, या बदलाव बताएँ।"
        )
    else:
        hindi_summary = (
            "मैंने आपका संदेश इंग्लिश में तैयार कर दिया है। "
            "कृपया सुनकर जाँच लें और सही होने पर 'हाँ, ठीक है' बोलें।"
        )

    confidence_warning = None
    if not price or not quantity:
        missing = []
        if not quantity:
            missing.append("quantity")
        if not price:
            missing.append("price")
        confidence_warning = (
            f"Double-check needed: {' and '.join(missing)} not clearly detected. "
            "You can add it using 'Edit by Voice'."
        )

    return {
        "english_draft": english_draft,
        "hindi_readback": hindi_summary,
        "highlights": highlights,
        "entities": entities,
        "confidence_warning": confidence_warning,
        "mode": "local_fallback",
    }


async def _call_openai_llm(transcript: str, previous_draft: Optional[str] = None) -> Optional[Dict[str, Any]]:
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        return None

    system_prompt = (
        "You are Vyapar-Voice, an AI assistant for Indian artisans negotiating with global B2B buyers. "
        "Convert spoken Hindi/Hinglish/regional English into a polished, concise B2B English reply. "
        "Return ONLY valid JSON with keys: "
        "'english_draft' (string), "
        "'hindi_readback' (string in natural Devanagari Hindi script, never Romanized Hindi, that explicitly reads back "
        "the product, the minimum order quantity (MOQ), the price with its currency spoken as रुपये or डॉलर "
        "(number first, e.g. '10 डॉलर प्रति पीस'), and the delivery timeline, "
        "ending with a confirmation prompt such as \"क्या यह बिल्कुल सही है? भेजने के लिए 'हाँ, ठीक है' बोलें, या बदलाव बताएँ।\"), "
        "'highlights' (array of exact number/price/timeline strings from english_draft that the user must verify), "
        "'confidence_warning' (string or null)."
    )

    user_content = (
        f"Previous English draft:\n{previous_draft}\n\nUser voice edit instruction: {transcript}"
        if previous_draft
        else f"Artisan spoken input: {transcript}"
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
                        {"role": "user", "content": user_content},
                    ],
                    "temperature": 0.2,
                },
            )
            resp.raise_for_status()
            data = json.loads(resp.json()["choices"][0]["message"]["content"])
            data["mode"] = "openai_live"
            data["entities"] = _extract_entities(transcript)
            return data
    except Exception:
        return None


async def generate_b2b_draft(transcript: str) -> Dict[str, Any]:
    llm_result = await _call_openai_llm(transcript)
    if llm_result:
        return llm_result

    entities = _extract_entities(transcript)
    return _compose_from_entities(entities, transcript)


async def apply_voice_edit(
    edit_instruction: str,
    previous_entities: Dict[str, Any],
    previous_draft: str,
) -> Dict[str, Any]:
    llm_result = await _call_openai_llm(edit_instruction, previous_draft=previous_draft)
    if llm_result:
        return llm_result

    updated = dict(previous_entities)
    new_entities = _extract_entities(edit_instruction)

    for key in ("product", "quantity", "price", "timeline", "timeline_hindi"):
        if new_entities.get(key) and (key != "product" or new_entities[key] != "handcrafted order"):
            updated[key] = new_entities[key]

    if new_entities.get("polite"):
        updated["polite"] = True

    return _compose_from_entities(updated, edit_instruction)
