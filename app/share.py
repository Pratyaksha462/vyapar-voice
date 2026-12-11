"""Single-thread share links (L3).

A share token lets ONE person on ANY device do exactly two things for ONE sourcing thread: read that thread's
brief summary, and submit a quote for it. It is not a login and carries no other power: no history, no other
threads, no orders (the endpoints that accept it are listed in app/main.py under "/api/shared/").

Token = base64url(payload) "." base64url(tag)
  payload = version(1) | thread_id(4, big-endian) | expires_at(4, unix seconds, big-endian) | nonce(4)
  tag     = first 16 bytes of HMAC-SHA256(secret, "vyapar-share-v1" | payload)

The token is short on purpose so the link fits a small QR code. Truncating HMAC-SHA256 to 128 bits is allowed by
RFC 2104 (at least half the hash length). Everything here is pure: the secret and the clock are passed in.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import os
import secrets
import struct
from typing import Optional, Tuple

TOKEN_VERSION = 1
TTL_SECONDS = 2 * 60 * 60          # valid for 2 hours
TAG_BYTES = 16
_DOMAIN = b"vyapar-share-v1"
_PAYLOAD_LEN = 1 + 4 + 4 + 4


class ShareTokenError(Exception):
    """`reason` is one of: malformed, bad_signature, expired, wrong_thread."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _unb64(text: str) -> bytes:
    if not text or any(c not in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_" for c in text):
        raise ShareTokenError("malformed")
    try:
        return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))
    except (ValueError, TypeError):
        raise ShareTokenError("malformed")


def _tag(secret: bytes, payload: bytes) -> bytes:
    return hmac.new(secret, _DOMAIN + payload, hashlib.sha256).digest()[:TAG_BYTES]


def make_token(secret: bytes, thread_id: int, now: int, ttl: int = TTL_SECONDS, nonce: Optional[bytes] = None) -> Tuple[str, int]:
    """(token, expires_at_epoch) for exactly one thread."""
    if not secret:
        raise ValueError("a share secret is required")
    if not (0 < int(thread_id) < 2 ** 32):
        raise ValueError("thread id out of range")
    expires_at = int(now) + int(ttl)
    payload = struct.pack(">BIII", TOKEN_VERSION, int(thread_id), expires_at, int.from_bytes(nonce or secrets.token_bytes(4), "big"))
    return f"{_b64(payload)}.{_b64(_tag(secret, payload))}", expires_at


def verify_token(secret: bytes, token: str, now: int, thread_id: Optional[int] = None) -> Tuple[int, int]:
    """(thread_id, expires_at) of a valid token. Raises ShareTokenError otherwise.

    The signature is checked (in constant time) BEFORE anything inside the token is trusted; expiry and the
    thread are checked after, so a tampered token never reveals why it failed beyond "bad signature"."""
    if not isinstance(token, str) or token.count(".") != 1 or len(token) > 200:
        raise ShareTokenError("malformed")
    payload_text, tag_text = token.split(".")
    payload, tag = _unb64(payload_text), _unb64(tag_text)
    if len(payload) != _PAYLOAD_LEN or len(tag) != TAG_BYTES:
        raise ShareTokenError("malformed")
    # Only the canonical spelling is accepted: the last base64 character has spare bits, and a token that decodes to
    # the same bytes but is spelled differently is still a token somebody edited.
    if _b64(payload) != payload_text or _b64(tag) != tag_text:
        raise ShareTokenError("malformed")
    if not hmac.compare_digest(tag, _tag(secret, payload)):
        raise ShareTokenError("bad_signature")
    version, token_thread, expires_at, _nonce = struct.unpack(">BIII", payload)
    if version != TOKEN_VERSION:
        raise ShareTokenError("malformed")
    if int(now) >= expires_at:
        raise ShareTokenError("expired")
    if thread_id is not None and int(thread_id) != token_thread:
        raise ShareTokenError("wrong_thread")
    return token_thread, expires_at


def secret_from_env() -> Optional[bytes]:
    """SHARE_SECRET from the environment (None when unset or blank)."""
    raw = (os.getenv("SHARE_SECRET") or "").strip()
    return raw.encode("utf-8") if raw else None


def new_random_secret() -> str:
    return secrets.token_hex(32)
