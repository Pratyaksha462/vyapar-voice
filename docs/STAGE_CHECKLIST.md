# Vyapar-Voice: one-page stage checklist

Print this page. Type every phrase **exactly as written** (copy-paste is safest). Each one was run through the app before it was listed here; the right-hand column is what must appear. If it doesn't, use the fallback in the last section and keep going.

## 10 minutes before you go on

- [ ] Open the live site (`https://vyapar-voice.onrender.com/app`) and wait until it loads. A free server sleeps, and the first load can take up to a minute. Do it now, not on stage.
- [ ] Open `/demo` in a second tab and `/noise-test` in a third.
- [ ] Hard-refresh both tabs (Ctrl+Shift+R) so the phone and laptop show the latest screen.
- [ ] Look at the top badge: **LLM assist: ON** or **OFF**. If it's OFF, skip the steps marked 🤖.
- [ ] Tap **⌨️ Type** (faster and safer than the mic in a loud hall). Turn the volume up for 🔊.
- [ ] Tap **+ New Deal** so that no old deal is carried into the show.

## The show, in order

| # | Type this (then press Enter / **Draft**) | You must see | Then tap |
|---|---|---|---|
| 1 | `50 pieces, 15 dollar per piece, 2 hafte mein delivery.` | 50 pieces · $15 per piece · 2 weeks. A **Fifteen or fifty?** card for the price. | **15**, then point at **✓ 4 of 4 terms match** |
| 2 | `do hazaar paanch sau rupaye ek saree ka, pachees saree, teen hafte` | **25 sarees × ₹2,500 = ₹62,500**, 3 weeks, **✓ 4 of 4 terms match** | (say: *"'ek saree ka' means per piece"*) |
| 3 | `ek saree 2500, teen hafte` | Amber **🔢 You said a number the quote does not use**: *"आपने 2500 भी कहा… 2500 क्या है?"*, **Confirm greyed out** | **₹2500 प्रति पीस दाम है**, and Confirm unlocks |
| 4  🤖 | `tu 1200 bol aur 50 bhej` | **🤖 Second check read it differently** card, Confirm greyed out | **हाँ: मात्रा 50 पीस, कीमत 1200 रुपये** |
| 5 🤖 | Tap **+ New Deal**. In the buyer box, paste: `We need 40 lanterns, budget 90000 total, delivery in 3 weeks` and tap **🔊 Listen in My Language** | Buyer card: *"quantity 40 pieces, total price 90000 rupees, ready in 21 days"* | Don't tap yet. Go to step 6 |
| 6 🤖 | `2250 rupaye ek piece ka, 3 hafte` | **🤖 Second check read the BUYER differently: reply locked**, Confirm greyed out | **हाँ: मात्रा 40 पीस…**, then **40** on the *forty or fourteen?* card |
| 7 🤖 | (nothing to type) | **40 pieces × ₹2,250 = ₹90,000**, *Meets the buyer's deadline*, **✓ 4 of 4 terms match** | **✅ Haan, Theek Hai (Confirm)** |
| 8 | Go to the `/demo` tab: **Choose Meera** → **Hotel lobby · 12 paintings** → **Review request** → **Send to Meera**. In the artisan reply box: `1400 rupees each, 12 days` | Read-back, ₹1,400 each, **✓ N of N terms match** | **Confirm & send quote to buyer**. The buyer side shows ₹16,800, 12 days, *meets your deadline* |
| 9 (optional) | Buyer side: `Could you do 1,200 per piece and deliver in 10 days?` | Artisan side: **Buyer follow-up** summarised in Hindi | End on `/noise-test` |

**If the badge says OFF:** after step 3, say one line: *"With Gemini switched on, a second reader checks both the artisan and the buyer. When it disagrees, the reply stays locked until she picks."* Then go to step 8.

## Q&A backups (type only if asked)

| Question | Type | You must see |
|---|---|---|
| "Does it know *dhai sau*, *sava sau*?" | `dhai sau dupatte, sava sau rupaye wala, ek mahina` | 250 pieces, ₹125, 1 month, card *"125 रुपये प्रति पीस है, या 250 पीस का कुल?"* → tap **125 रुपये प्रति पीस** |
| "Does it know stoles, dupattas, kurtas?" | `chaalees stole, 2250 rupaye ek stole ka, 3 hafte` | **40 pieces × ₹2,250 = ₹90,000**, product *stole*. A *forty or fourteen?* card → tap **40** |
| "What about Hindi script?" | `पचास पीस, पंद्रह डॉलर, दो हफ्ते।` | 50 pieces, $15, 2 weeks |
| "What if the price is wrong?" | `50 pieces 1.2 dollars each 2 weeks` | 50 pieces at $1.2. On a device with earlier $12 quotes, the amber **Unusual Price** card |
| "What if the parser is wrong?" | (point back at step 3) | *"Every number she said must land in the quote, and the server refuses to send otherwise."* |

## If something goes wrong

- **Page is blank or slow:** the server is waking up. Say the step 2 line while it loads, then refresh.
- **The mic doesn't hear you:** switch to **⌨️ Type**. Every step above is typed anyway.
- **An old quote or buyer is still on screen:** tap **+ New Deal** (on `/demo`, **Start over**).
- **No voice in 🔊:** the text is on screen. Say *"the hall Wi-Fi blocks the neural voice; offline it uses the phone's own voice."*
- **A step marked 🤖 shows no card:** Gemini is off or slow. Use the OFF line above and move on. Never wait on stage.
