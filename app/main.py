import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Literal, Optional

import edge_tts
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.engine import apply_voice_edit, generate_b2b_draft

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
                created_at TEXT NOT NULL
            )
            """
        )
        conn.commit()


@app.on_event("startup")
def on_startup() -> None:
    init_db()


class DraftRequest(BaseModel):
    transcript: str = Field(..., min_length=2)


class EditRequest(BaseModel):
    instruction: str = Field(..., min_length=2)
    previous_draft: str
    previous_entities: Dict[str, Any]


class ConfirmRequest(BaseModel):
    draft_id: int


class TTSRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=1500)
    lang: Literal["hi", "en"] = "hi"


VOICE_MAP = {
    "hi": "hi-IN-SwaraNeural",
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


@app.post("/api/draft")
async def create_draft(req: DraftRequest) -> Dict[str, Any]:
    transcript = req.transcript.strip()
    if not transcript:
        raise HTTPException(status_code=400, detail="Empty transcript")

    result = await generate_b2b_draft(transcript)

    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute(
            """
            INSERT INTO drafts (transcript, english_draft, hindi_readback, confirmed, mode, created_at)
            VALUES (?, ?, ?, 0, ?, ?)
            """,
            (
                transcript,
                result["english_draft"],
                result["hindi_readback"],
                result["mode"],
                datetime.now(timezone.utc).isoformat(),
            ),
        )
        draft_id = cur.lastrowid
        conn.commit()

    result["draft_id"] = draft_id
    return result


@app.post("/api/edit")
async def edit_draft(req: EditRequest) -> Dict[str, Any]:
    result = await apply_voice_edit(
        req.instruction.strip(),
        req.previous_entities,
        req.previous_draft,
    )
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute(
            """
            INSERT INTO drafts (transcript, english_draft, hindi_readback, confirmed, mode, created_at)
            VALUES (?, ?, ?, 0, ?, ?)
            """,
            (
                f"[EDIT] {req.instruction.strip()}",
                result["english_draft"],
                result["hindi_readback"],
                result["mode"],
                datetime.now(timezone.utc).isoformat(),
            ),
        )
        result["draft_id"] = cur.lastrowid
        conn.commit()
    return result


@app.post("/api/confirm")
def confirm_draft(req: ConfirmRequest) -> Dict[str, Any]:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("UPDATE drafts SET confirmed = 1 WHERE id = ?", (req.draft_id,))
        conn.commit()
    return {"confirmed": True, "draft_id": req.draft_id}


@app.get("/api/history")
def get_history() -> Dict[str, Any]:
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT id, transcript, english_draft, confirmed, mode, created_at FROM drafts ORDER BY id DESC LIMIT 5"
        ).fetchall()
    return {"items": [dict(r) for r in rows]}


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
