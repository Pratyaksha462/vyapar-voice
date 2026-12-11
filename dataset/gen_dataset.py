#!/usr/bin/env python3
"""Synthetic negotiation-utterance generator for Vyapar-Voice.

Every example is labelled with the SLOTS an artisan's sentence contains, including
`price_basis` (per_unit | total | unknown) -- the field the first parser lacked.
All Indic templates are SYNTHETIC and need native-speaker review before being trusted.

Usage:  python3 gen_dataset.py --n 1500 --seed 7 --out negotiation_gold.jsonl
"""
import argparse, json, random

HI_NUM = {1:"एक",2:"दो",3:"तीन",4:"चार",5:"पाँच",6:"छह",7:"सात",8:"आठ",9:"नौ",10:"दस",12:"बारह",
          15:"पंद्रह",20:"बीस",30:"तीस",40:"चालीस",50:"पचास",60:"साठ",100:"सौ"}
HI_LAT = {1:"ek",2:"do",3:"teen",4:"chaar",5:"paanch",6:"chhe",7:"saat",8:"aath",9:"nau",10:"das",12:"barah",
          15:"pandrah",20:"bees",30:"tees",40:"chaalis",50:"pachaas",60:"saath",100:"sau"}
PRICE_WORDS_HI = {500:"पाँच सौ",1200:"बारह सौ",2000:"दो हज़ार",5000:"पाँच हज़ार",15000:"पंद्रह हज़ार",40000:"चालीस हज़ार"}
DEVA_DIGITS = str.maketrans("0123456789", "०१२३४५६७८९")

UNITS = {  # script -> (singular, plural, canonical)
 "hi-deva": [("साड़ी","साड़ियां","saree"),("पीस","पीस","piece")],
 "hi-latn": [("saree","sarees","saree"),("piece","pieces","piece")],
 "en":      [("saree","sarees","saree"),("piece","pieces","piece")],
 "mr-deva": [("साडी","साड्या","saree"),("पीस","पीस","piece")],
 "gu-gujr": [("સાડી","સાડીઓ","saree"),("પીસ","પીસ","piece")],
}
TIME = {  # script -> (week_word, day_word)
 "hi-deva":("हफ्ते","दिन"), "hi-latn":("hafte","din"), "en":("weeks","days"),
 "mr-deva":("आठवडे","दिवस"), "gu-gujr":("અઠવાડિયા","દિવસ")}

TEMPLATES = {  # script -> basis -> list of templates ({qty} {price} filled later)
 "hi-deva": {
  "per_unit": ["{qty}, हर पीस {price}", "{qty} का रेट {price} प्रति पीस है", "एक पीस का दाम {price}, {qty}"],
  "total":    ["{qty} का टोटल प्राइस {price}", "{qty} के कुल {price}", "कुल मिलाकर {price} में {qty}"],
  "unknown":  ["{qty} {price}", "{qty} का {price}"]},
 "hi-latn": {
  "per_unit": ["{qty}, har piece {price}", "ek piece ka rate {price}, {qty}", "{qty} per piece {price}"],
  "total":    ["{qty} ka total price {price}", "{qty} ke kul {price}", "total {price} mein {qty}"],
  "unknown":  ["{qty} {price}", "{qty} ka {price}"]},
 "en": {
  "per_unit": ["{qty} at {price} each", "{qty}, {price} per piece"],
  "total":    ["{qty} for a total of {price}", "total price {price} for {qty}"],
  "unknown":  ["{qty} {price}", "{qty} for {price}"]},
 "mr-deva": {
  "per_unit": ["{qty}, प्रत्येकी {price}", "एका पीसचा दर {price}, {qty}"],
  "total":    ["{qty} चे एकूण {price}", "एकूण किंमत {price}, {qty}"],
  "unknown":  ["{qty} {price}"]},
 "gu-gujr": {
  "per_unit": ["{qty}, દરેકનો ભાવ {price}", "એક પીસનો રેટ {price}, {qty}"],
  "total":    ["{qty} નો કુલ ભાવ {price}", "કુલ {price} માં {qty}"],
  "unknown":  ["{qty} {price}"]},
}
FILLERS = {"hi-deva":["अच्छा, ","मतलब ","जी, "],"hi-latn":["achha, ","matlab ","ji, "],
           "en":["okay, ","so, "],"mr-deva":["बरं, ","हो, "],"gu-gujr":["સારું, ","હા, "]}
WEIGHTS = {"hi-deva":0.34,"hi-latn":0.28,"en":0.14,"mr-deva":0.12,"gu-gujr":0.12}
BASIS_W = {"per_unit":0.42,"total":0.38,"unknown":0.20}

def wchoice(rng, d):
    r, acc = rng.random(), 0.0
    for k, w in d.items():
        acc += w
        if r <= acc: return k
    return list(d)[-1]

def fmt_qty(rng, script, n, unit_idx, noise):
    sing, plur, canon = UNITS[script][unit_idx]
    unit = sing if n == 1 else plur
    use_word = (script in ("hi-deva","hi-latn")) and n in HI_NUM and rng.random() < 0.4
    if use_word:
        noise.append("number_words")
        w = HI_NUM[n] if script == "hi-deva" else HI_LAT[n]
        return f"{w} {unit}", canon
    s = str(n)
    if script in ("hi-deva","mr-deva") and rng.random() < 0.1:
        s = s.translate(DEVA_DIGITS); noise.append("native_digits")
    return f"{s} {unit}", canon

def fmt_price(rng, script, value, cur, noise):
    if cur == "USD":
        return rng.choice([f"${value}", f"{value} dollars"] if script != "hi-deva" else [f"${value}", f"{value} डॉलर"])
    forms = [f"₹{value}", f"₹{value:,}", f"{value} rupees" if script not in ("hi-deva","mr-deva","gu-gujr") else f"{value} रुपये"]
    if script == "gu-gujr": forms[2] = f"{value} રૂપિયા"
    if script == "hi-deva" and value in PRICE_WORDS_HI and rng.random() < 0.35:
        noise.append("price_words"); return f"{PRICE_WORDS_HI[value]} रुपये"
    f = rng.choice(forms)
    if "," in f: noise.append("thousand_sep")
    return f

def make(rng, i):
    script = wchoice(rng, WEIGHTS); basis = wchoice(rng, BASIS_W)
    cur = "USD" if rng.random() < 0.12 else "INR"
    n = rng.choice([2,3,4,5,6,8,10,12,15,20,25,30,40,50,60,100,200])
    base = rng.choice([500,800,1200,1500,2000,3500,5000,8000,15000,40000]) if cur=="INR" else rng.choice([8,12,15,20,35,60,120])
    value = base
    noise = []
    qty_s, canon = fmt_qty(rng, script, n, rng.randrange(len(UNITS[script])), noise)
    price_s = fmt_price(rng, script, value, cur, noise)
    text = rng.choice(TEMPLATES[script][basis]).format(qty=qty_s, price=price_s)
    lead = None
    if rng.random() < 0.55:
        k = rng.choice([1,2,3,4,6,10,15,21,30]); wk = rng.random() < 0.5
        lead = k*7 if wk else k
        w, d = TIME[script]
        text += f", {k} {w if wk else d}"
        if script == "hi-deva": text += " में डिलीवरी"
    if rng.random() < 0.25:
        text = rng.choice(FILLERS[script]) + text; noise.append("filler")
    if rng.random() < 0.3:
        text = text[0].upper() + text[1:] + "."; noise.append("flow_formatting")
    exp_total = None if basis == "unknown" else (value if basis == "total" else value * n)
    return {"id": f"syn-{i:05d}", "script": script, "utterance": text,
            "gold": {"unit": canon, "quantity": n, "price_value": value, "currency": cur,
                     "price_basis": basis, "lead_days": lead, "expected_total": exp_total,
                     "expected_action": "ask_basis" if basis == "unknown" else "accept"},
            "noise": noise, "source": "synthetic", "review": "needs_native_review"}

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=1500); ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--out", default="negotiation_gold.jsonl")
    a = ap.parse_args(); rng = random.Random(a.seed)
    rows = [make(rng, i) for i in range(a.n)]
    for k, r in enumerate(rows):  # deterministic split
        r["split"] = "test" if k % 10 == 0 else ("dev" if k % 10 == 1 else "train")
    with open(a.out, "w", encoding="utf-8") as f:
        for r in rows: f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"wrote {len(rows)} rows -> {a.out}")
