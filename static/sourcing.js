/* /sourcing: a buyer's brief -> ranked SAMPLE artisans -> (K3) threads and a quote comparison.
 *
 * Safety rules for this file:
 *  - everything that came from a person (brief text, artisan replies) is shown with textContent / createTextNode.
 *    Nothing here ever writes markup into the page; only DOM nodes and text are created (a test enforces it).
 *  - postMessage from the live-artisan frame is only trusted from our own origin AND our own frame.
 *  - the sample artisans are fictional and always labelled "SAMPLE DATA".
 */
"use strict";

// ---------------------------------------------------------------------------------------------
// Strings. en is the source; hi / mr / hr / gu are first drafts that NEED NATIVE REVIEW (CHANGES.md).
// ---------------------------------------------------------------------------------------------
const I18N = {
  en: {
    title: "Sourcing", subtitle: "Brief to artisans to comparison", back: "← Artisan desk",
    sampleNote: "The artisans on this page are fictional, made up for this demo. IDs are self-declared, never verified.",
    briefLabel: "Describe what you need",
    placeholder: "e.g. 50 Madhubani paintings, A3 size, budget ₹40,000, by 15 January, for wedding gifts",
    inputHint: "Type your request, or tap the mic and speak.",
    speak: "🎙️ Speak", stop: "⏹ Stop", understand: "Understand brief", chips: "Try a sample brief:",
    understood: "What I understood", craft: "Craft", style: "Style", quantity: "Quantity", size: "Size",
    budget: "Budget", deadline: "Deadline", useCase: "Use", notStated: "not stated", pieces: "pieces",
    perPiece: "per piece", total: "in total", basisOpen: "per piece or total? (answer below)",
    missing: "Not in your brief: ", choiceTitle: "💰 Per piece, or total?",
    whyFirst: "Why this artisan is first:",
    shareBtn: "Share link for another device", shareTitle: "Share with the live artisan", shareHint: "Anyone with this link can read this one request and send one quote for it, on any phone. It cannot open anything else. Share it only with the artisan.", shareExpires: "Valid until", shareCopy: "Copy link", shareCopied: "Copied.", shareError: "Could not make a share link. Please try again.", shareClose: "Close",
    matchTitle: "Best matches", matchNote: "Ranked by how well each sample artisan fits your brief. Every score is explained; nothing is assumed.",
    thArtisan: "Artisan", thFit: "Fit", thLead: "Usual lead", thWhy: "Why", days: "days", notFit: "Not a fit",
    noMic: "Voice typing is not available in this browser. Type here.",
    listening: "Listening…", heard: "Heard", error: "Something went wrong. Please try again.", reading: "Reading your brief…",
    emptyBrief: "Please type or say what you need first.", selfDeclared: "self-declared",
    pickHint: "Tick up to 3 artisans, then send the brief.", send: "Send brief to selected artisans",
    liveLabel: "Live artisan (a human answers by voice):", none: "none, all simulated",
    sent: "Brief sent.", tooMany: "Pick at most 3 artisans.", pickSome: "Pick at least one artisan.",
    commTitle: "Replies and comparison", waiting: "Waiting for a reply…", simulated: "SIMULATED", live: "LIVE",
    perPieceLbl: "Per piece", totalLbl: "Total", leadLbl: "Lead time", fitsDeadline: "meets the deadline",
    lateBy: "late by", toSpare: "to spare", noDeadline: "no firm deadline in the brief",
    verifiedOk: "✓ Terms verified", verifiedBad: "✗ Terms did not verify", unverified: "Not yet verified",
    cheapest: "Cheapest", fastest: "Fastest", ask: "Ask a question", accept: "Accept", decline: "Decline",
    accepted: "Accepted", declined: "Declined", viewOrder: "View order and receipt", reset: "Reset demo",
    resetDone: "Demo cleared.", resetAsk: "Clear this device's briefs and threads?",
    openLive: "Open the live artisan's desk", liveFor: "Live artisan desk for",
    simulateBtn: "Get a simulated reply", questionPrompt: "Your question for the artisan:",
    questionSaved: "Question sent to the artisan.", sampleCantAnswer: "Sample artisans cannot answer questions. Use the live artisan.",
    status_sent: "sent", status_replied: "replied (not confirmed)", status_quoted: "quoted",
    status_accepted: "accepted", status_declined: "declined", basedOnBrief: "quantity taken from your brief",
    simFailed: "The simulated reply did not pass verification, so it is not shown as a quote.",
    noQuoteReply: "This reply has no price, so it is not a quote.",
    reasons: {},
  },
  hi: {
    title: "सोर्सिंग", subtitle: "ब्रीफ से कारीगर तक, फिर तुलना", back: "← कारीगर डेस्क",
    sampleNote: "इस पेज के कारीगर काल्पनिक हैं, सिर्फ़ डेमो के लिए बनाए गए हैं। आईडी खुद बताई गई हैं, जाँची हुई नहीं।",
    briefLabel: "बताइए आपको क्या चाहिए",
    placeholder: "जैसे: 50 मधुबनी पेंटिंग, A3 साइज़, बजट ₹40,000, 15 जनवरी तक, शादी के गिफ्ट के लिए",
    inputHint: "अपनी ज़रूरत टाइप करें, या माइक दबाकर बोलें।",
    speak: "🎙️ बोलें", stop: "⏹ रोकें", understand: "ब्रीफ समझें", chips: "नमूना ब्रीफ आज़माएँ:",
    understood: "मैंने यह समझा", craft: "शिल्प", style: "शैली", quantity: "मात्रा", size: "साइज़",
    budget: "बजट", deadline: "आख़िरी तारीख", useCase: "उपयोग", notStated: "नहीं बताया", pieces: "पीस",
    perPiece: "प्रति पीस", total: "कुल", basisOpen: "प्रति पीस या कुल? (नीचे जवाब दें)",
    missing: "आपके ब्रीफ में नहीं है: ", choiceTitle: "💰 प्रति पीस या कुल?",
    whyFirst: "यह कारीगर पहले क्यों:",
    shareBtn: "दूसरे डिवाइस के लिए लिंक", shareTitle: "लाइव कारीगर के साथ साझा करें", shareHint: "इस लिंक वाला कोई भी, किसी भी फ़ोन पर, सिर्फ़ यह एक अनुरोध पढ़ सकता है और इसके लिए एक भाव भेज सकता है। इससे और कुछ नहीं खुलता। इसे सिर्फ़ कारीगर को भेजें।", shareExpires: "इस समय तक चालू", shareCopy: "लिंक कॉपी करें", shareCopied: "कॉपी हो गया।", shareError: "लिंक नहीं बन सका। कृपया दोबारा कोशिश करें।", shareClose: "बंद करें",
    matchTitle: "सबसे अच्छे मेल", matchNote: "हर नमूना कारीगर आपके ब्रीफ से कितना मेल खाता है, उसी हिसाब से क्रम। हर अंक की वजह दी गई है; कुछ भी अंदाज़े से नहीं।",
    thArtisan: "कारीगर", thFit: "मेल", thLead: "आम तैयारी समय", thWhy: "वजह", days: "दिन", notFit: "मेल नहीं खाते",
    noMic: "इस ब्राउज़र में आवाज़ से टाइपिंग नहीं है। यहाँ टाइप करें।",
    listening: "सुन रहे हैं…", heard: "सुना", error: "कुछ गड़बड़ हुई। कृपया दोबारा कोशिश करें।", reading: "ब्रीफ पढ़ रहे हैं…",
    emptyBrief: "पहले लिखें या बोलें कि आपको क्या चाहिए।", selfDeclared: "खुद बताई गई",
    pickHint: "अधिकतम 3 कारीगर चुनें, फिर ब्रीफ भेजें।", send: "चुने हुए कारीगरों को ब्रीफ भेजें",
    liveLabel: "लाइव कारीगर (कोई इंसान आवाज़ से जवाब देगा):", none: "कोई नहीं, सब नमूना",
    sent: "ब्रीफ भेज दिया।", tooMany: "अधिकतम 3 कारीगर चुनें।", pickSome: "कम से कम एक कारीगर चुनें।",
    commTitle: "जवाब और तुलना", waiting: "जवाब का इंतज़ार…", simulated: "नमूना (SIMULATED)", live: "लाइव",
    perPieceLbl: "प्रति पीस", totalLbl: "कुल", leadLbl: "तैयारी समय", fitsDeadline: "आख़िरी तारीख तक हो जाएगा",
    lateBy: "देर:", toSpare: "बचेंगे", noDeadline: "ब्रीफ में पक्की तारीख नहीं है",
    verifiedOk: "✓ शर्तें जाँची गईं", verifiedBad: "✗ शर्तें मेल नहीं खाईं", unverified: "अभी जाँच नहीं हुई",
    cheapest: "सबसे सस्ता", fastest: "सबसे तेज़", ask: "सवाल पूछें", accept: "मंज़ूर करें", decline: "मना करें",
    accepted: "मंज़ूर", declined: "मना किया", viewOrder: "ऑर्डर और रसीद देखें", reset: "डेमो साफ़ करें",
    resetDone: "डेमो साफ़ हो गया।", resetAsk: "इस डिवाइस के सारे ब्रीफ और थ्रेड मिटाएँ?",
    openLive: "लाइव कारीगर का डेस्क खोलें", liveFor: "लाइव कारीगर डेस्क:",
    simulateBtn: "नमूना जवाब लें", questionPrompt: "कारीगर के लिए आपका सवाल:",
    questionSaved: "सवाल कारीगर को भेज दिया।", sampleCantAnswer: "नमूना कारीगर सवालों के जवाब नहीं दे सकते। लाइव कारीगर चुनें।",
    status_sent: "भेजा", status_replied: "जवाब आया (पक्का नहीं)", status_quoted: "भाव आया",
    status_accepted: "मंज़ूर", status_declined: "मना", basedOnBrief: "मात्रा आपके ब्रीफ से ली गई",
    simFailed: "नमूना जवाब जाँच में पास नहीं हुआ, इसलिए उसे भाव की तरह नहीं दिखाया।",
    noQuoteReply: "इस जवाब में भाव नहीं है, इसलिए यह भाव नहीं माना गया।",
    reasons: {
      craft_match: "{craft} बनाते हैं, जैसा माँगा।", craft_mismatch: "{craft} बनाते हैं, {wanted} नहीं।",
      style_match: "{style} शैली में काम करते हैं।", style_missing: "{style} शैली की सूची में नहीं है।",
      capacity_ok: "महीने की क्षमता {capacity} पीस, माँगे गए {quantity} पीस के लिए काफ़ी।",
      capacity_short: "महीने की क्षमता {capacity} पीस है, माँगे गए {quantity} से कम।",
      lead_ok: "आम तैयारी समय {lead} दिन, आख़िरी तारीख तक हो जाएगा ({slack} दिन बचेंगे)।",
      lead_late: "आम तैयारी समय {lead} दिन, आख़िरी तारीख से {late} दिन ज़्यादा।",
      budget_in_range: "प्रति पीस बजट {budget} इनके आम दाम {low}-{high} के अंदर है।",
      budget_above_range: "प्रति पीस बजट {budget} इनके आम दाम {low}-{high} से ऊपर है।",
      budget_below_range: "प्रति पीस बजट {budget} इनके आम दाम {low}-{high} से कम है।",
    },
  },
  mr: {
    title: "सोर्सिंग", subtitle: "ब्रीफपासून कारागिरांपर्यंत, मग तुलना", back: "← कारागीर डेस्क",
    sampleNote: "या पानावरील कारागीर काल्पनिक आहेत, फक्त डेमोसाठी बनवले आहेत. आयडी स्वतः सांगितलेले आहेत, तपासलेले नाहीत.",
    briefLabel: "तुम्हाला काय हवे ते सांगा",
    placeholder: "उदा. 50 मधुबनी पेंटिंग, A3 आकार, बजेट ₹40,000, 15 जानेवारीपर्यंत, लग्नाच्या भेटीसाठी",
    inputHint: "तुमची गरज टाइप करा, किंवा माइक दाबून बोला.",
    speak: "🎙️ बोला", stop: "⏹ थांबवा", understand: "ब्रीफ समजून घ्या", chips: "नमुना ब्रीफ वापरून पहा:",
    understood: "मला हे समजले", craft: "कला", style: "शैली", quantity: "संख्या", size: "आकार",
    budget: "बजेट", deadline: "अंतिम तारीख", useCase: "वापर", notStated: "सांगितले नाही", pieces: "नग",
    perPiece: "प्रति नग", total: "एकूण", basisOpen: "प्रति नग की एकूण? (खाली उत्तर द्या)",
    missing: "तुमच्या ब्रीफमध्ये नाही: ", choiceTitle: "💰 प्रति नग की एकूण?",
    whyFirst: "हे कारागीर पहिले का:",
    shareBtn: "दुसऱ्या डिव्हाइससाठी दुवा", shareTitle: "लाइव्ह कारागिराबरोबर शेअर करा", shareHint: "या दुव्यावरून कोणीही, कोणत्याही फोनवर, फक्त ही एक विनंती वाचू शकतो आणि त्यासाठी एक भाव पाठवू शकतो. यातून दुसरे काहीही उघडत नाही. हा फक्त कारागिराला पाठवा.", shareExpires: "इथपर्यंत चालू", shareCopy: "दुवा कॉपी करा", shareCopied: "कॉपी झाले.", shareError: "दुवा तयार करता आला नाही. कृपया पुन्हा प्रयत्न करा.", shareClose: "बंद करा",
    matchTitle: "सर्वोत्तम जुळणारे", matchNote: "प्रत्येक नमुना कारागीर तुमच्या ब्रीफशी किती जुळतो त्यानुसार क्रम. प्रत्येक गुणाचे कारण दिले आहे; काहीही अंदाजाने नाही.",
    thArtisan: "कारागीर", thFit: "जुळणी", thLead: "नेहमीचा कालावधी", thWhy: "कारण", days: "दिवस", notFit: "जुळत नाहीत",
    noMic: "या ब्राउझरमध्ये आवाजाने टाइपिंग नाही. इथे टाइप करा.",
    listening: "ऐकत आहे…", heard: "ऐकले", error: "काहीतरी चुकले. कृपया पुन्हा प्रयत्न करा.", reading: "ब्रीफ वाचत आहे…",
    emptyBrief: "आधी तुम्हाला काय हवे ते लिहा किंवा बोला.", selfDeclared: "स्वतः सांगितलेले",
    pickHint: "जास्तीत जास्त 3 कारागीर निवडा, मग ब्रीफ पाठवा.", send: "निवडलेल्या कारागिरांना ब्रीफ पाठवा",
    liveLabel: "लाइव्ह कारागीर (कोणीतरी माणूस आवाजाने उत्तर देईल):", none: "कोणी नाही, सर्व नमुना",
    sent: "ब्रीफ पाठवले.", tooMany: "जास्तीत जास्त 3 कारागीर निवडा.", pickSome: "किमान एक कारागीर निवडा.",
    commTitle: "उत्तरे आणि तुलना", waiting: "उत्तराची वाट पाहत आहे…", simulated: "नमुना (SIMULATED)", live: "लाइव्ह",
    perPieceLbl: "प्रति नग", totalLbl: "एकूण", leadLbl: "तयारीचा कालावधी", fitsDeadline: "अंतिम तारखेपर्यंत होईल",
    lateBy: "उशीर:", toSpare: "शिल्लक", noDeadline: "ब्रीफमध्ये निश्चित तारीख नाही",
    verifiedOk: "✓ अटी तपासल्या", verifiedBad: "✗ अटी जुळल्या नाहीत", unverified: "अजून तपासले नाही",
    cheapest: "सर्वात स्वस्त", fastest: "सर्वात जलद", ask: "प्रश्न विचारा", accept: "मान्य करा", decline: "नकार द्या",
    accepted: "मान्य", declined: "नकार", viewOrder: "ऑर्डर आणि पावती पहा", reset: "डेमो साफ करा",
    resetDone: "डेमो साफ झाला.", resetAsk: "या डिव्हाइसचे सर्व ब्रीफ आणि थ्रेड पुसायचे?",
    openLive: "लाइव्ह कारागिराचा डेस्क उघडा", liveFor: "लाइव्ह कारागीर डेस्क:",
    simulateBtn: "नमुना उत्तर मिळवा", questionPrompt: "कारागिरासाठी तुमचा प्रश्न:",
    questionSaved: "प्रश्न कारागिराला पाठवला.", sampleCantAnswer: "नमुना कारागीर प्रश्नांना उत्तर देऊ शकत नाहीत. लाइव्ह कारागीर निवडा.",
    status_sent: "पाठवले", status_replied: "उत्तर आले (पक्के नाही)", status_quoted: "भाव आला",
    status_accepted: "मान्य", status_declined: "नकार", basedOnBrief: "संख्या तुमच्या ब्रीफमधून घेतली",
    simFailed: "नमुना उत्तर तपासणीत पास झाले नाही, म्हणून भाव म्हणून दाखवले नाही.",
    noQuoteReply: "या उत्तरात भाव नाही, म्हणून हा भाव मानला नाही.",
    reasons: {
      craft_match: "{craft} बनवतात, जसे मागितले.", craft_mismatch: "{craft} बनवतात, {wanted} नाही.",
      style_match: "{style} शैलीत काम करतात.", style_missing: "{style} शैली यादीत नाही.",
      capacity_ok: "महिन्याची क्षमता {capacity} नग, मागितलेल्या {quantity} नगांसाठी पुरेशी.",
      capacity_short: "महिन्याची क्षमता {capacity} नग आहे, मागितलेल्या {quantity} पेक्षा कमी.",
      lead_ok: "नेहमीचा कालावधी {lead} दिवस, अंतिम तारखेपर्यंत होईल ({slack} दिवस शिल्लक).",
      lead_late: "नेहमीचा कालावधी {lead} दिवस, अंतिम तारखेपेक्षा {late} दिवस जास्त.",
      budget_in_range: "प्रति नग बजेट {budget} यांच्या नेहमीच्या दर {low}-{high} मध्ये आहे.",
      budget_above_range: "प्रति नग बजेट {budget} यांच्या नेहमीच्या दर {low}-{high} पेक्षा जास्त आहे.",
      budget_below_range: "प्रति नग बजेट {budget} यांच्या नेहमीच्या दर {low}-{high} पेक्षा कमी आहे.",
    },
  },
  hr: {
    title: "सोर्सिंग", subtitle: "ब्रीफ तै कारीगर तक, फेर तुलना", back: "← कारीगर डेस्क",
    sampleNote: "इस पेज के कारीगर बणावटी सैं, बस डेमो खातर बणाए सैं। आईडी खुद बताई होई सैं, जाँची होई कोनी।",
    briefLabel: "बता तनै के चाहिए",
    placeholder: "जियां: 50 मधुबनी पेंटिंग, A3 साइज़, बजट ₹40,000, 15 जनवरी तक, ब्याह के गिफ्ट खातर",
    inputHint: "अपणी जरूरत टाइप कर, या माइक दबाकै बोल।",
    speak: "🎙️ बोल", stop: "⏹ रोक", understand: "ब्रीफ समझ", chips: "नमूना ब्रीफ आज़मा:",
    understood: "मनै यो समझ्या", craft: "शिल्प", style: "शैली", quantity: "गिनती", size: "साइज़",
    budget: "बजट", deadline: "आखिरी तारीख", useCase: "काम", notStated: "बताया कोनी", pieces: "पीस",
    perPiece: "एक पीस का", total: "कुल", basisOpen: "एक पीस का कै कुल? (नीचे जवाब दे)",
    missing: "तेरे ब्रीफ मैं कोनी: ", choiceTitle: "💰 एक पीस का कै कुल?",
    whyFirst: "यो कारीगर पहले क्यूँ:",
    shareBtn: "दूसरे डिवाइस खातर लिंक", shareTitle: "लाइव कारीगर कै साथ साझा कर", shareHint: "इस लिंक आळा कोय भी, किसै भी फोन पै, बस यो एक अनुरोध पढ़ सकै सै अर इसकी खातर एक भाव भेज सकै सै। इसतै और किमे कोनी खुलै। इसनै बस कारीगर नै भेज।", shareExpires: "इस टेम ताईं चालू", shareCopy: "लिंक कॉपी कर", shareCopied: "कॉपी होग्या।", shareError: "लिंक कोनी बण सक्या। फेर कोशिश कर।", shareClose: "बंद कर",
    matchTitle: "सबतै बढ़िया मेल", matchNote: "हर नमूना कारीगर तेरे ब्रीफ तै कितना मेल खावै सै, उसे हिसाब तै क्रम। हर अंक की वजह लिखी सै; किमे भी अंदाज़े तै कोनी।",
    thArtisan: "कारीगर", thFit: "मेल", thLead: "आम टेम", thWhy: "वजह", days: "दिन", notFit: "मेल कोनी खाते",
    noMic: "इस ब्राउज़र मैं बोलकै टाइपिंग कोनी। यहाँ टाइप कर।",
    listening: "सुण रह्या सूं…", heard: "सुण्या", error: "किमे गड़बड़ होगी। फेर कोशिश कर।", reading: "ब्रीफ पढ़ रह्या सूं…",
    emptyBrief: "पहल्यां लिख या बोल के चाहिए।", selfDeclared: "खुद बताई होई",
    pickHint: "ज्यादा तै ज्यादा 3 कारीगर चुण, फेर ब्रीफ भेज।", send: "चुणे होए कारीगरां नै ब्रीफ भेज",
    liveLabel: "लाइव कारीगर (कोई माणस आवाज़ तै जवाब देगा):", none: "कोई कोनी, सारे नमूना",
    sent: "ब्रीफ भेज दिया।", tooMany: "ज्यादा तै ज्यादा 3 कारीगर चुण।", pickSome: "कम तै कम एक कारीगर चुण।",
    commTitle: "जवाब अर तुलना", waiting: "जवाब की उडीक…", simulated: "नमूना (SIMULATED)", live: "लाइव",
    perPieceLbl: "एक पीस का", totalLbl: "कुल", leadLbl: "तैयारी का टेम", fitsDeadline: "आखिरी तारीख तक होज्यागा",
    lateBy: "देर:", toSpare: "बचैंगे", noDeadline: "ब्रीफ मैं पक्की तारीख कोनी",
    verifiedOk: "✓ शर्त जाँच ली", verifiedBad: "✗ शर्त मेल कोनी खाई", unverified: "अभी जाँच कोनी होई",
    cheapest: "सबतै सस्ता", fastest: "सबतै तेज़", ask: "सवाल पूछ", accept: "मंज़ूर कर", decline: "ना कर",
    accepted: "मंज़ूर", declined: "ना करी", viewOrder: "ऑर्डर अर रसीद देख", reset: "डेमो साफ़ कर",
    resetDone: "डेमो साफ़ होग्या।", resetAsk: "इस डिवाइस के सारे ब्रीफ अर थ्रेड मेट दें?",
    openLive: "लाइव कारीगर का डेस्क खोल", liveFor: "लाइव कारीगर डेस्क:",
    simulateBtn: "नमूना जवाब ले", questionPrompt: "कारीगर खातर तेरा सवाल:",
    questionSaved: "सवाल कारीगर नै भेज दिया।", sampleCantAnswer: "नमूना कारीगर सवालां के जवाब कोनी दे सकते। लाइव कारीगर चुण।",
    status_sent: "भेज्या", status_replied: "जवाब आया (पक्का कोनी)", status_quoted: "भाव आया",
    status_accepted: "मंज़ूर", status_declined: "ना", basedOnBrief: "गिनती तेरे ब्रीफ तै ली",
    simFailed: "नमूना जवाब जाँच मैं पास कोनी होया, इस खातर भाव की तरियां कोनी दिखाया।",
    noQuoteReply: "इस जवाब मैं भाव कोनी, इस खातर इसनै भाव कोनी माण्या।",
    reasons: {
      craft_match: "{craft} बणावै सै, जियां माँग्या।", craft_mismatch: "{craft} बणावै सै, {wanted} कोनी।",
      style_match: "{style} शैली मैं काम करै सै।", style_missing: "{style} शैली सूची मैं कोनी।",
      capacity_ok: "महीने की क्षमता {capacity} पीस, माँगे होए {quantity} पीस खातर ठीक।",
      capacity_short: "महीने की क्षमता {capacity} पीस सै, माँगे होए {quantity} तै कम।",
      lead_ok: "आम टेम {lead} दिन, आखिरी तारीख तक होज्यागा ({slack} दिन बचैंगे)।",
      lead_late: "आम टेम {lead} दिन, आखिरी तारीख तै {late} दिन ज्यादा।",
      budget_in_range: "एक पीस का बजट {budget} इसके आम भाव {low}-{high} कै भीतर सै।",
      budget_above_range: "एक पीस का बजट {budget} इसके आम भाव {low}-{high} तै ऊपर सै।",
      budget_below_range: "एक पीस का बजट {budget} इसके आम भाव {low}-{high} तै नीच्चै सै।",
    },
  },
  gu: {
    title: "સોર્સિંગ", subtitle: "બ્રીફથી કારીગર સુધી, પછી સરખામણી", back: "← કારીગર ડેસ્ક",
    sampleNote: "આ પાનાના કારીગરો કાલ્પનિક છે, ફક્ત ડેમો માટે બનાવ્યા છે. આઈડી જાતે જણાવેલા છે, ચકાસેલા નથી.",
    briefLabel: "તમારે શું જોઈએ છે તે જણાવો",
    placeholder: "દા.ત. 50 મધુબની પેઇન્ટિંગ, A3 સાઇઝ, બજેટ ₹40,000, 15 જાન્યુઆરી સુધી, લગ્નની ભેટ માટે",
    inputHint: "તમારી જરૂરિયાત ટાઇપ કરો, અથવા માઇક દબાવીને બોલો.",
    speak: "🎙️ બોલો", stop: "⏹ અટકાવો", understand: "બ્રીફ સમજો", chips: "નમૂના બ્રીફ અજમાવો:",
    understood: "મેં આ સમજ્યું", craft: "કળા", style: "શૈલી", quantity: "જથ્થો", size: "સાઇઝ",
    budget: "બજેટ", deadline: "છેલ્લી તારીખ", useCase: "ઉપયોગ", notStated: "જણાવ્યું નથી", pieces: "નંગ",
    perPiece: "પ્રતિ નંગ", total: "કુલ", basisOpen: "પ્રતિ નંગ કે કુલ? (નીચે જવાબ આપો)",
    missing: "તમારા બ્રીફમાં નથી: ", choiceTitle: "💰 પ્રતિ નંગ કે કુલ?",
    whyFirst: "આ કારીગર પહેલા કેમ:",
    shareBtn: "બીજા ડિવાઇસ માટે લિંક", shareTitle: "લાઇવ કારીગર સાથે શેર કરો", shareHint: "આ લિંક ધરાવનાર કોઈ પણ, કોઈ પણ ફોન પર, ફક્ત આ એક વિનંતી વાંચી શકે છે અને તેના માટે એક ભાવ મોકલી શકે છે. તેનાથી બીજું કંઈ ખૂલતું નથી. તેને ફક્ત કારીગરને મોકલો.", shareExpires: "આ સમય સુધી ચાલુ", shareCopy: "લિંક કૉપિ કરો", shareCopied: "કૉપિ થયું.", shareError: "લિંક બની શકી નથી. ફરી પ્રયત્ન કરો.", shareClose: "બંધ કરો",
    matchTitle: "શ્રેષ્ઠ મેળ", matchNote: "દરેક નમૂના કારીગર તમારા બ્રીફ સાથે કેટલો મળે છે તે પ્રમાણે ક્રમ. દરેક ગુણનું કારણ આપ્યું છે; કંઈ પણ અંદાજે નથી.",
    thArtisan: "કારીગર", thFit: "મેળ", thLead: "સામાન્ય સમય", thWhy: "કારણ", days: "દિવસ", notFit: "મેળ ખાતા નથી",
    noMic: "આ બ્રાઉઝરમાં અવાજથી ટાઇપિંગ નથી. અહીં ટાઇપ કરો.",
    listening: "સાંભળી રહ્યા છીએ…", heard: "સાંભળ્યું", error: "કંઈક ખોટું થયું. ફરી પ્રયત્ન કરો.", reading: "બ્રીફ વાંચી રહ્યા છીએ…",
    emptyBrief: "પહેલા લખો અથવા બોલો કે તમને શું જોઈએ છે.", selfDeclared: "જાતે જણાવેલ",
    pickHint: "વધુમાં વધુ 3 કારીગર પસંદ કરો, પછી બ્રીફ મોકલો.", send: "પસંદ કરેલા કારીગરોને બ્રીફ મોકલો",
    liveLabel: "લાઇવ કારીગર (કોઈ માણસ અવાજથી જવાબ આપશે):", none: "કોઈ નહીં, બધા નમૂના",
    sent: "બ્રીફ મોકલ્યું.", tooMany: "વધુમાં વધુ 3 કારીગર પસંદ કરો.", pickSome: "ઓછામાં ઓછો એક કારીગર પસંદ કરો.",
    commTitle: "જવાબો અને સરખામણી", waiting: "જવાબની રાહ…", simulated: "નમૂના (SIMULATED)", live: "લાઇવ",
    perPieceLbl: "પ્રતિ નંગ", totalLbl: "કુલ", leadLbl: "તૈયારીનો સમય", fitsDeadline: "છેલ્લી તારીખ સુધી થઈ જશે",
    lateBy: "મોડું:", toSpare: "બાકી", noDeadline: "બ્રીફમાં પાક્કી તારીખ નથી",
    verifiedOk: "✓ શરતો ચકાસી", verifiedBad: "✗ શરતો મળતી નથી", unverified: "હજી ચકાસ્યું નથી",
    cheapest: "સૌથી સસ્તું", fastest: "સૌથી ઝડપી", ask: "પ્રશ્ન પૂછો", accept: "મંજૂર કરો", decline: "ના પાડો",
    accepted: "મંજૂર", declined: "ના પાડી", viewOrder: "ઓર્ડર અને રસીદ જુઓ", reset: "ડેમો સાફ કરો",
    resetDone: "ડેમો સાફ થયો.", resetAsk: "આ ડિવાઇસના બધા બ્રીફ અને થ્રેડ કાઢી નાખવા?",
    openLive: "લાઇવ કારીગરનું ડેસ્ક ખોલો", liveFor: "લાઇવ કારીગર ડેસ્ક:",
    simulateBtn: "નમૂના જવાબ મેળવો", questionPrompt: "કારીગર માટે તમારો પ્રશ્ન:",
    questionSaved: "પ્રશ્ન કારીગરને મોકલ્યો.", sampleCantAnswer: "નમૂના કારીગરો પ્રશ્નોના જવાબ આપી શકતા નથી. લાઇવ કારીગર પસંદ કરો.",
    status_sent: "મોકલ્યું", status_replied: "જવાબ આવ્યો (પાક્કો નથી)", status_quoted: "ભાવ આવ્યો",
    status_accepted: "મંજૂર", status_declined: "ના", basedOnBrief: "જથ્થો તમારા બ્રીફમાંથી લીધો",
    simFailed: "નમૂના જવાબ ચકાસણીમાં પાસ ન થયો, તેથી ભાવ તરીકે બતાવ્યો નથી.",
    noQuoteReply: "આ જવાબમાં ભાવ નથી, તેથી તેને ભાવ ગણ્યો નથી.",
    reasons: {
      craft_match: "{craft} બનાવે છે, જેમ માંગ્યું.", craft_mismatch: "{craft} બનાવે છે, {wanted} નહીં.",
      style_match: "{style} શૈલીમાં કામ કરે છે.", style_missing: "{style} શૈલી યાદીમાં નથી.",
      capacity_ok: "મહિનાની ક્ષમતા {capacity} નંગ, માંગેલા {quantity} નંગ માટે પૂરતી.",
      capacity_short: "મહિનાની ક્ષમતા {capacity} નંગ છે, માંગેલા {quantity} કરતાં ઓછી.",
      lead_ok: "સામાન્ય સમય {lead} દિવસ, છેલ્લી તારીખ સુધી થઈ જશે ({slack} દિવસ બાકી).",
      lead_late: "સામાન્ય સમય {lead} દિવસ, છેલ્લી તારીખ કરતાં {late} દિવસ વધુ.",
      budget_in_range: "પ્રતિ નંગ બજેટ {budget} તેમના સામાન્ય ભાવ {low}-{high} ની અંદર છે.",
      budget_above_range: "પ્રતિ નંગ બજેટ {budget} તેમના સામાન્ય ભાવ {low}-{high} કરતાં ઉપર છે.",
      budget_below_range: "પ્રતિ નંગ બજેટ {budget} તેમના સામાન્ય ભાવ {low}-{high} કરતાં ઓછું છે.",
    },
  },
};

// ---------------------------------------------------------------------------------------------
// State and small helpers
// ---------------------------------------------------------------------------------------------
function getOrCreateDeviceId() {
  try {
    let id = localStorage.getItem("vyaparDeviceId"); // the same id the artisan desk uses
    if (!id) {
      id = typeof crypto !== "undefined" && crypto.randomUUID
        ? crypto.randomUUID()
        : `vv-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
      localStorage.setItem("vyaparDeviceId", id);
    }
    return id;
  } catch {
    return "ephemeral-device";
  }
}

const state = {
  deviceId: getOrCreateDeviceId(),
  ui: "en",
  brief: null,        // last /api/brief payload
  match: null,        // last /api/match payload
  recognition: null,
  listening: false,
  picked: [],          // artisan ids ticked in the table (max 3)
  threads: [],         // last /api/briefs/{id}/threads
  poller: null,
  liveThreadId: null,
  liveFrame: null,
  liveWindow: null,
  simulating: new Set(),
  notice: "",
};
const MAX_PICK = 3;

const $ = (id) => document.getElementById(id);
const tr = (key) => (I18N[state.ui] && I18N[state.ui][key]) || I18N.en[key] || key;

function el(tag, attrs, ...kids) {
  const node = document.createElement(tag);
  Object.entries(attrs || {}).forEach(([k, v]) => {
    if (v === null || v === undefined || v === false) return;
    if (k === "class") node.className = v;
    else if (k === "text") node.textContent = v;
    else if (k.startsWith("data-") || k === "role" || k === "type" || k === "for" || k.startsWith("aria-")) node.setAttribute(k, v);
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

function fmtINR(value) {
  const n = Math.round(Number(value) || 0);
  return `₹${n.toLocaleString("en-IN")}`;
}

async function api(path, options = {}) {
  const res = await fetch(path, {
    ...options,
    headers: { "Content-Type": "application/json", "X-Device-Id": state.deviceId, ...(options.headers || {}) },
  });
  let body = null;
  try { body = await res.json(); } catch { body = null; }
  if (!res.ok) {
    const err = new Error((body && body.detail) || `HTTP ${res.status}`);
    err.status = res.status;
    err.body = body;
    throw err;
  }
  return body;
}

function setStatus(text) {
  const node = $("micStatus");
  if (node) node.textContent = text || "";
}

// ---------------------------------------------------------------------------------------------
// Language
// ---------------------------------------------------------------------------------------------
function spokenChoiceLang() {
  return ["hi", "mr", "hr", "gu"].includes(state.ui) ? state.ui : "hi";
}

function applyLanguage(code) {
  state.ui = I18N[code] ? code : "en";
  try { localStorage.setItem("vyaparSourcingLang", state.ui); } catch {}
  document.documentElement.lang = state.ui === "hr" ? "hi" : state.ui;
  const set = (id, key, attr) => {
    const node = $(id);
    if (!node) return;
    if (attr) node.setAttribute(attr, tr(key));
    else node.textContent = tr(key);
  };
  set("srcTitle", "title"); set("srcSubtitle", "subtitle"); set("srcBack", "back");
  set("srcSampleNote", "sampleNote"); set("briefLabel", "briefLabel"); set("briefText", "placeholder", "placeholder");
  set("inputHint", "inputHint"); set("understandBtn", "understand"); set("chipsTitle", "chips");
  set("briefCardTitle", "understood"); set("srcChoiceTitle", "choiceTitle");
  set("matchTitle", "matchTitle"); set("matchNote", "matchNote");
  set("thArtisan", "thArtisan"); set("thFit", "thFit"); set("thLead", "thLead"); set("thWhy", "thWhy");
  set("excludedTitle", "notFit");
  const mic = $("micBtn");
  if (mic) mic.textContent = state.listening ? tr("stop") : tr("speak");
  applyThreadLanguage();
  if (state.brief) renderBrief(state.brief);
  if (state.match) { renderMatches(state.match); restorePicks(); }
  renderThreads();
}

// ---------------------------------------------------------------------------------------------
// Voice input (browser speech recognition). Flow-app dictation just types into the same box.
// ---------------------------------------------------------------------------------------------
function toggleMic() {
  const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRec) {
    setStatus(tr("noMic"));
    return;
  }
  if (state.listening && state.recognition) {
    state.recognition.stop();
    return;
  }
  const rec = new SpeechRec();
  rec.lang = $("micLang").value;
  rec.interimResults = true;
  rec.continuous = false;
  const box = $("briefText");
  const before = box.value ? `${box.value.trim()} ` : "";
  rec.onstart = () => { state.listening = true; $("micBtn").textContent = tr("stop"); setStatus(tr("listening")); };
  rec.onresult = (event) => {
    let said = "";
    for (let i = 0; i < event.results.length; i += 1) said += event.results[i][0].transcript;
    box.value = `${before}${said}`.trim();
  };
  rec.onerror = () => setStatus(tr("noMic"));
  rec.onend = () => {
    state.listening = false;
    $("micBtn").textContent = tr("speak");
    if (box.value.trim()) setStatus(`${tr("heard")}: ${box.value.trim()}`);
  };
  state.recognition = rec;
  try { rec.start(); } catch { setStatus(tr("noMic")); }
}

// ---------------------------------------------------------------------------------------------
// 1. Understand the brief
// ---------------------------------------------------------------------------------------------
async function understandBrief() {
  const text = $("briefText").value.trim();
  if (!text) { setStatus(tr("emptyBrief")); return; }
  setStatus(tr("reading"));
  try {
    const data = await api("/api/brief", { method: "POST", body: JSON.stringify({ text, lang: spokenChoiceLang() }) });
    state.brief = data;
    state.match = null;
    resetThreadsUi();
    rememberBrief(data.brief_id);
    setStatus("");
    renderBrief(data);
    await afterBrief();
  } catch (err) {
    setStatus(tr("error"));
  }
}

async function afterBrief() {
  const data = state.brief;
  if (data && data.confirm_choices && data.confirm_choices.length) {
    $("matchCard").classList.add("hidden");
    return; // the question must be answered before anything is compared
  }
  await loadMatches();
}

function fieldRow(label, value, note, missing) {
  return el("div", { class: `brief-field${missing ? " is-missing" : ""}` },
    el("dt", { text: label }),
    el("dd", null, missing ? tr("notStated") : value, note ? el("span", { class: "note", text: note }) : null));
}

function renderBrief(data) {
  const b = data.brief || {};
  const card = $("briefCard");
  const list = $("briefFields");
  card.classList.remove("hidden");
  clear(list);
  const qty = b.quantity ? `${b.quantity.value} ${tr("pieces")}` : null;
  let budgetText = null;
  let budgetNote = null;
  if (b.budget) {
    const sym = b.budget.currency === "USD" ? "$" : "₹";
    budgetText = `${sym}${Number(b.budget.value).toLocaleString("en-IN")}`;
    budgetNote = b.budget.basis === "per_unit" ? tr("perPiece") : b.budget.basis === "total" ? tr("total") : tr("basisOpen");
  }
  const dl = b.deadline;
  const dlText = dl ? (dl.label || (dl.urgent ? "ASAP" : null)) : null;
  list.append(
    fieldRow(tr("craft"), b.craft && b.craft.label, null, !b.craft),
    fieldRow(tr("style"), b.style && b.style.label, null, !b.style),
    fieldRow(tr("quantity"), qty, null, !qty),
    fieldRow(tr("size"), b.size && b.size.label, null, !b.size),
    fieldRow(tr("budget"), budgetText, budgetNote, !b.budget),
    fieldRow(tr("deadline"), dlText, dl && dl.note ? dl.note : null, !dlText),
    fieldRow(tr("useCase"), (b.use_cases || []).map((u) => u.label).join(", "), null, !(b.use_cases || []).length),
  );
  const miss = $("briefMissing");
  if ((b.missing || []).length) {
    miss.textContent = `${tr("missing")}${b.missing.join(", ")}`;
    miss.classList.remove("hidden");
  } else {
    miss.classList.add("hidden");
  }
  renderChoice(data);
}

function renderChoice(data) {
  const card = $("srcChoiceCard");
  const choices = (data && data.confirm_choices) || [];
  if (!choices.length) { card.classList.add("hidden"); return; }
  const c = choices[0];
  card.classList.remove("hidden");
  $("srcChoiceQuestion").textContent = c.question_en || c.spoken_question || "";
  const local = $("srcChoiceLocal");
  if (state.ui !== "en" && c.spoken_question) {
    local.textContent = c.spoken_question;
    local.classList.remove("hidden");
  } else {
    local.classList.add("hidden");
  }
  const [unit, total] = c.options || [];
  const label = (opt) => (state.ui === "en" ? opt.label_en : `${opt.label} (${opt.label_en})`);
  $("srcChoiceUnit").textContent = unit ? label(unit) : "";
  $("srcChoiceTotal").textContent = total ? label(total) : "";
}

async function answerChoice(option) {
  if (!state.brief) return;
  try {
    const data = await api(`/api/briefs/${state.brief.brief_id}/resolve-choice`, {
      method: "POST", body: JSON.stringify({ chosen_option: option, lang: spokenChoiceLang() }),
    });
    state.brief = data;
    renderBrief(data);
    await loadMatches();
  } catch (err) {
    setStatus(tr("error"));
  }
}

// ---------------------------------------------------------------------------------------------
// 2. Ranked matches (SAMPLE artisans)
// ---------------------------------------------------------------------------------------------
async function loadMatches() {
  if (!state.brief) return;
  try {
    state.match = await api(`/api/match?brief_id=${encodeURIComponent(state.brief.brief_id)}`);
    renderMatches(state.match);
    onMatchesReady();
  } catch (err) {
    setStatus(tr("error"));
  }
}

function reasonText(reason) {
  const template = (I18N[state.ui].reasons || {})[reason.code];
  if (!template) return reason.text; // English wording from the server when there is no translation
  const p = reason.params || {};
  const money = new Set(["budget", "low", "high"]);
  return template.replace(/\{(\w+)\}/g, (_, key) => {
    if (!(key in p)) return "";
    return money.has(key) ? fmtINR(p[key]) : String(p[key]);
  });
}

function reasonList(reasons) {
  return el("ul", { class: "reasons" }, (reasons || []).map((r) =>
    el("li", { class: r.ok === true ? "ok" : r.ok === false ? "bad" : "neutral", text: reasonText(r) })));
}

function artisanCell(artisan) {
  const ids = (artisan.declared_ids || []).map((label) => el("span", { class: "id-badge", text: `${label}` }));
  // A small picture of the CRAFT, an illustration made for this demo (never a photo of the person or of real work)
  const pic = artisan.illustration
    ? el("img", { class: "craft-thumb", src: artisan.illustration, alt: artisan.illustration_alt || "", title: artisan.illustration_note || "Illustrative image",
        width: "64", height: "48", loading: "lazy", decoding: "async" })
    : null;
  return el("div", { class: "artisan-cell" }, pic,
    el("div", null,
      el("div", { class: "artisan-name" }, artisan.name, " ", el("span", { class: "sample-tag", text: "SAMPLE" })),
      el("div", { class: "artisan-meta", text: `${artisan.craft} · ${(artisan.styles || []).join(", ")}` }),
      el("div", { class: "artisan-meta", text: artisan.cluster || "" }),
      ids.length ? el("div", null, ids) : null));
}

function renderMatches(result) {
  const card = $("matchCard");
  card.classList.remove("hidden");
  const why = result.why_first;
  $("whyFirst").classList.toggle("hidden", !why);
  if (why) {
    $("whyFirstLabel").textContent = tr("whyFirst");
    $("whyFirstText").textContent = (why.text && (why.text[state.ui] || why.text.en)) || "";
  }
  const body = $("matchBody");
  clear(body);
  (result.matches || []).forEach((m) => {
    const a = m.artisan;
    const pick = el("input", { type: "checkbox", class: "pick-box", "data-artisan": a.id, "aria-label": a.name });
    pick.addEventListener("change", () => onPickChanged(pick));
    body.appendChild(el("tr", null,
      el("td", { "data-label": "" }, pick),
      el("td", { "data-label": "#", text: String(m.rank) }),
      el("td", { "data-label": tr("thArtisan") }, artisanCell(a)),
      el("td", { "data-label": tr("thFit") },
        el("div", { class: "fit-pct", text: `${m.score_pct}%` }),
        el("div", { class: "fit-bar" }, el("span", { style: `width:${Math.max(0, Math.min(100, m.score_pct))}%` }))),
      el("td", { "data-label": tr("thLead"), text: `${a.usual_lead_days} ${tr("days")}` }),
      el("td", { "data-label": tr("thWhy") }, reasonList(m.reasons))));
  });
  const box = $("excludedBox");
  const list = $("excludedList");
  clear(list);
  if ((result.excluded || []).length) {
    result.excluded.forEach((m) => {
      const line = (m.excluded_line && (m.excluded_line[state.ui] || m.excluded_line.en)) || m.excluded_because.join(" ");
      list.appendChild(el("li", null, el("strong", { text: `${m.artisan.name} (${m.artisan.craft}) ` }), line));
    });
    box.classList.remove("hidden");
  } else {
    box.classList.add("hidden");
  }
}

// ---------------------------------------------------------------------------------------------
// 3. Pick up to 3 artisans and send the brief
// ---------------------------------------------------------------------------------------------
function rememberBrief(id) {
  try { sessionStorage.setItem("vyaparSourcingBrief", String(id)); } catch {}
}

function artisanName(id) {
  const all = ((state.match && state.match.matches) || []).concat((state.match && state.match.excluded) || []);
  const hit = all.find((m) => m.artisan.id === id);
  return hit ? hit.artisan.name : id;
}

function restorePicks() {
  document.querySelectorAll("#matchBody .pick-box").forEach((box) => {
    box.checked = state.picked.includes(box.dataset.artisan);
  });
}

function onPickChanged(box) {
  const id = box.dataset.artisan;
  if (box.checked) {
    if (state.picked.length >= MAX_PICK) {
      box.checked = false;
      $("sendStatus").textContent = tr("tooMany");
      return;
    }
    state.picked.push(id);
  } else {
    state.picked = state.picked.filter((x) => x !== id);
  }
  $("sendStatus").textContent = "";
  renderSendCard();
}

function onMatchesReady() {
  state.picked = state.picked.filter((id) => ((state.match && state.match.matches) || []).some((m) => m.artisan.id === id));
  restorePicks();
  $("sendCard").classList.toggle("hidden", !((state.match && state.match.matches) || []).length);
  renderSendCard();
}

function renderSendCard() {
  const select = $("liveSelect");
  const previous = select.value;
  clear(select);
  select.appendChild(el("option", { value: "", text: tr("none") }));
  state.picked.forEach((id) => select.appendChild(el("option", { value: id, text: artisanName(id) })));
  select.value = state.picked.includes(previous) ? previous : "";
  $("sendBtn").disabled = state.picked.length === 0;
  $("pickHint").textContent = tr("pickHint");
}

async function sendBrief() {
  if (!state.brief || !state.picked.length) { $("sendStatus").textContent = tr("pickSome"); return; }
  const body = { artisan_ids: state.picked.slice(0, MAX_PICK) };
  if ($("liveSelect").value) body.live_artisan_id = $("liveSelect").value;
  $("sendBtn").disabled = true;
  try {
    const data = await api(`/api/briefs/${state.brief.brief_id}/send`, { method: "POST", body: JSON.stringify(body) });
    $("sendStatus").textContent = tr("sent");
    state.threads = data.threads;
    $("threadsCard").classList.remove("hidden");
    renderThreads();
    startPolling();
    autoSimulate(data.threads);
    const live = data.threads.find((t) => t.mode === "live");
    if (live) openLivePanel(live);
  } catch (err) {
    $("sendStatus").textContent = (err && err.message) || tr("error");
  } finally {
    renderSendCard();
  }
}

// ---------------------------------------------------------------------------------------------
// 4. Replies, polled every 2 seconds
// ---------------------------------------------------------------------------------------------
function autoSimulate(threads) {
  // The sample artisans answer one after another, so the comparison fills in the way real replies would.
  threads.filter((t) => t.mode === "simulated" && t.status === "sent").forEach((t, i) => {
    setTimeout(() => simulateThread(t.id), 900 + i * 1400);
  });
}

async function simulateThread(id) {
  if (state.simulating.has(id)) return;
  state.simulating.add(id);
  try {
    await api(`/api/threads/${id}/simulate`, { method: "POST" });
  } catch {
    /* the next poll shows the real state */
  } finally {
    state.simulating.delete(id);
    refreshThreads();
  }
}

async function refreshThreads() {
  if (!state.brief) return;
  try {
    const data = await api(`/api/briefs/${state.brief.brief_id}/threads`);
    state.threads = data.threads;
    if (state.threads.length) $("threadsCard").classList.remove("hidden");
    renderThreads();
  } catch (err) {
    if (err && err.status === 404) stopPolling();
  }
}

function startPolling() {
  stopPolling();
  state.poller = setInterval(() => { if (!document.hidden) refreshThreads(); }, 2000);
}

function stopPolling() {
  if (state.poller) clearInterval(state.poller);
  state.poller = null;
}

// Optional, neutral, dismissible tip after an accepted quote (text from data/schemes.json).
let tipData = null;
async function showTip() {
  try { if (localStorage.getItem("vyaparTipDismissed:digital_payments") === "1") return; } catch {}
  try {
    if (!tipData) tipData = (await api("/api/schemes")).tips || [];
    const tip = tipData.find((x) => x.id === "digital_payments");
    const card = $("tipCard");
    if (!tip || !card) return;
    const code = tip.text[state.ui] ? state.ui : "en";
    $("tipText").textContent = tip.text[code];
    $("tipLink").textContent = tip.link_label[code] || tip.link_label.en;
    $("tipDismiss").textContent = tip.dismiss[code] || tip.dismiss.en;
    card.classList.remove("hidden");
  } catch {}
}

function applyThreadLanguage() {
  const set = (id, key) => { const node = $(id); if (node) node.textContent = tr(key); };
  set("sendTitle", "send"); set("sendBtn", "send"); set("commTitle", "commTitle");
  set("liveLabel", "liveLabel"); set("resetBtn", "reset"); set("pickHint", "pickHint");
  set("livePanelTitle", "liveFor");
  set("shareHint", "shareHint"); set("shareCopy", "shareCopy");
  const close = $("shareClose");
  if (close) close.setAttribute("aria-label", tr("shareClose"));
}

// ---------------------------------------------------------------------------------------------
// The comparison view
// ---------------------------------------------------------------------------------------------
function money(symbol, value) {
  return `${symbol || "₹"}${Number(value).toLocaleString("en-IN", { maximumFractionDigits: 2 })}`;
}

function deliveryChip(norm) {
  const d = norm && norm.delivery;
  if (!d) return el("span", { class: "lead-chip unknown", text: tr("noDeadline") });
  if (d.status === "fits") {
    const spare = d.slack_days > 0 ? `, ${d.slack_days} ${tr("days")} ${tr("toSpare")}` : "";
    return el("span", { class: "lead-chip fits", text: `✓ ${tr("fitsDeadline")} (${d.need_label})${spare}` });
  }
  if (d.status === "late") {
    return el("span", { class: "lead-chip late", text: `✗ ${tr("lateBy")} ${d.late_days} ${tr("days")} (${d.need_label})` });
  }
  return el("span", { class: "lead-chip unknown", text: d.status === "unknown" ? `${tr("leadLbl")}: ?` : tr("noDeadline") });
}

function verificationBadge(q) {
  const v = q && q.verification;
  if (!v) return el("span", { class: "verify-badge", text: tr("unverified") });
  return v.verified === false
    ? el("span", { class: "verify-badge bad", text: tr("verifiedBad") })
    : el("span", { class: "verify-badge ok", text: `${tr("verifiedOk")} (${v.matched_count}/${v.total_checks})` });
}

function replyNote(t) {
  const last = (t.messages || []).filter((m) => m.kind === "reply_note").pop();
  if (!last) return null;
  const failed = String(last.note || "").startsWith("verification_failed");
  return el("div", { class: "price-sub" },
    el("div", { text: `“${last.text}”` }),
    el("div", { text: failed ? tr("simFailed") : tr("noQuoteReply") }));
}

function threadCard(t) {
  const q = t.quote;
  const norm = t.normalised;
  const isSim = t.mode === "simulated";
  const card = el("article", { class: `thread-card${t.status === "accepted" ? " is-accepted" : ""}${t.status === "declined" ? " is-declined" : ""}`,
    "data-thread": String(t.id) });
  card.appendChild(el("div", { class: "thread-head" },
    el("div", null, el("span", { class: "artisan-name", text: t.artisan.name }), " ",
      el("span", { class: "sample-tag", text: "SAMPLE" }), " ",
      el("span", { class: `sample-tag ${isSim ? "sim-tag" : "live-tag"}`, text: isSim ? tr("simulated") : tr("live") })),
    el("span", { class: "thread-status", text: tr(`status_${t.status}`) })));
  if ((t.artisan.declared_ids || []).length) {
    card.appendChild(el("div", null, t.artisan.declared_ids.map((label) => el("span", { class: "id-badge", text: label }))));
  }
  if ((t.tags || []).length) {
    card.appendChild(el("div", null, t.tags.map((tag) => el("span", { class: "badge-tag", text: tr(tag) }))));
  }
  if (q && norm) {
    const sym = norm.symbol || "₹";
    card.appendChild(el("div", { class: "price-line" },
      norm.per_piece !== null ? `${money(sym, norm.per_piece)} ` : "—", el("span", { class: "price-sub", text: tr("perPieceLbl") })));
    card.appendChild(el("div", { class: "price-line" },
      norm.total !== null ? `${money(sym, norm.total)} ` : "—", el("span", { class: "price-sub", text: `${tr("totalLbl")}${norm.quantity ? ` (${norm.quantity} ${tr("pieces")})` : ""}` })));
    if (norm.quantity_from_brief) card.appendChild(el("div", { class: "price-sub", text: tr("basedOnBrief") }));
    card.appendChild(el("div", { class: "price-sub" },
      `${tr("leadLbl")}: ${norm.lead_days !== null ? `${norm.lead_days} ${tr("days")}` : "?"} `, deliveryChip(norm)));
    card.appendChild(verificationBadge(q));
    card.appendChild(el("div", { class: "price-sub", text: `Receipt ref ${q.receipt_ref} · ${isSim ? "SIMULATED" : "artisan-confirmed"}` }));
    if (q.english_draft) {
      card.appendChild(el("details", null, el("summary", { text: "English quote" }), el("pre", { class: "draft-box", text: q.english_draft })));
    }
  } else if (t.status === "replied") {
    const note = replyNote(t);
    if (note) card.appendChild(note);
  } else if (t.status === "sent") {
    card.appendChild(el("div", { class: "price-sub", text: tr("waiting") }));
  }
  const questions = (t.messages || []).filter((m) => m.kind === "question");
  questions.forEach((m) => card.appendChild(el("div", { class: "price-sub", text: `❓ ${m.text}` })));

  const actions = el("div", { class: "thread-actions" });
  if (t.status === "accepted" && q && q.order) {
    card.appendChild(el("a", { class: "order-link", href: q.order.order_url, target: "_blank", rel: "noopener",
      text: `${tr("viewOrder")} (${q.order.receipt_ref})` }));
  } else if (t.status !== "declined") {
    if (t.status === "quoted") {
      actions.appendChild(button(tr("accept"), "btn btn-confirm", () => decide(t.id, "accept")));
    }
    actions.appendChild(button(tr("ask"), "btn btn-secondary", () => askQuestion(t)));
    actions.appendChild(button(tr("decline"), "btn btn-danger", () => decide(t.id, "decline")));
    if (t.mode === "live") actions.appendChild(button(tr("openLive"), "btn btn-secondary", () => openLivePanel(t)));
    if (t.mode === "live") actions.appendChild(button(tr("shareBtn"), "btn btn-secondary", () => shareThread(t)));
    if (isSim && (t.status === "sent" || t.status === "replied")) {
      actions.appendChild(button(tr("simulateBtn"), "btn btn-secondary", () => simulateThread(t.id)));
    }
  }
  if (actions.childNodes.length) card.appendChild(actions);
  return card;
}

function button(label, cls, handler) {
  const b = el("button", { type: "button", class: cls, text: label });
  b.addEventListener("click", handler);
  return b;
}

function renderThreads() {
  const grid = $("threadGrid");
  if (!grid) return;
  clear(grid);
  state.threads.forEach((t) => grid.appendChild(threadCard(t)));
  $("threadsCard").classList.toggle("hidden", !state.threads.length);
}

async function decide(threadId, action) {
  try {
    await api(`/api/threads/${threadId}/${action}`, { method: "POST" });
    if (action === "accept") showTip();
  } catch (err) {
    $("sendStatus").textContent = (err && err.message) || tr("error");
  }
  refreshThreads();
}

async function askQuestion(t) {
  if (t.mode !== "live") { $("sendStatus").textContent = tr("sampleCantAnswer"); return; }
  const text = (window.prompt(tr("questionPrompt")) || "").trim();
  if (text.length < 2) return;
  try {
    await api(`/api/threads/${t.id}/question`, { method: "POST", body: JSON.stringify({ text }) });
    $("sendStatus").textContent = tr("questionSaved");
  } catch (err) {
    $("sendStatus").textContent = (err && err.message) || tr("error");
  }
  refreshThreads();
}

// ---------------------------------------------------------------------------------------------
// The live artisan's desk: the normal app, opened with ?thread=ID in a frame of OUR OWN origin
// ---------------------------------------------------------------------------------------------
function openLivePanel(t) {
  state.liveThreadId = t.id;
  const host = $("liveFrameHost");
  clear(host);
  const url = `/?thread=${encodeURIComponent(t.id)}&embedded=1`;
  const frame = el("iframe", { src: url, title: `${tr("liveFor")} ${t.artisan.name}` });
  frame.setAttribute("allow", "microphone");
  host.appendChild(frame);
  state.liveFrame = frame;
  $("livePanelTitle").textContent = `${tr("liveFor")} ${t.artisan.name}`;
  $("liveNewTab").href = `/?thread=${encodeURIComponent(t.id)}`;
  $("liveNewTab").addEventListener("click", () => { state.liveWindow = null; }, { once: true });
  $("livePanel").classList.remove("hidden");
}

// ---------------------------------------------------------------------------------------------
// Share link for the live artisan on ANOTHER device: a signed link for this one thread, shown as text and a QR code
// ---------------------------------------------------------------------------------------------
async function shareThread(t) {
  try {
    const data = await api(`/api/threads/${t.id}/share`, { method: "POST" });
    $("shareTitle").textContent = `${tr("shareTitle")}: ${t.artisan.name}`;
    $("shareHint").textContent = tr("shareHint");
    $("shareUrl").value = data.url;
    const holder = $("shareQr");
    clear(holder);
    try {
      holder.appendChild(QR.svgElement(document, QR.encode(data.url), { pixels: 220, label: tr("shareTitle") }));
    } catch {
      holder.textContent = data.url; // too long for a code: the link above still works
    }
    const until = new Date(data.expires_at);
    $("shareExpiry").textContent = `${tr("shareExpires")} ${until.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}`;
    $("shareCopy").textContent = tr("shareCopy");
    $("sharePanel").classList.remove("hidden");
  } catch {
    $("sendStatus").textContent = tr("shareError");
  }
}

async function copyShareLink() {
  const box = $("shareUrl");
  try {
    await navigator.clipboard.writeText(box.value);
  } catch {
    box.focus();
    box.select();
    try { document.execCommand("copy"); } catch { /* the field is selected: the person can copy it by hand */ }
  }
  $("shareExpiry").textContent = tr("shareCopied");
}

// Only our own origin AND our own live-artisan frame may tell us a quote arrived (anything else is ignored).
window.addEventListener("message", (event) => {
  if (event.origin !== window.location.origin) return;
  if (!state.liveFrame || event.source !== state.liveFrame.contentWindow) return;
  const data = event.data;
  if (!data || typeof data !== "object" || data.type !== "thread_quote") return;
  if (Number(data.thread_id) !== Number(state.liveThreadId)) return;
  refreshThreads();
});

// ---------------------------------------------------------------------------------------------
// Reset demo and resume
// ---------------------------------------------------------------------------------------------
function resetThreadsUi() {
  stopPolling();
  state.picked = [];
  state.threads = [];
  state.liveThreadId = null;
  state.liveFrame = null;
  state.simulating = new Set();
  const host = $("liveFrameHost");
  if (host) clear(host);
  ["sendCard", "threadsCard", "livePanel", "sharePanel"].forEach((id) => $(id) && $(id).classList.add("hidden"));
  const grid = $("threadGrid");
  if (grid) clear(grid);
  const status = $("sendStatus");
  if (status) status.textContent = "";
}

async function resetDemo() {
  if (!window.confirm(tr("resetAsk"))) return;
  try {
    await api("/api/sourcing/reset", { method: "POST" });
  } catch {
    setStatus(tr("error"));
    return;
  }
  try { sessionStorage.removeItem("vyaparSourcingBrief"); } catch {}
  resetThreadsUi();
  state.brief = null;
  state.match = null;
  ["briefCard", "matchCard", "srcChoiceCard"].forEach((id) => $(id).classList.add("hidden"));
  $("briefText").value = "";
  setStatus(tr("resetDone"));
}

async function resumeBrief() {
  let id = null;
  try { id = sessionStorage.getItem("vyaparSourcingBrief"); } catch {}
  if (!id) return;
  try {
    const data = await api(`/api/briefs/${encodeURIComponent(id)}?lang=${spokenChoiceLang()}`);
    state.brief = data;
    $("briefText").value = data.text || "";
    renderBrief(data);
    if (!(data.confirm_choices || []).length) await loadMatches();
    await refreshThreads();
    if (state.threads.length) startPolling();
  } catch {
    try { sessionStorage.removeItem("vyaparSourcingBrief"); } catch {}
  }
}

function initThreads() {
  $("sendBtn").addEventListener("click", sendBrief);
  $("resetBtn").addEventListener("click", resetDemo);
  $("shareCopy").addEventListener("click", copyShareLink);
  $("shareClose").addEventListener("click", () => $("sharePanel").classList.add("hidden"));
  $("tipDismiss").addEventListener("click", () => {
    $("tipCard").classList.add("hidden");
    try { localStorage.setItem("vyaparTipDismissed:digital_payments", "1"); } catch {}
  });
  applyThreadLanguage();
  resumeBrief();
}

// ---------------------------------------------------------------------------------------------
// Wiring
// ---------------------------------------------------------------------------------------------
function init() {
  let saved = "en";
  try { saved = localStorage.getItem("vyaparSourcingLang") || "en"; } catch {}
  $("srcLang").value = I18N[saved] ? saved : "en";
  applyLanguage($("srcLang").value);
  $("srcLang").addEventListener("change", () => applyLanguage($("srcLang").value));
  $("micBtn").addEventListener("click", toggleMic);
  $("understandBtn").addEventListener("click", understandBrief);
  $("srcChoiceUnit").addEventListener("click", () => answerChoice("unit"));
  $("srcChoiceTotal").addEventListener("click", () => answerChoice("total"));
  document.querySelectorAll(".chip[data-brief]").forEach((chip) => {
    chip.addEventListener("click", () => {
      $("briefText").value = chip.dataset.brief;
      const micLang = { hi: "hi-IN", en: "en-IN" }[chip.dataset.lang];
      if (micLang) $("micLang").value = micLang;
      understandBrief();
    });
  });
  initThreads();
}

document.addEventListener("DOMContentLoaded", init);
