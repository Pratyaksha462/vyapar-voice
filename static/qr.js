/* qr.js: a small, dependency-free QR code encoder (byte mode, error correction level L, versions 1 to 40).
 *
 *   QR.encode("some text")            -> { version, size, modules }   modules[y][x] === true for a dark module
 *   QR.svgElement(document, matrix)    -> an <svg> element (DOM nodes only, nothing is parsed as HTML)
 *
 * Written for the share link on /sourcing. The algorithm follows the QR Code Model 2 standard (ISO/IEC 18004):
 * data codewords, Reed-Solomon error correction over GF(256) with polynomial 0x11D, block interleaving, function
 * patterns, the 8 masks scored with the four standard penalty rules, BCH-protected format and version bits.
 * tests/test_qr.js checks the Reed-Solomon output against a published example and the structure of the matrix;
 * it was also decoded with an independent decoder when it was written.
 */
(function (root) {
  "use strict";

  // Error-correction codewords per block, and number of blocks, for level L (index = version).
  const ECC_PER_BLOCK = [-1, 7, 10, 15, 20, 26, 18, 20, 24, 30, 18, 20, 24, 26, 30, 22, 24, 28, 30, 28, 28, 28, 28, 30, 30, 26, 28, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30];
  const NUM_BLOCKS = [-1, 1, 1, 1, 1, 1, 2, 2, 2, 2, 4, 4, 4, 4, 4, 6, 6, 6, 6, 7, 8, 8, 9, 9, 10, 12, 12, 12, 13, 14, 15, 16, 17, 18, 19, 19, 20, 21, 22, 24, 25];
  const FORMAT_BITS_L = 1; // level L is "01"

  function bit(value, i) { return ((value >>> i) & 1) !== 0; }

  function appendBits(value, length, out) {
    for (let i = length - 1; i >= 0; i -= 1) out.push((value >>> i) & 1);
  }

  function numRawDataModules(ver) {
    let result = (16 * ver + 128) * ver + 64;
    if (ver >= 2) {
      const numAlign = Math.floor(ver / 7) + 2;
      result -= (25 * numAlign - 10) * numAlign - 55;
      if (ver >= 7) result -= 36;
    }
    return result;
  }

  function numDataCodewords(ver) {
    return Math.floor(numRawDataModules(ver) / 8) - ECC_PER_BLOCK[ver] * NUM_BLOCKS[ver];
  }

  // ---- Reed-Solomon over GF(256) (modulus 0x11D) ----
  function gfMultiply(x, y) {
    let z = 0;
    for (let i = 7; i >= 0; i -= 1) {
      z = (z << 1) ^ ((z >>> 7) * 0x11D);
      z ^= ((y >>> i) & 1) * x;
    }
    return z;
  }

  function rsDivisor(degree) {
    const result = new Array(degree).fill(0);
    result[degree - 1] = 1;
    let rootValue = 1;
    for (let i = 0; i < degree; i += 1) {
      for (let j = 0; j < result.length; j += 1) {
        result[j] = gfMultiply(result[j], rootValue);
        if (j + 1 < result.length) result[j] ^= result[j + 1];
      }
      rootValue = gfMultiply(rootValue, 0x02);
    }
    return result;
  }

  function rsRemainder(data, divisor) {
    const result = divisor.map(() => 0);
    data.forEach((b) => {
      const factor = b ^ result.shift();
      result.push(0);
      divisor.forEach((coef, i) => { result[i] ^= gfMultiply(coef, factor); });
    });
    return result;
  }

  // ---- text to codewords ----
  function utf8Bytes(text) {
    if (typeof TextEncoder !== "undefined") return Array.from(new TextEncoder().encode(text));
    const out = [];
    const encoded = unescape(encodeURIComponent(text));
    for (let i = 0; i < encoded.length; i += 1) out.push(encoded.charCodeAt(i));
    return out;
  }

  function dataCodewords(bytes, ver) {
    const bits = [];
    appendBits(0x4, 4, bits);                                  // byte mode
    appendBits(bytes.length, ver <= 9 ? 8 : 16, bits);         // character count
    bytes.forEach((b) => appendBits(b, 8, bits));
    const capacityBits = numDataCodewords(ver) * 8;
    appendBits(0, Math.min(4, capacityBits - bits.length), bits);  // terminator
    appendBits(0, (8 - (bits.length % 8)) % 8, bits);              // byte boundary
    for (let pad = 0xEC; bits.length < capacityBits; pad ^= 0xEC ^ 0x11) appendBits(pad, 8, bits);
    const out = new Array(bits.length / 8).fill(0);
    bits.forEach((b, i) => { out[i >>> 3] |= b << (7 - (i & 7)); });
    return out;
  }

  function addEccAndInterleave(data, ver) {
    const numBlocks = NUM_BLOCKS[ver];
    const blockEccLen = ECC_PER_BLOCK[ver];
    const rawCodewords = Math.floor(numRawDataModules(ver) / 8);
    const numShortBlocks = numBlocks - (rawCodewords % numBlocks);
    const shortBlockLen = Math.floor(rawCodewords / numBlocks);
    const blocks = [];
    const divisor = rsDivisor(blockEccLen);
    for (let i = 0, k = 0; i < numBlocks; i += 1) {
      const dat = data.slice(k, k + shortBlockLen - blockEccLen + (i < numShortBlocks ? 0 : 1));
      k += dat.length;
      const ecc = rsRemainder(dat, divisor);
      if (i < numShortBlocks) dat.push(0);
      blocks.push(dat.concat(ecc));
    }
    const result = [];
    for (let i = 0; i < blocks[0].length; i += 1) {
      blocks.forEach((block, j) => {
        if (i !== shortBlockLen - blockEccLen || j >= numShortBlocks) result.push(block[i]);
      });
    }
    return result;
  }

  // ---- the matrix ----
  function alignmentPositions(ver) {
    if (ver === 1) return [];
    const numAlign = Math.floor(ver / 7) + 2;
    const step = ver === 32 ? 26 : Math.ceil((ver * 4 + 4) / (numAlign * 2 - 2)) * 2;
    const result = [6];
    for (let pos = ver * 4 + 10; result.length < numAlign; pos -= step) result.splice(1, 0, pos);
    return result;
  }

  function buildMatrix(codewords, ver) {
    const size = ver * 4 + 17;
    const modules = Array.from({ length: size }, () => new Array(size).fill(false));
    const isFunction = Array.from({ length: size }, () => new Array(size).fill(false));
    const setFunction = (x, y, dark) => { modules[y][x] = dark; isFunction[y][x] = true; };

    const drawFinder = (cx, cy) => {
      for (let dy = -4; dy <= 4; dy += 1) {
        for (let dx = -4; dx <= 4; dx += 1) {
          const dist = Math.max(Math.abs(dx), Math.abs(dy));
          const x = cx + dx;
          const y = cy + dy;
          if (x >= 0 && x < size && y >= 0 && y < size) setFunction(x, y, dist !== 2 && dist !== 4);
        }
      }
    };
    const drawAlignment = (cx, cy) => {
      for (let dy = -2; dy <= 2; dy += 1) {
        for (let dx = -2; dx <= 2; dx += 1) setFunction(cx + dx, cy + dy, Math.max(Math.abs(dx), Math.abs(dy)) !== 1);
      }
    };
    const drawFormat = (mask) => {
      const data = (FORMAT_BITS_L << 3) | mask;
      let rem = data;
      for (let i = 0; i < 10; i += 1) rem = (rem << 1) ^ ((rem >>> 9) * 0x537);
      const bits = ((data << 10) | rem) ^ 0x5412;
      for (let i = 0; i <= 5; i += 1) setFunction(8, i, bit(bits, i));
      setFunction(8, 7, bit(bits, 6));
      setFunction(8, 8, bit(bits, 7));
      setFunction(7, 8, bit(bits, 8));
      for (let i = 9; i < 15; i += 1) setFunction(14 - i, 8, bit(bits, i));
      for (let i = 0; i < 8; i += 1) setFunction(size - 1 - i, 8, bit(bits, i));
      for (let i = 8; i < 15; i += 1) setFunction(8, size - 15 + i, bit(bits, i));
      setFunction(8, size - 8, true); // the always-dark module
    };
    const drawVersion = () => {
      if (ver < 7) return;
      let rem = ver;
      for (let i = 0; i < 12; i += 1) rem = (rem << 1) ^ ((rem >>> 11) * 0x1F25);
      const bits = (ver << 12) | rem;
      for (let i = 0; i < 18; i += 1) {
        const a = size - 11 + (i % 3);
        const b = Math.floor(i / 3);
        setFunction(a, b, bit(bits, i));
        setFunction(b, a, bit(bits, i));
      }
    };

    for (let i = 0; i < size; i += 1) { setFunction(6, i, i % 2 === 0); setFunction(i, 6, i % 2 === 0); }
    drawFinder(3, 3); drawFinder(size - 4, 3); drawFinder(3, size - 4);
    const align = alignmentPositions(ver);
    align.forEach((ax, i) => align.forEach((ay, j) => {
      const corner = (i === 0 && j === 0) || (i === 0 && j === align.length - 1) || (i === align.length - 1 && j === 0);
      if (!corner) drawAlignment(ax, ay);
    }));
    drawFormat(0); // reserve the format area; rewritten once the mask is chosen
    drawVersion();

    let i = 0;
    for (let right = size - 1; right >= 1; right -= 2) {
      if (right === 6) right = 5;
      for (let vert = 0; vert < size; vert += 1) {
        for (let j = 0; j < 2; j += 1) {
          const x = right - j;
          const upward = ((right + 1) & 2) === 0;
          const y = upward ? size - 1 - vert : vert;
          if (!isFunction[y][x] && i < codewords.length * 8) {
            modules[y][x] = bit(codewords[i >>> 3], 7 - (i & 7));
            i += 1;
          }
        }
      }
    }

    const MASKS = [
      (x, y) => (x + y) % 2 === 0,
      (x, y) => y % 2 === 0,
      (x, y) => x % 3 === 0,
      (x, y) => (x + y) % 3 === 0,
      (x, y) => (Math.floor(x / 3) + Math.floor(y / 2)) % 2 === 0,
      (x, y) => ((x * y) % 2) + ((x * y) % 3) === 0,
      (x, y) => (((x * y) % 2) + ((x * y) % 3)) % 2 === 0,
      (x, y) => (((x + y) % 2) + ((x * y) % 3)) % 2 === 0,
    ];
    const applyMask = (mask) => {
      for (let y = 0; y < size; y += 1) {
        for (let x = 0; x < size; x += 1) if (!isFunction[y][x] && MASKS[mask](x, y)) modules[y][x] = !modules[y][x];
      }
    };

    let bestMask = 0;
    let bestPenalty = Infinity;
    for (let mask = 0; mask < 8; mask += 1) {
      applyMask(mask);
      drawFormat(mask);
      const penalty = penaltyScore(modules, size);
      if (penalty < bestPenalty) { bestPenalty = penalty; bestMask = mask; }
      applyMask(mask); // XOR again: undo
    }
    applyMask(bestMask);
    drawFormat(bestMask);
    return { size, modules, mask: bestMask };
  }

  // The four standard penalty rules (ISO/IEC 18004, 7.8.3). Used only to pick the most readable mask.
  function penaltyScore(modules, size) {
    let score = 0;
    const lines = [];
    for (let y = 0; y < size; y += 1) lines.push(modules[y].map((d) => (d ? "1" : "0")).join(""));
    for (let x = 0; x < size; x += 1) lines.push(modules.map((row) => (row[x] ? "1" : "0")).join(""));
    lines.forEach((line) => {
      let run = 1;
      for (let i = 1; i <= line.length; i += 1) {
        if (i < line.length && line[i] === line[i - 1]) { run += 1; continue; }
        if (run >= 5) score += 3 + (run - 5);
        run = 1;
      }
      ["10111010000", "00001011101"].forEach((pattern) => {
        for (let at = line.indexOf(pattern); at !== -1; at = line.indexOf(pattern, at + 1)) score += 40;
      });
    });
    for (let y = 0; y < size - 1; y += 1) {
      for (let x = 0; x < size - 1; x += 1) {
        const c = modules[y][x];
        if (c === modules[y][x + 1] && c === modules[y + 1][x] && c === modules[y + 1][x + 1]) score += 3;
      }
    }
    let dark = 0;
    modules.forEach((row) => row.forEach((d) => { if (d) dark += 1; }));
    const total = size * size;
    score += (Math.ceil(Math.abs(dark * 20 - total * 10) / total) - 1) * 10;
    return score;
  }

  function encode(text) {
    const bytes = utf8Bytes(String(text));
    let ver = 1;
    while (ver <= 40) {
      const bitsNeeded = 4 + (ver <= 9 ? 8 : 16) + bytes.length * 8;
      if (bitsNeeded <= numDataCodewords(ver) * 8) break;
      ver += 1;
    }
    if (ver > 40) throw new RangeError("text is too long for a QR code");
    const codewords = addEccAndInterleave(dataCodewords(bytes, ver), ver);
    const built = buildMatrix(codewords, ver);
    return { version: ver, size: built.size, mask: built.mask, modules: built.modules };
  }

  const SVG_NS = "http://www.w3.org/2000/svg";

  // The dark modules as one SVG path, with the 4-module quiet zone the standard asks for.
  function pathData(matrix, border) {
    const b = border === undefined ? 4 : border;
    const parts = [];
    matrix.modules.forEach((row, y) => row.forEach((dark, x) => {
      if (dark) parts.push(`M${x + b},${y + b}h1v1h-1z`);
    }));
    return parts.join("");
  }

  function svgElement(doc, matrix, options) {
    const opts = options || {};
    const border = opts.border === undefined ? 4 : opts.border;
    const dim = matrix.size + border * 2;
    const svg = doc.createElementNS(SVG_NS, "svg");
    svg.setAttribute("xmlns", SVG_NS);
    svg.setAttribute("viewBox", `0 0 ${dim} ${dim}`);
    svg.setAttribute("width", String(opts.pixels || 200));
    svg.setAttribute("height", String(opts.pixels || 200));
    svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", opts.label || "QR code");
    svg.setAttribute("shape-rendering", "crispEdges");
    const bg = doc.createElementNS(SVG_NS, "rect");
    bg.setAttribute("width", String(dim));
    bg.setAttribute("height", String(dim));
    bg.setAttribute("fill", "#ffffff");
    const path = doc.createElementNS(SVG_NS, "path");
    path.setAttribute("d", pathData(matrix, border));
    path.setAttribute("fill", "#000000");
    svg.appendChild(bg);
    svg.appendChild(path);
    return svg;
  }

  const api = {
    encode,
    pathData,
    svgElement,
    _internals: { numDataCodewords, numRawDataModules, rsDivisor, rsRemainder, gfMultiply, alignmentPositions, dataCodewords, addEccAndInterleave, penaltyScore },
  };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.QR = api;
})(typeof self !== "undefined" ? self : this);
