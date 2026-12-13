(function () {
  "use strict";
  // The artisan's own end (/artisan): who is waiting for a reply, the buyers, the confirmed orders.
  // One read (GET /api/artisan/overview) feeds the whole page; the only write is the buyer's details (PUT /api/deals/{id}/buyer).
  // Everything that came from a buyer is put on the page as text, never as markup. hi / mr / hr / gu are pending native review.

  const LANGS = [
    { code: "hi", label: "हिंदी" }, { code: "mr", label: "मराठी" }, { code: "hr", label: "हरियाणवी" },
    { code: "gu", label: "ગુજરાતી" }, { code: "en", label: "English" },
  ];

  const I18N = {
    en: {
      title: "My work", idMissing: "Add your name and place", deskLink: "🎙 Desk", shopLink: "🏪 My Shop",
      statWaiting: "Waiting for your reply", statOrders: "Orders confirmed", statValue: "Confirmed value", statBuyers: "Buyers", statSample: "+{n} sample",
      tabToday: "Today", tabBuyers: "Buyers", tabOrders: "Orders",
      needsReply: "Needs your reply", upToDate: "Nothing is waiting. You are up to date.", latestOrders: "Latest orders",
      noBuyers: "No buyers yet. Paste or speak a buyer's message in the desk to start.",
      noOrders: "No confirmed orders yet. When a buyer agrees to a quote you confirmed, it appears here.",
      reply: "Reply", open: "Open", replyByVoice: "🎙 Reply to a buyer by voice", openProforma: "Open proforma", back: "← Back",
      save: "Save", saved: "Saved", retry: "Try again", loadError: "Could not load your work. Check the connection.",
      chipWaiting: "Reply needed", chipNegotiating: "Negotiating", chipConfirmed: "Confirmed",
      asked: "Asked for", perPiece: "per piece", inTotal: "in total", by: "by", messages: "Messages: {n}", ordersLine: "Orders: {n} · {total}", ordersCount: "Orders: {n}",
      buyerDetails: "Buyer details", fName: "Name or company", fPlace: "City or country", fNote: "Your note",
      keptHere: "Typed by you and kept only on this phone. Nobody checks it.",
      conversation: "Conversation", youWord: "You", buyerWord: "Buyer", ordersWith: "Orders with this buyer", noOrdersWith: "No orders with this buyer yet.",
      deliveryBy: "Delivery by", leadTime: "Lead time", receipt: "Receipt", receiptOk: "Receipt checked ✓", receiptBad: "Receipt does not match",
      each: "each", total: "total",
      sampleNote: "Orders marked SIMULATED or SAMPLE come from the sample demo, not from a real trade.",
      listen: "🔊 Listen", listening: "🔊 Speaking...", readNewBuyer: "📥 Read new buyer message", seeBuyers: "See all buyers ({n})",
    },
    hi: {
      title: "मेरा काम", idMissing: "अपना नाम और जगह जोड़ें", deskLink: "🎙 डेस्क", shopLink: "🏪 मेरी दुकान",
      statWaiting: "आपके जवाब का इंतज़ार", statOrders: "पक्के ऑर्डर", statValue: "पक्की कुल रकम", statBuyers: "खरीदार", statSample: "+{n} नमूना",
      tabToday: "आज", tabBuyers: "खरीदार", tabOrders: "ऑर्डर",
      needsReply: "जवाब देना बाकी है", upToDate: "कुछ भी बाकी नहीं है। सब जवाब दिए जा चुके हैं।", latestOrders: "ताज़ा ऑर्डर",
      noBuyers: "अभी कोई खरीदार नहीं। शुरू करने के लिए डेस्क में खरीदार का संदेश चिपकाएँ या बोलें।",
      noOrders: "अभी कोई पक्का ऑर्डर नहीं। जब खरीदार आपके पक्के किए कोटेशन पर हाँ करेगा, वह यहाँ दिखेगा।",
      reply: "जवाब दें", open: "खोलें", replyByVoice: "🎙 बोलकर खरीदार को जवाब दें", openProforma: "प्रोफॉर्मा खोलें", back: "← वापस",
      save: "सेव करें", saved: "सेव हो गया", retry: "फिर कोशिश करें", loadError: "आपका काम लोड नहीं हो सका। कनेक्शन जाँचें।",
      chipWaiting: "जवाब बाकी", chipNegotiating: "बातचीत जारी", chipConfirmed: "पक्का",
      asked: "माँगा है", perPiece: "प्रति पीस", inTotal: "कुल", by: "तक", messages: "संदेश: {n}", ordersLine: "ऑर्डर: {n} · {total}", ordersCount: "ऑर्डर: {n}",
      buyerDetails: "खरीदार की जानकारी", fName: "नाम या कंपनी", fPlace: "शहर या देश", fNote: "आपका नोट",
      keptHere: "आपने लिखा है और सिर्फ़ इसी फ़ोन में रहता है। इसे कोई जाँचता नहीं।",
      conversation: "बातचीत", youWord: "आप", buyerWord: "खरीदार", ordersWith: "इस खरीदार के ऑर्डर", noOrdersWith: "इस खरीदार से अभी कोई ऑर्डर नहीं।",
      deliveryBy: "डिलीवरी की तारीख", leadTime: "समय", receipt: "रसीद", receiptOk: "रसीद ठीक है ✓", receiptBad: "रसीद मेल नहीं खाती",
      each: "प्रति पीस", total: "कुल",
      sampleNote: "SIMULATED या SAMPLE वाले ऑर्डर सैंपल डेमो के हैं, असली सौदे के नहीं।",
      listen: "🔊 सुनें", listening: "🔊 बोल रहा है...", readNewBuyer: "📥 नया खरीदार संदेश पढ़ें", seeBuyers: "सभी खरीदार देखें ({n})",
    },
    mr: {
      title: "माझे काम", idMissing: "तुमचे नाव आणि ठिकाण जोडा", deskLink: "🎙 डेस्क", shopLink: "🏪 माझी दुकान",
      statWaiting: "तुमच्या उत्तराची वाट पाहत आहेत", statOrders: "पक्क्या ऑर्डर", statValue: "पक्की एकूण रक्कम", statBuyers: "खरेदीदार", statSample: "+{n} नमुना",
      tabToday: "आज", tabBuyers: "खरेदीदार", tabOrders: "ऑर्डर",
      needsReply: "उत्तर द्यायचे बाकी", upToDate: "काही बाकी नाही. सर्व उत्तरे दिली आहेत.", latestOrders: "ताज्या ऑर्डर",
      noBuyers: "अजून खरेदीदार नाहीत. सुरू करण्यासाठी डेस्कमध्ये खरेदीदाराचा संदेश पेस्ट करा किंवा बोला.",
      noOrders: "अजून पक्की ऑर्डर नाही. खरेदीदाराने तुम्ही पक्क्या केलेल्या कोटेशनला होकार दिला की ती इथे दिसेल.",
      reply: "उत्तर द्या", open: "उघडा", replyByVoice: "🎙 बोलून खरेदीदाराला उत्तर द्या", openProforma: "प्रोफॉर्मा उघडा", back: "← मागे",
      save: "सेव्ह करा", saved: "सेव्ह झाले", retry: "पुन्हा प्रयत्न करा", loadError: "तुमचे काम लोड होऊ शकले नाही. कनेक्शन तपासा.",
      chipWaiting: "उत्तर बाकी", chipNegotiating: "बोलणी सुरू", chipConfirmed: "पक्के",
      asked: "मागितले आहे", perPiece: "प्रति नग", inTotal: "एकूण", by: "पर्यंत", messages: "संदेश: {n}", ordersLine: "ऑर्डर: {n} · {total}", ordersCount: "ऑर्डर: {n}",
      buyerDetails: "खरेदीदाराची माहिती", fName: "नाव किंवा कंपनी", fPlace: "शहर किंवा देश", fNote: "तुमची नोंद",
      keptHere: "तुम्ही लिहिले आहे आणि फक्त याच फोनमध्ये राहते. ते कोणी तपासत नाही.",
      conversation: "संभाषण", youWord: "तुम्ही", buyerWord: "खरेदीदार", ordersWith: "या खरेदीदाराच्या ऑर्डर", noOrdersWith: "या खरेदीदाराकडून अजून ऑर्डर नाही.",
      deliveryBy: "डिलिव्हरी तारीख", leadTime: "वेळ", receipt: "पावती", receiptOk: "पावती बरोबर ✓", receiptBad: "पावती जुळत नाही",
      each: "प्रति नग", total: "एकूण",
      sampleNote: "SIMULATED किंवा SAMPLE असलेल्या ऑर्डर नमुना डेमोच्या आहेत, खऱ्या व्यवहाराच्या नाहीत.",
      listen: "🔊 ऐका", listening: "🔊 बोलत आहे...", readNewBuyer: "📥 नवीन खरेदीदार संदेश वाचा", seeBuyers: "सर्व खरेदीदार पहा ({n})",
    },
    hr: {
      title: "मेरा काम", idMissing: "अपणा नाम अर जगह जोड़ ले", deskLink: "🎙 डेस्क", shopLink: "🏪 म्हारी दुकान",
      statWaiting: "थारे जवाब की उडीक", statOrders: "पक्के ऑर्डर", statValue: "पक्की कुल रकम", statBuyers: "खरीदार", statSample: "+{n} नमूना",
      tabToday: "आज", tabBuyers: "खरीदार", tabOrders: "ऑर्डर",
      needsReply: "जवाब देणा बाकी सै", upToDate: "कुछ बाकी कोनी। सारे जवाब दे दिए।", latestOrders: "ताज़े ऑर्डर",
      noBuyers: "अभी कोई खरीदार कोनी। शुरू करण नै डेस्क में खरीदार का संदेश चिपका या बोल।",
      noOrders: "अभी कोई पक्का ऑर्डर कोनी। जद खरीदार थारे पक्के कोटेशन पै हाँ कर देगा, यो अड़े दीखैगा।",
      reply: "जवाब दे", open: "खोल", replyByVoice: "🎙 बोलकै खरीदार नै जवाब दे", openProforma: "प्रोफॉर्मा खोल", back: "← पाछै",
      save: "सेव करो", saved: "सेव हो गया", retry: "फेर कोशिश करो", loadError: "थारा काम लोड कोनी हो सक्या। कनेक्शन देख ले।",
      chipWaiting: "जवाब बाकी", chipNegotiating: "बातचीत चाल रही", chipConfirmed: "पक्का",
      asked: "माँग्या सै", perPiece: "प्रति पीस", inTotal: "कुल", by: "तक", messages: "संदेश: {n}", ordersLine: "ऑर्डर: {n} · {total}", ordersCount: "ऑर्डर: {n}",
      buyerDetails: "खरीदार की जाणकारी", fName: "नाम या कंपनी", fPlace: "शहर या देस", fNote: "थारा नोट",
      keptHere: "थमनै लिख्या सै अर सिर्फ इसे फोन में रहवै सै। इसनै कोई जाँचै कोनी।",
      conversation: "बातचीत", youWord: "थम", buyerWord: "खरीदार", ordersWith: "इस खरीदार के ऑर्डर", noOrdersWith: "इस खरीदार तै अभी कोई ऑर्डर कोनी।",
      deliveryBy: "डिलीवरी की तारीख", leadTime: "टेम", receipt: "रसीद", receiptOk: "रसीद ठीक सै ✓", receiptBad: "रसीद मेल कोनी खांदी",
      each: "प्रति पीस", total: "कुल",
      sampleNote: "SIMULATED या SAMPLE आळे ऑर्डर सैंपल डेमो के सै, असली सौदे के कोनी।",
      listen: "🔊 सुणो", listening: "🔊 बोल रह्या सै...", readNewBuyer: "📥 नया खरीदार संदेस पढ़ो", seeBuyers: "सारे खरीदार देखो ({n})",
    },
    gu: {
      title: "મારું કામ", idMissing: "તમારું નામ અને જગ્યા ઉમેરો", deskLink: "🎙 ડેસ્ક", shopLink: "🏪 મારી દુકાન",
      statWaiting: "તમારા જવાબની રાહ", statOrders: "પાકા ઓર્ડર", statValue: "પાકી કુલ રકમ", statBuyers: "ખરીદદારો", statSample: "+{n} નમૂનો",
      tabToday: "આજે", tabBuyers: "ખરીદદારો", tabOrders: "ઓર્ડર",
      needsReply: "જવાબ આપવાનો બાકી છે", upToDate: "કશું બાકી નથી. બધા જવાબ અપાઈ ગયા છે.", latestOrders: "તાજા ઓર્ડર",
      noBuyers: "હજી કોઈ ખરીદદાર નથી. શરૂ કરવા ડેસ્કમાં ખરીદદારનો સંદેશ પેસ્ટ કરો અથવા બોલો.",
      noOrders: "હજી કોઈ પાક્કો ઓર્ડર નથી. ખરીદદાર તમે પાક્કા કરેલા કોટેશન પર હા કહેશે ત્યારે તે અહીં દેખાશે.",
      reply: "જવાબ આપો", open: "ખોલો", replyByVoice: "🎙 બોલીને ખરીદદારને જવાબ આપો", openProforma: "પ્રોફોર્મા ખોલો", back: "← પાછા",
      save: "સેવ કરો", saved: "સેવ થયું", retry: "ફરી પ્રયત્ન કરો", loadError: "તમારું કામ લોડ થઈ શક્યું નથી. કનેક્શન તપાસો.",
      chipWaiting: "જવાબ બાકી", chipNegotiating: "વાતચીત ચાલુ", chipConfirmed: "પાક્કું",
      asked: "માંગ્યું છે", perPiece: "પ્રતિ પીસ", inTotal: "કુલ", by: "સુધી", messages: "સંદેશ: {n}", ordersLine: "ઓર્ડર: {n} · {total}", ordersCount: "ઓર્ડર: {n}",
      buyerDetails: "ખરીદદારની માહિતી", fName: "નામ અથવા કંપની", fPlace: "શહેર અથવા દેશ", fNote: "તમારી નોંધ",
      keptHere: "તમે લખેલું છે અને ફક્ત આ ફોનમાં જ રહે છે. તેને કોઈ તપાસતું નથી.",
      conversation: "વાતચીત", youWord: "તમે", buyerWord: "ખરીદદાર", ordersWith: "આ ખરીદદારના ઓર્ડર", noOrdersWith: "આ ખરીદદાર સાથે હજી કોઈ ઓર્ડર નથી.",
      deliveryBy: "ડિલિવરીની તારીખ", leadTime: "સમય", receipt: "રસીદ", receiptOk: "રસીદ બરાબર ✓", receiptBad: "રસીદ મળતી નથી",
      each: "પ્રતિ પીસ", total: "કુલ",
      sampleNote: "SIMULATED અથવા SAMPLE વાળા ઓર્ડર નમૂનાના ડેમોના છે, સાચા વેપારના નથી.",
      listen: "🔊 સાંભળો", listening: "🔊 બોલી રહ્યું છે...", readNewBuyer: "📥 નવો ખરીદદાર સંદેશ વાંચો", seeBuyers: "બધા ખરીદદારો જુઓ ({n})",
    },
  };
  const LOCALE = { hi: "hi-IN", mr: "mr-IN", hr: "hi-IN", gu: "gu-IN", en: "en-IN" };

  const state = { lang: "hi", data: null, tab: "today", openDeal: null, detail: null, loading: false };
  const $ = (id) => document.getElementById(id);

  function tr(key, vars) {
    const pack = I18N[state.lang] || I18N.en;
    let text = pack[key] !== undefined ? pack[key] : I18N.en[key] || key;
    Object.entries(vars || {}).forEach(([k, v]) => { text = text.split(`{${k}}`).join(String(v)); });
    return text;
  }
  function el(tag, attrs, ...kids) {
    const node = document.createElement(tag);
    Object.entries(attrs || {}).forEach(([k, v]) => {
      if (v === null || v === undefined || v === false) return;
      if (k === "class") node.className = v;
      else if (k === "text") node.textContent = v;
      else if (k.startsWith("data-") || k === "role" || k === "type" || k === "for" || k === "lang" || k.startsWith("aria-")) node.setAttribute(k, v);
      else node[k] = v;
    });
    kids.flat().forEach((kid) => {
      if (kid === null || kid === undefined || kid === false) return;
      node.appendChild(typeof kid === "string" || typeof kid === "number" ? document.createTextNode(String(kid)) : kid);
    });
    return node;
  }
  function clear(node) { while (node.firstChild) node.removeChild(node.firstChild); }
  function say(text) { const s = $("arStatus"); if (s) s.textContent = text; }

  function deviceId() {
    try {
      let id = localStorage.getItem("vyaparDeviceId");
      if (!id) {
        id = typeof crypto !== "undefined" && crypto.randomUUID ? crypto.randomUUID() : `vv-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
        localStorage.setItem("vyaparDeviceId", id);
      }
      return id;
    } catch (e) { return "vv-no-storage"; }
  }
  async function api(path, options) {
    const res = await fetch(path, Object.assign({}, options, {
      headers: Object.assign({ "Content-Type": "application/json", "X-Device-Id": deviceId() }, (options && options.headers) || {}),
    }));
    if (!res.ok) { const err = new Error(`HTTP ${res.status}`); err.status = res.status; throw err; }
    return res.json();
  }

  function inr(n) { return `₹${Math.round(Number(n) || 0).toLocaleString("en-IN")}`; }
  function dateOf(iso) {
    const d = new Date(iso);
    if (!iso || Number.isNaN(d.getTime())) return "";
    try { return d.toLocaleDateString(LOCALE[state.lang] || "en-IN", { day: "numeric", month: "short" }); } catch (e) { return ""; }
  }
  function saveLang(code) { try { localStorage.setItem("vyaparLang", code); } catch (e) { /* ignore */ } }
  function loadLang() {
    let saved = "hi";
    try { saved = localStorage.getItem("vyaparLang") || "hi"; } catch (e) { /* ignore */ }
    return I18N[saved] ? saved : "hi";   // the desk also has beta languages: those open here in Hindi
  }

  // ---------------------------------------------------------------------------------------------
  // Pieces
  // ---------------------------------------------------------------------------------------------
  function askedLine(asked) {
    if (!asked || !Object.keys(asked).length) return "";
    const parts = [];
    if (asked.product && !asked.quantity) parts.push(asked.product);
    if (asked.quantity) parts.push(asked.quantity);
    if (asked.price) parts.push(`${asked.price} ${asked.price_scope === "total" ? tr("inTotal") : tr("perPiece")}`);
    if (asked.deadline) parts.push(`${tr("by")} ${asked.deadline}`);
    return parts.length ? `${tr("asked")}: ${parts.join(" · ")}` : "";
  }
  function statusChip(b) {
    if (b.sample) return el("span", { class: "ar-chip sim", text: "SAMPLE" });
    if (b.needs_reply) return el("span", { class: "ar-chip waiting", text: tr("chipWaiting") });
    if (b.status === "confirmed") return el("span", { class: "ar-chip confirmed", text: tr("chipConfirmed") });
    return el("span", { class: "ar-chip negotiating", text: tr("chipNegotiating") });
  }
  function replyHref(dealId) { return `/app?deal=${encodeURIComponent(dealId)}`; }

  let activeAudio = null;
  let speakingBtn = null;
  function stopAudio() {
    if (activeAudio) { try { activeAudio.pause(); activeAudio.src = ""; } catch (e) { /* ignore */ } activeAudio = null; }
    try { if (window.speechSynthesis) window.speechSynthesis.cancel(); } catch (e) { /* ignore */ }
    if (speakingBtn) { speakingBtn.textContent = tr("listen"); speakingBtn = null; }
  }
  function speakWithBrowser(text, onEnd) {
    try {
      if (!window.speechSynthesis) { onEnd(); return; }
      const u = new SpeechSynthesisUtterance(text);
      u.lang = LOCALE[state.lang] || "hi-IN";
      u.onend = onEnd;
      u.onerror = onEnd;
      window.speechSynthesis.speak(u);
    } catch (e) { onEnd(); }
  }
  async function speakSummary(text, btn) {
    if (!text) return;
    if (speakingBtn === btn) { stopAudio(); return; }
    stopAudio();
    speakingBtn = btn;
    btn.textContent = tr("listening");
    const done = () => { if (speakingBtn === btn) { btn.textContent = tr("listen"); speakingBtn = null; } };
    try {
      const res = await fetch("/api/tts", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Device-Id": deviceId() },
        body: JSON.stringify({ text: String(text).slice(0, 1200), lang: state.lang === "hr" ? "hi" : state.lang }),
      });
      if (!res.ok) throw new Error("tts");
      const url = URL.createObjectURL(await res.blob());
      const audio = new Audio(url);
      activeAudio = audio;
      const cleanup = () => { URL.revokeObjectURL(url); if (activeAudio === audio) activeAudio = null; done(); };
      audio.onended = cleanup;
      audio.onerror = () => { cleanup(); speakWithBrowser(text, done); };
      await audio.play();
    } catch (e) {
      speakWithBrowser(text, done);
    }
  }
  function listenButton(text) {
    const btn = el("button", { type: "button", class: "btn btn-small btn-secondary", text: tr("listen") });
    btn.addEventListener("click", () => speakSummary(text, btn));
    return btn;
  }

  function buyerCard(b) {
    const where = [b.buyer_place, dateOf(b.updated_at)].filter(Boolean).join(" · ");
    const open = el("button", { type: "button", class: "btn btn-small btn-secondary", text: tr("open") });
    open.addEventListener("click", () => { stopAudio(); openBuyer(b.deal_id); });
    const meta = [tr("messages", { n: b.message_count })];
    if (b.orders) meta.push(b.orders_total_inr > 0 ? tr("ordersLine", { n: b.orders, total: inr(b.orders_total_inr) }) : tr("ordersCount", { n: b.orders }));
    const preview = (state.lang !== "en" && b.last_text_local) ? b.last_text_local : b.last_text;
    const orig = (state.lang !== "en" && b.last_text_local && b.last_text && b.last_text_local !== b.last_text) ? b.last_text : "";
    const speakText = preview || askedLine(b.asked) || b.last_text;
    const reply = el("a", { class: "btn btn-small btn-confirm", href: replyHref(b.deal_id), text: tr("reply") });
    reply.addEventListener("click", stopAudio);
    return el("article", { class: `ar-card ar-buyer${b.needs_reply ? " is-waiting" : ""}`, "data-deal": String(b.deal_id) },
      el("div", { class: "ar-card-head" }, el("strong", { text: b.label }), statusChip(b)),
      where ? el("p", { class: "ar-sub", text: where }) : null,
      preview ? el("p", { class: "ar-last", text: preview }) : null,
      orig ? el("p", { class: "ar-last-orig", text: orig }) : null,
      askedLine(b.asked) ? el("p", { class: "ar-asked", text: askedLine(b.asked) }) : null,
      el("p", { class: "ar-meta", text: meta.join(" · ") }),
      el("div", { class: "ar-actions" },
        reply, speakText ? listenButton(speakText) : null, open));
  }

  function orderCard(o) {
    const money = [];
    if (o.quantity) money.push(String(o.quantity));
    if (o.unit_price_display) money.push(`${o.unit_price_display} ${tr("each")}`);
    if (o.formatted_total) money.push(`${o.formatted_total} ${tr("total")}`);
    const when = [o.lead_time ? `${tr("leadTime")}: ${o.lead_time}` : "", o.delivery_by ? `${tr("deliveryBy")}: ${o.delivery_by}` : ""].filter(Boolean).join(" · ");
    return el("article", { class: "ar-card ar-order", "data-order": String(o.order_id).slice(0, 8) },
      el("div", { class: "ar-card-head" }, el("strong", { text: o.product }),
        o.simulated ? el("span", { class: "ar-chip sim", text: "SIMULATED" })
          : o.sample ? el("span", { class: "ar-chip sim", text: "SAMPLE" })
          : el("span", { class: "ar-chip confirmed", text: tr("chipConfirmed") })),
      o.buyer_label ? el("p", { class: "ar-sub", text: o.buyer_label }) : null,
      el("p", { class: "ar-asked", text: money.join(" · ") }),
      when ? el("p", { class: "ar-meta", text: when }) : null,
      el("p", { class: "ar-meta" }, `${tr("receipt")} ${o.receipt_ref || ""} `,
        el("span", { class: `ar-chip ${o.verified ? "confirmed" : "bad"}`, text: o.verified ? tr("receiptOk") : tr("receiptBad") }),
        ` ${dateOf(o.created_at)}`),
      el("div", { class: "ar-actions" },
        el("a", { class: "btn btn-small btn-secondary", href: `${o.order_url}?back=${encodeURIComponent("/artisan")}`, text: tr("openProforma") })));
  }

  // ---------------------------------------------------------------------------------------------
  // Screens
  // ---------------------------------------------------------------------------------------------
  function renderChrome() {
    document.documentElement.setAttribute("lang", state.lang === "hr" ? "hi" : state.lang);
    document.title = `Vyapar-Voice — ${tr("title")}`;
    $("arTitle").textContent = tr("title");
    $("arDeskLink").textContent = tr("deskLink");
    $("arShopLink").textContent = tr("shopLink");
    $("arTabToday").textContent = tr("tabToday");
    $("arTabBuyers").textContent = tr("tabBuyers");
    $("arTabOrders").textContent = tr("tabOrders");
    $("arReplyBtn").textContent = tr("replyByVoice");
    $("arRetry").textContent = tr("retry");
    $("arErrorText").textContent = tr("loadError");
    const note = $("arSampleNote");
    note.textContent = tr("sampleNote");
    note.classList.toggle("hidden", !(state.data && state.data.orders.some((o) => o.simulated)));
    clear($("arLangs"));
    LANGS.forEach((l) => {
      const pill = el("button", { type: "button", class: `lang-pill${l.code === state.lang ? " active" : ""}`, role: "radio", "aria-checked": String(l.code === state.lang), "data-lang": l.code, text: l.label });
      pill.addEventListener("click", () => { stopAudio(); state.lang = l.code; saveLang(l.code); renderAll(); });
      $("arLangs").appendChild(pill);
    });
  }

  function renderIdentity() {
    const box = $("arIdentity");
    clear(box);
    const p = state.data && state.data.profile;
    if (p && (p.name || p.place)) box.textContent = [p.name, p.place].filter(Boolean).join(" · ");
    else box.appendChild(el("a", { href: "/app?tab=shop", text: tr("idMissing") }));
  }

  function renderStats() {
    const box = $("arStats");
    clear(box);
    const s = (state.data && state.data.summary) || { buyers: 0, sample_buyers: 0, needs_reply: 0, orders: 0, orders_total_inr: 0, simulated_orders: 0 };
    const tile = (n, label, extra, alert) => el("div", { class: `ar-stat${alert ? " is-alert" : ""}` },
      el("div", { class: "ar-stat-n", text: String(n) }), el("div", { class: "ar-stat-l", text: label }), extra ? el("div", { class: "ar-stat-x", text: extra }) : null);
    box.append(
      tile(s.needs_reply, tr("statWaiting"), "", s.needs_reply > 0),
      tile(s.orders, tr("statOrders"), s.simulated_orders ? tr("statSample", { n: s.simulated_orders }) : ""),
      tile(inr(s.orders_total_inr), tr("statValue"), ""),
      tile(s.buyers, tr("statBuyers"), s.sample_buyers ? tr("statSample", { n: s.sample_buyers }) : ""));
  }

  function renderToday(pane) {
    const d = state.data;
    pane.appendChild(el("h2", { class: "ar-h", text: tr("needsReply") }));
    const waiting = d.buyers.filter((b) => b.needs_reply).slice(0, 5);
    if (!waiting.length) {
      pane.appendChild(el("p", { class: "ar-empty", text: tr("upToDate") }));
      const readNew = el("a", { class: "btn btn-small btn-primary", href: "/app?paste=1", text: tr("readNewBuyer") });
      readNew.addEventListener("click", stopAudio);
      const seeAll = d.buyers.length
        ? (() => {
            const btn = el("button", { type: "button", class: "btn btn-small btn-secondary", text: tr("seeBuyers", { n: d.buyers.length }) });
            btn.addEventListener("click", () => { stopAudio(); state.tab = "buyers"; renderAll(); });
            return btn;
          })()
        : null;
      pane.appendChild(el("div", { class: "ar-actions ar-empty-actions" }, readNew, seeAll));
    }
    waiting.forEach((b) => pane.appendChild(buyerCard(b)));
    pane.appendChild(el("h2", { class: "ar-h", text: tr("latestOrders") }));
    if (!d.orders.length) pane.appendChild(el("p", { class: "ar-empty", text: tr("noOrders") }));
    d.orders.slice(0, 3).forEach((o) => pane.appendChild(orderCard(o)));
  }

  function renderBuyers(pane) {
    if (state.openDeal !== null) { renderBuyerDetail(pane); return; }
    if (!state.data.buyers.length) { pane.appendChild(el("p", { class: "ar-empty", text: tr("noBuyers") })); return; }
    state.data.buyers.forEach((b) => pane.appendChild(buyerCard(b)));
  }

  function renderBuyerDetail(pane) {
    const b = state.data.buyers.find((x) => x.deal_id === state.openDeal);
    if (!b) { state.openDeal = null; renderBuyers(pane); return; }
    const back = el("button", { type: "button", class: "btn btn-small btn-secondary ar-back", text: tr("back") });
    back.addEventListener("click", () => { stopAudio(); state.openDeal = null; state.detail = null; renderAll(); });
    pane.appendChild(back);
    const speakText = (state.lang !== "en" && b.last_text_local) ? b.last_text_local : (askedLine(b.asked) || b.last_text);
    const reply = el("a", { class: "btn btn-small btn-confirm", href: replyHref(b.deal_id), text: tr("reply") });
    reply.addEventListener("click", stopAudio);
    pane.appendChild(el("article", { class: `ar-card${b.needs_reply ? " is-waiting" : ""}` },
      el("div", { class: "ar-card-head" }, el("strong", { text: b.label }), statusChip(b)),
      askedLine(b.asked) ? el("p", { class: "ar-asked", text: askedLine(b.asked) }) : null,
      el("div", { class: "ar-actions" }, reply, speakText ? listenButton(speakText) : null)));

    // what the artisan knows about this buyer: typed by the artisan, kept on this phone
    const name = el("input", { type: "text", maxLength: 80, value: b.buyer_name || "", id: "arBuyerName", autocomplete: "off" });
    const place = el("input", { type: "text", maxLength: 80, value: b.buyer_place || "", id: "arBuyerPlace", autocomplete: "off" });
    const note = el("textarea", { maxLength: 300, id: "arBuyerNote" });
    note.value = b.buyer_note || "";
    const status = el("span", { class: "edit-hint", role: "status", "aria-live": "polite" });
    const save = el("button", { type: "submit", class: "btn btn-small btn-primary", text: tr("save") });
    const form = el("form", { class: "ar-form" },
      el("label", { for: "arBuyerName" }, tr("fName"), name),
      el("label", { for: "arBuyerPlace" }, tr("fPlace"), place),
      el("label", { for: "arBuyerNote" }, tr("fNote"), note),
      el("div", { class: "ar-actions" }, save, status),
      el("p", { class: "edit-hint", text: tr("keptHere") }));
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      save.disabled = true;
      try {
        const out = await api(`/api/deals/${b.deal_id}/buyer`, { method: "PUT", body: JSON.stringify({ buyer_name: name.value, buyer_place: place.value, buyer_note: note.value }) });
        Object.assign(b, { buyer_name: out.buyer_name, buyer_place: out.buyer_place, buyer_note: out.buyer_note, label: out.buyer_name || b.title || "Buyer" });
        status.textContent = tr("saved");
        say(tr("saved"));
      } catch (err) { status.textContent = tr("loadError"); }
      save.disabled = false;
    });
    pane.appendChild(el("h2", { class: "ar-h", text: tr("buyerDetails") }));
    pane.appendChild(el("section", { class: "ar-card" }, form));

    pane.appendChild(el("h2", { class: "ar-h", text: tr("conversation") }));
    const list = el("ul", { class: "ar-bubbles" });
    pane.appendChild(list);
    const turns = state.detail && state.detail.dealId === b.deal_id ? state.detail.turns : null;
    if (turns) turns.forEach((t) => list.appendChild(bubble(t)));
    else loadDetail(b.deal_id);

    pane.appendChild(el("h2", { class: "ar-h", text: tr("ordersWith") }));
    const mine = state.data.orders.filter((o) => o.deal_id === b.deal_id);
    if (!mine.length) pane.appendChild(el("p", { class: "ar-empty", text: tr("noOrdersWith") }));
    mine.forEach((o) => pane.appendChild(orderCard(o)));
  }

  function bubble(t) {
    const fromBuyer = t.role === "buyer";
    const text = (fromBuyer && state.lang !== "en" && t.secondary_text) ? t.secondary_text : t.primary_text;
    const orig = (fromBuyer && state.lang !== "en" && t.secondary_text && t.primary_text && t.secondary_text !== t.primary_text)
      ? el("div", { class: "ar-last-orig", text: String(t.primary_text) })
      : null;
    return el("li", { class: `ar-bubble ${fromBuyer ? "from-buyer" : "from-you"}` },
      el("small", { text: `${fromBuyer ? tr("buyerWord") : tr("youWord")} · ${dateOf(t.created_at)}` }),
      String(text || ""), orig);
  }

  async function loadDetail(dealId) {
    try {
      const data = await api(`/api/deals/${dealId}`);
      if (state.openDeal !== dealId) return;
      state.detail = { dealId, turns: data.turns || [] };
      renderPanes();
    } catch (err) { /* the details above still work; the conversation stays empty */ }
  }

  function renderOrders(pane) {
    if (!state.data.orders.length) { pane.appendChild(el("p", { class: "ar-empty", text: tr("noOrders") })); return; }
    state.data.orders.forEach((o) => pane.appendChild(orderCard(o)));
  }

  function renderPanes() {
    const panes = { today: $("pane-today"), buyers: $("pane-buyers"), orders: $("pane-orders") };
    Object.entries(panes).forEach(([name, pane]) => {
      pane.classList.toggle("hidden", name !== state.tab);
      clear(pane);
    });
    document.querySelectorAll("#arTabs .app-tab").forEach((btn) => {
      const active = btn.dataset.tab === state.tab;
      btn.classList.toggle("active", active);
      btn.setAttribute("aria-selected", String(active));
    });
    if (!state.data) return;
    if (state.tab === "today") renderToday(panes.today);
    else if (state.tab === "buyers") renderBuyers(panes.buyers);
    else renderOrders(panes.orders);
  }

  function renderAll() { renderChrome(); renderIdentity(); renderStats(); renderPanes(); }

  function openBuyer(dealId) {
    state.tab = "buyers";
    state.openDeal = dealId;
    state.detail = null;
    renderAll();
    try { window.scrollTo({ top: 0, behavior: "auto" }); } catch (e) { /* ignore */ }
  }

  async function load({ silent = false } = {}) {
    state.loading = true;
    try {
      state.data = await api("/api/artisan/overview");
      $("arError").classList.add("hidden");
    } catch (err) {
      if (!silent) $("arError").classList.remove("hidden");
      state.loading = false;
      return;
    }
    state.loading = false;
    if (silent && state.openDeal !== null) { renderIdentity(); renderStats(); return; }   // keep what is being typed
    renderAll();
  }

  function init() {
    state.lang = loadLang();
    document.querySelectorAll("#arTabs .app-tab").forEach((btn) => btn.addEventListener("click", () => {
      stopAudio();
      state.tab = btn.dataset.tab;
      if (state.tab !== "buyers") { state.openDeal = null; state.detail = null; }
      renderAll();
    }));
    $("arRetry").addEventListener("click", () => load());
    document.addEventListener("visibilitychange", () => { if (document.hidden) stopAudio(); else if (!state.loading) load({ silent: true }); });
    window.addEventListener("pagehide", stopAudio);
    window.addEventListener("pageshow", (e) => { if (e.persisted && !state.loading) load({ silent: true }); });
    renderAll();
    load();
  }

  init();
})();
