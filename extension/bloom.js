/*
 * PassAudit — bộ đọc Bloom filter PAFL (M4) chạy hoàn toàn cục bộ, không phụ thuộc.
 *
 * Cùng đặc tả với core/bloom.py (hash_id = 1):
 *   data = UTF-8(input)
 *   d    = SHA-256(data)
 *   h1   = uint32_be(d[0:4]); h2 = uint32_be(d[4:8]) | 1
 *   idx_i = (h1 + i*h2) mod m_bits, i = 0..k-1
 *   bit idx nằm ở byte idx >> 3, mặt nạ 1 << (idx & 7) (LSB-first).
 *
 * File PAFL v1 (little-endian): header 32 byte
 *   0  magic "PAFL" | 4 version u16 | 6 hash_id u16 | 8 k_hashes u32 |
 *   12 m_bits u64 | 20 n_items u64 | 28 crc32 u32 | 32 payload ceil(m_bits/8)
 *   crc32 = CRC-32 IEEE (0xEDB88320) của header[0:28] nối payload[32:].
 *
 * Dùng trong extension: <script src="bloom.js"></script> rồi
 *   PassAuditBloom.bloomContains(PassAuditBloom.parsePAFL(arrayBuffer), password)
 * hoặc trong Node/TS: const bloom = require("./bloom.js").
 * Đối chiếu bit-đối-bit với Python bằng tests/fixtures/bloom_vectors.json.
 */
(function (root, factory) {
  "use strict";
  if (typeof module === "object" && module.exports) {
    module.exports = factory();
  } else {
    root.PassAuditBloom = factory();
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  const FORMAT_VERSION = 1;
  const HEADER_BYTES = 32;
  const HASH_SHA256_DOUBLE = 1;
  const MAGIC = [0x50, 0x41, 0x46, 0x4c]; // "PAFL"
  const encoder = new TextEncoder();

  // -------------------------------------------------------------------------
  // SHA-256 thuần JS (FIPS 180-4) — đồng bộ, không cần WebCrypto async.
  // -------------------------------------------------------------------------

  const K = new Uint32Array([
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
    0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
    0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
    0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
  ]);

  function rotr(x, n) {
    return (x >>> n) | (x << (32 - n));
  }

  /** SHA-256 của Uint8Array → Uint8Array(32). Hỗ trợ thông điệp dài tùy ý (bội 64 byte). */
  function sha256(message) {
    const len = message.length;
    const paddedLen = Math.ceil((len + 9) / 64) * 64;
    const padded = new Uint8Array(paddedLen);
    padded.set(message);
    padded[len] = 0x80;
    // Độ dài bit (64-bit big-endian): hi = floor(len*8 / 2^32), lo = (len*8) mod 2^32.
    const view = new DataView(padded.buffer);
    view.setUint32(paddedLen - 8, Math.floor(len / 0x20000000), false);
    view.setUint32(paddedLen - 4, (len * 8) >>> 0, false);

    let h0 = 0x6a09e667 | 0;
    let h1 = 0xbb67ae85 | 0;
    let h2 = 0x3c6ef372 | 0;
    let h3 = 0xa54ff53a | 0;
    let h4 = 0x510e527f | 0;
    let h5 = 0x9b05688c | 0;
    let h6 = 0x1f83d9ab | 0;
    let h7 = 0x5be0cd19 | 0;
    const w = new Uint32Array(64);

    for (let off = 0; off < paddedLen; off += 64) {
      for (let i = 0; i < 16; i++) {
        const j = off + i * 4;
        w[i] = (padded[j] << 24) | (padded[j + 1] << 16) | (padded[j + 2] << 8) | padded[j + 3];
      }
      for (let i = 16; i < 64; i++) {
        const x = w[i - 15];
        const y = w[i - 2];
        const s0 = rotr(x, 7) ^ rotr(x, 18) ^ (x >>> 3);
        const s1 = rotr(y, 17) ^ rotr(y, 19) ^ (y >>> 10);
        w[i] = (w[i - 16] + s0 + w[i - 7] + s1) >>> 0;
      }
      let a = h0;
      let b = h1;
      let c = h2;
      let d = h3;
      let e = h4;
      let f = h5;
      let g = h6;
      let h = h7;
      for (let i = 0; i < 64; i++) {
        const S1 = rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25);
        const ch = (e & f) ^ (~e & g);
        const temp1 = (h + S1 + ch + K[i] + w[i]) | 0;
        const S0 = rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22);
        const maj = (a & b) ^ (a & c) ^ (b & c);
        const temp2 = (S0 + maj) | 0;
        h = g;
        g = f;
        f = e;
        e = (d + temp1) | 0;
        d = c;
        c = b;
        b = a;
        a = (temp1 + temp2) | 0;
      }
      h0 = (h0 + a) | 0;
      h1 = (h1 + b) | 0;
      h2 = (h2 + c) | 0;
      h3 = (h3 + d) | 0;
      h4 = (h4 + e) | 0;
      h5 = (h5 + f) | 0;
      h6 = (h6 + g) | 0;
      h7 = (h7 + h) | 0;
    }

    const out = new Uint8Array(32);
    const outView = new DataView(out.buffer);
    outView.setUint32(0, h0 >>> 0, false);
    outView.setUint32(4, h1 >>> 0, false);
    outView.setUint32(8, h2 >>> 0, false);
    outView.setUint32(12, h3 >>> 0, false);
    outView.setUint32(16, h4 >>> 0, false);
    outView.setUint32(20, h5 >>> 0, false);
    outView.setUint32(24, h6 >>> 0, false);
    outView.setUint32(28, h7 >>> 0, false);
    return out;
  }

  function toBytes(input) {
    if (typeof input === "string") return encoder.encode(input);
    if (input instanceof Uint8Array) return input;
    if (input instanceof ArrayBuffer) return new Uint8Array(input);
    if (ArrayBuffer.isView(input)) {
      return new Uint8Array(input.buffer, input.byteOffset, input.byteLength);
    }
    throw new TypeError("input phải là string hoặc bytes-like (Uint8Array/ArrayBuffer)");
  }

  function toHex(bytes) {
    let s = "";
    for (let i = 0; i < bytes.length; i++) {
      s += (bytes[i] < 16 ? "0" : "") + bytes[i].toString(16);
    }
    return s;
  }

  // -------------------------------------------------------------------------
  // Hàm băm và chỉ số bit (hash_id = 1)
  // -------------------------------------------------------------------------

  /**
   * Trả về { bytes, sha256 (hex), h1, h2 } của input (string → UTF-8).
   */
  function hashPair(input) {
    const bytes = toBytes(input);
    const digest = sha256(bytes);
    const h1 = ((digest[0] << 24) | (digest[1] << 16) | (digest[2] << 8) | digest[3]) >>> 0;
    const h2raw = ((digest[4] << 24) | (digest[5] << 16) | (digest[6] << 8) | digest[7]) >>> 0;
    const h2 = (h2raw | 1) >>> 0;
    return { bytes, sha256: toHex(digest), h1, h2 };
  }

  /**
   * k chỉ số bit: (h1 + i*h2) mod mBits, i = 0..kHashes-1.
   * Dùng cộng tăng dần nên luôn nằm trong miền số nguyên an toàn của Number
   * (mBits ≤ 2^53 và mọi giá trị trung gian < 2*mBits).
   */
  function bloomIndices(input, mBits, kHashes) {
    if (!Number.isSafeInteger(mBits) || mBits < 1) {
      throw new RangeError("mBits phải là số nguyên dương ≤ 2^53-1");
    }
    if (!Number.isSafeInteger(kHashes) || kHashes < 1) {
      throw new RangeError("kHashes phải là số nguyên dương");
    }
    const pair = hashPair(input);
    let idx = pair.h1 % mBits;
    const step = pair.h2 % mBits;
    const out = new Array(kHashes);
    for (let i = 0; i < kHashes; i++) {
      out[i] = idx;
      idx += step;
      if (idx >= mBits) idx -= mBits;
    }
    return out;
  }

  // -------------------------------------------------------------------------
  // CRC-32 IEEE (0xEDB88320) — giống zlib.crc32
  // -------------------------------------------------------------------------

  const CRC_TABLE = (function () {
    const table = new Uint32Array(256);
    for (let n = 0; n < 256; n++) {
      let c = n;
      for (let k = 0; k < 8; k++) {
        c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
      }
      table[n] = c >>> 0;
    }
    return table;
  })();

  function crc32Update(state, bytes, start, end) {
    let c = state;
    for (let i = start; i < end; i++) {
      c = CRC_TABLE[(c ^ bytes[i]) & 0xff] ^ (c >>> 8);
    }
    return c;
  }

  /** CRC-32 IEEE của bytes (string được mã hoá UTF-8 trước). */
  function crc32(bytes) {
    const b = toBytes(bytes);
    return (crc32Update(0xffffffff, b, 0, b.length) ^ 0xffffffff) >>> 0;
  }

  // -------------------------------------------------------------------------
  // Đọc file PAFL
  // -------------------------------------------------------------------------

  function readU64(dv, offset) {
    const lo = dv.getUint32(offset, true);
    const hi = dv.getUint32(offset + 4, true);
    if (hi > 0x1fffff) {
      throw new RangeError("PAFL: giá trị 64-bit vượt quá 2^53-1, không biểu diễn chính xác bằng Number");
    }
    return lo + hi * 0x100000000;
  }

  /**
   * Kiểm tra và phân tích ảnh PAFL (ArrayBuffer | Uint8Array | Buffer).
   * Trả về { version, hashId, kHashes, mBits, nItems, crc32, bits }.
   * Ném Error nếu magic/phiên bản/hash_id/kích thước/CRC sai.
   */
  function parsePAFL(buffer) {
    const bytes = toBytes(buffer);
    if (bytes.length < HEADER_BYTES) {
      throw new Error("PAFL: file quá ngắn (" + bytes.length + " byte < 32)");
    }
    for (let i = 0; i < 4; i++) {
      if (bytes[i] !== MAGIC[i]) {
        throw new Error("PAFL: sai magic");
      }
    }
    const dv = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
    const version = dv.getUint16(4, true);
    const hashId = dv.getUint16(6, true);
    const kHashes = dv.getUint32(8, true);
    const mBits = readU64(dv, 12);
    const nItems = readU64(dv, 20);
    const crcStored = dv.getUint32(28, true);
    if (version !== FORMAT_VERSION) {
      throw new Error("PAFL: phiên bản không hỗ trợ: " + version);
    }
    if (hashId !== HASH_SHA256_DOUBLE) {
      throw new Error("PAFL: hash_id không hỗ trợ: " + hashId);
    }
    if (kHashes < 1) {
      throw new Error("PAFL: k_hashes phải ≥ 1");
    }
    if (mBits < 1) {
      throw new Error("PAFL: m_bits phải ≥ 1");
    }
    const payloadBytes = Math.ceil(mBits / 8);
    if (bytes.length !== HEADER_BYTES + payloadBytes) {
      throw new Error(
        "PAFL: kích thước sai: " + bytes.length + " byte, mong đợi " + (HEADER_BYTES + payloadBytes)
      );
    }
    let c = crc32Update(0xffffffff, bytes, 0, HEADER_BYTES - 4);
    c = crc32Update(c, bytes, HEADER_BYTES, bytes.length);
    const crcComputed = (c ^ 0xffffffff) >>> 0;
    if (crcComputed !== crcStored) {
      throw new Error(
        "PAFL: sai CRC-32: lưu 0x" + crcStored.toString(16).padStart(8, "0") +
        ", tính được 0x" + crcComputed.toString(16).padStart(8, "0")
      );
    }
    return {
      version,
      hashId,
      kHashes,
      mBits,
      nItems,
      crc32: crcStored,
      bits: bytes.subarray(HEADER_BYTES),
    };
  }

  /** Tra cứu mật khẩu trong bộ lọc đã phân tích bởi parsePAFL. Không bao giờ ném với input hợp lệ. */
  function bloomContains(filter, input) {
    const pairs = hashPair(input);
    const m = filter.mBits;
    const bits = filter.bits;
    let idx = pairs.h1 % m;
    const step = pairs.h2 % m;
    for (let i = 0; i < filter.kHashes; i++) {
      if (((bits[idx >> 3] >> (idx & 7)) & 1) === 0) return false;
      idx += step;
      if (idx >= m) idx -= m;
    }
    return true;
  }

  return {
    FORMAT_VERSION,
    HEADER_BYTES,
    HASH_SHA256_DOUBLE,
    MAGIC,
    toBytes,
    toHex,
    sha256,
    hashPair,
    bloomIndices,
    crc32,
    parsePAFL,
    bloomContains,
  };
});
