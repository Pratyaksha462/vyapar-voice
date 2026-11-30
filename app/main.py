import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional

import edge_tts
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.engine import (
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

app = FastAPI(title="Vyapar-Voice Prototype", version="1.0.0")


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
                entities TEXT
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
        conn.commit()


@app.on_event("startup")
def on_startup() -> None:
    init_db()


class DraftRequest(BaseModel):
    transcript: str = Field(..., min_length=2)
    lang: str = "hi"  # "hi" | "ta" | "gu"; anything else falls back to "hi"
    buyer_context: Optional[Dict[str, Any]] = None


class EditRequest(BaseModel):
    instruction: str = Field(..., min_length=2)
    previous_draft: str
    previous_entities: Dict[str, Any]
    lang: str = "hi"


class ReadbackRequest(BaseModel):
    entities: Dict[str, Any]
    lang: str = "hi"


class TranslateBuyerRequest(BaseModel):
    message: str = Field(..., min_length=2)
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
    lang: Literal["hi", "ta", "gu", "en"] = "hi"


VOICE_MAP = {
    "hi": "hi-IN-SwaraNeural",
    "ta": "ta-IN-PallaviNeural",
    "gu": "gu-IN-DhwaniNeural",
    "en": "en-IN-NeerjaNeural",
}


@app.post("/api/tts")
async def synthesize_speech(req: TTSRequest):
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


def _save_draft(transcript: str, result: Dict[str, Any]) -> int:
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute(
            """
            INSERT INTO drafts (transcript, english_draft, hindi_readback, confirmed, mode, created_at, lang, entities)
            VALUES (?, ?, ?, 0, ?, ?, ?, ?)
            """,
            (
                transcript,
                result["english_draft"],
                result["local_readback"],
                result["mode"],
                datetime.now(timezone.utc).isoformat(),
                result["lang"],
                json.dumps(result.get("entities") or {}, ensure_ascii=False),
            ),
        )
        conn.commit()
        return cur.lastrowid


@app.post("/api/draft", response_model=DraftResponse)
async def create_draft(req: DraftRequest) -> Dict[str, Any]:
    transcript = req.transcript.strip()
    if not transcript:
        raise HTTPException(status_code=400, detail="Empty transcript")

    result = await generate_b2b_draft(transcript, req.lang, buyer_context=req.buyer_context)

    # A clarification request is not a quote: don't store it as a draft.
    result["draft_id"] = None if result["needs_clarification"] else _save_draft(transcript, result)
    return result


@app.post("/api/edit", response_model=DraftResponse)
async def edit_draft(req: EditRequest) -> Dict[str, Any]:
    instruction = req.instruction.strip()
    result = await apply_voice_edit(
        instruction,
        req.previous_entities,
        req.previous_draft,
        req.lang,
    )

    result["draft_id"] = None if result["needs_clarification"] else _save_draft(f"[EDIT] {instruction}", result)
    return result


@app.post("/api/readback")
def readback(req: ReadbackRequest) -> Dict[str, Any]:
    """Re-render the verification read-back for an existing draft in another language."""
    text = render_readback(req.entities, req.lang)
    lang = req.lang if req.lang in ("hi", "ta", "gu") else "hi"
    return {"local_readback": text, "hindi_readback": text, "lang": lang}


@app.post("/api/translate-buyer")
async def translate_buyer(req: TranslateBuyerRequest) -> Dict[str, Any]:
    """Translate/summarize an incoming English buyer message into the artisan's language."""
    message = req.message.strip()
    if not message:
        raise HTTPException(status_code=400, detail="Empty buyer message")
    return await translate_buyer_message(message, req.lang)


@app.post("/api/confirm")
def confirm_draft(req: ConfirmRequest) -> Dict[str, Any]:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("UPDATE drafts SET confirmed = 1 WHERE id = ?", (req.draft_id,))
        conn.commit()
    return {"confirmed": True, "draft_id": req.draft_id}


HISTORY_LIMIT = 8


@app.get("/api/history")
def get_history() -> Dict[str, Any]:
    """Newest 8 quotes, each with everything needed to reload it in the UI."""
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT id, transcript, english_draft, hindi_readback, lang, confirmed, mode, created_at, entities "
            "FROM drafts ORDER BY id DESC LIMIT ?",
            (HISTORY_LIMIT,),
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


@app.get("/")
def serve_home() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/sw.js", include_in_schema=False)
def serve_service_worker() -> FileResponse:
    # Served from the site root so the service worker's scope is "/" (not "/static/").
    return FileResponse(
        STATIC_DIR / "sw.js",
        media_type="application/javascript",
        headers={"Service-Worker-Allowed": "/", "Cache-Control": "no-cache"},
    )
