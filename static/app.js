// Supported pan-India artisan languages: speech-recognition locale, TTS voice key,
// and spoken/labelled prompts in native script.
const LANGS = {
  hi: {
    rec: "hi-IN",
    tts: "hi-IN",
    ready: "Ready. Speak in Hindi, Hinglish, or regional English.",
    replay: "🔊 हिंदी में सुनें",
    readbackTitle: "Audio Read-Back (Hindi Verification):",
    sayConfirm: "Say 'Haan, theek hai' or Tap Confirm",
    noise: "बहुत शोर है, कृपया माइक के पास आकर दोबारा बोलें।",
    thanks: "धन्यवाद। आपका कोटेशन पक्का हो गया है, अब आप इसे कॉपी या शेयर कर सकते हैं।",
    thanksThread: "धन्यवाद। आपका पक्का कोटेशन खरीदार को भेज दिया गया है।",
    copied: "संदेश कॉपी हो गया है।",
    noPriceQuote: "कोई कीमत नहीं बताई गई है, इसलिए अभी कोटेशन नहीं भेजा जा सकता। कृपया कीमत बोलें।",
  },
  mr: {
    rec: "mr-IN",
    tts: "mr-IN",
    ready: "Ready. Speak in Marathi (or Hinglish / English).",
    replay: "🔊 मराठीत ऐका",
    readbackTitle: "Audio Read-Back (Marathi Verification):",
    sayConfirm: "Say 'हो, बरोबर आहे' or Tap Confirm",
    noise: "खूप गोंगाट आहे, कृपया माइकच्या जवळ येऊन पुन्हा बोला.",
    thanks: "धन्यवाद. तुमचे कोटेशन पक्के झाले आहे, आता तुम्ही ते कॉपी किंवा शेअर करू शकता.",
    thanksThread: "धन्यवाद. तुमचे पक्के कोटेशन खरेदीदाराला पाठवले आहे.",
    copied: "संदेश कॉपी झाला आहे.",
    noPriceQuote: "किंमत सांगितलेली नाही, त्यामुळे अजून कोटेशन पाठवता येणार नाही. कृपया किंमत सांगा.",
  },
  hr: {
    rec: "hi-IN",
    tts: "hi-IN",
    ready: "Ready. Speak in Haryanvi, Hindi, or Hinglish.",
    replay: "🔊 हरियाणवी म सुणो",
    readbackTitle: "Audio Read-Back (Haryanvi-aware Hindi Verification):",
    sayConfirm: "Say 'हाँ, ठीक सै' or Tap Confirm",
    noise: "घणा शोर हो रह्या सै, माइक के धोरै आकै दोबारा बोलो।",
    thanks: "धन्यवाद। थारा कोटेशन पक्का हो गया सै, ईब थम इसनै कॉपी या शेयर कर सको सो।",
    thanksThread: "धन्यवाद। थारा पक्का कोटेशन खरीदार नै भेज दिया गया सै।",
    copied: "संदेश कॉपी हो गया सै।",
    noPriceQuote: "कोए भाव नहीं बताया गया सै, इस खातर अजे कोटेशन नहीं भेज सकते। कृपया भाव बोलो।",
  },
  gu: {
    rec: "gu-IN",
    tts: "gu-IN",
    ready: "Ready. Speak in Gujarati (or Gujlish / English).",
    replay: "🔊 ગુજરાતીમાં સાંભળો",
    readbackTitle: "Audio Read-Back (Gujarati Verification):",
    sayConfirm: "Say 'હા, બરાબર છે' or Tap Confirm",
    noise: "ઘણો ઘોંઘાટ છે, કૃપા કરીને માઇકની નજીક આવીને ફરીથી બોલો.",
    thanks: "આભાર. તમારું ક્વોટેશન પાક્કું થઈ ગયું છે, હવે તમે તેને કૉપિ કે શેર કરી શકો છો.",
    thanksThread: "આભાર. તમારું પાક્કું ક્વોટેશન ખરીદનારને મોકલી દેવામાં આવ્યું છે.",
    copied: "સંદેશ કૉપિ થઈ ગયો છે.",
    noPriceQuote: "કોઈ ભાવ જણાવ્યો નથી, એટલે હજી ક્વોટેશન મોકલી શકાશે નહીં. કૃપા કરીને ભાવ બોલો.",
  },
  ta: {
    rec: "ta-IN",
    tts: "ta-IN",
    ready: "Ready. Speak in Tamil (or Tanglish / English).",
    replay: "🔊 தமிழில் கேளுங்கள்",
    readbackTitle: "Audio Read-Back (Tamil Verification):",
    sayConfirm: "Say 'சரி' or Tap Confirm",
    noise: "சத்தம் அதிகமாக உள்ளது, மைக் அருகே வந்து மீண்டும் பேசுங்கள்.",
    thanks: "நன்றி. உங்கள் மேற்கோள் உறுதி செய்யப்பட்டது, இப்போது நகலெடுக்கலாம் அல்லது பகிரலாம்.",
    thanksThread: "நன்றி. உங்கள் உறுதியான மேற்கோள் வாங்குபவருக்கு அனுப்பப்பட்டது.",
    copied: "செய்தி நகலெடுக்கப்பட்டது.",
    noPriceQuote: "விலை குறிப்பிடப்படவில்லை, எனவே இப்போது மேற்கோள் அனுப்ப முடியாது. தயவுசெய்து விலையைச் சொல்லுங்கள்.",
  },
  te: {
    rec: "te-IN",
    tts: "te-IN",
    ready: "Ready. Speak in Telugu (or Tenglish / English).",
    replay: "🔊 తెలుగులో వినండి",
    readbackTitle: "Audio Read-Back (Telugu Verification):",
    sayConfirm: "Say 'సరే' or Tap Confirm",
    noise: "చాలా శబ్దం ఉంది, మైక్ దగ్గరకు వచ్చి మళ్లీ మాట్లాడండి.",
    thanks: "ధన్యవాదాలు. మీ కొటేషన్ ఖరారు అయింది, ఇప్పుడు మీరు దానిని కాపీ లేదా షేర్ చేయవచ్చు.",
    thanksThread: "ధన్యవాదాలు. మీ ఖరారు కొటేషన్ కొనుగోలుదారుకు పంపబడింది.",
    copied: "సందేశం కాపీ చేయబడింది.",
    noPriceQuote: "ధర చెప్పలేదు, కాబట్టి ఇంకా కొటేషన్ పంపలేము. దయచేసి ధర చెప్పండి.",
  },
  bn: {
    rec: "bn-IN",
    tts: "bn-IN",
    ready: "Ready. Speak in Bengali (or Banglish / English).",
    replay: "🔊 বাংলায় শুনুন",
    readbackTitle: "Audio Read-Back (Bengali Verification):",
    sayConfirm: "Say 'হ্যাঁ ঠিক আছে' or Tap Confirm",
    noise: "চারপাশে খুব শব্দ হচ্ছে, মাইকের কাছে এসে আবার বলুন।",
    thanks: "ধন্যবাদ। আপনার কোটেশন চূড়ান্ত হয়েছে, এখন আপনি এটি কপি বা শেয়ার করতে পারেন।",
    thanksThread: "ধন্যবাদ। আপনার চূড়ান্ত কোটেশন ক্রেতার কাছে পাঠানো হয়েছে।",
    copied: "বার্তা কপি করা হয়েছে।",
    noPriceQuote: "কোনো দাম বলা হয়নি, তাই এখন কোটেশন পাঠানো যাবে না। অনুগ্রহ করে দাম বলুন।",
  },
  kn: {
    rec: "kn-IN",
    tts: "kn-IN",
    ready: "Ready. Speak in Kannada (or Kanglish / English).",
    replay: "🔊 ಕನ್ನಡದಲ್ಲಿ ಕೇಳಿ",
    readbackTitle: "Audio Read-Back (Kannada Verification):",
    sayConfirm: "Say 'ಹೌದು ಸರಿ' or Tap Confirm",
    noise: "ಹೆಚ್ಚು ಶಬ್ದವಿದೆ, ಮೈಕ್ ಹತ್ತಿರ ಬಂದು ಮತ್ತೆ ಮಾತನಾಡಿ.",
    thanks: "ಧನ್ಯವಾದಗಳು. ನಿಮ್ಮ ಕೊಟೇಶನ್ ಖಚಿತವಾಗಿದೆ, ಈಗ ನೀವು ಅದನ್ನು ಕಾಪಿ ಅಥವಾ ಶೇರ್ ಮಾಡಬಹುದು.",
    thanksThread: "ಧನ್ಯವಾದಗಳು. ನಿಮ್ಮ ಖಚಿತ ಕೊಟೇಶನ್ ಅನ್ನು ಖರೀದಿದಾರರಿಗೆ ಕಳುಹಿಸಲಾಗಿದೆ.",
    copied: "ಸಂದೇಶ ಕಾಪಿ ಆಗಿದೆ.",
    noPriceQuote: "ಬೆಲೆ ತಿಳಿಸಿಲ್ಲ, ಆದ್ದರಿಂದ ಈಗ ಕೊಟೇಶನ್ ಕಳುಹಿಸಲು ಸಾಧ್ಯವಿಲ್ಲ. ದಯವಿಟ್ಟು ಬೆಲೆ ಹೇಳಿ.",
  },
  ml: {
    rec: "ml-IN",
    tts: "ml-IN",
    ready: "Ready. Speak in Malayalam (or Manglish / English).",
    replay: "🔊 മലയാളത്തിൽ കേൾക്കൂ",
    readbackTitle: "Audio Read-Back (Malayalam Verification):",
    sayConfirm: "Say 'ശരി' or Tap Confirm",
    noise: "ശബ്ദം കൂടുതലാണ്, മൈക്കിനടുത്ത് വന്ന് വീണ്ടും പറയുക.",
    thanks: "നന്ദി. നിങ്ങളുടെ കൊട്ടേഷൻ ഉറപ്പാക്കി, ഇപ്പോൾ കോപ്പി ചെയ്യുകയോ ഷെയർ ചെയ്യുകയോ ചെയ്യാം.",
    thanksThread: "നന്ദി. നിങ്ങളുടെ ഉറപ്പായ കൊട്ടേഷൻ വാങ്ങുന്നയാൾക്ക് അയച്ചിട്ടുണ്ട്.",
    copied: "സന്ദേശം പകർത്തി.",
    noPriceQuote: "വില പറഞ്ഞിട്ടില്ല, അതിനാൽ ഇപ്പോൾ കൊട്ടേഷൻ അയയ്ക്കാൻ കഴിയില്ല. ദയവായി വില പറയൂ.",
  },
};

const TTS_LOCALES = {
  hi: "hi-IN", mr: "mr-IN", hr: "hi-IN", gu: "gu-IN",
  ta: "ta-IN", te: "te-IN", bn: "bn-IN", kn: "kn-IN", ml: "ml-IN", en: "en-IN",
};

const LANG_TAGS = {
  hi: "HI", mr: "MR", hr: "HR", gu: "GU",
  ta: "TA", te: "TE", bn: "BN", kn: "KN", ml: "ML",
};

const CONFIRM_WORDS = [
  "haan", "han", "theek", "thik", "yes", "ok", "confirm", "send", "bhej",
  "हाँ", "हां", "ठीक", "सही", "भेज", "भेजो", "पक्का", "मंज़ूर", "मंजूर", "ओके", "सै",
  "हो", "होय", "बरोबर", "पाठवा", "ओके", "मान्य", "बरं",
  "હા", "હાં", "બરાબર", "બરોબર", "ઠીક", "મોકલ", "ઓકે", "પાક્કું", "મંજૂર", "સાચું",
  "சரி", "ஆமாம்", "ஓகே",
  "సరే", "అవును",
  "হ্যাঁ", "ঠিক",
  "ಹೌದು", "ಸರಿ",
  "ശരി", "അതെ",
];

// ASCII + Devanagari/Gujarati/Bengali/Tamil/Telugu/Kannada/Malayalam digits
const SPOKEN_DIGIT_RE = /[0-9\u0966-\u096F\u0AE6-\u0AEF\u09E6-\u09EF\u0BE6-\u0BEF\u0C66-\u0C6F\u0CE6-\u0CEF\u0D66-\u0D6F]/;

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

function speechRecognitionSupported() {
  return Boolean(window.SpeechRecognition || window.webkitSpeechRecognition);
}

// Tap-to-speak comes first whenever the browser can recognise speech; typing is the default where it cannot (Safari,
// Firefox). The "V2" key means every device gets this default once, instead of an older saved choice.
function loadSavedInputMode() {
  try {
    const saved = localStorage.getItem("vyaparInputModeV2");
    if (saved === "type") return "type";
    if (saved === "speak") return speechRecognitionSupported() ? "speak" : "type";
  } catch {}
  return speechRecognitionSupported() ? "speak" : "type";
}

function loadSavedCarefulMode() {
  try {
    return localStorage.getItem("vyaparCarefulMode") !== "false";
  } catch {
    return true;
  }
}

function loadSavedDealId() {
  try {
    const raw = localStorage.getItem("vyaparActiveDealId");
    const n = raw ? parseInt(raw, 10) : NaN;
    return Number.isFinite(n) && n > 0 ? n : null;
  } catch {
    return null;
  }
}

function saveActiveDealId(dealId) {
  try {
    if (dealId) {
      localStorage.setItem("vyaparActiveDealId", String(dealId));
    } else {
      localStorage.removeItem("vyaparActiveDealId");
    }
  } catch {}
}

const state = {
  assistPending: null, // LLM assist: the suggestion waiting for a yes / no (never applied before it)
  assistOn: false,
  lang: loadSavedLang(),
  inputMode: loadSavedInputMode(), // "speak" (tap the mic) | "type"
  carefulMode: loadSavedCarefulMode(),
  deviceId: getOrCreateDeviceId(),
  phase: "IDLE", // IDLE | LISTENING | PROCESSING | VERIFYING | CONFIRMED
  editMode: false,
  currentDraftId: null,
  currentDealId: loadSavedDealId(),
  currentDealTitle: "New Negotiation",
  currentEnglish: "",
  currentReadback: "",
  readbackLang: "hi",
  currentEntities: null,
  currentOrderTotal: null,
  currentVerification: null,
  currentPriceCheck: null,
  confirmChoices: [],
  priceSanityConfirmed: true,
  verifiedAt: null,
  activeHistoryId: null,
  historyItems: [],
  dealsList: [],
  activeBuyerContext: null,
  threadQuote: null,
  conversationThread: [],
  shopProfile: { shop_name: "", owner_name: "", city: "", upi_id: "", gstin: "", gst_percent: 0 },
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
  mediaRecorder: null,
  mediaChunks: [],
  mediaStream: null,
  deferredInstallPrompt: null,
  activeCall: null,
  callBuyerQueue: [],
  callAbortListen: null,
};

const els = {
  engineBadge: document.getElementById("engineBadge"),
  pipelineBadge: document.getElementById("pipelineBadge"),
  installAppBtn: document.getElementById("installAppBtn"),
  appTabs: document.querySelectorAll(".app-tab"),
  tabPanels: {
    negotiate: document.getElementById("tab-negotiate"),
    deals: document.getElementById("tab-deals"),
    shop: document.getElementById("tab-shop"),
  },
  activeDealLabel: document.getElementById("activeDealLabel"),
  newDealBtn: document.getElementById("newDealBtn"),
  startFreshDealBtn: document.getElementById("startFreshDealBtn"),
  modePills: document.querySelectorAll(".mode-pill"),
  activeSpeechBadge: document.getElementById("activeSpeechBadge"),
  detectedLangChip: document.getElementById("detectedLangChip"),
  latencyChip: document.getElementById("latencyChip"),
  speechToast: document.getElementById("speechToast"),
  speakModePanel: document.getElementById("speakModePanel"),
  typeModePanel: document.getElementById("typeModePanel"),
  typeInput: document.getElementById("typeInput"),
  typeSubmitBtn: document.getElementById("typeSubmitBtn"),
  micBtn: document.getElementById("micBtn"),
  micLabel: document.getElementById("micLabel"),
  venueMicBtn: document.getElementById("venueMicBtn"),
  venueMicHint: document.getElementById("venueMicHint"),
  noiseBar: document.getElementById("noiseBar"),
  noiseStatus: document.getElementById("noiseStatus"),
  statusText: document.getElementById("statusText"),
  transcriptCard: document.getElementById("transcriptCard"),
  heardText: document.getElementById("heardText"),
  draftCard: document.getElementById("draftCard"),
  warningBanner: document.getElementById("warningBanner"),
  verificationBox: document.getElementById("verificationBox"),
  verifyBadge: document.getElementById("verifyBadge"),
  verifyDetails: document.getElementById("verifyDetails"),
  verifyTableBody: document.getElementById("verifyTableBody"),
  priceCheckCard: document.getElementById("priceCheckCard"),
  priceCheckReason: document.getElementById("priceCheckReason"),
  priceCheckLocal: document.getElementById("priceCheckLocal"),
  priceAckBtn: document.getElementById("priceAckBtn"),
  carefulModeToggle: document.getElementById("carefulModeToggle"),
  confirmChoiceCard: document.getElementById("confirmChoiceCard"),
  confirmChoiceQuestion: document.getElementById("confirmChoiceQuestion"),
  choiceOptABtn: document.getElementById("choiceOptABtn"),
  choiceOptBBtn: document.getElementById("choiceOptBBtn"),
  choiceSpeakBtn: document.getElementById("choiceSpeakBtn"),
  englishDraft: document.getElementById("englishDraft"),
  glossaryBadge: document.getElementById("glossaryBadge"),
  orderTotalPill: document.getElementById("orderTotalPill"),
  hindiReadback: document.getElementById("hindiReadback"),
  readbackTitle: document.getElementById("readbackTitle"),
  langPills: document.querySelectorAll(".lang-pill"),
  verifyGate: document.getElementById("verifyGate"),
  sendActions: document.getElementById("sendActions"),
  confirmBtn: document.getElementById("confirmBtn"),
  voiceEditBtn: document.getElementById("voiceEditBtn"),
  replayAudioBtn: document.getElementById("replayAudioBtn"),
  copyBtn: document.getElementById("copyBtn"),
  whatsappBtn: document.getElementById("whatsappBtn"),
  quoteSheetBtn: document.getElementById("quoteSheetBtn"),
  newOrderBtn: document.getElementById("newOrderBtn"),
  noiseTestBtn: document.getElementById("noiseTestBtn"),
  manualInput: document.getElementById("manualInput"),
  manualSubmit: document.getElementById("manualSubmit"),
  buyerMsgInput: document.getElementById("buyerMsgInput"),
  listenBuyerBtn: document.getElementById("listenBuyerBtn"),
  buyerTranslationBox: document.getElementById("buyerTranslationBox"),
  buyerTranslatedText: document.getElementById("buyerTranslatedText"),
  buyerSummaryPoints: document.getElementById("buyerSummaryPoints"),
  buyerContextPill: document.getElementById("buyerContextPill"),
  buyerContextText: document.getElementById("buyerContextText"),
  clearBuyerCtxBtn: document.getElementById("clearBuyerCtxBtn"),
  threadCard: document.getElementById("threadCard"),
  threadList: document.getElementById("threadList"),
  clearThreadBtn: document.getElementById("clearThreadBtn"),
  dealsList: document.getElementById("dealsList"),
  dealsSummaryText: document.getElementById("dealsSummaryText"),
  historyList: document.getElementById("historyList"),
  shopProfileForm: document.getElementById("shopProfileForm"),
  shopNameInput: document.getElementById("shopNameInput"),
  ownerNameInput: document.getElementById("ownerNameInput"),
  shopCityInput: document.getElementById("shopCityInput"),
  shopUpiInput: document.getElementById("shopUpiInput"),
  shopGstinInput: document.getElementById("shopGstinInput"),
  shopGstSelect: document.getElementById("shopGstSelect"),
  shopPriceFloorInput: document.getElementById("shopPriceFloorInput"),
  tipCard: document.getElementById("tipCard"),
  tipText: document.getElementById("tipText"),
  tipLink: document.getElementById("tipLink"),
  tipDismiss: document.getElementById("tipDismiss"),
  floorList: document.getElementById("floorList"),
  profileSaveStatus: document.getElementById("profileSaveStatus"),
  quoteModal: document.getElementById("quoteModal"),
  qsShopLine: document.getElementById("qsShopLine"),
  qsNumber: document.getElementById("qsNumber"),
  qsDate: document.getElementById("qsDate"),
  qsTableBody: document.getElementById("qsTableBody"),
  qsFooterNotes: document.getElementById("qsFooterNotes"),
  qsStamp: document.getElementById("qsStamp"),
  printQuoteBtn: document.getElementById("printQuoteBtn"),
  closeQuoteModalBtn: document.getElementById("closeQuoteModalBtn"),
  startCallBtn: document.getElementById("startCallBtn"),
  endCallBtn: document.getElementById("endCallBtn"),
  callHintBanner: document.getElementById("callHintBanner"),
  switchSpeakForCallBtn: document.getElementById("switchSpeakForCallBtn"),
  callPanel: document.getElementById("callPanel"),
  callStatusRing: document.getElementById("callStatusRing"),
  callRingIcon: document.getElementById("callRingIcon"),
  callStateBadge: document.getElementById("callStateBadge"),
  callRetryBadge: document.getElementById("callRetryBadge"),
  callCaptionText: document.getElementById("callCaptionText"),
  callHeardPreview: document.getElementById("callHeardPreview"),
};

// 0. App Tabs + PWA Install Prompt
function switchTab(tabName) {
  Object.entries(els.tabPanels).forEach(([key, panel]) => {
    if (panel) panel.classList.toggle("hidden", key !== tabName);
  });
  els.appTabs.forEach((btn) => {
    const active = btn.dataset.tab === tabName;
    btn.classList.toggle("active", active);
    btn.setAttribute("aria-selected", String(active));
  });
  if (tabName === "deals") {
    loadDeals();
    loadHistory();
  } else if (tabName === "shop") {
    loadShopProfile();
  }
}

els.appTabs.forEach((btn) => {
  btn.addEventListener("click", () => switchTab(btn.dataset.tab));
});

window.addEventListener("beforeinstallprompt", (e) => {
  e.preventDefault();
  state.deferredInstallPrompt = e;
  if (els.installAppBtn) els.installAppBtn.classList.remove("hidden");
});

if (els.installAppBtn) {
  els.installAppBtn.addEventListener("click", async () => {
    if (!state.deferredInstallPrompt) return;
    state.deferredInstallPrompt.prompt();
    try { await state.deferredInstallPrompt.userChoice; } catch {}
    state.deferredInstallPrompt = null;
    els.installAppBtn.classList.add("hidden");
  });
}

// 1. Backend Health/Status, Offline Indicator, Shop Profile & Persistent Deals
function setEngineOfflineBadge(offlineMsg) {
  if (!els.engineBadge) return;
  els.engineBadge.textContent = offlineMsg || "Offline Shell • Browser Voice";
  els.engineBadge.classList.add("badge-offline");
  els.engineBadge.classList.remove("badge-online");
}

async function loadStatus() {
  if (typeof navigator !== "undefined" && navigator.onLine === false) {
    setEngineOfflineBadge("Offline • Browser Voice Fallback");
    return;
  }
  try {
    const [healthRes, statusRes] = await Promise.all([
      fetch("/api/health"),
      fetch("/api/status"),
    ]);
    const health = healthRes.ok ? await healthRes.json() : null;
    const data = statusRes.ok ? await statusRes.json() : {};
    const modeTag = health && health.engine_mode === "llm" ? "LLM" : "Rules";
    const ttsTag = health && health.tts_available ? "Neural TTS" : "Browser Voice";
    const demoTag = health && health.demo_mode ? " • DEMO" : "";
    els.engineBadge.textContent = `● Online (${modeTag} • ${ttsTag}${demoTag})`;
    els.engineBadge.classList.add("badge-online");
    els.engineBadge.classList.remove("badge-offline");
    renderAssistBadge(health);
    updateEngineBadgePreview();
    if (els.venueMicHint) {
      els.venueMicHint.textContent = data.asr_key_set
        ? "Venue Audio Backup active (Whisper ASR ready alongside Web Speech)."
        : "Zero-Key Chrome Web Speech ready (Whisper backup activates automatically if ASR key is set).";
    }
  } catch {
    setEngineOfflineBadge("Offline • Browser Voice Fallback");
  }
}

window.addEventListener("online", () => loadStatus());
window.addEventListener("offline", () => setEngineOfflineBadge("Offline • Browser Voice Fallback"));

function formatInrCompact(val) {
  const num = Math.round(Number(val) || 0);
  return `₹${num.toLocaleString("en-IN")}`;
}


// --- First-run setup (asked once, then used on every quote and order) ---
// Shown only on a fresh desk (no name, shop or place saved yet), and never inside the demo's artisan pane (the artisan there
// is a fictional sample). It saves through the same PUT /api/profile as the My Shop tab, keeping everything else already saved.
// hi / mr / hr / gu are pending native review; the beta languages fall back to English.
const SETUP_I18N = {
  en: {
    title: "Set up your desk once", hint: "30 seconds. Your name and place go on every quote and order, so you never type them again.",
    name: "Your name or shop name", namePh: "e.g. Kashi Handloom Works", place: "Your craft and place", placePh: "e.g. Banarasi sarees, Varanasi",
    upi: "UPI ID (optional)", upiPh: "e.g. shopname@bank", save: "Save and start", skip: "Not now",
    saved: "Saved. It will appear on every quote and order.", error: "Could not save. Please try again.", need: "Please add your name or shop name.",
  },
  hi: {
    title: "अपना डेस्क एक बार सेट करें", hint: "30 सेकंड। आपका नाम और जगह हर कोटेशन और ऑर्डर पर अपने-आप आएगी, दोबारा नहीं लिखना पड़ेगा।",
    name: "आपका नाम या दुकान का नाम", namePh: "जैसे: काशी हैंडलूम वर्क्स", place: "आपका शिल्प और जगह", placePh: "जैसे: बनारसी साड़ी, वाराणसी",
    upi: "UPI आईडी (वैकल्पिक)", upiPh: "जैसे: dukaan@bank", save: "सेव करें और शुरू करें", skip: "अभी नहीं",
    saved: "सेव हो गया। यह हर कोटेशन और ऑर्डर पर आएगा।", error: "सेव नहीं हो सका। फिर कोशिश करें।", need: "कृपया अपना नाम या दुकान का नाम लिखें।",
  },
  mr: {
    title: "तुमचा डेस्क एकदाच सेट करा", hint: "30 सेकंद. तुमचे नाव आणि ठिकाण प्रत्येक कोटेशन आणि ऑर्डरवर आपोआप येईल, पुन्हा लिहावे लागणार नाही.",
    name: "तुमचे नाव किंवा दुकानाचे नाव", namePh: "उदा. काशी हँडलूम वर्क्स", place: "तुमची कला आणि ठिकाण", placePh: "उदा. बनारसी साडी, वाराणसी",
    upi: "UPI आयडी (ऐच्छिक)", upiPh: "उदा. dukaan@bank", save: "सेव्ह करा आणि सुरू करा", skip: "आत्ता नको",
    saved: "सेव्ह झाले. हे प्रत्येक कोटेशन आणि ऑर्डरवर येईल.", error: "सेव्ह करता आले नाही. पुन्हा प्रयत्न करा.", need: "कृपया तुमचे नाव किंवा दुकानाचे नाव लिहा.",
  },
  hr: {
    title: "अपणा डेस्क एक बार सेट कर लो", hint: "30 सेकंड। थारा नाम अर जगह हर कोटेशन अर ऑर्डर पै आपणे-आप आ ज्यागी, फेर नहीं लिखणा पड़ैगा।",
    name: "थारा नाम या दुकान का नाम", namePh: "जिसे: काशी हैंडलूम वर्क्स", place: "थारा शिल्प अर जगह", placePh: "जिसे: बनारसी साड़ी, वाराणसी",
    upi: "UPI आईडी (मरजी हो तो)", upiPh: "जिसे: dukaan@bank", save: "सेव करो अर शुरू करो", skip: "अब नहीं",
    saved: "सेव हो गया। यो हर कोटेशन अर ऑर्डर पै आवैगा।", error: "सेव कोनी हो सक्या। फेर कोशिश करो।", need: "कृपया थारा नाम या दुकान का नाम लिखो।",
  },
  gu: {
    title: "તમારું ડેસ્ક એકવાર સેટ કરો", hint: "30 સેકન્ડ. તમારું નામ અને જગ્યા દરેક કોટેશન અને ઓર્ડર પર આપમેળે આવશે, ફરીથી લખવું નહીં પડે.",
    name: "તમારું નામ અથવા દુકાનનું નામ", namePh: "દા.ત. કાશી હેન્ડલૂમ વર્ક્સ", place: "તમારી કળા અને જગ્યા", placePh: "દા.ત. બનારસી સાડી, વારાણસી",
    upi: "UPI આઈડી (વૈકલ્પિક)", upiPh: "દા.ત. dukaan@bank", save: "સેવ કરો અને શરૂ કરો", skip: "હમણાં નહીં",
    saved: "સેવ થઈ ગયું. તે દરેક કોટેશન અને ઓર્ડર પર આવશે.", error: "સેવ થઈ શક્યું નથી. ફરી પ્રયત્ન કરો.", need: "કૃપા કરીને તમારું નામ અથવા દુકાનનું નામ લખો.",
  },
};
const SETUP_SKIP_KEY = "vyaparSetupSkipped";
function setupText() { return SETUP_I18N[state.lang] || SETUP_I18N.en; }
function applySetupLanguage() {
  const card = document.getElementById("setupCard");
  if (!card) return;
  const t = setupText();
  const set = (id, key, attr) => { const n = document.getElementById(id); if (n) { if (attr) n.setAttribute(attr, t[key]); else n.textContent = t[key]; } };
  set("setupTitle", "title"); set("setupHint", "hint"); set("setupNameLabel", "name"); set("setupPlaceLabel", "place"); set("setupUpiLabel", "upi");
  set("setupName", "namePh", "placeholder"); set("setupPlace", "placePh", "placeholder"); set("setupUpi", "upiPh", "placeholder");
  set("setupSave", "save"); set("setupSkip", "skip");
  card.setAttribute("lang", state.lang === "hr" ? "hi" : (SETUP_I18N[state.lang] ? state.lang : "en"));
}
function profileIsEmpty(p) {
  return !String((p && p.shop_name) || "").trim() && !String((p && p.owner_name) || "").trim() && !String((p && p.city) || "").trim();
}
function maybeShowSetup(profile) {
  const card = document.getElementById("setupCard");
  if (!card) return;
  let skipped = false;
  try { skipped = localStorage.getItem(SETUP_SKIP_KEY) === "1"; } catch {}
  const demoPane = document.body.classList.contains("embedded") || document.body.classList.contains("thread-mode");
  // X1: a negotiation is open (from My Work, or still saved on this device): the first-run card does not stack on top of it.
  // The name and place can always be added from My Work ("add your name and place") and from the My Shop tab.
  const negotiationOpen = document.body.classList.contains("deal-mode") || Boolean(state.currentDealId);
  const show = !demoPane && !negotiationOpen && !skipped && profileIsEmpty(profile);
  card.classList.toggle("hidden", !show);
  if (show) applySetupLanguage();
}
(function wireSetup() {
  const form = document.getElementById("setupForm");
  if (!form) return;
  document.getElementById("setupSkip").addEventListener("click", () => {
    try { localStorage.setItem(SETUP_SKIP_KEY, "1"); } catch {}
    document.getElementById("setupCard").classList.add("hidden");
  });
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const t = setupText();
    const status = document.getElementById("setupStatus");
    const name = (document.getElementById("setupName").value || "").trim();
    if (!name) { status.textContent = t.need; document.getElementById("setupName").focus(); return; }
    const saved = state.shopProfile || {};
    const payload = {
      shop_name: name,
      owner_name: String(saved.owner_name || ""),
      city: (document.getElementById("setupPlace").value || "").trim(),
      upi_id: (document.getElementById("setupUpi").value || "").trim(),
      gstin: String(saved.gstin || ""),
      gst_percent: Number(saved.gst_percent || 0),
    }; // price_floor and declared_ids are left out on purpose: the server then keeps what is saved
    try {
      const res = await fetch("/api/profile", {
        method: "PUT",
        headers: { "Content-Type": "application/json", "X-Device-Id": state.deviceId },
        body: JSON.stringify(payload),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      state.shopProfile = await res.json();
      status.textContent = t.saved;
      form.querySelectorAll("input, button").forEach((n) => { n.disabled = true; });
      loadShopProfile();
      setTimeout(() => document.getElementById("setupCard").classList.add("hidden"), 2200);
    } catch {
      status.textContent = t.error;
    }
  });
})();

async function loadShopProfile() {
  try {
    const res = await fetch("/api/profile", { headers: { "X-Device-Id": state.deviceId } });
    if (!res.ok) return;
    const data = await res.json();
    state.shopProfile = data;
    maybeShowSetup(data);
    if (els.shopNameInput) els.shopNameInput.value = data.shop_name || "";
    if (els.ownerNameInput) els.ownerNameInput.value = data.owner_name || "";
    if (els.shopCityInput) els.shopCityInput.value = data.city || "";
    if (els.shopUpiInput) els.shopUpiInput.value = data.upi_id || "";
    if (els.shopGstinInput) els.shopGstinInput.value = data.gstin || "";
    if (els.shopGstSelect) els.shopGstSelect.value = String(Math.round(Number(data.gst_percent || 0)));
    if (els.shopPriceFloorInput) els.shopPriceFloorInput.value = Number(data.price_floor || 0) > 0 ? String(data.price_floor) : "";
    renderFloorList(data.price_floors || []);
    document.querySelectorAll("#myIds input[data-id-key]").forEach((box) => {
      box.checked = Boolean((data.declared_ids || {})[box.dataset.idKey]);
    });
  } catch {}
}

// Price floors (J2): "never below 650", stored per product. Product floors are listed; the default is the input above.
function renderFloorList(floors) {
  if (!els.floorList) return;
  els.floorList.innerHTML = "";
  const list = Array.isArray(floors) ? floors : [];
  els.floorList.classList.toggle("hidden", list.length === 0);
  list.forEach((f) => {
    const li = document.createElement("li");
    li.className = "floor-item";
    const sym = f.currency === "USD" ? "$" : "₹";
    const label = document.createElement("span");
    label.textContent = `${f.product === "*" ? "All products" : f.product}: never below ${sym}${Number(f.amount).toLocaleString("en-IN")}`;
    const del = document.createElement("button");
    del.type = "button";
    del.className = "floor-remove";
    del.setAttribute("aria-label", `Remove floor for ${f.product === "*" ? "all products" : f.product}`);
    del.textContent = "✕";
    del.addEventListener("click", () => removeFloor(f.product, f.currency));
    li.append(label, del);
    els.floorList.appendChild(li);
  });
}

async function removeFloor(product, currency) {
  try {
    const res = await fetch(`/api/floors?product=${encodeURIComponent(product)}&currency=${encodeURIComponent(currency)}`, {
      method: "DELETE",
      headers: { "X-Device-Id": state.deviceId },
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    loadShopProfile();
  } catch {
    if (els.profileSaveStatus) els.profileSaveStatus.textContent = "Could not remove that floor price.";
  }
}

if (els.shopProfileForm) {
  els.shopProfileForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = {
      shop_name: (els.shopNameInput.value || "").trim(),
      owner_name: (els.ownerNameInput.value || "").trim(),
      city: (els.shopCityInput.value || "").trim(),
      upi_id: (els.shopUpiInput.value || "").trim(),
      gstin: (els.shopGstinInput.value || "").trim().toUpperCase(),
      gst_percent: Number(els.shopGstSelect.value || 0),
      price_floor: Math.max(0, Number(els.shopPriceFloorInput ? els.shopPriceFloorInput.value : 0) || 0),
      declared_ids: Object.fromEntries([...document.querySelectorAll("#myIds input[data-id-key]")].map((b) => [b.dataset.idKey, b.checked])),
    };
    try {
      const res = await fetch("/api/profile", {
        method: "PUT",
        headers: { "Content-Type": "application/json", "X-Device-Id": state.deviceId },
        body: JSON.stringify(payload),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      state.shopProfile = await res.json();
      renderFloorList(state.shopProfile.price_floors || []);
      if (els.profileSaveStatus) {
        els.profileSaveStatus.textContent = "✅ Shop profile saved! All new B2B replies & Quote Sheets will include it.";
      }
    } catch {
      if (els.profileSaveStatus) els.profileSaveStatus.textContent = "Could not save profile.";
    }
  });
}


// --- LLM assist (LLM_ASSIST): a checked SUGGESTION for words the rules could not place ---
// The server returns `assist_suggestion` next to the rules' own reading and has changed nothing. The card asks yes / no in the
// artisan's language (spoken, then tap or voice). Only a yes sends the plain sentence built from the confirmed terms through the
// normal route (`assist_confirmed`), where the read-back, the three-way check, the forced choices and the send gate all apply.
// hi / mr / hr / gu are pending native review; the beta languages see the English card and hear no question.
const ASSIST_UI = {
  en: {
    title: "🤖 The assistant thinks you said (a suggestion, not applied)", yes: "✅ Yes, that is right", no: "❌ No",
    note: "Nothing changes until you say yes. Every number was checked against your words.",
    applied: "OK, checking it with the usual steps…", dismissed: "OK, I will not use it. Please say it again.",
    badgeTip: "A language model may suggest a reading of words the rules cannot read. It never changes anything without your yes.",
  },
  hi: {
    title: "🤖 सहायक को लगता है आपने यह कहा (सिर्फ़ सुझाव, अभी लागू नहीं)", yes: "✅ हाँ, सही है", no: "❌ नहीं",
    note: "आपके हाँ कहने तक कुछ नहीं बदलता। हर संख्या आपकी बात से मिलाकर जाँची गई है।",
    applied: "ठीक है, अब सामान्य जाँच के साथ देख रहा हूँ…", dismissed: "ठीक है, इसे इस्तेमाल नहीं करूँगा। कृपया फिर से बोलें।",
    badgeTip: "एक भाषा मॉडल उन शब्दों का सुझाव दे सकता है जो नियम नहीं पढ़ पाते। आपके हाँ के बिना यह कुछ नहीं बदलता।",
  },
  mr: {
    title: "🤖 सहायकाला वाटते तुम्ही असे म्हणालात (फक्त सूचना, अजून लागू नाही)", yes: "✅ होय, बरोबर आहे", no: "❌ नाही",
    note: "तुम्ही होय म्हणेपर्यंत काहीही बदलत नाही. प्रत्येक संख्या तुमच्या बोलण्याशी जुळवून तपासली आहे.",
    applied: "ठीक आहे, आता नेहमीच्या तपासणीसह पाहतो…", dismissed: "ठीक आहे, हे वापरत नाही. कृपया पुन्हा बोला.",
    badgeTip: "भाषा मॉडेल, नियमांना वाचता न येणाऱ्या शब्दांचा अर्थ सुचवू शकते. तुमच्या होकाराशिवाय ते काहीही बदलत नाही.",
  },
  hr: {
    title: "🤖 सहायक नै लागै थमनै यो बोल्या (सिर्फ सुझाव, अभी लागू कोनी)", yes: "✅ हाँ, सही सै", no: "❌ ना",
    note: "थारे हाँ बोल्याँ बिना कुछ नहीं बदलै। हर गिनती थारी बात तै मिला कै जाँची सै।",
    applied: "ठीक सै, अब आम जाँच कै साथ देखूँ सूं…", dismissed: "ठीक सै, इसनै काम में कोनी लूँगा। फेर बोल दे।",
    badgeTip: "एक भाषा मॉडल उन बात्तां का सुझाव दे सकै सै जो नियम कोनी पढ़ पाते। थारे हाँ बिना यो कुछ नहीं बदलै।",
  },
  gu: {
    title: "🤖 સહાયકને લાગે છે તમે આમ કહ્યું (ફક્ત સૂચન, હજી લાગુ નથી)", yes: "✅ હા, સાચું છે", no: "❌ ના",
    note: "તમે હા કહો ત્યાં સુધી કંઈ બદલાતું નથી. દરેક સંખ્યા તમારી વાત સાથે મેળવીને તપાસેલી છે.",
    applied: "બરાબર, હવે સામાન્ય તપાસ સાથે જોઉં છું…", dismissed: "બરાબર, આનો ઉપયોગ નહીં કરું. કૃપા કરીને ફરી બોલો.",
    badgeTip: "ભાષા મોડેલ, નિયમો વાંચી ન શકે તેવા શબ્દોનું સૂચન કરી શકે. તમારી હા વગર તે કંઈ બદલતું નથી.",
  },
};
function assistText() { return ASSIST_UI[state.lang] || ASSIST_UI.en; }
function applyAssistLanguage() {
  const t = assistText();
  const set = (id, key) => { const n = document.getElementById(id); if (n) n.textContent = t[key]; };
  set("assistTitle", "title"); set("assistYesBtn", "yes"); set("assistNoBtn", "no"); set("assistNote", "note");
  const badge = document.getElementById("assistBadge");
  if (badge) badge.title = t.badgeTip;
}
// The badge says what the server says (GET /api/health llm.assist): ON only when the flag is on AND a model is configured.
function renderAssistBadge(health) {
  const badge = document.getElementById("assistBadge");
  if (!badge) return;
  const on = Boolean(health && health.llm && health.llm.assist);
  badge.textContent = `LLM assist: ${on ? "ON" : "OFF"}`;
  badge.classList.toggle("is-on", on);
  state.assistOn = on;
  applyAssistLanguage();
}
function hideAssist() {
  state.assistPending = null;
  const card = document.getElementById("assistCard");
  if (card) card.classList.add("hidden");
  if (state.callAbortListen) { try { state.callAbortListen(); } catch {} }
}
function renderAssist(suggestion, kind) {
  hideAssist();
  if (!suggestion || !suggestion.canonical_text) return;
  state.assistPending = { suggestion, kind };
  applyAssistLanguage();
  const local = suggestion.summary_local || suggestion.summary_en || "";
  document.getElementById("assistSummary").textContent = local;
  const english = document.getElementById("assistEnglish");
  english.textContent = suggestion.summary_local && suggestion.summary_en ? suggestion.summary_en : "";
  english.classList.toggle("hidden", !english.textContent);
  document.getElementById("assistCard").classList.remove("hidden");
  const spoken = suggestion.spoken_confirmation;
  if (spoken) speakLocal(spoken, () => listenForAssistAnswer());
}
async function listenForAssistAnswer() {
  const pending = state.assistPending;
  if (!pending) return;
  const heard = await listenOnceForCall({ timeoutMs: 8000 });
  if (state.assistPending !== pending) return;          // answered by tap in the meantime
  const answer = spokenYesNo(heard);
  if (answer === "yes") confirmAssist();
  else if (answer === "no") dismissAssist();             // no clear answer: the card stays and can be tapped
}
function confirmAssist() {
  const pending = state.assistPending;
  if (!pending) return;
  if (pending.kind === "buyer" && pending.suggestion && pending.suggestion.second_opinion) {
    settleBuyerReading(true);
    return;
  }
  hideAssist();
  setPhase("PROCESSING", assistText().applied);
  if (pending.kind === "buyer") {
    if (els.buyerMsgInput) els.buyerMsgInput.value = pending.suggestion.canonical_text;
    translateBuyerMessage(pending.suggestion.canonical_text, { speak: false, assistConfirmed: true });
  } else {
    processTranscript(pending.suggestion.canonical_text, { assistConfirmed: true });
  }
}
function dismissAssist() {
  if (!state.assistPending) return;
  const pending = state.assistPending;
  if (pending.kind === "buyer" && pending.suggestion && pending.suggestion.second_opinion) {
    hideAssist();
    stopSpeaking();
    settleBuyerReading(false);
    return;
  }
  hideAssist();
  stopSpeaking();
  setPhase("IDLE", assistText().dismissed);
}
(function wireAssist() {
  const yes = document.getElementById("assistYesBtn");
  const no = document.getElementById("assistNoBtn");
  if (yes) yes.addEventListener("click", confirmAssist);
  if (no) no.addEventListener("click", dismissAssist);
})();

function updateActiveDealBadge(title) {
  if (title) state.currentDealTitle = title;
  if (els.activeDealLabel) {
    els.activeDealLabel.textContent = state.currentDealId
      ? `Deal #${state.currentDealId}: ${state.currentDealTitle}`
      : "Active Deal: New Negotiation";
  }
}

async function loadDeals() {
  try {
    const res = await fetch("/api/deals", { headers: { "X-Device-Id": state.deviceId } });
    if (!res.ok) return;
    const data = await res.json();
    state.dealsList = data.deals || [];
    const confirmedCount = data.confirmed_count || 0;
    const confirmedTotal = data.confirmed_total_inr || 0;
    if (els.pipelineBadge) {
      els.pipelineBadge.textContent = `Confirmed: ${confirmedCount} • ${formatInrCompact(confirmedTotal)}`;
    }
    if (els.dealsSummaryText) {
      els.dealsSummaryText.textContent = `${state.dealsList.length} saved negotiation thread(s) • ${confirmedCount} confirmed (${formatInrCompact(confirmedTotal)} total). Tap any deal to resume.`;
    }
    renderDealsList();
  } catch {}
}

function renderDealsList() {
  if (!els.dealsList) return;
  els.dealsList.innerHTML = "";
  if (!state.dealsList.length) {
    els.dealsList.innerHTML = '<li class="history-empty">No buyer negotiation threads yet. Start in the Negotiate tab!</li>';
    return;
  }
  state.dealsList.forEach((deal) => {
    const li = document.createElement("li");
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "history-item" + (deal.id === state.currentDealId ? " active" : "");

    const meta = document.createElement("span");
    meta.className = "history-meta";
    const st = document.createElement("span");
    st.className = "history-status " + (deal.status === "confirmed" ? "confirmed" : "draft");
    st.textContent = deal.status === "confirmed" ? "✅ Confirmed" : "💬 Negotiating";
    const turns = document.createElement("span");
    turns.className = "history-lang";
    turns.textContent = `${deal.turn_count || 0} turn(s)`;
    meta.append(st, turns);

    const text = document.createElement("span");
    text.className = "history-text";
    text.textContent = `#${deal.id} — ${deal.title}`;

    btn.append(meta, text);
    btn.addEventListener("click", () => resumeDeal(deal.id));
    li.appendChild(btn);
    els.dealsList.appendChild(li);
  });
}

async function resumeDeal(dealId, { keepTab = false } = {}) {
  try {
    const res = await fetch(`/api/deals/${dealId}`, { headers: { "X-Device-Id": state.deviceId } });
    if (!res.ok) return;
    const data = await res.json();
    const deal = data.deal;
    state.currentDealId = deal.id;
    saveActiveDealId(deal.id);
    updateActiveDealBadge(deal.title);
    setBuyerContext(deal.buyer_entities || null);
    state.conversationThread = (data.turns || []).map((t) => ({
      role: t.role,
      primary: t.primary_text,
      sub: t.role === "buyer" ? t.secondary_text : `Spoken: "${t.secondary_text}"`,
      confirmed: Boolean(t.confirmed),
    }));
    renderThread();
    if (!keepTab) switchTab("negotiate");
    els.statusText.textContent = `Resumed Deal #${deal.id} (${deal.title}).`;
  } catch {}
}

function startNewDealSession(options = {}) {
  stopSpeaking();
  state.editMode = false;
  state.currentDealId = null;
  saveActiveDealId(null);
  updateActiveDealBadge("New Negotiation");
  state.conversationThread = [];
  renderThread();
  setBuyerContext(null);
  if (els.buyerTranslationBox) els.buyerTranslationBox.classList.add("hidden");
  if (els.buyerMsgInput) els.buyerMsgInput.value = "";
  els.draftCard.classList.add("hidden");
  els.transcriptCard.classList.add("hidden");
  state.currentEntities = null;
  state.currentOrderTotal = null;
  state.currentVerification = null;
  state.currentPriceCheck = null;
  state.confirmChoices = [];
  state.priceSanityConfirmed = true;
  renderConfirmChoiceCard([]);
  if (!options.quiet) setPhase("IDLE", "Started a fresh buyer deal. Paste a buyer message or tap Speak.");
}

if (els.newDealBtn) els.newDealBtn.addEventListener("click", startNewDealSession);
if (els.startFreshDealBtn) {
  els.startFreshDealBtn.addEventListener("click", () => {
    startNewDealSession();
    switchTab("negotiate");
  });
}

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
    text.textContent = historySnippet(item);

    btn.append(meta, text);
    btn.addEventListener("click", () => {
      loadHistoryItem(item);
      switchTab("negotiate");
    });
    li.appendChild(btn);
    els.historyList.appendChild(li);
  });
}

async function loadHistory() {
  try {
    const res = await fetch("/api/history", { headers: { "X-Device-Id": state.deviceId } });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    state.historyItems = data.items || [];
    renderHistory();
  } catch {
    els.historyList.innerHTML = '<li class="history-empty">Could not load history.</li>';
  }
}

function loadHistoryItem(item) {
  stopSpeaking();
  if (state.phase === "LISTENING" && state.abortListeningFn) {
    state.abortListeningFn();
  }

  const lang = LANGS[item.lang] ? item.lang : "hi";
  const readback = item.local_readback || item.hindi_readback || "";

  state.editMode = false;
  state.activeHistoryId = item.id;
  state.currentDraftId = item.id;
  if (item.deal_id) {
    state.currentDealId = item.deal_id;
    saveActiveDealId(item.deal_id);
  }
  state.currentEnglish = item.english_draft;
  state.currentReadback = readback;
  state.readbackLang = lang;
  state.currentEntities = item.entities || null;
  state.currentVerification = null;
  state.currentPriceCheck = null;
  state.confirmChoices = [];
  state.priceSanityConfirmed = true;
  renderConfirmChoiceCard([]);
  state.currentOrderTotal = item.entities && item.entities.formatted_total
    ? { formatted_total: item.entities.formatted_total, formatted_subtotal: item.entities.formatted_total, gst_percent: 0 }
    : null;

  setLang(lang, { rerender: false });
  els.transcriptCard.classList.remove("hidden");
  els.heardText.textContent = `"${item.transcript.replace(/^\[EDIT\]\s*/, "")}"`;

  renderDraft({
    english_draft: item.english_draft,
    local_readback: readback,
    highlights: item.highlights || [],
    glossary_applied: item.glossary_applied || [],
    order_total: state.currentOrderTotal,
    confidence_warning: null,
  });

  const tip = item.entities
    ? 'Quote loaded. Tap 🔊 Replay, or ✏️ Edit by Voice.'
    : "Quote loaded for replay. Its details couldn't be recovered, so voice edit is off.";
  setPhase("VERIFYING", tip);
  renderHistory();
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

// 3. Text-to-Speech + Half-Duplex Echo Guard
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
  if ("speechSynthesis" in window) window.speechSynthesis.cancel();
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

// Browser (offline) voices: Chrome on most laptops ships a Hindi voice but NO Marathi/Gujarati/Tamil/...
// voice. Pick the best real match; never let the browser fall back to its default English voice.
const VOICE_FALLBACK_LANG = { mr: "hi", hr: "hi" }; // same Devanagari script, a Hindi voice is understandable
const LANG_DISPLAY = {
  hi: "Hindi", mr: "Marathi", hr: "Haryanvi", gu: "Gujarati", ta: "Tamil", te: "Telugu", bn: "Bengali",
  kn: "Kannada", ml: "Malayalam", en: "English",
};

function pickBrowserVoice(lang, locale) {
  const voices = window.speechSynthesis.getVoices() || [];
  const norm = (v) => v.lang.toLowerCase().replace("_", "-");
  const exact = voices.find((v) => norm(v).startsWith(locale.toLowerCase()));
  if (exact) return { voice: exact, substitute: null };
  const sub = VOICE_FALLBACK_LANG[lang];
  if (sub) {
    const near = voices.find((v) => norm(v).startsWith(sub));
    if (near) return { voice: near, substitute: LANG_DISPLAY[sub] };
  }
  return { voice: null, substitute: null };
}

function notifyNoVoice(lang, substitute = null) {
  const noticeKey = `${lang}:${substitute || "none"}`;
  state.voiceNoticesShown = state.voiceNoticesShown || new Set();
  if (state.voiceNoticesShown.has(noticeKey)) return; // once per session, not on every sentence
  state.voiceNoticesShown.add(noticeKey);
  const name = LANG_DISPLAY[lang] || lang;
  showSpeechToast(
    substitute
      ? `🔈 No ${name} voice on this device, using a ${substitute} voice. Connect to the internet for the natural ${name} voice.`
      : `🔇 No ${name} voice on this device, so it can't be read aloud. Connect to the internet for the natural ${name} voice, or read the text on screen.`
  );
}

async function speakText(text, lang = "hi", onDone = null) {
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
    if (!("speechSynthesis" in window)) {
      finishSpeech();
      return;
    }
    const locale = TTS_LOCALES[lang] || "hi-IN";
    const voice = pickBrowserVoice(lang, locale);
    if (!voice.voice) {
      // No installed voice can read this script. Speaking anyway makes the browser read it with its
      // default (English) voice, which sounds like Marathi/Gujarati "said in English". Say so instead.
      notifyNoVoice(lang);
      finishSpeech();
      return;
    }
    if (voice.substitute) notifyNoVoice(lang, voice.substitute);
    const utter = new SpeechSynthesisUtterance(text);
    utter.voice = voice.voice;
    utter.lang = voice.voice.lang || locale;
    utter.rate = 0.95;
    utter.onend = finishSpeech;
    utter.onerror = finishSpeech;
    window.speechSynthesis.speak(utter);
  }
}

function speakLocal(text, onDone) {
  return speakText(text, state.lang, onDone);
}

// 4. Web Audio Ambient Noise Monitor
async function startNoiseMeter() {
  // The meter is not on screen (there is no call flow: X1), and it asks the phone for the microphone a SECOND time right next to speech
  // recognition. Phones do not share one microphone between the two (Android: recognition hears nothing or fails; iOS: one capture at a
  // time), which looked like "the mic is not used". It now runs only if somebody can actually see it.
  if (!els.noiseBar || !els.noiseBar.offsetParent) return;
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

// 5. Speech Recognition (Web Speech API) + Venue Audio Backup (MediaRecorder)
const MIC_ERROR_HINTS = {
  "not-allowed": "Microphone blocked. Allow Microphone permission for this site (the lock icon in the address bar), then reload.",
  "service-not-allowed": "This browser does not allow speech recognition here (iPhone home-screen apps do not).",
  network: "The browser's speech service is not reachable. Check the connection.",
  "audio-capture": "No microphone found, or another app is using it. Close other apps that use the microphone.",
  "language-not-supported": "This browser has no speech model for this language. Try Hindi.",
};
// Errors after which speaking will not work until something outside the page changes: say what to do instead (type; the phone
// keyboard's own microphone key dictates into the box) and put the typing box in reach.
const MIC_TYPE_INSTEAD = new Set(["service-not-allowed", "network", "language-not-supported"]);
function typeInsteadHint() {
  if (document.body.classList.contains("thread-standalone")) {
    const settings = document.getElementById("threadSettings");
    if (settings) settings.open = true;                         // the typing box lives in "Settings / type instead"
    return "Type your offer in the box below (your keyboard's 🎤 key dictates).";
  }
  return "Tap ⌨️ Type and use your keyboard's 🎤 key.";
}

function clearSilenceTimer() {
  if (state.silenceTimer) {
    clearTimeout(state.silenceTimer);
    state.silenceTimer = null;
  }
}

function showSpeechToast(message) {
  if (!els.speechToast) return;
  els.speechToast.textContent = message;
  els.speechToast.classList.remove("hidden");
  clearTimeout(showSpeechToast._timer);
  showSpeechToast._timer = setTimeout(() => {
    if (els.speechToast) els.speechToast.classList.add("hidden");
  }, 4500);
}

function updateEngineBadgePreview() {
  if (!els.activeSpeechBadge) return;
  els.activeSpeechBadge.textContent = "Browser";
}

function updateSpeechTelemetry({ engine, detectedLang, latencyMs }) {
  if (els.activeSpeechBadge && engine) {
    els.activeSpeechBadge.textContent = engine;
  }
  if (els.detectedLangChip) {
    if (detectedLang) {
      els.detectedLangChip.textContent = `Detected: ${detectedLang}`;
      els.detectedLangChip.classList.remove("hidden");
    } else {
      els.detectedLangChip.classList.add("hidden");
    }
  }
  if (els.latencyChip) {
    if (typeof latencyMs === "number" && latencyMs >= 0) {
      els.latencyChip.textContent = `${latencyMs} ms`;
      els.latencyChip.classList.remove("hidden");
    } else {
      els.latencyChip.classList.add("hidden");
    }
  }
}

function startListening(confirmOnly = false) {
  startBrowserListening(confirmOnly);
}

// In the two-sided demo this desk sits in a frame inside the artisan inbox, which reads the buyer's request aloud with its OWN audio.
// Speaking into the mic must silence that too, so the artisan is heard and the room is not talking over them. Same origin only,
// and it asks the parent to be quiet: it cannot make the parent do anything else.
function stopParentSpeech() {
  try {
    if (window.parent && window.parent !== window) window.parent.postMessage({ type: "stop_speech" }, window.location.origin);
  } catch {}
}

function startBrowserListening(confirmOnly = false) {
  stopParentSpeech();
  const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRec) {
    els.statusText.textContent = `This browser cannot listen for speech. ${typeInsteadHint()} (Chrome on Android and Safari on iPhone can.)`;
    return;
  }
  if (!window.isSecureContext) {
    els.statusText.textContent = `The mic needs a secure page: open the app from its https:// address (or localhost on the laptop). ${typeInsteadHint()}`;
    return;
  }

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
  rec.lang = LANGS[state.lang].rec;
  rec.continuous = true;
  rec.interimResults = true;
  rec.maxAlternatives = 1;
  state.recognition = rec;

  let finalTranscript = "";
  let interimTranscript = "";
  let submitted = false;
  let cancelled = false;
  let stopping = false;
  let stopRequestedAt = 0;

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
      if (state.phase === "LISTENING") setPhase("IDLE", "Stopped listening.");
      return;
    }
    submitted = true;
    const latencyMs = stopRequestedAt ? Math.max(0, Math.round(Date.now() - stopRequestedAt)) : 0;
    updateSpeechTelemetry({ engine: "Browser", detectedLang: LANGS[state.lang].rec, latencyMs });
    if (confirmOnly) handleVoiceConfirmation(text);
    else processTranscript(text);
  };

  const stopAndSubmit = () => {
    if (stopping || submitted || cancelled) return;
    stopping = true;
    stopRequestedAt = Date.now();
    clearSilenceTimer();
    if (state.startDelayTimer) {
      clearTimeout(state.startDelayTimer);
      state.startDelayTimer = null;
    }
    stopNoiseMeter();
    try { rec.stop(); } catch { submitCaptured(); }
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
    try { rec.abort(); } catch {}
  };

  setPhase(
    "LISTENING",
    confirmOnly
      ? "Listening for confirmation..."
      : "Listening... Speak freely (auto-submits after 3.5s pause or tap mic to send)."
  );
  startNoiseMeter();

  rec.onresult = (event) => {
    if (state.isSpeaking) return;
    let interim = "";
    for (let i = event.resultIndex; i < event.results.length; i++) {
      const piece = event.results[i][0].transcript;
      if (event.results[i].isFinal) finalTranscript = `${finalTranscript} ${piece}`.trim();
      else interim += piece;
    }
    interimTranscript = interim.trim();

    const rawLive = [finalTranscript, interimTranscript].filter(Boolean).join(" ").trim();
    const liveText = stripSpokenEcho(rawLive, state.lastSpokenText);
    if (liveText) {
      els.transcriptCard.classList.remove("hidden");
      els.heardText.textContent = `"${liveText}"`;
    }

    clearSilenceTimer();
    state.silenceTimer = setTimeout(() => stopAndSubmit(), 3500);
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
      if (captured) submitCaptured();
      else {
        cancelled = true;
        state.recognition = null;
        state.stopListeningFn = null;
        state.abortListeningFn = null;
        triggerNoiseWarning();
      }
    } else if (err.error !== "aborted") {
      cancelled = true;
      state.recognition = null;
      state.stopListeningFn = null;
      state.abortListeningFn = null;
      const hint = MIC_ERROR_HINTS[err.error] || "Unexpected microphone error.";
      setPhase("IDLE", `🎤 ${hint}${MIC_TYPE_INSTEAD.has(err.error) ? ` ${typeInsteadHint()}` : ""} (${err.error})`);
    }
  };

  rec.onend = () => submitCaptured();

  if (wasSpeaking) {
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

async function toggleVenueRecorder() {
  if (state.mediaRecorder && state.mediaRecorder.state === "recording") {
    state.mediaRecorder.stop();
    return;
  }
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia || typeof MediaRecorder === "undefined") {
    els.statusText.textContent = "MediaRecorder is not supported in this browser.";
    return;
  }
  stopSpeaking();
  if (state.phase === "LISTENING" && state.abortListeningFn) state.abortListeningFn();

  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    state.mediaStream = stream;
    state.mediaChunks = [];
    const mr = new MediaRecorder(stream);
    state.mediaRecorder = mr;

    mr.ondataavailable = (e) => {
      if (e.data && e.data.size > 0) state.mediaChunks.push(e.data);
    };
    mr.onstop = async () => {
      stream.getTracks().forEach((t) => t.stop());
      state.mediaStream = null;
      state.mediaRecorder = null;
      if (els.venueMicBtn) {
        els.venueMicBtn.classList.remove("recording");
        els.venueMicBtn.textContent = "🎙️ Venue Audio Backup";
      }
      const blob = new Blob(state.mediaChunks, { type: mr.mimeType || "audio/webm" });
      state.mediaChunks = [];
      if (blob.size < 100) return;
      setPhase("PROCESSING", "Transcribing recorded audio...");
      const reader = new FileReader();
      reader.onloadend = async () => {
        try {
          const res = await fetch("/api/transcribe", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              audio_b64: String(reader.result || ""),
              mime_type: blob.type || "audio/webm",
              lang: state.lang,
            }),
          });
          const data = await res.json();
          if (data.ok && data.transcript) {
            processTranscript(data.transcript);
          } else {
            setPhase("IDLE", `ℹ️ ${data.message || "Use Chrome Web Speech, Quick Test, or manual input."}`);
          }
        } catch {
          setPhase("IDLE", "Could not reach /api/transcribe.");
        }
      };
      reader.readAsDataURL(blob);
    };

    mr.start();
    if (els.venueMicBtn) {
      els.venueMicBtn.classList.add("recording");
      els.venueMicBtn.textContent = "⏹️ Stop Venue Recording";
    }
    setPhase("IDLE", "Recording raw audio... Tap 'Stop Venue Recording' when finished.");
  } catch {
    els.statusText.textContent = "Microphone access denied for Venue Audio Backup.";
  }
}

if (els.venueMicBtn) els.venueMicBtn.addEventListener("click", toggleVenueRecorder);

const TWIN_CHOICE_WORDS = {
  13: ["13", "thirteen", "terah", "tera", "तेरह", "तेरा", "તેર"],
  30: ["30", "thirty", "tees", "तीस", "ત્રીસ"],
  14: ["14", "fourteen", "chaudah", "chauda", "chaud", "चौदह", "चौदा", "ચૌદ"],
  40: ["40", "forty", "chalis", "chaalis", "चालीस", "चाळीस", "ચાલીસ"],
  15: ["15", "fifteen", "pandrah", "pandhra", "pandra", "pandar", "पंद्रह", "पंधरा", "પંદર"],
  50: ["50", "fifty", "pachas", "pachaas", "pannas", "पचास", "पन्नास", "પચાસ"],
  16: ["16", "sixteen", "solah", "sola", "sol", "सोलह", "सोळा", "સોળ"],
  60: ["60", "sixty", "saath", "sath", "साठ", "સાઠ"],
  17: ["17", "seventeen", "satrah", "satra", "sattar", "सत्रह", "सतरा", "સત્તર"],
  70: ["70", "seventy", "sattar", "sitter", "सत्तर", "સિત્તેર"],
  18: ["18", "eighteen", "atharah", "athra", "adhar", "अठारह", "अठरा", "અઢાર"],
  80: ["80", "eighty", "assi", "ainshi", "ensi", "अस्सी", "ऐंशी", "એંસી"],
  19: ["19", "nineteen", "unnis", "ekonis", "ognis", "उन्नीस", "एकोणीस", "ઓગણીસ"],
  90: ["90", "ninety", "nabbe", "navvad", "nevu", "नब्बे", "नव्वद", "નેવું"],
};

function matchSpokenChoiceNumber(spoken, valA, valB) {
  const clean = String(spoken || "").toLowerCase();
  const tokens = clean.split(/[\s,.!?।"'():]+/).filter(Boolean);
  const matchesVal = (v) => {
    const words = TWIN_CHOICE_WORDS[Number(v)] || [String(v)];
    return words.some((w) => tokens.includes(w) || clean.includes(w));
  };
  const aHit = matchesVal(valA);
  const bHit = matchesVal(valB);
  if (aHit && !bHit) return valA;
  if (bHit && !aHit) return valB;
  return null;
}

// Yes / no for the below-floor question (hi / hinglish / mr / gu / en). "No" must beat a stray "ok".
const SPOKEN_NO_WORDS = [
  "nahi", "nahin", "nahee", "no", "nope", "mat", "nako", "naahi", "badlo", "change", "edit",
  "नहीं", "नही", "मत", "नाही", "नको", "बदलो", "बदलूँगा", "बदल", "ना", "નહીં", "નહિ", "ના", "બદલ",
];
function spokenYesNo(spoken) {
  const tokens = String(spoken || "").toLowerCase().split(/[\s,.!?।"'()]+/).filter(Boolean);
  if (tokens.some((w) => SPOKEN_NO_WORDS.includes(w))) return "no";
  if (tokens.some((w) => CONFIRM_WORDS.includes(w))) return "yes";
  return null;
}

function choicePhaseText(choice) {
  if (choice.kind === "price_basis") return `💰 ${choice.question_en || choice.spoken_question}`;
  if (choice.kind === "floor_guard") return `⚠️ ${choice.question_en || choice.spoken_question}`;
  if (choice.kind === "sanity") return `🧮 ${choice.question_en || choice.spoken_question}`;
  return `🔢 Confirm number: ${choice.spoken_question}`;
}

// "No, I will change the price": open Edit by Voice straight away (the question stays open until the price is fixed).
function startFloorPriceEdit() {
  setPhase("VERIFYING", "✏️ Say the new price (for example: price 1600), or tap Edit by Voice.");
  if (els.voiceEditBtn) els.voiceEditBtn.click();
}

function handleVoiceConfirmation(spoken) {
  if (state.confirmChoices && state.confirmChoices.length > 0) {
    const choice = state.confirmChoices[0];
    if (choice.kind === "floor_guard") {
      // A number means a new price ("1600 kar do"): treat it as an edit. Otherwise it is a plain yes / no.
      if (SPOKEN_DIGIT_RE.test(spoken)) {
        state.editMode = true;
        processTranscript(spoken);
        return;
      }
      const answer = spokenYesNo(spoken);
      if (answer === "yes") {
        resolveForcedChoice(choice.term, 0, "override");
      } else if (answer === "no") {
        startFloorPriceEdit();
      } else {
        setPhase("VERIFYING", choicePhaseText(choice));
        speakLocal(choice.spoken_question);
      }
      return;
    }
    if (choice.kind === "sanity") {
      const isMismatch = choice.sanity_kind === "total_mismatch";
      if (!isMismatch && SPOKEN_DIGIT_RE.test(spoken)) {      // a number means a new value: treat it as an edit
        state.editMode = true;
        processTranscript(spoken);
        return;
      }
      let picked = null;
      if (choice.sanity_kind === "buyer_second_opinion") {
        const yesNo = spokenYesNo(spoken);
        if (yesNo) { settleBuyerReading(yesNo === "yes"); return; }
      } else if (choice.sanity_kind === "second_opinion") {
        const yesNo = spokenYesNo(spoken);                       // "is the second check's reading right?"
        if (yesNo === "yes") { useSecondOpinion(); return; }
        picked = yesNo === "no" ? "keep_rules" : null;
      } else if (choice.sanity_kind === "unused_number") {
        picked = spokenUnusedNumberAnswer(spoken, choice);
      } else if (isMismatch) {
        picked = spokenBasisChoice(spoken);                    // "per piece" -> unit, "total" -> total
      } else {
        const yesNo = spokenYesNo(spoken);
        picked = yesNo === "yes" ? "confirm" : yesNo === "no" ? "edit" : null;
      }
      if (picked === "edit") {
        startFloorPriceEdit();
      } else if (picked) {
        resolveForcedChoice(choice.term, 0, picked);
      } else {
        setPhase("VERIFYING", choicePhaseText(choice));
        speakLocal(choice.spoken_question);
      }
      return;
    }
    if (choice.kind === "price_basis") {
      const option = spokenBasisChoice(spoken);
      if (option) {
        resolveForcedChoice(choice.term, 0, option);
      } else {
        setPhase("VERIFYING", `💰 ${choice.question_en || choice.spoken_question}`);
        speakLocal(choice.spoken_question);
      }
      return;
    }
    const picked = matchSpokenChoiceNumber(spoken, choice.heard_value, choice.twin_value);
    if (picked !== null) {
      resolveForcedChoice(choice.term, picked);
    } else {
      setPhase("VERIFYING", `🔢 ${choice.spoken_question}`);
      speakLocal(choice.spoken_question);
    }
    return;
  }
  if (state.currentVerification && state.currentVerification.verified === false) {
    state.editMode = false;
    processTranscript(spoken);
    return;
  }
  const words = spoken.toLowerCase().split(/[\s,.!?।"'()]+/).filter(Boolean);
  // A confirmation is short and carries no numbers. Anything with a number ("50 साड़ी भेज दो",
  // "दर १२ डॉलर हो", "1 जनवरी तक") is an edit, even if it contains a word like "हो" / "भेज" / "send".
  const looksLikeEdit = SPOKEN_DIGIT_RE.test(spoken) || words.length > 6;
  if (!looksLikeEdit && words.some((w) => CONFIRM_WORDS.includes(w))) {
    if (state.currentPriceCheck && state.currentPriceCheck.status === "unusual" && !state.priceSanityConfirmed) {
      acknowledgeUnusualPrice();
      return;
    }
    confirmDraft(spoken);
  } else {
    state.editMode = true;
    processTranscript(spoken);
  }
}

function _isBareAgreement(text) {
  const words = String(text || "").trim().toLowerCase().split(/\s+/).filter(Boolean);
  if (!words.length || words.length > 5 || SPOKEN_DIGIT_RE.test(text || "")) return false;
  return words.some((w) => CONFIRM_WORDS.includes(w));
}

function _mergedThreadBuyerContext() {
  const ctx = state.activeBuyerContext ? { ...state.activeBuyerContext } : {};
  const qEnt = state.threadQuote && state.threadQuote.entities;
  if (!qEnt) return state.activeBuyerContext;
  for (const k of ["product", "quantity", "price", "currency_symbol", "currency_spoken", "price_scope", "price_basis_cue", "price_basis_confirmed", "timeline", "timeline_hindi"]) {
    if (!ctx[k] && qEnt[k]) ctx[k] = qEnt[k];
  }
  return ctx;
}

// 6. Send Transcript to FastAPI Backend
async function processTranscript(transcript, { assistConfirmed = false } = {}) {
  hideAssist();
  els.transcriptCard.classList.remove("hidden");
  els.heardText.textContent = `"${transcript}"`;
  setPhase("PROCESSING", "Translating and structuring B2B English draft...");

  try {
    const canEditExistingThreadQuote = Boolean(
      THREAD_ID !== null &&
      !state.editMode &&
      state.threadQuote &&
      state.threadQuote.entities &&
      !_isBareAgreement(transcript)
    );
    const useEdit = (state.editMode && state.currentEntities) || canEditExistingThreadQuote;
    const prevEntities = (state.editMode && state.currentEntities)
      ? state.currentEntities
      : (canEditExistingThreadQuote
          ? {
              ...state.threadQuote.entities,
              ...(state.activeBuyerContext && state.activeBuyerContext.buyer_need
                ? { buyer_need: state.activeBuyerContext.buyer_need }
                : {}),
            }
          : null);
    const prevDraft = (state.editMode && state.currentEntities)
      ? getEnglishText()
      : (state.threadQuote && state.threadQuote.english_draft) || "";
    const buyerCtx = THREAD_ID !== null && state.threadQuote && state.threadQuote.entities && _isBareAgreement(transcript)
      ? _mergedThreadBuyerContext()
      : state.activeBuyerContext;
    const endpoint = useEdit ? "/api/edit" : "/api/draft";
    if (endpoint === "/api/draft") state.lastQuoteTranscript = transcript;
    const payload =
      endpoint === "/api/edit"
        ? {
            instruction: transcript,
            previous_draft: prevDraft,
            previous_entities: prevEntities,
            lang: state.lang,
            reply_lang: state.replyLang,
            deal_id: state.currentDealId,
            careful_mode: state.carefulMode,
          }
        : {
            transcript,
            lang: state.lang,
            reply_lang: state.replyLang,
            buyer_context: buyerCtx,
            deal_id: state.currentDealId,
            careful_mode: state.carefulMode,
            ...(assistConfirmed ? { assist_confirmed: true } : {}),
          };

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

    renderAssist(data.assist_suggestion || null, "artisan");   // a suggestion only: shown next to the rules' own reading below
    if (data.floor_saved) loadShopProfile(); // keep the My Shop floor list in step with what was just said
    if (data.needs_clarification && data.floor_saved) {
      // "650 se kam nahi": a floor was stored, no quote was drafted. Say what was saved, in the artisan's language.
      state.editMode = false;
      const stillVerifying = !els.draftCard.classList.contains("hidden") && !els.verifyGate.classList.contains("hidden");
      setPhase(stillVerifying ? "VERIFYING" : "IDLE", `✅ ${data.floor_saved.english}`);
      speakLocal(data.floor_saved.spoken);
      return;
    }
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
    if (data.deal_id) {
      state.currentDealId = data.deal_id;
      saveActiveDealId(data.deal_id);
      const ent = data.entities || {};
      const titleParts = [];
      if (ent.product && ent.product !== "handcrafted order") titleParts.push(ent.product);
      if (ent.quantity) titleParts.push(ent.quantity);
      if (ent.formatted_total || ent.price) titleParts.push(ent.formatted_total || ent.price);
      updateActiveDealBadge(titleParts.join(" • ") || state.currentDealTitle);
    }
    state.currentEnglish = data.english_draft;
    state.currentReadback = readback;
    state.readbackLang = data.lang || state.lang;
    state.currentEntities = data.entities;
    state.currentOrderTotal = data.order_total || null;
    state.currentVerification = pickVerification(data);
    state.currentPriceCheck = data.price_check || null;
    state.confirmChoices = Array.isArray(data.confirm_choices) ? data.confirm_choices : [];
    state.priceSanityConfirmed = !(data.price_check && data.price_check.status === "unusual");
    state.verifiedAt = null;

    recordArtisanTurn({
      spoken: transcript,
      english: data.english_draft,
      confirmed: false,
      isEdit: wasEdit,
    });

    renderDraft(data);
    loadHistory();
    loadDeals();

    if (data.verification && data.verification.verified === false) {
      const warnSpeech = data.verification.spoken_warning || readback;
      setPhase("IDLE", `✗ ${data.verification.summary || "Terms do not match — say it again."}`);
      speakLocal(warnSpeech);
    } else if (THREAD_ID !== null && !(data.entities && data.entities.price)) {
      const msg = (LANGS[state.lang] && LANGS[state.lang].noPriceQuote) || "No price detected — quote cannot be sent yet. Please say the price.";
      if (els.warningBanner) {
        els.warningBanner.textContent = "⚠️ No price/quotation given yet — quote cannot be sent. Speak or type the price.";
        els.warningBanner.classList.remove("hidden");
      }
      setPhase("IDLE", "⚠️ No price detected — say or type the price before sending.");
      speakLocal(msg);
    } else if (state.confirmChoices.length > 0) {
      const first = state.confirmChoices[0];
      const q = first.spoken_question;
      const saved = data.floor_saved ? `✅ ${data.floor_saved.english} ` : "";
      setPhase("VERIFYING", `${saved}${choicePhaseText(first)}`);
      speakLocal(q);
    } else if (data.price_check && data.price_check.status === "unusual") {
      const qSpeech = data.price_check.spoken_question || readback;
      setPhase("VERIFYING", "⚠️ Unusual price vs your past deals. Confirm price before unlocking.");
      speakLocal(qSpeech);
    } else {
      setPhase("VERIFYING", data.floor_saved ? `✅ ${data.floor_saved.english}` : "Reading back the details in your language for confirmation...");
      speakLocal(data.floor_saved ? `${data.floor_saved.spoken} ${readback}` : readback);
    }
  } catch {
    setPhase("IDLE", "Error reaching backend. Check that server is running.");
  }
}

function escapeHtml(str) {
  return str.replace(/[&<>"']/g, (m) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[m]));
}

// ---------------------------------------------------------------------------------------------
// Reply language: the language the BUYER reads. "Same as buyer" is the default.
// ---------------------------------------------------------------------------------------------
const BUYER_LANG_LABELS = {
  en: "English", "hi-deva": "हिंदी", "hi-latn": "Hinglish", mr: "मराठी", gu: "ગુજરાતી",
  ta: "தமிழ்", te: "తెలుగు", bn: "বাংলা", kn: "ಕನ್ನಡ", ml: "മലയാളം", other: "an unreadable script",
};
const REPLY_LANG_NAMES = { en: "English", hi: "Hindi", mr: "Marathi", gu: "Gujarati", kn: "Kannada" };
const REPLY_CODES = ["en", "hi", "mr", "gu", "kn"];

function initReplyLang() {
  let saved = "buyer";
  try { saved = localStorage.getItem("vyaparReplyLang") || "buyer"; } catch {}
  state.replyLang = ["buyer", ...REPLY_CODES].includes(saved) ? saved : "buyer";
  const sel = document.getElementById("replyLangSelect");
  if (sel) sel.value = state.replyLang;
  updateReplyLangNote(null);
}

// Mirrors app/reply.py resolve_reply_lang so the note is right before any draft exists.
function previewReplyLang() {
  const req = state.replyLang;
  if (req !== "buyer") return { code: req, note: "" };
  const ctx = state.activeBuyerContext || {};
  if (!ctx.buyer_lang_code || ctx.buyer_lang_code === "en") return { code: "en", note: "" };
  if (ctx.buyer_lang === "hi-latn") return { code: "en", note: "The buyer writes Roman-script Hindi, so the reply is in English." };
  if (REPLY_CODES.includes(ctx.buyer_lang_code)) return { code: ctx.buyer_lang_code, note: "" };
  return { code: "en", note: `The buyer wrote in ${BUYER_LANG_LABELS[ctx.buyer_lang] || "another language"}; no reply template yet, so the reply is in English.` };
}

function updateReplyLangNote(serverNote) {
  const note = document.getElementById("replyLangNote");
  if (!note) return;
  const p = previewReplyLang();
  const text = serverNote !== null && serverNote !== undefined ? serverNote : p.note;
  const who = state.activeBuyerContext && state.activeBuyerContext.buyer_lang
    ? `Buyer writes ${BUYER_LANG_LABELS[state.activeBuyerContext.buyer_lang] || state.activeBuyerContext.buyer_lang}. ` : "";
  note.textContent = state.replyLang === "buyer" ? `${who}Reply will be in ${REPLY_LANG_NAMES[p.code]}. ${text}`.trim() : text;
}

function renderBuyerLanguage(data) {
  const chip = document.getElementById("buyerLangChip");
  const warn = document.getElementById("buyerWarnings");
  if (chip) {
    const label = BUYER_LANG_LABELS[data.buyer_lang];
    chip.textContent = label ? `Buyer wrote: ${label}` : "";
    chip.classList.toggle("hidden", !label);
  }
  if (warn) {
    const items = Array.isArray(data.buyer_warnings) ? data.buyer_warnings : [];
    warn.textContent = items.length ? `⚠️ ${items.join(" ")}` : "";
    warn.classList.toggle("hidden", !items.length);
  }
  updateReplyLangNote(null);
}

// A failed check in EITHER the English copy or the buyer-language reply keeps the send gate locked.
function pickVerification(data) {
  const english = data.verification || null;
  state.englishVerification = english;
  const reply = data.verification_reply || null;
  if (reply && reply.verified === false && !(english && english.verified === false)) {
    return { ...reply, summary: `Reply in ${REPLY_LANG_NAMES[data.reply_lang] || "buyer's language"}: ${reply.summary}` };
  }
  return english;
}

function highlightInto(el, text, terms) {
  let html = escapeHtml(text || "");
  (terms || []).forEach((term) => {
    const esc = escapeHtml(term).replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    html = html.replace(new RegExp(esc, "gi"), (m) => `<span class="highlight">${m}</span>`);
  });
  el.innerHTML = html;
}

function renderReplyDraft(data) {
  const wrap = document.getElementById("replyDraftWrap");
  const box = document.getElementById("replyDraft");
  if (!wrap || !box) return;
  const code = data.reply_lang || "en";
  state.replyLangResolved = code;
  updateReplyLangNote(data.reply_lang_note || (state.replyLang === "buyer" ? null : ""));
  if (code === "en" || !data.reply_draft) {
    wrap.classList.add("hidden");
    return;
  }
  document.getElementById("replyDraftTitle").textContent = `Reply to buyer (${REPLY_LANG_NAMES[code]}), this is what WhatsApp sends`;
  highlightInto(box, data.reply_draft, data.reply_highlights);
  wrap.classList.remove("hidden");
}

function getReplyText() {
  const wrap = document.getElementById("replyDraftWrap");
  const box = document.getElementById("replyDraft");
  if (wrap && box && !wrap.classList.contains("hidden")) {
    const edited = box.innerText.trim();
    if (edited) return edited;
  }
  return getEnglishText();
}

async function onReplyLangChange(value) {
  state.replyLang = value;
  try { localStorage.setItem("vyaparReplyLang", value); } catch {}
  updateReplyLangNote(null);
  const draftVisible = !els.draftCard.classList.contains("hidden");
  if (!draftVisible || !state.currentEntities) return;
  try {
    const res = await fetch("/api/reply", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Device-Id": state.deviceId },
      body: JSON.stringify({ entities: state.currentEntities, lang: state.lang, reply_lang: value }),
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    renderReplyDraft(data);
    state.currentVerification = pickVerification({ verification: state.englishVerification, verification_reply: data.verification_reply, reply_lang: data.reply_lang });
    renderVerificationBox(state.currentVerification);
    updateSendGateState();
  } catch {
    updateReplyLangNote("Could not change the reply language. Check that the backend is running.");
  }
}

function getEnglishText() {
  const edited = els.englishDraft.innerText.trim();
  return edited || state.currentEnglish;
}

function updateSendGateState() {
  if (!els.confirmBtn) return;
  const termsBad = Boolean(state.currentVerification && state.currentVerification.verified === false);
  const priceBlocked = Boolean(
    state.currentPriceCheck &&
    state.currentPriceCheck.status === "unusual" &&
    !state.priceSanityConfirmed
  );
  const choicePending = Boolean(state.confirmChoices && state.confirmChoices.length > 0);
  const noThreadQuotePrice = Boolean(THREAD_ID !== null && !(state.currentEntities && state.currentEntities.price));
  els.confirmBtn.disabled = termsBad || priceBlocked || choicePending || noThreadQuotePrice;
}

function renderConfirmChoiceCard(choices) {
  if (!els.confirmChoiceCard) return;
  const list = Array.isArray(choices) ? choices : [];
  if (!list.length) {
    els.confirmChoiceCard.classList.add("hidden");
    return;
  }
  const c = list[0];
  const isFloor = c.kind === "floor_guard" && Array.isArray(c.options) && c.options.length === 2;
  const isSanity = c.kind === "sanity" && Array.isArray(c.options) && c.options.length === 2;
  const isBasis = (c.kind === "price_basis" || isFloor || isSanity) && Array.isArray(c.options) && c.options.length === 2; // two labelled answers
  els.confirmChoiceCard.classList.remove("hidden");
  els.confirmChoiceCard.classList.toggle("is-basis", isBasis);
  els.confirmChoiceCard.classList.toggle("is-floor", isFloor);
  const title = document.getElementById("confirmChoiceTitle");
  if (title) {
    title.textContent = isFloor
      ? "⚠️ Below your floor price (Tap or Speak)"
      : isSanity && c.sanity_kind === "buyer_second_opinion" ? "🤖 Second check read the BUYER differently: reply locked (Tap or Speak)"
      : isSanity && c.sanity_kind === "second_opinion" ? "🤖 Second check read it differently (Tap or Speak)"
      : isSanity && c.sanity_kind === "unused_number" ? "🔢 You said a number the quote does not use (Tap or Speak)"
      : isSanity ? "🧮 Check the numbers (Tap or Speak)"
      : isBasis ? "💰 Per piece, or total? (Tap or Speak)" : "🔢 Confirm Number (Tap or Speak)";
  }
  if (els.confirmChoiceQuestion) els.confirmChoiceQuestion.textContent = c.spoken_question || "";
  const hint = document.getElementById("confirmChoiceHint");
  if (hint) {
    hint.textContent = isBasis ? c.question_en || "" : "";
    hint.classList.toggle("hidden", !isBasis || !c.question_en);
  }
  const fill = (btn, opt, numeric) => {
    if (!btn) return;
    btn.dataset.term = c.term;
    if (isBasis) {
      btn.textContent = opt.label;
      btn.title = opt.label_en || "";
      btn.dataset.option = opt.value;
      btn.dataset.val = "";
    } else {
      btn.textContent = String(numeric);
      btn.title = "";
      btn.dataset.option = "";
      btn.dataset.val = String(numeric);
    }
  };
  fill(els.choiceOptABtn, isBasis ? c.options[0] : null, c.heard_value);
  fill(els.choiceOptBBtn, isBasis ? c.options[1] : null, c.twin_value);
}

// "per piece" / "total" answered by voice (hi / hinglish / mr / gu / en), mirrors app/basis.py
const SPOKEN_UNIT_RE = /per\s*piece|\beach\b|per\s*unit|\bper\b|प्रति|हर\s*(?:एक|पीस|साड़ी|नग)?|प्रत्येक|एक\s*(?:पीस|साड़ी|नग)|पीस\s*का|नग|દરેક|પ્રતિ|એક\s*પીસ|દીઠ|\bprati\b|\bhar\b|\bek\s*piece\b/i;
const SPOKEN_TOTAL_RE = /\btotal\b|all\s*together|altogether|in\s*(?:all|total)|\bwhole\b|\blot\b|टोटल|कुल|सब\s*मिलाकर|मिलाकर|सबका|पूरा|पूरे|एकूण|मिळून|सगळे|કુલ|ટોટલ|મળીને|બધું|\bkul\b|\bsabka\b|\bekun\b/i;
// "What is 2500?": "quantity" / "price" / "ignore it" (or yes = the offered reading), in hi / hinglish / mr / gu / en
function spokenUnusedNumberAnswer(spoken, choice) {
  const t = spoken || "";
  if (/ignore|chhod|chod|छोड़|छोड|सोडा|સોડ|છોડ|rehne do|रहने दो/i.test(t)) return "ignore";
  if (/quantity|qty|matra|मात्रा|गिनती|नग|पीस|piece|જથ્થો|sankhya|संख्या/i.test(t)) return "as_quantity";
  if (/price|rate|daam|dam\b|bhav|दाम|रेट|भाव|कीमत|किंमत|ભાવ|rupay|रुपय/i.test(t)) return "as_price";
  return spokenYesNo(t) === "yes" ? ((choice.options || [])[0] || {}).value || null : null;
}
function spokenBasisChoice(spoken) {
  const unit = SPOKEN_UNIT_RE.test(spoken || "");
  const total = SPOKEN_TOTAL_RE.test(spoken || "");
  if (unit && !total) return "unit";
  if (total && !unit) return "total";
  return null;
}

async function resolveForcedChoice(term, chosenValue, chosenOption = null) {
  if (!state.currentEntities) return;
  setPhase("PROCESSING", term === "price_basis" || term === "floor_guard" || term === "sanity" ? "Saving your answer..." : `Updating ${term} to ${chosenValue}...`);
  try {
    const res = await fetch("/api/resolve-choice", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Device-Id": state.deviceId,
      },
      body: JSON.stringify({
        draft_id: state.currentDraftId,
        entities: state.currentEntities,
        chosen_term: term,
        chosen_value: Number(chosenValue) || 0,
        chosen_option: chosenOption || null,
        lang: state.lang,
        reply_lang: state.replyLang,
        deal_id: state.currentDealId,
        careful_mode: state.carefulMode,
      }),
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    const readback = data.local_readback || data.hindi_readback;
    state.currentDraftId = data.draft_id;
    state.currentEnglish = data.english_draft;
    state.currentReadback = readback;
    state.readbackLang = data.lang || state.lang;
    state.currentEntities = data.entities;
    state.currentOrderTotal = data.order_total || null;
    state.currentVerification = pickVerification(data);
    state.currentPriceCheck = data.price_check || null;
    state.confirmChoices = Array.isArray(data.confirm_choices) ? data.confirm_choices : [];
    state.priceSanityConfirmed = !(data.price_check && data.price_check.status === "unusual");

    renderDraft(data);
    loadHistory();
    loadDeals();
    if (state.confirmChoices.length > 0) {
      const next = state.confirmChoices[0];
      setPhase("VERIFYING", choicePhaseText(next));
      speakLocal(next.spoken_question);
    } else if (data.price_check && data.price_check.status === "unusual") {
      setPhase("VERIFYING", "⚠️ Unusual price vs your past deals. Confirm price before unlocking.");
      speakLocal(data.price_check.spoken_question || readback);
    } else {
      setPhase("VERIFYING", "Choice saved. Reading back updated details for confirmation...");
      speakLocal(readback);
    }
  } catch {
    setPhase("VERIFYING", "Could not update choice. Tap the answer again.");
  }
}

function acknowledgeUnusualPrice() {
  state.priceSanityConfirmed = true;
  if (els.priceCheckCard) els.priceCheckCard.classList.add("is-acked");
  if (els.priceAckBtn) {
    els.priceAckBtn.disabled = true;
    els.priceAckBtn.textContent = "✓ Unusual Price Confirmed";
  }
  updateSendGateState();
  setPhase("VERIFYING", "Price confirmed. Now tap Confirm (or say 'Haan, theek hai') to unlock sending.");
  if (state.currentReadback) speakLocal(state.currentReadback);
}

function renderPriceCheckCard(priceCheck) {
  if (!els.priceCheckCard) return;
  if (!priceCheck || priceCheck.status !== "unusual") {
    els.priceCheckCard.classList.add("hidden");
    els.priceCheckCard.classList.remove("is-acked");
    return;
  }
  els.priceCheckCard.classList.remove("hidden", "is-acked");
  if (els.priceCheckReason) els.priceCheckReason.textContent = priceCheck.reason || "";
  if (els.priceCheckLocal) els.priceCheckLocal.textContent = priceCheck.spoken_question || "";
  if (els.priceAckBtn) {
    els.priceAckBtn.disabled = state.priceSanityConfirmed;
    els.priceAckBtn.textContent = state.priceSanityConfirmed
      ? "✓ Unusual Price Confirmed"
      : "✅ Yes, This Price Is Right";
  }
}

function renderVerificationBox(verification) {
  if (!els.verificationBox || !els.verifyBadge || !els.verifyTableBody) return;
  if (!verification || !Array.isArray(verification.checks) || verification.checks.length === 0) {
    els.verificationBox.classList.add("hidden");
    els.verificationBox.classList.remove("is-ok", "is-fail");
    updateSendGateState();
    return;
  }

  const ok = verification.verified !== false;
  els.verificationBox.classList.remove("hidden", "is-ok", "is-fail");
  els.verificationBox.classList.add(ok ? "is-ok" : "is-fail");
  els.verifyBadge.textContent = ok
    ? `✓ ${verification.matched_count} of ${verification.total_checks} terms match${verification.second_opinion === "agrees" ? " · 🤖 Second check (Gemini) agrees" : ""}`
    : `✗ ${verification.summary || "Terms do not match — say it again"}`;

  if (els.verifyDetails) {
    els.verifyDetails.open = !ok;
  }

  els.verifyTableBody.innerHTML = "";
  verification.checks.forEach((chk) => {
    const tr = document.createElement("tr");
    if (!chk.match) tr.className = "verify-row-fail";
    [chk.label, chk.spoken, chk.draft, chk.readback, chk.match ? "✓" : "✗"].forEach((val) => {
      const td = document.createElement("td");
      td.textContent = val == null ? "—" : String(val);
      tr.appendChild(td);
    });
    els.verifyTableBody.appendChild(tr);
  });

  updateSendGateState();
}

// How the artisan's lead time measures up against the BUYER's deadline.
function renderDeliveryCheck(check) {
  const box = document.getElementById("deliveryCheck");
  if (!box) return;
  box.classList.remove("is-ok", "is-late", "is-open");
  if (!check || !["fits", "late", "unknown"].includes(check.status)) {
    box.classList.add("hidden");
    return;
  }
  if (check.status === "fits") {
    const spare = check.slack_days > 0 ? `, ${check.slack_days} day${check.slack_days === 1 ? "" : "s"} to spare` : "";
    box.textContent = `✅ Meets the buyer's deadline (${check.need_label})${spare}`;
    box.classList.add("is-ok");
  } else if (check.status === "late") {
    box.textContent = `⛔ ${check.late_days} day${check.late_days === 1 ? "" : "s"} after the buyer's deadline (${check.need_label}) — ready around ${check.ready_label}`;
    box.classList.add("is-late");
  } else {
    box.textContent = `⏱ Buyer needs it by ${check.need_label}. Say your lead time so it can be checked.`;
    box.classList.add("is-open");
  }
  box.classList.remove("hidden");
}

function renderDraft(data) {
  document.body.classList.remove("thread-quote-sent");
  if (THREAD_ID !== null && document.body.classList.contains("thread-mode")) {
    const bannerBox = document.getElementById("threadBanner");
    if (bannerBox && bannerBox.classList.contains("is-ok")) {
      threadBanner("Review the updated quote below, then tap ✅ Haan, Theek Hai (Confirm & Send).");
    }
  }
  els.draftCard.classList.remove("hidden");
  els.verifyGate.classList.remove("hidden");
  els.sendActions.classList.add("hidden");

  renderVerificationBox(pickVerification(data));
  renderConfirmChoiceCard(data.confirm_choices || []);
  renderPriceCheckCard(data.price_check || null);
  updateSendGateState();

  renderDeliveryCheck((data.entities && data.entities.delivery_check) || null);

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
  renderReplyDraft(data);
  els.hindiReadback.textContent = data.local_readback || data.hindi_readback;

  const notes = data.glossary_applied || [];
  if (notes.length) {
    els.glossaryBadge.textContent = `Trade Glossary: ${notes.join(" • ")}`;
    els.glossaryBadge.classList.remove("hidden");
  } else {
    els.glossaryBadge.classList.add("hidden");
  }

  if (els.orderTotalPill) {
    const tot = data.order_total;
    if (tot && tot.formatted_total) {
      els.orderTotalPill.textContent =
        tot.gst_percent > 0
          ? `Order Total: ${tot.formatted_total} (incl. ${tot.gst_percent}% GST)`
          : `Order Total: ${tot.formatted_total}`;
      els.orderTotalPill.classList.remove("hidden");
    } else {
      els.orderTotalPill.classList.add("hidden");
    }
  }

  renderQuoteTiles(data);
  state.currentIsQuestion = Boolean(data.is_question || (data.entities && data.entities.is_question));
  const askQuestionLabels = {
    hi: "💬 खरीदार से सवाल पूछें (अंतिम भाव नहीं)",
    mr: "💬 खरेदीदाराला प्रश्न विचारा (कोटेशन नाही)",
    hr: "💬 खरीदार तै सवाल पूछो (भाव कोनी)",
    gu: "💬 ખરીદનારને પ્રશ્ન પૂછો (ભાવ નથી)",
    kn: "💬 ಖರೀದಿದಾರರನ್ನು ಪ್ರಶ್ನೆ ಕೇಳಿ (ಬೆಲೆಯಲ್ಲ)",
    en: "💬 Send Question to Buyer (Not a Quote)",
  };
  if (state.currentIsQuestion) {
    if (els.confirmBtn) els.confirmBtn.textContent = askQuestionLabels[state.lang] || askQuestionLabels.en;
    if (IN_DEMO && THREAD_ID !== null && window.parent !== window) {
      const qText = (data.entities && data.entities.question_text) || state.currentTranscript || "";
      if (qText) {
        window.parent.postMessage({ type: "prefill_question", thread_id: THREAD_ID, text: qText }, window.location.origin);
      }
    }
  } else {
    applyThreadDeskLabels();
    applyDeskLanguage(state.lang);
  }
  if (document.body.classList.contains("embedded")) {
    requestAnimationFrame(() => {
      try { els.draftCard.scrollIntoView({ behavior: "smooth", block: "start" }); } catch {}
    });
  }
}

function _currentConfirmEngineLabel() {
  return state.inputMode === "type" ? "Typed text" : "Browser Web Speech";
}

async function confirmDraft(spokenConfirmation = "") {
  if (state.currentIsQuestion) {
    const qText = (state.currentEntities && state.currentEntities.question_text) || state.currentTranscript || getEnglishText();
    if (THREAD_ID !== null && qText) {
      try {
        const res = await fetch(`/api/threads/${THREAD_ID}/ask-buyer`, {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-Device-Id": state.deviceId },
          body: JSON.stringify({ text: qText }),
        });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        if (window.parent && window.parent !== window) {
          window.parent.postMessage({ type: "question_sent", thread_id: THREAD_ID, text: qText }, window.location.origin);
        }
        state.currentIsQuestion = false;
        els.verifyGate.classList.add("hidden");
        els.draftCard.classList.add("hidden");
        setPhase("IDLE", "💬 Question sent to the buyer (final quote card unchanged).");
        const sentVoice = {
          hi: "सवाल खरीदार को भेज दिया गया है।",
          mr: "प्रश्न खरेदीदाराला पाठवला आहे.",
          hr: "सवाल खरीदार नै भेज दिया सै।",
          gu: "પ્રશ્ન ખરીદનારને મોકલી દીધો છે.",
          kn: "ಪ್ರಶ್ನೆಯನ್ನು ಖರೀದಿದಾರರಿಗೆ ಕಳುಹಿಸಲಾಗಿದೆ.",
          en: "Question sent to the buyer.",
        }[state.lang] || "Question sent to the buyer.";
        speakLocal(sentVoice);
        return;
      } catch (e) {}
    }
    try { await navigator.clipboard.writeText(qText); } catch {}
    setPhase("IDLE", "💬 Question copied! Send it to the buyer before confirming a final quote.");
    return;
  }
  if (THREAD_ID !== null && !(state.currentEntities && state.currentEntities.price)) {
    const msg = (LANGS[state.lang] && LANGS[state.lang].noPriceQuote) || "No price detected — quote cannot be sent yet.";
    setPhase("IDLE", "⚠️ No price/quotation detected — cannot send yet. Speak or type the price.");
    speakLocal(msg);
    return;
  }
  if (state.confirmChoices && state.confirmChoices.length > 0) {
    const c = state.confirmChoices[0];
    setPhase("VERIFYING", `${c.kind === "price_basis" ? "💰 Answer first" : c.kind === "floor_guard" ? "⚠️ Answer first" : c.kind === "sanity" ? "🧮 Check the numbers first" : "🔢 Confirm number first"}: ${c.question_en || c.spoken_question}`);
    speakLocal(c.spoken_question);
    return;
  }
  if (state.currentVerification && state.currentVerification.verified === false) {
    setPhase("IDLE", `✗ ${state.currentVerification.summary || "Terms do not match — say it again."}`);
    if (state.currentVerification.spoken_warning) {
      speakLocal(state.currentVerification.spoken_warning);
    }
    return;
  }
  if (state.currentPriceCheck && state.currentPriceCheck.status === "unusual" && !state.priceSanityConfirmed) {
    setPhase("VERIFYING", "⚠️ Confirm the unusual price first before unlocking sending.");
    if (state.currentPriceCheck.spoken_question) {
      speakLocal(state.currentPriceCheck.spoken_question);
    }
    return;
  }
  if (state.currentDraftId) {
    const confirmRes = await fetch("/api/confirm", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Device-Id": state.deviceId,
      },
      body: JSON.stringify({
        draft_id: state.currentDraftId,
        deal_id: state.currentDealId,
        confirmation_transcript: spokenConfirmation || els.heardText?.textContent?.replace(/^"|"$/g, "") || "Confirmed",
        engine_used: _currentConfirmEngineLabel(),
      }),
    });
    if (confirmRes.status === 409) {
      // The server's own guard: the price is under the artisan's floor and "sell anyway" was never said.
      setPhase("VERIFYING", "⚠️ This price is below your floor price. Say or tap 'sell anyway', or change the price.");
      return;
    }
  }

  state.verifiedAt = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  els.verifyGate.classList.add("hidden");
  els.sendActions.classList.remove("hidden");
  const finalEnglish = getEnglishText();
  els.whatsappBtn.href = `https://wa.me/?text=${encodeURIComponent(getReplyText())}`; // buyer's language

  markLatestArtisanTurnConfirmed(finalEnglish);
  if (window.parent && window.parent !== window) {
    try {
      window.parent.postMessage(
        {
          type: "artisan_reply",
          text: finalEnglish,
          terms: state.currentEntities,
          draft_id: state.currentDraftId,
          deal_id: state.currentDealId,
          order_total: state.currentOrderTotal,
          device_id: state.deviceId,
        },
        window.location.origin
      );
    } catch {}
  }
  if (THREAD_ID !== null) {
    const sent = await submitThreadQuote();
    if (sent) {
      setPhase("CONFIRMED", "✅ Confirmed & sent to the buyer.");
      speakLocal(LANGS[state.lang].thanksThread || LANGS[state.lang].thanks);
    }
  } else {
    setPhase("CONFIRMED", "Verified! Message is ready to copy, WhatsApp, or export as PDF Quote Sheet.");
    speakLocal(LANGS[state.lang].thanks);
  }
  showTip();
  loadHistory();
  loadDeals();
}

// Formal B2B Quote Sheet / PDF Modal
function openQuoteSheet() {
  if (!els.quoteModal || !els.qsTableBody) return;
  const e = state.currentEntities || {};
  const p = state.shopProfile || {};
  const tot = state.currentOrderTotal;

  const shopParts = [];
  if (p.shop_name) shopParts.push(p.shop_name);
  if (p.city) shopParts.push(p.city);
  if (p.owner_name) shopParts.push(`Prop. ${p.owner_name}`);
  if (Array.isArray(p.declared_labels) && p.declared_labels.length) shopParts.push(`IDs: ${p.declared_labels.join(", ")}`);
  els.qsShopLine.textContent = shopParts.length ? shopParts.join(" • ") : "Vyapar-Voice Verified Artisan Quotation";
  els.qsNumber.textContent = `Quote #VV-${state.currentDraftId || "DRAFT"}`;
  els.qsDate.textContent = new Date().toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" });

  const itemTitle = e.product && e.product !== "handcrafted order"
    ? e.product.replace(/\b\w/g, (c) => c.toUpperCase())
    : "Handcrafted Order";
  const specsText = Array.isArray(e.specs) && e.specs.length ? ` (${e.specs.join(", ")})` : "";
  const totalCell = tot ? tot.formatted_total : (e.price || "To be finalized");

  els.qsTableBody.innerHTML = "";
  const tr = document.createElement("tr");
  [
    `${itemTitle}${specsText}`,
    e.quantity || "—",
    e.price || "—",
    totalCell,
  ].forEach((val) => {
    const td = document.createElement("td");
    td.textContent = val;
    tr.appendChild(td);
  });
  els.qsTableBody.appendChild(tr);

  const notes = [];
  if (e.timeline) notes.push(`Estimated Lead Time: ${e.timeline}`);
  if (tot && tot.gst_percent > 0) notes.push(`Subtotal: ${tot.formatted_subtotal} + GST (${tot.gst_percent}%): ${tot.formatted_total}`);
  if (p.upi_id) notes.push(`UPI Payment ID: ${p.upi_id}`);
  if (p.gstin) notes.push(`GSTIN: ${p.gstin}`);
  els.qsFooterNotes.innerHTML = "";
  notes.forEach((n) => {
    const div = document.createElement("div");
    div.textContent = n;
    els.qsFooterNotes.appendChild(div);
  });

  const langTag = LANG_TAGS[state.readbackLang || state.lang] || "HI";
  els.qsStamp.textContent = `✅ VOICE-VERIFIED (${langTag})${state.verifiedAt ? ` AT ${state.verifiedAt}` : ""}`;
  els.quoteModal.classList.remove("hidden");
}

if (els.quoteSheetBtn) els.quoteSheetBtn.addEventListener("click", openQuoteSheet);
if (els.closeQuoteModalBtn) els.closeQuoteModalBtn.addEventListener("click", () => els.quoteModal.classList.add("hidden"));
if (els.printQuoteBtn) els.printQuoteBtn.addEventListener("click", () => window.print());

const DESK_UI = {
  en: {
    workLink: "📋 My Work",
    tabNegotiate: "🎙 Negotiate",
    tabDeals: "📋 Saved Deals",
    tabShop: "🏪 My Shop",
    buyerCardLabel: "📩 Read / Listen to New Buyer Message",
    listenBuyer: "🔊 Listen in Own Language",
    listenThread: "🔊 Listen",
    threadHeading: "💬 Conversation Log",
    micIdle: "Tap to Speak (Bolein)",
    confirmBtn: "✓ Haan, Theek Hai (Confirm)",
    voiceEditBtn: "✎ Speak Changes",
  },
  hi: {
    workLink: "📋 मेरा काम",
    tabNegotiate: "🎙 मोल-भाव",
    tabDeals: "📋 सहेजे गए सौदे",
    tabShop: "🏪 मेरी दुकान",
    buyerCardLabel: "📩 खरीदार का नया संदेश पढ़ें / सुनें",
    listenBuyer: "🔊 खरीदार संदेश सुनें",
    listenThread: "🔊 सुनें",
    threadHeading: "💬 बातचीत का रिकॉर्ड",
    micIdle: "बोलने के लिए दबाएँ",
    confirmBtn: "✓ हाँ, ठीक है (पक्का करें)",
    voiceEditBtn: "✎ बदलाव बोलें",
  },
  mr: {
    workLink: "📋 माझे काम",
    tabNegotiate: "🎙 वाटाघाटी",
    tabDeals: "📋 जतन केलेले व्यवहार",
    tabShop: "🏪 माझे दुकान",
    buyerCardLabel: "📩 खरेदीदाराचा नवीन संदेश वाचा / ऐका",
    listenBuyer: "🔊 खरेदीदार संदेश ऐका",
    listenThread: "🔊 ऐका",
    threadHeading: "💬 संभाषणाची नोंद",
    micIdle: "बोलण्यासाठी दाबा",
    confirmBtn: "✓ हो, बरोबर आहे (नक्की करा)",
    voiceEditBtn: "✎ बदल बोला",
  },
  hr: {
    workLink: "📋 मेरा काम",
    tabNegotiate: "🎙 सौदा / मोल-भाव",
    tabDeals: "📋 सहेजे सौदे",
    tabShop: "🏪 मेरी दुकान",
    buyerCardLabel: "📩 गाहक का नया संदेश पढ़ें / सुणें",
    listenBuyer: "🔊 गाहक संदेश सुणें",
    listenThread: "🔊 सुणें",
    threadHeading: "💬 बातचीत का हिसाब",
    micIdle: "बोलण खातर दबाओ",
    confirmBtn: "✓ हाँ, ठीक सै (पक्का करो)",
    voiceEditBtn: "✎ बदलाव बोलो",
  },
  gu: {
    workLink: "📋 મારું કામ",
    tabNegotiate: "🎙 સોદાબાજી",
    tabDeals: "📋 સાચવેલા સોદા",
    tabShop: "🏪 મારી દુકાન",
    buyerCardLabel: "📩 ખરીદનારનો નવો સંદેશ વાંચો / સાંભળો",
    listenBuyer: "🔊 ખરીદનાર સંદેશ સાંભળો",
    listenThread: "🔊 સાંભળો",
    threadHeading: "💬 વાતચીતની નોંધ",
    micIdle: "બોલવા માટે દબાવો",
    confirmBtn: "✓ હા, બરાબર છે (પાકું કરો)",
    voiceEditBtn: "✎ ફેરફાર બોલો",
  },
};

function applyDeskLanguage(lang = state.lang) {
  if (document.body.classList.contains("thread-mode") || document.body.classList.contains("embedded")) return;
  const copy = DESK_UI[lang] || DESK_UI.en;
  const setText = (selector, text) => {
    const el = document.querySelector(selector);
    if (el && text) el.textContent = text;
  };
  setText("#workLink", copy.workLink);
  setText('.app-tab[data-tab="negotiate"]', copy.tabNegotiate);
  setText('.app-tab[data-tab="deals"]', copy.tabDeals);
  setText('.app-tab[data-tab="shop"]', copy.tabShop);
  setText("#tab-negotiate .buyer-card .card-label", copy.buyerCardLabel);
  setText("#listenThreadBuyerBtn", copy.listenThread);
  setText("#threadHeading", copy.threadHeading);
  setText("#confirmBtn", copy.confirmBtn);
  setText("#voiceEditBtn", copy.voiceEditBtn);
  if (els.listenBuyerBtn && !els.listenBuyerBtn.disabled) {
    els.listenBuyerBtn.textContent = copy.listenBuyer;
  }
  if (els.micLabel && state.phase === "IDLE") {
    els.micLabel.textContent = copy.micIdle;
  }
}

// 7a. Language switcher
async function setLang(lang, { rerender = true } = {}) {
  if (!LANGS[lang]) return;
  const changed = lang !== state.lang;
  state.lang = lang;
  try { localStorage.setItem("vyaparLang", lang); } catch {}
  applySetupLanguage();
  applyAssistLanguage();
  applyThreadDeskLabels();
  applyDeskLanguage(lang);

  els.langPills.forEach((pill) => {
    const active = pill.dataset.lang === lang;
    pill.classList.toggle("active", active);
    pill.setAttribute("aria-checked", String(active));
  });
  if (els.typeInput) {
    els.typeInput.setAttribute("lang", lang === "hr" ? "hi" : lang);
  }
const BETA_LANGS = new Set(["ta", "te", "bn", "kn", "ml"]);
const cfg = LANGS[lang];
  els.replayAudioBtn.textContent = cfg.replay;
  els.readbackTitle.textContent = BETA_LANGS.has(lang)
    ? `${cfg.readbackTitle.replace(/:$/, "")} — templates pending native review:`
    : cfg.readbackTitle;
  const moreDetails = document.getElementById("moreLangsDetails");
  if (moreDetails && BETA_LANGS.has(lang)) moreDetails.open = true;
  if (state.phase === "VERIFYING") els.micLabel.textContent = cfg.sayConfirm;
  if (state.phase === "IDLE") els.statusText.textContent = cfg.ready;

  if (!changed || !rerender) return;

  if (state.phase === "LISTENING" && state.abortListeningFn) {
    state.abortListeningFn();
    setPhase("IDLE", cfg.ready);
  } else if (state.phase === "LISTENING" && state.recognition) {
    state.recognition.stop();
  }

  const draftVisible = !els.draftCard.classList.contains("hidden");
  if (draftVisible && state.currentEntities) {
    try {
      const res = await fetch("/api/readback", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-Device-Id": state.deviceId,
        },
        body: JSON.stringify({ entities: state.currentEntities, lang }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      state.currentReadback = data.local_readback;
      state.readbackLang = data.lang;
      els.hindiReadback.textContent = data.local_readback;
      if (!els.verifyGate.classList.contains("hidden")) {
        els.statusText.textContent = "Reading back the details in your language for confirmation...";
        speakLocal(data.local_readback);
      }
    } catch {}
  }
  const buyerVisible = els.buyerTranslationBox && !els.buyerTranslationBox.classList.contains("hidden");
  const buyerMsg = els.buyerMsgInput ? els.buyerMsgInput.value.trim() : "";
  if (buyerVisible && buyerMsg) {
    const speakBuyer = !(draftVisible && !els.verifyGate.classList.contains("hidden"));
    translateBuyerMessage(buyerMsg, { speak: speakBuyer, isRerender: true });
  }
  if (state.conversationThread.length) {
    renderThread();
  }
}

function setBuyerContext(entities) {
  state.activeBuyerContext = entities || null;
  if (!els.buyerContextPill || !els.buyerContextText) return;
  const parts = [];
  if (entities && entities.product && entities.product !== "handcrafted order") parts.push(entities.product);
  if (entities && entities.quantity) parts.push(entities.quantity);
  if (entities && entities.price) parts.push(entities.price);
  if (entities && entities.buyer_lang && entities.buyer_lang !== "en") {
    parts.push(`writes ${BUYER_LANG_LABELS[entities.buyer_lang] || entities.buyer_lang}`);
  }
  const need = entities && entities.buyer_need;
  if (need) {
    if (need.iso && need.kind === "relative") parts.push(`needs within ${need.text} (by ${need.label})`);
    else if (need.iso) parts.push(`needs by ${need.label}`);
    else if (need.label) parts.push(`needs by ${need.label} (date not given)`);
    if (need.urgent) parts.push("urgent");
  }
  if (parts.length) {
    els.buyerContextText.textContent = `Replying to buyer: ${parts.join(" • ")}`;
    els.buyerContextPill.classList.remove("hidden");
  } else {
    els.buyerContextPill.classList.add("hidden");
  }
  if (typeof updateReplyLangNote === "function") updateReplyLangNote(null); // the note depends on this context
}

function renderThread() {
  if (!els.threadCard || !els.threadList) return;
  const listenBtn = document.getElementById("listenThreadBuyerBtn");
  if (!state.conversationThread.length) {
    els.threadCard.classList.add("hidden");
    els.threadList.innerHTML = "";
    if (listenBtn) listenBtn.classList.add("hidden");
    return;
  }
  els.threadCard.classList.remove("hidden");
  els.threadList.innerHTML = "";
  let latestBuyerAudio = "";
  state.conversationThread.forEach((turn) => {
    const li = document.createElement("li");
    li.className = `thread-turn ${turn.role}`;

    const role = document.createElement("span");
    role.className = "thread-role";
    const localBuyerRole = { hi: "📩 खरीदार", mr: "📩 खरेदीदार", hr: "📩 खरीदार", gu: "📩 ખરીદદાર" }[state.lang] || "📩 Buyer (English)";
    role.textContent =
      turn.role === "buyer"
        ? localBuyerRole
        : turn.confirmed
          ? "✅ Your Reply (Confirmed)"
          : "⏳ Your Reply (Draft)";

    const showLocalFirst = turn.role === "buyer" && state.lang !== "en" && turn.sub && turn.sub !== turn.primary;
    const primary = document.createElement("span");
    primary.className = "thread-primary";
    primary.textContent = showLocalFirst ? turn.sub : turn.primary;

    const sub = document.createElement("span");
    sub.className = "thread-sub";
    sub.textContent = showLocalFirst ? turn.primary : turn.sub;
    if (turn.role === "buyer") latestBuyerAudio = turn.sub || turn.primary || latestBuyerAudio;

    li.append(role, primary, sub);
    els.threadList.appendChild(li);
  });
  if (listenBtn) {
    listenBtn.dataset.speakText = latestBuyerAudio;
    listenBtn.classList.toggle("hidden", !latestBuyerAudio);
  }
}

function recordBuyerTurn(englishMessage, translatedText) {
  const last = state.conversationThread[state.conversationThread.length - 1];
  if (last && last.role === "buyer" && last.primary === englishMessage) {
    last.sub = translatedText;
  } else {
    state.conversationThread.push({ role: "buyer", primary: englishMessage, sub: translatedText });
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

// 6b. Incoming Buyer Message Reader
async function translateBuyerMessage(rawMessage, { speak = true, isRerender = false, assistConfirmed = false } = {}) {
  const message = (rawMessage || "").trim();
  if (!message) {
    els.statusText.textContent = "Paste a buyer's English message or tap a sample inquiry first.";
    return;
  }

  state.lastBuyerMessage = message;
  const prevLabel = els.listenBuyerBtn ? els.listenBuyerBtn.textContent : "";
  if (els.listenBuyerBtn) {
    els.listenBuyerBtn.disabled = true;
    els.listenBuyerBtn.textContent = "⏳ Translating...";
  }

  try {
    const res = await fetch("/api/translate-buyer", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Device-Id": state.deviceId,
      },
      body: JSON.stringify({
        message,
        lang: state.lang,
        deal_id: state.currentDealId,
        ...(THREAD_ID !== null && !SHARE_TOKEN ? { thread_id: THREAD_ID } : {}),
        ...(assistConfirmed ? { assist_confirmed: true } : {}),
      }),
    });
    if (res.status === 429) {
      els.statusText.textContent = "Too many requests in a short time. Please wait a few seconds and try again.";
      return;
    }
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    renderAssist(data.assist_suggestion || null, "buyer");
    if (data.buyer_second_opinion === "differs") {
      els.statusText.textContent = "🤖 A second check read the buyer's numbers differently. Pick a reading: replies stay locked until you do.";
    }

    els.buyerTranslatedText.textContent = data.translated_text || "";
    renderBuyerLanguage(data);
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

    if (data.deal_id) {
      state.currentDealId = data.deal_id;
      saveActiveDealId(data.deal_id);
      const ent = data.buyer_entities || {};
      const titleParts = [];
      if (ent.product && ent.product !== "handcrafted order") titleParts.push(ent.product);
      if (ent.quantity) titleParts.push(ent.quantity);
      if (ent.price) titleParts.push(ent.price);
      updateActiveDealBadge(titleParts.join(" • ") || state.currentDealTitle);
      loadDeals();
    }

    setBuyerContext(data.buyer_entities || null);
    renderRequestTiles(data.buyer_entities || null);
    if (!isRerender) {
      state.editMode = false;
      if (state.phase === "VERIFYING") {
        setPhase("IDLE", "Buyer message translated. Tap the mic to reply.");
      }
    }
    if (!isRerender || state.conversationThread.some((t) => t.role === "buyer" && t.primary === message)) {
      recordBuyerTurn(message, data.translated_text || "");
    }

    if (speak && data.translated_text) speakText(data.translated_text, state.lang);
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
  if (Date.now() < (state.micCooldownUntil || 0)) return;
  stopParentSpeech();
  if (state.phase === "LISTENING" && state.stopListeningFn) {
    state.stopListeningFn();
    return;
  }
  if (state.phase === "LISTENING" && state.recognition) {
    state.recognition.stop();
    return;
  }
  if (state.phase === "VERIFYING") startListening(true);
  else {
    state.editMode = false;
    startListening(false);
  }
});

els.confirmBtn.addEventListener("click", () => confirmDraft("Tap Confirm"));
if (els.priceAckBtn) els.priceAckBtn.addEventListener("click", acknowledgeUnusualPrice);
// The second check read the BUYER differently. Either answer re-reads the buyer (its sentence, or the buyer's own words with the
// model not asked), which clears the pending mark on the deal; then the reply is re-drafted from the artisan's last words.
async function settleBuyerReading(useAssist) {
  const c = (state.confirmChoices || []).find((x) => x.sanity_kind === "buyer_second_opinion") || {};
  const card = state.assistPending && state.assistPending.kind === "buyer" ? state.assistPending.suggestion : null;
  const text = useAssist ? (c.canonical_text || (card && card.canonical_text)) : (c.buyer_message || state.lastBuyerMessage);
  if (!text) return;
  hideAssist();
  setPhase("PROCESSING", useAssist ? "Using the second check's reading of the buyer..." : "Keeping the app's reading of the buyer...");
  if (useAssist && els.buyerMsgInput) els.buyerMsgInput.value = text;
  await translateBuyerMessage(text, { speak: false, isRerender: !useAssist, assistConfirmed: true });
  if (c.sanity_kind && state.lastQuoteTranscript) {
    state.editMode = false;
    processTranscript(state.lastQuoteTranscript);
  } else {
    setPhase("IDLE", "Buyer's reading settled. Tap the mic to reply.");
  }
}
// "Yes, the second check is right": a NEW draft from its words, through the read-back, the 3-way check and every lock
function useSecondOpinion() {
  const c = (state.confirmChoices || [])[0];
  if (!c || !c.canonical_text) return;
  setPhase("PROCESSING", "Using the second check's reading...");
  processTranscript(c.canonical_text, { assistConfirmed: true });
}
function onChoiceButton(btn) {
  const first = (state.confirmChoices || [])[0] || {};
  if (first.sanity_kind === "buyer_second_opinion" && (btn.dataset.option === "use_assist" || btn.dataset.option === "keep_rules")) {
    settleBuyerReading(btn.dataset.option === "use_assist");
    return;
  }
  if (btn.dataset.option === "use_assist") {
    useSecondOpinion();
    return;
  }
  if ((btn.dataset.term === "floor_guard" || btn.dataset.term === "sanity") && btn.dataset.option === "edit") {
    startFloorPriceEdit();
    return;
  }
  resolveForcedChoice(btn.dataset.term, btn.dataset.val, btn.dataset.option);
}
if (els.choiceOptABtn) els.choiceOptABtn.addEventListener("click", () => onChoiceButton(els.choiceOptABtn));
if (els.choiceOptBBtn) els.choiceOptBBtn.addEventListener("click", () => onChoiceButton(els.choiceOptBBtn));
if (els.choiceSpeakBtn) {
  els.choiceSpeakBtn.addEventListener("click", () => startListening(true));
}
if (els.carefulModeToggle) {
  els.carefulModeToggle.checked = state.carefulMode;
  els.carefulModeToggle.addEventListener("change", () => {
    state.carefulMode = Boolean(els.carefulModeToggle.checked);
    try { localStorage.setItem("vyaparCarefulMode", String(state.carefulMode)); } catch {}
    if (!state.carefulMode) {
      // Careful mode only governs the confusable-number twins; "per piece or total?" and the floor guard stay.
      state.confirmChoices = (state.confirmChoices || []).filter((c) => c.kind === "price_basis" || c.kind === "floor_guard" || c.kind === "sanity");
      renderConfirmChoiceCard(state.confirmChoices);
      updateSendGateState();
    }
  });
}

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
  await navigator.clipboard.writeText(getReplyText());
  els.copyBtn.textContent = "✅ Copied!";
  speakLocal(LANGS[state.lang].copied);
  setTimeout(() => { els.copyBtn.textContent = "📋 Copy Reply"; }, 2000);
});

els.newOrderBtn.addEventListener("click", () => {
  state.editMode = false;
  state.currentEntities = null;
  state.currentOrderTotal = null;
  state.currentVerification = null;
  state.currentPriceCheck = null;
  state.confirmChoices = [];
  state.priceSanityConfirmed = true;
  renderConfirmChoiceCard([]);
  setBuyerContext(null);
  els.draftCard.classList.add("hidden");
  els.transcriptCard.classList.add("hidden");
  setPhase("IDLE", "Ready for a new quote.");
});

if (els.clearBuyerCtxBtn) {
  els.clearBuyerCtxBtn.addEventListener("click", () => setBuyerContext(null));
}

if (els.clearThreadBtn) {
  els.clearThreadBtn.addEventListener("click", startNewDealSession);
}
const listenThreadBuyerBtn = document.getElementById("listenThreadBuyerBtn");
if (listenThreadBuyerBtn) {
  listenThreadBuyerBtn.addEventListener("click", () => {
    const txt = listenThreadBuyerBtn.dataset.speakText || "";
    if (txt) speakText(txt, state.lang);
  });
}

els.noiseTestBtn.addEventListener("click", triggerNoiseWarning);

document.querySelectorAll(".chip[data-sample]:not([data-floor-cmd])").forEach((btn) => {
  btn.addEventListener("click", () => {
    state.editMode = false;
    setBuyerContext(null);
    processTranscript(btn.dataset.sample);
  });
});

// Floor guard demo (no mic): say the floor first ("... se kam nahi"), then a quote under it.
document.querySelectorAll(".chip[data-floor-cmd]").forEach((btn) => {
  btn.addEventListener("click", async () => {
    state.editMode = false;
    setBuyerContext(null);
    await processTranscript(btn.dataset.floorCmd);
    await new Promise((resolve) => setTimeout(resolve, 1600));
    await processTranscript(btn.dataset.sample);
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

// `userChosen` is true only when the person taps the Speak / Type switch. Nothing is focused at page load, because a
// focused input scrolls the page (the product used to open about 1,000px down the page).
function setInputMode(mode, userChosen = false) {
  const normalized = mode === "type" ? "type" : "speak";
  const threadMode = document.body.classList.contains("thread-mode");
  state.inputMode = normalized;
  try { localStorage.setItem("vyaparInputModeV2", normalized); } catch {}

  if (els.modePills) {
    els.modePills.forEach((pill) => {
      const active = pill.dataset.inputMode === normalized;
      pill.classList.toggle("active", active);
      pill.setAttribute("aria-checked", String(active));
    });
  }
  if (els.speakModePanel) els.speakModePanel.classList.toggle("hidden", !threadMode && normalized !== "speak");
  if (els.typeModePanel) els.typeModePanel.classList.toggle("hidden", !threadMode && normalized !== "type");
  if (els.callHintBanner && normalized === "speak") els.callHintBanner.classList.add("hidden");

  if (normalized === "type" && !threadMode) {
    if (state.activeCall && state.activeCall.running) endHandsFreeCall();
    if (state.phase === "LISTENING" && state.abortListeningFn) state.abortListeningFn();
    if (userChosen && els.typeInput) {
      try { els.typeInput.focus({ preventScroll: true }); } catch { els.typeInput.focus(); }
    }
  }
}

// 7b. Hands-Free Call Mode (strict half-duplex state machine via static/call_flow.js)
function renderCallSnapshot(snap) {
  if (!els.callPanel || !els.callStatusRing) return;
  const active = snap && snap.state && snap.state !== "IDLE";
  els.callPanel.classList.toggle("hidden", !active);
  if (els.startCallBtn) els.startCallBtn.disabled = Boolean(snap && snap.running);

  els.callStatusRing.classList.remove("ring-idle", "ring-speaking", "ring-listening", "ring-choice", "ring-ended");
  let ringClass = "ring-idle";
  let icon = "📞";
  if (snap.state === "SPEAKING_BUYER" || snap.state === "SPEAKING_READBACK" || snap.state === "ASKING_SEND") {
    ringClass = "ring-speaking";
    icon = "🔊";
  } else if (snap.state === "LISTENING_REPLY" || snap.state === "LISTENING_SEND") {
    ringClass = "ring-listening";
    icon = "🎙️";
  } else if (snap.state === "LISTENING_CHOICE") {
    ringClass = "ring-choice";
    icon = "🔢";
  } else if (snap.state === "ENDED") {
    ringClass = "ring-ended";
    icon = "⏹";
  }
  els.callStatusRing.classList.add(ringClass);
  if (els.callRingIcon) els.callRingIcon.textContent = icon;
  if (els.callStateBadge) els.callStateBadge.textContent = snap.state || "IDLE";
  if (els.callRetryBadge) els.callRetryBadge.textContent = `Silence retries: ${snap.silentRetries || 0}/2`;
  if (els.callCaptionText) els.callCaptionText.textContent = snap.caption || "";
  if (els.callHeardPreview) {
    if (snap.lastHeard) {
      els.callHeardPreview.textContent = `Heard: "${snap.lastHeard}"`;
      els.callHeardPreview.classList.remove("hidden");
    } else {
      els.callHeardPreview.classList.add("hidden");
    }
  }
}

function speakForCall(text, lang) {
  return new Promise((resolve) => {
    speakText(text, lang || state.lang, resolve);
  });
}

function listenOnceForCall({ timeoutMs = 8000 } = {}) {
  return listenWithBrowserOnce({ timeoutMs });
}

function listenWithBrowserOnce({ timeoutMs = 8000 } = {}) {
  const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRec || !window.isSecureContext) {
    return Promise.resolve(null);
  }
  return new Promise((resolve) => {
    const rec = new SpeechRec();
    rec.lang = LANGS[state.lang].rec;
    rec.continuous = true;
    rec.interimResults = true;
    rec.maxAlternatives = 1;

    let finalText = "";
    let interimText = "";
    let settled = false;
    let silenceTimer = null;
    let pauseTimer = null;

    const finish = (txt) => {
      if (settled) return;
      settled = true;
      if (silenceTimer) clearTimeout(silenceTimer);
      if (pauseTimer) clearTimeout(pauseTimer);
      state.callAbortListen = null;
      rec.onresult = rec.onerror = rec.onend = null;
      try { rec.stop(); } catch {}
      const clean = stripSpokenEcho(txt, state.lastSpokenText);
      resolve(clean || null);
    };

    state.callAbortListen = () => {
      if (settled) return;
      settled = true;
      if (silenceTimer) clearTimeout(silenceTimer);
      if (pauseTimer) clearTimeout(pauseTimer);
      state.callAbortListen = null;
      rec.onresult = rec.onerror = rec.onend = null;
      try { rec.abort(); } catch {}
      resolve(null);
    };

    silenceTimer = setTimeout(() => {
      finish(finalText || interimText || "");
    }, timeoutMs);

    rec.onresult = (event) => {
      if (state.isSpeaking) return;
      let interim = "";
      for (let i = event.resultIndex; i < event.results.length; i++) {
        const piece = event.results[i][0].transcript;
        if (event.results[i].isFinal) finalText = `${finalText} ${piece}`.trim();
        else interim += piece;
      }
      interimText = interim.trim();
      const live = stripSpokenEcho([finalText, interimText].filter(Boolean).join(" ").trim(), state.lastSpokenText);
      if (live && els.callHeardPreview) {
        els.callHeardPreview.textContent = `Heard: "${live}"`;
        els.callHeardPreview.classList.remove("hidden");
      }
      if (live) {
        if (pauseTimer) clearTimeout(pauseTimer);
        pauseTimer = setTimeout(() => finish(finalText || interimText), 2200);
      }
    };

    rec.onerror = () => finish(finalText || interimText || "");
    rec.onend = () => finish(finalText || interimText || "");
    try { rec.start(); } catch { finish(""); }
  });
}

async function startHandsFreeCall() {
  if (typeof window.CallFlow !== "function" && !(window.CallFlow && window.CallFlow.CallFlowMachine)) return;
  if (state.inputMode === "type") {
    if (els.callHintBanner) els.callHintBanner.classList.remove("hidden");
    showSpeechToast("Hands-Free Call needs the microphone. Switch to Speak to start.");
    setPhase("IDLE", "Switch to 'Speak' to use Hands-Free Call Mode.");
    return;
  }
  if (state.activeCall && state.activeCall.running) return;
  if (els.callHintBanner) els.callHintBanner.classList.add("hidden");

  let buyerSummary = "";
  if (els.buyerTranslationBox && !els.buyerTranslationBox.classList.contains("hidden") && els.buyerTranslatedText) {
    buyerSummary = els.buyerTranslatedText.textContent.trim();
  } else if (els.buyerMsgInput && els.buyerMsgInput.value.trim()) {
    await translateBuyerMessage(els.buyerMsgInput.value.trim(), { speak: false });
    buyerSummary = els.buyerTranslatedText ? els.buyerTranslatedText.textContent.trim() : "";
  }

  const machine = new window.CallFlow.CallFlowMachine({
    lang: state.lang,
    silenceTimeoutMs: 8000,
    maxRetries: 2,
    onStateChange: renderCallSnapshot,
    speak: (text, lang) => speakForCall(text, lang),
    stopSpeak: () => stopSpeaking(),
    listen: ({ timeoutMs }) => listenOnceForCall({ timeoutMs }),
    abortListen: () => {
      if (state.callAbortListen) state.callAbortListen();
    },
    draftFromTranscript: async (spokenText) => {
      els.transcriptCard.classList.remove("hidden");
      els.heardText.textContent = `"${spokenText}"`;
      const res = await fetch("/api/draft", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Device-Id": state.deviceId },
        body: JSON.stringify({
          transcript: spokenText,
          lang: state.lang,
          reply_lang: state.replyLang,
          buyer_context: state.activeBuyerContext,
          deal_id: state.currentDealId,
          careful_mode: state.carefulMode,
        }),
      });
      if (!res.ok) return { needs_clarification: true };
      const data = await res.json();
      if (!data.needs_clarification) {
        state.currentDraftId = data.draft_id;
        if (data.deal_id) {
          state.currentDealId = data.deal_id;
          saveActiveDealId(data.deal_id);
        }
        state.currentEnglish = data.english_draft;
        state.currentReadback = data.local_readback || data.hindi_readback;
        state.readbackLang = data.lang || state.lang;
        state.currentEntities = data.entities;
        state.currentOrderTotal = data.order_total || null;
        state.currentVerification = pickVerification(data);
        state.currentPriceCheck = data.price_check || null;
        state.confirmChoices = Array.isArray(data.confirm_choices) ? data.confirm_choices : [];
        state.priceSanityConfirmed = !(data.price_check && data.price_check.status === "unusual");
        recordArtisanTurn({ spoken: spokenText, english: data.english_draft, confirmed: false, isEdit: false });
        renderDraft(data);
      }
      return data;
    },
    resolveChoice: async (draft, term, picked) => {
      const res = await fetch("/api/resolve-choice", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Device-Id": state.deviceId },
        body: JSON.stringify({
          draft_id: draft.draft_id || state.currentDraftId,
          entities: draft.entities || state.currentEntities,
          chosen_term: term,
          chosen_value: Number(picked),
          lang: state.lang,
          reply_lang: state.replyLang,
          deal_id: draft.deal_id || state.currentDealId,
          careful_mode: state.carefulMode,
        }),
      });
      if (!res.ok) return draft;
      const data = await res.json();
      state.currentDraftId = data.draft_id;
      state.currentEnglish = data.english_draft;
      state.currentReadback = data.local_readback || data.hindi_readback;
      state.currentEntities = data.entities;
      state.currentOrderTotal = data.order_total || null;
      state.currentVerification = pickVerification(data);
      state.currentPriceCheck = data.price_check || null;
      state.confirmChoices = [];
      state.priceSanityConfirmed = !(data.price_check && data.price_check.status === "unusual");
      renderDraft(data);
      return data;
    },
    confirmAndSend: async (draft) => {
      const did = (draft && draft.draft_id) || state.currentDraftId;
      if (did) {
        await fetch("/api/confirm", {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-Device-Id": state.deviceId },
          body: JSON.stringify({
            draft_id: did,
            deal_id: state.currentDealId,
            confirmation_transcript: machine.lastHeard || "Haan",
            engine_used: `${_currentConfirmEngineLabel()} (Hands-Free Call)`,
          }),
        });
      }
      els.verifyGate.classList.add("hidden");
      els.sendActions.classList.remove("hidden");
      const finalEnglish = (draft && draft.english_draft) || getEnglishText();
      els.whatsappBtn.href = `https://wa.me/?text=${encodeURIComponent((draft && draft.reply_draft) || getReplyText())}`;
      markLatestArtisanTurnConfirmed(finalEnglish);
      if (window.parent && window.parent !== window) {
        try {
          window.parent.postMessage(
            {
              type: "artisan_reply",
              text: finalEnglish,
              terms: state.currentEntities,
              draft_id: did,
              deal_id: state.currentDealId,
              order_total: state.currentOrderTotal,
              device_id: state.deviceId,
            },
            window.location.origin
          );
        } catch {}
      }
      loadHistory();
      loadDeals();
    },
    nextBuyerMessage: async () => {
      const next = state.callBuyerQueue.shift();
      return next || null;
    },
  });

  state.activeCall = machine;
  await machine.start(buyerSummary);
  if (els.startCallBtn) els.startCallBtn.disabled = false;
}

async function endHandsFreeCall() {
  stopSpeaking();
  if (state.callAbortListen) state.callAbortListen();
  if (state.activeCall) {
    await state.activeCall.stop("user_stopped");
    state.activeCall = null;
  }
  if (els.startCallBtn) els.startCallBtn.disabled = false;
}

if (els.startCallBtn) els.startCallBtn.addEventListener("click", startHandsFreeCall);
if (els.endCallBtn) els.endCallBtn.addEventListener("click", endHandsFreeCall);
if (els.switchSpeakForCallBtn) {
  els.switchSpeakForCallBtn.addEventListener("click", () => {
    setInputMode("speak");
    startHandsFreeCall();
  });
}

function submitTypedText() {
  if (!els.typeInput) return;
  const val = els.typeInput.value.trim();
  if (!val) return;
  els.typeInput.value = "";
  state.editMode = false;
  processTranscript(val);
}

if (els.modePills) {
  els.modePills.forEach((pill) => {
    pill.addEventListener("click", () => setInputMode(pill.dataset.inputMode, true));
  });
}
if (els.typeSubmitBtn) els.typeSubmitBtn.addEventListener("click", submitTypedText);
if (els.typeInput) {
  const ensureMobileFieldVisible = () => {
    if (window.innerWidth <= 640 && els.typeSubmitBtn) {
      setTimeout(() => {
        try {
          els.typeSubmitBtn.scrollIntoView({ block: "nearest", behavior: "smooth" });
        } catch {}
      }, 180);
    }
  };
  els.typeInput.addEventListener("focus", ensureMobileFieldVisible);
  els.typeInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      submitTypedText();
    }
  });
  if (window.visualViewport) {
    window.visualViewport.addEventListener("resize", () => {
      if (document.activeElement === els.typeInput) {
        ensureMobileFieldVisible();
      }
    });
  }
}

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

// 8. Two-Sided Demo postMessage bridge (same-origin only)
window.addEventListener("message", (event) => {
  if (event.origin !== window.location.origin) return;
  const payload = event.data;
  if (!payload || typeof payload !== "object") return;
  if (payload.type === "buyer_message" && typeof payload.text === "string" && payload.text.trim()) {
    const incoming = payload.text.trim();
    if (els.buyerMsgInput) els.buyerMsgInput.value = incoming;
    if (THREAD_ID !== null) {
      document.body.classList.remove("thread-quote-sent");
      threadBanner("📩 Buyer sent a follow-up — speak or type your update to revise the quote.");
    }
    switchTab("negotiate");
    if (state.activeCall && state.activeCall.running) {
      translateBuyerMessage(incoming, { speak: false }).then(() => {
        const sum = els.buyerTranslatedText ? els.buyerTranslatedText.textContent.trim() : incoming;
        state.callBuyerQueue.push(sum);
      });
    } else if (THREAD_ID !== null && document.body.classList.contains("embedded")) {
      translateBuyerMessage(incoming, { speak: false });
    } else {
      translateBuyerMessage(incoming);
    }
  } else if (payload.type === "stop_desk_mic") {
    state.micCooldownUntil = Date.now() + 500;
    stopSpeaking();
    if (state.phase === "LISTENING") {
      if (state.abortListeningFn) state.abortListeningFn();
      else if (state.recognition) { try { state.recognition.abort(); } catch {} }
      setPhase("IDLE", LANGS[state.lang]?.ready || "Ready.");
    }
  } else if (payload.type === "reset_demo") {
    endHandsFreeCall();
    state.callBuyerQueue = [];
    startNewDealSession();
  }
});

// Optional, neutral tip after a confirmed quote (digital payments). Dismissible, remembered, never blocks anything.
// The words come from data/schemes.json (hi / mr / hr / gu / en); languages without a version get English.
let tipData = null;
async function showTip() {
  if (!els.tipCard) return;
  try { if (localStorage.getItem("vyaparTipDismissed:digital_payments") === "1") return; } catch {}
  try {
    if (!tipData) {
      const res = await fetch("/api/schemes");
      if (!res.ok) return;
      tipData = (await res.json()).tips || [];
    }
    const tip = tipData.find((t) => t.id === "digital_payments");
    if (!tip) return;
    const code = tip.text[state.lang] ? state.lang : "en";
    els.tipText.textContent = tip.text[code];
    els.tipLink.textContent = tip.link_label[code] || tip.link_label.en;
    els.tipDismiss.textContent = tip.dismiss[code] || tip.dismiss.en;
    els.tipCard.classList.remove("hidden");
  } catch {}
}
if (els.tipDismiss) {
  els.tipDismiss.addEventListener("click", () => {
    els.tipCard.classList.add("hidden");
    try { localStorage.setItem("vyaparTipDismissed:digital_payments", "1"); } catch {}
  });
}

// --- thread mode (K3) ---
// The desk opened as /?thread=ID (with &embedded=1 inside the buyer's /sourcing page). The buyer's brief is read
// by the same buyer reader as a pasted message, in the artisan's language; when the artisan confirms, the quote
// goes back to the buyer. Everything that came from the buyer is put on the page as text, never as HTML.
const threadParams = new URLSearchParams(window.location.search);
const THREAD_ID = /^\d+$/.test(threadParams.get("thread") || "") ? Number(threadParams.get("thread")) : null;
if (threadParams.get("embedded") === "1" || THREAD_ID !== null) document.body.classList.add("embedded");
// X1: opened from My Work with ?deal=ID, a negotiation is loaded: the desk shows THAT, not the first-run card or the paste box.
if (/^\d+$/.test(threadParams.get("deal") || "")) {
  document.body.classList.add("deal-mode");
  const pasteCard = document.querySelector(".buyer-card");
  if (pasteCard) pasteCard.open = false;                   // "paste a new buyer message" stays one tap away, folded
} else if (threadParams.get("paste") === "1") {
  const pasteCard = document.querySelector(".buyer-card");
  if (pasteCard) pasteCard.open = true;
}
// X1: the demo tools (Quick Test chips) are not on the product screen; ?tools=1 brings them back for a rehearsal or as a backup.
if (threadParams.get("tools") === "1") document.body.classList.add("show-demo-tools");
if (THREAD_ID !== null) {
  document.body.classList.add("thread-mode");
  if (els.typeInput && document.activeElement === els.typeInput) els.typeInput.blur();
  try { window.scrollTo(0, 0); } catch {}
  const hint = document.getElementById("threadModeHint");
  if (hint) hint.classList.remove("hidden");
  const typeHint = document.getElementById("typeHint");
  const typeSub = document.getElementById("typeSub");
  if (typeHint) typeHint.textContent = "Or type your quote:";
  if (typeSub) typeSub.textContent = "Microphone is ready above. You can type your offer here instead.";
  if (els.typeInput) {
    els.typeInput.rows = 1;
    els.typeInput.placeholder = "e.g. 12 pieces, ₹1,800 each, 3 weeks";
  }
  if (els.typeSubmitBtn) els.typeSubmitBtn.textContent = "Create quote from text";
  if (els.confirmBtn) els.confirmBtn.textContent = "✅ Haan, Theek Hai (Confirm & Send)";
}

// --- W1: the artisan desk when a share link is opened on its own (presentation only) ---
// Only when the page is NOT inside the two-sided demo (no embedded=1, and it is the top window). Everything below moves or styles
// elements that already exist (same ids, same handlers); nothing here sends, confirms or changes a number. In the demo none of it runs.
const IN_DEMO = (() => {
  if (threadParams.get("embedded") === "1") return true;
  try { return window.self !== window.top; } catch { return true; }
})();
const THREAD_STANDALONE = THREAD_ID !== null && !IN_DEMO;
const W1_UI = {
  en: { request: "Request from the buyer", listen: "🔊 Listen", qty: "Quantity", price: "Price", deadline: "Delivery", settings: "Settings / type instead",
        check: "Check your quote", perPiece: "Price per piece", lead: "Lead time", total: "Total", verified: "✓ Verified", unverified: "✗ Check again",
        english: "English reply for the buyer", confirm: "✅ Haan, Theek Hai (Confirm & Send)" },
  hi: { request: "खरीदार का अनुरोध", listen: "🔊 सुनें", qty: "मात्रा", price: "कीमत", deadline: "डिलीवरी", settings: "सेटिंग्स / यहाँ टाइप करें",
        check: "अपना कोटेशन जाँचें", perPiece: "प्रति पीस कीमत", lead: "समय", total: "कुल", verified: "✓ जाँच हो गई", unverified: "✗ दोबारा जाँचें",
        english: "खरीदार के लिए अंग्रेज़ी जवाब", confirm: "✅ हाँ, ठीक है — भेजें (Confirm & Send)" },
  mr: { request: "खरेदीदाराची विनंती", listen: "🔊 ऐका", qty: "संख्या", price: "किंमत", deadline: "डिलिव्हरी", settings: "सेटिंग्ज / इथे टाइप करा",
        check: "तुमचे कोटेशन तपासा", perPiece: "प्रति नग किंमत", lead: "वेळ", total: "एकूण", verified: "✓ तपासले", unverified: "✗ पुन्हा तपासा",
        english: "खरेदीदारासाठी इंग्रजी उत्तर", confirm: "✅ हो, बरोबर — पाठवा (Confirm & Send)" },
  hr: { request: "खरीदार की बात", listen: "🔊 सुणो", qty: "गिनती", price: "भाव", deadline: "डिलीवरी", settings: "सेटिंग / अड़े टाइप करो",
        check: "अपणा कोटेशन देखो", perPiece: "एक पीस का भाव", lead: "टेम", total: "कुल", verified: "✓ देख लिया", unverified: "✗ फेर देखो",
        english: "खरीदार खातर अंग्रेजी जवाब", confirm: "✅ हाँ, सही सै — भेजो (Confirm & Send)" },
  gu: { request: "ખરીદદારની વિનંતી", listen: "🔊 સાંભળો", qty: "જથ્થો", price: "ભાવ", deadline: "ડિલિવરી", settings: "સેટિંગ્સ / અહીં ટાઇપ કરો",
        check: "તમારું કોટેશન તપાસો", perPiece: "પ્રતિ પીસ ભાવ", lead: "સમય", total: "કુલ", verified: "✓ તપાસ્યું", unverified: "✗ ફરી તપાસો",
        english: "ખરીદદાર માટે અંગ્રેજી જવાબ", confirm: "✅ હા, બરાબર — મોકલો (Confirm & Send)" },
  kn: { request: "ಖರೀದಿದಾರರ ವಿನಂತಿ", listen: "🔊 ಕೇಳಿ", qty: "ಪ್ರಮಾಣ", price: "ಬೆಲೆ", deadline: "ಡೆಲಿವರಿ", settings: "ಸೆಟ್ಟಿಂಗ್ಸ್ / ಇಲ್ಲಿ ಟೈಪ್ ಮಾಡಿ",
        check: "ನಿಮ್ಮ ಕೊಟೇಶನ್ ಪರಿಶೀಲಿಸಿ", perPiece: "ಪ್ರತಿ ಪೀಸ್ ಬೆಲೆ", lead: "ಸಮಯ", total: "ಒಟ್ಟು", verified: "✓ ಪರಿಶೀಲಿಸಲಾಗಿದೆ", unverified: "✗ ಮತ್ತೆ ಪರಿಶೀಲಿಸಿ",
        english: "ಖರೀದಿದಾರರಿಗೆ ಇಂಗ್ಲಿಷ್ ಉತ್ತರ", confirm: "✅ ಹೌದು, ಸರಿ — ಕಳುಹಿಸಿ (Confirm & Send)" },
};
function w1Ui() { return W1_UI[state.lang] || W1_UI.en; }
function w1Heading(native, english) { return native === english ? english : `${native} / ${english}`; }

function w1Tile(label, value, extraClass) {
  const tile = document.createElement("div");
  tile.className = `w1-tile${extraClass ? ` ${extraClass}` : ""}${String(value || "").length > 9 ? " w1-tile-long" : ""}`;   // long values get a smaller size, never a broken word
  const b = document.createElement("b");
  b.textContent = value || "—";
  const span = document.createElement("span");
  span.textContent = label;
  tile.append(b, span);
  return tile;
}

// Moves the existing controls into place and adds the few new containers. Safe to call twice.
function arrangeThreadDesk() {
  if (!THREAD_STANDALONE || document.getElementById("threadSettings")) return;
  // 2. Reply language, the typed input, the one-request-link note: collapsed BELOW the mic.
  const settings = document.createElement("details");
  settings.id = "threadSettings";
  settings.className = "thread-settings";
  const summary = document.createElement("summary");
  summary.id = "threadSettingsSummary";
  const note = document.createElement("p");
  note.id = "threadSettingsNote";
  note.className = "fine";
  settings.appendChild(summary);
  const replyRow = document.getElementById("replyLangRow");
  if (replyRow) settings.appendChild(replyRow);
  if (els.typeModePanel) settings.appendChild(els.typeModePanel);
  settings.appendChild(note);
  const anchor = document.getElementById("statusText");
  if (anchor) anchor.insertAdjacentElement("afterend", settings);

  // 1. The request card IS the existing buyer card: tiles go in its body, the rest is shown/hidden by CSS.
  const buyerBody = document.querySelector(".buyer-card .buyer-body");
  if (buyerBody) {
    const tiles = document.createElement("div");
    tiles.id = "requestTiles";
    tiles.className = "w1-tiles w1-tiles-3";
    buyerBody.appendChild(tiles);
  }

  // 3. "Check your quote": the draft card keeps every element; a title, big tiles and two pills are added on top.
  const card = els.draftCard;
  if (card) {
    const title = document.createElement("h2");
    title.id = "quoteCheckTitle";
    title.className = "w1-title";
    const tiles = document.createElement("div");
    tiles.id = "quoteTiles";
    tiles.className = "w1-tiles w1-tiles-2";
    const pills = document.createElement("div");
    pills.id = "quotePills";
    pills.className = "w1-pills";
    const deadline = document.createElement("span");
    deadline.id = "quoteDeadlinePill";
    deadline.className = "w1-pill hidden";
    const verified = document.createElement("span");
    verified.id = "quoteVerifiedPill";
    verified.className = "w1-pill";
    pills.append(deadline, verified);
    card.prepend(title, tiles, pills);

    // 5. The English reply and the term-by-term comparison: one collapsed section.
    const english = document.createElement("details");
    english.id = "englishReplyDetails";
    english.className = "w1-english";
    const englishSummary = document.createElement("summary");
    englishSummary.id = "englishReplySummary";
    english.appendChild(englishSummary);
    const hint = els.englishDraft ? els.englishDraft.nextElementSibling : null;
    [document.getElementById("playEnglishBtn"), document.getElementById("replyDraftWrap"), els.englishDraft,
      hint && hint.classList.contains("edit-hint") ? hint : null, document.getElementById("verifyDetails")]
      .filter(Boolean).forEach((node) => english.appendChild(node));
    const gate = document.getElementById("verifyGate");
    card.insertBefore(english, gate || null);
  }
}

function applyThreadDeskLabels() {
  if (!THREAD_STANDALONE) return;
  arrangeThreadDesk();
  const ui = w1Ui();
  const set = (node, text) => { if (node) node.textContent = text; };
  set(document.querySelector(".buyer-card .buyer-summary .card-label"), w1Heading(ui.request, W1_UI.en.request));
  if (els.listenBuyerBtn && !els.listenBuyerBtn.disabled) set(els.listenBuyerBtn, ui.listen);
  set(document.getElementById("threadSettingsSummary"), ui.settings);
  set(document.getElementById("quoteCheckTitle"), w1Heading(ui.check, W1_UI.en.check));
  set(document.getElementById("englishReplySummary"), w1Heading(ui.english, W1_UI.en.english));
  if (els.confirmBtn && !document.body.classList.contains("thread-quote-sent")) set(els.confirmBtn, ui.confirm);
  renderRequestTiles(state.w1Request || null);
  renderQuoteTiles(state.w1Quote || null);
}

// What the buyer asked for, as three big facts (from the same buyer reading that fills the summary).
function renderRequestTiles(entities) {
  if (!THREAD_STANDALONE) return;
  state.w1Request = entities || null;
  const box = document.getElementById("requestTiles");
  if (!box) return;
  const ui = w1Ui();
  const e = entities || {};
  box.textContent = "";
  box.append(
    w1Tile(ui.qty, e.quantity || (state.thread && state.thread.briefQuantity)),      // the brief's own quantity when the reading found none
    w1Tile(ui.price, e.price),
    w1Tile(ui.deadline, e.deadline_label || e.timeline),
  );
}

// The artisan's own quote as big numbers, a deadline pill and a verified pill (from the same response that fills the rest of the card).
function renderQuoteTiles(data) {
  if (!THREAD_STANDALONE) return;
  state.w1Quote = data || null;
  const box = document.getElementById("quoteTiles");
  if (!box) return;
  const ui = w1Ui();
  const e = (data && data.entities) || {};
  const tot = data && data.order_total;
  const isLotTotal = e.price_scope === "total";
  box.textContent = "";
  box.append(
    w1Tile(ui.qty, e.quantity),
    w1Tile(ui.perPiece, isLotTotal ? "—" : e.price),
    w1Tile(ui.lead, e.timeline),
    w1Tile(ui.total, (tot && tot.formatted_total) || (isLotTotal ? e.price : ""), "w1-tile-total"),
  );
  const deadline = document.getElementById("quoteDeadlinePill");
  if (deadline) {
    const label = e.deadline_label;
    deadline.textContent = label ? `📅 ${ui.deadline}: ${label}` : "";
    deadline.classList.toggle("hidden", !label);
  }
  const pill = document.getElementById("quoteVerifiedPill");
  const v = data ? pickVerification(data) : null;
  if (pill) {
    const ok = Boolean(v) && v.verified !== false;
    pill.textContent = ok ? ui.verified : ui.unverified;
    pill.classList.toggle("is-ok", ok);
    pill.classList.toggle("is-bad", !ok);
  }
  const english = document.getElementById("englishReplyDetails");
  if (english && v && v.verified === false) english.open = true;     // a mismatch must be seen, not tucked away
}

if (THREAD_STANDALONE) {
  document.body.classList.add("thread-standalone");
  arrangeThreadDesk();
  applyThreadDeskLabels();
}

// A SHARE LINK (/?thread=ID&share=TOKEN) opened on any device. The token only lets this device read this one request
// and send one quote. It is kept for this tab (sessionStorage) and taken out of the address bar straight away, so it
// is not left in history, screenshots or a shared screen. Without it, everything below is the same-browser path.
const SHARE_TOKEN = (() => {
  if (!THREAD_ID) return null;
  const key = `vyaparShare:${THREAD_ID}`;
  const fromUrl = threadParams.get("share");
  if (fromUrl) {
    try { sessionStorage.setItem(key, fromUrl); } catch {}
    try { window.history.replaceState(null, "", `${window.location.pathname}?thread=${THREAD_ID}&shared=1`); } catch {}
    return fromUrl;
  }
  if (threadParams.get("shared") === "1") {
    try { return sessionStorage.getItem(key) || null; } catch { return null; }
  }
  return null;
})();
function threadHeaders(extra) {
  const headers = { "X-Device-Id": state.deviceId, ...(extra || {}) };
  if (SHARE_TOKEN) headers["X-Share-Token"] = SHARE_TOKEN;
  return headers;
}

function threadBanner(text, kind) {
  const box = document.getElementById("threadBanner");
  const line = document.getElementById("threadBannerStatus");
  if (!box || !line) return;
  box.classList.remove("hidden", "is-ok", "is-bad");
  if (kind) box.classList.add(kind === "ok" ? "is-ok" : "is-bad");
  line.textContent = text || "";
  const settingsNote = document.getElementById("threadSettingsNote");        // W1: the quiet note lives under "Settings / type instead"
  if (settingsNote && !kind) settingsNote.textContent = text || "";
}

async function initThreadMode() {
  if (!THREAD_ID) return;
  state.thread = { id: THREAD_ID, shared: Boolean(SHARE_TOKEN) };
  try {
    const url = SHARE_TOKEN ? `/api/shared/threads/${THREAD_ID}` : `/api/threads/${THREAD_ID}`;
    const res = await fetch(url, { headers: threadHeaders() });
    if (!res.ok) {
      if (SHARE_TOKEN) {
        state.thread = null;
        threadBanner(res.status === 410
          ? "This share link has expired. Ask the buyer for a new one."
          : "This share link is not valid. Ask the buyer for a new one.", "bad");
        return;
      }
      throw new Error(`HTTP ${res.status}`);
    }
    const data = await res.json();
    const bud = data.brief.budget_summary;
    state.thread = { id: THREAD_ID, briefId: data.brief_id, status: data.status, mode: data.mode, shared: Boolean(SHARE_TOKEN),
      briefQuantity: bud && bud.quantity ? `${bud.quantity}` : null };
    state.threadQuote = data.quote || null;
    document.getElementById("threadBannerTitle").textContent = `Sourcing request · ${data.artisan.name} (SAMPLE) · ${data.label}`;
    const money = (v) => `${bud.symbol}${Number(v).toLocaleString("en-IN", { maximumFractionDigits: 2 })}`;
    const budgetLine = bud
      ? ` · Buyer's budget: ${bud.per_piece !== null ? `${money(bud.per_piece)} per piece` : ""}${bud.per_piece !== null && bud.total !== null ? " = " : ""}${bud.total !== null ? `${money(bud.total)} in total${bud.quantity ? ` for ${bud.quantity} pieces` : ""}` : ""}`
      : "";
    document.getElementById("threadBannerBrief").textContent = `${data.brief.text}${budgetLine}`;
    const list = document.getElementById("threadBannerQuestions");
    list.textContent = "";
    (data.messages || []).filter((m) => m.kind === "question").forEach((m) => {
      const li = document.createElement("li");
      li.textContent = `❓ ${m.text}`;
      list.appendChild(li);
    });
    if (SHARE_TOKEN) {
      const until = new Date(data.expires_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
      threadBanner(`One-request link · valid until ${until}. Type or dictate your offer, verify the numbers, then tap Confirm & send.`);
    } else {
      threadBanner("Type or dictate your offer, verify the numbers, then tap Confirm & send to the buyer.");
    }
    switchTab("negotiate");
    const buyerFollowups = (data.messages || []).filter((m) => m.role === "buyer" && m.kind === "question");
    const latestBuyerMessage = buyerFollowups.length
      ? buyerFollowups[buyerFollowups.length - 1].text
      : data.brief.buyer_message_en;
    if (els.buyerMsgInput) els.buyerMsgInput.value = latestBuyerMessage;
    await translateBuyerMessage(latestBuyerMessage, { speak: false });
  } catch {
    state.thread = null;
    threadBanner("This sourcing request was not found on this device.", "bad");
  }
}

async function submitThreadQuote() {
  if (!state.thread || !state.currentDraftId) return false;
  try {
    const quoteUrl = state.thread.shared ? `/api/shared/threads/${state.thread.id}/quote` : `/api/threads/${state.thread.id}/quote`;
    const res = await fetch(quoteUrl, {
      method: "POST",
      headers: threadHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({ draft_id: state.currentDraftId }),
    });
    const body = await res.json().catch(() => ({}));
    if (!res.ok) {
      threadBanner(`Quote not sent: ${body.detail || `HTTP ${res.status}`}`, "bad");
      return false;
    }
    if (body && body.quote) state.threadQuote = body.quote;
    document.body.classList.add("thread-quote-sent");
    threadBanner("✅ Quote sent to the buyer.", "ok");
    if (document.body.classList.contains("embedded")) {
      try { document.getElementById("threadBanner")?.scrollIntoView({ behavior: "smooth", block: "nearest" }); } catch {}
    }
    notifyThreadParent(state.thread.id, state.currentDraftId);
    return true;
  } catch {
    threadBanner("Quote not sent: could not reach the server.", "bad");
    return false;
  }
}

// Tell the buyer's page (the frame we sit in, or the window that opened us) that a quote arrived.
// The target origin is always our own origin, never "any".
function notifyThreadParent(threadId, draftId) {
  const message = { type: "thread_quote", thread_id: threadId, draft_id: draftId };
  const origin = window.location.origin;
  try { if (window.parent && window.parent !== window) window.parent.postMessage(message, origin); } catch {}
  try { if (window.opener && !window.opener.closed) window.opener.postMessage(message, origin); } catch {}
}
// --- end thread mode ---

// 9. PWA: register service worker & boot workspace
if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js").catch(() => {});
  });
}

setLang(state.lang);
initReplyLang();
{
  const replySelect = document.getElementById("replyLangSelect");
  if (replySelect) replySelect.addEventListener("change", () => onReplyLangChange(replySelect.value));
}
setInputMode(document.body.classList.contains("thread-mode") ? "speak" : document.body.classList.contains("embedded") ? "type" : state.inputMode);
updateEngineBadgePreview();
loadStatus();
loadShopProfile();
loadDeals();
loadHistory();
if (THREAD_ID !== null) {
  // Thread quotes must use only the active buyer request, never a stale local negotiation.
  startNewDealSession({ quiet: true });
  initThreadMode();
} else if (/^\d+$/.test(threadParams.get("deal") || "")) {
  resumeDeal(Number(threadParams.get("deal")));      // from the artisan's home page (/artisan): open that buyer's saved negotiation
} else if (state.currentDealId) {
  // opened with ?tab=shop|deals (from the artisan's home page): load the saved deal in the background but stay on that tab
  resumeDeal(state.currentDealId, { keepTab: ["deals", "shop"].includes(threadParams.get("tab") || "") });
} else {
  updateActiveDealBadge("New Negotiation");
  initThreadMode();
}
if (THREAD_ID === null && ["deals", "shop"].includes(threadParams.get("tab") || "")) switchTab(threadParams.get("tab"));
