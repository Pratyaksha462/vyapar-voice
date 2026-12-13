/* The artisan inbox (/static/inbox.html): the sample artisan's side of the buyer -> artisan -> buyer story.
 *
 * Frontend only. It reads the thread the buyer view created (GET /api/threads/{id}, the same call the product's desk
 * makes), summarises the buyer's message in the artisan's language (POST /api/translate-buyer) and reads it aloud
 * (POST /api/tts, then a browser voice: the same order the product uses). The reply itself is written in the EXISTING
 * artisan desk, embedded as /app?thread=ID&embedded=1: the normal quote composer with its read-back, 3-way verification and
 * confirm gate. When the artisan confirms, that desk posts the quote to the thread (POST /api/threads/{id}/quote) and sends
 * `thread_quote` to this page; the buyer's page picks it up by polling. Nothing here can send a quote or bypass the gate.
 *
 * "New / Opened" is a frontend demo state (localStorage, labelled on the page); it is not a delivery receipt.
 * Everything from the server is shown with textContent (a test checks that this file never writes markup).
 */
(function () {
  "use strict";
  const S = window.Story;
  const DEMO_PANE = new URLSearchParams(window.location.search).get("pane") === "1";
  if (DEMO_PANE) document.body.classList.add("demo-pane");
  const el = S.el;
  const clear = S.clear;
  const $ = (id) => document.getElementById(id);

  const TTS_LOCALES = { en: "en-IN", hi: "hi-IN", mr: "mr-IN", hr: "hi-IN", gu: "gu-IN", kn: "kn-IN" };
  const VOICE_FALLBACK = { mr: "hi", hr: "hi" }; // same Devanagari script: a Hindi voice is understandable (as in the product)

  const state = {
    lang: S.savedLang(),
    threadId: null,
    briefId: null,
    thread: null,
    loadState: "loading",   // loading | empty | notfound | error | ready
    open: false,
    summary: null,          // {text, points, lang}
    summaryLoading: false,
    summaryError: false,
    listenState: "idle",    // idle | busy | playing
    speakToken: 0,
    audio: null,
    abort: null,
    frame: null,
    replied: false,
    buyerMessageSig: "",
    askSeed: "",         // the clarifying question last typed into the box (so an edit is never overwritten)
    askDoneFor: "",      // the question already sent (the editor stays hidden until a NEW question appears)
    askManualOpen: false,
    askRec: null,
    askBusyUntil: 0,
    askStartTimer: null,
    askAudioTimer: null,
    poller: null,
  };

  const tr = (key) => (S.INBOX_I18N[state.lang] && S.INBOX_I18N[state.lang][key]) || S.INBOX_I18N.en[key] || key;
  const en = (key) => S.INBOX_I18N.en[key] || key;
  const htmlLang = () => (state.lang === "hr" ? "hi" : state.lang);

  /** Native text plus a small English caption (so a judge who does not read the language can follow). */
  function bi(key, withCaption) {
    const nodes = [document.createTextNode(tr(key))];
    if (withCaption !== false && state.lang !== "en") nodes.push(el("span", { class: "en-cap", text: en(key) }));
    return nodes;
  }

  function setLabel(node, key, withCaption) {
    clear(node);
    bi(key, withCaption).forEach((n) => node.appendChild(n));
  }

  function say(key) {
    const box = $("inboxStatus");
    const native = key ? tr(key) : "";
    const english = key ? en(key) : "";
    box.textContent = !key ? "" : (state.lang === "en" || native === key || native === english ? native : `${native}  —  ${english}`);
  }

  function hasOpener() {
    try { return !!(window.opener && !window.opener.closed); } catch (e) { return false; }
  }

  function isReplied(t) {
    return !!(t && ["quoted", "accepted", "declined", "replied"].includes(t.status));
  }

  function artisanName() {
    const story = S.loadStory();
    return (state.thread && state.thread.artisan && state.thread.artisan.name) || (story && story.artisanName) || "Meera";
  }

  // ---------------------------------------------------------------------------------------------
  // Language
  // ---------------------------------------------------------------------------------------------
  function renderLangPills() {
    const box = $("langSwitch");
    clear(box);
    [...S.INBOX_LANGS, ...(S.INBOX_EXTRA_LANGS || [])].forEach((l) => {
      const active = l.code === state.lang;
      const pill = el("button", { type: "button", class: `lang-pill${active ? " active" : ""}`, role: "radio",
        "aria-checked": active ? "true" : "false", "data-lang": l.code, text: l.label });
      pill.addEventListener("click", () => setLang(l.code));
      box.appendChild(pill);
    });
  }

  function applyLanguage() {
    document.documentElement.lang = htmlLang();
    document.title = `Vyapar-Voice — ${tr("pageTitle")}`;
    $("pageH1").textContent = tr("pageTitle");
    document.querySelectorAll("[data-i18n]").forEach((node) => setLabel(node, node.getAttribute("data-i18n"), node.hasAttribute("data-cap")));
    const inline = (key) => (state.lang === "en" ? en(key) : `${tr(key)} · ${en(key)}`);
    $("sampleTag").textContent = inline("sampleArtisan");
    $("detailTag").textContent = inline("fromBuyer");
    const name = artisanName();
    $("bannerNative").textContent = S.fill(tr("banner"), { name });
    $("bannerEn").textContent = state.lang === "en" ? "" : S.fill(en("banner"), { name });
    $("tabNote").textContent = hasOpener() ? (state.lang === "en" ? en("bannerTab") : `${tr("bannerTab")}  —  ${en("bannerTab")}`) : "";
    $("fullScreenLink").setAttribute("lang", htmlLang());
    renderList();
    renderDetail();
  }

  function setLang(code) {
    if (code === state.lang) return;
    state.lang = code;
    S.saveLang(code);
    stopSpeaking();
    state.summary = null;
    state.summaryError = false;
    renderLangPills();
    applyLanguage();
    if (state.open) {
      loadSummary({ autoSpeak: true });
      if (state.frame && !state.replied) { mountFrame(); say("langRestart"); }
    }
  }

  // ---------------------------------------------------------------------------------------------
  // The inbox list (one request in this demo)
  // ---------------------------------------------------------------------------------------------
  function box(cls, ...kids) { return el("div", { class: cls }, ...kids); }

  function renderList() {
    const host = $("inboxList");
    clear(host);
    const ls = state.loadState;
    if (ls === "loading") {
      host.appendChild(box("inbox-empty is-loading", el("p", { "aria-busy": "true" }, ...bi("loading"))));
      return;
    }
    if (ls === "empty") {
      const go = el("button", { type: "button", class: "btn btn-primary" }, ...bi("goBuyer"));
      go.addEventListener("click", () => window.location.assign(S.BUYER_URL));
      host.appendChild(box("inbox-empty", el("h3", { class: "story-h3" }, ...bi("emptyTitle")), el("p", null, ...bi("emptyBody")), go));
      return;
    }
    if (ls === "notfound" || ls === "error") {
      const retry = el("button", { type: "button", class: "btn btn-secondary" }, ...bi("retry"));
      retry.addEventListener("click", () => load());
      const go = el("button", { type: "button", class: "btn btn-primary" }, ...bi("goBuyer"));
      go.addEventListener("click", () => window.location.assign(S.BUYER_URL));
      host.appendChild(box("inbox-empty notice-bad", el("p", { role: "alert" }, ...bi(ls === "notfound" ? "notFound" : "loadError")),
        el("div", { class: "actions" }, ls === "error" ? retry : null, go)));
      return;
    }
    const t = state.thread;
    const status = S.inboxStatus(t, S.isOpened(t.id));
    const pillKey = { new: "newBadge", opened: "openedBadge", replied: "repliedBadge", accepted: "acceptedBadge", declined: "declinedBadge" }[status];
    const story = S.loadStory();
    const when = story && Number(story.threadId) === Number(t.id) && story.sentAt ? story.sentAt : t.updated_at;
    const item = el("button", { type: "button", class: `inbox-item${status === "new" ? " is-new" : ""}${state.open ? " is-active" : ""}`,
      "aria-current": state.open ? "true" : "false" },
      el("span", { class: "unread-dot", "aria-hidden": "true" }),
      el("span", { class: "item-main" },
        el("span", { class: "item-top" },
          el("strong", {}, ...bi("fromBuyer")),
          el("span", { class: `status-pill st-${status}` }, ...bi(pillKey))),
        el("span", { class: "item-preview", lang: "en", text: S.previewText(t.brief && t.brief.buyer_message_en, 110) }),
        el("span", { class: "item-meta", text: `${artisanName()} · ${new Date(when).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}` })),
      el("span", { class: "item-cta" }, ...bi("openRequest")));
    item.addEventListener("click", openRequest);
    host.appendChild(el("ul", { class: "inbox-list" }, el("li", null, item)));
  }

  // ---------------------------------------------------------------------------------------------
  // The opened request: message, summary + listen, and the reply (the existing desk)
  // ---------------------------------------------------------------------------------------------
  function renderListen() {
    const b = $("listenBtn");
    clear(b);
    const key = state.listenState === "busy" ? "listenBusy" : state.listenState === "playing" ? "stop" : "listen";
    bi(key).forEach((n) => b.appendChild(n));
    b.disabled = state.listenState === "busy" || !(state.summary && state.summary.text);
    b.setAttribute("aria-pressed", state.listenState === "playing" ? "true" : "false");
  }

  function renderSummary() {
    const text = $("summaryText");
    const pts = $("summaryPoints");
    clear(pts);
    $("summaryError").classList.add("hidden");
    text.setAttribute("lang", htmlLang());
    text.classList.toggle("is-loading", state.summaryLoading);
    if (state.summaryLoading) {
      text.textContent = tr("summaryLoading");
    } else if (state.summaryError) {
      text.textContent = "";
      $("summaryErrorText").textContent = tr("summaryError");
      $("summaryError").classList.remove("hidden");
    } else if (state.summary) {
      const summary = DEMO_PANE
        ? state.summary.text
          .replace(/जवाब देने के लिए नीचे माइक दब(?:ाएँ|ाएं|ा)।?/g, "")
          .replace(/to (?:reply|respond),? (?:tap|press|use) the (?:microphone|mic) below\.?/gi, "")
          .trim()
        : state.summary.text;
      text.textContent = summary;
      (state.summary.points || []).forEach((p) => pts.appendChild(el("li", { lang: htmlLang(), text: p })));
    } else {
      text.textContent = "";
    }
    renderListen();
    renderAsk();
  }

  function renderDetail() {
    const section = $("detailSection");
    const shown = !!(state.open && state.thread);
    section.classList.toggle("hidden", !shown);
    $("detailPlaceholder").classList.toggle("hidden", shown || state.loadState !== "ready");
    if (!shown) return;
    $("buyerMessage").textContent = (state.thread.brief && state.thread.brief.buyer_message_en) || "";
    renderFollowups();
    renderAsk();
    $("fullScreenLink").setAttribute("href", S.deskUrl(state.thread.id, false));
    const st = state.thread.status;
    const latestBuyer = buyerQuestions(state.thread).slice(-1)[0];
    const latestBuyerMs = latestBuyer && latestBuyer.at ? Date.parse(latestBuyer.at) : NaN;
    const quotedMs = state.thread.quote && state.thread.quote.confirmed_at_utc ? Date.parse(state.thread.quote.confirmed_at_utc) : NaN;
    const awaitingRevision = Number.isFinite(latestBuyerMs) && Number.isFinite(quotedMs) && latestBuyerMs > quotedMs && st === "quoted";
    const banner = $("doneBanner");
    banner.classList.toggle("hidden", awaitingRevision || (!state.replied && st !== "accepted" && st !== "declined"));
    const titleKey = st === "accepted" ? "buyerAcceptedTitle" : st === "declined" ? "buyerDeclinedTitle" : "replyDoneTitle";
    const bodyKey = st === "accepted" ? "buyerAcceptedBody" : st === "declined" ? "buyerDeclinedBody" : "replyDoneBody";
    setLabel($("doneTitle"), titleKey, true);
    setLabel($("doneBody"), bodyKey, true);
    const orderObj = st === "accepted" && state.thread.quote && state.thread.quote.order;
    const orderUrl = orderObj && orderObj.order_url;
    const orderLink = $("doneOrderLink");
    if (orderUrl) {
      const backTarget = DEMO_PANE ? "/static/two-sided-demo.html" : S.inboxUrl(state.threadId, state.briefId);
      orderLink.setAttribute("href", `${orderUrl}?back=${encodeURIComponent(backTarget)}`);
      orderLink.classList.remove("hidden");
    } else {
      orderLink.classList.add("hidden");
    }
    const waUrl = orderObj && orderObj.whatsapp_url;
    const waLink = $("doneWaLink");
    if (waUrl) {
      waLink.setAttribute("href", waUrl);
      waLink.classList.remove("hidden");
    } else {
      waLink.classList.add("hidden");
    }
    renderSummary();
  }

  // ---------------------------------------------------------------------------------------------
  // Ask the buyer: when the reader says it cannot tell what the buyer's numbers mean, the English question to send back is
  // typed into a box (editable) and goes to the buyer's page through the thread (POST /api/threads/{id}/ask-buyer).
  // ---------------------------------------------------------------------------------------------
  function askedQuestions(thread) {
    return (thread && thread.messages || []).filter((m) => m.kind === "artisan_question");
  }

  function renderAsk() {
    const box = $("askBox");
    const open = !!(state.open && state.thread);
    const question = (state.summary && state.summary.clarify) || "";
    const asked = askedQuestions(state.thread);
    const editable = (!!question && question !== state.askDoneFor) || state.askManualOpen;
    box.classList.toggle("hidden", !open);
    $("askEditor").classList.toggle("hidden", !editable);
    const toggleBtn = $("askToggleBtn");
    if (toggleBtn) {
      toggleBtn.classList.toggle("hidden", !open);
      setLabel(toggleBtn, editable ? "askToggleClose" : "askToggleOpen", false);
    }
    if (!!question && question !== state.askDoneFor && state.askSeed !== question) {   // a new question: type it in (an edit of the same one is left alone)
      $("askText").value = question;
      state.askSeed = question;
      $("askStatus").textContent = "";
    }
    const list = $("askedList");
    clear(list);
    asked.forEach((m) => list.appendChild(el("div", { class: "asked-item" },
      el("span", { class: "en-cap" }, ...bi("askedLabel")), el("span", { lang: "en", text: m.text }))));
  }

  async function sendAsk() {
    const text = $("askText").value.trim();
    if (text.length < 2 || !state.thread) return;
    const button = $("askSendBtn");
    button.disabled = true;
    try {
      state.thread = await S.api(`/api/threads/${state.thread.id}/ask-buyer`, { method: "POST", body: JSON.stringify({ text }) });
      state.askDoneFor = (state.summary && state.summary.clarify) || text;
      state.askManualOpen = false;
      $("askText").value = "";
      $("askStatus").textContent = tr("askSent");
      renderAsk();
    } catch (err) {
      $("askStatus").textContent = tr("askError");
    } finally {
      button.disabled = false;
    }
  }

  async function copyAsk() {
    const box = $("askText");
    try {
      await navigator.clipboard.writeText(box.value);
    } catch (e) {
      box.focus();
      box.select();
      try { document.execCommand("copy"); } catch (err) { /* the text is selected: it can be copied by hand */ }
    }
    $("askStatus").textContent = tr("askCopied");
  }

  function buyerQuestions(thread) {
    return (thread && thread.messages || []).filter((m) => m.role === "buyer" && m.kind === "question");
  }

  function buyerQuestionSignature(thread) {
    return buyerQuestions(thread).map((m) => `${m.at || ""}:${m.text || ""}`).join("|");
  }

  function latestBuyerMessage(thread) {
    const questions = buyerQuestions(thread);
    return questions.length ? questions[questions.length - 1].text : ((thread && thread.brief && thread.brief.buyer_message_en) || "");
  }

  function renderFollowups() {
    const box = $("followupBox");
    const host = $("followupList");
    clear(host);
    const questions = buyerQuestions(state.thread);
    box.classList.toggle("hidden", !questions.length);
    questions.forEach((m) => host.appendChild(el("p", { class: "followup-message", text: m.text })));
  }

  function mountFrame() {
    const host = $("frameHost");
    clear(host);
    const frame = el("iframe", { src: S.deskUrl(state.thread.id, true), title: `${tr("replyTitle")} · ${artisanName()}` });
    frame.setAttribute("allow", "microphone; autoplay; clipboard-write");
    frame.setAttribute("referrerpolicy", "same-origin");
    frame.addEventListener("load", () => {
      if (DEMO_PANE) window.scrollTo({ top: 0, left: 0, behavior: "auto" });
    });
    host.appendChild(frame);
    state.frame = frame;
  }

  function openRequest() {
    if (!state.thread) return;
    // The request is read aloud by itself only the FIRST time it is opened. Coming back to one that was already opened
    // (the browser's Back button, a reload, a restored tab) must not start talking on its own: Listen is one tap away.
    const firstOpen = !S.isOpened(state.thread.id);
    state.open = true;
    S.markOpened(state.thread.id);      // demo signal: the buyer's page shows "opened"
    renderList();
    renderDetail();
    S.reveal($("detailSection"), "detailTitle");
    if (!state.summary) loadSummary({ autoSpeak: firstOpen });
    if (!state.frame) mountFrame();
    startPolling();
  }

  async function loadSummary({ autoSpeak = false } = {}) {
    const message = latestBuyerMessage(state.thread);
    if (!message) return;
    const lang = state.lang;
    state.summary = null;
    state.summaryError = false;
    state.summaryLoading = true;
    renderSummary();
    try {
      const r = await S.api("/api/translate-buyer", {
        method: "POST",
        // record: false = only translate. Reading the same request again (a reload, a language change, a follow-up) must not
        // save another "buyer waiting for a reply" on the artisan's own end.
        body: JSON.stringify({ message, lang, thread_id: state.threadId || null, record: false }),
      });
      if (lang !== state.lang) return; // the language changed while this was loading
      state.summary = { text: r.translated_text || "", points: r.buyer_summary_points || [], lang, clarify: r.clarify_question_en || "" };
    } catch (err) {
      if (lang !== state.lang) return;
      state.summaryError = true;
    } finally {
      if (lang === state.lang) {
        state.summaryLoading = false;
        renderSummary();
        // never start talking in a page nobody is looking at (a hidden tab, or a page that is on its way out)
        if (autoSpeak && state.summary && state.summary.text && !document.hidden) {
          listen({ isAuto: true });
        }
      }
    }
  }

  // ---------------------------------------------------------------------------------------------
  // Listen: /api/tts first, then a browser voice (never the default English voice for Indic text)
  // ---------------------------------------------------------------------------------------------
  function setListen(next) {
    state.listenState = next;
    renderListen();
  }

  function stopSpeaking() {
    state.speakToken += 1;
    if (state.abort) { try { state.abort.abort(); } catch (e) { /* ignore */ } state.abort = null; }
    if (state.audio) { try { state.audio.pause(); } catch (e) { /* ignore */ } state.audio = null; }
    if ("speechSynthesis" in window) { try { window.speechSynthesis.cancel(); } catch (e) { /* ignore */ } }
    if (state.listenState !== "idle") setListen("idle");
  }

  function voices() {
    return "speechSynthesis" in window ? (window.speechSynthesis.getVoices() || []) : [];
  }

  function pickVoice(lang) {
    const locale = (TTS_LOCALES[lang] || "hi-IN").toLowerCase();
    const norm = (v) => v.lang.toLowerCase().replace("_", "-");
    const list = voices();
    const exact = list.find((v) => norm(v).startsWith(locale));
    if (exact) return exact;
    const sub = VOICE_FALLBACK[lang];
    return sub ? (list.find((v) => norm(v).startsWith(sub)) || null) : null;
  }

  function noVoice() {
    setListen("idle");
    $("voiceNote").textContent = tr("noVoice");
    $("voiceNote").classList.remove("hidden");
  }

  function speakInBrowser(text, token) {
    if (!("speechSynthesis" in window)) { noVoice(); return; }
    let started = false;
    const go = () => {
      if (started || token !== state.speakToken) return;
      started = true;
      const voice = pickVoice(state.lang);
      if (!voice) { noVoice(); return; }
      const u = new SpeechSynthesisUtterance(text);
      u.voice = voice;
      u.lang = voice.lang;
      u.rate = 0.95;
      u.onend = () => { if (token === state.speakToken) setListen("idle"); };
      u.onerror = u.onend;
      setListen("playing");
      window.speechSynthesis.speak(u);
    };
    if (voices().length) go();
    else {
      try { window.speechSynthesis.addEventListener("voiceschanged", go, { once: true }); } catch (e) { /* ignore */ }
      setTimeout(go, 700);
    }
  }

  function stopAskMic() {
    if (state.askStartTimer) { clearTimeout(state.askStartTimer); state.askStartTimer = null; }
    if (state.askAudioTimer) { clearTimeout(state.askAudioTimer); state.askAudioTimer = null; }
    if (state.askRec) {
      try { state.askRec.abort(); } catch (e) { /* ignore */ }
      state.askRec = null;
    }
    const btn = $("askMicBtn");
    if (btn) { btn.disabled = false; setLabel(btn, "askMic", false); }
  }

  function stopDeskAudio() {
    try {
      if (state.frame && state.frame.contentWindow) {
        state.frame.contentWindow.postMessage({ type: "stop_desk_mic" }, window.location.origin);
      }
    } catch (e) { /* ignore */ }
  }

  async function listen({ isAuto = false, overrideText = "" } = {}) {
    if (state.listenState === "playing") { stopSpeaking(); return; }
    const rawText = overrideText || (state.summary && state.summary.text);
    const text = !overrideText && rawText && state.summary && state.summary.clarify ? `${rawText} ${tr("askVoiceTip")}` : rawText;
    if (!text || state.listenState === "busy") return;
    stopAskMic();
    stopDeskAudio();
    $("voiceNote").classList.add("hidden");
    state.speakToken += 1;
    const token = state.speakToken;
    setListen("busy");
    state.abort = typeof AbortController !== "undefined" ? new AbortController() : null;
    try {
      const res = await fetch("/api/tts", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Device-Id": S.getDeviceId() },
        body: JSON.stringify({ text, lang: state.lang }),
        signal: state.abort ? state.abort.signal : undefined,
      });
      if (!res.ok) throw new Error("tts unavailable");
      const blob = await res.blob();
      if (token !== state.speakToken) return;
      if (!blob.size) throw new Error("empty audio");
      const url = URL.createObjectURL(blob);
      const audio = new Audio(url);
      state.audio = audio;
      const done = () => { URL.revokeObjectURL(url); if (token === state.speakToken) { state.audio = null; setListen("idle"); } };
      audio.onended = done;
      audio.onerror = done;
      setListen("playing");
      await audio.play();
    } catch (err) {
      if (token !== state.speakToken) return;
      if (err && err.name === "AbortError") return;
      if (isAuto && err && err.name === "NotAllowedError") {
        state.audio = null;
        setListen("idle");
        return;
      }
      speakInBrowser(text, token);
    }
  }

  // ---------------------------------------------------------------------------------------------
  // The reply was confirmed in the desk: tell the artisan, and let the buyer's tab know
  // ---------------------------------------------------------------------------------------------
  function onReplySent() {
    state.replied = true;
    S.markReplied(state.thread.id);
    renderList();
    renderDetail();
    const banner = $("doneBanner");
    try { banner.scrollIntoView({ behavior: S.reduceMotion() ? "auto" : "smooth", block: "nearest" }); } catch (e) { /* ignore */ }
  }

  // Only our own origin AND our own reply frame may tell us a quote was sent, or that the mic was tapped and we must go quiet
  // (anything else is ignored).
  window.addEventListener("message", (event) => {
    if (event.origin !== window.location.origin) return;
    if (!state.frame || event.source !== state.frame.contentWindow) return;
    const d = event.data;
    if (d && typeof d === "object" && d.type === "stop_speech") {
      stopSpeaking();
      stopAskMic();
      state.askBusyUntil = Date.now() + 500;
      return;
    }     // the artisan tapped the mic in the reply desk
    if (d && typeof d === "object" && d.type === "prefill_question") {
      if (!state.thread || Number(d.thread_id) !== Number(state.thread.id)) return;
      state.askManualOpen = true;
      $("askText").value = String(d.text || "").trim();
      $("askStatus").textContent = "";
      renderAsk();
      try { $("askBox").scrollIntoView({ behavior: S.reduceMotion() ? "auto" : "smooth", block: "nearest" }); } catch (e) { /* ignore */ }
      return;
    }
    if (d && typeof d === "object" && d.type === "question_sent") {
      if (!state.thread || Number(d.thread_id) !== Number(state.thread.id)) return;
      state.askManualOpen = false;
      $("askText").value = "";
      $("askStatus").textContent = tr("askSent");
      refreshThread();
      return;
    }
    if (!d || typeof d !== "object" || d.type !== "thread_quote") return;
    if (!state.thread || Number(d.thread_id) !== Number(state.thread.id)) return;
    refreshThread().then(onReplySent);
  });

  function startPolling() {
    stopPolling();
    state.poller = setInterval(() => { if (!document.hidden) refreshThread(); }, 3000);
  }
  function stopPolling() {
    if (state.poller) clearInterval(state.poller);
    state.poller = null;
  }

  async function refreshThread() {
    if (!state.threadId) return;
    try {
      const oldSig = state.buyerMessageSig;
      const oldStatus = state.thread && state.thread.status;
      const t = await S.api(`/api/threads/${state.threadId}`);
      state.thread = t;
      state.replied = isReplied(t);
      const nextSig = buyerQuestionSignature(t);
      const newQuestion = nextSig !== oldSig && nextSig;
      state.buyerMessageSig = nextSig;
      renderList();
      if (state.open) renderDetail();
      if (newQuestion && state.open) {
        state.summary = null;
        loadSummary({ autoSpeak: true });
        const newest = latestBuyerMessage(t);
        if (state.frame && state.frame.contentWindow) {
          state.frame.contentWindow.postMessage({ type: "buyer_message", text: newest }, window.location.origin);
        }
        try { $("followupBox").scrollIntoView({ behavior: S.reduceMotion() ? "auto" : "smooth", block: "nearest" }); } catch (e) { /* ignore */ }
        say("New buyer follow-up received.");
      }
      if (oldStatus !== t.status && ["accepted", "declined"].includes(t.status)) {
        try { $("doneBanner").scrollIntoView({ behavior: S.reduceMotion() ? "auto" : "smooth", block: "nearest" }); } catch (e) { /* ignore */ }
      }
      if (["accepted", "declined"].includes(t.status)) stopPolling();
    } catch (err) { /* keep what is on screen; the next tick tries again */ }
  }

  // ---------------------------------------------------------------------------------------------
  // Switching roles
  // ---------------------------------------------------------------------------------------------
  function backToBuyer() {
    if (hasOpener()) {
      // Opened as a second tab: the buyer view is still open in the first one, so do not close anything.
      try { window.opener.focus(); } catch (e) { /* the browser may not allow it */ }
      say("backHint");
      return;
    }
    window.location.assign(S.BUYER_URL);   // same-tab fallback: the buyer view restores the saved request
  }

  // ---------------------------------------------------------------------------------------------
  // Loading
  // ---------------------------------------------------------------------------------------------
  function resetView() {
    stopSpeaking();
    stopAskMic();
    stopPolling();
    Object.assign(state, { open: false, summary: null, summaryError: false, summaryLoading: false, frame: null, replied: false, thread: null, askSeed: "", askDoneFor: "" });
    clear($("frameHost"));
    $("doneBanner").classList.add("hidden");
    $("voiceNote").classList.add("hidden");
  }

  async function load(ids) {
    if (ids) { state.threadId = ids.threadId; state.briefId = ids.briefId; }
    state.loadState = "loading";
    applyLanguage();
    if (state.threadId === null) { state.loadState = "empty"; applyLanguage(); return; }
    try {
      state.thread = await S.api(`/api/threads/${state.threadId}`);
      state.buyerMessageSig = buyerQuestionSignature(state.thread);
      state.replied = isReplied(state.thread);
      state.loadState = "ready";
    } catch (err) {
      state.loadState = err && err.status === 404 ? "notfound" : "error";
    }
    applyLanguage();
    if (DEMO_PANE && state.thread) openRequest();
  }

  function initialIds() {
    const params = new URLSearchParams(window.location.search);
    let threadId = S.parseId(params.get("thread"));
    let briefId = S.parseId(params.get("brief"));
    const story = S.loadStory();
    if (threadId === null && story) { threadId = Number(story.threadId); briefId = Number(story.briefId); }
    return { threadId, briefId };
  }

  function speakAskQuestion() {
    if (state.askRec) { stopAskMic(); return; }
    if (Date.now() < state.askBusyUntil) return;
    const Rec = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!Rec) {
      $("askText").focus();
      $("askStatus").textContent = tr("askHint");
      return;
    }
    stopSpeaking();
    stopDeskAudio();
    const btn = $("askMicBtn");
    setLabel(btn, "askMicBusy", false);
    state.askBusyUntil = Date.now() + 600;
    const rec = new Rec();
    rec.lang = TTS_LOCALES[state.lang] || "hi-IN";
    rec.interimResults = false;
    rec.maxAlternatives = 1;
    state.askRec = rec;
    let done = false;
    const finish = () => {
      if (done) return;
      done = true;
      if (state.askRec === rec) state.askRec = null;
      btn.disabled = false;
      setLabel(btn, "askMic", false);
    };
    rec.onresult = async (ev) => {
      const spoken = (ev.results && ev.results[0] && ev.results[0][0] && ev.results[0][0].transcript) || "";
      finish();
      if (!spoken.trim()) return;
      state.askManualOpen = true;
      try {
        const res = await S.api("/api/draft", {
          method: "POST",
          body: JSON.stringify({ transcript: spoken.trim(), lang: state.lang }),
        });
        const q = (res.entities && res.entities.question_text) || spoken.trim();
        $("askText").value = q;
        $("askStatus").textContent = tr("askHint");
        renderAsk();
        const readback = res.local_readback || res.hindi_readback || "";
        // Pause briefly so the hardware mic releases before speaker read-back starts
        if (readback) {
          state.askAudioTimer = setTimeout(() => { state.askAudioTimer = null; listen({ overrideText: readback }); }, 350);
        }
      } catch (e) {
        $("askText").value = spoken.trim();
      }
    };
    rec.onerror = finish;
    rec.onend = finish;
    // Brief delay gives any active desk mic/speaker time to release cleanly before opening this mic
    state.askStartTimer = setTimeout(() => {
      state.askStartTimer = null;
      if (state.askRec !== rec) return;
      try { rec.start(); } catch (e) { finish(); }
    }, 250);
  }

  function init() {
    renderLangPills();
    $("listenBtn").addEventListener("click", () => listen());
    $("summaryRetry").addEventListener("click", () => loadSummary({ autoSpeak: true }));
    $("askSendBtn").addEventListener("click", sendAsk);
    $("askCopyBtn").addEventListener("click", copyAsk);
    $("askMicBtn").addEventListener("click", speakAskQuestion);
    $("askToggleBtn").addEventListener("click", () => {
      state.askManualOpen = !state.askManualOpen;
      renderAsk();
      if (state.askManualOpen) $("askText").focus();
    });
    $("backBuyerBtn").addEventListener("click", backToBuyer);
    $("doneBackBtn").addEventListener("click", backToBuyer);

    // A new request from the buyer view (or "Start over") replaces what this tab shows.
    window.addEventListener("storage", (e) => {
      if (e.key !== S.KEYS.story) return;
      const story = S.loadStory();
      resetView();
      if (story) {
        try { window.history.replaceState(null, "", S.inboxUrl(story.threadId, story.briefId)); } catch (err) { /* ignore */ }
        load({ threadId: Number(story.threadId), briefId: Number(story.briefId) });
      } else {
        load({ threadId: null, briefId: null });
      }
    });
    document.addEventListener("visibilitychange", () => { if (!document.hidden && state.thread) refreshThread(); });
    // Leaving the page (a link, Back, closing the tab) silences it, also when the browser keeps the page for a quick return
    window.addEventListener("pagehide", stopSpeaking);

    load(initialIds());
  }

  init();
})();
