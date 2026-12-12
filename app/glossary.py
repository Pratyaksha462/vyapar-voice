"""Trade vocabulary for speech recognition.

`GET /api/glossary` returns the Indian craft and B2B trade words (kodi, darjan, zari, Banarasi, MOQ ...) that a speech
service often gets wrong. It is not tied to any one provider: pass the list to whichever speech-to-text service is plugged
in (as custom vocabulary, keywords or a prompt) to bias it towards these words.
"""

from typing import Any, Dict, List

from app.engine import PRODUCT_KEYWORDS, TRADE_GLOSSARY

EXTRA_TERMS = [
    "kodi", "darjan", "peti", "gaj", "thaan", "zari", "tana bana", "Banarasi", "MOQ", "rupees", "hazaar", "lakh", "crore",
    "Vyapar-Voice",
]


def get_trade_glossary_terms() -> Dict[str, Any]:
    """Craft and trade vocabulary, de-duplicated (case-insensitive), in a stable order."""
    combined: List[str] = []
    seen = set()
    for term in list(TRADE_GLOSSARY.keys()) + list(PRODUCT_KEYWORDS) + EXTRA_TERMS:
        clean = str(term).strip()
        key = clean.lower()
        if clean and key not in seen:
            seen.add(key)
            combined.append(clean)
    return {"terms": combined, "count": len(combined)}
