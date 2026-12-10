const assert = require("assert");
const FlowASR = require("../static/flow_asr.js");

// Fake WebSocket implementing the exact Wispr Flow protocol
class FakeFlowWebSocket {
  constructor(url) {
    this.url = url;
    this.readyState = 0; // CONNECTING
    this.sent = [];
    this.onopen = null;
    this.onmessage = null;
    this.onerror = null;
    this.onclose = null;
    FakeFlowWebSocket.instances.push(this);

    setTimeout(() => {
      if (this.readyState !== 0) return;
      this.readyState = 1; // OPEN
      if (this.onopen) this.onopen();
    }, 10);
  }

  send(raw) {
    const msg = JSON.parse(raw);
    this.sent.push(msg);

    if (msg.type === "auth" && !FakeFlowWebSocket.dropAuth) {
      setTimeout(() => {
        if (this.onmessage && this.readyState === 1) {
          this.onmessage({ data: JSON.stringify({ status: "auth" }) });
        }
      }, 10);
    } else if (msg.type === "append") {
      if (this.sent.filter((m) => m.type === "append").length === 1) {
        setTimeout(() => {
          if (this.onmessage && this.readyState === 1) {
            this.onmessage({
              data: JSON.stringify({
                status: "text",
                position: msg.position,
                final: false,
                body: { text: "पचास पीस", detected_language: "hi" },
              }),
            });
          }
        }, 5);
      }
    } else if (msg.type === "commit" && !FakeFlowWebSocket.dropFinal) {
      setTimeout(() => {
        if (this.onmessage && this.readyState === 1) {
          this.onmessage({
            data: JSON.stringify({
              status: "text",
              position: msg.total_packets,
              final: true,
              body: { text: "पचास पीस पंद्रह सौ रुपये दो हफ्ते", detected_language: "hi" },
            }),
          });
        }
      }, 15);
    }
  }

  close() {
    this.readyState = 3;
    if (this.onclose) this.onclose();
  }
}
FakeFlowWebSocket.instances = [];
FakeFlowWebSocket.dropAuth = false;
FakeFlowWebSocket.dropFinal = false;

async function runTests() {
  // 1. Verify resampling + equal-duration WAV framing
  assert.deepStrictEqual(FlowASR.buildLanguageList("hi"), ["hi", "en"]);
  assert.deepStrictEqual(FlowASR.buildLanguageList("hr"), ["hi", "en"]);
  assert.deepStrictEqual(FlowASR.buildLanguageList("mr"), ["mr", "en"]);
  assert.deepStrictEqual(FlowASR.buildLanguageList("gu"), ["gu", "en"]);

  const in48k = new Float32Array(48000).fill(0.25);
  const res16k = FlowASR.resampleTo16kMono(in48k, 48000, 16000);
  assert.strictEqual(res16k.length, 16000);

  const wavB64 = FlowASR.encodeWavPacketBase64(new Int16Array(FlowASR.CHUNK_SAMPLES), 16000);
  const wavBuf = Buffer.from(wavB64, "base64");
  assert.strictEqual(wavBuf.subarray(0, 4).toString("ascii"), "RIFF");
  assert.strictEqual(wavBuf.subarray(8, 12).toString("ascii"), "WAVE");
  assert.strictEqual(wavBuf.length, 44 + FlowASR.CHUNK_SAMPLES * 2);

  // 2. Full streaming session: /api/flow/token -> client_ws -> auth -> append (equal chunks + padded tail) -> commit -> final
  FakeFlowWebSocket.instances = [];
  FakeFlowWebSocket.dropAuth = false;
  FakeFlowWebSocket.dropFinal = false;

  const fakeFetch = async (url) => {
    if (url === "/api/flow/token") {
      return {
        ok: true,
        status: 200,
        json: async () => ({
          available: true,
          access_token: "jwt-fake-123",
          expires_in: 600,
          ws_url: "wss://fake-flow.test/api/v1/dash/client_ws",
        }),
      };
    }
    if (url === "/api/glossary") {
      return {
        ok: true,
        status: 200,
        json: async () => ({ terms: ["kodi", "darjan", "zari", "tana bana"], count: 4 }),
      };
    }
    throw new Error(`Unexpected fetch ${url}`);
  };

  const partials = [];
  const levels = [];
  const asr = new FlowASR({ fetchFn: fakeFetch, WebSocketCtor: FakeFlowWebSocket });

  await asr.start({
    lang: "hr",
    deviceId: "device-xyz",
    context: {
      conversation: {
        id: "deal-7",
        participants: ["Buyer", "Artisan"],
        messages: [{ role: "user", content: "What is your MOQ and price for 50 pieces?" }],
      },
    },
    onPartial: (t, dl) => partials.push({ t, dl }),
    onLevel: (v) => levels.push(v),
  });

  // Feed 1.25s of 16kHz audio (= 20000 samples => 2 full 8000-sample chunks + 4000 tail samples padded to 8000 on stop)
  asr._handleAudioFrame(new Float32Array(12000).fill(0.1), 16000, (v) => levels.push(v));
  asr._handleAudioFrame(new Float32Array(8000).fill(0.2), 16000, (v) => levels.push(v));

  const finalRes = await asr.stop();
  assert.strictEqual(finalRes.transcript, "पचास पीस पंद्रह सौ रुपये दो हफ्ते");
  assert.strictEqual(finalRes.detectedLanguage, "hi");
  assert.strictEqual(finalRes.chunksSent, 3); // 8000 + 8000 + padded(4000->8000)
  assert.ok(partials.length >= 1);
  assert.ok(levels.length >= 2);

  const ws = FakeFlowWebSocket.instances[0];
  assert.strictEqual(ws.url, "wss://fake-flow.test/api/v1/dash/client_ws?client_key=Bearer%20jwt-fake-123");

  const authMsg = ws.sent[0];
  assert.strictEqual(authMsg.type, "auth");
  assert.strictEqual(authMsg.access_token, "jwt-fake-123");
  assert.deepStrictEqual(authMsg.language, ["hi", "en"]);
  assert.strictEqual(authMsg.context.app.name, "Vyapar-Voice");
  assert.strictEqual(authMsg.context.app.type, "other");
  assert.deepStrictEqual(authMsg.context.dictionary_context, ["kodi", "darjan", "zari", "tana bana"]);
  assert.ok(authMsg.context.user_identifier && authMsg.context.user_identifier !== "device-xyz");
  assert.strictEqual(authMsg.context.conversation.id, "deal-7");

  const appends = ws.sent.filter((m) => m.type === "append");
  assert.strictEqual(appends.length, 3);
  assert.strictEqual(appends[0].position, 0);
  assert.strictEqual(appends[1].position, 1);
  assert.strictEqual(appends[2].position, 2);
  appends.forEach((a) => {
    assert.strictEqual(a.audio_packets.audio_encoding, "wav");
    assert.strictEqual(a.audio_packets.byte_encoding, "base64");
    assert.strictEqual(a.audio_packets.packet_duration, 0.5);
    assert.strictEqual(a.audio_packets.packets.length, a.audio_packets.volumes.length);
    const decodedLen = Buffer.from(a.audio_packets.packets[0], "base64").length;
    assert.strictEqual(decodedLen, 44 + FlowASR.CHUNK_SAMPLES * 2); // ALL chunks strictly equal duration
  });

  const commitMsg = ws.sent[ws.sent.length - 1];
  assert.strictEqual(commitMsg.type, "commit");
  assert.strictEqual(commitMsg.total_packets, 3);

  // 3. Token unavailable throws cleanly so caller falls back
  const unavailAsr = new FlowASR({
    fetchFn: async () => ({ ok: true, status: 200, json: async () => ({ available: false }) }),
    WebSocketCtor: FakeFlowWebSocket,
  });
  await assert.rejects(() => unavailAsr.start({ lang: "hi" }), /flow_unavailable/);

  // 4. Tunable URL params (?flow_chunk=16000) + redacted protocol log
  FakeFlowWebSocket.instances = [];
  const logs = [];
  const tunedAsr = new FlowASR({
    fetchFn: fakeFetch,
    WebSocketCtor: FakeFlowWebSocket,
    search: "?flow_chunk=16000&flow_auth_timeout=3500&flow_commit_timeout=8500",
    onProtocolLog: (entry) => logs.push(entry),
  });
  assert.strictEqual(tunedAsr.chunkSamples, 16000);
  assert.strictEqual(tunedAsr.packetDurationSecs, 1.0);
  assert.strictEqual(tunedAsr.authTimeoutMs, 3500);
  assert.strictEqual(tunedAsr.commitTimeoutMs, 8500);

  await tunedAsr.start({ lang: "hi", deviceId: "tuned-dev" });
  tunedAsr._handleAudioFrame(new Float32Array(16000).fill(0.15), 16000);
  const tunedRes = await tunedAsr.stop();
  assert.strictEqual(tunedRes.chunksSent, 1);

  const authLog = logs.find((l) => l.dir === "send" && l.frame.type === "auth");
  assert.ok(authLog);
  assert.strictEqual(authLog.frame.access_token, "[REDACTED]");
  assert.ok(!JSON.stringify(logs).includes("jwt-fake-123"));

  console.log("test_flow_asr.js: all protocol assertions passed");
}

runTests().catch((err) => {
  console.error(err);
  process.exit(1);
});
