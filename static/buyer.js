/* The buyer view (/static/buyer.html): two SAMPLE artisan profiles -> a short request -> "sent" -> the artisan's reply.
 *
 * Frontend only. It drives the same API-backed thread flow as /sourcing:
 *   POST /api/brief -> (POST /api/briefs/{id}/resolve-choice) -> GET /api/match (a fit check)
 *   -> POST /api/briefs/{id}/send {artisan_ids:[one], live_artisan_id: that one}  -> poll GET /api/briefs/{id}/threads.
 * The "live" artisan's side is the normal product desk (inbox.html embeds it), so the reply the buyer sees was created
 * and confirmed through the existing composer, read-back, 3-way verification and confirm gate.
 *
 * Honesty rules: the artisans are fictional and always labelled SAMPLE DATA; "sent" means "saved as a thread this demo's
 * inbox tab can read", never "delivered to a person". The "opened" step is a frontend demo signal between two tabs.
 * Everything from a person or the server is shown with textContent (a test checks that this file never writes markup).
 */
(function () {
  "use strict";
  const S = window.Story;
  const DEMO_PANE = new URLSearchParams(window.location.search).get("pane") === "1";
  if (DEMO_PANE) document.body.classList.add("demo-pane");
  const el = S.el;
  const clear = S.clear;
  const $ = (id) => document.getElementById(id);

  const state = {
    lang: (S.savedBuyerLang ? S.savedBuyerLang() : "en"),
    stage: "choose",      // choose | write | sent | replied
    artisan: null,        // one of S.PROFILES
    brief: null,          // last /api/brief payload (after any answer to the budget question)
    briefId: null,
    fit: null,            // {ok, text} from /api/match, or null
    thread: null,         // the thread object from /api/briefs/{id}/threads
    requestText: "",
    sentAt: null,
    poller: null,
    busy: "",
    sig: "",
    counterBusy: false,
  };

  const BUYER_LANGS = [
    { code: "en", label: "English" },
    { code: "hi", label: "हिंदी" },
    { code: "mr", label: "मराठी" },
    { code: "hr", label: "हरियाणवी" },
    { code: "gu", label: "ગુજરાતી" },
    { code: "kn", label: "ಕನ್ನಡ" },
  ];

  const BUYER_UI = {
    en: {
      roleBuyer: "Buyer view", oneReq: "One request · two views", langLabel: "Language",
      sampleTag: "SAMPLE DATA", sampleBody: "Demo profiles: Meera, Lipika, Rekha and Anju are fictional, and the pictures are illustrations of the crafts, not photographs. You’ll play the chosen artisan in the inbox.",
      chooseTitle: "Choose an artisan", chooseSub: "Choose one profile to send a request. All profiles are sample data; the pictures are illustrations.",
      requestTitle: "Write a sample request", changeArtisan: "← Change artisan", yourRequest: "Your request",
      reviewBtn: "Review request", readingBtn: "Reading your request…", understoodTitle: "What the app understood",
      editBtn: "Edit request", sendTo: "Send to {name}", sendingTo: "Sending to {name}…",
      sentTitle: "Request sent to the demo artisan", openInbox: "Open artisan inbox", startOver: "Start over",
      responseTitle: "The artisan's response", craft: "Craft", location: "Location", leadTime: "Typical lead time", days: "{n} days",
      illu: "Illustrative image", chooseBtn: "Choose {name}", chosenBtn: "✓ {name} chosen", sentBtn: "Request sent",
      toLine: "To: {name} · sample artisan · usual lead time {n} days",
      footer: "Sample data · fictional artisans · replies are confirmed by whoever plays the artisan in the artisan view.", footerLink: "What is Vyapar-Voice?",
      sampleArtisan: "SAMPLE ARTISAN", liveConfirmed: "LIVE · confirmed by the artisan", replyOf: "{name}'s reply",
      pricePerPiece: "Price per piece", total: "Total", totalQty: "Total for {n} pieces", leadStat: "Lead time", leadDays: "{n} days", deliveryBy: "Delivery by", notStated: "Not stated",
      agreedBtn: "✅ Agreed · Confirm Order", declineBtn: "✕ Decline", newDealBtn: "🔄 New Deal / Start over",
      orderConfirmed: "✅ Order confirmed!", viewProforma: "📄 View Proforma Order ({ref})", shareWa: "💬 Share order on WhatsApp",
      convoHeading: "Negotiation Conversation (Saved)", counterPh: "Type e.g. 'Can you deliver in 10 days?' or 'Agreed, please share payment & address details'",
    },
    hi: {
      roleBuyer: "खरीदार का दृश्य", oneReq: "एक अनुरोध · दो दृश्य", langLabel: "भाषा",
      sampleTag: "नमूना डेटा", sampleBody: "डेमो प्रोफ़ाइल: मीरा, लिपिका, रेखा और अंजू काल्पनिक हैं, और तस्वीरें शिल्प के चित्रण हैं। इनबॉक्स में आप चुने हुए कारीगर की भूमिका निभाएँगे।",
      chooseTitle: "कारीगर चुनें", chooseSub: "अनुरोध भेजने के लिए कोई एक प्रोफ़ाइल चुनें। सभी प्रोफ़ाइल नमूना डेटा हैं; तस्वीरें चित्रण हैं।",
      requestTitle: "नमूना अनुरोध लिखें", changeArtisan: "← कारीगर बदलें", yourRequest: "आपका अनुरोध",
      reviewBtn: "अनुरोध जाँचें", readingBtn: "अनुरोध पढ़ा जा रहा है…", understoodTitle: "ऐप ने क्या समझा",
      editBtn: "अनुरोध बदलें", sendTo: "{name} को भेजें", sendingTo: "{name} को भेजा जा रहा है…",
      sentTitle: "नमूना कारीगर को अनुरोध भेजा गया", openInbox: "कारीगर इनबॉक्स खोलें", startOver: "फिर से शुरू करें",
      responseTitle: "कारीगर का जवाब", craft: "शिल्प", location: "स्थान", leadTime: "सामान्य समय", days: "{n} दिन",
      illu: "चित्रण छवि", chooseBtn: "{name} को चुनें", chosenBtn: "✓ {name} चुनी गईं", sentBtn: "अनुरोध भेजा गया",
      toLine: "प्राप्तकर्ता: {name} · नमूना कारीगर · सामान्य समय {n} दिन",
      footer: "नमूना डेटा · काल्पनिक कारीगर · जवाब कारीगर दृश्य से पक्का किया जाता है।", footerLink: "व्यापार-वॉइस क्या है?",
      sampleArtisan: "नमूना कारीगर", liveConfirmed: "लाइव · कारीगर द्वारा पक्का", replyOf: "{name} का जवाब",
      pricePerPiece: "प्रति पीस कीमत", total: "कुल", totalQty: "{n} पीस का कुल", leadStat: "बनाने का समय", leadDays: "{n} दिन", deliveryBy: "डिलीवरी तारीख", notStated: "नहीं बताया",
      agreedBtn: "✅ मंज़ूर · ऑर्डर पक्का करें", declineBtn: "✕ मना करें", newDealBtn: "🔄 नया सौदा / फिर शुरू करें",
      orderConfirmed: "✅ ऑर्डर पक्का हो गया!", viewProforma: "📄 प्रोफॉर्मा रसीद देखें ({ref})", shareWa: "💬 व्हाट्सऐप पर भेजें",
      convoHeading: "बातचीत का रिकॉर्ड (सहेजा गया)", counterPh: "जैसे '10 दिन में डिलीवरी हो पाएगी?' या 'मंज़ूर, पता और पेमेंट भेजें'",
    },
    mr: {
      roleBuyer: "खरेदीदार दृश्य", oneReq: "एक विनंती · दोन दृश्ये", langLabel: "भाषा",
      sampleTag: "नमुना डेटा", sampleBody: "डेमो प्रोफाइल: मीरा, लिपिका, रेखा आणि अंजू काल्पनिक आहेत, आणि चित्रे ही हस्तकलेची चित्रे आहेत.",
      chooseTitle: "कारागीर निवडा", chooseSub: "विनंती पाठवण्यासाठी एक प्रोफाइल निवडा. सर्व प्रोफाइल नमुना डेटा आहेत.",
      requestTitle: "नमुना विनंती लिहा", changeArtisan: "← कारागीर बदला", yourRequest: "तुमची विनंती",
      reviewBtn: "विनंती तपासा", readingBtn: "विनंती वाचत आहे…", understoodTitle: "ॲपला काय समजले",
      editBtn: "विनंती बदला", sendTo: "{name} ला पाठवा", sendingTo: "{name} ला पाठवत आहे…",
      sentTitle: "नमुना कारागिराला विनंती पाठवली", openInbox: "कारागीर इनबॉक्स उघडा", startOver: "पुन्हा सुरू करा",
      responseTitle: "कारागिराचे उत्तर", craft: "हस्तकला", location: "ठिकाण", leadTime: "नेहमीचा वेळ", days: "{n} दिवस",
      illu: "चित्रण प्रतिमा", chooseBtn: "{name} निवडा", chosenBtn: "✓ {name} निवडले", sentBtn: "विनंती पाठवली",
      toLine: "प्रति: {name} · नमुना कारागीर · नेहमीचा वेळ {n} दिवस",
      footer: "नमुना डेटा · काल्पनिक कारागीर.", footerLink: "व्यापार-व्हॉइस म्हणजे काय?",
      sampleArtisan: "नमुना कारागीर", liveConfirmed: "लाइव्ह · कारागिराने पक्के केले", replyOf: "{name} चे उत्तर",
      pricePerPiece: "प्रति नग किंमत", total: "एकूण", totalQty: "{n} नगांचे एकूण", leadStat: "वेळ", leadDays: "{n} दिवस", deliveryBy: "डिलिव्हरी तारीख", notStated: "सांगितले नाही",
      agreedBtn: "✅ मान्य · ऑर्डर पक्की करा", declineBtn: "✕ नकार द्या", newDealBtn: "🔄 नवीन व्यवहार / पुन्हा सुरू",
      orderConfirmed: "✅ ऑर्डर पक्की झाली!", viewProforma: "📄 प्रोफॉर्मा पावती पहा ({ref})", shareWa: "💬 व्हॉट्सॲपवर पाठवा",
      convoHeading: "संभाषणाची नोंद (जतन)", counterPh: "उदा. '10 दिवसांत मिळेल का?' किंवा 'मान्य आहे, पत्ता पाठवा'",
    },
    hr: {
      roleBuyer: "खरीदार का नजारा", oneReq: "एक अर्जी · दो नजारे", langLabel: "बोली",
      sampleTag: "नमूना डेटा", sampleBody: "डेमो प्रोफ़ाइल: मीरा, लिपिका, रेखा अर अंजू काल्पनिक सैं। इनबॉक्स म्ह थम चुणै कारीगर की भूमिका निभाओगे।",
      chooseTitle: "कारीगर चुणो", chooseSub: "अर्जी भेजण खातर एक प्रोफ़ाइल चुणो। सारा डेटा नमूना सै।",
      requestTitle: "नमूना अर्जी लिखो", changeArtisan: "← कारीगर बदलो", yourRequest: "थारी अर्जी",
      reviewBtn: "अर्जी जांचो", readingBtn: "अर्जी पढ़ी जा रही सै…", understoodTitle: "ऐप नै के समझ्या",
      editBtn: "अर्जी बदलो", sendTo: "{name} नै भेजो", sendingTo: "{name} नै भेजी जा रही सै…",
      sentTitle: "नमूना कारीगर नै अर्जी भेजी गई", openInbox: "कारीगर इनबॉक्स खोलो", startOver: "फेर तै शुरू करो",
      responseTitle: "कारीगर का जवाब", craft: "काम", location: "ठिकाणा", leadTime: "अंदाजन टेम", days: "{n} दिन",
      illu: "चित्रण फोटो", chooseBtn: "{name} नै चुणो", chosenBtn: "✓ {name} चुणी गई", sentBtn: "अर्जी भेज दी",
      toLine: "खातर: {name} · नमूना कारीगर · आम टेम {n} दिन",
      footer: "नमूना डेटा · काल्पनिक कारीगर.", footerLink: "व्यापार-वॉइस के सै?",
      sampleArtisan: "नमूना कारीगर", liveConfirmed: "लाइव · कारीगर नै पक्का करया", replyOf: "{name} का जवाब",
      pricePerPiece: "एक पीस का भाव", total: "कुल", totalQty: "{n} पीस का कुल", leadStat: "टेम", leadDays: "{n} दिन", deliveryBy: "डिलीवरी तारीख", notStated: "कोनी बताया",
      agreedBtn: "✅ ठीक सै · ऑर्डर पक्का करो", declineBtn: "✕ मना करो", newDealBtn: "🔄 नया सौदा / फेर शुरू",
      orderConfirmed: "✅ ऑर्डर पक्का हो गया!", viewProforma: "📄 प्रोफॉर्मा रसीद देखो ({ref})", shareWa: "💬 व्हाट्सऐप पै भेजो",
      convoHeading: "बातचीत का हिसाब", counterPh: "जियां '10 दिन म्ह दे दोगे?' या 'मंजूर सै'",
    },
    gu: {
      roleBuyer: "ખરીદનાર દૃશ્ય", oneReq: "એક વિનંતી · બે દૃશ્યો", langLabel: "ભાષા",
      sampleTag: "નમૂના ડેટા", sampleBody: "ડેમો પ્રોફાઇલ: મીરા, લિપિકા, રેખા અને અંજુ કાલ્પનિક છે. ઇનબોક્સમાં તમે પસંદ કરેલા કારીગર બનશો.",
      chooseTitle: "કારીગર પસંદ કરો", chooseSub: "વિનંતી મોકલવા માટે એક પ્રોફાઇલ પસંદ કરો. બધી વિગતો નમૂના ડેટા છે.",
      requestTitle: "નમૂના વિનંતી લખો", changeArtisan: "← કારીગર બદલો", yourRequest: "તમારી વિનંતી",
      reviewBtn: "વિનંતી તપાસો", readingBtn: "વિનંતી વંચાઈ રહી છે…", understoodTitle: "એપ શું સમજ્યું",
      editBtn: "વિનંતી બદલો", sendTo: "{name} ને મોકલો", sendingTo: "{name} ને મોકલાઈ રહ્યું છે…",
      sentTitle: "નમૂના કારીગરને વિનંતી મોકલી", openInbox: "કારીગર ઇનબોક્સ ખોલો", startOver: "ફરી શરૂ કરો",
      responseTitle: "કારીગરનો જવાબ", craft: "હસ્તકલા", location: "સ્થળ", leadTime: "સામાન્ય સમય", days: "{n} દિવસ",
      illu: "ચિત્રણ", chooseBtn: "{name} ને પસંદ કરો", chosenBtn: "✓ {name} પસંદ", sentBtn: "વિનંતી મોકલાઈ",
      toLine: "પ્રતિ: {name} · નમૂના કારીગર · સમય {n} દિવસ",
      footer: "નમૂના ડેટા · કાલ્પનિક કારીગર.", footerLink: "વ્યાપાર-વોઇસ શું છે?",
      sampleArtisan: "નમૂના કારીગર", liveConfirmed: "લાઇવ · કારીગરે પાકું કર્યું", replyOf: "{name} નો જવાબ",
      pricePerPiece: "પ્રતિ પીસ ભાવ", total: "કુલ", totalQty: "{n} પીસનું કુલ", leadStat: "સમય", leadDays: "{n} દિવસ", deliveryBy: "ડિલિવરી તારીખ", notStated: "કહ્યું નથી",
      agreedBtn: "✅ મંજૂર · ઓર્ડર પાકો કરો", declineBtn: "✕ ના પાડો", newDealBtn: "🔄 નવો સોદો / ફરી શરૂ",
      orderConfirmed: "✅ ઓર્ડર પાકો થયો!", viewProforma: "📄 પ્રોફોર્મા રસીદ જુઓ ({ref})", shareWa: "💬 વોટ્સએપ પર શેર કરો",
      convoHeading: "વાતચીતની નોંધ", counterPh: "જેમ કે '10 દિવસમાં મળશે?' અથવા 'મંજૂર છે'",
    },
    kn: {
      roleBuyer: "ಖರೀದಿದಾರರ ನೋಟ", oneReq: "ಒಂದು ವಿನಂತಿ · ಎರಡು ನೋಟಗಳು", langLabel: "ಭಾಷೆ",
      sampleTag: "ನಮೂನೆ ಡೇಟಾ", sampleBody: "ಡೆಮೋ ಪ್ರೊಫೈಲ್‌ಗಳು: ಮೀರಾ, ಲಿಪಿಕಾ, ರೇಖಾ ಮತ್ತು ಅಂಜು ಕಲ್ಪಿತ ಪಾತ್ರಗಳು. ಚಿತ್ರಗಳು ಕಲೆಯ ನಮೂನೆ ಚಿತ್ರಗಳಾಗಿವೆ.",
      chooseTitle: "ಕುಶಲಕರ್ಮಿಯನ್ನು ಆಯ್ಕೆಮಾಡಿ", chooseSub: "ವಿನಂತಿ ಕಳುಹಿಸಲು ಒಬ್ಬ ಕುಶಲಕರ್ಮಿಯನ್ನು ಆರಿಸಿ. ಎಲ್ಲವೂ ನಮೂನೆ ಡೇಟಾ ಆಗಿದೆ.",
      requestTitle: "ನಮೂನೆ ವಿನಂತಿ ಬರೆಯಿರಿ", changeArtisan: "← ಕುಶಲಕರ್ಮಿ ಬದಲಾಯಿಸಿ", yourRequest: "ನಿಮ್ಮ ವಿನಂತಿ",
      reviewBtn: "ವಿನಂತಿ ಪರಿಶೀಲಿಸಿ", readingBtn: "ವಿನಂತಿಯನ್ನು ಓದುತ್ತಿದೆ…", understoodTitle: "ಆಪ್ ಏನು ಅರ್ಥಮಾಡಿಕೊಂಡಿದೆ",
      editBtn: "ವಿನಂತಿ ತಿದ್ದಿ", sendTo: "{name} ಗೆ ಕಳುಹಿಸಿ", sendingTo: "{name} ಗೆ ಕಳುಹಿಸುತ್ತಿದೆ…",
      sentTitle: "ನಮೂನೆ ಕುಶಲಕರ್ಮಿಗೆ ವಿನಂತಿ ಕಳುಹಿಸಲಾಗಿದೆ", openInbox: "ಕುಶಲಕರ್ಮಿ ಇನ್‌ಬಾಕ್ಸ್ ತೆರೆಯಿರಿ", startOver: "ಮತ್ತೆ ಪ್ರಾರಂಭಿಸಿ",
      responseTitle: "ಕುಶಲಕರ್ಮಿಯ ಉತ್ತರ", craft: "ಕಲೆ", location: "ಸ್ಥಳ", leadTime: "ಸಾಮಾನ್ಯ ಸಮಯ", days: "{n} ದಿನಗಳು",
      illu: "ನಮೂನೆ ಚಿತ್ರ", chooseBtn: "{name} ಆಯ್ಕೆಮಾಡಿ", chosenBtn: "✓ {name} ಆಯ್ಕೆಯಾಗಿದ್ದಾರೆ", sentBtn: "ವಿನಂತಿ ಕಳುಹಿಸಲಾಗಿದೆ",
      toLine: "ಗೆ: {name} · ನಮೂನೆ ಕುಶಲಕರ್ಮಿ · ಸಮಯ {n} ದಿನಗಳು",
      footer: "ನಮೂನೆ ಡೇಟಾ · ಕಲ್ಪಿತ ಕುಶಲಕರ್ಮಿಗಳು.", footerLink: "ವ್ಯಾಪಾರ-ವಾಯ್ಸ್ ಎಂದರೇನು?",
      sampleArtisan: "ನಮೂನೆ ಕುಶಲಕರ್ಮಿ", liveConfirmed: "ಲೈವ್ · ಕುಶಲಕರ್ಮಿ ದೃಢಪಡಿಸಿದ್ದಾರೆ", replyOf: "{name} ಅವರ ಉತ್ತರ",
      pricePerPiece: "ಪ್ರತಿ ಪೀಸ್ ಬೆಲೆ", total: "ಒಟ್ಟು", totalQty: "{n} ಪೀಸ್‌ಗೆ ಒಟ್ಟು", leadStat: "ಸಮಯ", leadDays: "{n} ದಿನಗಳು", deliveryBy: "ಡೆಲಿವರಿ ದಿನಾಂಕ", notStated: "ತಿಳಿಸಿಲ್ಲ",
      agreedBtn: "✅ ಸಮ್ಮತ · ಆರ್ಡರ್ ಪಕ್ಕಾ ಮಾಡಿ", declineBtn: "✕ ನಿರಾಕರಿಸಿ", newDealBtn: "🔄 ಹೊಸ ವ್ಯವಹಾರ / ಮತ್ತೆ ಪ್ರಾರಂಭಿಸಿ",
      orderConfirmed: "✅ ಆರ್ಡರ್ ಪಕ್ಕಾ ಆಗಿದೆ!", viewProforma: "📄 ಪ್ರೊಫಾರ್ಮಾ ರಸೀದಿ ನೋಡಿ ({ref})", shareWa: "💬 ವಾಟ್ಸ್‌ಆಪ್‌ನಲ್ಲಿ ಹಂಚಿಕೊಳ್ಳಿ",
      convoHeading: "ಸಂಭಾಷಣೆ ದಾಖಲೆ", counterPh: "ಉದಾ. '10 ದಿನದಲ್ಲಿ ಕೊಡ್ತೀರಾ?' ಅಥವಾ 'ಸಮ್ಮತವಿದೆ, ವಿಳಾಸ ಕಳುಹಿಸಿ'",
    },
  };

  const PROFILE_L10N = {
    hi: {
      "sample-01": { name: "मीरा", craft: "मधुबनी पेंटिंग", location: "मधुबनी, बिहार", about: "चमकदार रंगों वाली भरनी और कोहबर शादी कलाकृतियाँ बनाती हैं। महीने में लगभग 30 पीस बनाती हैं; साफ़ विवरण और सही समय देना बेहतर रहता है।" },
      "sample-07": { name: "लिपिका", craft: "पटचित्र पेंटिंग", location: "रघुराजपुर, ओडिशा", about: "रघुराजपुर परंपरा में कपड़े पर प्राकृतिक रंगों से ट्री ऑफ़ लाइफ और दशावतार पटचित्र बनाती हैं। महीने में लगभग 25 पीस, सामान्य समय 16 दिन।" },
      "sample-08": { name: "रेखा", craft: "बनारसी सिल्क साड़ी", location: "वाराणसी, उत्तर प्रदेश", about: "वाराणसी में करघे पर सुनहरी ज़री के साथ कतान और तंचोई सिल्क साड़ियाँ बुनती हैं। महीने में लगभग 12 साड़ियाँ, लगभग तीन हफ्ते लगते हैं।" },
      "sample-03": { name: "अंजू", craft: "मधुबनी पेंटिंग", location: "मधुबनी, बिहार", about: "भरनी, कछनी और कोहबर तीनों शैलियों में माहिर। महीने में लगभग 60 पीस की क्षमता के साथ कम समय में ऑर्डर के लिए बेहतर विकल्प।" },
    },
    mr: {
      "sample-01": { name: "मीरा", craft: "मधुबनी चित्रकला", location: "मधुबनी, बिहार", about: "भडक रंगांच्या भरनी आणि कोहबर लग्न चित्रे काढतात. महिन्याला सुमारे 30 नग बनवतात." },
      "sample-07": { name: "लिपिका", craft: "पट्टचित्र कला", location: "रघुराजपूर, ओडिशा", about: "रघुराजपूर परंपरेनुसार कापडावर नैसर्गिक रंगांत पट्टचित्र काढतात. महिन्याला सुमारे 25 नग, नेहमीचा वेळ 16 दिवस." },
      "sample-08": { name: "रेखा", craft: "बनारसी सिल्क साडी", location: "वाराणसी, उत्तर प्रदेश", about: "वाराणसीत हातमागावर सोन्याच्या जरीसह कतान आणि तंचोई सिल्क साड्या विणतात. महिन्याला सुमारे 12 साड्या." },
      "sample-03": { name: "अंजू", craft: "मधुबनी चित्रकला", location: "मधुबनी, बिहार", about: "भरनी, कछनी आणि कोहबर शैलीत काम करतात. महिन्याला सुमारे 60 नगांच्या क्षमतेमुळे जलद ऑर्डरसाठी योग्य." },
    },
    hr: {
      "sample-01": { name: "मीरा", craft: "मधुबनी पेंटिंग", location: "मधुबनी, बिहार", about: "भरनी अर कोहबर ब्याह आळी पेंटिंग बणावै सै। महीणे म्ह करीब 30 पीस बणावै सै।" },
      "sample-07": { name: "लिपिका", craft: "पटचित्र पेंटिंग", location: "रघुराजपुर, ओडिशा", about: "कपड़े पै कुदरती रंगां तै पटचित्र बणावै सै। महीणे म्ह करीब 25 पीस, 16 दिन का टेम।" },
      "sample-08": { name: "रेखा", craft: "बनारसी सिल्क साड़ी", location: "वाराणसी, यूपी", about: "हाथकरघे पै जरी की बनारसी साड़ी बुणै सै। महीणे म्ह करीब 12 साड़ी बणै सै।" },
      "sample-03": { name: "अंजू", craft: "मधुबनी पेंटिंग", location: "मधुबनी, बिहार", about: "महीणे म्ह करीब 60 पीस बणा देवै सै, जल्दी ऑर्डर खातर बढ़िया विकल्प।" },
    },
    gu: {
      "sample-01": { name: "મીરા", craft: "મધુબની પેઇન્ટિંગ", location: "મધુબની, બિહાર", about: "ભરની અને કોહબર શૈલીના ચિત્રો બનાવે છે. મહિનામાં અંદાજે 30 પીસ તૈયાર કરે છે." },
      "sample-07": { name: "લિપિકા", craft: "પટ્ટચિત્ર કલા", location: "રઘુરાજપુર, ઓડિશા", about: "કાપડ પર કુદરતી રંગોથી પટ્ટચિત્ર બનાવે છે. મહિનામાં અંદાજે 25 પીસ, 16 દિવસનો સમય." },
      "sample-08": { name: "રેખા", craft: "બનારસી સિલ્ક સાડી", location: "વારાણસી, ઉત્તર પ્રદેશ", about: "સોનેરી જરી સાથે કતાન અને તંચોઈ સાડીઓ વણે છે. મહિનામાં અંદાજે 12 સાડી." },
      "sample-03": { name: "અંજુ", craft: "મધુબની પેઇન્ટિંગ", location: "મધુબની, બિહાર", about: "મહિનામાં અંદાજે 60 પીસની ક્ષમતા સાથે ઝડપી ઓર્ડર માટે યોગ્ય વિકલ્પ." },
    },
    kn: {
      "sample-01": { name: "ಮೀರಾ", craft: "ಮಧುಬನಿ ಚಿತ್ರಕಲೆ", location: "ಮಧುಬನಿ, ಬಿಹಾರ", about: "ಭರ್ನಿ ಮತ್ತು ಕೋಹ್ಬರ್ ವಿವಾಹ ಚಿತ್ರಗಳನ್ನು ಬಿಡಿಸುತ್ತಾರೆ. ತಿಂಗಳಿಗೆ ಸುಮಾರು 30 ಪೀಸ್ ತಯಾರಿಸುತ್ತಾರೆ; ಸ್ಪಷ್ಟ ವಿವರ ಮತ್ತು ಸಮಯ ನೀಡುವುದು ಉತ್ತಮ." },
      "sample-07": { name: "ಲಿಪಿಕಾ", craft: "ಪಟ್ಟಚಿತ್ರ ಕಲೆ", location: "ರಘುರಾಜಪುರ, ಒಡಿಶಾ", about: "ಬಟ್ಟೆಯ ಮೇಲೆ ನೈಸರ್ಗಿಕ ಬಣ್ಣಗಳಲ್ಲಿ ಪಟ್ಟಚಿತ್ರ ಬಿಡಿಸುತ್ತಾರೆ. ತಿಂಗಳಿಗೆ ಸುಮಾರು 25 ಪೀಸ್, ಸಾಮಾನ್ಯ ಸಮಯ 16 ದಿನಗಳು." },
      "sample-08": { name: "ರೇಖಾ", craft: "ಬನಾರಸಿ ರೇಷ್ಮೆ ಸೀರೆ", location: "ವಾರಣಾಸಿ, ಉತ್ತರ ಪ್ರದೇಶ", about: "ಕೈಮಗ್ಗದಲ್ಲಿ ಚಿನ್ನದ ಜರಿಯೊಂದಿಗೆ ಕತಾನ್ ಮತ್ತು ತಂಚೋಯಿ ರೇಷ್ಮೆ ಸೀರೆಗಳನ್ನು ನೇಯುತ್ತಾರೆ. ತಿಂಗಳಿಗೆ ಸುಮಾರು 12 ಸೀರೆಗಳು." },
      "sample-03": { name: "ಅಂಜು", craft: "ಮಧುಬನಿ ಚಿತ್ರಕಲೆ", location: "ಮಧುಬನಿ, ಬಿಹಾರ", about: "ತಿಂಗಳಿಗೆ ಸುಮಾರು 60 ಪೀಸ್ ತಯಾರಿಸುವ ಸಾಮರ್ಥ್ಯವಿದ್ದು, ಕಡಿಮೆ ಸಮಯದ ಆರ್ಡರ್‌ಗಳಿಗೆ ಉತ್ತಮ ಆಯ್ಕೆ." },
    },
  };

  function ui() { return BUYER_UI[state.lang] || BUYER_UI.en; }
  function localProfile(p) {
    const loc = (PROFILE_L10N[state.lang] && PROFILE_L10N[state.lang][p.id]) || {};
    return {
      name: loc.name || p.name,
      craft: loc.craft || p.craft,
      location: loc.location || p.location,
      about: loc.about || p.about,
    };
  }
  function renderBuyerLangBar() {
    const box = $("buyerLangSwitch");
    if (!box) return;
    clear(box);
    BUYER_LANGS.forEach((l) => {
      const active = l.code === state.lang;
      const pill = el("button", {
        type: "button", class: `lang-pill${active ? " active" : ""}`, role: "radio",
        "aria-checked": active ? "true" : "false", "data-buyer-lang": l.code, text: l.label,
      });
      pill.addEventListener("click", () => {
        if (l.code === state.lang) return;
        state.lang = l.code;
        if (S.saveBuyerLang) S.saveBuyerLang(l.code);
        renderBuyerLangBar();
        applyBuyerLang();
        renderAll();
      });
      box.appendChild(pill);
    });
  }
  function applyBuyerLang() {
    const u = ui();
    document.documentElement.lang = state.lang === "hr" ? "hi" : state.lang;
    const set = (id, txt) => { const n = $(id); if (n && txt) n.textContent = txt; };
    set("roleChipText", u.roleBuyer);
    set("storyDemoLabel", u.oneReq);
    set("buyerLangLabel", u.langLabel);
    set("sampleBannerTag", u.sampleTag);
    set("sampleBannerBody", u.sampleBody);
    set("chooseTitle", u.chooseTitle);
    set("chooseSub", u.chooseSub);
    set("requestTitle", u.requestTitle);
    set("changeArtisanBtn", u.changeArtisan);
    set("requestTextLabel", u.yourRequest);
    if (!state.busy) set("reviewBtn", u.reviewBtn);
    set("understoodTitle", u.understoodTitle);
    set("editBtn", u.editBtn);
    set("sentTitle", u.sentTitle);
    set("openInboxBtn", u.openInbox);
    set("startOverBtn", u.startOver);
    set("responseTitle", u.responseTitle);
    set("buyerFooterNote", u.footer);
    set("buyerFooterLink", u.footerLink);
    if (state.artisan) {
      const lp = localProfile(state.artisan);
      set("requestTo", S.fill(u.toLine, { name: lp.name, n: state.artisan.leadDays }));
      if (!state.busy) set("sendBtn", S.fill(u.sendTo, { name: lp.name }));
    }
  }

  function say(text) { $("statusLine").textContent = text || ""; }

  function friendlyError(err, fallback) {
    if (!err) return fallback;
    if (err.status === 429) return "That was a few too many requests in a minute. Wait a few seconds and try again.";
    if (err.status === 404) return "That request is no longer on this browser (the sample desk may have been reset). Please start over.";
    if (err instanceof TypeError) return "Could not reach the server. Check the connection and try again.";
    const m = String(err.message || "");
    return m && m.length < 140 ? `${fallback} ${m}` : fallback;
  }

  function showRequestError(text) {
    const box = $("requestError");
    box.textContent = text || "";
    box.classList.toggle("hidden", !text);
  }

  // ---------------------------------------------------------------------------------------------
  // Progress bar and profile cards
  // ---------------------------------------------------------------------------------------------
  function fact(label, value) {
    return el("div", null, el("dt", { text: label }), el("dd", { text: value }));
  }

  function chooseButton(p, lp, chosen, locked) {
    const u = ui();
    let label = S.fill(u.chooseBtn, { name: lp.name });
    if (locked && chosen) label = u.sentBtn;
    else if (chosen) label = S.fill(u.chosenBtn, { name: lp.name });
    const b = el("button", { type: "button", class: `btn ${chosen ? "btn-confirm" : "btn-primary"} profile-choose`,
      "aria-pressed": chosen ? "true" : "false", text: label });
    if (locked) b.disabled = true;
    b.addEventListener("click", () => chooseArtisan(p.id));
    return b;
  }

  function renderProfiles() {
    const grid = $("profileGrid");
    const u = ui();
    clear(grid);
    const locked = state.stage === "sent" || state.stage === "replied";
    S.PROFILES.forEach((p) => {
      const lp = localProfile(p);
      const chosen = !!(state.artisan && state.artisan.id === p.id);
      grid.appendChild(el("article", {
        class: `profile-card${chosen ? " is-selected" : ""}${locked && !chosen ? " is-dimmed" : ""}`,
        "data-artisan": p.id, "aria-labelledby": `pname-${p.id}`,
      },
        // The picture is of the CRAFT: an illustration made for this demo, and it says so
        el("figure", { class: "profile-photo" },
          el("img", { src: p.image, alt: p.imageAlt, loading: "lazy", decoding: "async", width: "800", height: "600" }),
          el("figcaption", { class: "photo-tag", text: state.lang === "en" ? S.ILLUSTRATION_NOTE : u.illu })),
        el("div", { class: "profile-head" },
          el("div", { class: "avatar", "aria-hidden": "true", text: lp.name.charAt(0) }),
          el("div", null,
            el("h3", { class: "profile-name", id: `pname-${p.id}`, text: lp.name }),
            el("span", { class: "story-sample-tag small", text: u.sampleTag }))),
        el("dl", { class: "facts" },
          fact(u.craft, lp.craft), fact(u.location, lp.location), fact(u.leadTime, S.fill(u.days, { n: p.leadDays }))),
        el("div", { class: "style-row", "aria-label": "Styles" }, p.styles.map((s) => el("span", { class: "style-chip", text: s }))),
        el("p", { class: "profile-about", text: lp.about }),
        chooseButton(p, lp, chosen, locked)));
    });
  }

  function chooseArtisan(id) {
    if (state.stage === "sent" || state.stage === "replied") return;
    const p = S.PROFILES.find((x) => x.id === id);
    if (!p) return;
    if (!state.artisan || state.artisan.id !== id) {
      // A sample request written for the previous artisan's craft is not carried over to a different craft
      const box = $("requestText");
      if (box && S.presetsFor(state.artisan).some((x) => x.text === box.value)) box.value = "";
      state.brief = null; state.fit = null; hideReview();
    }
    state.artisan = p;
    renderPresets();
    state.stage = "write";
    const lp = localProfile(p);
    $("requestTo").textContent = S.fill(ui().toLine, { name: lp.name, n: p.leadDays });
    renderAll();
    S.reveal($("requestSection"), "requestTitle");
    say(`${lp.name} chosen.`);
  }

  // ---------------------------------------------------------------------------------------------
  // The request: sample chips, review, send
  // ---------------------------------------------------------------------------------------------
  function renderPresets() {
    const row = $("presetRow");
    clear(row);
    S.presetsFor(state.artisan).forEach((p) => {
      const chip = el("button", { type: "button", class: "chip", text: p.label });
      chip.addEventListener("click", () => {
        $("requestText").value = p.text;
        showRequestError("");
        hideReview();
        say("Sample request filled in. Review it, then send.");
      });
      row.appendChild(chip);
    });
  }

  function hideReview() {
    $("reviewPanel").classList.add("hidden");
    $("choiceBox").classList.add("hidden");
    state.brief = null;
    state.fit = null;
  }

  function pendingChoices() {
    return !!(state.brief && (state.brief.confirm_choices || []).length);
  }

  function setBusy(kind, on) {
    state.busy = on ? kind : "";
    if (kind === "review") {
      $("reviewBtn").disabled = on;
      $("reviewBtn").textContent = on ? ui().readingBtn : ui().reviewBtn;
    }
    if (kind === "send") {
      const lp = state.artisan ? localProfile(state.artisan) : { name: "the artisan" };
      $("sendBtn").disabled = on || pendingChoices();     // never enable Send while the budget question is open
      $("sendBtn").textContent = on ? S.fill(ui().sendingTo, { name: lp.name }) : S.fill(ui().sendTo, { name: lp.name });
    }
    $("requestText").disabled = on;
    $("reviewPanel").setAttribute("aria-busy", on ? "true" : "false");
  }

  async function review() {
    if (state.busy) return;
    const text = $("requestText").value.trim();
    if (!text) { showRequestError("Write a short request, or tap one of the samples above."); return; }
    showRequestError("");
    setBusy("review", true);
    say("Reading your request…");
    try {
      const data = await S.api("/api/brief", { method: "POST", body: JSON.stringify({ text, lang: S.briefLang(text) }) });
      state.brief = data;
      state.briefId = data.brief_id;
      state.requestText = text;
      await afterBrief();
    } catch (err) {
      showRequestError(friendlyError(err, "We could not read that request."));
      say("");
    } finally {
      setBusy("review", false);
    }
  }

  async function afterBrief() {
    const choices = (state.brief && state.brief.confirm_choices) || [];
    state.fit = choices.length ? null : await loadFit();
    renderReview();
    const panel = $("reviewPanel");
    panel.classList.remove("hidden");
    try { panel.scrollIntoView({ behavior: S.reduceMotion() ? "auto" : "smooth", block: "nearest" }); } catch (e) { /* ignore */ }
    say(choices.length ? "One question before you send." : "Check what the app understood, then send.");
  }

  async function loadFit() {
    try {
      const m = await S.api(`/api/match?brief_id=${encodeURIComponent(state.brief.brief_id)}`);
      const id = state.artisan.id;
      const hit = (m.matches || []).find((x) => x.artisan.id === id);
      if (hit) return { ok: true, text: `Fit check: ${state.artisan.name} fits this request (match score ${hit.score_pct}%).` };
      const out = (m.excluded || []).find((x) => x.artisan.id === id);
      if (out) {
        const line = (out.excluded_line && out.excluded_line.en) || (out.excluded_because || []).join(" ");
        return { ok: false, text: `Fit check: ${line} You can still send it, but ${state.artisan.name} may not be the right choice.` };
      }
    } catch (e) { /* the fit check is a bonus: sending does not depend on it */ }
    return null;
  }

  function renderReview() {
    const dl = $("understood");
    clear(dl);
    S.understoodRows(state.brief && state.brief.brief).forEach((row) => {
      dl.appendChild(el("div", { class: row.missing ? "is-missing" : "" },
        el("dt", { text: row.label }), el("dd", { text: row.missing ? "not stated" : row.value })));
    });
    const choices = (state.brief && state.brief.confirm_choices) || [];
    const box = $("choiceBox");
    if (choices.length) {
      const c = choices[0];
      const [unit, total] = c.options || [];
      $("choiceQuestion").textContent = c.question_en || c.spoken_question || "Is the budget per piece, or in total?";
      $("choiceUnit").textContent = unit ? unit.label_en : "Per piece";
      $("choiceTotal").textContent = total ? total.label_en : "In total";
      box.classList.remove("hidden");
    } else {
      box.classList.add("hidden");
    }
    const fit = $("fitLine");
    fit.textContent = state.fit ? state.fit.text : "";
    fit.className = `fit-line${state.fit ? (state.fit.ok ? " ok" : " warn") : ""}`;
    const name = state.artisan ? localProfile(state.artisan).name : "the artisan";
    $("sendBtn").disabled = choices.length > 0;
    $("sendBtn").textContent = S.fill(ui().sendTo, { name });
    $("sendNote").textContent = "Demo only: this request goes to the sample artisan inbox in this browser.";
  }

  async function answerChoice(option) {
    if (!state.brief || state.busy) return;
    $("choiceUnit").disabled = true;
    $("choiceTotal").disabled = true;
    try {
      const data = await S.api(`/api/briefs/${state.brief.brief_id}/resolve-choice`, {
        method: "POST", body: JSON.stringify({ chosen_option: option, lang: S.briefLang(state.requestText) }),
      });
      state.brief = data;
      await afterBrief();
    } catch (err) {
      showRequestError(friendlyError(err, "We could not save that answer."));
    } finally {
      $("choiceUnit").disabled = false;
      $("choiceTotal").disabled = false;
    }
  }

  async function send() {
    if (state.busy || !state.brief || !state.artisan) return;
    if (((state.brief.confirm_choices) || []).length) { say("Answer the question first."); return; }
    showRequestError("");
    setBusy("send", true);
    say(`Sending to ${state.artisan.name}…`);
    try {
      const data = await S.api(`/api/briefs/${state.brief.brief_id}/send`, {
        method: "POST",
        body: JSON.stringify({ artisan_ids: [state.artisan.id], live_artisan_id: state.artisan.id }),
      });
      const thread = (data.threads || [])[0];
      if (!thread) throw new Error("The request was not saved.");
      state.thread = thread;
      state.briefId = state.brief.brief_id;
      state.sentAt = new Date().toISOString();
      state.stage = "sent";
      S.saveStory({ artisanId: state.artisan.id, artisanName: state.artisan.name, briefId: state.briefId, threadId: thread.id,
        requestText: state.requestText, sentAt: state.sentAt });
      notifyDemoHost("demo_request_ready", thread);
      renderAll();
      S.reveal($("sentSection"), "sentTitle");
      startPolling();
      say(`Request sent to the demo artisan, ${state.artisan.name}.`);
    } catch (err) {
      showRequestError(friendlyError(err, "The request could not be sent."));
      say("");
    } finally {
      setBusy("send", false);
    }
  }

  // ---------------------------------------------------------------------------------------------
  // Sent: status, timeline, and the way to the artisan inbox
  // ---------------------------------------------------------------------------------------------
  function answered() {
    return !!(state.thread && ["quoted", "accepted", "declined", "replied"].includes(state.thread.status));
  }

  function renderSent() {
    const name = state.artisan ? state.artisan.name : "the artisan";
    $("sentSub").textContent = DEMO_PANE
      ? `Request sent to ${name}. Their reply will appear here.`
      : `Your request is ready in ${name}'s sample inbox.`;
    $("sentQuote").textContent = state.requestText;
    const asks = $("sentAsks");
    clear(asks);
    const convo = conversationBlock(state.thread, name);
    if (convo) asks.appendChild(convo);
    if (artisanQuestions(state.thread).length) asks.appendChild(counterForm(name, `Your answer to ${name}`, "Type your answer here…"));
    $("sentHonest").textContent = DEMO_PANE
      ? "Sample flow: play both roles in the panels beside each other."
      : "No real artisan is contacted. Open the second view to play the artisan.";
  }

  function notifyDemoHost(type, thread = state.thread) {
    if (!DEMO_PANE || window.parent === window || !thread) return;
    window.parent.postMessage({
      type,
      thread_id: thread.id,
      brief_id: state.briefId || (thread.brief && thread.brief.brief_id),
      artisan_name: (thread.artisan && thread.artisan.name) || (state.artisan && state.artisan.name) || "Artisan",
    }, window.location.origin);
  }

  function showPopupNotice(url) {
    $("popupText").textContent = "Your browser blocked the second tab. You can open the artisan inbox in this tab instead. The inbox has a clear “Switch to buyer view” button that brings you straight back here, and your request stays saved.";
    $("popupNotice").classList.remove("hidden");
    const btn = $("inboxSameTab");
    btn.onclick = () => { window.location.assign(url); };
    btn.focus();
  }

  function openInbox() {
    if (!state.thread) return;
    if (DEMO_PANE) {
      notifyDemoHost("demo_request_ready");
      say("The artisan view is beside this one.");
      return;
    }
    const url = S.inboxUrl(state.thread.id, state.briefId);
    $("popupNotice").classList.add("hidden");
    let w = null;
    try { w = window.open(url, "vyaparDemoInbox"); } catch (e) { w = null; }
    if (!w) { showPopupNotice(url); return; }
    try { w.focus(); } catch (e) { /* some browsers do not allow it */ }
    say("The artisan inbox opened in a second tab. Switch back to this tab to watch the reply arrive.");
  }

  // ---------------------------------------------------------------------------------------------
  // Polling and the response
  // ---------------------------------------------------------------------------------------------
  function startPolling() {
    stopPolling();
    state.poller = setInterval(() => { if (!document.hidden) refreshThread(); }, 2000);
  }
  function stopPolling() {
    if (state.poller) clearInterval(state.poller);
    state.poller = null;
  }

  function threadSig(t) {
    const rev = t && t.quote ? `${t.quote.revision || 1}:${t.quote.draft_id || ""}` : "";
    const msgCount = ((t && t.messages) || []).length;
    return `${t.status}|${t.updated_at}|${rev}|${msgCount}|${S.isOpened(t.id)}`;
  }

  async function refreshThread() {
    if (!state.briefId || !state.thread) return;
    try {
      const data = await S.api(`/api/briefs/${state.briefId}/threads`);
      const t = (data.threads || []).find((x) => Number(x.id) === Number(state.thread.id));
      if (!t) return;
      const before = state.stage;
      const prevRev = state.thread && state.thread.quote ? Number(state.thread.quote.revision || 1) : 0;
      // Redraw only when something a person can see has changed (the poll runs every 2 seconds).
      const sig = threadSig(t);
      if (sig === state.sig && before === state.stage) return;
      state.sig = sig;
      const askedBefore = artisanQuestions(state.thread).length;
      state.thread = t;
      if (artisanQuestions(t).length > askedBefore && state.artisan) say(`${state.artisan.name} has a question for you.`);
      if (answered()) {
        state.stage = "replied";
        // Keep watching quoted threads so buyer follow-ups and revised quotes appear live.
        if (["accepted", "declined"].includes(t.status)) stopPolling();
      }
      renderAll();
      const nextRev = t.quote ? Number(t.quote.revision || 1) : 0;
      if (before !== "replied" && state.stage === "replied") {
        S.reveal($("responseSection"), "responseTitle");
        say(`${state.artisan.name} replied. Her confirmed response is below.`);
      } else if (nextRev > prevRev && prevRev > 0) {
        S.reveal($("responseSection"), "responseTitle");
        say(`${state.artisan.name} sent an updated quote (Rev ${nextRev}).`);
      }
    } catch (err) {
      if (err && err.status === 404) { stopPolling(); say("This request is no longer on this browser."); }
    }
  }

  function stat(label, value) {
    return el("div", { class: "stat" }, el("div", { class: "stat-n", text: value }), el("div", { class: "stat-l", text: label }));
  }

  function looksLikeBuyerAccept(text) {
    const clean = String(text || "").trim().toLowerCase();
    if (!clean || clean.includes("?")) return false;
    if (/\b(if|but|unless|maybe|reduce|lower|discount|less|cheaper|cannot|can't|won't|not|no|don't)\b/.test(clean)) return false;
    return /\b(accept|accepted|agree|agreed|confirm|confirmed|deal|go ahead|let'?s do it|i'?ll take it|will buy)\b/.test(clean);
  }

  async function acceptQuote(acceptBtn, declineBtn, statusEl, noteText = "") {
    if (!state.thread || state.busy) return;
    state.busy = "accept";
    acceptBtn.disabled = true;
    if (declineBtn) declineBtn.disabled = true;
    acceptBtn.textContent = "Confirming order…";
    if (statusEl) statusEl.textContent = "Locking terms & generating proforma…";
    try {
      if (noteText && state.thread.status === "quoted") {
        try {
          await S.api(`/api/threads/${state.thread.id}/question`, {
            method: "POST", body: JSON.stringify({ text: noteText }),
          });
        } catch (e) { /* keep going to accept even if question note fails */ }
      }
      const updated = await S.api(`/api/threads/${state.thread.id}/accept`, { method: "POST" });
      state.thread = updated;
      state.sig = threadSig(updated);
      state.busy = "";
      stopPolling();
      renderAll();
      S.reveal($("responseSection"), "responseTitle");
      say("Order confirmed! Your proforma order & WhatsApp summary are ready.");
    } catch (err) {
      state.busy = "";
      acceptBtn.disabled = false;
      if (declineBtn) declineBtn.disabled = false;
      acceptBtn.textContent = "✅ Agreed · Confirm Order";
      if (statusEl) statusEl.textContent = friendlyError(err, "Could not confirm order.");
    }
  }

  async function declineQuote(acceptBtn, declineBtn, statusEl) {
    if (!state.thread || state.busy) return;
    state.busy = "decline";
    if (acceptBtn) acceptBtn.disabled = true;
    declineBtn.disabled = true;
    declineBtn.textContent = "Declining…";
    if (statusEl) statusEl.textContent = "";
    try {
      const updated = await S.api(`/api/threads/${state.thread.id}/decline`, { method: "POST" });
      state.thread = updated;
      state.sig = threadSig(updated);
      state.busy = "";
      stopPolling();
      renderAll();
      say("Quote declined.");
    } catch (err) {
      state.busy = "";
      if (acceptBtn) acceptBtn.disabled = false;
      declineBtn.disabled = false;
      declineBtn.textContent = "✕ Decline";
      if (statusEl) statusEl.textContent = friendlyError(err, "Could not decline quote.");
    }
  }

  function renderResponse() {
    const section = $("responseSection");
    const t = state.thread;
    if (state.stage !== "replied" || !t) { section.classList.add("hidden"); return; }
    section.classList.remove("hidden");
    const body = $("responseBody");
    clear(body);
    const u = ui();
    const name = (state.artisan && localProfile(state.artisan).name) || (t.artisan && t.artisan.name) || "The artisan";
    const q = t.quote;
    const norm = t.normalised;
    const revChip = q && Number(q.revision || 1) > 1
      ? el("span", { class: "story-live-tag small rev-tag", text: `Updated · Rev ${q.revision}` })
      : null;
    body.appendChild(el("div", { class: "resp-head" },
      el("div", { class: "avatar", "aria-hidden": "true", text: name.charAt(0) }),
      el("div", null,
        el("h3", { class: "profile-name", text: S.fill(u.replyOf, { name }) }),
        el("span", { class: "story-sample-tag small", text: u.sampleArtisan }), " ",
        el("span", { class: "story-live-tag small", text: u.liveConfirmed }),
        revChip ? " " : null,
        revChip)));

    if (t.status === "declined") {
      body.appendChild(el("p", { class: "notice notice-info", text: `This quote was declined. Start over to send a new request.` }));
    } else if (q && norm) {
      const sym = norm.symbol || "₹";
      const deadlineLabel = q.entities && q.entities.deadline_label;
      const leadStat = norm.lead_days !== null
        ? stat(u.leadStat, S.fill(u.leadDays, { n: norm.lead_days }))
        : (deadlineLabel ? stat(u.deliveryBy, deadlineLabel) : stat(u.leadStat, u.notStated));
      body.appendChild(el("div", { class: "resp-grid" },
        stat(u.pricePerPiece, norm.per_piece !== null ? S.money(sym, norm.per_piece) : "—"),
        stat(norm.quantity ? S.fill(u.totalQty, { n: norm.quantity }) : u.total, norm.total !== null ? S.money(sym, norm.total) : "—"),
        leadStat));
      const line = S.deliveryLine(norm);
      if (line.kind !== "unknown") {
        body.appendChild(el("p", { class: `delivery-chip ${line.kind}`, text: `${line.kind === "fits" ? "✓ " : "✗ "}${line.text}` }));
      }
      const v = q.verification;
      body.appendChild(el("p", { class: `verify-badge ${v && v.verified === false ? "bad" : "ok"}`,
        text: v ? (v.verified === false ? "✗ The terms did not verify" : `✓ Terms verified (${v.matched_count}/${v.total_checks}): what was said, the English quote and the read-back agree`) : "Not verified" }));
      if (q.english_draft) {
        body.appendChild(el("div", { class: "english-quote-card" },
          el("div", { class: "english-quote-title", text: `Confirmed English Quote${Number(q.revision || 1) > 1 ? ` (Rev ${q.revision})` : ""}` }),
          el("pre", { class: "draft-box", text: q.english_draft })));
      }
      body.appendChild(el("p", { class: "fine", text: `Receipt ref ${q.receipt_ref}. The artisan heard the numbers read back and confirmed them before this was sent. ${name} is a fictional sample artisan: the reply was given by whoever played ${name} in the artisan view.` }));

      if (t.status === "accepted" && q.order && q.order.order_url) {
        const o = q.order;
        const summaryParts = [o.product, o.quantity, o.formatted_total, o.lead_time || o.delivery_by].filter(Boolean);
        const backTarget = DEMO_PANE ? "/static/two-sided-demo.html" : "/static/buyer.html";
        const orderHref = `${o.order_url}?back=${encodeURIComponent(backTarget)}`;
        const orderLinks = [
          el("a", { class: "btn btn-confirm", href: orderHref, target: "_blank", rel: "noopener", text: S.fill(u.viewProforma, { ref: o.receipt_ref }) }),
        ];
        if (o.whatsapp_url) {
          orderLinks.push(el("a", { class: "btn btn-whatsapp", href: o.whatsapp_url, target: "_blank", rel: "noopener", text: u.shareWa }));
        }
        body.appendChild(el("div", { class: "notice notice-ok order-confirmed-box" },
          el("strong", { text: u.orderConfirmed }),
          el("p", { text: summaryParts.length ? `${summaryParts.join(" • ")} · Receipt ${o.receipt_ref}` : `Final terms locked with receipt ref ${o.receipt_ref}.` }),
          el("div", { class: "actions" }, ...orderLinks)));
      } else if (t.status === "quoted") {
        const orderStatus = el("p", { class: "fine", role: "status", "aria-live": "polite" });
        const acceptBtn = el("button", { type: "button", class: "btn btn-confirm", text: u.agreedBtn });
        const declineBtn = el("button", { type: "button", class: "btn btn-secondary", text: u.declineBtn });
        acceptBtn.addEventListener("click", () => acceptQuote(acceptBtn, declineBtn, orderStatus, "Agreed! We accept these terms and confirm the order. Please share payment details and address."));
        declineBtn.addEventListener("click", () => declineQuote(acceptBtn, declineBtn, orderStatus));
        body.appendChild(el("div", { class: "quote-decision-bar" },
          el("div", { class: "actions" }, acceptBtn, declineBtn),
          orderStatus));
      }
    } else {
      const last = (t.messages || []).filter((m) => m.kind === "reply_note").pop();
      body.appendChild(el("p", { class: "notice notice-info", text: last ? `${name} replied without a quote: “${last.text}”` : `${name} replied without a quote.` }));
    }

    const convo = conversationBlock(t, name);
    if (convo) body.appendChild(convo);
    if (t.status === "quoted" && q && norm) {
      body.appendChild(counterForm(name, "Counter-offer, delivery request, or say Agreed", "Type e.g. 'Can you deliver in 10 days?' or 'Agreed, please share payment & address details'"));
    }

    const actions = el("div", { class: "actions" });
    const again = el("button", { type: "button", class: "btn btn-secondary", text: u.newDealBtn });
    again.addEventListener("click", startOver);
    actions.append(again);
    body.appendChild(actions);
  }

  function artisanQuestions(t) { return ((t && t.messages) || []).filter((m) => m.kind === "artisan_question"); }
  function buyerMessages(t) { return ((t && t.messages) || []).filter((m) => m.role === "buyer" && m.kind === "question"); }

  /** Chronological negotiation conversation log (Buyer <-> Artisan). */
  function conversationBlock(t, name) {
    const msgs = ((t && t.messages) || []).filter((m) => m.kind === "artisan_question" || (m.role === "buyer" && m.kind === "question"));
    const hasQuote = Boolean(t && t.quote);
    if (!msgs.length && !state.requestText && !hasQuote) return null;
    const toMs = (iso, fallback) => {
      const parsed = iso ? Date.parse(iso) : NaN;
      return Number.isFinite(parsed) ? parsed : fallback;
    };
    const items = [];
    if (state.requestText) {
      items.push({ ts: toMs(state.sentAt, 0), order: 0, isArtisan: false, role: "You (Buyer)", text: state.requestText, isAsk: false });
    }
    msgs.forEach((m, i) => {
      const isArtisan = m.kind === "artisan_question";
      items.push({
        ts: toMs(m.at, 1 + i),
        order: 1 + i,
        isArtisan,
        role: isArtisan ? `${name} asks you` : "You (Buyer)",
        text: m.text,
        isAsk: isArtisan,
      });
    });
    if (hasQuote) {
      const q = t.quote;
      const n = t.normalised;
      const priceNote = n && n.per_piece !== null
        ? ` · ${n.symbol || "₹"}${n.per_piece}/pc${n.total !== null ? ` (Total ${S.money(n.symbol || "₹", n.total)})` : ""}`
        : "";
      const quoteTs = toMs(q.confirmed_at_utc || t.updated_at, 9e15);
      items.push({
        ts: quoteTs,
        order: 9000,
        isArtisan: true,
        role: `${name} · Confirmed English Quote${Number(q.revision || 1) > 1 ? ` · Rev ${q.revision}` : ""}${priceNote}`,
        text: q.english_draft || "Confirmed quote",
        isAsk: false,
        isQuote: true,
      });
    }
    items.sort((a, b) => (a.ts - b.ts) || (a.order - b.order));
    const box = el("div", { class: "counter-history" });
    box.appendChild(el("strong", { class: "convo-heading", text: ui().convoHeading }));
    const list = el("div", { class: "convo-bubbles" });
    items.forEach((item) => {
      list.appendChild(el("div", { class: `convo-bubble ${item.isArtisan ? "is-artisan" : "is-buyer"}${item.isQuote ? " is-quote" : ""}` },
        el("span", { class: "convo-role", text: item.role }),
        el("span", { class: item.isAsk ? "artisan-ask" : "", text: item.text })));
    });
    box.appendChild(list);
    return box;
  }

  /** The buyer's message box: a counter-offer, a question, or the answer to the artisan's question (POST /question). */
  function counterForm(name, label, placeholder) {
    const u = ui();
    const form = el("form", { class: "counter-form", "aria-label": label });
    const input = el("textarea", { id: "counterOfferText", rows: 2, maxlength: 600, placeholder: state.lang === "en" ? placeholder : u.counterPh });
    const sendButton = el("button", { type: "submit", class: "btn btn-secondary", disabled: state.counterBusy,
      text: state.counterBusy ? S.fill(u.sendingTo, { name }) : S.fill(u.sendTo, { name }) });
    const status = el("span", { class: "fine counter-status", role: "status", "aria-live": "polite" });
    const chips = state.thread && state.thread.status === "quoted"
      ? el("div", { class: "chip-row" },
          ...[
            { label: "⏱️ 10 days delivery?", text: "Can you deliver in 10 days?" },
            { label: "💬 Counter ₹1,200", text: "Could you do ₹1,200 per piece?" },
            { label: "📍 Share address & pay", text: "Agreed! Please share payment details and confirm delivery address." },
          ].map((p) => {
            const c = el("button", { type: "button", class: "chip", text: p.label });
            c.addEventListener("click", () => { input.value = p.text; input.focus(); });
            return c;
          }))
      : null;
    form.append(el("label", { class: "field-label", for: "counterOfferText", text: label }), ...(chips ? [chips] : []), input,
      el("div", { class: "counter-actions" }, sendButton, status));
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      sendCounterOffer(input, sendButton, status);
    });
    return form;
  }

  async function sendCounterOffer(input, button, status) {
    const text = (input.value || "").trim();
    if (!text || !state.thread || state.counterBusy) return;
    state.counterBusy = true;
    button.disabled = true;
    const isAgree = state.thread.status === "quoted" && looksLikeBuyerAccept(text);
    status.textContent = isAgree ? "Confirming order & locking proforma…" : "Sending to the artisan inbox…";
    try {
      let updated = await S.api(`/api/threads/${state.thread.id}/question`, {
        method: "POST", body: JSON.stringify({ text }),
      });
      if (isAgree) {
        updated = await S.api(`/api/threads/${state.thread.id}/accept`, { method: "POST" });
        stopPolling();
      }
      state.thread = updated;
      state.sig = threadSig(updated);
      state.counterBusy = false;
      say(isAgree ? "Order confirmed! Your proforma order & WhatsApp summary are ready." : `Sent to ${state.artisan.name}'s inbox — waiting for her updated quote.`);
      renderAll();
    } catch (err) {
      state.counterBusy = false;
      status.textContent = friendlyError(err, "The message could not be sent.");
      button.disabled = false;
    }
  }

  // ---------------------------------------------------------------------------------------------
  // Render, reset, start-up
  // ---------------------------------------------------------------------------------------------
  function renderAll() {
    renderProfiles();
    const writing = state.stage === "write";
    const sent = state.stage === "sent";
    const replied = state.stage === "replied";
    $("chooseSection").classList.toggle("hidden", writing || sent || replied);
    // Once the request is sent, the sent panel quotes it: the writing panel steps out of the way.
    $("requestSection").classList.toggle("hidden", !writing);
    $("sentSection").classList.toggle("hidden", !sent);
    if (sent) {
      $("reviewPanel").classList.add("hidden");
      renderSent();
    }
    renderResponse();
  }

  function backToChoose() {
    if (state.stage === "sent" || state.stage === "replied" || state.busy) return;
    state.stage = "choose";
    hideReview();
    showRequestError("");
    renderAll();
    S.reveal($("chooseSection"), "chooseTitle");
    say("");
  }

  function startOver() {
    stopPolling();
    if (DEMO_PANE && window.parent !== window) window.parent.postMessage({ type: "demo_reset" }, window.location.origin);
    S.clearStory();
    Object.assign(state, { stage: "choose", artisan: null, brief: null, briefId: null, fit: null, thread: null, requestText: "", sentAt: null, busy: "", sig: "" });
    $("requestText").value = "";
    $("requestText").disabled = false;
    $("popupNotice").classList.add("hidden");
    showRequestError("");
    hideReview();
    renderAll();
    $("requestSection").classList.add("hidden");
    $("sentSection").classList.add("hidden");
    $("responseSection").classList.add("hidden");
    S.reveal($("chooseSection"), "chooseTitle");
    say("Started over. Choose an artisan.");
  }

  async function resume() {
    const story = S.loadStory();
    if (!story) return false;
    try {
      const data = await S.api(`/api/briefs/${story.briefId}/threads`);
      const t = (data.threads || []).find((x) => Number(x.id) === Number(story.threadId));
      if (!t) { S.clearStory(); return false; }
      state.artisan = S.PROFILES.find((p) => p.id === story.artisanId) || {
        id: t.artisan.id, name: t.artisan.name, craft: t.artisan.craft, location: t.artisan.cluster || "India",
        leadDays: t.artisan.usual_lead_days, styles: t.artisan.styles || [], about: "",
      };
      state.thread = t;
      state.briefId = story.briefId;
      state.requestText = story.requestText || "";
      state.sentAt = story.sentAt || null;
      $("requestText").value = state.requestText;
      state.stage = answered() ? "replied" : "sent";
      renderAll();
      if (state.thread && !["accepted", "declined"].includes(state.thread.status)) startPolling();
      notifyDemoHost("demo_request_ready", t);
      say(state.stage === "replied" ? `${state.artisan.name} has replied.` : `Welcome back. Waiting for ${state.artisan.name}'s reply.`);
      return true;
    } catch (err) {
      if (err && err.status === 404) S.clearStory();
      return false;
    }
  }

  function init() {
    const params = new URLSearchParams(window.location.search);
    if (params.get("new") === "1") {
      // Arriving from the story page starts a fresh demo (a reload keeps the story: the parameter is removed here).
      S.clearStory();
      try { window.history.replaceState(null, "", window.location.pathname); } catch (e) { /* ignore */ }
    }
    renderPresets();
    $("reviewBtn").addEventListener("click", review);
    $("changeArtisanBtn").addEventListener("click", backToChoose);
    $("sendBtn").addEventListener("click", send);
    $("editBtn").addEventListener("click", () => { hideReview(); $("requestText").focus(); say("Edit your request, then review it again."); });
    $("choiceUnit").addEventListener("click", () => answerChoice("unit"));
    $("choiceTotal").addEventListener("click", () => answerChoice("total"));
    $("openInboxBtn").addEventListener("click", openInbox);
    $("startOverBtn").addEventListener("click", startOver);
    $("requestText").addEventListener("input", () => { if (!$("reviewPanel").classList.contains("hidden")) hideReview(); });

    // The inbox tab tells us (through localStorage) that the request was opened or answered, even while this tab is hidden.
    window.addEventListener("storage", (e) => {
      if (e.key === S.KEYS.opened || e.key === S.KEYS.reply) {
        if (state.stage === "sent" || state.stage === "replied") refreshThread();
      }
    });
    document.addEventListener("visibilitychange", () => {
      if (!document.hidden && (state.stage === "sent" || state.stage === "replied")) refreshThread();
    });

    renderBuyerLangBar();
    applyBuyerLang();
    renderAll();
    resume();
  }

  init();
})();
