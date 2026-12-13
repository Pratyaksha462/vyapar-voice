"""Where the LLM and the ASR endpoint are configured: the ONE place that reads these environment variables.

The two are deliberately separate services with separate keys. A text model (OpenAI, Gemini through its OpenAI-compatible
endpoint, any compatible server) is configured with LLM_*; the speech-to-text endpoint is configured with ASR_* and nothing
else. The ASR functions never read an LLM variable, so a Gemini key and URL set for the text model can never be sent to a
speech endpoint (and the other way round).

LLM_*  (preferred)   falls back to    OPENAI_*  (kept so an existing .env keeps working)
  LLM_API_KEY                         OPENAI_API_KEY
  LLM_BASE_URL                        OPENAI_BASE_URL     (default https://api.openai.com/v1)
  LLM_MODEL                           OPENAI_MODEL        (default gpt-4o-mini)
ASR_*  (only these)
  ASR_API_KEY, ASR_BASE_URL (default https://api.openai.com/v1), ASR_MODEL (default whisper-1)
Flags (off unless set to 1 / true / on / yes):
  LLM_ASSIST   the LLM may SUGGEST a reading of a phrase the rules could not read (never applied without a confirmation)
  LLM_REWORD   the LLM may reword the English quote and the read-back, only if the checks in app/llm_assist.py pass
Switch that is ON unless set to 0 / false / off / no:
  LLM_ASSIST_EXAMPLES   the assist is shown a few of OUR labelled examples that look like the sentence (app/assist_context.py)

Nothing here returns or logs a key in any error text: `redact` is applied to anything printed from an LLM call.
"""

import os
from typing import Optional
from urllib.parse import urlparse

DEFAULT_BASE_URL = "https://api.openai.com/v1"
DEFAULT_LLM_MODEL = "gpt-4o-mini"
DEFAULT_ASR_MODEL = "whisper-1"
_TRUE = {"1", "true", "on", "yes"}


def _env(name: str) -> str:
    return (os.getenv(name) or "").strip()


def llm_api_key() -> str:
    return _env("LLM_API_KEY") or _env("OPENAI_API_KEY")


def llm_base_url() -> str:
    return (_env("LLM_BASE_URL") or _env("OPENAI_BASE_URL") or DEFAULT_BASE_URL).rstrip("/")


def llm_model() -> str:
    return _env("LLM_MODEL") or _env("OPENAI_MODEL") or DEFAULT_LLM_MODEL


def llm_configured() -> bool:
    return bool(llm_api_key())


def llm_host() -> Optional[str]:
    """The host of the LLM endpoint only (never the path, the query or the key), or None when no LLM is configured."""
    if not llm_configured():
        return None
    return urlparse(llm_base_url()).hostname or None


def flag(name: str) -> bool:
    return _env(name).lower() in _TRUE


def examples_enabled() -> bool:
    """In-context examples for the assist: on unless LLM_ASSIST_EXAMPLES is 0 / false / off / no (it changes nothing when the assist is off)."""
    return _env("LLM_ASSIST_EXAMPLES").lower() not in {"0", "false", "off", "no"}


def assist_enabled() -> bool:
    """LLM_ASSIST is on AND an LLM is configured."""
    return flag("LLM_ASSIST") and llm_configured()


def reword_enabled() -> bool:
    """LLM_REWORD is on AND an LLM is configured."""
    return flag("LLM_REWORD") and llm_configured()


def asr_api_key() -> str:
    """The speech endpoint's own key. NEVER the LLM key."""
    return _env("ASR_API_KEY")


def asr_base_url() -> str:
    """The speech endpoint's own URL. NEVER the LLM base URL."""
    return (_env("ASR_BASE_URL") or DEFAULT_BASE_URL).rstrip("/")


def asr_model() -> str:
    return _env("ASR_MODEL") or DEFAULT_ASR_MODEL


def redact(text: str) -> str:
    """Remove any configured key from text that may be shown (a log line, a script's output, an error message)."""
    out = str(text)
    for secret in (llm_api_key(), asr_api_key()):
        if secret:
            out = out.replace(secret, "***")
    return out
