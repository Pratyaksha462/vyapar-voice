(function () {
  "use strict";
  const buyer = document.getElementById("buyerFrame");
  const artisan = document.getElementById("artisanFrame");
  const subtitle = document.getElementById("artisanSubtitle");
  const params = new URLSearchParams(window.location.search);

  const DEMO_CHROME = {
    hi: { tagline: "एक अनुरोध, दोनों पक्ष", work: "📋 कारीगर का अपना हिस्सा: मेरा काम", buyer: "खरीदार", buyerSub: "अनुरोध भेजें और कारीगर का पक्का भाव पाएं।", artisan: "कारीगर", artisanSub: "अनुरोध और जवाब का डिब्बा यहाँ दिखेगा।" },
    mr: { tagline: "एक विनंती, दोन्ही बाजू", work: "📋 कारागिराचा भाग: माझे काम", buyer: "खरेदीदार", buyerSub: "विनंती पाठवा आणि कारागिराचा पक्का भाव मिळवा.", artisan: "कारागीर", artisanSub: "विनंती आणि उत्तराचे पान येथे दिसेल." },
    hr: { tagline: "एक अर्जी, दोनु पक्ष", work: "📋 कारीगर का हिस्सा: मेरा काम", buyer: "खरीदार", buyerSub: "अर्जी भेजो अर कारीगर का पक्का भाव पाओ।", artisan: "कारीगर", artisanSub: "अर्जी अर जवाब अड़े दिखेगा।" },
    gu: { tagline: "એક વિનંતી, બંને પક્ષ", work: "📋 કારીગરનો ભાગ: મારું કામ", buyer: "ખરીદનાર", buyerSub: "વિનંતી મોકલો અને કારીગરનો પાકો ભાવ મેળવો.", artisan: "કારીગર", artisanSub: "વિનંતી અને જવાબનું બોક્સ અહીં દેખાશે." },
    kn: { tagline: "ಒಂದು ವಿನಂತಿ, ಎರಡು ಬದಿಗಳು", work: "📋 ಕುಶಲಕರ್ಮಿಯ ಭಾಗ: ನನ್ನ ಕೆಲಸ", buyer: "ಖರೀದಿದಾರ", buyerSub: "ವಿನಂತಿ ಕಳುಹಿಸಿ ಮತ್ತು ಕುಶಲಕರ್ಮಿಯ ದೃಢಪಡಿಸಿದ ಬೆಲೆ ಪಡೆಯಿರಿ.", artisan: "ಕುಶಲಕರ್ಮಿ", artisanSub: "ವಿನಂತಿ ಮತ್ತು ಉತ್ತರದ ಪೆಟ್ಟಿಗೆ ಇಲ್ಲಿ ಕಾಣಿಸುತ್ತದೆ." },
  };
  try {
    const lang = localStorage.getItem("vyaparLang");
    const c = DEMO_CHROME[lang];
    if (c) {
      const set = (id, t) => { const n = document.getElementById(id); if (n) n.textContent = t; };
      set("demoTagline", c.tagline);
      set("demoWorkLink", c.work);
      set("buyerTitle", c.buyer);
      set("buyerSubtitle", c.buyerSub);
      set("artisanTitle", c.artisan);
      set("artisanSubtitle", c.artisanSub);
    }
  } catch (e) {}

  window.addEventListener("message", (event) => {
    if (event.origin !== window.location.origin || event.source !== buyer.contentWindow) return;
    const data = event.data;
    if (!data || typeof data !== "object") return;
    if (data.type === "demo_reset") {
      document.body.classList.remove("has-artisan");
      artisan.src = "/static/inbox.html?pane=1";
      subtitle.textContent = "Choose an artisan and send a request to begin.";
      return;
    }
    if (data.type !== "demo_request_ready") return;
    const threadId = Number(data.thread_id);
    const briefId = Number(data.brief_id);
    if (!Number.isInteger(threadId) || threadId < 1 || !Number.isInteger(briefId) || briefId < 1) return;
    const nextSrc = `/static/inbox.html?pane=1&thread=${encodeURIComponent(threadId)}&brief=${encodeURIComponent(briefId)}`;
    document.body.classList.add("has-artisan");
    if (artisan.getAttribute("src") !== nextSrc) artisan.src = nextSrc;
    subtitle.textContent = `${data.artisan_name || "Artisan"} · read the request and reply here.`;
  });

  if (params.get("new") === "1") {
    buyer.src = "/static/buyer.html?pane=1&new=1";
    window.history.replaceState(null, "", window.location.pathname);
  } else {
    buyer.src = "/static/buyer.html?pane=1";
  }
})();
