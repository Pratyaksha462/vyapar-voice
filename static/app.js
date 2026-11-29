const state = {
  phase: "IDLE", // IDLE | LISTENING | PROCESSING | VERIFYING | CONFIRMED
  editMode: false,
  currentDraftId: null,
  currentEnglish: "",
  currentHindi: "",
  currentEntities: null,
  recognition: null,
  audioStream: null,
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
  hindiReadback: document.getElementById("hindiReadback"),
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

async function loadHistory() {
  try {
    const res = await fetch("/api/history");
    const data = await res.json();
    els.historyList.innerHTML = "";
    if (!data.items.length) {
      els.historyList.innerHTML = "<li>No quotes generated yet.</li>";
      return;
    }
    data.items.forEach((item) => {
      const li = document.createElement("li");
      const badge = item.confirmed ? "✅ Confirmed" : "⏳ Draft";
      li.textContent = `${badge} — "${item.transcript}"`;
      els.historyList.appendChild(li);
    });
  } catch {
    els.historyList.innerHTML = "<li>Could not load history.</li>";
  }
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
    els.micLabel.textContent = "Say 'Haan, theek hai' or Tap Confirm";
  }
  if (message) els.statusText.textContent = message;
}

// 3. Text-to-Speech (Neural Hindi / Indian English via /api/tts, with browser fallback)
let currentAudio = null;

async function speakText(text, lang = "hi", onDone = null) {
  // Stop any playing audio
  if (currentAudio) {
    currentAudio.pause();
    currentAudio = null;
  }
  if ("speechSynthesis" in window) {
    window.speechSynthesis.cancel();
  }

  try {
    const res = await fetch("/api/tts", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, lang }),
    });
    if (!res.ok) throw new Error("TTS endpoint failed");

    const blob = await res.blob();
    if (!blob.size) throw new Error("Empty audio");
    const url = URL.createObjectURL(blob);
    currentAudio = new Audio(url);
    currentAudio.onended = () => {
      URL.revokeObjectURL(url);
      if (onDone) onDone();
    };
    await currentAudio.play();
  } catch {
    // Graceful offline fallback to browser speechSynthesis
    if (!("speechSynthesis" in window)) {
      if (onDone) onDone();
      return;
    }
    const utter = new SpeechSynthesisUtterance(text);
    const voices = window.speechSynthesis.getVoices();
    const targetLang = lang === "hi" ? "hi-in" : "en-in";
    const match = voices.find((v) => v.lang.toLowerCase().includes(targetLang));
    if (match) utter.voice = match;
    utter.lang = lang === "hi" ? "hi-IN" : "en-IN";
    utter.rate = 0.95;
    utter.onend = () => { if (onDone) onDone(); };
    window.speechSynthesis.speak(utter);
  }
}

function speakHindi(text, onDone) {
  return speakText(text, "hi", onDone);
}

// 4. Web Audio Ambient Noise Monitor
async function startNoiseMeter() {
  try {
    state.audioStream = await navigator.mediaDevices.getUserMedia({ audio: true });
    const ctx = new (window.AudioContext || window.webkitAudioContext)();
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
  if (state.noiseInterval) clearInterval(state.noiseInterval);
  if (state.audioStream) {
    state.audioStream.getTracks().forEach((t) => t.stop());
    state.audioStream = null;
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
  const msg = "बहुत शोर है, कृपया माइक के पास आकर दोबारा बोलें।";
  els.statusText.textContent = `⚠️ ${msg}`;
  speakHindi(msg, () => {
    setTimeout(() => {
      stopNoiseMeter();
      setPhase("IDLE", "Ready. Step closer to the mic and try again.");
    }, 800);
  });
}

// 5. Speech Recognition (Browser Native — Zero API Key)
function startListening(confirmOnly = false) {
  const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRec) {
    els.statusText.textContent =
      "Web Speech API not supported in this browser. Use Chrome or the Quick Test buttons below.";
    return;
  }

  const rec = new SpeechRec();
  rec.lang = "hi-IN";
  rec.interimResults = false;
  rec.maxAlternatives = 1;
  state.recognition = rec;

  setPhase("LISTENING", confirmOnly ? "Listening for 'Haan, theek hai'..." : "Listening...");
  startNoiseMeter();

  rec.onresult = (event) => {
    const transcript = event.results[0][0].transcript;
    stopNoiseMeter();
    if (confirmOnly) {
      handleVoiceConfirmation(transcript);
    } else {
      processTranscript(transcript);
    }
  };

  rec.onerror = (err) => {
    stopNoiseMeter();
    if (err.error === "no-speech") {
      triggerNoiseWarning();
    } else {
      setPhase("IDLE", `Mic error (${err.error}). Use Quick Test or manual box below.`);
    }
  };

  rec.onend = () => {
    stopNoiseMeter();
    if (state.phase === "LISTENING") {
      setPhase("IDLE", "Stopped listening.");
    }
  };

  rec.start();
}

function handleVoiceConfirmation(spoken) {
  const low = spoken.toLowerCase();
  if (["haan", "han", "theek", "thik", "yes", "ok", "confirm", "send", "bhej"].some((w) => low.includes(w))) {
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
          }
        : { transcript };

    const res = await fetch(endpoint, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();

    state.editMode = false;
    state.currentDraftId = data.draft_id;
    state.currentEnglish = data.english_draft;
    state.currentHindi = data.hindi_readback;
    state.currentEntities = data.entities;

    renderDraft(data);
    loadHistory();

    setPhase("VERIFYING", "Reading back details in Hindi for your confirmation...");
    speakHindi(data.hindi_readback);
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
  els.hindiReadback.textContent = data.hindi_readback;
}

async function confirmDraft() {
  if (state.currentDraftId) {
    await fetch("/api/confirm", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ draft_id: state.currentDraftId }),
    });
  }

  els.verifyGate.classList.add("hidden");
  els.sendActions.classList.remove("hidden");
  els.whatsappBtn.href = `https://wa.me/?text=${encodeURIComponent(getEnglishText())}`;

  setPhase("CONFIRMED", "Verified! Message is ready to copy or send on WhatsApp.");
  speakHindi("धन्यवाद। संदेश व्हाट्सऐप पर भेजने के लिए तैयार है।");
  loadHistory();
}

// 7. Event Listeners
els.micBtn.addEventListener("click", () => {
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
  state.editMode = true;
  startListening(false);
});

els.replayAudioBtn.addEventListener("click", () => {
  if (state.currentHindi) speakHindi(state.currentHindi);
});

document.getElementById("playEnglishBtn").addEventListener("click", () => {
  const writtenText = getEnglishText();
  if (writtenText) speakText(writtenText, "en");
});

els.copyBtn.addEventListener("click", async () => {
  await navigator.clipboard.writeText(getEnglishText());
  els.copyBtn.textContent = "✅ Copied!";
  speakHindi("संदेश कॉपी हो गया है।");
  setTimeout(() => { els.copyBtn.textContent = "📋 Copy Reply"; }, 2000);
});

els.newOrderBtn.addEventListener("click", () => {
  state.editMode = false;
  state.currentEntities = null;
  els.draftCard.classList.add("hidden");
  els.transcriptCard.classList.add("hidden");
  setPhase("IDLE", "Ready for a new quote.");
});

els.noiseTestBtn.addEventListener("click", triggerNoiseWarning);

document.querySelectorAll(".chip[data-sample]").forEach((btn) => {
  btn.addEventListener("click", () => {
    state.editMode = false;
    processTranscript(btn.dataset.sample);
  });
});

els.manualSubmit.addEventListener("click", () => {
  const val = els.manualInput.value.trim();
  if (!val) return;
  els.manualInput.value = "";
  processTranscript(val);
});

// 8. PWA: register the service worker (only available on https:// or localhost)
if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js").catch(() => {});
  });
}

loadStatus();
loadHistory();
