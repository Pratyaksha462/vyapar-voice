/* /schemes: the scheme passport. Static, sourced, NON-authoritative.
 *
 *  - The text comes from /api/schemes (data/schemes.json), the same for everyone. There is NO eligibility logic:
 *    every card ends with "Check eligibility with your local office." in the reader's language.
 *  - Everything is put on the page with textContent (no HTML is ever written; a test enforces it).
 *  - Hindi, Marathi, Haryanvi and Gujarati wording is a first draft that needs native review (CHANGES.md).
 */
"use strict";

const UI = {
  en: { title: "Government schemes (for information)", subtitle: "Short summaries with links to the official pages", back: "← Artisan desk",
        tag: "NOT OFFICIAL", checked: "Last checked", open: "Open the official page", error: "Could not load the schemes. Please try again." },
  hi: { title: "सरकारी योजनाएँ (जानकारी के लिए)", subtitle: "छोटे सारांश और सरकारी पेजों के लिंक", back: "← कारीगर डेस्क",
        tag: "सरकारी नहीं", checked: "आख़िरी बार जाँचा", open: "सरकारी पेज खोलें", error: "योजनाएँ लोड नहीं हो सकीं। कृपया दोबारा कोशिश करें।" },
  mr: { title: "सरकारी योजना (माहितीसाठी)", subtitle: "छोटे सारांश आणि अधिकृत पानांचे दुवे", back: "← कारागीर डेस्क",
        tag: "सरकारी नाही", checked: "शेवटचे तपासले", open: "अधिकृत पान उघडा", error: "योजना लोड होऊ शकल्या नाहीत. कृपया पुन्हा प्रयत्न करा." },
  hr: { title: "सरकारी योजना (जाणकारी खातर)", subtitle: "छोटे सार अर सरकारी पेजां के लिंक", back: "← कारीगर डेस्क",
        tag: "सरकारी कोनी", checked: "आखिरी बार देख्या", open: "सरकारी पेज खोल", error: "योजना लोड कोनी होई। फेर कोशिश कर।" },
  gu: { title: "સરકારી યોજનાઓ (માહિતી માટે)", subtitle: "ટૂંકા સારાંશ અને સત્તાવાર પાનાંની લિંક", back: "← કારીગર ડેસ્ક",
        tag: "સરકારી નથી", checked: "છેલ્લે તપાસ્યું", open: "સત્તાવાર પાનું ખોલો", error: "યોજનાઓ લોડ થઈ શકી નથી. ફરી પ્રયત્ન કરો." },
};
const DATE_LOCALE = { en: "en-IN", hi: "hi-IN", mr: "mr-IN", hr: "hi-IN", gu: "gu-IN" };
const $ = (id) => document.getElementById(id);
let data = null;
let lang = "hi";

function pick(map) {
  return (map && (map[lang] || map.en)) || "";
}

function el(tag, attrs, ...kids) {
  const node = document.createElement(tag);
  Object.entries(attrs || {}).forEach(([k, v]) => {
    if (v === null || v === undefined || v === false) return;
    if (k === "class") node.className = v;
    else if (k === "text") node.textContent = v;
    else node.setAttribute(k, v);
  });
  kids.flat().forEach((kid) => {
    if (kid !== null && kid !== undefined && kid !== false) node.appendChild(typeof kid === "string" ? document.createTextNode(kid) : kid);
  });
  return node;
}

function formatChecked(iso) {
  const d = new Date(`${iso}T00:00:00`);
  if (Number.isNaN(d.getTime())) return iso;
  try { return d.toLocaleDateString(DATE_LOCALE[lang] || "en-IN", { day: "numeric", month: "long", year: "numeric" }); } catch { return iso; }
}

function render() {
  const t = UI[lang] || UI.en;
  document.documentElement.lang = lang === "hr" ? "hi" : lang;
  $("schTitle").textContent = t.title;
  $("schSubtitle").textContent = t.subtitle;
  $("schBack").textContent = t.back;
  $("schNotOfficialTag").textContent = t.tag;
  const list = $("schemeList");
  while (list.firstChild) list.removeChild(list.firstChild);
  if (!data) return;
  $("schNotOfficial").textContent = pick(data._meta.not_official);
  data.schemes.forEach((s) => {
    list.appendChild(el("article", { class: "scheme-card", "data-scheme": s.id },
      el("h2", { class: "scheme-title", text: pick(s.title) }),
      el("p", { class: "scheme-summary", text: pick(s.summary) }),
      el("p", { class: "scheme-caution", text: pick(s.caution) }),
      el("div", { class: "scheme-links" },
        el("a", { class: "btn btn-secondary", href: s.official_link, target: "_blank", rel: "noopener noreferrer", text: `${t.open} (${s.link_label})` }),
        el("span", { class: "scheme-checked", text: `${t.checked}: ${formatChecked(s.last_checked)}` }))));
  });
}

async function init() {
  let saved = null;
  try { saved = localStorage.getItem("vyaparSchemesLang") || localStorage.getItem("vyaparLang"); } catch {}
  lang = UI[saved] ? saved : "hi";
  $("schLang").value = lang;
  $("schLang").addEventListener("change", () => {
    lang = $("schLang").value;
    try { localStorage.setItem("vyaparSchemesLang", lang); } catch {}
    render();
  });
  render();
  try {
    const res = await fetch("/api/schemes");
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    data = await res.json();
    $("schError").textContent = "";
    render();
  } catch {
    $("schError").textContent = (UI[lang] || UI.en).error;
  }
}

document.addEventListener("DOMContentLoaded", init);
