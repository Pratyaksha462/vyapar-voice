(function () {
  "use strict";
  const buyer = document.getElementById("buyerFrame");
  const artisan = document.getElementById("artisanFrame");
  const subtitle = document.getElementById("artisanSubtitle");
  const params = new URLSearchParams(window.location.search);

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
