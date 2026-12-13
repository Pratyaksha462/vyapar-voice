/* Shared helpers for the buyer view (/static/buyer.html) and the artisan inbox (/static/inbox.html).
 *
 * FRONTEND ONLY. Nothing here adds an endpoint or changes one: both pages call the sourcing and thread APIs that
 * /sourcing already uses (/api/brief, /api/match, /api/briefs/{id}/send, /api/briefs/{id}/threads, /api/threads/{id},
 * /api/translate-buyer, /api/tts). The only state kept here is "which request is this demo about" (localStorage) and a
 * small "opened in the inbox" signal between two tabs of the same browser. Both are labelled as demo state on the pages.
 *
 * Safety: everything that came from a person or from the server is shown with textContent / text nodes. Nothing in these
 * files ever writes markup into the page.
 *
 * The pure helpers and the data (profiles, presets, inbox strings) are exported for Node (tests/test_story.js).
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) {
    module.exports = factory();
  } else {
    root.Story = factory();
  }
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  const KEYS = {
    story: "vyaparStory",          // the request this demo is about: {artisanId, briefId, threadId, requestText, sentAt}
    opened: "vyaparStoryOpened",   // {threadId, at}: the inbox tab opened the request (a demo signal, not a delivery receipt)
    reply: "vyaparStoryReply",     // {threadId, at}: the inbox tab sent a confirmed reply (nudges the buyer tab to refresh)
    lang: "vyaparLang",            // the artisan's language: the same key the product uses
    buyerLang: "vyaparBuyerLang",  // buyer pane language (falls back to vyaparLang)
    device: "vyaparDeviceId",      // the same device id the product and /sourcing use
  };
  const BUYER_URL = "/static/buyer.html";
  const INBOX_URL = "/static/inbox.html";

  // ---------------------------------------------------------------------------------------------
  // The sample artisans: four FICTIONAL people (data/sample_artisans.json, "sample": true) in three crafts. Facts below
  // (craft, styles, lead time, monthly capacity) are copied from that file; the "about" lines are plain descriptions
  // written for this page. The pictures belong to the CRAFT, not to a person: they are illustrations made for this demo
  // (data/crafts.json), never photographs of anyone or anyone's real work, and the page says so.
  // ---------------------------------------------------------------------------------------------
  const ILLUSTRATION_NOTE = "Illustrative image";
  const CRAFT_IMAGES = {
    madhubani: { src: "/static/img/crafts/madhubani.jpg", alt: "Illustration of a Madhubani painting: two fish, a peacock and a sun inside a patterned red border" },
    pattachitra: { src: "/static/img/crafts/pattachitra.jpg", alt: "Illustration of an Odisha Pattachitra painting: a tree of life with birds and two elephants inside a floral border" },
    banarasi: { src: "/static/img/crafts/banarasi.jpg", alt: "Illustration of Banarasi silk sarees: a maroon saree with gold zari work beside a stack of green sarees" },
  };
  const PROFILES = [
    {
      id: "sample-01", name: "Meera", craftKey: "madhubani", craft: "Madhubani painting", location: "Madhubani, Bihar", leadDays: 14,
      styles: ["Bharni", "Kohbar"], monthly: 30,
      about: "Paints bold, colour-filled Bharni figures and Kohbar wedding motifs. She works at a steady pace of about 30 pieces a month, so a clear brief and a fair lead time suit her best.",
    },
    {
      id: "sample-07", name: "Lipika", craftKey: "pattachitra", craft: "Pattachitra painting", location: "Raghurajpur, Odisha", leadDays: 16,
      styles: ["Tree of Life", "Dashavatara"], monthly: 25,
      about: "Paints Pattachitra on treated cloth in the Raghurajpur tradition, from a Tree of Life to a Dashavatara panel, in natural colours. She makes about 25 pieces a month and her usual lead time is 16 days.",
    },
    {
      id: "sample-08", name: "Rekha", craftKey: "banarasi", craft: "Banarasi silk saree", location: "Varanasi, Uttar Pradesh", leadDays: 21,
      styles: ["Katan", "Tanchoi"], monthly: 12,
      about: "Weaves Katan and Tanchoi silk sarees with gold zari on a handloom in Varanasi. A saree takes days to weave, so she makes about 12 a month: plan around three weeks.",
    },
    {
      id: "sample-03", name: "Anju", craftKey: "madhubani", craft: "Madhubani painting", location: "Madhubani, Bihar", leadDays: 10,
      styles: ["Bharni", "Kachni", "Kohbar"], monthly: 60,
      about: "Moves easily between Bharni, Kachni and Kohbar styles. With room for about 60 pieces a month she is the quicker choice when the date is tight.",
    },
  ].map((p) => Object.assign({ image: CRAFT_IMAGES[p.craftKey].src, imageAlt: CRAFT_IMAGES[p.craftKey].alt }, p));

  // Short sample requests, per craft. Each one parses cleanly (no "per piece or total?" question) and fits the artisans of
  // its craft. PRESETS stays the Madhubani set (what the page used before the other crafts were added).
  const PRESETS_BY_CRAFT = {
    madhubani: [
      { id: "wedding", label: "Wedding gifts · 20 paintings",
        text: "I need 20 Madhubani paintings in A3 size, ₹1,500 per piece, by 15 January, for wedding gifts." },
      { id: "hotel", label: "Hotel lobby · 12 paintings",
        text: "Can you make 12 Madhubani paintings, A3 size, around ₹1,800 each, ready in three weeks? They are for a hotel lobby." },
      { id: "hindi", label: "Request in Hindi",
        text: "मुझे 20 मधुबनी पेंटिंग चाहिए, A3 साइज़, ₹1,500 प्रति पीस, 15 जनवरी तक, शादी के गिफ्ट के लिए" },
    ],
    pattachitra: [
      { id: "corporate", label: "Corporate gifts · 15 paintings",
        text: "I need 15 Pattachitra paintings in A3 size, ₹2,000 per piece, by 20 January, for corporate gifts." },
      { id: "hotel", label: "Hotel lobby · 6 paintings",
        text: "Can you make 6 Pattachitra paintings, A2 size, around ₹3,500 each, ready in four weeks? They are for a hotel lobby." },
      { id: "hindi", label: "Request in Hindi",
        text: "मुझे 15 पट्टचित्र पेंटिंग चाहिए, A3 साइज़, ₹2,000 प्रति पीस, 20 जनवरी तक, कॉर्पोरेट गिफ्ट के लिए" },
    ],
    banarasi: [
      { id: "wedding", label: "Wedding · 10 sarees",
        text: "I need 10 Banarasi silk sarees, ₹9,000 per piece, by 25 January, for a wedding." },
      { id: "festival", label: "Festival gifting · 8 sarees",
        text: "Can you make 8 Banarasi silk sarees in Katan style, around ₹12,000 each, ready in five weeks? They are for festival gifting." },
      { id: "hindi", label: "Request in Hindi",
        text: "मुझे 10 बनारसी साड़ी चाहिए, ₹9,000 प्रति पीस, 25 जनवरी तक, शादी के लिए" },
    ],
  };
  const PRESETS = PRESETS_BY_CRAFT.madhubani;

  /** The sample requests that suit a profile's craft (the Madhubani set when the craft is not known). */
  function presetsFor(profile) {
    return (profile && PRESETS_BY_CRAFT[profile.craftKey]) || PRESETS;
  }

  // ---------------------------------------------------------------------------------------------
  // Artisan inbox strings. en is the source and is also shown as a small caption under the artisan's language, so a judge
  // who does not read Hindi can follow the page. hi / mr / hr / gu are first drafts that NEED NATIVE REVIEW (CHANGES.md).
  // ---------------------------------------------------------------------------------------------
  const INBOX_I18N = {
    en: {
      pageTitle: "Artisan inbox (sample)", viewChip: "Artisan view", sampleArtisan: "Sample artisan",
      banner: "In this demo you are playing {name}, a fictional sample artisan. Nothing here reaches a real person.",
      bannerTab: "The buyer view is open in the other tab.",
      openWork: "📋 Open My Work (the artisan's own end)",
      backBuyer: "← Switch to buyer view", backHint: "Switch to the first browser tab to see the buyer view.",
      inbox: "Inbox", newBadge: "New", openedBadge: "Opened", repliedBadge: "Reply sent", acceptedBadge: "Accepted", declinedBadge: "Declined",
      fromBuyer: "Buyer · sample request", openRequest: "Open request",
      emptyTitle: "No requests yet", emptyBody: "Send a sample request from the buyer view and it will appear here.", goBuyer: "Go to buyer view",
      loading: "Loading your inbox…",
      notFound: "This request is not on this browser. Open the inbox from the buyer view, in the same browser.",
      loadError: "Could not load the inbox. Check the connection and try again.", retry: "Try again",
      requestTitle: "Request from the buyer", buyerMessage: "Buyer's message (English)",
      summaryTitle: "Summary in your language", summaryLoading: "Preparing the summary…",
      summaryError: "Could not prepare the summary. Please read the buyer's message above.",
      listen: "🔊 Listen to request", listenBusy: "Preparing audio…", listening: "Playing…", stop: "⏹ Stop",
      noVoice: "No voice for this language is available on this device. Please read the summary on screen.",
      replyTitle: "Final quote card",
      replyStep1: "Say your price, quantity and lead time", replyStep2: "Listen to the read-back and check every number",
      replyStep3: "Say yes or tap confirm to send",
      replyTypeHint: "No microphone? Type in the box instead, for example “1300 rupees each, 10 days”.",
      replySafe: "Nothing is sent until the numbers are checked and you confirm.",
      fullScreen: "Open the reply box full screen",
      replyDoneTitle: "Reply sent to the buyer", replyDoneBody: "Your confirmed reply is now on the buyer's page.",
      langLabel: "Language", demoNote: "Demo state is kept in this browser only.",
      langRestart: "The reply box restarts in the new language.",
      selectHint: "Open the request to read it, listen to it and reply.",
      askTitle: "Ask the buyer (question only)", askToggleOpen: "+ Ask a question", askToggleClose: "Hide question box", askMic: "🎤 Speak question", askMicBusy: "Listening…", askHint: "Use this section to ask the buyer a question without sending a final quote.", askSend: "Send to buyer", askCopy: "Copy", askCopied: "Copied.", askSent: "Question sent to the buyer. Their answer will appear here.", askError: "Could not send. Please try again.", askedLabel: "You asked the buyer", askVoiceTip: "The message could not be understood clearly. You can send the ready question below to the buyer.",
      buyerAcceptedTitle: "Order confirmed by the buyer!", buyerAcceptedBody: "The buyer accepted your quote and generated the final proforma order.", buyerDeclinedTitle: "Quote declined", buyerDeclinedBody: "The buyer declined this quote.", viewOrder: "📄 View Final Proforma",
    },
    hi: {
      pageTitle: "कारीगर इनबॉक्स (नमूना)", viewChip: "कारीगर का दृश्य", sampleArtisan: "नमूना कारीगर",
      banner: "इस डेमो में आप {name} हैं, जो एक काल्पनिक नमूना कारीगर है। यहाँ से कोई संदेश किसी असली व्यक्ति तक नहीं जाता।",
      bannerTab: "खरीदार का दृश्य दूसरे टैब में खुला है।",
      openWork: "📋 मेरा काम खोलें (कारीगर का अपना हिस्सा)",
      backBuyer: "← खरीदार के दृश्य पर जाएँ", backHint: "खरीदार का दृश्य देखने के लिए पहले ब्राउज़र टैब पर जाएँ।",
      inbox: "इनबॉक्स", newBadge: "नया", openedBadge: "खोला गया", repliedBadge: "जवाब भेजा गया", acceptedBadge: "मंज़ूर", declinedBadge: "अस्वीकार",
      fromBuyer: "खरीदार · नमूना अनुरोध", openRequest: "अनुरोध खोलें",
      emptyTitle: "अभी कोई अनुरोध नहीं", emptyBody: "खरीदार के दृश्य से नमूना अनुरोध भेजें; वह यहाँ दिखेगा।", goBuyer: "खरीदार के दृश्य पर जाएँ",
      loading: "आपका इनबॉक्स खुल रहा है…",
      notFound: "यह अनुरोध इस ब्राउज़र में नहीं है। इनबॉक्स को उसी ब्राउज़र में खरीदार के दृश्य से खोलें।",
      loadError: "इनबॉक्स नहीं खुल सका। कनेक्शन जाँचकर फिर कोशिश करें।", retry: "फिर कोशिश करें",
      requestTitle: "खरीदार का अनुरोध", buyerMessage: "खरीदार का संदेश (अंग्रेज़ी)",
      summaryTitle: "आपकी भाषा में सारांश", summaryLoading: "सारांश तैयार हो रहा है…",
      summaryError: "सारांश तैयार नहीं हो सका। कृपया ऊपर खरीदार का संदेश पढ़ें।",
      listen: "🔊 अनुरोध सुनें", listenBusy: "आवाज़ तैयार हो रही है…", listening: "सुनाया जा रहा है…", stop: "⏹ रोकें",
      noVoice: "इस डिवाइस पर इस भाषा की आवाज़ उपलब्ध नहीं है। कृपया स्क्रीन पर सारांश पढ़ें।",
      replyTitle: "अंतिम कोटेशन कार्ड",
      replyStep1: "अपना भाव, मात्रा और समय बोलें", replyStep2: "वापस सुनाई गई बात सुनकर हर संख्या जाँचें",
      replyStep3: "भेजने के लिए ‘हाँ’ बोलें या पक्का करें दबाएँ",
      replyTypeHint: "माइक नहीं है? डिब्बे में टाइप करें, जैसे “1300 रुपये प्रति पीस, 10 दिन”।",
      replySafe: "जब तक संख्याएँ जाँचकर आप पक्का नहीं करते, कुछ नहीं भेजा जाता।",
      fullScreen: "जवाब का डिब्बा पूरी स्क्रीन पर खोलें",
      replyDoneTitle: "जवाब खरीदार को भेज दिया गया", replyDoneBody: "आपका पक्का किया हुआ जवाब अब खरीदार के पेज पर दिख रहा है।",
      langLabel: "भाषा", demoNote: "डेमो की जानकारी सिर्फ़ इसी ब्राउज़र में रहती है।",
      langRestart: "जवाब का डिब्बा नई भाषा में फिर से शुरू हो रहा है।",
      selectHint: "अनुरोध खोलकर उसे पढ़ें, सुनें और जवाब दें।",
      askTitle: "खरीदार से सवाल पूछें (अंतिम भाव नहीं)", askToggleOpen: "+ सवाल पूछें", askToggleClose: "सवाल डिब्बा बंद करें", askMic: "🎤 सवाल बोलें", askMicBusy: "सुन रहा हूँ…", askHint: "संदेश साफ़ नहीं हो या कुछ पूछना हो, तो बिना अंतिम कोटेशन भेजे यहाँ से सवाल पूछें।", askSend: "खरीदार को भेजें", askCopy: "कॉपी करें", askCopied: "कॉपी हो गया।", askSent: "सवाल खरीदार को भेज दिया। उनका जवाब यहाँ दिखेगा।", askError: "भेज नहीं सका। कृपया फिर कोशिश करें।", askedLabel: "आपने खरीदार से पूछा", askVoiceTip: "यह संदेश साफ़ समझ नहीं आया। आप नीचे तैयार सवाल खरीदार को भेज सकते हैं।",
      buyerAcceptedTitle: "खरीदार ने ऑर्डर पक्का कर दिया!", buyerAcceptedBody: "खरीदार ने आपका भाव मंज़ूर कर लिया है और अंतिम प्रोफॉर्मा रसीद बन गई है।", buyerDeclinedTitle: "भाव अस्वीकार किया गया", buyerDeclinedBody: "खरीदार ने इस भाव को मना कर दिया।", viewOrder: "📄 अंतिम प्रोफॉर्मा देखें",
    },
    mr: {
      pageTitle: "कारागीर इनबॉक्स (नमुना)", viewChip: "कारागीर दृश्य", sampleArtisan: "नमुना कारागीर",
      banner: "या डेमोमध्ये तुम्ही {name} आहात, एक काल्पनिक नमुना कारागीर. येथून कोणताही संदेश खऱ्या व्यक्तीपर्यंत जात नाही.",
      bannerTab: "खरेदीदार दृश्य दुसऱ्या टॅबमध्ये उघडे आहे.",
      openWork: "📋 माझे काम उघडा (कारागिराचा स्वतःचा भाग)",
      backBuyer: "← खरेदीदार दृश्याकडे जा", backHint: "खरेदीदार दृश्य पाहण्यासाठी पहिल्या ब्राउझर टॅबवर जा.",
      inbox: "इनबॉक्स", newBadge: "नवीन", openedBadge: "उघडले", repliedBadge: "उत्तर पाठवले", acceptedBadge: "मंजूर", declinedBadge: "नाकारले",
      fromBuyer: "खरेदीदार · नमुना विनंती", openRequest: "विनंती उघडा",
      emptyTitle: "अजून कोणतीही विनंती नाही", emptyBody: "खरेदीदार दृश्यातून नमुना विनंती पाठवा; ती येथे दिसेल.", goBuyer: "खरेदीदार दृश्याकडे जा",
      loading: "तुमचा इनबॉक्स उघडत आहे…",
      notFound: "ही विनंती या ब्राउझरमध्ये नाही. इनबॉक्स त्याच ब्राउझरमध्ये खरेदीदार दृश्यातून उघडा.",
      loadError: "इनबॉक्स उघडता आला नाही. कनेक्शन तपासून पुन्हा प्रयत्न करा.", retry: "पुन्हा प्रयत्न करा",
      requestTitle: "खरेदीदाराची विनंती", buyerMessage: "खरेदीदाराचा संदेश (इंग्रजी)",
      summaryTitle: "तुमच्या भाषेत सारांश", summaryLoading: "सारांश तयार होत आहे…",
      summaryError: "सारांश तयार करता आला नाही. कृपया वरील खरेदीदाराचा संदेश वाचा.",
      listen: "🔊 विनंती ऐका", listenBusy: "आवाज तयार होत आहे…", listening: "ऐकवले जात आहे…", stop: "⏹ थांबवा",
      noVoice: "या डिव्हाइसवर या भाषेचा आवाज उपलब्ध नाही. कृपया स्क्रीनवरील सारांश वाचा.",
      replyTitle: "अंतिम कोटेशन कार्ड",
      replyStep1: "तुमचा भाव, संख्या आणि वेळ सांगा", replyStep2: "परत ऐकवलेले ऐकून प्रत्येक आकडा तपासा",
      replyStep3: "पाठवण्यासाठी ‘होय’ म्हणा किंवा पक्के करा दाबा",
      replyTypeHint: "माइक नाही? पेटीत टाइप करा, उदा. “1300 रुपये प्रति नग, 10 दिवस”.",
      replySafe: "आकडे तपासून तुम्ही पक्के करेपर्यंत काहीही पाठवले जात नाही.",
      fullScreen: "उत्तराची पेटी पूर्ण स्क्रीनवर उघडा",
      replyDoneTitle: "उत्तर खरेदीदाराला पाठवले", replyDoneBody: "तुम्ही पक्के केलेले उत्तर आता खरेदीदाराच्या पानावर दिसत आहे.",
      langLabel: "भाषा", demoNote: "डेमोची माहिती फक्त याच ब्राउझरमध्ये राहते.",
      langRestart: "उत्तराची पेटी नवीन भाषेत पुन्हा सुरू होत आहे.",
      selectHint: "विनंती उघडून ती वाचा, ऐका आणि उत्तर द्या.",
      askTitle: "खरेदीदाराला प्रश्न विचारा", askToggleOpen: "+ प्रश्न विचारा", askToggleClose: "प्रश्न बंद करा", askMic: "🎤 प्रश्न बोला", askMicBusy: "ऐकत आहे…", askHint: "अंतिम कोटेशन न पाठवता तुम्ही येथून खरेदीदाराला प्रश्न विचारू शकता.", askSend: "खरेदीदाराला पाठवा", askCopy: "कॉपी करा", askCopied: "कॉपी झाले.", askSent: "प्रश्न खरेदीदाराला पाठवला. त्यांचे उत्तर येथे दिसेल.", askError: "पाठवता आले नाही. कृपया पुन्हा प्रयत्न करा.", askedLabel: "तुम्ही खरेदीदाराला विचारले", askVoiceTip: "हा संदेश स्पष्ट समजला नाही. खाली तयार केलेला प्रश्न तुम्ही खरेदीदाराला पाठवू शकता.",
      buyerAcceptedTitle: "खरेदीदाराने ऑर्डर पक्की केली!", buyerAcceptedBody: "खरेदीदाराने तुमचा भाव मान्य केला आहे आणि अंतिम प्रोफॉर्मा पावती तयार झाली आहे.", buyerDeclinedTitle: "भाव नाकारला", buyerDeclinedBody: "खरेदीदाराने हा भाव नाकारला आहे.", viewOrder: "📄 अंतिम प्रोफॉर्मा पहा",
    },
    hr: {
      pageTitle: "कारीगर इनबॉक्स (नमूना)", viewChip: "कारीगर का नजारा", sampleArtisan: "नमूना कारीगर",
      banner: "इस डेमो म्ह थम {name} सो, जो एक काल्पनिक नमूना कारीगर सै। यहां तै कोए संदेश किसी असली माणस धोरै नहीं जाता।",
      bannerTab: "खरीदार का नजारा दूसरे टैब म्ह खुल्ला सै।",
      openWork: "📋 मेरा काम खोलो (कारीगर का अपणा हिस्सा)",
      backBuyer: "← खरीदार के नजारे पै जाओ", backHint: "खरीदार का नजारा देखण खातर पहले ब्राउजर टैब पै जाओ।",
      inbox: "इनबॉक्स", newBadge: "नया", openedBadge: "खुल्ला", repliedBadge: "जवाब भेज दिया", acceptedBadge: "मंजूर", declinedBadge: "ना कर दी",
      fromBuyer: "खरीदार · नमूना अर्जी", openRequest: "अर्जी खोलो",
      emptyTitle: "अजे कोए अर्जी कोनी", emptyBody: "खरीदार के नजारे तै नमूना अर्जी भेजो; वा यहां दिखैगी।", goBuyer: "खरीदार के नजारे पै जाओ",
      loading: "थारा इनबॉक्स खुल रह्या सै…",
      notFound: "यो अनुरोध इस ब्राउजर म्ह कोनी। इनबॉक्स नै उसे ब्राउजर म्ह खरीदार के नजारे तै खोलो।",
      loadError: "इनबॉक्स नहीं खुल पाया। नेट देखके फेर कोशिश करो।", retry: "फेर कोशिश करो",
      requestTitle: "खरीदार की अर्जी", buyerMessage: "खरीदार का संदेश (अंग्रेजी)",
      summaryTitle: "थारी बोली म्ह सार", summaryLoading: "सार तैयार हो रह्या सै…",
      summaryError: "सार तैयार नहीं हो सका। ऊपर खरीदार का संदेश पढ़ ल्यो।",
      listen: "🔊 अर्जी सुणो", listenBusy: "आवाज तैयार हो रही सै…", listening: "सुणाया जा रह्या सै…", stop: "⏹ रोको",
      noVoice: "इस फोन या कंप्यूटर पै इस बोली की आवाज कोनी। स्क्रीन पै सार पढ़ ल्यो।",
      replyTitle: "अंतिम कोटेशन कार्ड",
      replyStep1: "अपणा भाव, गिनती अर टेम बोलो", replyStep2: "फेर सुणाई बात सुण कै हर गिनती जांच ल्यो",
      replyStep3: "भेजण खातर ‘हां’ बोलो या पक्का दबाओ",
      replyTypeHint: "माइक कोनी? डब्बे म्ह टाइप करो, जियां “1300 रुपये एक पीस का, 10 दिन”।",
      replySafe: "जद तक गिनती जांच कै थम पक्का नहीं करते, कुछ नहीं जाता।",
      fullScreen: "जवाब का डब्बा पूरी स्क्रीन पै खोलो",
      replyDoneTitle: "जवाब खरीदार नै भेज दिया", replyDoneBody: "थारा पक्का करया जवाब ईब खरीदार के पेज पै दिख रह्या सै।",
      langLabel: "बोली", demoNote: "डेमो की जाणकारी इसी ब्राउजर म्ह रह्वै सै।",
      langRestart: "जवाब का डब्बा नई बोली म्ह फेर शुरू हो रह्या सै।",
      selectHint: "अर्जी खोल कै उसनै पढ़ो, सुणो अर जवाब द्यो।",
      askTitle: "खरीदार तै सवाल पूछो", askToggleOpen: "+ सवाल पूछो", askToggleClose: "डिब्बा बंद करो", askMic: "🎤 सवाल बोलो", askMicBusy: "सुण रह्या सूं…", askHint: "बिना अंतिम भाव भेजे थम यहां तै खरीदार नै सवाल पूछ सको सो।", askSend: "खरीदार नै भेजो", askCopy: "कॉपी करो", askCopied: "कॉपी हो गया।", askSent: "सवाल खरीदार नै भेज दिया। उसका जवाब यहां दिखैगा।", askError: "भेज नहीं पाया। फेर कोशिश करो।", askedLabel: "थमनै खरीदार तै पूछ्या", askVoiceTip: "यो संदेश साफ कोनी समझ्या। थम नीचे बण्या सवाल खरीदार नै भेज सको सो।",
      buyerAcceptedTitle: "खरीदार नै ऑर्डर पक्का कर दिया!", buyerAcceptedBody: "खरीदार नै थारा भाव मंजूर कर लिया सै अर अंतिम प्रोफॉर्मा रसीद बण गई सै।", buyerDeclinedTitle: "भाव ना कर दिया", buyerDeclinedBody: "खरीदार नै यो भाव मना कर दिया।", viewOrder: "📄 अंतिम प्रोफॉर्मा देखो",
    },
    gu: {
      pageTitle: "કારીગર ઇનબોક્સ (નમૂનો)", viewChip: "કારીગર દૃશ્ય", sampleArtisan: "નમૂના કારીગર",
      banner: "આ ડેમોમાં તમે {name} છો, એક કાલ્પનિક નમૂના કારીગર. અહીંથી કોઈ સંદેશ કોઈ સાચી વ્યક્તિ સુધી પહોંચતો નથી.",
      bannerTab: "ખરીદનારનું દૃશ્ય બીજા ટેબમાં ખુલ્લું છે.",
      openWork: "📋 મારું કામ ખોલો (કારીગરનો પોતાનો ભાગ)",
      backBuyer: "← ખરીદનારના દૃશ્ય પર જાઓ", backHint: "ખરીદનારનું દૃશ્ય જોવા પહેલા બ્રાઉઝર ટેબ પર જાઓ.",
      inbox: "ઇનબોક્સ", newBadge: "નવું", openedBadge: "ખોલ્યું", repliedBadge: "જવાબ મોકલ્યો", acceptedBadge: "મંજૂર", declinedBadge: "નામંજૂર",
      fromBuyer: "ખરીદનાર · નમૂના વિનંતી", openRequest: "વિનંતી ખોલો",
      emptyTitle: "હજુ કોઈ વિનંતી નથી", emptyBody: "ખરીદનારના દૃશ્યમાંથી નમૂના વિનંતી મોકલો; તે અહીં દેખાશે.", goBuyer: "ખરીદનારના દૃશ્ય પર જાઓ",
      loading: "તમારું ઇનબોક્સ ખુલી રહ્યું છે…",
      notFound: "આ વિનંતી આ બ્રાઉઝરમાં નથી. ઇનબોક્સ એ જ બ્રાઉઝરમાં ખરીદનારના દૃશ્યથી ખોલો.",
      loadError: "ઇનબોક્સ ખુલી શક્યું નહીં. કનેક્શન તપાસીને ફરી પ્રયાસ કરો.", retry: "ફરી પ્રયાસ કરો",
      requestTitle: "ખરીદનારની વિનંતી", buyerMessage: "ખરીદનારનો સંદેશ (અંગ્રેજી)",
      summaryTitle: "તમારી ભાષામાં સારાંશ", summaryLoading: "સારાંશ તૈયાર થઈ રહ્યો છે…",
      summaryError: "સારાંશ તૈયાર થઈ શક્યો નહીં. કૃપા કરીને ઉપરનો ખરીદનારનો સંદેશ વાંચો.",
      listen: "🔊 વિનંતી સાંભળો", listenBusy: "અવાજ તૈયાર થઈ રહ્યો છે…", listening: "સંભળાવાઈ રહ્યું છે…", stop: "⏹ રોકો",
      noVoice: "આ ડિવાઇસ પર આ ભાષાનો અવાજ ઉપલબ્ધ નથી. કૃપા કરીને સ્ક્રીન પર સારાંશ વાંચો.",
      replyTitle: "અંતિમ કોટેશન કાર્ડ",
      replyStep1: "તમારો ભાવ, જથ્થો અને સમય બોલો", replyStep2: "પાછું સંભળાવેલું સાંભળીને દરેક આંકડો તપાસો",
      replyStep3: "મોકલવા માટે ‘હા’ બોલો અથવા પાકું કરો દબાવો",
      replyTypeHint: "માઇક નથી? ખાનામાં ટાઇપ કરો, જેમ કે “1300 રૂપિયા પ્રતિ નંગ, 10 દિવસ”.",
      replySafe: "આંકડા તપાસીને તમે પાકું ન કરો ત્યાં સુધી કંઈ મોકલાતું નથી.",
      fullScreen: "જવાબનું ખાનું પૂર્ણ સ્ક્રીન પર ખોલો",
      replyDoneTitle: "જવાબ ખરીદનારને મોકલ્યો", replyDoneBody: "તમારો પાકો કરેલો જવાબ હવે ખરીદનારના પેજ પર દેખાય છે.",
      langLabel: "ભાષા", demoNote: "ડેમોની માહિતી ફક્ત આ બ્રાઉઝરમાં રહે છે.",
      langRestart: "જવાબનું ખાનું નવી ભાષામાં ફરી શરૂ થાય છે.",
      selectHint: "વિનંતી ખોલીને તેને વાંચો, સાંભળો અને જવાબ આપો.",
      askTitle: "ખરીદનારને પ્રશ્ન પૂછો", askToggleOpen: "+ પ્રશ્ન પૂછો", askToggleClose: "પ્રશ્ન બંધ કરો", askMic: "🎤 પ્રશ્ન બોલો", askMicBusy: "સાંભળી રહ્યો છું…", askHint: "અંતિમ ભાવ મોકલ્યા વિના તમે અહીંથી ખરીદનારને પ્રશ્ન પૂછી શકો છો.", askSend: "ખરીદનારને મોકલો", askCopy: "કૉપી કરો", askCopied: "કૉપી થયું.", askSent: "પ્રશ્ન ખરીદનારને મોકલ્યો. તેનો જવાબ અહીં દેખાશે.", askError: "મોકલી શક્યા નહીં. કૃપા કરીને ફરી પ્રયાસ કરો.", askedLabel: "તમે ખરીદનારને પૂછ્યું", askVoiceTip: "આ સંદેશ સ્પષ્ટ સમજાયો નથી. તમે નીચેનો તૈયાર પ્રશ્ન ખરીદનારને મોકલી શકો છો.",
      buyerAcceptedTitle: "ખરીદનારે ઓર્ડર પાકો કર્યો!", buyerAcceptedBody: "ખરીદનારે તમારો ભાવ મંજૂર કર્યો છે અને અંતિમ પ્રોફોર્મા રસીદ બની ગઈ છે.", buyerDeclinedTitle: "ભાવ નામંજૂર થયો", buyerDeclinedBody: "ખરીદનારે આ ભાવ નામંજૂર કર્યો છે.", viewOrder: "📄 અંતિમ પ્રોફોર્મા જુઓ",
    },
    kn: {
      pageTitle: "ಕುಶಲಕರ್ಮಿ ಇನ್‌ಬಾಕ್ಸ್ (ನಮೂನೆ)", viewChip: "ಕುಶಲಕರ್ಮಿ ನೋಟ", sampleArtisan: "ನಮೂನೆ ಕುಶಲಕರ್ಮಿ",
      banner: "ಈ ಡೆಮೋದಲ್ಲಿ ನೀವು {name} ಆಗಿರುತ್ತೀರಿ, ಇದು ಕಲ್ಪಿತ ನಮೂನೆ ಕುಶಲಕರ್ಮಿ. ಇಲ್ಲಿಂದ ಯಾವುದೇ ಸಂದೇಶ ನಿಜವಾದ ವ್ಯಕ್ತಿಗೆ ತಲುಪುವುದಿಲ್ಲ.",
      bannerTab: "ಖರೀದಿದಾರರ ನೋಟವು ಇನ್ನೊಂದು ಟ್ಯಾಬ್‌ನಲ್ಲಿ ತೆರೆದಿದೆ.",
      openWork: "📋 ನನ್ನ ಕೆಲಸ ತೆರೆಯಿರಿ (ಕುಶಲಕರ್ಮಿಯ ಸ್ವಂತ ವಿಭಾಗ)",
      backBuyer: "← ಖರೀದಿದಾರರ ನೋಟಕ್ಕೆ ಹೋಗಿ", backHint: "ಖರೀದಿದಾರರ ನೋಟವನ್ನು ನೋಡಲು ಮೊದಲ ಬ್ರೌಸರ್ ಟ್ಯಾಬ್‌ಗೆ ಹೋಗಿ.",
      inbox: "ಇನ್‌ಬಾಕ್ಸ್", newBadge: "ಹೊಸದು", openedBadge: "ತೆರೆಯಲಾಗಿದೆ", repliedBadge: "ಉತ್ತರ ಕಳುಹಿಸಲಾಗಿದೆ", acceptedBadge: "ಒಪ್ಪಲಾಗಿದೆ", declinedBadge: "ನಿರಾಕರಿಸಲಾಗಿದೆ",
      fromBuyer: "ಖರೀದಿದಾರರು · ನಮೂನೆ ವಿನಂತಿ", openRequest: "ವಿನಂತಿ ತೆರೆಯಿರಿ",
      emptyTitle: "ಇನ್ನೂ ಯಾವುದೇ ವಿನಂತಿ ಇಲ್ಲ", emptyBody: "ಖರೀದಿದಾರರ ನೋಟದಿಂದ ನಮೂನೆ ವಿನಂತಿಯನ್ನು ಕಳುಹಿಸಿ; ಅದು ಇಲ್ಲಿ ಕಾಣಿಸುತ್ತದೆ.", goBuyer: "ಖರೀದಿದಾರರ ನೋಟಕ್ಕೆ ಹೋಗಿ",
      loading: "ನಿಮ್ಮ ಇನ್‌ಬಾಕ್ಸ್ ತೆರೆಯುತ್ತಿದೆ…",
      notFound: "ಈ ವಿನಂತಿ ಈ ಬ್ರೌಸರ್‌ನಲ್ಲಿಲ್ಲ. ಅದೇ ಬ್ರೌಸರ್‌ನಲ್ಲಿ ಖರೀದಿದಾರರ ನೋಟದಿಂದ ಇನ್‌ಬಾಕ್ಸ್ ತೆರೆಯಿರಿ.",
      loadError: "ಇನ್‌ಬಾಕ್ಸ್ ತೆರೆಯಲು ಸಾಧ್ಯವಾಗಲಿಲ್ಲ. ಸಂಪರ್ಕ ಪರಿಶೀಲಿಸಿ ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.", retry: "ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ",
      requestTitle: "ಖರೀದಿದಾರರ ವಿನಂತಿ", buyerMessage: "ಖರೀದಿದಾರರ ಸಂದೇಶ",
      summaryTitle: "ನಿಮ್ಮ ಭಾಷೆಯಲ್ಲಿ ಸಾರಾಂಶ", summaryLoading: "ಸಾರಾಂಶ ಸಿದ್ಧವಾಗುತ್ತಿದೆ…",
      summaryError: "ಸಾರಾಂಶ ಸಿದ್ಧಪಡಿಸಲು ಸಾಧ್ಯವಾಗಲಿಲ್ಲ. ದಯವಿಟ್ಟು ಮೇಲಿನ ಖರೀದಿದಾರರ ಸಂದೇಶವನ್ನು ಓದಿ.",
      listen: "🔊 ವಿನಂತಿ ಕೇಳಿ", listenBusy: "ಧ್ವನಿ ಸಿದ್ಧವಾಗುತ್ತಿದೆ…", listening: "ಕೇಳಿಸುತ್ತಿದೆ…", stop: "⏹ ನಿಲ್ಲಿಸಿ",
      noVoice: "ಈ ಸಾಧನದಲ್ಲಿ ಈ ಭಾಷೆಯ ಧ್ವನಿ ಲಭ್ಯವಿಲ್ಲ. ದಯವಿಟ್ಟು ಪರದೆಯ ಮೇಲಿನ ಸಾರಾಂಶವನ್ನು ಓದಿ.",
      replyTitle: "ಅಂತಿಮ ಕೊಟೇಶನ್ ಕಾರ್ಡ್",
      replyStep1: "ನಿಮ್ಮ ಬೆಲೆ, ಪ್ರಮಾಣ ಮತ್ತು ಸಮಯವನ್ನು ಹೇಳಿ", replyStep2: "ಮತ್ತೆ ಓದಿ ಕೇಳಿಸುವುದನ್ನು ಕೇಳಿ ಪ್ರತಿ ಸಂಖ್ಯೆಯನ್ನು ಪರಿಶೀಲಿಸಿ",
      replyStep3: "ಕಳುಹಿಸಲು ‘ಹೌದು’ ಎಂದು ಹೇಳಿ ಅಥವಾ ದೃಢಪಡಿಸಿ ಒತ್ತಿ",
      replyTypeHint: "ಮೈಕ್ ಇಲ್ಲವೇ? ಪೆಟ್ಟಿಗೆಯಲ್ಲಿ ಟೈಪ್ ಮಾಡಿ, ಉದಾ. “1300 ರೂಪಾಯಿ ಪ್ರತಿ ಪೀಸ್, 10 ದಿನ”.",
      replySafe: "ನೀವು ಸಂಖ್ಯೆಗಳನ್ನು ಪರಿಶೀಲಿಸಿ ದೃಢಪಡಿಸುವವರೆಗೆ ಏನನ್ನೂ ಕಳುಹಿಸಲಾಗುವುದಿಲ್ಲ.",
      fullScreen: "ಉತ್ತರ ಪೆಟ್ಟಿಗೆಯನ್ನು ಪೂರ್ಣ ಪರದೆಯಲ್ಲಿ ತೆರೆಯಿರಿ",
      replyDoneTitle: "ಉತ್ತರವನ್ನು ಖರೀದಿದಾರರಿಗೆ ಕಳುಹಿಸಲಾಗಿದೆ", replyDoneBody: "ನಿಮ್ಮ ದೃಢಪಡಿಸಿದ ಉತ್ತರ ಈಗ ಖರೀದಿದಾರರ ಪುಟದಲ್ಲಿ ಕಾಣುತ್ತಿದೆ.",
      langLabel: "ಭಾಷೆ", demoNote: "ಡೆಮೋ ಮಾಹಿತಿ ಈ ಬ್ರೌಸರ್‌ನಲ್ಲಿ ಮಾತ್ರ ಇರುತ್ತದೆ.",
      langRestart: "ಉತ್ತರ ಪೆಟ್ಟಿಗೆ ಹೊಸ ಭಾಷೆಯಲ್ಲಿ ಮತ್ತೆ ಪ್ರಾರಂಭವಾಗುತ್ತಿದೆ.",
      selectHint: "ಓದಲು, ಕೇಳಲು ಮತ್ತು ಉತ್ತರಿಸಲು ವಿನಂತಿಯನ್ನು ತೆರೆಯಿರಿ.",
      askTitle: "ಖರೀದಿದಾರರನ್ನು ಕೇಳಿ (ಪ್ರಶ್ನೆ ಮಾತ್ರ)", askToggleOpen: "+ ಪ್ರಶ್ನೆ ಕೇಳಿ", askToggleClose: "ಮುಚ್ಚಿ", askMic: "🎤 ಪ್ರಶ್ನೆ ಹೇಳಿ", askMicBusy: "ಕೇಳುತ್ತಿದೆ…", askHint: "ಅಂತಿಮ ಬೆಲೆ ಕಳುಹಿಸದೆ ಖರೀದಿದಾರರಿಗೆ ಪ್ರಶ್ನೆ ಕೇಳಲು ಇದನ್ನು ಬಳಸಿ.", askSend: "ಖರೀದಿದಾರರಿಗೆ ಕಳುಹಿಸಿ", askCopy: "ಕಾಪಿ ಮಾಡಿ", askCopied: "ಕಾಪಿ ಆಯಿತು.", askSent: "ಪ್ರಶ್ನೆಯನ್ನು ಖರೀದಿದಾರರಿಗೆ ಕಳುಹಿಸಲಾಗಿದೆ. ಅವರ ಉತ್ತರ ಇಲ್ಲಿ ಕಾಣಿಸುತ್ತದೆ.", askError: "ಕಳುಹಿಸಲು ಸಾಧ್ಯವಾಗಲಿಲ್ಲ. ದಯವಿಟ್ಟು ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.", askedLabel: "ನೀವು ಖರೀದಿದಾರರನ್ನು ಕೇಳಿದಿರಿ", askVoiceTip: "ಈ ಸಂದೇಶ ಸ್ಪಷ್ಟವಾಗಿ ಅರ್ಥವಾಗಲಿಲ್ಲ. ಕೆಳಗೆ ಸಿದ್ಧವಿರುವ ಪ್ರಶ್ನೆಯನ್ನು ನೀವು ಖರೀದಿದಾರರಿಗೆ ಕಳುಹಿಸಬಹುದು.",
      buyerAcceptedTitle: "ಖರೀದಿದಾರರು ಆರ್ಡರ್ ಪಕ್ಕಾ ಮಾಡಿದ್ದಾರೆ!", buyerAcceptedBody: "ಖರೀದಿದಾರರು ನಿಮ್ಮ ಬೆಲೆಯನ್ನು ಒಪ್ಪಿ ಅಂತಿಮ ಪ್ರೊಫಾರ್ಮಾ ರಸೀದಿಯನ್ನು ರಚಿಸಿದ್ದಾರೆ.", buyerDeclinedTitle: "ಬೆಲೆ ತಿರಸ್ಕರಿಸಲಾಗಿದೆ", buyerDeclinedBody: "ಖರೀದಿದಾರರು ಈ ಬೆಲೆಯನ್ನು ತಿರಸ್ಕರಿಸಿದ್ದಾರೆ.", viewOrder: "📄 ಅಂತಿಮ ಪ್ರೊಫಾರ್ಮಾ ನೋಡಿ",
    },
  };
  const INBOX_LANGS = [
    { code: "hi", label: "हिंदी (HI)" },
    { code: "mr", label: "मराठी (MR)" },
    { code: "hr", label: "हरियाणवी (HR)" },
    { code: "gu", label: "ગુજરાતી (GU)" },
  ];
  const INBOX_EXTRA_LANGS = [
    { code: "kn", label: "ಕನ್ನಡ (KN)" },
    { code: "en", label: "English (EN)" },
  ];

  // ---------------------------------------------------------------------------------------------
  // Pure helpers (no DOM)
  // ---------------------------------------------------------------------------------------------
  function parseId(value) {
    return /^\d+$/.test(String(value === null || value === undefined ? "" : value)) ? Number(value) : null;
  }

  function inboxUrl(threadId, briefId) {
    const q = [];
    if (parseId(threadId) !== null) q.push(`thread=${encodeURIComponent(threadId)}`);
    if (parseId(briefId) !== null) q.push(`brief=${encodeURIComponent(briefId)}`);
    return q.length ? `${INBOX_URL}?${q.join("&")}` : INBOX_URL;
  }

  function deskUrl(threadId, embedded) {
    // The product opened as the artisan's desk for one thread. /app always serves it, whatever LANDING_AT_ROOT says.
    return `/app?thread=${encodeURIComponent(threadId)}${embedded ? "&embedded=1" : ""}`;
  }

  /** The language a typed request is written in, for POST /api/brief (Devanagari or Gujarati letters mean Hindi). */
  function briefLang(text) {
    return /[\u0900-\u097F\u0A80-\u0AFF]/.test(text || "") ? "hi" : "en";
  }

  function previewText(text, max) {
    const flat = String(text || "").replace(/\s+/g, " ").trim();
    const limit = max || 96;
    if (flat.length <= limit) return flat;
    const cut = flat.slice(0, limit);
    const space = cut.lastIndexOf(" ");
    return `${(space > limit * 0.6 ? cut.slice(0, space) : cut).replace(/[ ,.;:]+$/, "")}…`;
  }

  function money(symbol, value) {
    return `${symbol || "₹"}${Number(value).toLocaleString("en-IN", { maximumFractionDigits: 2 })}`;
  }

  function plural(n, one, many) {
    return `${n} ${n === 1 ? one : many}`;
  }

  /** Rows for the "what the app understood" card. `brief` is the structured brief from POST /api/brief. */
  function understoodRows(brief) {
    const b = brief || {};
    const qty = b.quantity ? `${b.quantity.value} pieces` : null;
    let budget = null;
    if (b.budget) {
      const sym = b.budget.currency === "USD" ? "$" : "₹";
      const amount = `${sym}${Number(b.budget.value).toLocaleString("en-IN")}`;
      const basis = b.budget.basis === "per_unit" ? "per piece" : b.budget.basis === "total" ? "in total" : "per piece or in total? (answer below)";
      budget = `${amount} ${basis}`;
    }
    const dl = b.deadline;
    const needed = dl ? (dl.label || (dl.urgent ? "as soon as possible" : null)) : null;
    const uses = (b.use_cases || []).map((u) => u.label).join(", ");
    // A craft with one standard size (a saree) supplies it itself: it is not something the buyer said, and not something
    // the buyer left out, so the row is not shown at all.
    const sizeIsTheCrafts = !!(b.size && b.size.assumed);
    return [
      { label: "Craft", value: (b.craft && b.craft.label) || null },
      { label: "Quantity", value: qty },
      sizeIsTheCrafts ? null : { label: "Size", value: (b.size && b.size.label) || null },
      { label: "Budget", value: budget },
      { label: "Needed by", value: needed },
      { label: "Use", value: uses || null },
    ].filter(Boolean).map((row) => ({ label: row.label, value: row.value, missing: !row.value }));
  }

  /** How the artisan's lead time sits against the buyer's deadline: {kind: fits|late|unknown, text}. */
  function deliveryLine(norm) {
    const d = norm && norm.delivery;
    if (!d) return { kind: "unknown", text: "No deadline to compare with" };
    if (d.status === "fits") {
      const spare = d.slack_days > 0 ? `, ${plural(d.slack_days, "day", "days")} to spare` : "";
      return { kind: "fits", text: `Meets your deadline (${d.need_label})${spare}` };
    }
    if (d.status === "late") return { kind: "late", text: `Misses your deadline (${d.need_label}) by ${plural(d.late_days, "day", "days")}` };
    return { kind: "unknown", text: "Lead time not stated" };
  }

  /** Inbox badge for a thread: new | opened | replied | accepted | declined. `opened` is the local demo signal. */
  function inboxStatus(thread, opened) {
    const s = thread && thread.status;
    if (s === "quoted" || s === "replied") return "replied";
    if (s === "accepted") return "accepted";
    if (s === "declined") return "declined";
    return opened ? "opened" : "new";
  }

  /** The five-step progress bar. stage: choose | write | sent | replied. */
  function stepperState(stage, opened) {
    const order = ["choose", "request", "inbox", "reply", "response"];
    let current;
    if (stage === "choose") current = 0;
    else if (stage === "write") current = 1;
    else if (stage === "sent") current = opened ? 3 : 2;
    else current = 5; // replied: every step is done
    return order.map((key, i) => ({ key, state: i < current ? "done" : i === current ? "current" : "todo" }));
  }

  /** The three-line request-to-reply timeline on the buyer's page. */
  function timelineSteps(info) {
    const name = info.artisanName;
    return [
      { key: "sent", state: info.sent ? "done" : "todo",
        text: `Request sent to ${name} (sample artisan, demo inbox)` },
      { key: "opened", state: info.opened ? "done" : info.sent ? "current" : "todo",
        text: info.opened ? `${name} opened the request (demo signal from the inbox tab)` : `Waiting for ${name} to open it in the inbox tab` },
      { key: "reply", state: info.replied ? "done" : info.opened ? "current" : "todo",
        text: info.replied ? `${name}'s reply is in (confirmed by the artisan before it was sent)` : `Waiting for ${name}'s reply` },
    ];
  }

  function fill(template, vars) {
    return String(template).replace(/\{(\w+)\}/g, (_, k) => (vars && k in vars ? vars[k] : ""));
  }

  // ---------------------------------------------------------------------------------------------
  // Demo state (localStorage, never throws; memory fallback so Node and private modes still work)
  // ---------------------------------------------------------------------------------------------
  const memory = {};
  function storage() {
    try { return typeof localStorage !== "undefined" ? localStorage : null; } catch (e) { return null; }
  }
  function readRaw(key) {
    const s = storage();
    try { return s ? s.getItem(key) : (key in memory ? memory[key] : null); } catch (e) { return null; }
  }
  function writeRaw(key, value) {
    const s = storage();
    try { if (s) s.setItem(key, value); else memory[key] = value; } catch (e) { memory[key] = value; }
  }
  function removeRaw(key) {
    const s = storage();
    try { if (s) s.removeItem(key); } catch (e) { /* ignore */ }
    delete memory[key];
  }
  function readJSON(key) {
    try { return JSON.parse(readRaw(key) || "null"); } catch (e) { return null; }
  }

  function loadStory() {
    const s = readJSON(KEYS.story);
    return s && parseId(s.threadId) !== null && parseId(s.briefId) !== null ? s : null;
  }
  function saveStory(story) { writeRaw(KEYS.story, JSON.stringify(story)); }
  function clearStory() { removeRaw(KEYS.story); removeRaw(KEYS.opened); removeRaw(KEYS.reply); }

  function markOpened(threadId) {
    writeRaw(KEYS.opened, JSON.stringify({ threadId: Number(threadId), at: Date.now() }));
  }
  function isOpened(threadId) {
    const o = readJSON(KEYS.opened);
    return !!(o && Number(o.threadId) === Number(threadId));
  }
  function markReplied(threadId) {
    writeRaw(KEYS.reply, JSON.stringify({ threadId: Number(threadId), at: Date.now() }));
  }

  function getDeviceId() {
    let id = readRaw(KEYS.device); // the same id the product and /sourcing use
    if (!id) {
      id = typeof crypto !== "undefined" && crypto.randomUUID
        ? crypto.randomUUID()
        : `vv-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
      writeRaw(KEYS.device, id);
    }
    return id;
  }

  function savedLang() {
    const l = readRaw(KEYS.lang);
    return (INBOX_LANGS.some((x) => x.code === l) || INBOX_EXTRA_LANGS.some((x) => x.code === l)) ? l : "hi";
  }
  function saveLang(code) { writeRaw(KEYS.lang, code); }
  function savedBuyerLang() {
    const l = readRaw(KEYS.buyerLang) || readRaw(KEYS.lang);
    return (l && (INBOX_I18N[l] || l === "en")) ? l : "en";
  }
  function saveBuyerLang(code) { writeRaw(KEYS.buyerLang, code); }

  // ---------------------------------------------------------------------------------------------
  // Browser helpers
  // ---------------------------------------------------------------------------------------------
  function el(tag, attrs, ...kids) {
    const node = document.createElement(tag);
    Object.entries(attrs || {}).forEach(([k, v]) => {
      if (v === null || v === undefined || v === false) return;
      if (k === "class") node.className = v;
      else if (k === "text") node.textContent = v;
      else if (k.startsWith("data-") || k === "role" || k === "type" || k === "for" || k === "lang" || k === "title" || k.startsWith("aria-")) node.setAttribute(k, v);
      else node[k] = v;
    });
    kids.flat().forEach((kid) => {
      if (kid === null || kid === undefined || kid === false) return;
      node.appendChild(typeof kid === "string" || typeof kid === "number" ? document.createTextNode(String(kid)) : kid);
    });
    return node;
  }

  function clear(node) {
    while (node && node.firstChild) node.removeChild(node.firstChild);
  }

  async function api(path, options) {
    const opts = options || {};
    const res = await fetch(path, {
      ...opts,
      headers: { "Content-Type": "application/json", "X-Device-Id": getDeviceId(), ...(opts.headers || {}) },
    });
    let body = null;
    try { body = await res.json(); } catch (e) { body = null; }
    if (!res.ok) {
      const err = new Error((body && body.detail) || `HTTP ${res.status}`);
      err.status = res.status;
      err.body = body;
      throw err;
    }
    return body;
  }

  function reduceMotion() {
    return typeof window !== "undefined" && window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  }

  /** Bring a section into view and move keyboard focus to its heading (so a screen reader announces the change). */
  function reveal(section, headingId) {
    if (!section) return;
    section.classList.remove("hidden");
    const h = headingId && document.getElementById(headingId);
    if (h) { h.setAttribute("tabindex", "-1"); try { h.focus({ preventScroll: true }); } catch (e) { /* ignore */ } }
    try { section.scrollIntoView({ behavior: reduceMotion() ? "auto" : "smooth", block: "start" }); } catch (e) { /* ignore */ }
  }

  return {
    KEYS, BUYER_URL, INBOX_URL, PROFILES, PRESETS, PRESETS_BY_CRAFT, presetsFor, CRAFT_IMAGES, ILLUSTRATION_NOTE, INBOX_I18N, INBOX_LANGS, INBOX_EXTRA_LANGS,
    parseId, inboxUrl, deskUrl, briefLang, previewText, money, plural, understoodRows, deliveryLine, inboxStatus,
    stepperState, timelineSteps, fill,
    loadStory, saveStory, clearStory, markOpened, isOpened, markReplied, getDeviceId, savedLang, saveLang, savedBuyerLang, saveBuyerLang, readJSON,
    el, clear, api, reveal, reduceMotion,
  };
});
