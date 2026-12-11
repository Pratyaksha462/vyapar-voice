"use strict";
// Tests for static/qr.js, the dependency-free QR encoder used for the share link on /sourcing.
// The golden hashes below were produced by this encoder and then DECODED with OpenCV's independent QR decoder
// (every string came back byte for byte), so they pin down a code that really scans.
const assert = require("assert");
const crypto = require("crypto");
const QR = require("../static/qr.js");
const { rsDivisor, rsRemainder, gfMultiply, numDataCodewords, alignmentPositions } = QR._internals;

const sha = (matrix) => crypto.createHash("sha256").update(matrix.modules.map((r) => r.map((d) => (d ? "1" : "0")).join("")).join("\n")).digest("hex");
const bits = (matrix, coords) => coords.reduce((acc, [x, y], i) => acc | ((matrix.modules[y][x] ? 1 : 0) << i), 0);

// ---- Reed-Solomon: the worked example of the QR standard literature (version 1-M "HELLO WORLD") ----
assert.deepStrictEqual(
  rsRemainder([32, 91, 11, 120, 209, 114, 220, 77, 67, 64, 236, 17, 236, 17, 236, 17], rsDivisor(10)),
  [196, 35, 39, 119, 235, 215, 231, 226, 93, 23],
  "Reed-Solomon remainder must match the published example"
);
assert.strictEqual(gfMultiply(0x80, 0x02), 0x1d, "x^8 reduces by 0x11D");
for (const [a, b] of [[3, 7], [0x57, 0x83], [200, 99], [255, 255]]) {
  assert.strictEqual(gfMultiply(a, b), gfMultiply(b, a), "GF(256) multiplication commutes");
  assert.strictEqual(gfMultiply(a, 1), a, "1 is the identity");
  assert.strictEqual(gfMultiply(a, 0), 0, "0 annihilates");
}
assert.deepStrictEqual(alignmentPositions(1), []);
assert.deepStrictEqual(alignmentPositions(2), [6, 18]);
assert.deepStrictEqual(alignmentPositions(7), [6, 22, 38]);
assert.deepStrictEqual(alignmentPositions(32), [6, 34, 60, 86, 112, 138]);

// ---- capacity: the smallest version that fits, level L, byte mode ----
const versionFor = (n) => QR.encode("a".repeat(n)).version;
for (const [length, version] of [[1, 1], [17, 1], [18, 2], [32, 2], [33, 3], [53, 3], [54, 4], [154, 7], [155, 8], [230, 9], [231, 10], [271, 10], [272, 11]]) {
  assert.strictEqual(versionFor(length), version, `${length} bytes need version ${version}`);
}
assert.strictEqual(numDataCodewords(1), 19);
assert.strictEqual(numDataCodewords(40), 2956);
assert.throws(() => QR.encode("a".repeat(3000)), RangeError, "more than version 40 can hold");

// ---- structure of the matrix ----
function checkStructure(text) {
  const m = QR.encode(text);
  const n = m.size;
  assert.strictEqual(n, m.version * 4 + 17);
  assert.strictEqual(m.modules.length, n);
  m.modules.forEach((row) => assert.strictEqual(row.length, n));
  // three finder patterns: 7x7 ring, 3x3 core, white separator
  for (const [ox, oy] of [[0, 0], [n - 7, 0], [0, n - 7]]) {
    for (let y = 0; y < 7; y += 1) {
      for (let x = 0; x < 7; x += 1) {
        const ring = Math.max(Math.abs(x - 3), Math.abs(y - 3));
        assert.strictEqual(m.modules[oy + y][ox + x], ring !== 2, `finder at ${ox},${oy} module ${x},${y}`);
      }
    }
  }
  for (let i = 8; i < n - 8; i += 1) {
    assert.strictEqual(m.modules[6][i], i % 2 === 0, "horizontal timing pattern");
    assert.strictEqual(m.modules[i][6], i % 2 === 0, "vertical timing pattern");
  }
  assert.strictEqual(m.modules[n - 8][8], true, "the always-dark module");
  // format information: two identical 15-bit copies, BCH-valid, level L, and carrying the mask that was used
  const copy1Coords = [[8, 0], [8, 1], [8, 2], [8, 3], [8, 4], [8, 5], [8, 7], [8, 8], [7, 8], [5, 8], [4, 8], [3, 8], [2, 8], [1, 8], [0, 8]];
  const copy2Coords = [];
  for (let i = 0; i < 8; i += 1) copy2Coords.push([n - 1 - i, 8]);
  for (let i = 8; i < 15; i += 1) copy2Coords.push([8, n - 15 + i]);
  const copy1 = bits(m, copy1Coords);
  assert.strictEqual(copy1, bits(m, copy2Coords), "both format copies are identical");
  const word = copy1 ^ 0x5412;                       // undo the standard's XOR mask
  const five = word >>> 10;                          // level (2 bits) and mask (3 bits)
  let remainder = five;
  for (let i = 0; i < 10; i += 1) remainder = (remainder << 1) ^ ((remainder >>> 9) * 0x537);
  assert.strictEqual(word, (five << 10) | remainder, "format information BCH check");
  assert.strictEqual(five >>> 3, 1, "error correction level L");
  assert.strictEqual(five & 7, m.mask, "format bits carry the mask that was applied");
  // version information (version 7 and up): two BCH-valid copies carrying the version
  if (m.version >= 7) {
    const a = [];
    const b = [];
    for (let i = 0; i < 18; i += 1) { a.push([n - 11 + (i % 3), Math.floor(i / 3)]); b.push([Math.floor(i / 3), n - 11 + (i % 3)]); }
    const v1 = bits(m, a);
    assert.strictEqual(v1, bits(m, b), "both version copies are identical");
    assert.strictEqual(v1 >>> 12, m.version, "version information carries the version");
    let r = v1 >>> 12;
    for (let i = 0; i < 12; i += 1) r = (r << 1) ^ ((r >>> 11) * 0x1f25);
    assert.strictEqual(v1 & 0xfff, r, "version information BCH check");
  }
  return m;
}
["HELLO", "https://vyapar-voice.onrender.com/?thread=12&share=AQAAAAwauR3kAAAAAQ.k3Jx9oQfYw7sT1uZpL2mNA", "मुझे 20 मधुबनी पेंटिंग", "C".repeat(154), "D".repeat(300)].forEach(checkStructure);

// ---- determinism and golden matrices (decoded with an independent decoder when they were made) ----
assert.deepStrictEqual(QR.encode("HELLO").modules, QR.encode("HELLO").modules, "same text, same code");
assert.notDeepStrictEqual(QR.encode("HELLO").modules, QR.encode("HELLP").modules);
const golden = {
  "HELLO": [1, "eea957f1f35505469c36db756d585873cce95b7b13c387f5fcac468dfa9e40d7"],
  "https://vyapar-voice.onrender.com/?thread=12&share=AQAAAAwauR3kAAAAAQ.k3Jx9oQfYw7sT1uZpL2mNA": [5, "e3924fd9cfe7dc8cd0b52f3bafdc861675dc3816c0fadd801a3dccc2786ad289"],
  "मुझे 20 मधुबनी पेंटिंग चाहिए ₹30,000 — सारे सैंपल": [6, "1a9058fbe5991459f973048e392d00b793aa0326685b9f68cd4029b883840d68"],
  [`${"C".repeat(154)}`]: [7, "cd751269373e56165f4e8357ed4873e8157cc14faf23828e29551b7a225d745c"],
  [`${"D".repeat(300)}`]: [11, "e8f822ab6f86419c59100f5bfa42f6697e5099af0c6c1cfb2cc8d1d34f9b9c21"],
};
for (const [text, [version, hash]] of Object.entries(golden)) {
  const m = QR.encode(text);
  assert.strictEqual(m.version, version, `version of ${text.slice(0, 20)}`);
  assert.strictEqual(sha(m), hash, `golden matrix for ${text.slice(0, 20)}`);
}
// a real share link is a small code (this is why the token is short)
const real = QR.encode("https://vyapar-voice.onrender.com/?thread=1234&share=AQAABNIAAAAAAAAAAA.AAAAAAAAAAAAAAAAAAAAAA");
assert.ok(real.version <= 6, `a share link must stay a small code, got version ${real.version}`);

// ---- SVG output: DOM nodes only, a quiet zone, one path ----
const made = [];
const fakeDoc = {
  createElementNS(ns, name) {
    const node = { ns, name, attrs: {}, children: [], setAttribute(k, v) { this.attrs[k] = v; }, appendChild(c) { this.children.push(c); } };
    made.push(node);
    return node;
  },
};
const matrix = QR.encode("HELLO");
const svg = QR.svgElement(fakeDoc, matrix, { pixels: 180, label: "share link" });
assert.strictEqual(svg.name, "svg");
assert.strictEqual(svg.ns, "http://www.w3.org/2000/svg");
assert.strictEqual(svg.attrs.viewBox, `0 0 ${matrix.size + 8} ${matrix.size + 8}`, "4-module quiet zone on every side");
assert.strictEqual(svg.attrs.width, "180");
assert.strictEqual(svg.attrs["aria-label"], "share link");
const [bg, path] = svg.children;
assert.strictEqual(bg.attrs.fill, "#ffffff");
assert.strictEqual(path.attrs.fill, "#000000");
const dark = matrix.modules.reduce((sum, row) => sum + row.filter(Boolean).length, 0);
assert.strictEqual((path.attrs.d.match(/M/g) || []).length, dark, "one square per dark module");
assert.ok(path.attrs.d.startsWith("M"));
assert.strictEqual(made.length, 3);

console.log("test_qr.js: all QR encoder assertions passed");
