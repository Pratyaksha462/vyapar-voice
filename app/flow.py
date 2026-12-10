"""Wispr Flow client-side token broker and trade glossary helper.

Exposes:
- generate_client_token(): exchanges the org-level WISPR_FLOW_API_KEY
  (Bearer fl-...) for a short-lived client JWT via /generate_access_token.
  The org key never leaves the backend and is never logged or echoed.
- get_trade_glossary_terms(): returns Indian craft & B2B trade vocabulary
  for Flow's context.dictionary_context.
"""

import hmac
import os
import secrets
import threading
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import httpx

from app.engine import PRODUCT_KEYWORDS, TRADE_GLOSSARY

DEFAULT_WISPR_FLOW_BASE = "https://platform-api.wisprflow.ai/api/v1/dash"
TOKEN_DURATION_SECS = 300
TOKEN_TIMEOUT_SECS = 3.0
DEFAULT_FLOW_TOKEN_DAILY_CAP = 200

_cap_lock = threading.Lock()
_daily_usage: Dict[str, Any] = {"utc_date": "", "count": 0}


def _org_api_key() -> str:
    return (os.getenv("WISPR_FLOW_API_KEY") or "").strip()


def _expected_access_code() -> str:
    return (os.getenv("FLOW_ACCESS_CODE") or "").strip()


def is_flow_configured() -> bool:
    return bool(_org_api_key())


def is_access_code_required() -> bool:
    return bool(_expected_access_code())


def verify_flow_access_code(provided_code: Optional[str]) -> bool:
    """Constant-time check for optional X-Flow-Code against FLOW_ACCESS_CODE."""
    expected = _expected_access_code()
    if not expected:
        return True
    provided = (provided_code or "").strip()
    if not provided:
        return False
    return hmac.compare_digest(expected.encode("utf-8"), provided.encode("utf-8"))


def get_flow_token_daily_cap() -> int:
    raw = (os.getenv("FLOW_TOKEN_DAILY_CAP") or "").strip()
    if not raw:
        return DEFAULT_FLOW_TOKEN_DAILY_CAP
    try:
        return max(0, int(raw))
    except ValueError:
        return DEFAULT_FLOW_TOKEN_DAILY_CAP


def _utc_today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def reset_daily_cap_state() -> None:
    with _cap_lock:
        _daily_usage["utc_date"] = ""
        _daily_usage["count"] = 0


def _is_over_daily_cap(utc_date: Optional[str] = None) -> bool:
    today = utc_date or _utc_today()
    cap = get_flow_token_daily_cap()
    with _cap_lock:
        if _daily_usage["utc_date"] != today:
            _daily_usage["utc_date"] = today
            _daily_usage["count"] = 0
        return int(_daily_usage["count"]) >= cap


def _record_token_issued(utc_date: Optional[str] = None) -> None:
    today = utc_date or _utc_today()
    with _cap_lock:
        if _daily_usage["utc_date"] != today:
            _daily_usage["utc_date"] = today
            _daily_usage["count"] = 0
        _daily_usage["count"] = int(_daily_usage["count"]) + 1


def get_flow_base() -> str:
    raw = (os.getenv("WISPR_FLOW_BASE") or DEFAULT_WISPR_FLOW_BASE).strip()
    return (raw or DEFAULT_WISPR_FLOW_BASE).rstrip("/")


def get_client_ws_url() -> str:
    base = get_flow_base()
    if base.startswith("https://"):
        ws_base = "wss://" + base[len("https://") :]
    elif base.startswith("http://"):
        ws_base = "ws://" + base[len("http://") :]
    else:
        ws_base = f"wss://{base}"
    return f"{ws_base}/client_ws"


def _scrub_secret(text: str, secret: str) -> str:
    if secret and secret in text:
        return text.replace(secret, "[REDACTED]")
    return text


async def generate_client_token(
    client_id: Optional[str] = None,
    duration_secs: int = TOKEN_DURATION_SECS,
    transport: Optional[Any] = None,
    utc_date: Optional[str] = None,
) -> Dict[str, Any]:
    """Request a short-lived client JWT from Wispr Flow.

    Never raises or leaks WISPR_FLOW_API_KEY or FLOW_ACCESS_CODE in responses or exceptions.
    """
    org_key = _org_api_key()
    if not org_key:
        return {"available": False}

    today = utc_date or _utc_today()
    if _is_over_daily_cap(today):
        return {"available": False, "reason": "cap"}

    effective_client_id = (client_id or "").strip()[:64] or f"vv-{secrets.token_hex(8)}"
    url = f"{get_flow_base()}/generate_access_token"
    payload = {
        "client_id": effective_client_id,
        "duration_secs": int(duration_secs),
        "metadata": {"app": "vyapar-voice"},
    }
    headers = {
        "Authorization": f"Bearer {org_key}",
        "Content-Type": "application/json",
    }

    client_kwargs: Dict[str, Any] = {"timeout": TOKEN_TIMEOUT_SECS}
    if transport is not None:
        client_kwargs["transport"] = transport

    try:
        async with httpx.AsyncClient(**client_kwargs) as client:
            resp = await client.post(url, headers=headers, json=payload)
            if resp.status_code != 200:
                return {"available": False, "reason": "flow_unavailable"}
            data = resp.json()
            if not isinstance(data, dict):
                return {"available": False, "reason": "flow_unavailable"}
            token = data.get("access_token")
            if not (isinstance(token, str) and token.strip()):
                return {"available": False, "reason": "flow_unavailable"}
            code = _expected_access_code()
            if org_key in token or (code and code in token):
                return {"available": False, "reason": "flow_unavailable"}
            expires_in = data.get("expires_in", duration_secs)
            try:
                expires_int = int(expires_in)
            except (TypeError, ValueError):
                expires_int = int(duration_secs)
            _record_token_issued(today)
            return {
                "available": True,
                "access_token": token.strip(),
                "expires_in": expires_int,
                "ws_url": get_client_ws_url(),
            }
    except Exception:
        return {"available": False, "reason": "flow_unavailable"}


def get_trade_glossary_terms() -> Dict[str, Any]:
    """Return Indian B2B trade glossary terms for Flow's dictionary_context."""
    extra_terms = [
        "kodi",
        "darjan",
        "peti",
        "gaj",
        "thaan",
        "zari",
        "tana bana",
        "Banarasi",
        "MOQ",
        "rupees",
        "hazaar",
        "lakh",
        "crore",
        "Vyapar-Voice",
    ]
    combined: List[str] = []
    seen = set()
    for term in list(TRADE_GLOSSARY.keys()) + list(PRODUCT_KEYWORDS) + extra_terms:
        clean = str(term).strip()
        key = clean.lower()
        if clean and key not in seen:
            seen.add(key)
            combined.append(clean)
    return {"terms": combined, "count": len(combined)}
