"use strict";
// Tests for the buyer view (static/buyer.html + buyer.js), the artisan inbox (static/inbox.html + inbox.js) and their
// shared module (static/story_common.js). Frontend only: these pages call endpoints that already exist, so the test also
// checks that every /api path the new scripts use is one FEATURES.md documents (no invented endpoint), that nothing writes
// markup from data, that the sample artisans match data/sample_artisans.json, and that the inbox strings are complete.
const assert = require("assert");
const fs = require("fs");
const path = require("path");

// Newer Node versions expose an experimental localStorage that warns when no file is given; the module has its own
// in-memory fallback, which is what these tests exercise.
try { Object.defineProperty(globalThis, "localStorage", { value: undefined, configurable: true }); } catch (e) { /* older Node: nothing to do */ }

const ROOT = path.join(__dirname, "..");
const read = (...p) => fs.readFileSync(path.join(ROOT, ...p), "utf8");
const Story = require("../static/story_common.js");

const html = { buyer: read("static", "buyer.html"), inbox: read("static", "inbox.html") };
const js = { common: read("static", "story_common.js"), buyer: read("static", "buyer.js"), inbox: read("static", "inbox.js") };
const sw = read("static", "sw.js");
const features = read("FEATURES.md");

// ---- the four sample artisans are the fictional ones in the data file, with the same facts -------------------------------
const data = JSON.parse(read("data", "sample_artisans.json")).artisans;
const crafts = JSON.parse(read("data", "crafts.json")).crafts;
assert.strictEqual(Story.PROFILES.length, 4, "exactly four profile cards");
assert.deepStrictEqual(new Set(Story.PROFILES.map((p) => p.craftKey)), new Set(["madhubani", "pattachitra", "banarasi"]), "three crafts");
for (const p of Story.PROFILES) {
  const row = data.find((a) => a.id === p.id);
  assert.ok(row, `${p.id} is in data/sample_artisans.json`);
  assert.strictEqual(row.sample, true, `${p.name} is marked sample in the data`);
  assert.strictEqual(row.name, p.name);
  assert.strictEqual(row.craft, p.craft);
  assert.strictEqual(row.usual_lead_days, p.leadDays, `${p.name}: lead time matches the data`);
  assert.deepStrictEqual(row.styles, p.styles, `${p.name}: styles match the data`);
  assert.strictEqual(row.monthly_capacity, p.monthly, `${p.name}: capacity matches the data`);
  assert.ok(p.location && p.about && p.about.length > 40, "a location and a short description");
  assert.ok(p.about.includes(String(p.monthly)), "the description quotes the real capacity, it does not invent one");
  // the picture is the CRAFT's illustration from data/crafts.json, it exists, it has alt text, and the card labels it
  assert.strictEqual(crafts[p.craftKey].label, p.craft, `${p.name}: the craft label matches data/crafts.json`);
  assert.strictEqual(p.image, crafts[p.craftKey].illustration, `${p.name}: the image is the craft's illustration`);
  assert.strictEqual(p.imageAlt, crafts[p.craftKey].illustration_alt);
  assert.ok(fs.existsSync(path.join(ROOT, p.image.replace(/^\//, ""))), `${p.image} exists`);
  assert.ok(p.imageAlt.length > 30 && /^Illustration of/.test(p.imageAlt), "alt text that says it is an illustration");
}
assert.strictEqual(new Set(Story.PROFILES.map((p) => p.leadDays)).size, 4, "the profiles differ, so there is something to compare");
assert.strictEqual(Story.ILLUSTRATION_NOTE, "Illustrative image");
assert.ok(/ILLUSTRATION_NOTE/.test(js.buyer) && /profile-photo/.test(js.buyer), "the buyer cards show the picture with its label");

// ---- sample requests are present and say what they are ---------------------------------------------------------------
assert.ok(Story.PRESETS.length >= 2);
for (const preset of Story.PRESETS) assert.ok(preset.text.length > 30 && preset.label);
// every craft has its own sample requests, and a profile gets the ones for its craft
for (const key of ["madhubani", "pattachitra", "banarasi"]) {
  const list = Story.PRESETS_BY_CRAFT[key];
  assert.ok(list.length >= 3, `${key}: sample requests`);
  for (const preset of list) assert.ok(preset.text.length > 30 && preset.label);
  assert.ok(list.some((x) => /[\u0900-\u097F]/.test(x.text)), `${key}: one sample request is in Hindi`);
}
assert.ok(Story.presetsFor(Story.PROFILES.find((p) => p.name === "Lipika"))[0].text.includes("Pattachitra"));
assert.ok(Story.presetsFor(Story.PROFILES.find((p) => p.name === "Rekha"))[0].text.includes("Banarasi"));
assert.ok(Story.presetsFor(Story.PROFILES.find((p) => p.name === "Meera"))[0].text.includes("Madhubani"));
assert.strictEqual(Story.presetsFor(null), Story.PRESETS, "an unknown artisan keeps the Madhubani samples");
// a size the craft supplies by itself ("assumed") is neither shown as something the buyer said nor as something they left out
const rowsWith = (size) => Story.understoodRows({ craft: { label: "Banarasi silk saree" }, quantity: { value: 10 }, size });
assert.ok(!rowsWith({ label: "standard saree (about 6 m)", assumed: true }).some((r) => r.label === "Size"), "no Size row for a saree");
assert.strictEqual(rowsWith({ label: "A3" }).find((r) => r.label === "Size").value, "A3");
assert.strictEqual(rowsWith(null).find((r) => r.label === "Size").missing, true, "a painting with no size still shows Size as missing");
assert.strictEqual(Story.briefLang("I need 20 paintings"), "en");
assert.strictEqual(Story.briefLang("मुझे 20 पेंटिंग चाहिए"), "hi");
assert.strictEqual(Story.briefLang("મને 20 ચિત્ર જોઈએ"), "hi");

// ---- the artisan inbox speaks every primary language, completely ------------------------------------------------------
const langs = ["en", "hi", "mr", "hr", "gu"];
assert.deepStrictEqual(Story.INBOX_LANGS.map((l) => l.code), ["hi", "mr", "hr", "gu"], "the same four primary languages as the product");
const enKeys = Object.keys(Story.INBOX_I18N.en).sort();
for (const l of langs) {
  assert.deepStrictEqual(Object.keys(Story.INBOX_I18N[l]).sort(), enKeys, `${l}: the same keys as English`);
  for (const [k, v] of Object.entries(Story.INBOX_I18N[l])) {
    assert.ok(typeof v === "string" && v.trim().length > 0, `${l}.${k} is not empty`);
    assert.ok(!/[<>]/.test(v), `${l}.${k} carries no markup`);
    if (l !== "en") assert.ok(/[\u0900-\u097F\u0A80-\u0AFF]/.test(v), `${l}.${k} is written in the language's script`);
    assert.strictEqual(v.includes("{name}"), Story.INBOX_I18N.en[k].includes("{name}"), `${l}.${k} keeps the {name} placeholder like English`);
  }
}
for (const l of langs) {
  const b = Story.fill(Story.INBOX_I18N[l].banner, { name: "Meera" });
  assert.ok(b.includes("Meera") && !b.includes("{name}"), `${l}: the banner names the sample artisan`);
}
assert.ok(/fictional/i.test(Story.INBOX_I18N.en.banner), "the artisan banner says the artisan is fictional");
assert.ok(/sample/i.test(Story.INBOX_I18N.en.sampleArtisan), "the 'Sample artisan' label exists");

// ---- pure helpers --------------------------------------------------------------------------------------------------------
assert.strictEqual(Story.parseId("12"), 12);
assert.strictEqual(Story.parseId("12abc"), null);
assert.strictEqual(Story.parseId(null), null);
assert.strictEqual(Story.inboxUrl(5, 9), "/static/inbox.html?thread=5&brief=9");
assert.strictEqual(Story.inboxUrl("x", null), "/static/inbox.html");
assert.strictEqual(Story.deskUrl(5, true), "/app?thread=5&embedded=1");
assert.strictEqual(Story.deskUrl(5, false), "/app?thread=5");
assert.strictEqual(Story.previewText("  one   two\nthree  ", 50), "one two three");
const long = Story.previewText("word ".repeat(60), 40);
assert.ok(long.length <= 41 && long.endsWith("…"), long);
assert.strictEqual(Story.money("₹", 26000), "₹26,000");
assert.strictEqual(Story.money("$", 12.5), "$12.5");

const rows = Story.understoodRows({
  craft: { label: "Madhubani painting" }, quantity: { value: 20 }, size: { label: "A3" },
  budget: { value: 1500, currency: "INR", basis: "per_unit" }, deadline: { label: "15 January 2027" }, use_cases: [{ label: "wedding" }],
});
assert.deepStrictEqual(rows.map((r) => r.label), ["Craft", "Quantity", "Size", "Budget", "Needed by", "Use"]);
assert.ok(rows.every((r) => !r.missing));
assert.strictEqual(rows[3].value, "₹1,500 per piece");
const sparse = Story.understoodRows({ craft: { label: "Sikki craft" }, budget: { value: 30000, currency: "INR", basis: "unknown" } });
assert.ok(sparse.find((r) => r.label === "Quantity").missing, "a missing field is flagged, never invented");
assert.ok(sparse.find((r) => r.label === "Budget").value.includes("per piece or in total"), "an unanswered budget basis says so");

assert.deepStrictEqual(Story.deliveryLine({ delivery: { status: "fits", slack_days: 24, need_label: "15 January 2027" } }),
  { kind: "fits", text: "Meets your deadline (15 January 2027), 24 days to spare" });
assert.strictEqual(Story.deliveryLine({ delivery: { status: "late", late_days: 1, need_label: "1 Jan" } }).text, "Misses your deadline (1 Jan) by 1 day");
assert.strictEqual(Story.deliveryLine(null).kind, "unknown");

assert.strictEqual(Story.inboxStatus({ status: "sent" }, false), "new");
assert.strictEqual(Story.inboxStatus({ status: "sent" }, true), "opened");
assert.strictEqual(Story.inboxStatus({ status: "quoted" }, false), "replied");
assert.strictEqual(Story.inboxStatus({ status: "accepted" }, true), "accepted");
assert.strictEqual(Story.inboxStatus({ status: "declined" }, true), "declined");

const states = (stage, opened) => Story.stepperState(stage, opened).map((s) => s.state).join(",");
assert.strictEqual(states("choose", false), "current,todo,todo,todo,todo");
assert.strictEqual(states("write", false), "done,current,todo,todo,todo");
assert.strictEqual(states("sent", false), "done,done,current,todo,todo");
assert.strictEqual(states("sent", true), "done,done,done,current,todo");
assert.strictEqual(states("replied", true), "done,done,done,done,done");

const tl = Story.timelineSteps({ artisanName: "Meera", sent: true, opened: false, replied: false });
assert.deepStrictEqual(tl.map((s) => s.state), ["done", "current", "todo"]);
assert.ok(/Waiting for Meera to open it/.test(tl[1].text));
const tl2 = Story.timelineSteps({ artisanName: "Meera", sent: true, opened: true, replied: true });
assert.ok(/demo signal/.test(tl2[1].text), "the 'opened' step is labelled as a demo signal, not a delivery receipt");
assert.ok(!/deliver/i.test(JSON.stringify(tl) + JSON.stringify(tl2)), "nothing claims the message was 'delivered' to a person");

// demo state round trip (memory fallback in Node)
assert.strictEqual(Story.loadStory(), null);
Story.saveStory({ artisanId: "sample-01", briefId: 3, threadId: 7, requestText: "x", sentAt: "2026-12-12T00:00:00Z" });
assert.strictEqual(Story.loadStory().threadId, 7);
assert.strictEqual(Story.isOpened(7), false);
Story.markOpened(7);
assert.strictEqual(Story.isOpened(7), true);
assert.strictEqual(Story.isOpened(8), false);
Story.clearStory();
assert.strictEqual(Story.loadStory(), null);
assert.strictEqual(Story.isOpened(7), false);

// ---- the pages: honest labels, no markup written from data, no inline handlers --------------------------------------------
assert.ok(/SAMPLE DATA/.test(html.buyer) && /fictional/.test(html.buyer), "the buyer view says SAMPLE DATA and fictional");
assert.ok(/Meera, Lipika, Rekha and Anju/.test(html.buyer) && /illustrations/.test(html.buyer), "the banner names all four and says the pictures are illustrations");
assert.ok(/role="note"/.test(html.buyer) && /role="note"/.test(html.inbox), "a visible sample-data note on both pages");
assert.ok(/data-role="buyer"/.test(html.buyer) && /data-role="artisan"/.test(html.inbox), "each page declares its role");
assert.ok(/Open artisan inbox/.test(html.buyer), "an obvious 'Open artisan inbox' action");
for (const [name, text] of Object.entries(html)) {
  assert.ok(!/\son(?:click|load|error|submit|change|input)\s*=/i.test(text), `${name}.html has no inline event handlers`);
  assert.ok(/<html lang="/.test(text) && /class="story-skip"/.test(text) && /viewport-fit=cover/.test(text), `${name}.html has lang, skip link and viewport`);
  assert.ok(/<meta name="referrer" content="no-referrer"/.test(text), `${name}.html sends no referrer`);
}
for (const [name, text] of Object.entries(js)) {
  assert.ok(!/\.(innerHTML|outerHTML)\s*[+]?=|insertAdjacentHTML|document\.write/.test(text), `${name}.js never writes markup`);
  assert.ok(!/\beval\(|new Function\(/.test(text), `${name}.js uses no eval`);
  assert.ok(!/postMessage\([^)]*["']\*["']\)/.test(text), `${name}.js never posts to "*"`);
}
assert.ok(/event\.origin !== window\.location\.origin/.test(js.inbox) && /event\.source !== state\.frame\.contentWindow/.test(js.inbox),
  "the inbox only trusts our own origin and our own reply frame");
assert.ok(/thread_quote/.test(js.inbox), "the inbox listens for the product desk's thread_quote message");
assert.ok(js.inbox.indexOf('d.type === "stop_speech"') > js.inbox.indexOf("event.source !== state.frame.contentWindow"),
  "the inbox goes quiet when the reply desk's mic is tapped, and only for its own reply frame (the origin and frame checks come first)");

// every element id a script looks up exists in its page
for (const [name, script, page] of [["buyer", js.buyer, html.buyer], ["inbox", js.inbox, html.inbox]]) {
  const used = new Set([...script.matchAll(/\$\("([A-Za-z][\w-]*)"\)/g)].map((m) => m[1]));
  const have = new Set([...page.matchAll(/\bid="([^"]+)"/g)].map((m) => m[1]));
  assert.ok(used.size > 10, `${name}.js looks up elements`);
  for (const id of used) assert.ok(have.has(id), `${name}.js uses #${id} but ${name}.html has no such element`);
}

// ---- no invented endpoints: every /api path the new scripts use is documented in FEATURES.md ------------------------------
const norm = (p) => p.replace(/\$\{[^}]*\}/g, "{}").replace(/\{[^}]*\}/g, "{}").replace(/\?.*$/, "");
const documented = new Set([...features.matchAll(/`(?:GET|POST|PUT|DELETE) (\/api\/[^`\s]*)`/g)].map((m) => norm(m[1])));
const used = new Set();
for (const text of [js.buyer, js.inbox, js.common]) {
  for (const m of text.matchAll(/["'`](\/api\/[^"'`]*)["'`]/g)) used.add(norm(m[1]));
}
assert.ok(used.size >= 8, `the pages call the existing API (${[...used].join(", ")})`);
for (const p of used) assert.ok(documented.has(p), `the frontend calls ${p}, which is not a documented route`);
for (const needed of ["/api/brief", "/api/briefs/{}/send", "/api/briefs/{}/threads", "/api/threads/{}", "/api/translate-buyer", "/api/tts", "/api/match", "/api/briefs/{}/resolve-choice", "/api/threads/{}/ask-buyer", "/api/threads/{}/question"]) {
  assert.ok(used.has(needed), `the story reuses ${needed}`);
}
assert.ok(!/\/quote["'`]/.test(js.buyer + js.inbox), "neither page posts a quote itself: only the existing desk can, after its confirm gate");
assert.ok(/\/app\?thread=/.test(js.common) && /deskUrl\(state\.thread\.id, true\)/.test(js.inbox), "the reply box is the existing artisan desk, embedded");

// ---- "Ask the buyer": the reader's English question is typed in for the artisan, and reaches the buyer ------------------
// the request is read aloud by itself only the FIRST time it is opened (Back, a reload or a returning visit stay quiet), and leaving the page silences it
const openRequestBody = js.inbox.slice(js.inbox.indexOf("function openRequest()"), js.inbox.indexOf("async function loadSummary"));
assert.ok(openRequestBody.indexOf("S.isOpened(") > -1 && openRequestBody.indexOf("S.isOpened(") < openRequestBody.indexOf("S.markOpened("),
  "openRequest asks whether the request was already opened BEFORE it marks it opened");
assert.ok(/loadSummary\(\{ autoSpeak: firstOpen \}\)/.test(openRequestBody) && !/autoSpeak: true/.test(openRequestBody), "only a first opening reads aloud by itself");
assert.ok(/addEventListener\("pagehide", stopSpeaking\)/.test(js.inbox), "leaving the page stops the voice");
assert.ok(/autoSpeak && state\.summary && state\.summary\.text && !document\.hidden/.test(js.inbox), "a hidden page never starts talking");
assert.ok(/clarify_question_en/.test(js.inbox) && /\$\("askText"\)\.value = question/.test(js.inbox), "the inbox types the reader's clarifying question into the box");
assert.ok(/\/ask-buyer`/.test(js.inbox), "the inbox sends it through the ask-buyer route");
assert.ok(/kind === "artisan_question"/.test(js.inbox) && /kind === "artisan_question"/.test(js.buyer), "both sides read the artisan's question by its own kind");
assert.ok(/counterForm\(name, `Your answer to \$\{name\}`/.test(js.buyer), "the buyer can answer while still waiting for a quote");
for (const id of ["askBox", "askText", "askSendBtn", "askCopyBtn", "askStatus", "askedList", "askEditor"]) assert.ok(html.inbox.includes(`id="${id}"`), `inbox.html has #${id}`);
assert.ok(html.buyer.includes('id="sentAsks"'), "buyer.html has a place for the artisan's questions");
for (const key of ["askTitle", "askHint", "askSend", "askCopy", "askCopied", "askSent", "askError", "askedLabel"]) {
  for (const l of langs) assert.ok(Story.INBOX_I18N[l][key], `${l}.${key} exists`);
}

// ---- the one-screen demo (static/two-sided-demo.*): both roles side by side, joined by same-origin messages -------------
const demo = { html: read("static", "two-sided-demo.html"), js: read("static", "two-sided-demo.js"), css: read("static", "two-sided-demo.css") };
assert.ok(!/\son(?:click|load|error|submit|change|input)\s*=/i.test(demo.html), "two-sided-demo.html has no inline event handlers");
assert.ok(/<meta name="referrer" content="no-referrer"/.test(demo.html) && /<html lang="/.test(demo.html) && /viewport-fit=cover/.test(demo.html));
assert.ok(/rel="icon"/.test(demo.html), "the demo page has an icon, so the console shows no 404");
assert.ok(/id="buyerFrame"/.test(demo.html) && /id="artisanFrame"/.test(demo.html), "a buyer pane and an artisan pane");
assert.ok(/SAMPLE/.test(demo.html) && /No real artisan is contacted/.test(demo.html), "the demo page says it is a sample and that no real artisan is contacted");
assert.ok(!/\.(innerHTML|outerHTML)\s*[+]?=|insertAdjacentHTML|document\.write|\beval\(/.test(demo.js), "two-sided-demo.js never writes markup");
assert.ok(!/postMessage\([^)]*["']\*["']\)/.test(demo.js), "the host never posts to *");
assert.ok(/event\.origin !== window\.location\.origin \|\| event\.source !== buyer\.contentWindow/.test(demo.js),
  "the host only trusts our own origin AND the buyer frame it created");
assert.ok(/demo_request_ready/.test(demo.js) && /demo_reset/.test(demo.js), "the host handles exactly the two demo messages");
assert.ok(/Number\.isInteger\(threadId\)/.test(demo.js) && /Number\.isInteger\(briefId\)/.test(demo.js), "the host validates the ids before building a URL from them");
assert.ok(/["'`]\/static\/inbox\.html\?pane=1/.test(demo.js) && /["'`]\/static\/buyer\.html\?pane=1/.test(demo.js), "the panes only ever load our own two pages");
assert.ok(!/https?:\/\//.test(demo.js + demo.html), "the demo page loads nothing from another origin");
// the panes announce themselves to the host with our own origin as the target
assert.ok(/window\.parent\.postMessage\(\{[\s\S]*?\}, window\.location\.origin\)/.test(js.buyer), "the buyer pane posts to the host with our own origin as the target");
assert.ok(/new URLSearchParams\(window\.location\.search\)\.get\("pane"\) === "1"/.test(js.buyer + js.inbox), "both pages know the pane mode");
assert.ok(/\/api\/threads\/\$\{state\.thread\.id\}\/question/.test(js.buyer), "the buyer's follow-up uses the existing question route");
assert.ok(/buyer_message/.test(js.inbox) && /window\.location\.origin\);/.test(js.inbox), "a follow-up reaches the desk as a same-origin buyer_message");

// ---- the shell: one cache version everywhere, and the new files are precached ------------------------------------------
const version = /vyapar-voice-shell-v(\d+)/.exec(sw)[1];
for (const [name, text] of [...Object.entries(html), ["two-sided-demo", demo.html]]) {
  const versions = new Set([...text.matchAll(/\?v=(\d+)/g)].map((m) => m[1]));
  assert.ok(versions.size === 1 && versions.has(version), `${name}.html uses cache version v${version} (found ${[...versions]})`);
}
for (const m of sw.matchAll(/\?v=(\d+)/g)) assert.strictEqual(m[1], version, "every asset in the precache list moves with the cache name");
for (const f of ["/static/buyer.html", "/static/inbox.html", "/static/buyer.js", "/static/inbox.js", "/static/story_common.js", "/static/story.css",
  "/static/two-sided-demo.html", "/static/two-sided-demo.js", "/static/two-sided-demo.css"]) {
  assert.ok(sw.includes(`"${f}`), `sw.js precaches ${f}`);
}

// ---- the story page points "Use the product" at the one-screen demo, and the product desk is still linked ----------------
const landing = read("static", "landing.html");
assert.ok(/data-buyer href="\/static\/two-sided-demo\.html\?new=1">Use the product/.test(landing), "the landing's main button opens the one-screen demo");
assert.ok(/data-product href="\/app"/.test(landing), "the artisan app is still linked");

// ---- the artisan app outside thread mode keeps its own wording (the thread-mode relabelling is done in code, per request) ----
const index = read("static", "index.html");
assert.ok(/Submit &amp; Draft Quote/.test(index) && /id="typeInput"/.test(index) && /e\.g\. 'We can do 50 pieces at \$15 each/.test(index), "the main desk keeps its button text and example placeholder");
const app = read("static", "app.js");
assert.ok(/Create quote from text/.test(app) && /classList\.add\("thread-mode"\)/.test(app), "the thread-mode relabelling happens only in thread mode");

// ---- buyer & inbox views follow chosen language cleanly (including Kannada) ----------------------------------------------
assert.ok(html.buyer.includes('id="buyerLangSwitch"'), "buyer view has a language switcher");
assert.ok(/PROFILE_L10N/.test(js.buyer) && /kn:/.test(js.buyer), "buyer view localizes sample artisan cards into primary languages + Kannada");
assert.deepStrictEqual(Object.keys(Story.INBOX_I18N.kn).sort(), enKeys, "kn inbox pack has all required keys");

console.log("test_story.js: all buyer view, artisan inbox and shared-module assertions passed");
