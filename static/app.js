// Supported artisan languages: speech-recognition locale, TTS voice key and all
// spoken / labelled strings. Spoken prompts are in native script so the
// regional neural voices (and the browser fallback) pronounce them properly.
const LANGS = {
  hi: {
    rec: "hi-IN",
    tts: "hi-IN",
    ready: "Ready. Speak in Hindi, Hinglish, or regional English.",
    replay: "🔊 हिंदी में सुनें",
    readbackTitle: "Audio Read-Back (Hindi Verification):",
    sayConfirm: "Say 'Haan, theek hai' or Tap Confirm",
    noise: "बहुत शोर है, कृपया माइक के पास आकर दोबारा बोलें।",
    thanks: "धन्यवाद। संदेश व्हाट्सऐप पर भेजने के लिए तैयार है।",
    copied: "संदेश कॉपी हो गया है।",
  },
  mr: {
    rec: "mr-IN",
    tts: "mr-IN",
    ready: "Ready. Speak in Marathi (or Hinglish / English).",
    replay: "🔊 मराठीत ऐका",
    readbackTitle: "Audio Read-Back (Marathi Verification):",
    sayConfirm: "Say 'हो, बरोबर आहे' or Tap Confirm",
    noise: "खूप गोंगाट आहे, कृपया माइकच्या जवळ येऊन पुन्हा बोला.",
    thanks: "धन्यवाद. संदेश व्हॉट्सॲपवर पाठवण्यासाठी तयार आहे.",
    copied: "संदेश कॉपी झाला आहे.",
  },
  hr: {
    rec: "hi-IN",
    tts: "hi-IN",
    ready: "Ready. Speak in Haryanvi, Hindi, or Hinglish.",
    replay: "🔊 हरियाणवी म सुणो",
    readbackTitle: "Audio Read-Back (Haryanvi-aware Hindi Verification):",
    sayConfirm: "Say 'हाँ, ठीक सै' or Tap Confirm",
    noise: "घणा शोर हो रह्या सै, माइक के धोरै आकै दोबारा बोलो।",
    thanks: "धन्यवाद। संदेश व्हाट्सऐप पै भेजण खातर तैयार सै।",
    copied: "संदेश कॉपी हो गया सै।",
  },
  gu: {
    rec: "gu-IN",
    tts: "gu-IN",
    ready: "Ready. Speak in Gujarati (or Gujlish / English).",
    replay: "🔊 ગુજરાતીમાં સાંભળો",
    readbackTitle: "Audio Read-Back (Gujarati Verification):",
    sayConfirm: "Say 'હા, બરાબર છે' or Tap Confirm",
    noise: "ઘણો ઘોંઘાટ છે, કૃપા કરીને માઇકની નજીક આવીને ફરીથી બોલો.",
    thanks: "આભાર. સંદેશ વોટ્સએપ પર મોકલવા માટે તૈયાર છે.",
    copied: "સંદેશ કૉપિ થઈ ગયો છે.",
  },
};
const TTS_LOCALES = { hi: "hi-IN", mr: "mr-IN", hr: "hi-IN", gu: "gu-IN", en: "en-IN" };

// Words that mean "yes, send it" in each language, in Latin and native script.
const CONFIRM_WORDS = [
  "haan", "han", "theek", "thik", "yes", "ok", "confirm", "send", "bhej",
  "हाँ", "हां", "ठीक", "सही", "भेज", "भेजो", "पक्का", "मंज़ूर", "मंजूर", "ओके", "सै",
  "हो", "होय", "बरोबर", "पाठवा",
  "હા", "બરાબર", "ઠીક", "મોકલ",
];

function getOrCreateDeviceId() {
  try {
    let id = localStorage.getItem("vyaparDeviceId");
    if (!id) {
      id =
        typeof crypto !== "undefined" && crypto.randomUUID
          ? crypto.randomUUID()
          : `vv-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
      localStorage.setItem("vyaparDeviceId", id);
    }
    return id;
  } catch {
    return "ephemeral-device";
  }
}

function loadSavedLang() {
  try {
    const saved = localStorage.getItem("vyaparLang");
    return saved && LANGS[saved] ? saved : "hi";
  } catch {
    return "hi";
  }
}

const state = {
  lang: loadSavedLang(), // "hi" | "mr" | "hr" | "gu"
  deviceId: getOrCreateDeviceId(),
  phase: "IDLE", // IDLE | LISTENING | PROCESSING | VERIFYING | CONFIRMED
  editMode: false,
  currentDraftId: null,
  currentEnglish: "",
  currentReadback: "",
  readbackLang: "hi",
  currentEntities: null,
  activeHistoryId: null,
  historyItems: [],
  activeBuyerContext: null,
  conversationThread: [],
  isSpeaking: false,
  speechToken: 0,
  ttsAbortController: null,
  lastSpokenText: "",
  lastSpeechEndedAt: 0,
  recognition: null,
  silenceTimer: null,
  startDelayTimer: null,
  stopListeningFn: null,
  abortListeningFn: null,
  audioStream: null,
  audioCtx: null,
  noiseInterval: null,
};

const els = {
  engineBadge: document.getElementById("engineBadge"),
  micBtn: document.getElementById("micBtn"),
  micLabel: document.getElementById("micLabel"),
  noiseBar: document.getElementById("noiseBar"),
  noiseStatus: document.getElementById("noiseStatus"),
  statusText: document.getElementById("statusText"),
  transcriptCard: document.getElementById("transcriptCard"),
  heardText: document.getElementById("heardText"),
  draftCard: document.getElementById("draftCard"),
  warningBanner: document.getElementById("warningBanner"),
  englishDraft: document.getElementById("englishDraft"),
  glossaryBadge: document.getElementById("glossaryBadge"),
  hindiReadback: document.getElementById("hindiReadback"), // shows the read-back in the chosen language
  readbackTitle: document.getElementById("readbackTitle"),
  langPills: document.querySelectorAll(".lang-pill"),
  verifyGate: document.getElementById("verifyGate"),
  sendActions: document.getElementById("sendActions"),
  confirmBtn: document.getElementById("confirmBtn"),
  voiceEditBtn: document.getElementById("voiceEditBtn"),
  replayAudioBtn: document.getElementById("replayAudioBtn"),
  copyBtn: document.getElementById("copyBtn"),
  whatsappBtn: document.getElementById("whatsappBtn"),
  newOrderBtn: document.getElementById("newOrderBtn"),
  noiseTestBtn: document.getElementById("noiseTestBtn"),
  manualInput: document.getElementById("manualInput"),
  manualSubmit: document.getElementById("manualSubmit"),
  buyerMsgInput: document.getElementById("buyerMsgInput"),
  listenBuyerBtn: document.getElementById("listenBuyerBtn"),
  buyerTranslationBox: document.getElementById("buyerTranslationBox"),
  buyerTranslationTitle: document.getElementById("buyerTranslationTitle"),
  buyerTranslatedText: document.getElementById("buyerTranslatedText"),
  buyerSummaryPoints: document.getElementById("buyerSummaryPoints"),
  buyerContextPill: document.getElementById("buyerContextPill"),
  buyerContextText: document.getElementById("buyerContextText"),
  clearBuyerCtxBtn: document.getElementById("clearBuyerCtxBtn"),
  threadCard: document.getElementById("threadCard"),
  threadList: document.getElementById("threadList"),
  clearThreadBtn: document.getElementById("clearThreadBtn"),
  historyList: document.getElementById("historyList"),
};

// 1. Check backend status (Zero-Key vs Live LLM)
async function loadStatus() {
  try {
    const res = await fetch("/api/status");
    const data = await res.json();
    els.engineBadge.textContent = data.engine_label;
  } catch {
    els.engineBadge.textContent = "Backend Offline";
  }
}

const LANG_TAGS = { hi: "HI", mr: "MR", hr: "HR", gu: "GU" };
const SNIPPET_MAX = 70;

function historySnippet(item) {
  const isEdit = item.transcript.startsWith("[EDIT]");
  const text = item.transcript.replace(/^\[EDIT\]\s*/, "").trim();
  const short = text.length > SNIPPET_MAX ? `${text.slice(0, SNIPPET_MAX).trimEnd()}…` : text;
  return isEdit ? `✏️ Edit: ${short}` : short;
}

function renderHistory() {
  els.historyList.innerHTML = "";
  if (!state.historyItems.length) {
    els.historyList.innerHTML = '<li class="history-empty">No quotes generated yet.</li>';
    return;
  }
  state.historyItems.forEach((item) => {
    const li = document.createElement("li");
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "history-item" + (item.id === state.activeHistoryId ? " active" : "");
    btn.dataset.id = String(item.id);
    btn.setAttribute("aria-label", `Open quote ${item.id}: ${historySnippet(item)}`);

    const meta = document.createElement("span");
    meta.className = "history-meta";
    const status = document.createElement("span");
    status.className = "history-status " + (item.confirmed ? "confirmed" : "draft");
    status.textContent = item.confirmed ? "✅ Confirmed" : "⏳ Draft";
    const tag = document.createElement("span");
    tag.className = "history-lang";
    tag.textContent = LANG_TAGS[item.lang] || "HI";
    meta.append(status, tag);

    const text = document.createElement("span");
    text.className = "history-text";
    text.textContent = historySnippet(item); // textContent: never interpret transcript as HTML

    btn.append(meta, text);
    btn.addEventListener("click", () => loadHistoryItem(item));
    li.appendChild(btn);
    els.historyList.appendChild(li);
  });
}

async function loadHistory() {
  try {
    const res = await fetch("/api/history", {
      headers: { "X-Device-Id": state.deviceId },
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    state.historyItems = data.items || [];
    renderHistory();
  } catch {
    els.historyList.innerHTML = '<li class="history-empty">Could not load history.</li>';
  }
}

// Tap a past quote: put it back on screen as the active draft, ready to replay or edit by voice.
function loadHistoryItem(item) {
  // Stop anything still talking / listening from the previous quote.
  if (currentAudio) { currentAudio.pause(); currentAudio = null; }
  if ("speechSynthesis" in window) window.speechSynthesis.cancel();
  if (state.phase === "LISTENING" && state.abortListeningFn) {
    state.abortListeningFn();
  } else if (state.phase === "LISTENING" && state.recognition) {
    const rec = state.recognition;
    rec.onresult = rec.onerror = rec.onend = null; // drop any late result from the old session
    rec.abort();
    stopNoiseMeter();
  }

  const lang = LANGS[item.lang] ? item.lang : "hi";
  const readback = item.local_readback || item.hindi_readback || "";

  state.editMode = false;
  state.activeHistoryId = item.id;
  state.currentDraftId = item.id;
  state.currentEnglish = item.english_draft;
  state.currentReadback = readback;
  state.readbackLang = lang;
  state.currentEntities = item.entities || null;

  // Speak / listen in the language the quote was made in (no re-render: we already have its read-back).
  setLang(lang, { rerender: false });

  els.transcriptCard.classList.remove("hidden");
  els.heardText.textContent = `"${item.transcript.replace(/^\[EDIT\]\s*/, "")}"`;

  renderDraft({
    english_draft: item.english_draft,
    local_readback: readback,
    highlights: item.highlights || [],
    glossary_applied: item.glossary_applied || [],
    confidence_warning: null,
  });

  const tip = item.entities
    ? 'Quote loaded. Tap 🔊 Replay, or ✏️ Edit by Voice (e.g. "Change quantity to 100 pieces").'
    : "Quote loaded for replay. Its details couldn't be recovered, so voice edit is off. Draft a new quote instead.";
  setPhase("VERIFYING", tip);

  renderHistory(); // move the "active" marker
  const reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  els.draftCard.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "start" });
  els.draftCard.classList.remove("flash");
  void els.draftCard.offsetWidth; // restart the highlight animation
  els.draftCard.classList.add("flash");
}

// 2. UI State Machine
function setPhase(phase, message) {
  state.phase = phase;
  els.micBtn.className = "mic-btn";
  if (phase === "IDLE" || phase === "CONFIRMED") {
    els.micBtn.classList.add("state-idle");
    els.micLabel.textContent = "Tap to Speak (Bolein)";
  } else if (phase === "LISTENING") {
    els.micBtn.classList.add("state-listening");
    els.micLabel.textContent = state.editMode
      ? "Listening for Edit..."
      : "Listening... Tap to Stop";
  } else if (phase === "PROCESSING") {
    els.micBtn.classList.add("state-processing");
    els.micLabel.textContent = "Drafting B2B Reply...";
  } else if (phase === "VERIFYING") {
    els.micBtn.classList.add("state-idle");
    els.micLabel.textContent = LANGS[state.lang].sayConfirm;
  }
  if (message) els.statusText.textContent = message;
}

// 3. Text-to-Speech (Neural Hindi / Marathi / Haryanvi / Gujarati / Indian English via /api/tts, with browser fallback)
let currentAudio = null;

function stopSpeaking() {
  state.speechToken += 1;
  if (state.ttsAbortController) {
    try { state.ttsAbortController.abort(); } catch {}
    state.ttsAbortController = null;
  }
  if (currentAudio) {
    currentAudio.onended = null;
    currentAudio.onerror = null;
    try { currentAudio.pause(); } catch {}
    currentAudio = null;
  }
  if ("speechSynthesis" in window) {
    window.speechSynthesis.cancel();
  }
  if (state.isSpeaking) {
    state.isSpeaking = false;
    state.lastSpeechEndedAt = Date.now();
  }
}

function stripSpokenEcho(rawText, spokenRef) {
  const cleanText = (rawText || "").trim();
  const ref = (spokenRef || "").trim();
  if (!cleanText || !ref) return cleanText;

  const norm = (w) => w.toLowerCase().replace(/[.,!?;:।"'()\[\]]+/g, "").trim();
  const capWords = cleanText.split(/\s+/).filter(Boolean);
  const refWords = ref.split(/\s+/).map(norm).filter(Boolean);
  if (capWords.length < 5 || refWords.length < 5) return cleanText;

  // Build lookup of 5-word n-grams from the app's own spoken TTS output.
  const ngrams = new Set();
  for (let i = 0; i <= refWords.length - 5; i++) {
    ngrams.add(refWords.slice(i, i + 5).join(" "));
  }

  const capNorm = capWords.map(norm);
  const drop = new Array(capWords.length).fill(false);
  for (let i = 0; i <= capNorm.length - 5; i++) {
    if (ngrams.has(capNorm.slice(i, i + 5).join(" "))) {
      for (let k = i; k < i + 5; k++) drop[k] = true;
    }
  }
  return capWords.filter((_, idx) => !drop[idx]).join(" ").trim();
}

async function speakText(text, lang = "hi", onDone = null) {
  // Strict half-duplex: never keep the mic open while the computer starts speaking.
  if (state.phase === "LISTENING" && state.abortListeningFn) {
    state.abortListeningFn();
    setPhase("IDLE");
  }

  stopSpeaking();
  const myToken = state.speechToken;
  state.isSpeaking = true;
  state.lastSpokenText = text;
  const controller = typeof AbortController !== "undefined" ? new AbortController() : null;
  state.ttsAbortController = controller;

  const finishSpeech = () => {
    if (myToken !== state.speechToken) return;
    state.isSpeaking = false;
    state.lastSpeechEndedAt = Date.now();
    if (onDone) onDone();
  };

  try {
    const res = await fetch("/api/tts", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, lang }),
      signal: controller ? controller.signal : undefined,
    });
    if (!res.ok) throw new Error("TTS endpoint failed");

    const blob = await res.blob();
    if (myToken !== state.speechToken || state.phase === "LISTENING") return;
    if (!blob.size) throw new Error("Empty audio");
    const url = URL.createObjectURL(blob);
    currentAudio = new Audio(url);
    currentAudio.onended = () => {
      URL.revokeObjectURL(url);
      currentAudio = null;
      finishSpeech();
    };
    currentAudio.onerror = () => {
      URL.revokeObjectURL(url);
      currentAudio = null;
      finishSpeech();
    };
    await currentAudio.play();
  } catch (err) {
    if (myToken !== state.speechToken || state.phase === "LISTENING") return;
    if (err && err.name === "AbortError") return;
    // Graceful offline fallback to browser speechSynthesis
    if (!("speechSynthesis" in window)) {
      finishSpeech();
      return;
    }
    const utter = new SpeechSynthesisUtterance(text);
    const voices = window.speechSynthesis.getVoices();
    const locale = TTS_LOCALES[lang] || "hi-IN";
    const match = voices.find((v) => v.lang.toLowerCase().replace("_", "-").startsWith(locale.toLowerCase()));
    if (match) utter.voice = match;
    utter.lang = locale;
    utter.rate = 0.95;
    utter.onend = finishSpeech;
    utter.onerror = finishSpeech;
    window.speechSynthesis.speak(utter);
  }
}

// Speak in the artisan's currently selected language.
function speakLocal(text, onDone) {
  return speakText(text, state.lang, onDone);
}
// 4. Web Audio Ambient Noise Monitor
async function startNoiseMeter() {
  try {
    state.audioStream = await navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
    });
    const ctx = new (window.AudioContext || window.webkitAudioContext)();
    state.audioCtx = ctx;
    const src = ctx.createMediaStreamSource(state.audioStream);
    const analyser = ctx.createAnalyser();
    analyser.fftSize = 256;
    src.connect(analyser);
    const data = new Uint8Array(analyser.frequencyBinCount);

    state.noiseInterval = setInterval(() => {
      analyser.getByteFrequencyData(data);
      const avg = data.reduce((a, b) => a + b, 0) / data.length;
      const pct = Math.min(100, Math.round((avg / 128) * 100));
      els.noiseBar.style.width = `${Math.max(8, pct)}%`;
      if (pct > 75) {
        els.noiseBar.style.background = "#eab308";
        els.noiseStatus.textContent = "Loud Background!";
      } else {
        els.noiseBar.style.background = "#16a34a";
        els.noiseStatus.textContent = "Clear";
      }
    }, 150);
  } catch {
    els.noiseStatus.textContent = "Mic permission skipped";
  }
}

function stopNoiseMeter() {
  if (state.noiseInterval) {
    clearInterval(state.noiseInterval);
    state.noiseInterval = null;
  }
  if (state.audioStream) {
    state.audioStream.getTracks().forEach((t) => t.stop());
    state.audioStream = null;
  }
  if (state.audioCtx) {
    try { state.audioCtx.close(); } catch {}
    state.audioCtx = null;
  }
  els.noiseBar.style.width = "10%";
  els.noiseBar.style.background = "#16a34a";
  els.noiseStatus.textContent = "Calm";
}

function triggerNoiseWarning() {
  els.micBtn.className = "mic-btn state-warning";
  els.noiseBar.style.width = "92%";
  els.noiseBar.style.background = "#eab308";
  els.noiseStatus.textContent = "Too Noisy (Loom Noise)";
  const msg = LANGS[state.lang].noise;
  els.statusText.textContent = `⚠️ ${msg}`;
  speakLocal(msg, () => {
    setTimeout(() => {
      stopNoiseMeter();
      setPhase("IDLE", "Ready. Step closer to the mic and try again.");
    }, 800);
  });
}

// 5. Speech Recognition (Browser Native — Zero API Key)
const MIC_ERROR_HINTS = {
  "not-allowed": "Microphone blocked. Click the 🔒 icon in the address bar, allow Microphone, then reload.",
  "service-not-allowed": "Speech service blocked. Use Chrome (not an embedded/IDE browser) and allow the microphone.",
  network: "Chrome's speech service can't be reached (it needs internet; office Wi-Fi/VPN often blocks it). Try a phone hotspot.",
  "audio-capture": "No microphone found. Check that a mic is connected and selected in system settings.",
  "language-not-supported": "This browser has no speech model for the selected language. Try Hindi or use the manual box.",
};

function clearSilenceTimer() {
  if (state.silenceTimer) {
    clearTimeout(state.silenceTimer);
    state.silenceTimer = null;
  }
}

function startListening(confirmOnly = false) {
  const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRec) {
    els.statusText.textContent =
      "Speech recognition isn't available in this browser. Open the app in Google Chrome, or use the Quick Test buttons below.";
    return;
  }
  if (!window.isSecureContext) {
    els.statusText.textContent =
      "The mic only works on http://localhost or HTTPS. Open http://localhost:8000 (not an IP address).";
    return;
  }

  // Strict half-duplex: stop any playing TTS audio before opening the mic so the speaker is never transcribed.
  const wasSpeaking =
    state.isSpeaking ||
    Boolean(currentAudio) ||
    ("speechSynthesis" in window && window.speechSynthesis.speaking) ||
    Date.now() - state.lastSpeechEndedAt < 250;
  stopSpeaking();

  clearSilenceTimer();
  if (state.startDelayTimer) {
    clearTimeout(state.startDelayTimer);
    state.startDelayTimer = null;
  }
  const rec = new SpeechRec();
  rec.lang = LANGS[state.lang].rec; // hi-IN | mr-IN | gu-IN
  rec.continuous = true;
  rec.interimResults = true;
  rec.maxAlternatives = 1;
  state.recognition = rec;

  let finalTranscript = "";
  let interimTranscript = "";
  let submitted = false;
  let cancelled = false;
  let stopping = false;

  const submitCaptured = () => {
    if (submitted || cancelled) return;
    clearSilenceTimer();
    if (state.startDelayTimer) {
      clearTimeout(state.startDelayTimer);
      state.startDelayTimer = null;
    }
    stopNoiseMeter();
    state.recognition = null;
    state.stopListeningFn = null;
    state.abortListeningFn = null;

    const rawText = finalTranscript.trim() || interimTranscript.trim();
    const text = stripSpokenEcho(rawText, state.lastSpokenText);
    if (!text) {
      if (state.phase === "LISTENING") {
        setPhase("IDLE", "Stopped listening.");
      }
      return;
    }
    submitted = true;
    if (confirmOnly) {
      handleVoiceConfirmation(text);
    } else {
      processTranscript(text);
    }
  };

  const stopAndSubmit = () => {
    if (stopping || submitted || cancelled) return;
    stopping = true;
    clearSilenceTimer();
    if (state.startDelayTimer) {
      clearTimeout(state.startDelayTimer);
      state.startDelayTimer = null;
    }
    stopNoiseMeter();
    try {
      rec.stop();
    } catch {
      submitCaptured();
    }
  };

  state.stopListeningFn = stopAndSubmit;
  state.abortListeningFn = () => {
    cancelled = true;
    clearSilenceTimer();
    if (state.startDelayTimer) {
      clearTimeout(state.startDelayTimer);
      state.startDelayTimer = null;
    }
    stopNoiseMeter();
    state.recognition = null;
    state.stopListeningFn = null;
    state.abortListeningFn = null;
    rec.onresult = rec.onerror = rec.onend = null;
    try {
      rec.abort();
    } catch {}
  };

  setPhase(
    "LISTENING",
    confirmOnly
      ? "Listening for 'Haan, theek hai'..."
      : "Listening... Speak freely (auto-submits after 3.5s pause or tap mic to send)."
  );
  startNoiseMeter();

  rec.onresult = (event) => {
    // Safety net: ignore results if TTS somehow started playing.
    if (state.isSpeaking) return;
    let interim = "";
    for (let i = event.resultIndex; i < event.results.length; i++) {
      const piece = event.results[i][0].transcript;
      if (event.results[i].isFinal) {
        finalTranscript = `${finalTranscript} ${piece}`.trim();
      } else {
        interim += piece;
      }
    }
    interimTranscript = interim.trim();

    const rawLive = [finalTranscript, interimTranscript].filter(Boolean).join(" ").trim();
    const liveText = stripSpokenEcho(rawLive, state.lastSpokenText);
    if (liveText) {
      els.transcriptCard.classList.remove("hidden");
      els.heardText.textContent = `"${liveText}"`;
    }

    clearSilenceTimer();
    state.silenceTimer = setTimeout(() => {
      stopAndSubmit();
    }, 3500);
  };

  rec.onerror = (err) => {
    clearSilenceTimer();
    if (state.startDelayTimer) {
      clearTimeout(state.startDelayTimer);
      state.startDelayTimer = null;
    }
    stopNoiseMeter();
    if (err.error === "no-speech") {
      const captured = stripSpokenEcho(finalTranscript.trim() || interimTranscript.trim(), state.lastSpokenText);
      if (captured) {
        submitCaptured();
      } else {
        cancelled = true;
        state.recognition = null;
        state.stopListeningFn = null;
        state.abortListeningFn = null;
        triggerNoiseWarning();
      }
    } else if (err.error === "aborted") {
      // We stopped it ourselves (e.g. language switch); onend resets the state.
    } else {
      cancelled = true;
      state.recognition = null;
      state.stopListeningFn = null;
      state.abortListeningFn = null;
      const hint = MIC_ERROR_HINTS[err.error] || "Unexpected microphone error.";
      setPhase("IDLE", `🎤 ${hint} (${err.error}) You can still use the Quick Test buttons or the manual box below.`);
    }
  };

  rec.onend = () => {
    submitCaptured();
  };

  if (wasSpeaking) {
    // Allow hardware speaker buffer (~220ms) to drain before opening recognition.
    state.startDelayTimer = setTimeout(() => {
      state.startDelayTimer = null;
      if (!cancelled && !stopping) {
        try { rec.start(); } catch {}
      }
    }, 220);
  } else {
    rec.start();
  }
}

function handleVoiceConfirmation(spoken) {
  // Whole-word match: short native words like "હા" also occur inside longer words ("હાથશાળ").
  const words = spoken.toLowerCase().split(/[\s,.!?।"'()]+/).filter(Boolean);
  if (words.some((w) => CONFIRM_WORDS.includes(w))) {
    confirmDraft();
  } else {
    state.editMode = true;
    processTranscript(spoken);
  }
}

// 6. Send Transcript to FastAPI Backend
async function processTranscript(transcript) {
  els.transcriptCard.classList.remove("hidden");
  els.heardText.textContent = `"${transcript}"`;
  setPhase("PROCESSING", "Translating and structuring B2B English draft...");

  try {
    const endpoint = state.editMode && state.currentEntities ? "/api/edit" : "/api/draft";
    const payload =
      endpoint === "/api/edit"
        ? {
            instruction: transcript,
            previous_draft: getEnglishText(),
            previous_entities: state.currentEntities,
            lang: state.lang,
          }
        : { transcript, lang: state.lang, buyer_context: state.activeBuyerContext };

    const res = await fetch(endpoint, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Device-Id": state.deviceId,
      },
      body: JSON.stringify(payload),
    });
    if (res.status === 429) {
      setPhase("IDLE", "Too many requests in a short time. Please wait a few seconds and try again.");
      return;
    }
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();

    // Unclear / unknown slang: no quote was drafted. Ask again, keep any existing draft intact.
    if (data.needs_clarification) {
      state.editMode = false;
      const hasDraft = !els.draftCard.classList.contains("hidden");
      const stillVerifying = hasDraft && !els.verifyGate.classList.contains("hidden");
      const prompt = data.local_readback || data.hindi_readback;
      const english = data.confidence_warning || "Please repeat the product, quantity and price in simple words.";
      setPhase(stillVerifying ? "VERIFYING" : "IDLE", `⚠️ ${prompt} (${english})`);
      speakLocal(prompt);
      return;
    }

    const readback = data.local_readback || data.hindi_readback;
    const wasEdit = endpoint === "/api/edit";
    state.editMode = false;
    state.currentDraftId = data.draft_id;
    state.currentEnglish = data.english_draft;
    state.currentReadback = readback;
    state.readbackLang = data.lang || state.lang;
    state.currentEntities = data.entities;

    recordArtisanTurn({
      spoken: transcript,
      english: data.english_draft,
      confirmed: false,
      isEdit: wasEdit,
    });

    renderDraft(data);
    loadHistory();

    setPhase("VERIFYING", "Reading back the details in your language for confirmation...");
    speakLocal(readback);
  } catch {
    setPhase("IDLE", "Error reaching backend. Check that Docker container is running.");
  }
}

function escapeHtml(str) {
  return str.replace(/[&<>"']/g, (m) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[m]));
}

// The English draft is editable, so always send/copy what is currently on screen.
function getEnglishText() {
  const edited = els.englishDraft.innerText.trim();
  return edited || state.currentEnglish;
}

function renderDraft(data) {
  els.draftCard.classList.remove("hidden");
  els.verifyGate.classList.remove("hidden");
  els.sendActions.classList.add("hidden");

  if (data.confidence_warning) {
    els.warningBanner.textContent = `⚠️ ${data.confidence_warning}`;
    els.warningBanner.classList.remove("hidden");
  } else {
    els.warningBanner.classList.add("hidden");
  }

  let safeHtml = escapeHtml(data.english_draft);
  (data.highlights || []).forEach((term) => {
    const escapedTerm = escapeHtml(term).replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    safeHtml = safeHtml.replace(new RegExp(escapedTerm, "gi"), (m) => `<span class="highlight">${m}</span>`);
  });

  els.englishDraft.innerHTML = safeHtml;
  els.hindiReadback.textContent = data.local_readback || data.hindi_readback;

  // Show which Indian trade terms were auto-converted so the artisan can verify them.
  const notes = data.glossary_applied || [];
  if (notes.length) {
    els.glossaryBadge.textContent = `Trade Glossary: ${notes.join(" • ")}`;
    els.glossaryBadge.classList.remove("hidden");
  } else {
    els.glossaryBadge.classList.add("hidden");
  }
}

async function confirmDraft() {
  if (state.currentDraftId) {
    await fetch("/api/confirm", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Device-Id": state.deviceId,
      },
      body: JSON.stringify({ draft_id: state.currentDraftId }),
    });
  }

  els.verifyGate.classList.add("hidden");
  els.sendActions.classList.remove("hidden");
  const finalEnglish = getEnglishText();
  els.whatsappBtn.href = `https://wa.me/?text=${encodeURIComponent(finalEnglish)}`;

  markLatestArtisanTurnConfirmed(finalEnglish);
  setPhase("CONFIRMED", "Verified! Message is ready to copy or send on WhatsApp.");
  speakLocal(LANGS[state.lang].thanks);
  loadHistory();
}

// 7a. Language switcher (Hindi / Tamil / Gujarati)
async function setLang(lang, { rerender = true } = {}) {
  if (!LANGS[lang]) return;
  const changed = lang !== state.lang;
  state.lang = lang;
  try { localStorage.setItem("vyaparLang", lang); } catch {}

  els.langPills.forEach((pill) => {
    const active = pill.dataset.lang === lang;
    pill.classList.toggle("active", active);
    pill.setAttribute("aria-checked", String(active));
  });
  const cfg = LANGS[lang];
  els.replayAudioBtn.textContent = cfg.replay;
  els.readbackTitle.textContent = cfg.readbackTitle;
  if (state.phase === "VERIFYING") els.micLabel.textContent = cfg.sayConfirm;
  if (state.phase === "IDLE") els.statusText.textContent = cfg.ready;

  if (!changed || !rerender) return;

  // Mic is open in the old language: cancel it so the next tap listens in the new one.
  if (state.phase === "LISTENING" && state.abortListeningFn) {
    state.abortListeningFn();
    setPhase("IDLE", cfg.ready);
  } else if (state.phase === "LISTENING" && state.recognition) {
    state.recognition.stop();
  }

  // A draft is already on screen: re-render its read-back in the new language and speak it.
  const draftVisible = !els.draftCard.classList.contains("hidden");
  if (draftVisible && state.currentEntities) {
    try {
      const res = await fetch("/api/readback", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ entities: state.currentEntities, lang }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      state.currentReadback = data.local_readback;
      state.readbackLang = data.lang;
      els.hindiReadback.textContent = data.local_readback;
      if (!els.verifyGate.classList.contains("hidden")) {
        // Replace any stale status (e.g. an earlier clarification prompt in the old language).
        els.statusText.textContent = "Reading back the details in your language for confirmation...";
        speakLocal(data.local_readback);
      }
    } catch {
      /* keep the previous read-back; replay still uses the language it was written in */
    }
  }
  // If a buyer translation is visible, re-render it in the new language too.
  const buyerVisible = els.buyerTranslationBox && !els.buyerTranslationBox.classList.contains("hidden");
  const buyerMsg = els.buyerMsgInput ? els.buyerMsgInput.value.trim() : "";
  if (buyerVisible && buyerMsg) {
    const speakBuyer = !(draftVisible && !els.verifyGate.classList.contains("hidden"));
    translateBuyerMessage(buyerMsg, { speak: speakBuyer, isRerender: true });
  }
}

function setBuyerContext(entities) {
  state.activeBuyerContext = entities || null;
  if (!els.buyerContextPill || !els.buyerContextText) return;
  const parts = [];
  if (entities && entities.product && entities.product !== "handcrafted order") {
    parts.push(entities.product);
  }
  if (entities && entities.quantity) parts.push(entities.quantity);
  if (entities && entities.price) parts.push(entities.price);
  if (parts.length) {
    els.buyerContextText.textContent = `Replying to buyer: ${parts.join(" • ")}`;
    els.buyerContextPill.classList.remove("hidden");
  } else {
    els.buyerContextPill.classList.add("hidden");
  }
}

function renderThread() {
  if (!els.threadCard || !els.threadList) return;
  if (!state.conversationThread.length) {
    els.threadCard.classList.add("hidden");
    els.threadList.innerHTML = "";
    return;
  }
  els.threadCard.classList.remove("hidden");
  els.threadList.innerHTML = "";
  state.conversationThread.forEach((turn) => {
    const li = document.createElement("li");
    li.className = `thread-turn ${turn.role}`;

    const role = document.createElement("span");
    role.className = "thread-role";
    role.textContent =
      turn.role === "buyer"
        ? "📩 Buyer (English)"
        : turn.confirmed
          ? "✅ Your Reply (Confirmed)"
          : "⏳ Your Reply (Draft)";

    const primary = document.createElement("span");
    primary.className = "thread-primary";
    primary.textContent = turn.primary;

    const sub = document.createElement("span");
    sub.className = "thread-sub";
    sub.textContent = turn.sub;

    li.append(role, primary, sub);
    els.threadList.appendChild(li);
  });
}

function recordBuyerTurn(englishMessage, translatedText) {
  const last = state.conversationThread[state.conversationThread.length - 1];
  if (last && last.role === "buyer" && last.primary === englishMessage) {
    last.sub = translatedText;
  } else {
    state.conversationThread.push({
      role: "buyer",
      primary: englishMessage,
      sub: translatedText,
    });
  }
  renderThread();
}

function recordArtisanTurn({ spoken, english, confirmed, isEdit }) {
  const last = state.conversationThread[state.conversationThread.length - 1];
  if (isEdit && last && last.role === "artisan" && !last.confirmed) {
    last.primary = english;
    last.sub = `Edited: "${spoken}"`;
  } else {
    state.conversationThread.push({
      role: "artisan",
      primary: english,
      sub: `Spoken: "${spoken}"`,
      confirmed: Boolean(confirmed),
    });
  }
  renderThread();
}

function markLatestArtisanTurnConfirmed(finalEnglish) {
  for (let i = state.conversationThread.length - 1; i >= 0; i--) {
    if (state.conversationThread[i].role === "artisan") {
      state.conversationThread[i].confirmed = true;
      if (finalEnglish) state.conversationThread[i].primary = finalEnglish;
      renderThread();
      return;
    }
  }
}

// 6b. Incoming Buyer Message Reader (English Buyer -> Local Audio)
async function translateBuyerMessage(rawMessage, { speak = true, isRerender = false } = {}) {
  const message = (rawMessage || "").trim();
  if (!message) {
    els.statusText.textContent = "Paste a buyer's English message or tap a sample inquiry first.";
    return;
  }

  const prevLabel = els.listenBuyerBtn ? els.listenBuyerBtn.textContent : "";
  if (els.listenBuyerBtn) {
    els.listenBuyerBtn.disabled = true;
    els.listenBuyerBtn.textContent = "⏳ Translating...";
  }

  try {
    const res = await fetch("/api/translate-buyer", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message, lang: state.lang }),
    });
    if (res.status === 429) {
      els.statusText.textContent = "Too many requests in a short time. Please wait a few seconds and try again.";
      return;
    }
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();

    els.buyerTranslatedText.textContent = data.translated_text || "";
    els.buyerSummaryPoints.innerHTML = "";
    const points = Array.isArray(data.buyer_summary_points) ? data.buyer_summary_points : [];
    if (points.length) {
      points.forEach((pt) => {
        const li = document.createElement("li");
        li.textContent = pt;
        els.buyerSummaryPoints.appendChild(li);
      });
      els.buyerSummaryPoints.classList.remove("hidden");
    } else {
      els.buyerSummaryPoints.classList.add("hidden");
    }
    els.buyerTranslationBox.classList.remove("hidden");

    setBuyerContext(data.buyer_entities || null);
    if (!isRerender) {
      state.editMode = false;
      if (state.phase === "VERIFYING") {
        setPhase("IDLE", "Buyer message translated. Tap the mic to reply.");
      }
    }
    if (!isRerender || state.conversationThread.some((t) => t.role === "buyer" && t.primary === message)) {
      recordBuyerTurn(message, data.translated_text || "");
    }

    if (speak && data.translated_text) {
      speakText(data.translated_text, state.lang);
    }
  } catch {
    els.statusText.textContent = "Could not translate buyer message. Check that the backend is running.";
  } finally {
    if (els.listenBuyerBtn) {
      els.listenBuyerBtn.disabled = false;
      els.listenBuyerBtn.textContent = prevLabel || "🔊 Listen in My Language";
    }
  }
}

// 7. Event Listeners
els.micBtn.addEventListener("click", () => {
  if (state.phase === "LISTENING" && state.stopListeningFn) {
    state.stopListeningFn();
    return;
  }
  if (state.phase === "LISTENING" && state.recognition) {
    state.recognition.stop();
    return;
  }
  if (state.phase === "VERIFYING") {
    startListening(true);
  } else {
    state.editMode = false;
    startListening(false);
  }
});

els.confirmBtn.addEventListener("click", confirmDraft);

els.voiceEditBtn.addEventListener("click", () => {
  if (!state.currentEntities) {
    els.statusText.textContent = "This quote can't be edited by voice. Please draft a new quote.";
    return;
  }
  state.editMode = true;
  startListening(false);
});

els.replayAudioBtn.addEventListener("click", () => {
  if (state.currentReadback) speakText(state.currentReadback, state.readbackLang);
});

els.langPills.forEach((pill) => pill.addEventListener("click", () => setLang(pill.dataset.lang)));

document.getElementById("playEnglishBtn").addEventListener("click", () => {
  const writtenText = getEnglishText();
  if (writtenText) speakText(writtenText, "en");
});

els.copyBtn.addEventListener("click", async () => {
  await navigator.clipboard.writeText(getEnglishText());
  els.copyBtn.textContent = "✅ Copied!";
  speakLocal(LANGS[state.lang].copied);
  setTimeout(() => { els.copyBtn.textContent = "📋 Copy Reply"; }, 2000);
});

els.newOrderBtn.addEventListener("click", () => {
  state.editMode = false;
  state.currentEntities = null;
  setBuyerContext(null);
  els.draftCard.classList.add("hidden");
  els.transcriptCard.classList.add("hidden");
  setPhase("IDLE", "Ready for a new quote.");
});

if (els.clearBuyerCtxBtn) {
  els.clearBuyerCtxBtn.addEventListener("click", () => setBuyerContext(null));
}

if (els.clearThreadBtn) {
  els.clearThreadBtn.addEventListener("click", () => {
    state.conversationThread = [];
    renderThread();
  });
}

els.noiseTestBtn.addEventListener("click", triggerNoiseWarning);

document.querySelectorAll(".chip[data-sample]").forEach((btn) => {
  btn.addEventListener("click", () => {
    state.editMode = false;
    setBuyerContext(null);
    processTranscript(btn.dataset.sample);
  });
});

const submitManualInput = () => {
  const val = els.manualInput.value.trim();
  if (!val) return;
  els.manualInput.value = "";
  processTranscript(val);
};

els.manualSubmit.addEventListener("click", submitManualInput);
els.manualInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter") {
    e.preventDefault();
    submitManualInput();
  }
});

if (els.listenBuyerBtn) {
  els.listenBuyerBtn.addEventListener("click", () => {
    translateBuyerMessage(els.buyerMsgInput.value);
  });
}

document.querySelectorAll(".buyer-chip[data-buyer-sample]").forEach((btn) => {
  btn.addEventListener("click", () => {
    const sample = btn.dataset.buyerSample || "";
    stopSpeaking();
    state.editMode = false;
    if (els.buyerMsgInput) els.buyerMsgInput.value = sample;
    if (els.buyerTranslationBox) els.buyerTranslationBox.classList.add("hidden");
    setBuyerContext(null);
    setPhase("IDLE", "Buyer message loaded. Tap 'Listen in My Language' to translate and hear it.");
  });
});

// 8. PWA: register the service worker (only available on https:// or localhost)
if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js").catch(() => {});
  });
}

setLang(state.lang); // sync pills / labels with the saved language
loadStatus();
loadHistory();
