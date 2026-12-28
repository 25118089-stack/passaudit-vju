#!/usr/bin/env node
/*
 * Runner đối chiếu extension/bloom.js với bộ test vector Python (M4).
 *
 *   node tests/js/bloom_crosscheck.js vectors tests/fixtures/bloom_vectors.json
 *       → in JSON kết quả tính bằng JS cho mọi hash/index/bloom/CRC/malformed case.
 *   node tests/js/bloom_crosscheck.js frame <bloom.bin> <queries.json>
 *       → đọc file PAFL do Python ghi, kiểm tra CRC, tra cứu các query (mảng JSON
 *         chuỗi) và in JSON {header, results, bits_sha256}.
 *
 * Không dùng thư viện ngoài; chỉ Node.js ≥ 18 (TextEncoder, crypto để đối chứng).
 */
"use strict";

const fs = require("fs");
const path = require("path");
const crypto = require("crypto");
const vm = require("vm");

// extension/bloom.js is UMD inside a package marked type=module; evaluate its CommonJS branch explicitly.
const bloomPath = path.join(__dirname, "..", "..", "extension", "bloom.js");
const bloomModule = { exports: {} };
vm.runInNewContext(fs.readFileSync(bloomPath, "utf8"), {
  module: bloomModule,
  TextEncoder,
  Uint8Array,
  ArrayBuffer,
  DataView,
});
const bloom = bloomModule.exports;

function hexToBytes(hex) {
  return new Uint8Array(Buffer.from(hex, "hex"));
}

function popcount(bytes) {
  let total = 0;
  for (let i = 0; i < bytes.length; i++) {
    let x = bytes[i];
    while (x) {
      total += x & 1;
      x >>>= 1;
    }
  }
  return total;
}

function runVectors(fixturePath) {
  const vectors = JSON.parse(fs.readFileSync(fixturePath, "utf8"));
  const out = {};

  // --- hash cases: pure JS SHA-256 vs Node crypto ---
  let nodeCryptoOk = true;
  out.hash_cases = vectors.hash_cases.map((c) => {
    const pair = bloom.hashPair(c.input);
    const nodeHex = crypto.createHash("sha256").update(Buffer.from(c.input, "utf8")).digest("hex");
    if (pair.sha256 !== nodeHex) nodeCryptoOk = false;
    return {
      utf8_hex: bloom.toHex(pair.bytes),
      sha256: pair.sha256,
      node_crypto_sha256: nodeHex,
      h1: pair.h1,
      h2: pair.h2,
    };
  });
  out.node_crypto_ok = nodeCryptoOk;

  // --- index cases ---
  out.index_cases = vectors.index_cases.map((c) => ({
    indices: bloom.bloomIndices(c.input, c.m_bits, c.k_hashes),
  }));

  // --- bloom cases: dựng bit từ members, đối chiếu frame/parse/queries ---
  out.bloom_cases = vectors.bloom_cases.map((c) => {
    const bits = new Uint8Array(Math.ceil(c.m_bits / 8));
    for (const member of c.members) {
      for (const idx of bloom.bloomIndices(member, c.m_bits, c.k_hashes)) {
        bits[idx >> 3] |= 1 << (idx & 7);
      }
    }
    const frame = hexToBytes(c.frame_hex);
    const parsed = bloom.parsePAFL(frame);
    return {
      name: c.name,
      built_bitset_hex: bloom.toHex(bits),
      parsed: {
        version: parsed.version,
        hashId: parsed.hashId,
        kHashes: parsed.kHashes,
        mBits: parsed.mBits,
        nItems: parsed.nItems,
        crc32: parsed.crc32,
      },
      bitset_hex: bloom.toHex(parsed.bits),
      frame_hex: bloom.toHex(frame),
      file_bytes: frame.length,
      crc32: parsed.crc32, // đã được parsePAFL kiểm tra bằng CRC-32 của header[0:28] + payload
      bit_count: popcount(parsed.bits),
      queries: c.queries.map(([q]) => [q, bloom.bloomContains(parsed, q)]),
    };
  });

  // --- parsePAFL phải tôn trọng byteOffset/byteLength của mọi ArrayBuffer view ---
  const sampleFrame = hexToBytes(vectors.bloom_cases[0].frame_hex);
  const arrayBuffer = sampleFrame.buffer.slice(
    sampleFrame.byteOffset,
    sampleFrame.byteOffset + sampleFrame.byteLength
  );
  const parsedArrayBuffer = bloom.parsePAFL(arrayBuffer);
  const padded = new Uint8Array(sampleFrame.length + 8);
  padded.set(sampleFrame, 4);
  const dataView = new DataView(padded.buffer, 4, sampleFrame.length);
  const offsetBytes = new Uint8Array(padded.buffer, 4, sampleFrame.length);
  const signature = (filter) => JSON.stringify({
    version: filter.version,
    hashId: filter.hashId,
    kHashes: filter.kHashes,
    mBits: filter.mBits,
    nItems: filter.nItems,
    crc32: filter.crc32,
    bits: bloom.toHex(filter.bits),
  });
  const expectedSignature = signature(parsedArrayBuffer);
  out.view_parsing = {
    data_view_matches_arraybuffer:
      dataView.byteOffset > 0 && dataView.byteLength === sampleFrame.length &&
      signature(bloom.parsePAFL(dataView)) === expectedSignature,
    offset_uint8array_matches_arraybuffer:
      offsetBytes.byteOffset > 0 && offsetBytes.byteLength === sampleFrame.length &&
      signature(bloom.parsePAFL(offsetBytes)) === expectedSignature,
  };

  // --- CRC cases ---
  out.crc_cases = vectors.crc_cases.map((c) => bloom.crc32(hexToBytes(c.hex)));

  // --- malformed frames phải bị từ chối ---
  out.malformed_rejected = vectors.malformed_frames.map((m) => {
    try {
      bloom.parsePAFL(hexToBytes(m.frame_hex));
      return false;
    } catch (err) {
      return true;
    }
  });

  process.stdout.write(JSON.stringify(out) + "\n");
}

function runFrame(binPath, queriesPath) {
  const data = fs.readFileSync(binPath);
  const filter = bloom.parsePAFL(data);
  const queries = JSON.parse(fs.readFileSync(queriesPath, "utf8"));
  const results = queries.map((q) => bloom.bloomContains(filter, q));
  const out = {
    header: {
      version: filter.version,
      hashId: filter.hashId,
      kHashes: filter.kHashes,
      mBits: filter.mBits,
      nItems: filter.nItems,
      crc32: filter.crc32,
    },
    results,
    bits_sha256: crypto.createHash("sha256").update(Buffer.from(filter.bits)).digest("hex"),
  };
  process.stdout.write(JSON.stringify(out) + "\n");
}

function main() {
  const [mode, a, b] = process.argv.slice(2);
  if (mode === "vectors" && a) {
    runVectors(a);
  } else if (mode === "frame" && a && b) {
    runFrame(a, b);
  } else {
    process.stderr.write(
      "Cách dùng:\n" +
        "  node tests/js/bloom_crosscheck.js vectors <bloom_vectors.json>\n" +
        "  node tests/js/bloom_crosscheck.js frame <bloom.bin> <queries.json>\n"
    );
    process.exit(2);
  }
}

try {
  main();
} catch (err) {
  process.stderr.write(String(err && err.stack ? err.stack : err) + "\n");
  process.exit(1);
}
