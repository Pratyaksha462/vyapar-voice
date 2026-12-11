/**
 * Wispr Flow WebSocket Streaming ASR client (browser + testable CommonJS export).
 *
 * Implements the official Wispr Flow WebSocket protocol:
 * - Client-side JWT auth via /api/flow/token -> wss://.../client_ws?client_key=Bearer%20<JWT>
 * - First message: { type: "auth", access_token, language, context }
 * - Stream equal-duration 16 kHz mono 16-bit PCM WAV chunks (zero-padded final chunk)
 *   via { type: "append", position, audio_packets: { packets, volumes, packet_duration, audio_encoding: "wav", byte_encoding: "base64" } }
 * - End session via { type: "commit", total_packets }
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) {
    module.exports = factory();
  } else {
    root.FlowASR = factory();
  }
})(typeof self !== "undefined" ? self : this, function () {
  const TARGET_SAMPLE_RATE = 16000;
  const CHUNK_SAMPLES = 8000; // 0.5s equal-duration chunks at 16 kHz (tunable: 8000 or 16000)
  const PACKET_DURATION_SECS = CHUNK_SAMPLES / TARGET_SAMPLE_RATE; // 0.5
  const AUTH_TIMEOUT_MS = 2000;
  const COMMIT_TIMEOUT_MS = 6000;

  function _readRuntimeNumber(searchParams, ls, paramNames, lsKey, fallback) {
    if (searchParams) {
      for (const p of paramNames) {
        if (searchParams.has(p)) {
          const n = Number(searchParams.get(p));
          if (Number.isFinite(n) && n > 0) return n;
        }
      }
    }
    if (ls) {
      try {
        const raw = ls.getItem(lsKey);
        if (raw != null && raw !== "") {
          const n = Number(raw);
          if (Number.isFinite(n) && n > 0) return n;
        }
      } catch {}
    }
    return fallback;
  }

  function resolveConfig(overrides = {}) {
    let sp = null;
    let ls = null;
    if (overrides.search != null) {
      try { sp = new URLSearchParams(overrides.search); } catch {}
    } else if (typeof window !== "undefined" && window.location && window.location.search) {
      try { sp = new URLSearchParams(window.location.search); } catch {}
    }
    if (overrides.storage) {
      ls = overrides.storage;
    } else if (typeof window !== "undefined" && typeof window.localStorage !== "undefined") {
      ls = window.localStorage;
    }

    const rawChunk =
      overrides.chunkSamples != null
        ? Number(overrides.chunkSamples)
        : _readRuntimeNumber(sp, ls, ["flow_chunk", "flow_chunk_samples"], "vyaparFlowChunkSamples", CHUNK_SAMPLES);
    const chunkSamples = rawChunk === 16000 ? 16000 : CHUNK_SAMPLES;

    const rawAuth =
      overrides.authTimeoutMs != null
        ? Number(overrides.authTimeoutMs)
        : _readRuntimeNumber(sp, ls, ["flow_auth_timeout_ms", "flow_auth_timeout"], "vyaparFlowAuthTimeoutMs", AUTH_TIMEOUT_MS);
    const authTimeoutMs = Math.max(200, Math.min(30000, Number.isFinite(rawAuth) ? rawAuth : AUTH_TIMEOUT_MS));

    const rawCommit =
      overrides.commitTimeoutMs != null
        ? Number(overrides.commitTimeoutMs)
        : _readRuntimeNumber(sp, ls, ["flow_commit_timeout_ms", "flow_commit_timeout"], "vyaparFlowCommitTimeoutMs", COMMIT_TIMEOUT_MS);
    const commitTimeoutMs = Math.max(500, Math.min(60000, Number.isFinite(rawCommit) ? rawCommit : COMMIT_TIMEOUT_MS));

    return {
      chunkSamples,
      packetDurationSecs: chunkSamples / TARGET_SAMPLE_RATE,
      authTimeoutMs,
      commitTimeoutMs,
    };
  }

  function redactFrameForLog(frame) {
    if (!frame || typeof frame !== "object") return frame;
    const copy = JSON.parse(JSON.stringify(frame));
    if (typeof copy.access_token === "string" && copy.access_token) {
      copy.access_token = "[REDACTED]";
    }
    if (copy.audio_packets && Array.isArray(copy.audio_packets.packets)) {
      copy.audio_packets.packets = copy.audio_packets.packets.map(
        (p) => `<base64 wav (${typeof p === "string" ? p.length : 0} chars)>`
      );
    }
    return copy;
  }

  const ISO_LANG_MAP = {
    hi: "hi",
    hr: "hi",
    mr: "mr",
    gu: "gu",
    ta: "ta",
    te: "te",
    bn: "bn",
    kn: "kn",
    ml: "ml",
  };

  function buildLanguageList(lang) {
    const iso = ISO_LANG_MAP[(lang || "hi").toLowerCase()] || "hi";
    // Docs (request_schema.md): language is an optional list of ISO 639-1 codes;
    // mixed-language lists are supported for Hinglish/regional code-switching.
    return iso === "en" ? ["en"] : [iso, "en"];
  }

  async function hashIdentifier(raw) {
    const text = String(raw || "anonymous");
    if (typeof crypto !== "undefined" && crypto.subtle && typeof TextEncoder !== "undefined") {
      try {
        const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
        return Array.from(new Uint8Array(digest))
          .slice(0, 12)
          .map((b) => b.toString(16).padStart(2, "0"))
          .join("");
      } catch {}
    }
    let h = 2166136261;
    for (let i = 0; i < text.length; i++) {
      h ^= text.charCodeAt(i);
      h = Math.imul(h, 16777619);
    }
    return `vv-${(h >>> 0).toString(16)}`;
  }

  function resampleTo16kMono(inputFloat32, inputSampleRate, targetRate = TARGET_SAMPLE_RATE) {
    if (!inputFloat32 || !inputFloat32.length) return new Float32Array(0);
    if (!inputSampleRate || inputSampleRate === targetRate) {
      return inputFloat32 instanceof Float32Array ? inputFloat32 : new Float32Array(inputFloat32);
    }
    const ratio = inputSampleRate / targetRate;
    const outLen = Math.max(1, Math.floor(inputFloat32.length / ratio));
    const out = new Float32Array(outLen);
    for (let i = 0; i < outLen; i++) {
      const start = Math.floor(i * ratio);
      const end = Math.min(inputFloat32.length, Math.floor((i + 1) * ratio));
      if (end <= start) {
        out[i] = inputFloat32[Math.min(start, inputFloat32.length - 1)];
      } else {
        let acc = 0;
        for (let j = start; j < end; j++) acc += inputFloat32[j];
        out[i] = acc / (end - start);
      }
    }
    return out;
  }

  function floatToInt16(floatData) {
    const intData = new Int16Array(floatData.length);
    for (let i = 0; i < floatData.length; i++) {
      const s = Math.max(-1, Math.min(1, floatData[i]));
      intData[i] = s < 0 ? Math.floor(s * 32768) : Math.floor(s * 32767);
    }
    return intData;
  }

  function calculateVolume(floatData) {
    if (!floatData || !floatData.length) return 0;
    let sum = 0;
    for (let i = 0; i < floatData.length; i++) sum += floatData[i] * floatData[i];
    return Math.sqrt(sum / floatData.length);
  }

  function bytesToBase64(bytes) {
    if (typeof btoa === "function") {
      let binary = "";
      const chunk = 0x8000;
      for (let i = 0; i < bytes.length; i += chunk) {
        binary += String.fromCharCode.apply(null, bytes.subarray(i, i + chunk));
      }
      return btoa(binary);
    }
    return Buffer.from(bytes).toString("base64");
  }

  function encodeWavPacketBase64(int16Samples, sampleRate = TARGET_SAMPLE_RATE) {
    const numSamples = int16Samples.length;
    const dataByteLen = numSamples * 2;
    const buffer = new ArrayBuffer(44 + dataByteLen);
    const view = new DataView(buffer);

    const writeStr = (offset, str) => {
      for (let i = 0; i < str.length; i++) view.setUint8(offset + i, str.charCodeAt(i));
    };

    writeStr(0, "RIFF");
    view.setUint32(4, 36 + dataByteLen, true);
    writeStr(8, "WAVE");
    writeStr(12, "fmt ");
    view.setUint32(16, 16, true); // PCM chunk size
    view.setUint16(20, 1, true); // PCM format
    view.setUint16(22, 1, true); // Mono
    view.setUint32(24, sampleRate, true);
    view.setUint32(28, sampleRate * 2, true); // Byte rate
    view.setUint16(32, 2, true); // Block align
    view.setUint16(34, 16, true); // Bits per sample
    writeStr(36, "data");
    view.setUint32(40, dataByteLen, true);

    const outBytes = new Uint8Array(buffer);
    const pcmBytes = new Uint8Array(int16Samples.buffer, int16Samples.byteOffset, int16Samples.byteLength);
    outBytes.set(pcmBytes, 44);
    return bytesToBase64(outBytes);
  }

  class FlowASR {
    constructor(deps = {}) {
      this._fetch = deps.fetchFn || (typeof fetch === "function" ? fetch.bind(globalThis) : null);
      this._WebSocket = deps.WebSocketCtor || (typeof WebSocket === "function" ? WebSocket : null);
      this._navigator = deps.navigatorObj || (typeof navigator !== "undefined" ? navigator : null);
      this._AudioContext =
        deps.AudioContextCtor ||
        (typeof window !== "undefined" ? window.AudioContext || window.webkitAudioContext : null);

      const cfg = resolveConfig({
        chunkSamples: deps.chunkSamples,
        authTimeoutMs: deps.authTimeoutMs,
        commitTimeoutMs: deps.commitTimeoutMs,
        search: deps.search,
        storage: deps.storage,
      });
      this.chunkSamples = cfg.chunkSamples;
      this.packetDurationSecs = cfg.packetDurationSecs;
      this.authTimeoutMs = cfg.authTimeoutMs;
      this.commitTimeoutMs = cfg.commitTimeoutMs;

      this.ws = null;
      this.stream = null;
      this.audioCtx = null;
      this.sourceNode = null;
      this.processorNode = null;
      this.position = 0;
      this.chunkCount = 0;
      this.sampleBuffer = [];
      this.authenticated = false;
      this.committed = false;
      this.aborted = false;
      this.latestText = "";
      this.detectedLanguage = null;
      this.commitStartedAt = 0;
      this.authTimer = null;
      this.commitTimer = null;
      this._resolveStop = null;
      this._rejectStop = null;
      this._glossaryCache = null;
      this._onProtocolLog = typeof deps.onProtocolLog === "function" ? deps.onProtocolLog : null;
    }

    _logProtocol(dir, frame) {
      if (typeof this._onProtocolLog === "function") {
        this._onProtocolLog({
          dir,
          ts: new Date().toISOString(),
          frame: redactFrameForLog(frame),
        });
      }
    }

    async _getGlossary() {
      if (this._glossaryCache) return this._glossaryCache;
      try {
        const res = await this._fetch("/api/glossary");
        if (res.ok) {
          const data = await res.json();
          if (Array.isArray(data.terms)) {
            this._glossaryCache = data.terms;
            return this._glossaryCache;
          }
        }
      } catch {}
      return ["kodi", "darjan", "zari", "tana bana", "Banarasi", "saree"];
    }

    _emitState(cb, stateStr) {
      if (typeof cb === "function") cb(stateStr);
    }

    _cleanupAudio() {
      if (this.processorNode) {
        try { this.processorNode.disconnect(); } catch {}
        this.processorNode.onaudioprocess = null;
        this.processorNode = null;
      }
      if (this.sourceNode) {
        try { this.sourceNode.disconnect(); } catch {}
        this.sourceNode = null;
      }
      if (this.audioCtx) {
        try { this.audioCtx.close(); } catch {}
        this.audioCtx = null;
      }
      if (this.stream) {
        try { this.stream.getTracks().forEach((t) => t.stop()); } catch {}
        this.stream = null;
      }
    }

    _clearTimers() {
      if (this.authTimer) { clearTimeout(this.authTimer); this.authTimer = null; }
      if (this.commitTimer) { clearTimeout(this.commitTimer); this.commitTimer = null; }
    }

    _sendEqualChunk(samplesFloat32) {
      if (!this.ws || this.ws.readyState !== 1 || !this.authenticated) return;
      const fixed = new Float32Array(this.chunkSamples);
      fixed.set(samplesFloat32.subarray(0, Math.min(samplesFloat32.length, this.chunkSamples)));
      const int16 = floatToInt16(fixed);
      const volume = calculateVolume(fixed);
      const b64 = encodeWavPacketBase64(int16, TARGET_SAMPLE_RATE);

      const frame = {
        type: "append",
        position: this.position,
        audio_packets: {
          packets: [b64],
          volumes: [Number(volume.toFixed(6))],
          packet_duration: this.packetDurationSecs,
          audio_encoding: "wav",
          byte_encoding: "base64",
        },
      };
      this.ws.send(JSON.stringify(frame));
      this._logProtocol("send", frame);
      this.position += 1;
      this.chunkCount += 1;
    }

    _flushFullChunks() {
      while (this.sampleBuffer.length >= this.chunkSamples) {
        const slice = new Float32Array(this.sampleBuffer.splice(0, this.chunkSamples));
        this._sendEqualChunk(slice);
      }
    }

    _handleAudioFrame(floatSamples, sampleRate, onLevel) {
      const resampled = resampleTo16kMono(floatSamples, sampleRate, TARGET_SAMPLE_RATE);
      if (typeof onLevel === "function") onLevel(calculateVolume(resampled));
      for (let i = 0; i < resampled.length; i++) {
        this.sampleBuffer.push(resampled[i]);
      }
      if (this.authenticated) {
        this._flushFullChunks();
      }
    }

    async start({ lang = "hi", context = {}, deviceId = "", flowCode = "", onPartial, onFinal, onError, onLevel, onState, onProtocolLog } = {}) {
      if (!this._fetch || !this._WebSocket) {
        throw new Error("Browser WebSocket or fetch unavailable");
      }
      if (typeof onProtocolLog === "function") this._onProtocolLog = onProtocolLog;
      this.aborted = false;
      this.authenticated = false;
      this.committed = false;
      this.position = 0;
      this.chunkCount = 0;
      this.sampleBuffer = [];
      this.latestText = "";
      this.detectedLanguage = null;
      this._onFinal = onFinal;
      this._onError = onError;
      this._onState = onState;

      let effectiveCode = (flowCode || "").trim();
      if (!effectiveCode && typeof window !== "undefined" && typeof window.localStorage !== "undefined") {
        try { effectiveCode = (window.localStorage.getItem("vyaparFlowAccessCode") || "").trim(); } catch {}
      }
      const headers = {};
      if (deviceId) headers["X-Device-Id"] = deviceId;
      if (effectiveCode) headers["X-Flow-Code"] = effectiveCode;

      this._emitState(onState, "fetching_token");
      const tokRes = await this._fetch("/api/flow/token", {
        method: "POST",
        headers,
      });
      if (!tokRes.ok) {
        const err = new Error(`Token request failed (${tokRes.status})`);
        err.code = tokRes.status === 403 ? "flow_access_code_invalid" : "flow_unavailable";
        throw err;
      }
      const tokData = await tokRes.json();
      if (!tokData || !tokData.available || !tokData.access_token) {
        const err = new Error(tokData && tokData.reason ? tokData.reason : "flow_unavailable");
        err.code = (tokData && tokData.reason) || "flow_unavailable";
        throw err;
      }

      const glossary =
        Array.isArray(context.dictionary_context) && context.dictionary_context.length
          ? context.dictionary_context
          : await this._getGlossary();
      const userIdentifier = context.user_identifier || (await hashIdentifier(deviceId));

      const wsBase = tokData.ws_url || "wss://platform-api.wisprflow.ai/api/v1/dash/client_ws";
      const wsUrl = `${wsBase}?client_key=${encodeURIComponent(`Bearer ${tokData.access_token}`)}`;

      // Capture mic if running in browser; skip if test provides synthetic frames.
      if (this._navigator && this._navigator.mediaDevices && this._navigator.mediaDevices.getUserMedia && this._AudioContext) {
        this.stream = await this._navigator.mediaDevices.getUserMedia({
          audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true },
        });
        this.audioCtx = new this._AudioContext();
        this.sourceNode = this.audioCtx.createMediaStreamSource(this.stream);
        this.processorNode = this.audioCtx.createScriptProcessor(4096, 1, 1);
        const inputRate = this.audioCtx.sampleRate || 48000;
        this.processorNode.onaudioprocess = (ev) => {
          if (this.aborted || this.committed) return;
          const ch0 = ev.inputBuffer.getChannelData(0);
          this._handleAudioFrame(ch0, inputRate, onLevel);
        };
        this.sourceNode.connect(this.processorNode);
        this.processorNode.connect(this.audioCtx.destination);
      }

      this._emitState(onState, "connecting_ws");
      await new Promise((resolveAuth, rejectAuth) => {
        const ws = new this._WebSocket(wsUrl);
        this.ws = ws;

        this.authTimer = setTimeout(() => {
          if (!this.authenticated && !this.aborted) {
            const err = new Error(`Wispr Flow auth timeout (${this.authTimeoutMs}ms)`);
            err.code = "flow_auth_timeout";
            this.abort();
            rejectAuth(err);
          }
        }, this.authTimeoutMs);

        ws.onopen = () => {
          this._emitState(onState, "authenticating");
          const conversation =
            context.conversation && Array.isArray(context.conversation.messages) && context.conversation.messages.length
              ? context.conversation
              : null;
          const authFrame = {
            type: "auth",
            access_token: tokData.access_token,
            language: buildLanguageList(lang),
            context: {
              app: context.app || { name: "Vyapar-Voice", type: "other" },
              dictionary_context: glossary,
              user_identifier: userIdentifier,
              textbox_contents: context.textbox_contents || {
                before_text: "",
                selected_text: "",
                after_text: "",
              },
              screenshot: null,
              content_text: null,
              content_html: null,
              conversation,
            },
          };
          ws.send(JSON.stringify(authFrame));
          this._logProtocol("send", authFrame);
        };

        ws.onmessage = (event) => {
          if (this.aborted) return;
          let msg;
          try {
            msg = JSON.parse(event.data);
          } catch {
            return;
          }
          this._logProtocol("recv", msg);

          if (msg.status === "auth") {
            this.authenticated = true;
            if (this.authTimer) { clearTimeout(this.authTimer); this.authTimer = null; }
            this._emitState(onState, "streaming");
            this._flushFullChunks();
            resolveAuth();
            return;
          }

          if (msg.status === "text") {
            const body = msg.body || {};
            if (typeof body.text === "string" && body.text.trim()) {
              this.latestText = body.text.trim();
            }
            if (body.detected_language) {
              this.detectedLanguage = body.detected_language;
            }
            if (msg.final) {
              this._finishFinal();
            } else if (typeof onPartial === "function" && this.latestText) {
              onPartial(this.latestText, this.detectedLanguage);
            }
            return;
          }

          if (msg.status === "error" || msg.error) {
            const detail = msg.error || msg.message || "Wispr Flow error";
            const err = new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
            err.code = "flow_server_error";
            this._failPending(err);
            if (!this.authenticated) rejectAuth(err);
          }
        };

        ws.onerror = () => {
          const err = new Error("Wispr Flow WebSocket error");
          err.code = "flow_ws_error";
          this._failPending(err);
          if (!this.authenticated) rejectAuth(err);
        };

        ws.onclose = () => {
          if (this.aborted) return;
          if (!this.authenticated) {
            const err = new Error("Wispr Flow WebSocket closed before auth");
            err.code = "flow_ws_closed";
            rejectAuth(err);
            return;
          }
          if (this.committed && this._resolveStop) {
            if (this.latestText) {
              this._finishFinal();
            } else {
              const err = new Error("Wispr Flow closed without transcript");
              err.code = "flow_empty_transcript";
              this._failPending(err);
            }
          }
        };
      });
    }

    _finishFinal() {
      if (!this._resolveStop) return;
      this._clearTimers();
      this._cleanupAudio();
      const latencyMs = this.commitStartedAt ? Math.max(0, Math.round(Date.now() - this.commitStartedAt)) : 0;
      const result = {
        transcript: this.latestText,
        detectedLanguage: this.detectedLanguage,
        latencyMs,
        chunksSent: this.chunkCount,
      };
      const resolve = this._resolveStop;
      this._resolveStop = null;
      this._rejectStop = null;
      this._emitState(this._onState, "final");
      try { if (this.ws && this.ws.readyState === 1) this.ws.close(); } catch {}
      this.ws = null;
      if (typeof this._onFinal === "function") this._onFinal(result);
      resolve(result);
    }

    _failPending(err) {
      this._clearTimers();
      this._cleanupAudio();
      const reject = this._rejectStop;
      this._resolveStop = null;
      this._rejectStop = null;
      this._emitState(this._onState, "error");
      try { if (this.ws) this.ws.close(); } catch {}
      this.ws = null;
      if (typeof this._onError === "function") this._onError(err);
      if (reject) reject(err);
    }

    async stop() {
      if (this.aborted) return { transcript: "", detectedLanguage: null, latencyMs: 0, chunksSent: this.chunkCount };
      this.committed = true;
      this._cleanupAudio();

      if (this.ws && this.ws.readyState === 1 && this.authenticated) {
        if (this.sampleBuffer.length > 0) {
          this._flushFullChunks();
          if (this.sampleBuffer.length > 0) {
            const rem = new Float32Array(this.sampleBuffer.splice(0, this.sampleBuffer.length));
            this._sendEqualChunk(rem); // pads remaining tail with zeros to exact CHUNK_SAMPLES
          }
        }
        this.commitStartedAt = Date.now();
        this._emitState(this._onState, "committed");
        const commitFrame = { type: "commit", total_packets: this.position };
        this.ws.send(JSON.stringify(commitFrame));
        this._logProtocol("send", commitFrame);
      } else {
        throw new Error("Wispr Flow WebSocket not connected");
      }

      return new Promise((resolve, reject) => {
        this._resolveStop = resolve;
        this._rejectStop = reject;
        this.commitTimer = setTimeout(() => {
          const err = new Error(`Wispr Flow commit timeout (${this.commitTimeoutMs}ms)`);
          err.code = "flow_commit_timeout";
          this.abort();
          reject(err);
        }, this.commitTimeoutMs);
      });
    }

    abort() {
      this.aborted = true;
      this._clearTimers();
      this._cleanupAudio();
      if (this.ws) {
        try { this.ws.close(); } catch {}
        this.ws = null;
      }
      this._resolveStop = null;
      this._rejectStop = null;
    }
  }

  FlowASR.TARGET_SAMPLE_RATE = TARGET_SAMPLE_RATE;
  FlowASR.CHUNK_SAMPLES = CHUNK_SAMPLES;
  FlowASR.PACKET_DURATION_SECS = PACKET_DURATION_SECS;
  FlowASR.AUTH_TIMEOUT_MS = AUTH_TIMEOUT_MS;
  FlowASR.COMMIT_TIMEOUT_MS = COMMIT_TIMEOUT_MS;
  FlowASR.resolveConfig = resolveConfig;
  FlowASR.redactFrameForLog = redactFrameForLog;
  FlowASR.buildLanguageList = buildLanguageList;
  FlowASR.resampleTo16kMono = resampleTo16kMono;
  FlowASR.floatToInt16 = floatToInt16;
  FlowASR.encodeWavPacketBase64 = encodeWavPacketBase64;
  FlowASR.calculateVolume = calculateVolume;

  return FlowASR;
});
