"""Canonical voice-confirmation receipt hashing and timestamp helpers."""

from __future__ import annotations

import hashlib
import html
import json
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

IST_TZ = timezone(timedelta(hours=5, minutes=30))


def utc_and_ist_timestamps(dt_utc: Optional[datetime] = None) -> Dict[str, str]:
    """Return ISO-8601 UTC and IST timestamps plus 'HH:MM IST' display string."""
    now_utc = (dt_utc or datetime.now(timezone.utc)).astimezone(timezone.utc)
    now_ist = now_utc.astimezone(IST_TZ)
    return {
        "utc": now_utc.isoformat(),
        "ist": now_ist.isoformat(),
        "ist_hhmm": now_ist.strftime("%H:%M IST"),
    }


def format_ist_hhmm(ist_iso: str, fallback_utc_iso: str = "") -> str:
    """Format an ISO timestamp into 'HH:MM IST'."""
    for raw in (ist_iso, fallback_utc_iso):
        s = (raw or "").strip()
        if not s:
            continue
        try:
            dt = datetime.fromisoformat(s)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(IST_TZ).strftime("%H:%M IST")
        except ValueError:
            continue
    return utc_and_ist_timestamps()["ist_hhmm"]


def hash_device_id(device_id: str) -> str:
    """One-way SHA-256 digest of X-Device-Id (never stores/exposes raw device ID)."""
    return hashlib.sha256((device_id or "").encode("utf-8")).hexdigest()


def _norm_price(price: Any) -> str:
    if price is None or price == "":
        return ""
    try:
        val = float(price)
        return str(int(val)) if val.is_integer() else f"{val:g}"
    except (TypeError, ValueError):
        return str(price).strip()


def canonical_order_terms(
    *,
    product: str,
    quantity: str,
    price: Any,
    currency: str,
    lead_time: str,
    total: str,
    delivery_by: str = "",
) -> Dict[str, str]:
    """Build canonical key-sorted terms payload for SHA-256 receipt fingerprinting.

    `delivery_by` (the agreed delivery date) is only part of the payload when present, so
    fingerprints of orders confirmed before delivery dates existed stay valid.
    """
    terms = {
        "currency": str(currency or "").strip().upper(),
        "lead_time": str(lead_time or "").strip(),
        "price": _norm_price(price),
        "product": str(product or "").strip(),
        "quantity": str(quantity or "").strip(),
        "total": str(total or "").strip(),
    }
    if str(delivery_by or "").strip():
        terms["delivery_by"] = str(delivery_by).strip()
    return terms


def compute_terms_fingerprint(terms: Dict[str, Any]) -> str:
    """Deterministic SHA-256 hex digest of canonical JSON terms."""
    canonical = json.dumps(terms, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def compute_receipt_ref(order_id: str, terms_fingerprint: str) -> str:
    """Short 8-char hex receipt reference bound to order_id + terms_fingerprint."""
    seed = f"{order_id}:{terms_fingerprint}".encode("utf-8")
    return hashlib.sha256(seed).hexdigest()[:8]


def verify_order_fingerprint(row: Dict[str, Any]) -> Dict[str, Any]:
    """Recompute canonical terms fingerprint from an orders row and compare to stored hash."""
    recomputed_terms = canonical_order_terms(
        product=str(row.get("product") or ""),
        quantity=str(row.get("quantity") or ""),
        price=row.get("unit_price"),
        currency=str(row.get("currency") or ""),
        lead_time=str(row.get("lead_time") or ""),
        total=str(row.get("formatted_total") or ""),
        delivery_by=str(row.get("delivery_by") or ""),
    )
    recomputed_fp = compute_terms_fingerprint(recomputed_terms)
    stored_fp = str(row.get("terms_fingerprint") or "")
    matches = bool(stored_fp) and (stored_fp == recomputed_fp)
    return {
        "order_id": str(row.get("order_id") or ""),
        "matches": matches,
        "verified": matches,
        "receipt_ref": str(row.get("receipt_ref") or ""),
        "stored_fingerprint": stored_fp,
        "recomputed_fingerprint": recomputed_fp,
        "confirmed_at_utc": str(row.get("confirmed_at_utc") or row.get("created_at") or ""),
        "confirmed_at_ist": str(row.get("confirmed_at_ist") or ""),
        "engine_used": str(row.get("engine_used") or ""),
        "device_id_hash": str(row.get("device_id_hash") or ""),
        "terms": recomputed_terms,
    }


def render_receipt_stamp_and_box(row_dict: Dict[str, Any], verify_res: Dict[str, Any]) -> Dict[str, str]:
    """Return HTML-escaped receipt stamp text and metadata block for /order/{id}."""
    esc = html.escape
    created_raw = str(row_dict.get("confirmed_at_utc") or row_dict.get("created_at") or "")
    hhmm_ist = format_ist_hhmm(str(row_dict.get("confirmed_at_ist") or ""), created_raw)
    receipt_ref = str(row_dict.get("receipt_ref") or str(row_dict.get("order_id") or "")[:8])
    stored_fp = str(row_dict.get("terms_fingerprint") or "")
    short_fp = stored_fp[:12] + "…" if len(stored_fp) > 12 else stored_fp
    conf_transcript = str(row_dict.get("confirmation_transcript") or "").strip() or "Confirmed by artisan"
    engine_used = str(row_dict.get("engine_used") or "Artisan Desk").strip()
    dev_hash = str(row_dict.get("device_id_hash") or "").strip()

    simulated = engine_used.upper().startswith("SIMULATED")
    if simulated:
        # A sample artisan's scripted reply: say so, never "confirmed by the artisan by voice".
        stamp_text = (
            f"SIMULATED · a sample artisan's scripted reply (demo data), not a real voice confirmation · "
            f"receipt ref {receipt_ref} · terms fingerprint {short_fp}"
        )
    else:
        stamp_text = (
            f"✓ Terms confirmed by the artisan by voice · Voice-confirmed by the artisan at {hhmm_ist} · "
            f"receipt ref {receipt_ref} · terms fingerprint {short_fp}"
        )
    integrity_label = "Fingerprint Verified ✓" if verify_res.get("matches") else "⚠️ Terms Modified After Confirmation"
    box_title = "SIMULATED Receipt (demo data, not a voice confirmation)" if simulated else "Voice Confirmation Receipt"
    box_html = (
        f'<div class="receipt-box">\n'
        f'      <strong>{esc(box_title)} ({esc(integrity_label)})</strong><br />\n'
        f'      <strong>Confirmed at (UTC / IST):</strong> {esc(created_raw)} / {esc(str(row_dict.get("confirmed_at_ist") or hhmm_ist))}<br />\n'
        f'      <strong>Engine Used:</strong> {esc(engine_used)} · <strong>Device Hash:</strong> <code>{esc(dev_hash[:16])}</code><br />\n'
        f'      <strong>Confirmation Transcript:</strong> &ldquo;{esc(conf_transcript)}&rdquo;<br />\n'
        f'      <strong>Terms SHA-256:</strong> <code>{esc(stored_fp)}</code>\n'
        f"    </div>"
    )
    return {
        "stamp_html": f'<div class="stamp">{esc(stamp_text)}</div>',
        "box_html": box_html,
    }
