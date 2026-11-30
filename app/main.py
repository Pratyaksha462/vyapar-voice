import json
import os
import sqlite3
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Deque, Dict, List, Literal, Optional, Tuple

import edge_tts
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.engine import (
    SUPPORTED_LANGS,
    apply_voice_edit,
    generate_b2b_draft,
    highlights_for,
    recover_history_context,
    render_readback,
    translate_buyer_message,
)

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"
DB_PATH = Path(os.getenv("DB_PATH", "/app/data/vyapar_voice.db"))


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(title="Vyapar-Voice Prototype", version="1.0.0", lifespan=lifespan)


def init_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS drafts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                transcript TEXT NOT NULL,
                english_draft TEXT NOT NULL,
                hindi_readback TEXT NOT NULL,
                confirmed INTEGER DEFAULT 0,
                mode TEXT NOT NULL,
                created_at TEXT NOT NULL,
                lang TEXT NOT NULL DEFAULT 'hi',
                entities TEXT,
                device_id TEXT NOT NULL DEFAULT ''
            )
            """
        )
        # Clean migration for databases created before the language switcher:
        # add the column once; existing rows become 'hi' via the default.
        columns = {row[1] for row in conn.execute("PRAGMA table_info(drafts)")}
        if "lang" not in columns:
            conn.execute("ALTER TABLE drafts ADD COLUMN lang TEXT NOT NULL DEFAULT 'hi'")
        # Entities (JSON) let a past quote be reloaded and edited by voice. Older rows have
        # NULL and are re-extracted on the fly by /api/history.
        if "entities" not in columns:
            conn.execute("ALTER TABLE drafts ADD COLUMN entities TEXT")
        # Scope history per browser/device so public deployments don't leak quotes across visitors.
        if "device_id" not in columns:
            conn.execute("ALTER TABLE drafts ADD COLUMN device_id TEXT NOT NULL DEFAULT ''")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_drafts_device ON drafts(device_id, id DESC)")
        conn.commit()




class DraftRequest(BaseModel):
    transcript: str = Field(..., min_length=2, max_length=2000)
    lang: str = "hi"  # "hi" | "mr" | "hr" | "gu"; anything else falls back to "hi"
    buyer_context: Optional[Dict[str, Any]] = None


class EditRequest(BaseModel):
    instruction: str = Field(..., min_length=2, max_length=2000)
    previous_draft: str
    previous_entities: Dict[str, Any]
    lang: str = "hi"


class ReadbackRequest(BaseModel):
    entities: Dict[str, Any]
    lang: str = "hi"


class TranslateBuyerRequest(BaseModel):
    message: str = Field(..., min_length=2, max_length=2000)
    lang: str = "hi"


class ConfirmRequest(BaseModel):
    draft_id: int


class DraftResponse(BaseModel):
    """One schema for /api/draft and /api/edit, in Zero-Key and OpenAI Live mode alike."""

    english_draft: str
    local_readback: str  # spoken verification read-back in the artisan's own script
    hindi_readback: str  # alias of local_readback (kept so existing clients don't break)
    highlights: List[str]
    entities: Dict[str, Any]
    confidence_warning: Optional[str] = None
    mode: str
    glossary_applied: List[str]
    needs_clarification: bool
    lang: str = "hi"
    draft_id: Optional[int] = None


class TTSRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=1500)
    lang: Literal["hi", "mr", "hr", "gu", "en"] = "hi"


VOICE_MAP = {
    "hi": "hi-IN-SwaraNeural",
    "mr": "mr-IN-AarohiNeural",
    "hr": "hi-IN-SwaraNeural",
    "gu": "gu-IN-DhwaniNeural",
    "en": "en-IN-NeerjaNeural",
}

# Lightweight per-IP sliding-window rate limits to protect /api/tts and optional OpenAI calls.
RATE_LIMITS: Dict[str, Tuple[int, int]] = {
    "tts": (int(os.getenv("RATE_LIMIT_TTS", "120")), 60),
    "llm": (int(os.getenv("RATE_LIMIT_LLM", "100")), 60),
    "general": (int(os.getenv("RATE_LIMIT_GENERAL", "240")), 60),
}
_rate_buckets: Dict[Tuple[str, str], Deque[float]] = defaultdict(deque)
_last_rate_prune = 0.0


def _client_ip(request: Request) -> str:
    # Reverse proxies (Render / Cloudflare) append the true connecting IP at the end of
    # X-Forwarded-For; trusting the first entry lets a client spoof it to dodge limits.
    parts = [p.strip() for p in (request.headers.get("x-forwarded-for") or "").split(",") if p.strip()]
    if parts:
        return parts[-1]
    return request.client.host if request.client else "unknown"


def _prune_rate_buckets(now: float) -> None:
    global _last_rate_prune
    if now - _last_rate_prune < 60 and len(_rate_buckets) <= 256:
        return
    _last_rate_prune = now
    for key in list(_rate_buckets.keys()):
        bucket_name = key[0]
        _, window = RATE_LIMITS[bucket_name]
        q = _rate_buckets[key]
        cutoff = now - window
        while q and q[0] <= cutoff:
            q.popleft()
        if not q:
            del _rate_buckets[key]


def _enforce_rate_limit(request: Request, bucket: str) -> None:
    limit, window = RATE_LIMITS[bucket]
    if limit <= 0:
        return
    now = time.monotonic()
    _prune_rate_buckets(now)
    key = (bucket, _client_ip(request))
    q = _rate_buckets[key]
    cutoff = now - window
    while q and q[0] <= cutoff:
        q.popleft()
    if len(q) >= limit:
        retry_after = max(1, int(window - (now - q[0])))
        raise HTTPException(
            status_code=429,
            detail="Too many requests. Please wait a moment and try again.",
            headers={"Retry-After": str(retry_after)},
        )
    q.append(now)


def _clean_device_id(raw: Optional[str]) -> str:
    return (raw or "").strip()[:64]


@app.post("/api/tts")
async def synthesize_speech(req: TTSRequest, request: Request):
    _enforce_rate_limit(request, "tts")
    voice = VOICE_MAP.get(req.lang, "hi-IN-SwaraNeural")

    communicate = edge_tts.Communicate(req.text, voice=voice, rate="-5%")

    async def audio_chunks():
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                yield chunk["data"]

    # Pull the first audio chunk before responding so an upstream failure
    # becomes a real HTTP error (the browser then falls back to speechSynthesis)
    # instead of a 200 with an empty body.
    chunks = audio_chunks()
    try:
        first = await chunks.__anext__()
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"TTS unavailable: {type(exc).__name__}")

    async def audio_stream():
        yield first
        async for data in chunks:
            yield data

    return StreamingResponse(audio_stream(), media_type="audio/mpeg")


@app.get("/api/status")
def get_status() -> Dict[str, Any]:
    has_key = bool(os.getenv("OPENAI_API_KEY", "").strip())
    return {
        "status": "ok",
        "openai_key_set": has_key,
        "engine_label": (
            "Live LLM Mode (OpenAI)"
            if has_key
            else "API key not set — Running Local Zero-Key Engine"
        ),
    }


def _save_draft(transcript: str, result: Dict[str, Any], device_id: str = "") -> int:
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute(
            """
            INSERT INTO drafts (transcript, english_draft, hindi_readback, confirmed, mode, created_at, lang, entities, device_id)
            VALUES (?, ?, ?, 0, ?, ?, ?, ?, ?)
            """,
            (
                transcript,
                result["english_draft"],
                result["local_readback"],
                result["mode"],
                datetime.now(timezone.utc).isoformat(),
                result["lang"],
                json.dumps(result.get("entities") or {}, ensure_ascii=False),
                device_id,
            ),
        )
        conn.commit()
        return cur.lastrowid


@app.post("/api/draft", response_model=DraftResponse)
async def create_draft(
    req: DraftRequest,
    request: Request,
    x_device_id: Optional[str] = Header(default=None, alias="X-Device-Id"),
) -> Dict[str, Any]:
    _enforce_rate_limit(request, "llm")
    transcript = req.transcript.strip()
    if not transcript:
        raise HTTPException(status_code=400, detail="Empty transcript")

    device_id = _clean_device_id(x_device_id)
    result = await generate_b2b_draft(transcript, req.lang, buyer_context=req.buyer_context)

    # A clarification request is not a quote: don't store it as a draft.
    result["draft_id"] = None if result["needs_clarification"] else _save_draft(transcript, result, device_id=device_id)
    return result


@app.post("/api/edit", response_model=DraftResponse)
async def edit_draft(
    req: EditRequest,
    request: Request,
    x_device_id: Optional[str] = Header(default=None, alias="X-Device-Id"),
) -> Dict[str, Any]:
    _enforce_rate_limit(request, "llm")
    instruction = req.instruction.strip()
    device_id = _clean_device_id(x_device_id)
    result = await apply_voice_edit(
        instruction,
        req.previous_entities,
        req.previous_draft,
        req.lang,
    )

    result["draft_id"] = None if result["needs_clarification"] else _save_draft(f"[EDIT] {instruction}", result, device_id=device_id)
    return result


@app.post("/api/readback")
def readback(req: ReadbackRequest, request: Request) -> Dict[str, Any]:
    """Re-render the verification read-back for an existing draft in another language."""
    _enforce_rate_limit(request, "general")
    text = render_readback(req.entities, req.lang)
    lang = req.lang if req.lang in SUPPORTED_LANGS else "hi"
    return {"local_readback": text, "hindi_readback": text, "lang": lang}


@app.post("/api/translate-buyer")
async def translate_buyer(req: TranslateBuyerRequest, request: Request) -> Dict[str, Any]:
    """Translate/summarize an incoming English buyer message into the artisan's language."""
    _enforce_rate_limit(request, "llm")
    message = req.message.strip()
    if not message:
        raise HTTPException(status_code=400, detail="Empty buyer message")
    return await translate_buyer_message(message, req.lang)


@app.post("/api/confirm")
def confirm_draft(
    req: ConfirmRequest,
    request: Request,
    x_device_id: Optional[str] = Header(default=None, alias="X-Device-Id"),
) -> Dict[str, Any]:
    _enforce_rate_limit(request, "general")
    device_id = _clean_device_id(x_device_id)
    with sqlite3.connect(DB_PATH) as conn:
        if device_id:
            conn.execute("UPDATE drafts SET confirmed = 1 WHERE id = ? AND device_id = ?", (req.draft_id, device_id))
        else:
            conn.execute("UPDATE drafts SET confirmed = 1 WHERE id = ? AND device_id = ''", (req.draft_id,))
        conn.commit()
    return {"confirmed": True, "draft_id": req.draft_id}


HISTORY_LIMIT = 8


@app.get("/api/history")
def get_history(
    request: Request,
    x_device_id: Optional[str] = Header(default=None, alias="X-Device-Id"),
) -> Dict[str, Any]:
    """Newest 8 quotes for this device, each with everything needed to reload it in the UI."""
    _enforce_rate_limit(request, "general")
    device_id = _clean_device_id(x_device_id)
    if not device_id:
        return {"items": []}

    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT id, transcript, english_draft, hindi_readback, lang, confirmed, mode, created_at, entities "
            "FROM drafts WHERE device_id = ? ORDER BY id DESC LIMIT ?",
            (device_id, HISTORY_LIMIT),
        ).fetchall()

    items: List[Dict[str, Any]] = []
    for row in rows:
        item = dict(row)
        stored = item.pop("entities", None)
        entities: Optional[Dict[str, Any]] = None
        glossary: List[str] = []
        try:
            parsed = json.loads(stored) if stored else None
            entities = parsed if isinstance(parsed, dict) and parsed else None
        except (TypeError, ValueError):
            entities = None
        if entities is None:  # saved before entities were stored: rebuild them
            recovered = recover_history_context(item["transcript"], item["english_draft"])
            entities, glossary = recovered["entities"], recovered["glossary_applied"]
        elif not item["transcript"].startswith("[EDIT]"):
            glossary = recover_history_context(item["transcript"], item["english_draft"])["glossary_applied"]

        item["confirmed"] = bool(item["confirmed"])
        item["local_readback"] = item["hindi_readback"]  # same text, language-neutral name
        item["entities"] = entities
        item["highlights"] = highlights_for(entities) if entities else []
        item["glossary_applied"] = glossary
        items.append(item)
    return {"items": items}


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.middleware("http")
async def static_no_cache(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/static/"):
        response.headers.setdefault("Cache-Control", "no-cache")
    return response


@app.get("/")
def serve_home() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html", headers={"Cache-Control": "no-cache"})


@app.get("/sw.js", include_in_schema=False)
def serve_service_worker() -> FileResponse:
    # Served from the site root so the service worker's scope is "/" (not "/static/").
    return FileResponse(
        STATIC_DIR / "sw.js",
        media_type="application/javascript",
        headers={"Service-Worker-Allowed": "/", "Cache-Control": "no-cache"},
    )
