# Wispr Flow API — Day-Of Switch-On Checklist

> **Status: planned, not enabled.** Wispr grants Flow API access by approval only ("exclusive access": the organization must be approved before it can create a key; contact enterprise@wisprflow.ai). We do not have a key yet, so this checklist has never been run against the real service.

Use this 10-minute guide ONLY once an organization-level **Wispr Flow API key** (`WISPR_FLOW_API_KEY=fl-...`) has been granted (for example at the venue). Without a key, Vyapar-Voice runs in zero-key mode using **Speak with Wispr Flow (app)** + Chrome Browser Web Speech.

---

## 10-Minute Switch-On Checklist

1. **Set the key (never put it in frontend code)**
   - **Local Docker**:
     ```bash
     WISPR_FLOW_API_KEY="fl-..." DEMO_MODE=true docker compose up --build
     ```
   - **Render dashboard**: `Service → Environment → Add Environment Variable`
     - `WISPR_FLOW_API_KEY` = `fl-...`
     - Optional venue abuse guards:
       - `FLOW_TOKEN_DAILY_CAP` = `200` (default: `200` tokens/UTC day across all devices)
       - `FLOW_ACCESS_CODE` = `<venue-secret>` (if set, callers must pass matching `X-Flow-Code`)
2. **Verify token broker & health**
   - Open `/api/health` and confirm `"flow": {"configured": true}`.
   - Open `/flow-test` in Chrome, enter `X-Flow-Code` if configured, and click **Check `/api/flow/token`**.
   - Expected banner: `Flow API: key configured and ready (token lifetime 300s)`.
3. **Run the live Hindi test phrase**
   - Select **Hindi (`hi`)** on `/flow-test`, click **▶ Start Flow Stream**, speak:
     `"पचास पीस, पंद्रह डॉलर, दो हफ्ते"`
   - Click **⏹ Stop & Commit** and confirm:
     - `WebSocket State` transitions `connecting_ws → authenticating → streaming → committed → final`
     - `Final Transcript` captures the phrase and `Detected Language` is populated
     - Live message log shows `auth` (with `[REDACTED]` token), equal-duration `append` packets, and `commit`
4. **Enable in main app**
   - Open `/app` → **🎤 Live Mic (Browser / API)** → verify engine toggle is set to **Auto** (badge shows **Wispr Flow**).
   - Keep **"Speak with Wispr Flow (app)"** ready on mobile/laptop as instant backup.

---

## If Something Fails: Quick Knobs Without Code Changes

Open `/flow-test` controls or append URL query params (`localStorage` also remembers them):

| Symptom | Change to try first | Protocol detail |
|---|---|---|
| Partial results lag / choppy audio | Set `?flow_chunk=16000` (1.0s chunks) instead of `8000` (0.5s) | All `append` chunks stay equal duration, 16 kHz mono 16-bit PCM WAV (`packet_duration: 1.0`) |
| `flow_auth_timeout` on slow Wi-Fi | Raise **Auth Timeout** to `4000` (`?flow_auth_timeout=4000`) | Default is `2000` ms waiting for `{status: "auth"}` |
| `flow_commit_timeout` after stopping | Raise **Commit Timeout** to `10000` (`?flow_commit_timeout=10000`) | Default is `6000` ms waiting for `{status: "text", final: true}` |
| Regional dialect / Hinglish misclassified | Switch between `hi` (`["hi", "en"]`), `mr` (`["mr", "en"]`), `gu` (`["gu", "en"]`) | Verify `language` list in live log's `auth` frame (`Haryanvi` maps to `["hi", "en"]`) |
| Server rejects `auth` frame | Inspect `SEND auth` frame in `/flow-test` **Live Message Log** | Verify `type: "auth"`, `access_token`, `language`, and `context.conversation` is `null` or non-empty `{id, participants, messages}` |

---

## Venue Ask for the Wispr Team (Copy-Paste Paragraph)

> Hi Wispr team! We built **Vyapar-Voice**, a voice-first B2B quote & three-way verification desk for Indian artisans for *India Runs on Voice*. Today our default mode uses the free Wispr Flow app directly alongside deterministic quote verification, and we already implemented your official client-side token broker (`POST /generate_access_token`) + 16 kHz PCM WAV `client_ws` streaming integration with trade-glossary `dictionary_context` behind a feature flag. If you're able to provision a temporary hackathon `fl-...` API key capped for our live demo, we can toggle it via one environment variable and benchmark Flow streaming live against Browser speech right in our `/noise-test` harness!
