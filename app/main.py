import base64
import html
import json
import os
import re
import sqlite3
import time
import uuid
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Deque, Dict, List, Literal, Optional, Tuple
from urllib.parse import quote

try:
    import edge_tts
except ImportError:
    edge_tts = None  # type: ignore[assignment]

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app import assist_context, llm_assist, llm_config, sanity
from app.brief import (
    ID_LABELS,
    SAMPLE_LABEL,
    apply_basis_answer,
    brief_choices,
    budget_summary,
    buyer_message_en,
    match_artisans,
    parse_brief,
)
from app.confusables import apply_chosen_term, canonical_terms_text, find_confirm_choices
from app.engine import (
    SUPPORTED_LANGS,
    apply_voice_edit,
    buyer_need_snippets,
    carried_for_verification,
    verification_ignore_snippets,
    delivery_terms_for_order,
    floor_saved_text,
    generate_b2b_draft,
    highlights_for,
    recover_history_context,
    regenerate_draft_from_entities,
    render_readback,
    split_floor_command,
    transcribe_audio_bytes,
    translate_buyer_message,
)
from app.floor import ALL_PRODUCTS as FLOOR_ALL_PRODUCTS, norm_product as floor_norm_product
from app.glossary import get_trade_glossary_terms
from app.deadlines import today_ist
from app.languages import VOICE_MAP
from app.pricing import evaluate_price_sanity
from app.receipt import (
    canonical_order_terms,
    compute_receipt_ref,
    compute_terms_fingerprint,
    hash_device_id,
    render_receipt_stamp_and_box,
    utc_and_ist_timestamps,
    verify_order_fingerprint,
)
from app.reply import REPLY_PACKS, compose_reply, resolve_reply_lang
from app.refdata import load_sample_artisans, load_schemes
from app.share import (
    TTL_SECONDS as SHARE_TTL_SECONDS,
    ShareTokenError,
    make_token,
    new_random_secret,
    secret_from_env,
    verify_token,
)
from app.threads import (
    CRAFT_PRODUCT,
    MAX_THREADS_PER_SEND,
    SIMULATED_ENGINE,
    compute_tags,
    engine_context,
    mode_label,
    normalise_quote,
    simulated_reply_script,
)
from app.verify import extract_terms, verify_terms

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
DB_PATH = Path(os.getenv("DB_PATH", "/app/data/vyapar_voice.db"))


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(title="Vyapar-Voice", version="2.0.0", lifespan=lifespan)


# The only two SQL statements built with an f-string are the ALTER TABLEs in init_db(); their column names (and types) come from
# these fixed lists, never from a request. tests/test_sanity.py checks this with the AST, and the helper below refuses anything odd.
DEALS_EXTRA_COLUMNS = ("buyer_name", "buyer_place", "buyer_note")          # typed by the artisan, kept on this device only
ORDERS_EXTRA_COLUMNS = (
    ("confirmation_transcript", "TEXT NOT NULL DEFAULT ''"),
    ("confirmed_at_utc", "TEXT NOT NULL DEFAULT ''"),
    ("confirmed_at_ist", "TEXT NOT NULL DEFAULT ''"),
    ("engine_used", "TEXT NOT NULL DEFAULT ''"),
    ("device_id_hash", "TEXT NOT NULL DEFAULT ''"),
    ("terms_fingerprint", "TEXT NOT NULL DEFAULT ''"),
    ("receipt_ref", "TEXT NOT NULL DEFAULT ''"),
    ("delivery_by", "TEXT NOT NULL DEFAULT ''"),
    ("seller", "TEXT NOT NULL DEFAULT ''"),   # who is selling (JSON snapshot taken when the order was made); '' on older orders
)
_SAFE_IDENTIFIER = re.compile(r"[a-z][a-z0-9_]*")


def _assert_safe_identifier(name: str) -> None:
    if not _SAFE_IDENTIFIER.fullmatch(name):
        raise RuntimeError(f"refusing to build SQL with the column name {name!r}")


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
                device_id TEXT NOT NULL DEFAULT '',
                deal_id INTEGER
            )
            """
        )
        columns = {row[1] for row in conn.execute("PRAGMA table_info(drafts)")}
        if "lang" not in columns:
            conn.execute("ALTER TABLE drafts ADD COLUMN lang TEXT NOT NULL DEFAULT 'hi'")
        if "entities" not in columns:
            conn.execute("ALTER TABLE drafts ADD COLUMN entities TEXT")
        if "device_id" not in columns:
            conn.execute("ALTER TABLE drafts ADD COLUMN device_id TEXT NOT NULL DEFAULT ''")
        if "deal_id" not in columns:
            conn.execute("ALTER TABLE drafts ADD COLUMN deal_id INTEGER")
        if "qty_value" not in columns:
            conn.execute("ALTER TABLE drafts ADD COLUMN qty_value REAL")
        if "qty_unit" not in columns:
            conn.execute("ALTER TABLE drafts ADD COLUMN qty_unit TEXT")
        if "unit_price" not in columns:
            conn.execute("ALTER TABLE drafts ADD COLUMN unit_price REAL")
        if "currency" not in columns:
            conn.execute("ALTER TABLE drafts ADD COLUMN currency TEXT")
        if "product_keyword" not in columns:
            conn.execute("ALTER TABLE drafts ADD COLUMN product_keyword TEXT")
        if "lead_time_days" not in columns:
            conn.execute("ALTER TABLE drafts ADD COLUMN lead_time_days REAL")
        if "confirmation_transcript" not in columns:
            conn.execute("ALTER TABLE drafts ADD COLUMN confirmation_transcript TEXT NOT NULL DEFAULT ''")
        if "confirmation_engine" not in columns:
            conn.execute("ALTER TABLE drafts ADD COLUMN confirmation_engine TEXT NOT NULL DEFAULT ''")
        if "confirmed_at_utc" not in columns:
            conn.execute("ALTER TABLE drafts ADD COLUMN confirmed_at_utc TEXT NOT NULL DEFAULT ''")
        if "confirmed_at_ist" not in columns:
            conn.execute("ALTER TABLE drafts ADD COLUMN confirmed_at_ist TEXT NOT NULL DEFAULT ''")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_drafts_device ON drafts(device_id, id DESC)")
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_drafts_price_hist ON drafts(device_id, confirmed, product_keyword, id DESC)"
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS shop_profiles (
                device_id TEXT PRIMARY KEY,
                shop_name TEXT NOT NULL DEFAULT '',
                owner_name TEXT NOT NULL DEFAULT '',
                city TEXT NOT NULL DEFAULT '',
                upi_id TEXT NOT NULL DEFAULT '',
                gstin TEXT NOT NULL DEFAULT '',
                gst_percent REAL NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL
            )
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS app_secrets (
                name TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS declared_ids (
                device_id TEXT NOT NULL,
                id_key TEXT NOT NULL,
                declared INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL,
                PRIMARY KEY (device_id, id_key)
            )
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS price_floors (
                device_id TEXT NOT NULL,
                product TEXT NOT NULL,
                currency TEXT NOT NULL DEFAULT 'INR',
                amount REAL NOT NULL,
                source TEXT NOT NULL DEFAULT 'voice',
                updated_at TEXT NOT NULL,
                PRIMARY KEY (device_id, product, currency)
            )
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS briefs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                device_id TEXT NOT NULL,
                text TEXT NOT NULL,
                lang TEXT NOT NULL DEFAULT 'hi',
                entities_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_briefs_device ON briefs(device_id, id DESC)")

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS threads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                brief_id INTEGER NOT NULL,
                artisan_id TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'sent' CHECK (status IN ('sent', 'replied', 'quoted', 'accepted', 'declined')),
                mode TEXT NOT NULL DEFAULT 'simulated' CHECK (mode IN ('live', 'simulated')),
                quote_json TEXT,
                messages_json TEXT NOT NULL DEFAULT '[]',
                updated_at TEXT NOT NULL,
                UNIQUE (brief_id, artisan_id)
            )
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS deals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                device_id TEXT NOT NULL,
                title TEXT NOT NULL DEFAULT 'New Buyer Deal',
                status TEXT NOT NULL DEFAULT 'negotiating',
                buyer_entities TEXT,
                latest_entities TEXT,
                latest_draft_id INTEGER,
                total_inr REAL NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_deals_device ON deals(device_id, updated_at DESC)")
        deal_cols = {row[1] for row in conn.execute("PRAGMA table_info(deals)")}
        for col_name in DEALS_EXTRA_COLUMNS:          # typed by the artisan, kept on this device only
            if col_name not in deal_cols:
                _assert_safe_identifier(col_name)
                conn.execute(f"ALTER TABLE deals ADD COLUMN {col_name} TEXT NOT NULL DEFAULT ''")

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS deal_turns (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                deal_id INTEGER NOT NULL,
                device_id TEXT NOT NULL,
                role TEXT NOT NULL,
                lang TEXT NOT NULL DEFAULT 'hi',
                primary_text TEXT NOT NULL,
                secondary_text TEXT NOT NULL DEFAULT '',
                confirmed INTEGER NOT NULL DEFAULT 0,
                draft_id INTEGER,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_turns_deal ON deal_turns(deal_id, id ASC)")

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS orders (
                order_id TEXT PRIMARY KEY,
                device_id TEXT NOT NULL,
                draft_id INTEGER,
                deal_id INTEGER,
                product TEXT NOT NULL,
                quantity TEXT NOT NULL,
                qty_value REAL,
                unit_price REAL,
                currency TEXT NOT NULL,
                total_amount REAL,
                formatted_total TEXT NOT NULL,
                lead_time TEXT NOT NULL,
                payment_details TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                confirmation_transcript TEXT NOT NULL DEFAULT '',
                confirmed_at_utc TEXT NOT NULL DEFAULT '',
                confirmed_at_ist TEXT NOT NULL DEFAULT '',
                engine_used TEXT NOT NULL DEFAULT '',
                device_id_hash TEXT NOT NULL DEFAULT '',
                terms_fingerprint TEXT NOT NULL DEFAULT '',
                receipt_ref TEXT NOT NULL DEFAULT ''
            )
            """
        )
        order_cols = {row[1] for row in conn.execute("PRAGMA table_info(orders)")}
        for col_name, col_def in ORDERS_EXTRA_COLUMNS:
            if col_name not in order_cols:
                _assert_safe_identifier(col_name)
                conn.execute(f"ALTER TABLE orders ADD COLUMN {col_name} {col_def}")
        conn.commit()


class DraftRequest(BaseModel):
    transcript: str = Field(..., min_length=2, max_length=2000)
    lang: str = "hi"
    reply_lang: str = "buyer"  # "buyer" (same as buyer, default) | "en" | "hi" | "mr" | "gu"
    buyer_context: Optional[Dict[str, Any]] = None
    deal_id: Optional[int] = None
    careful_mode: bool = True
    # True when the transcript is the sentence built from terms the artisan just CONFIRMED out loud or by tap (app/llm_assist.py):
    # the assist is not asked again. It changes nothing else: the draft goes through every normal check.
    assist_confirmed: bool = False


class EditRequest(BaseModel):
    instruction: str = Field(..., min_length=2, max_length=2000)
    previous_draft: str
    previous_entities: Dict[str, Any]
    lang: str = "hi"
    reply_lang: str = "buyer"
    deal_id: Optional[int] = None
    careful_mode: bool = True


class ResolveChoiceRequest(BaseModel):
    draft_id: Optional[int] = None
    entities: Dict[str, Any]
    chosen_term: str
    chosen_value: int = 0
    chosen_option: Optional[str] = None  # "unit" | "total" for chosen_term == "price_basis"
    lang: str = "hi"
    reply_lang: str = "buyer"
    deal_id: Optional[int] = None
    careful_mode: bool = True


class ReplyRequest(BaseModel):
    entities: Dict[str, Any]
    lang: str = "hi"
    reply_lang: str = "buyer"


class ReadbackRequest(BaseModel):
    entities: Dict[str, Any]
    lang: str = "hi"


class TranslateBuyerRequest(BaseModel):
    message: str = Field(..., min_length=2, max_length=2000)
    lang: str = "hi"
    deal_id: Optional[int] = None
    thread_id: Optional[int] = None
    assist_confirmed: bool = False       # the message is the sentence built from terms the artisan confirmed: do not ask the assist again
    # False = only translate: do not save this message as a buyer negotiation. The sample demo's inbox reads the same request
    # again on every load and language change; recording each read made one request look like several buyers waiting.
    record: bool = True


class ConfirmRequest(BaseModel):
    draft_id: int
    deal_id: Optional[int] = None
    confirmation_transcript: str = Field(default="", max_length=1000)
    engine_used: str = Field(default="", max_length=80)


class TranscribeRequest(BaseModel):
    audio_b64: str = Field(..., min_length=8, max_length=8_500_000)
    mime_type: str = "audio/webm"
    lang: str = "hi"


class ShopProfileRequest(BaseModel):
    shop_name: str = Field(default="", max_length=120)
    owner_name: str = Field(default="", max_length=100)
    city: str = Field(default="", max_length=80)
    upi_id: str = Field(default="", max_length=80)
    gstin: str = Field(default="", max_length=32)
    gst_percent: float = Field(default=0.0, ge=0.0, le=28.0)
    # Default floor (INR, per piece, all products). None = leave as is; 0 = remove it.
    price_floor: Optional[float] = Field(default=None, ge=0.0, le=10_000_000.0)
    # "My IDs": SELF-DECLARED tick boxes (artisan_card, pm_vishwakarma, gi_craft, udyam). Never checked, never "verified".
    declared_ids: Optional[Dict[str, bool]] = None


class BuyerDetailsRequest(BaseModel):
    """What the artisan knows about a buyer. Typed by the artisan, kept on this device, never checked by anyone."""
    buyer_name: str = Field(default="", max_length=80)
    buyer_place: str = Field(default="", max_length=80)
    buyer_note: str = Field(default="", max_length=300)


class FloorRequest(BaseModel):
    product: str = Field(default=FLOOR_ALL_PRODUCTS, max_length=80)  # "*" = every product
    amount: float = Field(..., gt=0.0, le=10_000_000.0)
    currency: Literal["INR", "USD"] = "INR"
    lang: str = "hi"


class BriefRequest(BaseModel):
    text: str = Field(..., min_length=3, max_length=2000)
    lang: str = "hi"


class BriefChoiceRequest(BaseModel):
    chosen_option: Literal["unit", "total"]
    lang: str = "hi"


class NewDealRequest(BaseModel):
    title: str = Field(default="New Buyer Deal", max_length=140)


class CreateOrderRequest(BaseModel):
    draft_id: int
    deal_id: Optional[int] = None


class DraftResponse(BaseModel):
    english_draft: str
    local_readback: str
    hindi_readback: str
    highlights: List[str]
    entities: Dict[str, Any]
    order_total: Optional[Dict[str, Any]] = None
    confidence_warning: Optional[str] = None
    mode: str
    glossary_applied: List[str]
    needs_clarification: bool
    lang: str = "hi"
    draft_id: Optional[int] = None
    deal_id: Optional[int] = None
    verification: Optional[Dict[str, Any]] = None
    price_check: Optional[Dict[str, Any]] = None
    confirm_choices: List[Dict[str, Any]] = Field(default_factory=list)
    # The reply the BUYER receives (in their language), with the English copy still in `english_draft`.
    reply_lang: Optional[str] = None
    reply_lang_note: Optional[str] = None
    reply_draft: Optional[str] = None
    reply_highlights: List[str] = Field(default_factory=list)
    verification_reply: Optional[Dict[str, Any]] = None
    # Set when this message was (or contained) a floor command: "650 se kam nahi" stored a floor.
    floor_saved: Optional[Dict[str, Any]] = None
    # A SUGGESTION only (LLM_ASSIST): a reading of words the rules could not place, already checked against what was said.
    # It is never applied: the client asks the artisan yes / no and only then sends a plain sentence through this same route.
    assist_suggestion: Optional[Dict[str, Any]] = None
    # LLM_REWORD: whether the model's wording was used, or why it was refused (the deterministic draft is shown instead).
    llm_reword: Optional[Dict[str, Any]] = None
    is_question: bool = False


class TTSRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=1500)
    lang: Literal["hi", "mr", "hr", "gu", "ta", "te", "bn", "kn", "ml", "en"] = "hi"


RATE_LIMITS: Dict[str, Tuple[int, int]] = {
    "tts": (int(os.getenv("RATE_LIMIT_TTS", "120")), 60),
    "llm": (int(os.getenv("RATE_LIMIT_LLM", "100")), 60),
    "general": (int(os.getenv("RATE_LIMIT_GENERAL", "240")), 60),
    "share": (int(os.getenv("RATE_LIMIT_SHARE", "30")), 60),  # creating and using single-thread share links
}
_rate_buckets: Dict[Tuple[str, str], Deque[float]] = defaultdict(deque)
_last_rate_prune = 0.0


def _client_ip(request: Request) -> str:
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


def _is_demo_mode() -> bool:
    return os.getenv("DEMO_MODE", "").strip().lower() in ("1", "true", "yes", "on")


def _landing_at_root() -> bool:
    """True when `/` should open the story page (landing.html) instead of the product. It is ON by default, so a plain
    local run, `make demo` and the Render URL all open on the story, with the product at `/app`. Only an explicit
    `LANDING_AT_ROOT=false` (or 0 / no / off) makes `/` the product again."""
    return os.getenv("LANDING_AT_ROOT", "").strip().lower() not in ("0", "false", "no", "off")


def _effective_rate_limit(bucket: str) -> Tuple[int, int]:
    limit, window = RATE_LIMITS[bucket]
    if _is_demo_mode() and limit > 0:
        return max(limit * 10, 1000), window
    return limit, window


def _enforce_rate_limit(request: Request, bucket: str) -> None:
    limit, window = _effective_rate_limit(bucket)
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


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _get_shop_profile(device_id: str) -> Dict[str, Any]:
    empty = {
        "shop_name": "",
        "owner_name": "",
        "city": "",
        "upi_id": "",
        "gstin": "",
        "gst_percent": 0.0,
    }
    if not device_id:
        return empty
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT shop_name, owner_name, city, upi_id, gstin, gst_percent FROM shop_profiles WHERE device_id = ?",
            (device_id,),
        ).fetchone()
    return dict(row) if row else empty


def _seller_from_profile(device_id: str) -> Optional[Dict[str, Any]]:
    """Who is selling, from the artisan's own saved profile. Everything here is self-declared: nothing is checked by anyone."""
    prof = _get_shop_profile(device_id)
    shop = str(prof.get("shop_name") or "").strip()
    owner = str(prof.get("owner_name") or "").strip()
    place = str(prof.get("city") or "").strip()
    name = shop or owner
    if not name and not place:
        return None
    return {
        "kind": "artisan", "name": name, "owner": owner if shop and owner and owner != shop else "",
        "craft": "", "place": place, "gstin": str(prof.get("gstin") or "").strip(),
        "note": "self-declared by the artisan; not verified",
    }


def _seller_from_sample(artisan: Dict[str, Any]) -> Dict[str, Any]:
    """The seller on an order made from a sample artisan's thread: the fictional artisan, never the device's own profile."""
    return {
        "kind": "sample", "name": str(artisan.get("name") or ""), "owner": "", "craft": str(artisan.get("craft") or ""),
        "place": str(artisan.get("cluster") or ""), "gstin": "",
        "note": "SAMPLE ARTISAN: fictional demo data",
    }


def _seller_from_json(raw: Any) -> Optional[Dict[str, Any]]:
    if not raw:
        return None
    try:
        data = json.loads(str(raw))
    except (TypeError, ValueError):
        return None
    if not isinstance(data, dict) or not (str(data.get("name") or "").strip() or str(data.get("place") or "").strip()):
        return None
    return {k: str(data.get(k) or "") for k in ("kind", "name", "owner", "craft", "place", "gstin", "note")}


def _seller_line(seller: Dict[str, Any]) -> str:
    """One line for the WhatsApp summary: Name (place) [SAMPLE ARTISAN, fictional]."""
    line = seller.get("name") or ""
    if seller.get("place"):
        line = f"{line} ({seller['place']})" if line else seller["place"]
    if seller.get("kind") == "sample":
        line += " [SAMPLE ARTISAN, fictional]"
    return line.strip()


def _get_floors(device_id: str) -> List[Dict[str, Any]]:
    """All price floors stored for this device (one per product + currency; "*" = every product)."""
    if not device_id:
        return []
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT product, currency, amount, source, updated_at FROM price_floors WHERE device_id = ? "
            "ORDER BY CASE WHEN product = '*' THEN 0 ELSE 1 END, product",
            (device_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def _set_floor(device_id: str, product: Optional[str], currency: str, amount: float, source: str) -> Dict[str, Any]:
    key = floor_norm_product(product)
    cur = "USD" if str(currency).upper() == "USD" else "INR"
    now = _now_iso()
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO price_floors (device_id, product, currency, amount, source, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(device_id, product, currency) DO UPDATE SET
                amount = excluded.amount, source = excluded.source, updated_at = excluded.updated_at
            """,
            (device_id, key, cur, float(amount), source, now),
        )
        conn.commit()
    return {"product": key, "currency": cur, "amount": float(amount), "source": source, "updated_at": now}


def _delete_floor(device_id: str, product: Optional[str], currency: str) -> int:
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute(
            "DELETE FROM price_floors WHERE device_id = ? AND product = ? AND currency = ?",
            (device_id, floor_norm_product(product), "USD" if str(currency).upper() == "USD" else "INR"),
        )
        conn.commit()
        return cur.rowcount


def _profile_for_compose(device_id: str) -> Dict[str, Any]:
    """Shop profile plus the price floors: what every draft/edit/choice is composed against."""
    return {**_get_shop_profile(device_id), "floors": _get_floors(device_id)}


def _apply_floor_command(
    device_id: str, cmd: Dict[str, Any], fallback_product: Optional[str], lang: str
) -> Dict[str, Any]:
    """Store the floor the artisan just spoke and describe it (spoken in their language + English)."""
    if not device_id:
        raise HTTPException(status_code=400, detail="Missing X-Device-Id header")
    product = cmd.get("product") or (fallback_product if fallback_product and fallback_product != "handcrafted order" else None)
    saved = _set_floor(device_id, product, cmd["currency"], cmd["amount"], "voice")
    said = floor_saved_text(saved["product"], saved["amount"], saved["currency"], lang)
    return {**saved, "spoken": said["spoken"], "english": said["english"]}


def _floor_only_response(saved: Dict[str, Any], lang: str, deal_id: Optional[int]) -> Dict[str, Any]:
    """A message that only set a floor: no quote is drafted; the app just says what it stored."""
    lang = lang if lang in SUPPORTED_LANGS else "hi"
    return {
        "english_draft": "",
        "local_readback": saved["spoken"],
        "hindi_readback": saved["spoken"],
        "highlights": [],
        "entities": {},
        "order_total": None,
        "confidence_warning": saved["english"],
        "mode": "local_fallback",
        "glossary_applied": [],
        "needs_clarification": True,
        "lang": lang,
        "draft_id": None,
        "deal_id": deal_id,
        "verification": None,
        "price_check": None,
        "confirm_choices": [],
        "floor_saved": saved,
    }


def _deal_title_from_entities(entities: Optional[Dict[str, Any]], fallback: str = "Buyer Negotiation") -> str:
    if not entities:
        return fallback
    parts = []
    prod = (entities.get("product") or "").strip()
    if prod and prod != "handcrafted order":
        parts.append(prod.title())
    if entities.get("quantity"):
        parts.append(str(entities["quantity"]))
    if entities.get("formatted_total"):
        parts.append(str(entities["formatted_total"]))
    elif entities.get("price"):
        parts.append(str(entities["price"]))
    return " • ".join(parts) if parts else fallback


def _ensure_deal(
    conn: sqlite3.Connection,
    device_id: str,
    deal_id: Optional[int],
    title: str = "Buyer Negotiation",
) -> int:
    if deal_id:
        row = conn.execute(
            "SELECT id FROM deals WHERE id = ? AND device_id = ?",
            (deal_id, device_id),
        ).fetchone()
        if row:
            return int(row[0])
    now = _now_iso()
    cur = conn.execute(
        """
        INSERT INTO deals (device_id, title, status, buyer_entities, latest_entities, latest_draft_id, total_inr, created_at, updated_at)
        VALUES (?, ?, 'negotiating', NULL, NULL, NULL, 0, ?, ?)
        """,
        (device_id, title, now, now),
    )
    return int(cur.lastrowid)


def _append_deal_turn(
    conn: sqlite3.Connection,
    *,
    deal_id: int,
    device_id: str,
    role: str,
    lang: str,
    primary_text: str,
    secondary_text: str = "",
    confirmed: int = 0,
    draft_id: Optional[int] = None,
) -> None:
    last = conn.execute(
        "SELECT id, role, primary_text FROM deal_turns WHERE deal_id = ? ORDER BY id DESC LIMIT 1",
        (deal_id,),
    ).fetchone()
    if last and last[1] == role and last[2] == primary_text:
        conn.execute(
            "UPDATE deal_turns SET secondary_text = ?, lang = ?, draft_id = COALESCE(?, draft_id) WHERE id = ?",
            (secondary_text, lang, draft_id, last[0]),
        )
        return
    conn.execute(
        """
        INSERT INTO deal_turns (deal_id, device_id, role, lang, primary_text, secondary_text, confirmed, draft_id, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (deal_id, device_id, role, lang, primary_text, secondary_text, confirmed, draft_id, _now_iso()),
    )


def _extract_total_inr(entities: Optional[Dict[str, Any]]) -> float:
    if not entities:
        return 0.0
    total_str = str(entities.get("total_price") or entities.get("price") or "")
    if not total_str.startswith("₹"):
        return 0.0
    m = re.search(r"(\d+(?:\.\d+)?)", total_str.replace(",", ""))
    return float(m.group(1)) if m else 0.0


@app.post("/api/tts")
async def synthesize_speech(req: TTSRequest, request: Request):
    _enforce_rate_limit(request, "tts")
    if edge_tts is None:
        raise HTTPException(status_code=502, detail="TTS unavailable: edge_tts not installed")
    voice = VOICE_MAP.get(req.lang, "hi-IN-SwaraNeural")
    communicate = edge_tts.Communicate(req.text, voice=voice, rate="-5%")

    async def audio_chunks():
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                yield chunk["data"]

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


@app.post("/api/transcribe")
async def transcribe_audio(req: TranscribeRequest, request: Request) -> Dict[str, Any]:
    _enforce_rate_limit(request, "llm")
    try:
        raw_b64 = req.audio_b64.split(",", 1)[-1]
        audio_bytes = base64.b64decode(raw_b64, validate=True)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid base64 audio payload")
    if len(audio_bytes) < 32:
        raise HTTPException(status_code=400, detail="Audio recording too short")
    if len(audio_bytes) > 6_000_000:
        raise HTTPException(status_code=413, detail="Audio recording too large")
    return await transcribe_audio_bytes(audio_bytes, mime_type=req.mime_type, lang=req.lang)


@app.get("/api/glossary")
def get_glossary(request: Request) -> Dict[str, Any]:
    _enforce_rate_limit(request, "general")
    return get_trade_glossary_terms()


@app.get("/api/health")
def get_health() -> Dict[str, Any]:
    return {
        "status": "ok",
        "engine_mode": "llm" if llm_config.llm_configured() else "rules",
        "tts_available": edge_tts is not None,
        "version": app.version,
        "demo_mode": _is_demo_mode(),
        # which text-model endpoint is configured: the HOST only, never the key, the path or the model's account
        "llm": {
            "configured": llm_config.llm_configured(), "host": llm_config.llm_host(),
            "assist": llm_config.assist_enabled(), "reword": llm_config.reword_enabled(),     # the two flags (both off by default)
            "assist_examples": assist_context.example_count() if llm_config.assist_enabled() and llm_config.examples_enabled() else 0,
        },
    }


@app.get("/api/status")
def get_status() -> Dict[str, Any]:
    has_key = llm_config.llm_configured()
    has_asr = bool(llm_config.asr_api_key())          # the speech endpoint has its own key: an LLM key does not switch it on
    return {
        "status": "ok",
        "openai_key_set": has_key,
        "asr_key_set": has_asr,
        "supported_languages": list(SUPPORTED_LANGS),
        "engine_label": (
            "Live LLM Mode (with Zero-Key fallback)"
            if has_key
            else "Zero-Key Local Engine (9 Indian Languages)"
        ),
    }


def _get_declared_ids(device_id: str) -> Dict[str, bool]:
    """The artisan's own tick boxes, always all four keys. They are claims, not facts we have checked."""
    ids = {key: False for key in ID_LABELS}
    if not device_id:
        return ids
    with sqlite3.connect(DB_PATH) as conn:
        for key, declared in conn.execute("SELECT id_key, declared FROM declared_ids WHERE device_id = ?", (device_id,)).fetchall():
            if key in ids:
                ids[key] = bool(declared)
    return ids


def _declared_labels(ids: Dict[str, bool]) -> List[str]:
    return [f"{ID_LABELS[k]} (self-declared)" for k, v in ids.items() if v and k in ID_LABELS]


def _profile_response(device_id: str) -> Dict[str, Any]:
    floors = _get_floors(device_id)
    default = next((f for f in floors if f["product"] == FLOOR_ALL_PRODUCTS and f["currency"] == "INR"), None)
    ids = _get_declared_ids(device_id)
    return {
        **_get_shop_profile(device_id),
        "price_floor": float(default["amount"]) if default else 0.0,
        "price_floors": floors,
        "declared_ids": ids,
        "declared_labels": _declared_labels(ids),
        "declared_ids_note": "self-declared by the artisan; not verified",
    }


@app.get("/api/profile")
def get_profile(
    request: Request,
    x_device_id: Optional[str] = Header(default=None, alias="X-Device-Id"),
) -> Dict[str, Any]:
    _enforce_rate_limit(request, "general")
    device_id = _clean_device_id(x_device_id)
    return _profile_response(device_id)


@app.put("/api/profile")
def update_profile(
    req: ShopProfileRequest,
    request: Request,
    x_device_id: Optional[str] = Header(default=None, alias="X-Device-Id"),
) -> Dict[str, Any]:
    _enforce_rate_limit(request, "general")
    device_id = _clean_device_id(x_device_id)
    if not device_id:
        raise HTTPException(status_code=400, detail="Missing X-Device-Id header")
    now = _now_iso()
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO shop_profiles (device_id, shop_name, owner_name, city, upi_id, gstin, gst_percent, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(device_id) DO UPDATE SET
                shop_name = excluded.shop_name,
                owner_name = excluded.owner_name,
                city = excluded.city,
                upi_id = excluded.upi_id,
                gstin = excluded.gstin,
                gst_percent = excluded.gst_percent,
                updated_at = excluded.updated_at
            """,
            (
                device_id,
                req.shop_name.strip(),
                req.owner_name.strip(),
                req.city.strip(),
                req.upi_id.strip(),
                req.gstin.strip().upper(),
                float(req.gst_percent),
                now,
            ),
        )
        conn.commit()
    if req.declared_ids is not None:
        unknown = [k for k in req.declared_ids if k not in ID_LABELS]
        if unknown:
            raise HTTPException(status_code=400, detail=f"Unknown id: {', '.join(unknown)}")
        with sqlite3.connect(DB_PATH) as conn:
            for key, value in req.declared_ids.items():
                conn.execute(
                    """
                    INSERT INTO declared_ids (device_id, id_key, declared, updated_at) VALUES (?, ?, ?, ?)
                    ON CONFLICT(device_id, id_key) DO UPDATE SET declared = excluded.declared, updated_at = excluded.updated_at
                    """,
                    (device_id, key, 1 if value else 0, now),
                )
            conn.commit()
    if req.price_floor is not None:
        if req.price_floor > 0:
            _set_floor(device_id, FLOOR_ALL_PRODUCTS, "INR", req.price_floor, "profile")
        else:
            _delete_floor(device_id, FLOOR_ALL_PRODUCTS, "INR")
    return _profile_response(device_id)


@app.get("/api/floors")
def list_floors(
    request: Request,
    x_device_id: Optional[str] = Header(default=None, alias="X-Device-Id"),
) -> Dict[str, Any]:
    _enforce_rate_limit(request, "general")
    return {"floors": _get_floors(_clean_device_id(x_device_id))}


@app.post("/api/floors")
def save_floor(
    req: FloorRequest,
    request: Request,
    x_device_id: Optional[str] = Header(default=None, alias="X-Device-Id"),
) -> Dict[str, Any]:
    """Set "never below X" for one product (or "*" for all) from the Shop Profile or a script."""
    _enforce_rate_limit(request, "general")
    device_id = _clean_device_id(x_device_id)
    if not device_id:
        raise HTTPException(status_code=400, detail="Missing X-Device-Id header")
    saved = _set_floor(device_id, req.product, req.currency, req.amount, "profile")
    lang = req.lang if req.lang in SUPPORTED_LANGS else "hi"
    said = floor_saved_text(saved["product"], saved["amount"], saved["currency"], lang)
    return {"saved": {**saved, "spoken": said["spoken"], "english": said["english"]}, "floors": _get_floors(device_id)}


@app.delete("/api/floors")
def remove_floor(
    request: Request,
    product: str = FLOOR_ALL_PRODUCTS,
    currency: str = "INR",
    x_device_id: Optional[str] = Header(default=None, alias="X-Device-Id"),
) -> Dict[str, Any]:
    _enforce_rate_limit(request, "general")
    device_id = _clean_device_id(x_device_id)
    if not device_id:
        raise HTTPException(status_code=400, detail="Missing X-Device-Id header")
    removed = _delete_floor(device_id, product, currency)
    return {"removed": removed, "floors": _get_floors(device_id)}


def _structured_terms_from_result(result: Dict[str, Any]) -> Tuple[Optional[float], Optional[str], Optional[float], Optional[str], str, Optional[float]]:
    entities = result.get("entities") or {}
    product_kw = (entities.get("product") or "handcrafted order").strip().lower() or "handcrafted order"
    draft_text = result.get("english_draft") or ""
    for snippet in verification_ignore_snippets(entities, result.get("lang") or "hi"):
        draft_text = draft_text.replace(snippet, " ")  # the buyer's dates are not our lead time
    terms = extract_terms(draft_text, "hi")
    q = terms.get("quantity")
    p = terms.get("price")
    # Fall back to entities if english_draft was customized
    if q is None and entities.get("quantity"):
        q = extract_terms(str(entities["quantity"]), "hi").get("quantity")
    if p is None and entities.get("price"):
        p = extract_terms(str(entities["price"]), "hi").get("price")
    lead_days = terms.get("lead_time_days")
    if lead_days is None and entities.get("timeline"):
        lead_days = extract_terms(str(entities["timeline"]), "hi").get("lead_time_days")
    is_lot_total = entities.get("price_scope") == "total" or bool(entities.get("needs_price_basis"))
    return (
        float(q["value"]) if q else None,
        str(q["unit"]) if q else None,
        None if is_lot_total else (float(p["value"]) if p else None),
        str(p["currency"]) if p else None,
        product_kw,
        float(lead_days) if lead_days is not None else None,
    )


def _attach_reply(
    result: Dict[str, Any],
    requested: str,
    profile: Dict[str, Any],
    spoken_text: str,
    carried_terms: Optional[Dict[str, Any]] = None,
) -> None:
    """Add the buyer-language reply (plus its own verification) next to the English copy."""
    ent = result.get("entities") or {}
    code, note = resolve_reply_lang(requested, ent)
    result["reply_lang"], result["reply_lang_note"] = code, note
    ent["reply_lang"] = code  # saved with the draft so history can re-render the reply
    if code not in REPLY_PACKS:  # English: the reply IS the English draft
        result["reply_draft"] = result["english_draft"]
        result["reply_highlights"] = list(result.get("highlights") or [])
        result["verification_reply"] = None
        return
    reply = compose_reply(ent, code, profile)
    result["reply_draft"], result["reply_highlights"] = reply["text"], reply["highlights"]
    result["verification_reply"] = verify_terms(
        spoken_text,
        reply["text"],
        result["local_readback"],
        result["lang"],
        carried_terms=carried_terms,
        ignore_snippets=verification_ignore_snippets(ent, result["lang"]) + reply["ignore"],
    )


def _save_draft_and_deal(
    transcript: str,
    result: Dict[str, Any],
    device_id: str = "",
    deal_id: Optional[int] = None,
    is_edit: bool = False,
) -> Tuple[int, Optional[int]]:
    now = _now_iso()
    entities_json = json.dumps(result.get("entities") or {}, ensure_ascii=False)
    qty_val, qty_unit, unit_price, currency, product_kw, lead_days = _structured_terms_from_result(result)
    with sqlite3.connect(DB_PATH) as conn:
        resolved_deal_id: Optional[int] = None
        if device_id:
            resolved_deal_id = _ensure_deal(
                conn,
                device_id,
                deal_id,
                title=_deal_title_from_entities(result.get("entities"), "Buyer Negotiation"),
            )
        cur = conn.execute(
            """
            INSERT INTO drafts (
                transcript, english_draft, hindi_readback, confirmed, mode, created_at, lang, entities, device_id, deal_id,
                qty_value, qty_unit, unit_price, currency, product_keyword, lead_time_days
            )
            VALUES (?, ?, ?, 0, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                transcript,
                result["english_draft"],
                result["local_readback"],
                result["mode"],
                now,
                result["lang"],
                entities_json,
                device_id,
                resolved_deal_id,
                qty_val,
                qty_unit,
                unit_price,
                currency,
                product_kw,
                lead_days,
            ),
        )
        draft_id = int(cur.lastrowid)
        if resolved_deal_id is not None:
            new_title = _deal_title_from_entities(result.get("entities"), "")
            total_inr = _extract_total_inr(result.get("entities"))
            conn.execute(
                """
                UPDATE deals
                SET latest_entities = ?,
                    latest_draft_id = ?,
                    total_inr = CASE WHEN ? > 0 THEN ? ELSE total_inr END,
                    title = CASE WHEN ? != '' THEN ? ELSE title END,
                    status = CASE WHEN status = 'confirmed' THEN 'negotiating' ELSE status END,
                    updated_at = ?
                WHERE id = ? AND device_id = ?
                """,
                (entities_json, draft_id, total_inr, total_inr, new_title, new_title, now, resolved_deal_id, device_id),
            )
            _append_deal_turn(
                conn,
                deal_id=resolved_deal_id,
                device_id=device_id,
                role="artisan",
                lang=result["lang"],
                primary_text=result["english_draft"],
                secondary_text=transcript,
                confirmed=0,
                draft_id=draft_id,
            )
        conn.commit()
        return draft_id, resolved_deal_id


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
    # "650 se kam nahi" is a floor, not a quantity of 650: store it before any quote parsing.
    floor_saved: Optional[Dict[str, Any]] = None
    floor_cmd = split_floor_command(transcript)
    if floor_cmd:
        floor_saved = _apply_floor_command(device_id, floor_cmd, None, req.lang)
        if not floor_cmd["has_terms"]:
            return _floor_only_response(floor_saved, req.lang, req.deal_id)
        transcript = floor_cmd["rest"]
    profile = _profile_for_compose(device_id)
    result = await generate_b2b_draft(
        transcript,
        req.lang,
        buyer_context=req.buyer_context,
        shop_profile=profile,
    )

    if result["needs_clarification"]:
        result["draft_id"] = None
        result["deal_id"] = req.deal_id
        result["verification"] = None
        result["price_check"] = None
        result["confirm_choices"] = []
    else:
        result["verification"] = verify_terms(
            transcript,
            result["english_draft"],
            result["local_readback"],
            result["lang"],
            carried_terms=carried_for_verification(req.buyer_context, result["entities"]),
            ignore_snippets=verification_ignore_snippets(result["entities"], result["lang"]),
        )
        _hold_verification(result)
        _, _, unit_price, currency, product_kw, _ = _structured_terms_from_result(result)
        result["price_check"] = evaluate_price_sanity(
            DB_PATH,
            device_id=device_id,
            product_keyword=product_kw,
            unit_price=unit_price,
            currency=currency,
            lang=result["lang"],
        )
        _hold_for_buyer_reading(result, _pending_buyer_reading(device_id, req.deal_id, req.buyer_context))
        result["assist_suggestion"] = await _second_opinion(req, transcript, result)
        result["confirm_choices"] = find_confirm_choices(
            result,
            result["lang"],
            careful_mode=req.careful_mode,
            ask_price_basis=True,
            ask_floor_guard=True, ask_sanity=True,
        )
        _attach_reply(result, req.reply_lang, profile, transcript, carried_for_verification(req.buyer_context, result["entities"]))
        draft_id, resolved_deal_id = _save_draft_and_deal(
            transcript, result, device_id=device_id, deal_id=req.deal_id, is_edit=False
        )
        result["draft_id"] = draft_id
        result["deal_id"] = resolved_deal_id
    result["floor_saved"] = floor_saved
    if result["needs_clarification"]:
        result["assist_suggestion"] = await _assist_for_draft(req, transcript, result)
    return result


def _pending_buyer_reading(device_id: str, deal_id: Optional[int], buyer_context: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """The buyer's message the second reader read differently, still waiting for the artisan's pick. The deal saved on the server
    is the truth when there is one; otherwise the buyer context the phone sent."""
    if device_id and deal_id:
        with sqlite3.connect(DB_PATH) as conn:
            row = conn.execute("SELECT buyer_entities FROM deals WHERE id = ? AND device_id = ?", (deal_id, device_id)).fetchone()
        if row:
            try:
                saved = json.loads(row[0]) if row[0] else {}
            except (TypeError, ValueError):
                saved = {}
            pending = saved.get("second_opinion") if isinstance(saved, dict) else None
            return pending if isinstance(pending, dict) and pending.get("canonical_text") else None
    pending = (buyer_context or {}).get("second_opinion") if isinstance(buyer_context, dict) else None
    return pending if isinstance(pending, dict) and pending.get("canonical_text") else None


def _hold_for_buyer_reading(result: Dict[str, Any], pending: Optional[Dict[str, Any]]) -> None:
    """Lock the reply (a `buyer_second_opinion` sanity hold, saved with the draft) while the buyer's reading is in doubt."""
    if not pending:
        return
    entities = result["entities"]
    entities["buyer_second_opinion"] = pending
    current = entities.get("sanity_check") or {}
    if not current.get("needs_confirm") or current.get("kind") == "unused_number":
        entities["sanity_check"] = sanity.evaluate(entities)     # a real arithmetic problem in the reply is still asked first
    _hold_verification(result)


async def _second_opinion(req: "DraftRequest", transcript: str, result: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Gemini as an independent second reader (LLM_ASSIST on): asked on every quote with a number. When it agrees, the verification
    says so; when it reads the quantity, price or lead time differently, the quote is LOCKED (a `second_opinion` sanity hold, saved
    with the draft so the server refuses to send it too) until the artisan picks a reading. Returns no separate suggestion card."""
    if req.assist_confirmed:
        return None
    decision = await llm_assist.assist_for_draft(transcript, req.lang, result, always=True)
    verification = result.get("verification")
    if decision.reason == "agrees_with_rules" and isinstance(verification, dict):
        verification["second_opinion"] = "agrees"
    if not decision.suggestion:
        return None
    sug = decision.suggestion
    entities = result["entities"]
    entities["second_opinion"] = {k: sug.get(k) for k in ("summary_en", "summary_local", "canonical_text")}
    pending = entities.get("sanity_check") or {}
    if not pending.get("needs_confirm") or pending.get("kind") in ("unused_number", "buyer_second_opinion"):
        entities["sanity_check"] = sanity.evaluate(entities)    # a real arithmetic problem is still asked first
    if isinstance(verification, dict):
        verification["second_opinion"] = "differs"
    _hold_verification(result)
    return None


async def _assist_for_draft(req: "DraftRequest", transcript: str, result: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The LLM assist for an artisan's words (LLM_ASSIST, off by default): the one rule lives in llm_assist.assist_for_draft, which the
    evaluation uses too. A suggestion only, never applied here. This runs inside /api/draft, behind the `llm` rate-limit bucket."""
    if req.assist_confirmed:
        return None
    return await llm_assist.suggest_for_draft(transcript, req.lang, result)


@app.post("/api/edit", response_model=DraftResponse)
async def edit_draft(
    req: EditRequest,
    request: Request,
    x_device_id: Optional[str] = Header(default=None, alias="X-Device-Id"),
) -> Dict[str, Any]:
    _enforce_rate_limit(request, "llm")
    instruction = req.instruction.strip()
    device_id = _clean_device_id(x_device_id)
    floor_saved: Optional[Dict[str, Any]] = None
    floor_cmd = split_floor_command(instruction)
    if floor_cmd:
        # "never below 650" while editing a quote: the floor applies to THIS quote's product (else all products).
        floor_saved = _apply_floor_command(device_id, floor_cmd, (req.previous_entities or {}).get("product"), req.lang)
        if not floor_cmd["has_terms"]:
            return _regenerate_response(
                req.previous_entities,
                lang=req.lang,
                reply_lang=req.reply_lang,
                deal_id=req.deal_id,
                device_id=device_id,
                profile=_profile_for_compose(device_id),
                save_label=f"[FLOOR:{floor_saved['product']}={floor_saved['amount']:g}]",
                floor_saved=floor_saved,
            )
        instruction = floor_cmd["rest"]
    profile = _profile_for_compose(device_id)
    result = await apply_voice_edit(
        instruction,
        req.previous_entities,
        req.previous_draft,
        req.lang,
        shop_profile=profile,
    )

    if result["needs_clarification"]:
        result["draft_id"] = None
        result["deal_id"] = req.deal_id
        result["verification"] = None
        result["price_check"] = None
        result["confirm_choices"] = []
    else:
        result["verification"] = verify_terms(
            instruction,
            result["english_draft"],
            result["local_readback"],
            result["lang"],
            carried_terms=req.previous_entities,
            ignore_snippets=verification_ignore_snippets(result["entities"], result["lang"]),
        )
        _hold_verification(result)
        _, _, unit_price, currency, product_kw, _ = _structured_terms_from_result(result)
        result["price_check"] = evaluate_price_sanity(
            DB_PATH,
            device_id=device_id,
            product_keyword=product_kw,
            unit_price=unit_price,
            currency=currency,
            lang=result["lang"],
        )
        result["confirm_choices"] = find_confirm_choices(
            result,
            result["lang"],
            careful_mode=req.careful_mode,
            ask_price_basis=True,
            ask_floor_guard=True, ask_sanity=True,
        )
        _attach_reply(result, req.reply_lang, profile, instruction, req.previous_entities)
        draft_id, resolved_deal_id = _save_draft_and_deal(
            f"[EDIT] {instruction}", result, device_id=device_id, deal_id=req.deal_id, is_edit=True
        )
        result["draft_id"] = draft_id
        result["deal_id"] = resolved_deal_id
    result["floor_saved"] = floor_saved
    return result


def _hold_verification(result: Dict[str, Any]) -> None:
    """V1: while a number that does not add up is unanswered, the terms are NOT marked verified (and the answer comes first)."""
    check = (result.get("entities") or {}).get("sanity_check")
    verification = result.get("verification")
    if check and check.get("needs_confirm") and isinstance(verification, dict):
        choice = sanity.build_choice(result["entities"], result.get("lang") or "hi") or {}
        verification["verified"] = False
        verification["sanity_hold"] = check["kind"]
        verification["summary"] = f"Check the numbers: {choice.get('question_en', '')}".strip()
        verification["spoken_warning"] = choice.get("spoken_question", "")


def _regenerate_response(
    entities: Dict[str, Any],
    *,
    lang: str,
    reply_lang: str,
    deal_id: Optional[int],
    device_id: str,
    profile: Dict[str, Any],
    save_label: str,
    floor_saved: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Re-compose the SAME terms (nothing re-parsed) with all checks: used after a forced choice or a new floor."""
    canon_spoken = canonical_terms_text(entities)
    result = regenerate_draft_from_entities(entities, raw_transcript=canon_spoken, lang=lang, shop_profile=profile)
    result["verification"] = verify_terms(
        canon_spoken,
        result["english_draft"],
        result["local_readback"],
        result["lang"],
        ignore_snippets=verification_ignore_snippets(result["entities"], result["lang"]),
    )
    _hold_verification(result)
    _, _, unit_price, currency, product_kw, _ = _structured_terms_from_result(result)
    result["price_check"] = evaluate_price_sanity(
        DB_PATH,
        device_id=device_id,
        product_keyword=product_kw,
        unit_price=unit_price,
        currency=currency,
        lang=result["lang"],
    )
    # Answering a confusable twin must not re-ask other twins, but the price basis and the floor still have to be answered.
    result["confirm_choices"] = find_confirm_choices(
        result, result["lang"], careful_mode=False, ask_price_basis=True, ask_floor_guard=True, ask_sanity=True
    )
    _attach_reply(result, reply_lang, profile, canon_spoken)
    draft_id, resolved_deal_id = _save_draft_and_deal(
        f"{save_label} {canon_spoken}",
        result,
        device_id=device_id,
        deal_id=deal_id,
        is_edit=True,
    )
    result["draft_id"] = draft_id
    result["deal_id"] = resolved_deal_id
    result["floor_saved"] = floor_saved
    return result


@app.post("/api/resolve-choice", response_model=DraftResponse)
def resolve_choice(
    req: ResolveChoiceRequest,
    request: Request,
    x_device_id: Optional[str] = Header(default=None, alias="X-Device-Id"),
) -> Dict[str, Any]:
    """Resolve a confusable-number forced choice and regenerate draft, readback, and verification."""
    _enforce_rate_limit(request, "general")
    device_id = _clean_device_id(x_device_id)
    updated_entities = apply_chosen_term(req.entities, req.chosen_term, req.chosen_value, req.chosen_option)
    return _regenerate_response(
        updated_entities,
        lang=req.lang,
        reply_lang=req.reply_lang,
        deal_id=req.deal_id,
        device_id=device_id,
        profile=_profile_for_compose(device_id),
        save_label=f"[CHOICE:{req.chosen_term}={req.chosen_option or req.chosen_value}]",
    )


@app.post("/api/reply")
def build_reply(
    req: ReplyRequest,
    request: Request,
    x_device_id: Optional[str] = Header(default=None, alias="X-Device-Id"),
) -> Dict[str, Any]:
    """Re-render the buyer reply for an existing draft in another reply language (no new draft is saved)."""
    _enforce_rate_limit(request, "general")
    profile = _get_shop_profile(_clean_device_id(x_device_id))
    spoken = canonical_terms_text(req.entities)
    result = regenerate_draft_from_entities(req.entities, raw_transcript=spoken, lang=req.lang, shop_profile=profile)
    _attach_reply(result, req.reply_lang, profile, spoken)
    keys = ("reply_lang", "reply_lang_note", "reply_draft", "reply_highlights", "verification_reply", "english_draft", "highlights")
    return {k: result.get(k) for k in keys}


@app.post("/api/readback")
def readback(
    req: ReadbackRequest,
    request: Request,
    x_device_id: Optional[str] = Header(default=None, alias="X-Device-Id"),
) -> Dict[str, Any]:
    _enforce_rate_limit(request, "general")
    device_id = _clean_device_id(x_device_id)
    profile = _get_shop_profile(device_id)
    text = render_readback(req.entities, req.lang, gst_percent=float(profile.get("gst_percent") or 0.0))
    lang = req.lang if req.lang in SUPPORTED_LANGS else "hi"
    return {"local_readback": text, "hindi_readback": text, "lang": lang}


def _last_confirmed_quote(device_id: str, deal_id: Optional[int]) -> Optional[Dict[str, Any]]:
    """The entities of the last quote the artisan CONFIRMED on this deal (this device only), or None.

    Used when the buyer just says yes: only a confirmed quote counts, never a draft that was not sent."""
    if not device_id or not deal_id:
        return None
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            "SELECT entities FROM drafts WHERE deal_id = ? AND device_id = ? AND confirmed = 1 AND entities IS NOT NULL "
            "ORDER BY id DESC LIMIT 1",
            (deal_id, device_id),
        ).fetchone()
    if not row or not row[0]:
        return None
    try:
        parsed = json.loads(row[0])
    except (TypeError, ValueError):
        return None
    return parsed if isinstance(parsed, dict) else None


def _last_thread_quote(device_id: str, thread_id: Optional[int]) -> Optional[Dict[str, Any]]:
    """The entities of the last confirmed quote on a sourcing thread (this device only), or None."""
    if not device_id or not thread_id:
        return None
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            "SELECT t.quote_json FROM threads t JOIN briefs b ON b.id = t.brief_id "
            "WHERE t.id = ? AND b.device_id = ? AND t.quote_json IS NOT NULL",
            (thread_id, device_id),
        ).fetchone()
    if not row or not row[0]:
        return None
    try:
        quote = json.loads(row[0])
    except (TypeError, ValueError):
        return None
    entities = quote.get("entities") if isinstance(quote, dict) else None
    return entities if isinstance(entities, dict) else None


@app.post("/api/translate-buyer")
async def translate_buyer(
    req: TranslateBuyerRequest,
    request: Request,
    x_device_id: Optional[str] = Header(default=None, alias="X-Device-Id"),
) -> Dict[str, Any]:
    _enforce_rate_limit(request, "llm")
    message = req.message.strip()
    if not message:
        raise HTTPException(status_code=400, detail="Empty buyer message")

    device_id = _clean_device_id(x_device_id)
    last_quote = _last_confirmed_quote(device_id, req.deal_id) or _last_thread_quote(device_id, req.thread_id)
    res = await translate_buyer_message(message, req.lang, last_quote=last_quote)
    # LLM_ASSIST: a message in a script the reader cannot read (it says so) may get a checked suggestion with its numbers. Never when
    # the reader's own doubt is "which number is the price": that is a question for the BUYER, and a guess confirmed by the artisan
    # would skip it. Runs inside this route's `llm` rate-limit bucket.
    res["assist_suggestion"] = None
    res["buyer_second_opinion"] = None
    if not req.assist_confirmed and llm_config.assist_enabled() and llm_assist.worth_asking(message):
        if res.get("buyer_intent_primary") == "unreadable":
            res["assist_suggestion"] = await llm_assist.suggest(message, req.lang, kind="buyer")
        elif not res.get("clarify_question_en"):
            # Second opinion on a readable buyer message (never when the reader is asking the BUYER which number is which).
            # When it differs, the reading is marked pending on the deal: every reply to this buyer is locked until the artisan picks.
            verdict, suggestion = await llm_assist.buyer_second_opinion(message, req.lang, res.get("buyer_entities"))
            if verdict in ("agrees", "differs"):
                res["buyer_second_opinion"] = verdict
            if suggestion:
                res["assist_suggestion"] = {**suggestion, "second_opinion": True}
                res["buyer_entities"] = {**(res.get("buyer_entities") or {}), "second_opinion": {
                    **{k: suggestion.get(k) for k in ("summary_en", "summary_local", "canonical_text")}, "message": message}}
    if device_id and req.record:
        with sqlite3.connect(DB_PATH) as conn:
            deal_id = _ensure_deal(
                conn,
                device_id,
                req.deal_id,
                title=_deal_title_from_entities(res.get("buyer_entities"), "Buyer Inquiry"),
            )
            # A later buyer message ("price is a bit high...") must not wipe an earlier deadline.
            prev_row = conn.execute(
                "SELECT buyer_entities FROM deals WHERE id = ? AND device_id = ?", (deal_id, device_id)
            ).fetchone()
            try:
                prev_need = (json.loads(prev_row[0]) or {}).get("buyer_need") if prev_row and prev_row[0] else None
            except (TypeError, ValueError):
                prev_need = None
            new_ent = res.get("buyer_entities") or {}
            if prev_need and not new_ent.get("buyer_need"):
                new_ent["buyer_need"] = {**prev_need, "carried": True}
                res["buyer_entities"] = new_ent
            buyer_ent_json = json.dumps(res.get("buyer_entities") or {}, ensure_ascii=False)
            new_title = _deal_title_from_entities(res.get("buyer_entities"), "")
            conn.execute(
                """
                UPDATE deals
                SET buyer_entities = ?,
                    title = CASE WHEN ? != '' THEN ? ELSE title END,
                    updated_at = ?
                WHERE id = ? AND device_id = ?
                """,
                (buyer_ent_json, new_title, new_title, _now_iso(), deal_id, device_id),
            )
            last_buyer = conn.execute(
                "SELECT primary_text FROM deal_turns WHERE deal_id = ? AND role = 'buyer' ORDER BY id DESC LIMIT 1", (deal_id,)
            ).fetchone()
            # the artisan settling a second opinion re-reads the SAME buyer message: not a new turn in the chat
            if not (req.assist_confirmed and last_buyer and last_buyer[0] == message):
                _append_deal_turn(
                    conn,
                    deal_id=deal_id,
                    device_id=device_id,
                    role="buyer",
                    lang=req.lang,
                    primary_text=message,
                    secondary_text=res.get("translated_text") or "",
                )
            conn.commit()
            res["deal_id"] = deal_id
    return res


@app.post("/api/confirm")
def confirm_draft(
    req: ConfirmRequest,
    request: Request,
    x_device_id: Optional[str] = Header(default=None, alias="X-Device-Id"),
) -> Dict[str, Any]:
    _enforce_rate_limit(request, "general")
    device_id = _clean_device_id(x_device_id)
    if device_id:
        # Server-side guard behind the locked Confirm button: a quote under the artisan's own floor
        # is never confirmed until they have explicitly said "yes, sell at this price".
        with sqlite3.connect(DB_PATH) as guard_conn:
            guard_row = guard_conn.execute(
                "SELECT entities FROM drafts WHERE id = ? AND device_id = ?", (req.draft_id, device_id)
            ).fetchone()
        try:
            guard_ent = json.loads(guard_row[0]) if guard_row and guard_row[0] else {}
        except (TypeError, ValueError):
            guard_ent = {}
        if isinstance(guard_ent, dict) and (guard_ent.get("floor_check") or {}).get("needs_confirm"):
            raise HTTPException(
                status_code=409,
                detail="This price is below your floor price. Confirm 'sell anyway' or change the price first.",
            )
        if isinstance(guard_ent, dict) and (guard_ent.get("sanity_check") or {}).get("needs_confirm"):
            raise HTTPException(status_code=409, detail="A number in this quote does not add up or looks wrong. Answer the question first.")
    ts = utc_and_ist_timestamps()
    conf_transcript = (req.confirmation_transcript or "").strip()
    conf_engine = (req.engine_used or "").strip() or "tap"
    with sqlite3.connect(DB_PATH) as conn:
        if device_id:
            conn.execute(
                """
                UPDATE drafts
                SET confirmed = 1,
                    confirmation_transcript = ?,
                    confirmation_engine = ?,
                    confirmed_at_utc = ?,
                    confirmed_at_ist = ?
                WHERE id = ? AND device_id = ?
                """,
                (conf_transcript, conf_engine, ts["utc"], ts["ist"], req.draft_id, device_id),
            )
            row = conn.execute(
                "SELECT deal_id, entities, english_draft, unit_price FROM drafts WHERE id = ? AND device_id = ?",
                (req.draft_id, device_id),
            ).fetchone()
            ent = None
            if row and row[1]:
                try:
                    ent = json.loads(row[1])
                except Exception:
                    ent = None
            if row and row[3] is None:
                qv, qu, up, cur, pkw, ld = _structured_terms_from_result(
                    {"entities": ent or {}, "english_draft": row[2] or ""}
                )
                conn.execute(
                    """
                    UPDATE drafts
                    SET qty_value = ?, qty_unit = ?, unit_price = ?, currency = ?, product_keyword = ?, lead_time_days = ?
                    WHERE id = ? AND device_id = ?
                    """,
                    (qv, qu, up, cur, pkw, ld, req.draft_id, device_id),
                )
            target_deal_id = req.deal_id or (row[0] if row else None)
            if target_deal_id:
                total_inr = _extract_total_inr(ent)
                conn.execute(
                    """
                    UPDATE deals
                    SET status = 'confirmed',
                        total_inr = CASE WHEN ? > 0 THEN ? ELSE total_inr END,
                        updated_at = ?
                    WHERE id = ? AND device_id = ?
                    """,
                    (total_inr, total_inr, ts["utc"], target_deal_id, device_id),
                )
                conn.execute(
                    "UPDATE deal_turns SET confirmed = 1 WHERE draft_id = ? AND device_id = ?",
                    (req.draft_id, device_id),
                )
        else:
            conn.execute(
                """
                UPDATE drafts
                SET confirmed = 1,
                    confirmation_transcript = ?,
                    confirmation_engine = ?,
                    confirmed_at_utc = ?,
                    confirmed_at_ist = ?
                WHERE id = ? AND device_id = ''
                """,
                (conf_transcript, conf_engine, ts["utc"], ts["ist"], req.draft_id),
            )
        conn.commit()
    return {
        "confirmed": True,
        "draft_id": req.draft_id,
        "confirmed_at_utc": ts["utc"],
        "confirmed_at_ist": ts["ist"],
    }


@app.get("/api/deals")
def list_deals(
    request: Request,
    x_device_id: Optional[str] = Header(default=None, alias="X-Device-Id"),
) -> Dict[str, Any]:
    _enforce_rate_limit(request, "general")
    device_id = _clean_device_id(x_device_id)
    if not device_id:
        return {"deals": [], "confirmed_count": 0, "confirmed_total_inr": 0}
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """
            SELECT id, title, status, total_inr, latest_draft_id, created_at, updated_at,
                   (SELECT COUNT(*) FROM deal_turns WHERE deal_id = deals.id) AS turn_count
            FROM deals
            WHERE device_id = ?
            ORDER BY updated_at DESC, id DESC
            LIMIT 12
            """,
            (device_id,),
        ).fetchall()
        stats = conn.execute(
            "SELECT COUNT(*), COALESCE(SUM(total_inr), 0) FROM deals WHERE device_id = ? AND status = 'confirmed'",
            (device_id,),
        ).fetchone()
    return {
        "deals": [dict(r) for r in rows],
        "confirmed_count": int(stats[0]) if stats else 0,
        "confirmed_total_inr": float(stats[1]) if stats else 0.0,
    }


@app.post("/api/deals")
def create_deal(
    req: NewDealRequest,
    request: Request,
    x_device_id: Optional[str] = Header(default=None, alias="X-Device-Id"),
) -> Dict[str, Any]:
    _enforce_rate_limit(request, "general")
    device_id = _clean_device_id(x_device_id)
    if not device_id:
        raise HTTPException(status_code=400, detail="Missing X-Device-Id header")
    with sqlite3.connect(DB_PATH) as conn:
        deal_id = _ensure_deal(conn, device_id, None, title=req.title.strip() or "New Buyer Deal")
        conn.commit()
    return {"deal_id": deal_id}


@app.get("/api/deals/{deal_id}")
def get_deal(
    deal_id: int,
    request: Request,
    x_device_id: Optional[str] = Header(default=None, alias="X-Device-Id"),
) -> Dict[str, Any]:
    _enforce_rate_limit(request, "general")
    device_id = _clean_device_id(x_device_id)
    if not device_id:
        raise HTTPException(status_code=400, detail="Missing X-Device-Id header")
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        deal_row = conn.execute(
            "SELECT * FROM deals WHERE id = ? AND device_id = ?",
            (deal_id, device_id),
        ).fetchone()
        if not deal_row:
            raise HTTPException(status_code=404, detail="Deal not found")
        turn_rows = conn.execute(
            "SELECT id, role, lang, primary_text, secondary_text, confirmed, draft_id, created_at "
            "FROM deal_turns WHERE deal_id = ? AND device_id = ? ORDER BY id ASC",
            (deal_id, device_id),
        ).fetchall()
    deal = dict(deal_row)
    for key in ("buyer_entities", "latest_entities"):
        raw = deal.get(key)
        try:
            deal[key] = json.loads(raw) if raw else None
        except Exception:
            deal[key] = None
    turns = []
    for t in turn_rows:
        item = dict(t)
        item["confirmed"] = bool(item["confirmed"])
        turns.append(item)
    return {"deal": deal, "turns": turns}


HISTORY_LIMIT = 8


# ---------------------------------------------------------------------------
# The artisan's own end (M14): who is waiting, which buyers, which orders
# ---------------------------------------------------------------------------
def _asked_from_entities(raw: Any) -> Dict[str, str]:
    """What a buyer asked for, in the buyer's own words (read from the saved entities, nothing invented)."""
    try:
        ent = json.loads(raw) if isinstance(raw, str) and raw else (raw if isinstance(raw, dict) else {})
    except (TypeError, ValueError):
        ent = {}
    if not isinstance(ent, dict):
        return {}
    out: Dict[str, str] = {}
    product = str(ent.get("product") or "").strip()
    if product and product != "handcrafted order":
        out["product"] = product
    if ent.get("quantity"):
        out["quantity"] = str(ent["quantity"])
    price = ent.get("formatted_total") or ent.get("price")
    if price:
        out["price"] = str(price)
        out["price_scope"] = "total" if ent.get("price_scope") == "total" else "unit"
    deadline = ent.get("deadline_label") or ent.get("timeline")
    if deadline:
        out["deadline"] = str(deadline)
    return out


def _is_sample_order(row: Any) -> bool:
    """A sample order: scripted by a sample artisan (SIMULATED), or made while a person played a fictional sample artisan."""
    seller = _seller_from_json(row["seller"] if "seller" in row.keys() else "")
    return str(row["engine_used"] or "").upper().startswith("SIMULATED") or bool(seller and seller["kind"] == "sample")


def _price_text(value: Any, currency: str) -> str:
    sym = {"USD": "$", "EUR": "€", "GBP": "£"}.get(str(currency or "INR").upper(), "₹")
    if value is None:
        return "As agreed"
    num = float(value)
    return f"{sym}{int(num) if num.is_integer() else f'{num:g}'}"


@app.get("/artisan", include_in_schema=False)
def serve_artisan() -> FileResponse:
    return FileResponse(STATIC_DIR / "artisan.html", headers={"Cache-Control": "no-cache"})


@app.get("/api/artisan/overview")
def artisan_overview(
    request: Request,
    x_device_id: Optional[str] = Header(default=None, alias="X-Device-Id"),
) -> Dict[str, Any]:
    """Everything the artisan's home page shows, in one read: the buyers (one per saved negotiation), who is waiting for a
    reply, and the confirmed orders. Device-scoped like every other list; nothing here is invented."""
    _enforce_rate_limit(request, "general")
    device_id = _clean_device_id(x_device_id)
    out: Dict[str, Any] = {
        "profile": None,
        "summary": {"buyers": 0, "sample_buyers": 0, "needs_reply": 0, "open_deals": 0, "orders": 0, "orders_total_inr": 0.0, "simulated_orders": 0},
        "buyers": [], "orders": [], "sample_data_note": "Orders marked SIMULATED come from the sample demo, not from a real trade.",
    }
    if not device_id:
        return out
    seller = _seller_from_profile(device_id)
    if seller:
        out["profile"] = {"name": seller["name"], "place": seller["place"]}
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        deals = conn.execute(
            """
            SELECT id, title, status, buyer_entities, latest_entities, total_inr, created_at, updated_at,
                   buyer_name, buyer_place, buyer_note
            FROM deals WHERE device_id = ? ORDER BY updated_at DESC, id DESC LIMIT 100
            """,
            (device_id,),
        ).fetchall()
        turns_by_deal: Dict[int, List[sqlite3.Row]] = {}
        if deals:
            marks = ",".join("?" for _ in deals)
            for t in conn.execute(
                f"SELECT deal_id, role, lang, primary_text, secondary_text, created_at FROM deal_turns "
                f"WHERE device_id = ? AND deal_id IN ({marks}) ORDER BY id ASC",
                (device_id, *[d["id"] for d in deals]),
            ).fetchall():
                turns_by_deal.setdefault(int(t["deal_id"]), []).append(t)
        order_rows = conn.execute(
            """
            SELECT order_id, deal_id, product, quantity, unit_price, currency, total_amount, formatted_total,
                   lead_time, delivery_by, created_at, confirmed_at_utc, confirmed_at_ist, engine_used,
                   device_id_hash, terms_fingerprint, receipt_ref, seller
            FROM orders WHERE device_id = ? ORDER BY created_at DESC, rowid DESC LIMIT 100
            """,
            (device_id,),
        ).fetchall()
        # The headline numbers are REAL orders only. A sample order is listed and tagged but counted apart: one scripted by a
        # sample artisan (engine SIMULATED) and one a person typed while playing a fictional sample artisan (seller kind "sample").
        not_sample = "UPPER(engine_used) NOT LIKE 'SIMULATED%' AND seller NOT LIKE '%\"kind\": \"sample\"%'"
        totals = conn.execute(
            "SELECT COUNT(*), COALESCE(SUM(CASE WHEN UPPER(currency) = 'INR' THEN total_amount ELSE 0 END), 0) "
            f"FROM orders WHERE device_id = ? AND {not_sample}",
            (device_id,),
        ).fetchone()
        simulated_count = conn.execute(
            f"SELECT COUNT(*) FROM orders WHERE device_id = ? AND NOT ({not_sample})", (device_id,)
        ).fetchone()[0]
        thread_rows = conn.execute(
            """
            SELECT t.quote_json, t.messages_json, b.text, b.entities_json FROM threads t JOIN briefs b ON b.id = t.brief_id
            WHERE b.device_id = ? ORDER BY t.id DESC LIMIT 300
            """,
            (device_id,),
        ).fetchall()

    request_of_order: Dict[str, str] = {}      # an order made from a sourcing request is labelled with that request
    sample_request_texts: set = set()           # what a sourcing request told the artisan (on this device that is the sample demo)
    for tr in thread_rows:
        try:
            oid = ((json.loads(tr["quote_json"]) if tr["quote_json"] else None) or {}).get("order", {}).get("order_id")
        except (TypeError, ValueError, AttributeError):
            oid = None
        if oid:
            request_of_order[str(oid)] = " ".join(str(tr["text"] or "").split())[:80]
        try:                                    # the request itself, as the artisan is shown it (the inbox and the desk read this text)
            stored = json.loads(tr["entities_json"] or "{}")
            shown = stored.get("buyer_message_en") or (buyer_message_en(stored["brief"]) if stored.get("brief") else "")
            if str(shown).strip():
                sample_request_texts.add(" ".join(str(shown).split()))
        except (TypeError, ValueError, KeyError, AttributeError):
            pass
        try:                                    # and the buyer's follow-ups on that request
            for msg in json.loads(tr["messages_json"] or "[]"):
                if isinstance(msg, dict) and msg.get("role") == "buyer" and str(msg.get("text") or "").strip():
                    sample_request_texts.add(" ".join(str(msg["text"]).split()))
        except (TypeError, ValueError):
            pass

    def _first_buyer_text(deal_id: int) -> str:
        for t in turns_by_deal.get(deal_id, []):
            if t["role"] == "buyer" and str(t["primary_text"] or "").strip():
                return " ".join(str(t["primary_text"]).split())
        return ""

    # A negotiation whose first message is a sourcing request's own message is the SAMPLE demo's request, read again by the
    # desk each time it loads (a reload, Back): not a buyer waiting for a reply. Keep the one that got furthest, drop the copies.
    sample_deal_of: Dict[int, str] = {}
    best_sample: Dict[str, tuple] = {}
    for d in deals:
        text = _first_buyer_text(int(d["id"]))
        if text and text in sample_request_texts:
            sample_deal_of[int(d["id"])] = text
            turns = turns_by_deal.get(int(d["id"]), [])
            score = (1 if (d["status"] == "confirmed" or any(t["role"] != "buyer" for t in turns)) else 0, str(d["updated_at"] or ""), int(d["id"]))
            if text not in best_sample or score > best_sample[text][0]:
                best_sample[text] = (score, int(d["id"]))
    dropped_copies = {did for did, text in sample_deal_of.items() if best_sample[text][1] != did}

    def _first_buyer_words(deal_id: int) -> str:
        for t in turns_by_deal.get(deal_id, []):
            if t["role"] == "buyer" and str(t["primary_text"] or "").strip():
                words = " ".join(str(t["primary_text"]).split())
                return words if len(words) <= 48 else words[:48].rsplit(" ", 1)[0] + "…"      # cut between words, not in one
        return ""

    def _buyer_label(d: sqlite3.Row) -> str:
        """The name the artisan gave, else the deal's title; a title that is only a price ("$2") is no name, so use the buyer's own first words."""
        name = str(d["buyer_name"] or "").strip()
        title = str(d["title"] or "").strip()
        if name:
            return name
        if title and re.search(r"[^\W\d_]", title):
            return title
        return _first_buyer_words(int(d["id"])) or title

    label_of_deal = {int(d["id"]): _buyer_label(d) for d in deals}
    orders_by_deal: Dict[int, List[sqlite3.Row]] = {}
    for o in order_rows:
        if o["deal_id"]:
            orders_by_deal.setdefault(int(o["deal_id"]), []).append(o)

    buyers = []
    for d in deals:
        if int(d["id"]) in dropped_copies:
            continue
        turns = turns_by_deal.get(int(d["id"]), [])
        last = turns[-1] if turns else None
        mine = orders_by_deal.get(int(d["id"]), [])
        is_sample = int(d["id"]) in sample_deal_of
        buyers.append({
            "deal_id": int(d["id"]),
            "label": label_of_deal[int(d["id"])] or "Buyer",
            "title": str(d["title"] or ""),
            "buyer_name": str(d["buyer_name"] or ""), "buyer_place": str(d["buyer_place"] or ""), "buyer_note": str(d["buyer_note"] or ""),
            "status": str(d["status"] or "negotiating"),
            "sample": is_sample,
            "needs_reply": bool(not is_sample and last and last["role"] == "buyer" and d["status"] != "confirmed"),
            "updated_at": str(d["updated_at"] or ""),
            "message_count": len(turns),
            "last_text": " ".join(str(last["primary_text"] or "").split())[:160] if last else "",
            "last_text_local": " ".join(str(last["secondary_text"] or "").split())[:160] if last else "",
            "last_role": str(last["role"]) if last else "",
            "last_lang": str(last["lang"]) if last else "",
            "asked": _asked_from_entities(d["buyer_entities"]),
            "latest_quote": _asked_from_entities(d["latest_entities"]),
            "orders": len(mine),
            "orders_total_inr": float(sum(
                float(o["total_amount"] or 0) for o in mine
                if str(o["currency"] or "INR").upper() == "INR" and not _is_sample_order(o)
            )),
        })
    buyers.sort(key=lambda b: (not b["needs_reply"], ""))      # stable: those waiting for a reply first, the rest stay newest first

    orders = []
    for o in order_rows:
        row = dict(o)
        engine = str(row.get("engine_used") or "")
        seller_obj = _seller_from_json(row.get("seller"))
        label = label_of_deal.get(int(row["deal_id"])) if row.get("deal_id") else ""
        orders.append({
            "order_id": row["order_id"], "order_url": f"/order/{row['order_id']}",
            "deal_id": int(row["deal_id"]) if row.get("deal_id") else None,
            "buyer_label": label or request_of_order.get(str(row["order_id"]), ""),
            "product": row["product"], "quantity": row["quantity"],
            "unit_price_display": _price_text(row["unit_price"], row["currency"]), "currency": row["currency"],
            "formatted_total": row["formatted_total"], "lead_time": row["lead_time"], "delivery_by": row["delivery_by"],
            "created_at": row["created_at"], "confirmed_at_ist": row["confirmed_at_ist"], "receipt_ref": row["receipt_ref"],
            "simulated": engine.upper().startswith("SIMULATED"),
            "sample": _is_sample_order(row),                    # simulated, or sold by a fictional sample artisan: never in the real numbers
            "verified": bool(verify_order_fingerprint(row)["verified"]),
            "seller": seller_obj,
        })

    out["buyers"] = buyers
    out["orders"] = orders
    out["summary"] = {
        "buyers": sum(1 for b in buyers if not b["sample"]),
        "sample_buyers": sum(1 for b in buyers if b["sample"]),
        "needs_reply": sum(1 for b in buyers if b["needs_reply"]),
        "open_deals": sum(1 for b in buyers if b["status"] != "confirmed" and not b["sample"]),
        "orders": int(totals[0]) if totals else 0,
        "orders_total_inr": float(totals[1]) if totals else 0.0,
        "simulated_orders": int(simulated_count or 0),
    }
    return out


@app.put("/api/deals/{deal_id}/buyer")
def update_buyer_details(
    deal_id: int,
    req: BuyerDetailsRequest,
    request: Request,
    x_device_id: Optional[str] = Header(default=None, alias="X-Device-Id"),
) -> Dict[str, Any]:
    """Save what the artisan knows about this buyer (name or company, place, a private note). Device-scoped."""
    _enforce_rate_limit(request, "general")
    device_id = _clean_device_id(x_device_id)
    if not device_id:
        raise HTTPException(status_code=400, detail="Missing X-Device-Id header")
    name = " ".join(req.buyer_name.split())
    place = " ".join(req.buyer_place.split())
    note = req.buyer_note.strip()
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute(
            "UPDATE deals SET buyer_name = ?, buyer_place = ?, buyer_note = ?, updated_at = updated_at WHERE id = ? AND device_id = ?",
            (name, place, note, deal_id, device_id),
        )
        conn.commit()
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Deal not found")
    return {"deal_id": deal_id, "buyer_name": name, "buyer_place": place, "buyer_note": note}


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

    profile = _get_shop_profile(device_id)
    gst_percent = float(profile.get("gst_percent") or 0.0)

    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT id, transcript, english_draft, hindi_readback, lang, confirmed, mode, created_at, entities, deal_id "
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
        if entities is None:
            recovered = recover_history_context(item["transcript"], item["english_draft"])
            entities, glossary = recovered["entities"], recovered["glossary_applied"]
        elif not item["transcript"].startswith("[EDIT]"):
            glossary = recover_history_context(item["transcript"], item["english_draft"])["glossary_applied"]

        item["confirmed"] = bool(item["confirmed"])
        item["local_readback"] = item["hindi_readback"]
        item["entities"] = entities
        item["highlights"] = highlights_for(entities, gst_percent=gst_percent) if entities else []
        item["glossary_applied"] = glossary
        reply_code = (entities or {}).get("reply_lang")
        if entities and reply_code in REPLY_PACKS:  # a quote sent in the buyer's language reloads in it too
            item["reply_lang"] = reply_code
            item["reply_draft"] = (compose_reply(entities, reply_code) or {}).get("text")
        items.append(item)
    return {"items": items}


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "X-Frame-Options": "SAMEORIGIN",
}


@app.middleware("http")
async def static_no_cache(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/static/"):
        response.headers.setdefault("Cache-Control", "no-cache")
    # V1: the same three headers on every response. SAMEORIGIN (not DENY) because the two-sided demo embeds /app in same-origin iframes.
    for name, value in SECURITY_HEADERS.items():
        response.headers.setdefault(name, value)
    return response


@app.post("/api/orders")
def create_order(
    req: CreateOrderRequest,
    request: Request,
    x_device_id: Optional[str] = Header(default=None, alias="X-Device-Id"),
) -> Dict[str, Any]:
    """Create an order confirmation record from a device-scoped confirmed draft."""
    _enforce_rate_limit(request, "general")
    device_id = _clean_device_id(x_device_id)
    if not device_id:
        raise HTTPException(status_code=400, detail="Missing X-Device-Id header")
    return _create_order_from_draft(device_id, req.draft_id, req.deal_id, str(request.base_url).rstrip("/"))


def _create_order_from_draft(
    device_id: str, draft_id: int, deal_id: Optional[int], base_url: str, seller: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """The one place an order, its fingerprint and its receipt reference are made (used by /api/orders and
    by accepting a quote in a sourcing thread)."""
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            """
            SELECT id, confirmed, transcript, entities, english_draft, deal_id,
                   qty_value, qty_unit, unit_price, currency, product_keyword, lead_time_days,
                   confirmation_transcript, confirmation_engine, confirmed_at_utc, confirmed_at_ist
            FROM drafts
            WHERE id = ? AND device_id = ?
            """,
            (draft_id, device_id),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Confirmed quote not found for this device")
        if int(row["confirmed"] or 0) != 1:
            raise HTTPException(status_code=400, detail="Quote must be confirmed by the artisan before creating an order")

        ent: Dict[str, Any] = {}
        if row["entities"]:
            try:
                parsed = json.loads(row["entities"])
                if isinstance(parsed, dict):
                    ent = parsed
            except Exception:
                ent = {}

        if ent.get("needs_price_basis"):
            # The quote's price is still "per piece or total?": any order total would be a guess.
            raise HTTPException(
                status_code=400,
                detail="Answer 'per piece or total?' for this quote before creating the order",
            )

        if (ent.get("floor_check") or {}).get("needs_confirm"):
            raise HTTPException(
                status_code=400,
                detail="This quote is below your floor price and was never confirmed as 'sell anyway'",
            )

        if (ent.get("sanity_check") or {}).get("needs_confirm"):
            raise HTTPException(
                status_code=400,
                detail="A number in this quote does not add up or looks wrong and was never confirmed",
            )

        product = str(ent.get("product") or row["product_keyword"] or "Handcrafted Order").strip()
        if product == "handcrafted order":
            product = "Handcrafted Order"
        else:
            product = product.title()

        quantity = str(ent.get("quantity") or "").strip()
        if not quantity and row["qty_value"] is not None:
            qv = float(row["qty_value"])
            q_num = str(int(qv)) if qv.is_integer() else f"{qv:g}"
            qu = str(row["qty_unit"] or "piece")
            quantity = f"{q_num} {qu if q_num == '1' or qu == 'kg' else qu + 's'}"
        if not quantity:
            quantity = "As agreed"

        currency = str(row["currency"] or "").strip().upper()
        if not currency:
            currency = "USD" if str(ent.get("price") or "").startswith("$") else "INR"

        unit_price = float(row["unit_price"]) if row["unit_price"] is not None else None
        qty_val = float(row["qty_value"]) if row["qty_value"] is not None else None

        formatted_total = str(ent.get("formatted_total") or "").strip()
        total_amount: Optional[float] = None
        if qty_val is not None and unit_price is not None:
            total_amount = round(qty_val * unit_price, 2)
        if not formatted_total:
            if total_amount is not None:
                sym = "$" if currency == "USD" else ("€" if currency == "EUR" else ("£" if currency == "GBP" else "₹"))
                t_str = str(int(total_amount)) if total_amount.is_integer() else f"{total_amount:,.2f}"
                formatted_total = f"{sym}{t_str}"
            else:
                formatted_total = str(ent.get("price") or "As agreed")

        lead_time = str(ent.get("timeline") or "").strip()
        if not lead_time and row["lead_time_days"] is not None:
            ld = float(row["lead_time_days"])
            lead_time = f"{int(ld) if ld.is_integer() else ld:g} days"
        if not lead_time:
            lead_time = "As agreed"

        # Delivery date (a material contract term, so it is part of the tamper-evident fingerprint).
        delivery_by = delivery_terms_for_order(ent).strip()

        prof = _get_shop_profile(device_id)
        seller_obj = seller or _seller_from_profile(device_id)
        # A fictional sample artisan has no UPI: the device's own one is never printed under their name
        upi_id = "" if (seller_obj and seller_obj.get("kind") == "sample") else str(prof.get("upi_id") or "").strip()
        payment_details = (
            f"UPI ID: {upi_id} (or Bank Transfer upon dispatch)"
            if upi_id
            else "Bank Transfer / UPI (To be shared directly by the artisan)"
        )

        order_id = str(uuid.uuid4())
        ts = utc_and_ist_timestamps()
        now = ts["utc"]
        confirmed_at_utc = str(row["confirmed_at_utc"] or "").strip() or ts["utc"]
        confirmed_at_ist = str(row["confirmed_at_ist"] or "").strip() or ts["ist"]
        conf_transcript = str(row["confirmation_transcript"] or "").strip() or str(row["transcript"] or "").strip()
        engine_used = str(row["confirmation_engine"] or "").strip() or "Artisan Desk"
        device_id_hash = hash_device_id(device_id)
        canonical_terms = canonical_order_terms(
            product=product,
            quantity=quantity,
            price=unit_price,
            currency=currency,
            lead_time=lead_time,
            total=formatted_total,
            delivery_by=delivery_by,
        )
        terms_fingerprint = compute_terms_fingerprint(canonical_terms)
        receipt_ref = compute_receipt_ref(order_id, terms_fingerprint)
        target_deal_id = deal_id or row["deal_id"]

        conn.execute(
            """
            INSERT INTO orders (
                order_id, device_id, draft_id, deal_id, product, quantity, qty_value,
                unit_price, currency, total_amount, formatted_total, lead_time, payment_details, created_at,
                confirmation_transcript, confirmed_at_utc, confirmed_at_ist, engine_used,
                device_id_hash, terms_fingerprint, receipt_ref, delivery_by, seller
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                order_id,
                device_id,
                draft_id,
                target_deal_id,
                product,
                quantity,
                qty_val,
                unit_price,
                currency,
                total_amount,
                formatted_total,
                lead_time,
                payment_details,
                now,
                conf_transcript,
                confirmed_at_utc,
                confirmed_at_ist,
                engine_used,
                device_id_hash,
                terms_fingerprint,
                receipt_ref,
                delivery_by,
                json.dumps(seller_obj, ensure_ascii=False) if seller_obj else "",
            ),
        )
        if target_deal_id:
            conn.execute(
                "UPDATE deals SET status = 'confirmed', updated_at = ? WHERE id = ? AND device_id = ?",
                (now, target_deal_id, device_id),
            )
        conn.commit()

    order_url = f"/order/{order_id}"
    full_order_url = f"{base_url}{order_url}"
    sym = "$" if currency == "USD" else ("€" if currency == "EUR" else ("£" if currency == "GBP" else "₹"))
    unit_price_str = (
        f"{sym}{int(unit_price) if unit_price.is_integer() else f'{unit_price:g}'}"
        if unit_price is not None
        else "As agreed"
    )
    summary_text = (
        f"Order Confirmed ({order_id[:8]})\n"
        + (f"Seller: {_seller_line(seller_obj)}\n" if seller_obj else "")
        + f"Product: {product}\n"
        f"Quantity: {quantity}\n"
        f"Unit Price: {unit_price_str} ({currency})\n"
        f"Total: {formatted_total}\n"
        f"Lead Time: {lead_time}\n"
        + (f"Delivery By: {delivery_by}\n" if delivery_by else "")
        + f"Receipt Ref: {receipt_ref}\n"
        f"Proforma Order: {full_order_url}"
    )
    return {
        "order_id": order_id,
        "order_url": order_url,
        "product": product,
        "quantity": quantity,
        "unit_price": unit_price,
        "unit_price_display": unit_price_str,
        "currency": currency,
        "formatted_total": formatted_total,
        "lead_time": lead_time,
        "delivery_by": delivery_by,
        "payment_details": payment_details,
        "created_at": now,
        "confirmed_at_utc": confirmed_at_utc,
        "confirmed_at_ist": confirmed_at_ist,
        "engine_used": engine_used,
        "device_id_hash": device_id_hash,
        "terms_fingerprint": terms_fingerprint,
        "receipt_ref": receipt_ref,
        "seller": seller_obj,
        "summary_text": summary_text,
        "whatsapp_url": f"https://wa.me/?text={quote(summary_text)}",
    }


@app.get("/api/orders/{order_id}/verify")
def verify_order_receipt(order_id: str, request: Request) -> Dict[str, Any]:
    """Verify whether stored receipt SHA-256 fingerprint still matches canonical order terms."""
    _enforce_rate_limit(request, "general")
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            """
            SELECT order_id, product, quantity, unit_price, currency, formatted_total,
                   lead_time, created_at, confirmed_at_utc, confirmed_at_ist,
                   engine_used, device_id_hash, terms_fingerprint, receipt_ref, delivery_by
            FROM orders
            WHERE order_id = ?
            """,
            (order_id,),
        ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Order not found")
    return verify_order_fingerprint(dict(row))


def _safe_back_path(raw: Optional[str]) -> str:
    val = (raw or "").strip()
    if val.startswith("/") and not val.startswith("//") and "\\" not in val and "\r" not in val and "\n" not in val:
        return val
    return "/demo"


@app.get("/order/{order_id}", response_class=HTMLResponse)
def get_order_confirmation_page(order_id: str, request: Request, back: Optional[str] = None) -> HTMLResponse:
    """Server-rendered, print-friendly one-page proforma order confirmation."""
    _enforce_rate_limit(request, "general")
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            """
            SELECT order_id, product, quantity, unit_price, currency, formatted_total,
                   lead_time, payment_details, created_at, confirmation_transcript,
                   confirmed_at_utc, confirmed_at_ist, engine_used, device_id_hash,
                   terms_fingerprint, receipt_ref, delivery_by, device_id, seller
            FROM orders
            WHERE order_id = ?
            """,
            (order_id,),
        ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Order not found")

    row_dict = dict(row)
    currency = str(row_dict["currency"] or "INR").upper()
    sym = "$" if currency == "USD" else ("€" if currency == "EUR" else ("£" if currency == "GBP" else "₹"))
    up = row_dict["unit_price"]
    unit_price_str = (
        f"{sym}{int(up) if float(up).is_integer() else f'{float(up):g}'}"
        if up is not None
        else "As agreed"
    )
    created_raw = str(row_dict["confirmed_at_utc"] or row_dict["created_at"] or "")
    date_display = created_raw[:10] if len(created_raw) >= 10 else created_raw
    receipt_ref = str(row_dict["receipt_ref"] or row_dict["order_id"][:8])
    verify_res = verify_order_fingerprint(row_dict)
    receipt_blocks = render_receipt_stamp_and_box(row_dict, verify_res)
    engine_text = str(row_dict.get("engine_used") or "")
    declared = [] if (engine_text.upper().startswith("SIMULATED") or "share link" in engine_text) else _declared_labels(
        _get_declared_ids(str(row_dict.get("device_id") or ""))
    )
    ids_line = (
        "<p><strong>Artisan IDs (self-declared, not verified by anyone):</strong> " + html.escape(", ".join(declared)) + "</p>"
        if declared else ""
    )
    seller = _seller_from_json(row_dict.get("seller"))
    seller_html = ""
    if seller:
        seller_lines = [f"<strong>Seller:</strong> {html.escape(seller['name'] or seller['place'])}"]
        if seller["kind"] == "sample":
            seller_lines[0] += ' <span class="sample-tag">SAMPLE ARTISAN · fictional demo data</span>'
        if seller["owner"]:
            seller_lines.append("Owner: " + html.escape(seller["owner"]))
        if seller["craft"]:
            seller_lines.append("Craft: " + html.escape(seller["craft"]))
        if seller["place"] and seller["name"]:
            seller_lines.append("Place: " + html.escape(seller["place"]))
        if seller["gstin"]:
            seller_lines.append("GSTIN (typed in by the seller; Vyapar-Voice does not check it): " + html.escape(seller["gstin"]))
        seller_html = '<div class="seller-box">' + "<br />".join(seller_lines) + "</div>"
    sub_line = (
        "SIMULATED demo record: a sample artisan's scripted reply, not a real trade"
        if str(row_dict.get("engine_used") or "").upper().startswith("SIMULATED")
        else "Vyapar-Voice Verified B2B Trade Record"
    )

    base_url = str(request.base_url).rstrip("/")
    full_url = f"{base_url}/order/{row_dict['order_id']}"
    wa_summary = (
        f"Order Confirmed ({row_dict['order_id'][:8]})\n"
        + (f"Seller: {_seller_line(seller)}\n" if seller else "")
        + f"Product: {row_dict['product']} | Qty: {row_dict['quantity']} | "
        f"Unit: {unit_price_str} ({currency}) | Total: {row_dict['formatted_total']} | "
        f"Lead Time: {row_dict['lead_time']}\n"
        + (f"Delivery By: {row_dict['delivery_by']}\n" if row_dict.get("delivery_by") else "")
        + f"Receipt Ref: {receipt_ref}\n"
        f"{full_url}"
    )
    wa_href = f"https://wa.me/?text={quote(wa_summary)}"

    back_href = _safe_back_path(back)
    back_label = "← Back to Live Demo" if back_href == "/demo" else ("← Back to My Work" if back_href == "/artisan" else "← Back to Demo")

    esc = html.escape
    body = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Proforma Order Confirmation — {esc(row_dict['order_id'][:8])}</title>
  <style>
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      padding: 24px 16px;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: #f1f5f9;
      color: #0f172a;
      line-height: 1.5;
    }}
    .sheet {{
      max-width: 720px;
      margin: 0 auto;
      background: #ffffff;
      border: 1px solid #cbd5e1;
      border-radius: 12px;
      padding: 28px;
      box-shadow: 0 8px 30px rgba(15, 23, 42, 0.08);
    }}
    .head {{
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 16px;
      border-bottom: 2px solid #0f172a;
      padding-bottom: 14px;
      margin-bottom: 20px;
    }}
    h1 {{ margin: 0; font-size: 1.3rem; letter-spacing: 0.03em; }}
    .sub {{ margin: 4px 0 0; color: #475569; font-size: 0.9rem; }}
    .meta {{ text-align: right; font-size: 0.85rem; color: #334155; }}
    .stamp {{
      display: inline-block;
      margin-bottom: 14px;
      padding: 8px 14px;
      border: 2px solid #15803d;
      color: #15803d;
      background: #f0fdf4;
      border-radius: 8px;
      font-weight: 700;
      font-size: 0.88rem;
    }}
    .receipt-box {{
      background: #f8fafc;
      border: 1px solid #cbd5e1;
      border-radius: 8px;
      padding: 12px 14px;
      font-size: 0.82rem;
      color: #334155;
      margin-bottom: 18px;
      word-break: break-word;
    }}
    .receipt-box code {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 0.78rem; }}
    table {{ width: 100%; border-collapse: collapse; margin-bottom: 20px; font-size: 0.95rem; }}
    th, td {{ border: 1px solid #cbd5e1; padding: 10px 12px; text-align: left; }}
    th {{ background: #f8fafc; font-weight: 700; color: #334155; }}
    .total-cell {{ font-weight: 800; font-size: 1.05rem; }}
    .seller-box {{
      background: #f8fafc;
      border: 1px solid #cbd5e1;
      border-radius: 8px;
      padding: 12px 14px;
      font-size: 0.92rem;
      margin-bottom: 18px;
    }}
    .sample-tag {{
      display: inline-block;
      margin-left: 6px;
      padding: 2px 8px;
      border-radius: 999px;
      background: #fef3c7;
      border: 1px solid #ca8a04;
      color: #713f12;
      font-size: 0.72rem;
      font-weight: 700;
    }}
    .pay-box {{
      background: #f8fafc;
      border: 1px solid #cbd5e1;
      border-radius: 8px;
      padding: 14px;
      font-size: 0.9rem;
      margin-bottom: 20px;
    }}
    .actions {{ display: flex; flex-wrap: wrap; gap: 10px; }}
    .btn {{
      display: inline-block;
      padding: 10px 16px;
      border-radius: 8px;
      font-weight: 700;
      font-size: 0.9rem;
      text-decoration: none;
      color: #ffffff;
    }}
    .btn-wa {{ background: #15803d; }}
    .btn-home {{ background: #1e293b; }}
    @page {{ size: A4; margin: 14mm; }}
    @media print {{
      body {{ background: #ffffff; padding: 0; }}
      .sheet {{ border: none; box-shadow: none; padding: 0; max-width: 100%; }}
      .no-print {{ display: none !important; }}
    }}
  </style>
</head>
<body>
  <main class="sheet">
    <div class="head">
      <div>
        <h1>PROFORMA ORDER CONFIRMATION</h1>
        <p class="sub">{esc(sub_line)}</p>
      </div>
      <div class="meta">
        <div><strong>Order ID:</strong> {esc(row_dict['order_id'])}</div>
        <div><strong>Date:</strong> {esc(date_display)}</div>
      </div>
    </div>

    {receipt_blocks['stamp_html']}

    {seller_html}

    <table>
      <thead>
        <tr>
          <th>Product</th>
          <th>Quantity</th>
          <th>Unit Price</th>
          <th>Currency</th>
          <th>Total</th>
          <th>Lead Time</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td>{esc(row_dict['product'])}</td>
          <td>{esc(row_dict['quantity'])}</td>
          <td>{esc(unit_price_str)}</td>
          <td>{esc(currency)}</td>
          <td class="total-cell">{esc(row_dict['formatted_total'])}</td>
          <td>{esc(row_dict['lead_time'])}</td>
        </tr>
      </tbody>
    </table>

    {('<p><strong>Delivery By:</strong> ' + esc(row_dict['delivery_by']) + '</p>') if row_dict.get('delivery_by') else ''}

    {ids_line}

    {receipt_blocks['box_html']}

    <div class="pay-box">
      <strong>Payment Details (Placeholder):</strong><br />
      {esc(row_dict['payment_details'])}
    </div>

    <div class="actions no-print">
      <a class="btn btn-wa" href="{esc(wa_href)}" target="_blank" rel="noopener">💬 Share order on WhatsApp</a>
      <a class="btn btn-home" href="{esc(back_href)}">{esc(back_label)}</a>
      {'' if back_href == "/artisan" else '<a class="btn btn-home" href="/artisan">📋 My Work</a>'}
    </div>
  </main>
</body>
</html>"""
    return HTMLResponse(content=body, headers={"Cache-Control": "no-store"})


# ---------------------------------------------------------------------------
# Sourcing (K2): a buyer's brief, understood and matched against SAMPLE artisans
# ---------------------------------------------------------------------------
def _brief_device(x_device_id: Optional[str]) -> str:
    device_id = _clean_device_id(x_device_id)
    if not device_id:
        raise HTTPException(status_code=400, detail="Missing X-Device-Id header")
    return device_id


def _load_brief(device_id: str, brief_id: int) -> Dict[str, Any]:
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT id, text, lang, entities_json, created_at FROM briefs WHERE id = ? AND device_id = ?",
            (brief_id, device_id),
        ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Brief not found for this device")
    try:
        stored = json.loads(row["entities_json"] or "{}")
    except (TypeError, ValueError):
        stored = {}
    return {"id": row["id"], "text": row["text"], "lang": row["lang"], "created_at": row["created_at"], **stored}


def _brief_payload(rec: Dict[str, Any], lang: Optional[str] = None) -> Dict[str, Any]:
    use_lang = lang if lang in SUPPORTED_LANGS else (rec["lang"] if rec["lang"] in SUPPORTED_LANGS else "hi")
    return {
        "brief_id": rec["id"],
        "text": rec["text"],
        "lang": rec["lang"],
        "created_at": rec["created_at"],
        "sample_data": True,
        "label": SAMPLE_LABEL,
        "brief": rec["brief"],
        "entities": rec["entities"],
        "buyer_message_en": rec.get("buyer_message_en") or buyer_message_en(rec["brief"]),
        "confirm_choices": brief_choices(rec["entities"], use_lang),
    }


@app.post("/api/brief")
def create_brief(
    req: BriefRequest,
    request: Request,
    x_device_id: Optional[str] = Header(default=None, alias="X-Device-Id"),
) -> Dict[str, Any]:
    """Read a buyer brief (hi / en / hinglish / mr / gu text) into craft, size, quantity, budget, deadline.

    A budget for several pieces with no "each" / "total" comes back as a forced-choice question
    (`confirm_choices`) instead of a guess; answer it with POST /api/briefs/{id}/resolve-choice.
    """
    _enforce_rate_limit(request, "general")
    device_id = _brief_device(x_device_id)
    text = req.text.strip()
    if len(text) < 3:
        raise HTTPException(status_code=400, detail="Empty brief")
    lang = req.lang if req.lang in SUPPORTED_LANGS else "hi"
    parsed = parse_brief(text, lang, today_ist())
    stored = {"brief": parsed["brief"], "entities": parsed["entities"], "buyer_message_en": buyer_message_en(parsed["brief"])}
    now = _now_iso()
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute(
            "INSERT INTO briefs (device_id, text, lang, entities_json, created_at) VALUES (?, ?, ?, ?, ?)",
            (device_id, text, lang, json.dumps(stored, ensure_ascii=False), now),
        )
        brief_id = cur.lastrowid
        conn.commit()
    return _brief_payload({"id": brief_id, "text": text, "lang": lang, "created_at": now, **stored}, lang)


@app.get("/api/briefs/{brief_id}")
def get_brief(
    brief_id: int,
    request: Request,
    lang: Optional[str] = None,
    x_device_id: Optional[str] = Header(default=None, alias="X-Device-Id"),
) -> Dict[str, Any]:
    _enforce_rate_limit(request, "general")
    return _brief_payload(_load_brief(_brief_device(x_device_id), brief_id), lang)


@app.post("/api/briefs/{brief_id}/resolve-choice")
def resolve_brief_choice(
    brief_id: int,
    req: BriefChoiceRequest,
    request: Request,
    x_device_id: Optional[str] = Header(default=None, alias="X-Device-Id"),
) -> Dict[str, Any]:
    """Answer "per piece, or total?" for a brief's budget (the engine's own price-basis logic)."""
    _enforce_rate_limit(request, "general")
    device_id = _brief_device(x_device_id)
    rec = _load_brief(device_id, brief_id)
    entities = apply_basis_answer(rec["entities"], req.chosen_option)
    brief = dict(rec["brief"])
    if brief.get("budget"):
        brief["budget"] = {**brief["budget"], "basis": "total" if req.chosen_option == "total" else "per_unit"}
    brief["needs_price_basis"] = False
    stored = {"brief": brief, "entities": entities, "buyer_message_en": buyer_message_en(brief)}
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "UPDATE briefs SET entities_json = ? WHERE id = ? AND device_id = ?",
            (json.dumps(stored, ensure_ascii=False), brief_id, device_id),
        )
        conn.commit()
    return _brief_payload({**rec, **stored}, req.lang)


@app.get("/api/match")
def match_brief(
    request: Request,
    brief_id: int,
    x_device_id: Optional[str] = Header(default=None, alias="X-Device-Id"),
) -> Dict[str, Any]:
    """Rank the SAMPLE artisans for a brief: deterministic, every score explained, nothing invented."""
    _enforce_rate_limit(request, "general")
    rec = _load_brief(_brief_device(x_device_id), brief_id)
    result = match_artisans(rec["brief"], rec["entities"], today_ist())
    return {"brief_id": brief_id, "brief": rec["brief"], **result}


# ---------------------------------------------------------------------------
# Threads (K3): a brief sent to artisans, their quotes, and the comparison
# ---------------------------------------------------------------------------
def _sample_artisan(artisan_id: str) -> Optional[Dict[str, Any]]:
    return next((a for a in load_sample_artisans()["artisans"] if a["id"] == artisan_id), None)


def _thread_artisan_view(artisan_id: str) -> Dict[str, Any]:
    a = _sample_artisan(artisan_id) or {"id": artisan_id, "name": artisan_id, "craft": ""}
    declared = [f"{ID_LABELS[k]} (self-declared)" for k, v in (a.get("self_declared_ids") or {}).items() if v and k in ID_LABELS]
    return {
        "id": a["id"], "name": a["name"], "sample": True, "craft": a.get("craft"), "styles": list(a.get("styles") or []),
        "usual_lead_days": a.get("usual_lead_days"), "declared_ids": declared,
    }


def _load_thread(device_id: str, thread_id: int) -> Dict[str, Any]:
    """A thread plus its brief, only if the brief belongs to this device (else 404)."""
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            """
            SELECT t.id, t.brief_id, t.artisan_id, t.status, t.mode, t.quote_json, t.messages_json, t.updated_at
            FROM threads t JOIN briefs b ON b.id = t.brief_id
            WHERE t.id = ? AND b.device_id = ?
            """,
            (thread_id, device_id),
        ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Thread not found for this device")
    try:
        quote = json.loads(row["quote_json"]) if row["quote_json"] else None
    except (TypeError, ValueError):
        quote = None
    try:
        messages = json.loads(row["messages_json"] or "[]")
    except (TypeError, ValueError):
        messages = []
    return {
        "id": row["id"], "brief_id": row["brief_id"], "artisan_id": row["artisan_id"], "status": row["status"],
        "mode": row["mode"], "quote": quote, "messages": messages if isinstance(messages, list) else [],
        "updated_at": row["updated_at"], "brief": _load_brief(device_id, row["brief_id"]),
    }


def _save_thread(thread_id: int, *, status: Optional[str] = None, quote: Any = "__keep__",
                 messages: Optional[List[Dict[str, Any]]] = None) -> None:
    sets, params = ["updated_at = ?"], [_now_iso()]
    if status is not None:
        sets.append("status = ?")
        params.append(status)
    if quote != "__keep__":
        sets.append("quote_json = ?")
        params.append(json.dumps(quote, ensure_ascii=False) if quote is not None else None)
    if messages is not None:
        sets.append("messages_json = ?")
        params.append(json.dumps(messages, ensure_ascii=False))
    params.append(thread_id)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(f"UPDATE threads SET {', '.join(sets)} WHERE id = ?", params)
        conn.commit()


def _brief_owner(brief_id: int) -> str:
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute("SELECT device_id FROM briefs WHERE id = ?", (brief_id,)).fetchone()
    return row[0] if row else ""


def _thread_dto(th: Dict[str, Any]) -> Dict[str, Any]:
    quote = th["quote"]
    brief_rec = th["brief"]
    artisan_view = _thread_artisan_view(th["artisan_id"])
    if th["mode"] == "live":
        # a human answers this thread: show THEIR own tick boxes (self-declared), not the sample artisan's flags.
        # A quote that came in through a share link carries the labels from the artisan's own device.
        if quote and "artisan_declared_labels" in quote:
            labels = list(quote["artisan_declared_labels"])
        else:
            labels = _declared_labels(_get_declared_ids(_brief_owner(th["brief_id"])))
        artisan_view = {**artisan_view, "declared_ids": labels, "ids_source": "the live artisan's own My IDs"}
    normalised = None
    if quote:
        normalised = normalise_quote(quote.get("entities") or {}, brief_rec["brief"], brief_rec["entities"], today_ist())
    return {
        "id": th["id"],
        "brief_id": th["brief_id"],
        "artisan": artisan_view,
        "status": th["status"],
        "mode": th["mode"],
        "label": mode_label(th["mode"]),
        "simulated": th["mode"] == "simulated",
        "sample_data": True,
        "quote": quote,
        "normalised": normalised,
        "messages": th["messages"],
        "tags": [],
        "updated_at": th["updated_at"],
    }


def _threads_for_brief(device_id: str, brief_id: int) -> List[Dict[str, Any]]:
    with sqlite3.connect(DB_PATH) as conn:
        ids = [r[0] for r in conn.execute(
            "SELECT t.id FROM threads t JOIN briefs b ON b.id = t.brief_id WHERE t.brief_id = ? AND b.device_id = ? ORDER BY t.id",
            (brief_id, device_id),
        ).fetchall()]
    dtos = [_thread_dto(_load_thread(device_id, tid)) for tid in ids]
    tags = compute_tags(dtos)
    for dto in dtos:
        dto["tags"] = tags.get(dto["id"], [])
    return dtos


def _insert_thread_draft(
    device_id: str, transcript: str, result: Dict[str, Any], engine_label: str, confirmation_text: str,
    confirmed_at: Optional[Dict[str, str]] = None,
) -> int:
    """Store a draft for a sourcing quote that is ALREADY confirmed (by the human artisan's gate, or labelled
    SIMULATED for a sample artisan). No deal is created, so the artisan's Deals tab is not polluted."""
    ts = confirmed_at or utc_and_ist_timestamps()
    entities_json = json.dumps(result.get("entities") or {}, ensure_ascii=False)
    qty_val, qty_unit, unit_price, currency, product_kw, lead_days = _structured_terms_from_result(result)
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute(
            """
            INSERT INTO drafts (
                transcript, english_draft, hindi_readback, confirmed, mode, created_at, lang, entities, device_id, deal_id,
                qty_value, qty_unit, unit_price, currency, product_keyword, lead_time_days,
                confirmation_transcript, confirmation_engine, confirmed_at_utc, confirmed_at_ist
            )
            VALUES (?, ?, ?, 1, ?, ?, ?, ?, ?, NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                transcript, result["english_draft"], result["local_readback"], result["mode"], ts["utc"], result["lang"],
                entities_json, device_id, qty_val, qty_unit, unit_price, currency, product_kw, lead_days,
                confirmation_text, engine_label, ts["utc"], ts["ist"],
            ),
        )
        conn.commit()
        return int(cur.lastrowid)


def _build_quote(
    thread: Dict[str, Any], draft_id: int, entities: Dict[str, Any], english_draft: str, verification: Dict[str, Any],
    *, source: str, engine: str, confirmed_at_utc: str, script: Optional[str] = None,
) -> Dict[str, Any]:
    brief_rec = thread["brief"]
    norm = normalise_quote(entities, brief_rec["brief"], brief_rec["entities"], today_ist())
    symbol = norm.get("symbol") or "₹"
    total_text = f"{symbol}{int(norm['total']) if norm['total'] is not None and float(norm['total']).is_integer() else norm['total']}" if norm["total"] is not None else ""
    terms = canonical_order_terms(
        product=str(entities.get("product") or ""),
        quantity=str(entities.get("quantity") or (f"{norm['quantity']} pieces" if norm["quantity"] else "")),
        price=norm["per_piece"],
        currency=norm["currency"] or "INR",
        lead_time=str(entities.get("timeline") or ""),
        total=total_text,
    )
    fingerprint = compute_terms_fingerprint(terms)
    previous = thread.get("quote") or {}
    return {
        "draft_id": draft_id,
        "entities": entities,
        "english_draft": english_draft,
        "verification": verification,
        "terms_fingerprint": fingerprint,
        "receipt_ref": compute_receipt_ref(f"thread-{thread['id']}-{draft_id}", fingerprint),
        "source": source,
        "engine": engine,
        "confirmed_at_utc": confirmed_at_utc,
        "script": script,
        "revision": int(previous.get("revision") or 0) + 1,
    }


class SendBriefRequest(BaseModel):
    artisan_ids: List[str] = Field(..., min_length=1, max_length=MAX_THREADS_PER_SEND)
    live_artisan_id: Optional[str] = None


class ThreadQuoteRequest(BaseModel):
    draft_id: int


class ThreadQuestionRequest(BaseModel):
    text: str = Field(..., min_length=2, max_length=500)


class ThreadAskBuyerRequest(BaseModel):
    text: str = Field(..., min_length=2, max_length=500)


@app.post("/api/briefs/{brief_id}/send")
def send_brief(
    brief_id: int,
    req: SendBriefRequest,
    request: Request,
    x_device_id: Optional[str] = Header(default=None, alias="X-Device-Id"),
) -> Dict[str, Any]:
    """One thread per chosen sample artisan. At most one is `live` (a human answers by voice); the rest are
    `simulated` and are answered by POST /api/threads/{id}/simulate."""
    _enforce_rate_limit(request, "general")
    device_id = _brief_device(x_device_id)
    rec = _load_brief(device_id, brief_id)
    if rec["entities"].get("needs_price_basis"):
        raise HTTPException(status_code=409, detail="Answer 'per piece or total?' for the budget before sending the brief")
    wanted = list(dict.fromkeys(req.artisan_ids))
    unknown = [a for a in wanted if not _sample_artisan(a)]
    if unknown:
        raise HTTPException(status_code=400, detail=f"Unknown sample artisan: {', '.join(unknown)}")
    live_id = req.live_artisan_id
    if live_id is not None and live_id not in wanted:
        raise HTTPException(status_code=400, detail="live_artisan_id must be one of artisan_ids")
    now = _now_iso()
    with sqlite3.connect(DB_PATH) as conn:
        existing = {
            r[0]: (r[1], r[2], r[3])
            for r in conn.execute("SELECT artisan_id, id, mode, status FROM threads WHERE brief_id = ?", (brief_id,)).fetchall()
        }
        other_live = [a for a, (_, mode, status) in existing.items() if mode == "live" and status in ("sent", "replied", "quoted") and a != live_id]
        if live_id and other_live:
            raise HTTPException(status_code=409, detail="This brief already has a live artisan")
        for artisan_id in wanted:
            mode = "live" if artisan_id == live_id else "simulated"
            if artisan_id in existing:
                if existing[artisan_id][2] == "sent":
                    conn.execute("UPDATE threads SET mode = ?, updated_at = ? WHERE id = ?", (mode, now, existing[artisan_id][0]))
                continue
            conn.execute(
                "INSERT INTO threads (brief_id, artisan_id, status, mode, quote_json, messages_json, updated_at) VALUES (?, ?, 'sent', ?, NULL, '[]', ?)",
                (brief_id, artisan_id, mode, now),
            )
        conn.commit()
    threads = [t for t in _threads_for_brief(device_id, brief_id) if t["artisan"]["id"] in wanted]
    return {"brief_id": brief_id, "sample_data": True, "label": SAMPLE_LABEL, "threads": threads}


@app.get("/api/briefs/{brief_id}/threads")
def list_threads(
    brief_id: int,
    request: Request,
    x_device_id: Optional[str] = Header(default=None, alias="X-Device-Id"),
) -> Dict[str, Any]:
    """Statuses and quotes for the comparison view (the page polls this every 2 seconds)."""
    _enforce_rate_limit(request, "general")
    device_id = _brief_device(x_device_id)
    _load_brief(device_id, brief_id)
    return {"brief_id": brief_id, "sample_data": True, "label": SAMPLE_LABEL, "threads": _threads_for_brief(device_id, brief_id)}


@app.get("/api/threads/{thread_id}")
def get_thread(
    thread_id: int,
    request: Request,
    x_device_id: Optional[str] = Header(default=None, alias="X-Device-Id"),
) -> Dict[str, Any]:
    """One thread and its brief: what the artisan's desk shows when opened with ?thread=ID."""
    _enforce_rate_limit(request, "general")
    th = _load_thread(_brief_device(x_device_id), thread_id)
    brief_rec = th["brief"]
    return {
        **_thread_dto(th),
        "brief": {
            "brief_id": brief_rec["id"], "text": brief_rec["text"], "lang": brief_rec["lang"], "brief": brief_rec["brief"],
            "buyer_message_en": brief_rec.get("buyer_message_en") or buyer_message_en(brief_rec["brief"]),
            "budget_summary": budget_summary(brief_rec["brief"], brief_rec["entities"]),
        },
    }


def _confirmed_draft_for_quote(device_id: str, draft_id: int) -> Tuple[sqlite3.Row, Dict[str, Any], Dict[str, Any]]:
    """The confirm-gate checks every live quote must pass, however it arrives: the draft is the caller's own, the
    artisan confirmed it, it has a price, the per-piece-or-total question is answered, the floor is respected and
    the English draft and native read-back still match the structured terms."""
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        draft = conn.execute(
            """
            SELECT id, confirmed, transcript, english_draft, hindi_readback, mode, lang, entities, confirmation_transcript,
                   confirmation_engine, confirmed_at_utc, confirmed_at_ist, created_at
            FROM drafts WHERE id = ? AND device_id = ?
            """,
            (draft_id, device_id),
        ).fetchone()
    if not draft:
        raise HTTPException(status_code=404, detail="Draft not found for this device")
    if int(draft["confirmed"] or 0) != 1:
        raise HTTPException(status_code=409, detail="The artisan has not confirmed this draft yet")
    try:
        entities = json.loads(draft["entities"] or "{}")
    except (TypeError, ValueError):
        entities = {}
    if not isinstance(entities, dict) or not entities.get("price"):
        raise HTTPException(status_code=409, detail="This draft has no price, so it is not a quote")
    if entities.get("needs_price_basis"):
        raise HTTPException(status_code=409, detail="Answer 'per piece or total?' before sending this quote")
    if (entities.get("floor_check") or {}).get("needs_confirm"):
        raise HTTPException(status_code=409, detail="This price is below the artisan's floor and was not confirmed")
    if (entities.get("sanity_check") or {}).get("needs_confirm"):
        raise HTTPException(status_code=409, detail="A number in this quote does not add up or looks wrong and was not confirmed")
    lang = draft["lang"] if draft["lang"] in SUPPORTED_LANGS else "hi"
    verification = verify_terms(
        canonical_terms_text(entities), draft["english_draft"], draft["hindi_readback"], lang,
        ignore_snippets=verification_ignore_snippets(entities, lang),
    )
    if verification.get("verified") is False:
        raise HTTPException(status_code=409, detail=f"The terms do not verify: {verification.get('summary') or 'mismatch'}")
    return draft, entities, verification


@app.post("/api/threads/{thread_id}/quote")
def post_thread_quote(
    thread_id: int,
    req: ThreadQuoteRequest,
    request: Request,
    x_device_id: Optional[str] = Header(default=None, alias="X-Device-Id"),
) -> Dict[str, Any]:
    """The live artisan's quote, accepted ONLY from a draft that passed the confirm gate (confirmed by the
    artisan, price basis answered, floor respected, terms verified)."""
    _enforce_rate_limit(request, "general")
    device_id = _brief_device(x_device_id)
    th = _load_thread(device_id, thread_id)
    if th["mode"] != "live":
        raise HTTPException(status_code=409, detail="A simulated thread gets its quote from POST /api/threads/{id}/simulate")
    if th["status"] in ("accepted", "declined"):
        raise HTTPException(status_code=409, detail=f"This thread is already {th['status']}")
    draft, entities, verification = _confirmed_draft_for_quote(device_id, req.draft_id)
    quote = _build_quote(
        th, int(draft["id"]), entities, draft["english_draft"], verification,
        source="live", engine=str(draft["confirmation_engine"] or "tap"), confirmed_at_utc=str(draft["confirmed_at_utc"] or ""),
    )
    _save_thread(thread_id, status="quoted", quote=quote)
    return _thread_dto(_load_thread(device_id, thread_id))


# ---------------------------------------------------------------------------
# Single-thread share links (L3): a human artisan on ANY device reads ONE brief and sends ONE quote
# ---------------------------------------------------------------------------
_share_secret_cache: Dict[str, bytes] = {}


def _now_epoch() -> int:
    return int(time.time())


def _share_secret() -> bytes:
    """SHARE_SECRET from the environment, else a random secret generated once and persisted in the database
    (so links survive a restart as long as the database does)."""
    from_env = secret_from_env()
    if from_env:
        return from_env
    key = str(DB_PATH)
    if key not in _share_secret_cache:
        with sqlite3.connect(DB_PATH) as conn:
            conn.execute(
                "INSERT OR IGNORE INTO app_secrets (name, value, created_at) VALUES ('share_secret', ?, ?)",
                (new_random_secret(), _now_iso()),
            )
            conn.commit()
            row = conn.execute("SELECT value FROM app_secrets WHERE name = 'share_secret'").fetchone()
        _share_secret_cache[key] = row[0].encode("utf-8")
    return _share_secret_cache[key]


def _epoch_iso(epoch: int) -> str:
    return datetime.fromtimestamp(epoch, tz=timezone.utc).isoformat().replace("+00:00", "Z")


def _load_thread_unscoped(thread_id: int) -> Dict[str, Any]:
    """Only for a verified share token: the token (not a device id) is what authorises this one thread."""
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            "SELECT b.device_id FROM threads t JOIN briefs b ON b.id = t.brief_id WHERE t.id = ?", (thread_id,)
        ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="This request no longer exists")
    return _load_thread(row[0], thread_id)


def _verified_share(request: Request, thread_id: int, token: Optional[str]) -> Tuple[Dict[str, Any], int]:
    """(thread, expires_at) for a valid, unexpired token that belongs to THIS thread; otherwise 403 / 410."""
    _enforce_rate_limit(request, "share")
    if not token:
        raise HTTPException(status_code=403, detail="This share link is not valid")
    try:
        _, expires_at = verify_token(_share_secret(), token.strip(), _now_epoch(), thread_id)
    except ShareTokenError as exc:
        if exc.reason == "expired":
            raise HTTPException(status_code=410, detail="This share link has expired. Ask the buyer for a new one.")
        raise HTTPException(status_code=403, detail="This share link is not valid")
    return _load_thread_unscoped(thread_id), expires_at


@app.post("/api/threads/{thread_id}/share")
def share_thread(
    thread_id: int,
    request: Request,
    x_device_id: Optional[str] = Header(default=None, alias="X-Device-Id"),
) -> Dict[str, Any]:
    """The buyer makes a link for the LIVE artisan's thread. Valid 2 hours, one thread, HMAC-signed."""
    _enforce_rate_limit(request, "share")
    device_id = _brief_device(x_device_id)
    th = _load_thread(device_id, thread_id)
    if th["mode"] != "live":
        raise HTTPException(status_code=409, detail="Only the live artisan's thread can be shared: sample artisans do not answer")
    if th["status"] in ("accepted", "declined"):
        raise HTTPException(status_code=409, detail=f"This thread is already {th['status']}")
    token, expires_at = make_token(_share_secret(), thread_id, _now_epoch())
    base = (os.getenv("PUBLIC_BASE_URL") or str(request.base_url)).rstrip("/")
    return {
        "url": f"{base}/?thread={thread_id}&share={token}",
        "expires_at": _epoch_iso(expires_at),
        "expires_in_seconds": SHARE_TTL_SECONDS,
        "thread_id": thread_id,
        "scope": ["read_brief", "submit_quote"],
    }


@app.get("/api/shared/threads/{thread_id}")
def get_shared_thread(
    thread_id: int,
    request: Request,
    x_share_token: Optional[str] = Header(default=None, alias="X-Share-Token"),
) -> Dict[str, Any]:
    """What a share token may read: this one request's brief summary. No quotes (a second artisan must not see
    the first one's price), no history, no other threads, no orders, no device ids."""
    th, expires_at = _verified_share(request, thread_id, x_share_token)
    brief_rec = th["brief"]
    return {
        "thread_id": thread_id,
        "status": th["status"],
        "mode": th["mode"],
        "label": mode_label(th["mode"]),
        "expires_at": _epoch_iso(expires_at),
        "scope": ["read_brief", "submit_quote"],
        "artisan": {"name": _thread_artisan_view(th["artisan_id"])["name"]},
        "brief": {
            "text": brief_rec["text"],
            "lang": brief_rec["lang"],
            "brief": brief_rec["brief"],
            "buyer_message_en": brief_rec.get("buyer_message_en") or buyer_message_en(brief_rec["brief"]),
            "budget_summary": budget_summary(brief_rec["brief"], brief_rec["entities"]),
        },
        "messages": [{"kind": "question", "text": m.get("text", ""), "at": m.get("at")} for m in th["messages"] if m.get("kind") == "question"],
    }


def _check_draft_is_for_thread(draft: sqlite3.Row, entities: Dict[str, Any], th: Dict[str, Any], expires_at: int) -> None:
    """A draft sent through a share link must really be a reply to THIS request: about the brief's craft, and made
    after the link was created (not an old draft lying around on the artisan's device)."""
    craft = (th["brief"]["brief"].get("craft") or {}).get("key")
    if craft:
        allowed = {craft, CRAFT_PRODUCT.get(craft, craft)}
        if str(entities.get("product") or "").lower() not in allowed:
            raise HTTPException(
                status_code=409,
                detail=f"This draft is not about this request's product ({CRAFT_PRODUCT.get(craft, craft)})",
            )
    try:
        made = datetime.fromisoformat(str(draft["created_at"])).timestamp()
    except (TypeError, ValueError):
        made = 0.0
    if made < (expires_at - SHARE_TTL_SECONDS) - 5:
        raise HTTPException(status_code=409, detail="This draft was made before the share link was created")


@app.post("/api/shared/threads/{thread_id}/quote")
def post_shared_thread_quote(
    thread_id: int,
    req: ThreadQuoteRequest,
    request: Request,
    x_share_token: Optional[str] = Header(default=None, alias="X-Share-Token"),
    x_device_id: Optional[str] = Header(default=None, alias="X-Device-Id"),
) -> Dict[str, Any]:
    """A quote from the artisan's own device: the draft must belong to the CALLER (their X-Device-Id), pass the same
    confirm gate as a same-browser quote, and be about this thread. The token grants nothing else."""
    th, expires_at = _verified_share(request, thread_id, x_share_token)
    caller = _brief_device(x_device_id)
    if th["mode"] != "live":
        raise HTTPException(status_code=409, detail="Only the live artisan's thread takes a quote from a share link")
    if th["status"] in ("accepted", "declined"):
        raise HTTPException(status_code=409, detail=f"This thread is already {th['status']}")
    draft, entities, verification = _confirmed_draft_for_quote(caller, req.draft_id)
    _check_draft_is_for_thread(draft, entities, th, expires_at)
    # The artisan's draft lives on THEIR device; an order is made on the buyer's. So the buyer's device gets a copy of
    # the confirmed draft (same words, same confirmation time), marked as coming through a share link.
    owner = _brief_owner(th["brief_id"])
    engine = f"{draft['confirmation_engine'] or 'tap'} (artisan's own device, share link)"
    copy_id = _insert_thread_draft(
        owner, str(draft["transcript"] or ""),
        {"entities": entities, "english_draft": draft["english_draft"], "local_readback": draft["hindi_readback"],
         "mode": draft["mode"], "lang": draft["lang"]},
        engine, str(draft["confirmation_transcript"] or draft["transcript"] or ""),
        confirmed_at={"utc": str(draft["confirmed_at_utc"] or _now_iso()), "ist": str(draft["confirmed_at_ist"] or "")},
    )
    quote = _build_quote(
        th, copy_id, entities, draft["english_draft"], verification,
        source="live", engine=engine, confirmed_at_utc=str(draft["confirmed_at_utc"] or ""),
    )
    quote["via"] = "share_link"
    quote["artisan_declared_labels"] = _declared_labels(_get_declared_ids(caller))
    _save_thread(thread_id, status="quoted", quote=quote)
    return {
        "thread_id": thread_id,
        "status": "quoted",
        "revision": quote["revision"],
        "receipt_ref": quote["receipt_ref"],
        "verified": bool(verification.get("verified", True)),
    }


@app.post("/api/threads/{thread_id}/simulate")
async def simulate_thread(
    thread_id: int,
    request: Request,
    x_device_id: Optional[str] = Header(default=None, alias="X-Device-Id"),
) -> Dict[str, Any]:
    """A scripted but realistic reply from a SAMPLE artisan. The script is only the input text: it goes through
    the same draft engine and the same 3-way verification as a human's reply, and the quote is whatever that
    pipeline read. Labelled SIMULATED everywhere, including the receipt."""
    _enforce_rate_limit(request, "llm")
    device_id = _brief_device(x_device_id)
    th = _load_thread(device_id, thread_id)
    if th["mode"] != "simulated":
        raise HTTPException(status_code=409, detail="Only a simulated thread can be answered by a sample artisan")
    if th["status"] != "sent" and th["status"] != "replied":
        return _thread_dto(th)  # already quoted / accepted / declined: never regenerate over a decision
    artisan = _sample_artisan(th["artisan_id"])
    if not artisan:
        raise HTTPException(status_code=404, detail="Sample artisan not found")
    brief_rec = th["brief"]
    script = simulated_reply_script(artisan, brief_rec["brief"])
    ctx = engine_context(brief_rec["brief"], brief_rec["entities"])
    result = await generate_b2b_draft(
        script["text"], "hi", buyer_context=ctx,
        shop_profile={"shop_name": f"{artisan['name']}, sample artisan", "city": str(artisan.get("cluster") or "")},
    )
    messages = list(th["messages"])

    def reply_without_quote(note: str) -> Dict[str, Any]:
        messages.append({"role": "artisan", "kind": "reply_note", "text": script["text"], "note": note, "at": _now_iso()})
        _save_thread(thread_id, status="replied", quote=None, messages=messages)
        return _thread_dto(_load_thread(device_id, thread_id))

    if result["needs_clarification"]:
        return reply_without_quote(f"no_quote:{script['reason'] or 'unclear'}")
    entities = result["entities"]
    if entities.get("needs_price_basis"):
        return reply_without_quote("price_basis_unclear")
    verification = verify_terms(
        script["text"], result["english_draft"], result["local_readback"], result["lang"],
        carried_terms=carried_for_verification(ctx, entities),
        ignore_snippets=verification_ignore_snippets(entities, result["lang"]),
    )
    if verification.get("verified") is False:
        return reply_without_quote(f"verification_failed:{verification.get('summary') or 'mismatch'}")
    draft_id = _insert_thread_draft(device_id, script["text"], result, SIMULATED_ENGINE, script["text"])
    quote = _build_quote(
        th, draft_id, entities, result["english_draft"], verification,
        source="simulated", engine=SIMULATED_ENGINE, confirmed_at_utc=utc_and_ist_timestamps()["utc"], script=script["text"],
    )
    _save_thread(thread_id, status="quoted", quote=quote)
    return _thread_dto(_load_thread(device_id, thread_id))


@app.post("/api/threads/{thread_id}/accept")
def accept_thread(
    thread_id: int,
    request: Request,
    x_device_id: Optional[str] = Header(default=None, alias="X-Device-Id"),
) -> Dict[str, Any]:
    """Accepting a quote creates the order through the existing order and receipt flow."""
    _enforce_rate_limit(request, "general")
    device_id = _brief_device(x_device_id)
    th = _load_thread(device_id, thread_id)
    if th["status"] != "quoted" or not th["quote"]:
        raise HTTPException(status_code=409, detail="Only a quoted thread can be accepted")
    sample = _sample_artisan(th["artisan_id"])
    order = _create_order_from_draft(
        device_id, int(th["quote"]["draft_id"]), None, str(request.base_url).rstrip("/"),
        seller=_seller_from_sample(sample) if sample else None,
    )
    quote = dict(th["quote"])
    quote["order"] = {
        "order_id": order["order_id"], "order_url": order["order_url"], "receipt_ref": order["receipt_ref"],
        "terms_fingerprint": order["terms_fingerprint"], "formatted_total": order["formatted_total"],
        "engine_used": order["engine_used"], "simulated": th["mode"] == "simulated",
        "whatsapp_url": order["whatsapp_url"], "product": order["product"],
        "quantity": order["quantity"], "lead_time": order["lead_time"], "delivery_by": order["delivery_by"],
    }
    _save_thread(thread_id, status="accepted", quote=quote)
    return {**_thread_dto(_load_thread(device_id, thread_id)), "order": order}


@app.post("/api/threads/{thread_id}/decline")
def decline_thread(
    thread_id: int,
    request: Request,
    x_device_id: Optional[str] = Header(default=None, alias="X-Device-Id"),
) -> Dict[str, Any]:
    _enforce_rate_limit(request, "general")
    device_id = _brief_device(x_device_id)
    th = _load_thread(device_id, thread_id)
    if th["status"] in ("accepted", "declined"):
        raise HTTPException(status_code=409, detail=f"This thread is already {th['status']}")
    _save_thread(thread_id, status="declined")
    return _thread_dto(_load_thread(device_id, thread_id))


@app.post("/api/threads/{thread_id}/question")
def ask_thread_question(
    thread_id: int,
    req: ThreadQuestionRequest,
    request: Request,
    x_device_id: Optional[str] = Header(default=None, alias="X-Device-Id"),
) -> Dict[str, Any]:
    """The buyer's question for the live artisan (shown on the artisan's desk). Sample artisans cannot answer."""
    _enforce_rate_limit(request, "general")
    device_id = _brief_device(x_device_id)
    th = _load_thread(device_id, thread_id)
    if th["mode"] != "live":
        raise HTTPException(status_code=409, detail="Sample artisans cannot answer questions; ask the live artisan")
    if th["status"] in ("accepted", "declined"):
        raise HTTPException(status_code=409, detail=f"This thread is already {th['status']}")
    messages = list(th["messages"])
    messages.append({"role": "buyer", "kind": "question", "text": req.text.strip(), "at": _now_iso()})
    _save_thread(thread_id, messages=messages)
    return _thread_dto(_load_thread(device_id, thread_id))


@app.post("/api/threads/{thread_id}/ask-buyer")
def ask_buyer_on_thread(
    thread_id: int,
    req: ThreadAskBuyerRequest,
    request: Request,
    x_device_id: Optional[str] = Header(default=None, alias="X-Device-Id"),
) -> Dict[str, Any]:
    """The live artisan's question for the BUYER ("is 150 the price or the number of pieces?"), shown on the buyer's page.

    The reverse of /question. It is stored with its own kind (`artisan_question`), so nothing that reads the buyer's
    questions (the artisan's desk, the share-link view) can mistake it for one. The buyer answers with /question."""
    _enforce_rate_limit(request, "general")
    device_id = _brief_device(x_device_id)
    th = _load_thread(device_id, thread_id)
    if th["mode"] != "live":
        raise HTTPException(status_code=409, detail="Only the live artisan can ask the buyer; sample artisans do not ask questions")
    if th["status"] in ("accepted", "declined"):
        raise HTTPException(status_code=409, detail=f"This thread is already {th['status']}")
    messages = list(th["messages"])
    messages.append({"role": "artisan", "kind": "artisan_question", "text": req.text.strip(), "at": _now_iso()})
    _save_thread(thread_id, messages=messages)
    return _thread_dto(_load_thread(device_id, thread_id))


@app.post("/api/sourcing/reset")
def reset_sourcing(
    request: Request,
    x_device_id: Optional[str] = Header(default=None, alias="X-Device-Id"),
) -> Dict[str, Any]:
    """"Reset demo": clear THIS device's briefs and threads (orders and receipts already made are kept)."""
    _enforce_rate_limit(request, "general")
    device_id = _brief_device(x_device_id)
    with sqlite3.connect(DB_PATH) as conn:
        threads = conn.execute(
            "DELETE FROM threads WHERE brief_id IN (SELECT id FROM briefs WHERE device_id = ?)", (device_id,)
        ).rowcount
        briefs = conn.execute("DELETE FROM briefs WHERE device_id = ?", (device_id,)).rowcount
        conn.commit()
    return {"cleared": True, "briefs": briefs, "threads": threads}


@app.get("/api/schemes")
def get_schemes(request: Request) -> Dict[str, Any]:
    """The static, sourced, NON-authoritative scheme passport (data/schemes.json). The same for everyone:
    there is no eligibility logic and nothing here looks at who is asking."""
    _enforce_rate_limit(request, "general")
    return load_schemes()


@app.get("/schemes", include_in_schema=False)
def serve_schemes() -> FileResponse:
    return FileResponse(STATIC_DIR / "schemes.html", headers={"Cache-Control": "no-cache"})


@app.get("/sourcing", include_in_schema=False)
def serve_sourcing() -> FileResponse:
    return FileResponse(STATIC_DIR / "sourcing.html", headers={"Cache-Control": "no-cache"})


@app.get("/demo", include_in_schema=False)
def serve_demo() -> FileResponse:
    return FileResponse(STATIC_DIR / "demo.html", headers={"Cache-Control": "no-cache"})


@app.get("/noise-test", include_in_schema=False)
def serve_noise_test() -> FileResponse:
    return FileResponse(STATIC_DIR / "noise-test.html", headers={"Cache-Control": "no-cache"})


@app.get("/landing", include_in_schema=False)
def serve_landing() -> FileResponse:
    """The story page (landing.html): always here, whatever `/` does."""
    return FileResponse(STATIC_DIR / "landing.html", headers={"Cache-Control": "no-cache"})


@app.get("/app", include_in_schema=False)
def serve_app() -> FileResponse:
    """The product (the artisan's trade desk): always here, whatever `/` does."""
    return FileResponse(STATIC_DIR / "index.html", headers={"Cache-Control": "no-cache"})


@app.get("/")
def serve_home(request: Request) -> FileResponse:
    # The root URL opens the story page (unless LANDING_AT_ROOT is explicitly off). A link that carries `thread` (a share
    # link, or the sourcing page's live-artisan frame) is the product, so those keep working unchanged.
    if _landing_at_root() and "thread" not in request.query_params:
        return serve_landing()
    return serve_app()


@app.get("/sw.js", include_in_schema=False)
def serve_service_worker() -> FileResponse:
    return FileResponse(
        STATIC_DIR / "sw.js",
        media_type="application/javascript",
        headers={"Service-Worker-Allowed": "/", "Cache-Control": "no-cache"},
    )
