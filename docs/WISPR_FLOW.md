# Wispr Flow Streaming ASR Integration (`docs/WISPR_FLOW.md`)

> **Status: planned, NOT enabled.** The Wispr Flow streaming API is "only available by exclusive access": an organization must be approved by the Flow team before it can create an API key (see the [Quickstart](https://api-docs.wisprflow.ai/quickstart); contact enterprise@wisprflow.ai). Vyapar-Voice does not have a key yet. Everything below is the **client we built to Wispr's published protocol**, tested only against a fake WebSocket and a mocked token endpoint, and **inert** until `WISPR_FLOW_API_KEY` is set. Today the product's real Wispr Flow use is the free **Wispr Flow app** dictating into the text box (no API involved).

When enabled, the integration is `client_ws` with short-lived client-side JWT tokens, with automatic silent fallback to the browser Web Speech API (zero-key mode) next to the separate **Wispr Flow app** dictation textbox mode.

## Architecture

```mermaid
sequenceDiagram
    participant B as Browser (static/flow_asr.js)
    participant S as FastAPI Backend (/api/flow/token)
    participant W as Wispr Flow Platform (platform-api.wisprflow.ai)

    B->>S: POST /api/flow/token (X-Device-Id)
    S->>W: POST /generate_access_token (Bearer WISPR_FLOW_API_KEY)
    W-->>S: { access_token (JWT), expires_in: 300 }
    S-->>B: { available: true, access_token, ws_url }

    B->>W: WSS /client_ws?client_key=Bearer%20<JWT>
    B->>W: { type: "auth", access_token, language, context }
    W-->>B: { status: "auth" }
    loop Equal 0.5s chunks (8000 samples @ 16 kHz mono int16 WAV)
        B->>W: { type: "append", position, audio_packets: { packets, volumes, packet_duration: 0.5, audio_encoding: "wav", byte_encoding: "base64" } }
        W-->>B: { status: "text", final: false, body: { text, detected_language } }
    end
    B->>W: { type: "commit", total_packets }
    W-->>B: { status: "text", final: true, body: { text, detected_language } }
```

## Protocol, Audio Format & Context Details

- **Token Broker (`app/flow.py`)**:
  - `POST /api/flow/token` exchanges `WISPR_FLOW_API_KEY` (`fl-...`) for a 300-second client JWT (`duration_secs: 300`, plus a random `client_id`, `metadata: {"app": "vyapar-voice"}`) with a 3-second timeout and `20/min` per-IP rate limiting.
  - The org key never leaves the backend and is never echoed in responses, logs, errors, or static files. If no key is configured, it returns `200 {"available": false}`; on upstream error/timeout it returns `200 {"available": false, "reason": "flow_unavailable"}`.
- **Audio Format (`static/flow_asr.js`)**:
  - Captures microphone audio via `getUserMedia`, resamples to **16 kHz mono**, converts to **16-bit signed PCM (`int16`)**, wraps each **0.5-second (`8000`-sample)** slice with a 44-byte RIFF/WAVE header, computes matching RMS `volumes`, and base64-encodes each packet (`audio_encoding: "wav"`, `byte_encoding: "base64"`).
  - The final partial chunk on `stop()` is zero-padded to `8000` samples so every packet has identical `packet_duration: 0.5`.
- **Context & Languages**:
  - Language lists use ISO 639-1 codes (`hi -> ["hi", "en"]`, `hr -> ["hi", "en"]`, `mr -> ["mr", "en"]`, `gu -> ["gu", "en"]`, etc.) so code-switched Hinglish/trade terms transcribe cleanly alongside regional speech.
  - `context.app` is `{ name: "Vyapar-Voice", type: "other" }`.
  - `context.dictionary_context` is loaded from `GET /api/glossary` (`kodi`, `darjan`, `peti`, `gaj`, `thaan`, `zari`, `tana bana`, craft product words).
  - `context.conversation` carries recent buyer inquiry/counter-offer messages when replying to an active buyer thread, and `context.user_identifier` is a SHA-256 hash of `X-Device-Id`.

## Environment Variables & Render Setup

| Variable | Default | Purpose |
|---|---|---|
| `WISPR_FLOW_API_KEY` | *(unset)* | Org-level Wispr Flow API key (`fl-...`). Leave unset for zero-key mode. |
| `WISPR_FLOW_BASE` | `https://platform-api.wisprflow.ai/api/v1/dash` | Wispr Flow API base URL. |
| `RATE_LIMIT_FLOW_TOKEN` | `20` | Max `/api/flow/token` requests per IP per 60 seconds. |

On **Render**, set `WISPR_FLOW_API_KEY` in **Environment → Environment Variables** (`Secret` / hidden value) and redeploy. `/api/health` exposes `flow.configured: true|false` (never the key).

## What to expect and check on the first real run

These come from Wispr's own docs and have **not** been observed with a real key:

- Partial transcripts arrive "roughly every 30 seconds", so for a short utterance you get the final text after you stop and commit, not word-by-word live text like the Chrome mic.
- Wispr recommends equal-duration chunks, "ideally 1-second"; we send 0.5 s by default. If anything chokes, try `?flow_chunk=16000` (1.0 s) on `/flow-test`.
- Measure it against the Browser mic in `/noise-test` before claiming anything about accuracy.

## Fallback & Privacy Notes

- **Fallback Behavior**: In `Auto` mode, if `/api/flow/token` returns `available: false`, WebSocket auth does not complete within **2 seconds**, or no final transcript arrives within **6 seconds** of `commit`, Vyapar-Voice aborts Flow and silently falls back to the browser Web Speech API with a non-blocking toast.
- **Desktop App Dictation Mode**: Selecting **Dictate with the Wispr Flow app** opens a focused textarea where users dictate with their OS-level Wispr Flow shortcut — no backend/WebSocket Flow API call is made.
- **Privacy**:
  - When **Wispr Flow** streaming is active, microphone audio chunks and `context` metadata are transmitted over TLS directly from the browser to Wispr's servers (`platform-api.wisprflow.ai`).
  - When **Browser** fallback is active, audio is sent by the browser to the browser vendor's speech recognition service (e.g., Google for Chrome Web Speech API).
  - Read-back verification audio (`/api/tts`) uses Microsoft Edge neural voices (`edge-tts`) with offline browser `speechSynthesis` fallback.
