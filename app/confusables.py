"""Confusable-number forced-choice helpers for noisy room disambiguation.

Uses app/confusables_data.json (English teen/ty 13/30..19/90 twins and
Hindi/Marathi/Haryanvi/Gujarati Indic number twins — Indic table marked
'needs native review' in CHANGES.md).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

_DATA_PATH = Path(__file__).resolve().parent / "confusables_data.json"
_DATA: Dict[str, Any] = json.loads(_DATA_PATH.read_text(encoding="utf-8"))

_TWIN_PAIR_MAP: Dict[int, int] = {}
_EN_WORD_MAP: Dict[int, str] = {}
for _pair in _DATA["english_twins"]:
    _low = int(_pair["low"])
    _high = int(_pair["high"])
    _TWIN_PAIR_MAP[_low] = _high
    _TWIN_PAIR_MAP[_high] = _low
    _EN_WORD_MAP[_low] = str(_pair["low_words"][0])
    _EN_WORD_MAP[_high] = str(_pair["high_words"][0])

_INDIC_WORDS_BY_LANG: Dict[str, Dict[int, str]] = {}
for _lang_code, _pairs in _DATA["indic_twins"].items():
    if _lang_code.startswith("_"):
        continue
    _word_map: Dict[int, str] = {}
    for _pair in _pairs:
        _word_map[int(_pair["low"])] = str(_pair["low_word"])
        _word_map[int(_pair["high"])] = str(_pair["high_word"])
    _INDIC_WORDS_BY_LANG[_lang_code] = _word_map

_QUESTION_TEMPLATES: Dict[str, Any] = _DATA["question_templates"]

# Priority strictly: unit_price -> quantity -> lead_time -> order_total
_TERM_PRIORITY = ("unit_price", "quantity", "lead_time", "order_total")


def get_twin(number: Any) -> Optional[int]:
    """Return the exact confusable twin for teen/ty numbers (13/30..19/90), else None."""
    if number is None or isinstance(number, bool):
        return None
    try:
        val = float(number)
    except (TypeError, ValueError):
        return None
    if not val.is_integer():
        return None
    return _TWIN_PAIR_MAP.get(int(val))


def _extract_leading_number(raw: Any) -> Optional[int]:
    if raw is None:
        return None
    cleaned = re.sub(r"(?<=\d),(?=\d)", "", str(raw).strip())
    m = re.search(r"(\d+(?:\.\d+)?)", cleaned)
    if not m:
        return None
    val = float(m.group(1))
    return int(val) if val.is_integer() else None


def build_forced_choice_question(term: str, heard_value: int, twin_value: int, lang: str = "hi") -> str:
    """Build bilingual spoken disambiguation question in hi/mr/hr/gu + English clarity."""
    norm_lang = lang if lang in _QUESTION_TEMPLATES else "hi"
    tpl = _QUESTION_TEMPLATES[norm_lang]
    term_label = tpl["terms"].get(term, tpl["terms"]["quantity"])
    or_word = tpl["or_word"]

    indic_map = _INDIC_WORDS_BY_LANG.get(norm_lang, _INDIC_WORDS_BY_LANG["hi"])
    heard_indic = indic_map.get(heard_value, str(heard_value))
    twin_indic = indic_map.get(twin_value, str(twin_value))
    heard_en = _EN_WORD_MAP.get(heard_value, str(heard_value)).capitalize()
    twin_en = _EN_WORD_MAP.get(twin_value, str(twin_value))

    return f"{term_label}: {heard_indic} {or_word} {twin_indic}? {heard_en} or {twin_en}?"


def find_confirm_choices(
    result: Dict[str, Any],
    lang: str = "hi",
    *,
    careful_mode: bool = True,
    resolved_terms: Optional[List[str]] = None,
    ask_price_basis: bool = False,
    ask_floor_guard: bool = False,
    ask_sanity: bool = False,
) -> List[Dict[str, Any]]:
    """Return at most ONE forced-choice item: a confusable-number twin (careful mode) first, then, when
    `ask_price_basis` is on and the engine could not tell, "per piece or total?", then, when
    `ask_floor_guard` is on and the price is under the artisan's floor, "sell below your floor?"."""
    if not result or result.get("needs_clarification"):
        return []
    entities = result.get("entities") or {}
    if ask_sanity and (entities.get("sanity_check") or {}).get("needs_confirm"):
        from app.sanity import build_choice  # numbers that do not add up come before anything else

        choice = build_choice(entities, lang)
        return [choice] if choice else []
    twin_choice = _find_twin_choice(result, lang, careful_mode, resolved_terms)
    if twin_choice:
        return twin_choice
    if ask_price_basis and entities.get("needs_price_basis"):
        from app.engine import build_price_basis_choice  # lazy: engine does not import this module

        choice = build_price_basis_choice(entities, lang)
        return [choice] if choice else []
    if ask_floor_guard and (entities.get("floor_check") or {}).get("needs_confirm"):
        from app.engine import build_floor_choice  # lazy: engine does not import this module

        choice = build_floor_choice(entities, lang)
        return [choice] if choice else []
    return []


def _find_twin_choice(
    result: Dict[str, Any], lang: str, careful_mode: bool, resolved_terms: Optional[List[str]]
) -> List[Dict[str, Any]]:
    if not careful_mode:
        return []
    resolved = set(resolved_terms or [])
    entities = result.get("entities") or {}
    order_total = result.get("order_total") or {}

    is_lot_total = entities.get("price_scope") == "total"
    candidates: List[Tuple[str, Optional[int]]] = [
        ("order_total" if is_lot_total else "unit_price", _extract_leading_number(entities.get("price"))),
        ("quantity", _extract_leading_number(entities.get("quantity"))),
        ("lead_time", _extract_leading_number(entities.get("timeline"))),
        ("order_total", _extract_leading_number(order_total.get("grand_total") if "grand_total" in order_total else order_total.get("total"))),
    ]

    for term, num in candidates:
        if term in resolved or num is None:
            continue
        twin = get_twin(num)
        if twin is not None:
            return [
                {
                    "term": term,
                    "heard_value": num,
                    "twin_value": twin,
                    "spoken_question": build_forced_choice_question(term, num, twin, lang=lang),
                }
            ]
    return []


def apply_chosen_term(
    entities: Dict[str, Any], chosen_term: str, chosen_value: int = 0, chosen_option: Optional[str] = None
) -> Dict[str, Any]:
    """Return a copy of entities with chosen_term updated cleanly to chosen_value (or chosen_option)."""
    updated = dict(entities or {})
    val_str = str(int(chosen_value or 0))

    if chosen_term == "sanity":
        from app.sanity import apply_answer

        return apply_answer(updated, chosen_option)
    if chosen_term == "floor_guard":
        # Only an explicit "yes, sell at this price" confirms; "edit" leaves the question open.
        if str(chosen_option or "").lower() == "override":
            fc = updated.get("floor_check") or {}
            if fc.get("price") is not None:
                updated["floor_confirmed_price"] = fc["price"]
    elif chosen_term == "price_basis":
        option = "total" if str(chosen_option or "").lower() == "total" else "unit"
        updated["price_scope"] = "total" if option == "total" else "unit"
        updated["price_basis_cue"] = option
        updated["price_basis_confirmed"] = True
        updated["needs_price_basis"] = False
    elif chosen_term == "quantity":
        raw_qty = str(updated.get("quantity") or "").strip()
        m = re.match(r"^\d+(?:\.\d+)?\s*(.+)$", raw_qty)
        unit = m.group(1) if m else ("piece" if chosen_value == 1 else "pieces")
        updated["quantity"] = f"{val_str} {unit}"
    elif chosen_term == "unit_price":
        sym = str(updated.get("currency_symbol") or "₹").strip() or "₹"
        updated["price"] = f"{sym}{val_str}"
    elif chosen_term == "lead_time":
        raw_t = str(updated.get("timeline") or "").strip()
        if "week" in raw_t.lower():
            unit = "week" if chosen_value == 1 else "weeks"
            updated["timeline_hindi"] = f"{val_str} hafte"
        elif "month" in raw_t.lower():
            unit = "month" if chosen_value == 1 else "months"
            updated["timeline_hindi"] = f"{val_str} mahine"
        else:
            unit = "day" if chosen_value == 1 else "days"
            updated["timeline_hindi"] = f"{val_str} din"
        updated["timeline"] = f"{val_str} {unit}"

    return updated


def canonical_terms_text(entities: Dict[str, Any]) -> str:
    """Build canonical text for 3-way verification after forced-choice resolution."""
    parts: List[str] = []
    prod = str((entities or {}).get("product") or "").strip()
    if prod and prod != "handcrafted order":
        parts.append(prod)
    if (entities or {}).get("is_moq"):
        parts.append("minimum order")
    if (entities or {}).get("quantity"):
        parts.append(str(entities["quantity"]))
    if (entities or {}).get("price"):
        parts.append(str(entities["price"]))
    if (entities or {}).get("timeline"):
        parts.append(str(entities["timeline"]))
    if (entities or {}).get("deadline_iso") and (entities or {}).get("deadline_label"):
        parts.append(f"by {entities['deadline_label']}")
    return " ".join(parts).strip()
