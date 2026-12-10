"""Wispr Flow client-side token broker and trade glossary helper.

Exposes:
- generate_client_token(): exchanges the org-level WISPR_FLOW_API_KEY
  (Bearer fl-...) for a short-lived client JWT via /generate_access_token.
  The org key never leaves the backend and is never logged or echoed.
- get_trade_glossary_terms(): returns Indian craft & B2B trade vocabulary
  for Flow's context.dictionary_context.
"""

import os
import secrets
from typing import Any, Dict, List, Optional

import httpx

from app.engine import PRODUCT_KEYWORDS, TRADE_GLOSSARY

DEFAULT_WISPR_FLOW_BASE = "https://platform-api.wisprflow.ai/api/v1/dash"
TOKEN_DURATION_SECS = 600
TOKEN_TIMEOUT_SECS = 3.0


def _org_api_key() -> str:
    return (os.getenv("WISPR_FLOW_API_KEY") or "").strip()


def is_flow_configured() -> bool:
    return bool(_org_api_key())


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
) -> Dict[str, Any]:
    """Request a short-lived client JWT from Wispr Flow.

    Never raises or leaks WISPR_FLOW_API_KEY in responses or exceptions.
    """
    org_key = _org_api_key()
    if not org_key:
        return {"available": False}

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
            if org_key in token:
                return {"available": False, "reason": "flow_unavailable"}
            expires_in = data.get("expires_in", duration_secs)
            try:
                expires_int = int(expires_in)
            except (TypeError, ValueError):
                expires_int = int(duration_secs)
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
