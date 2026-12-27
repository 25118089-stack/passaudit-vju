import { describe, expect, it } from "vitest";
import vectors from "../../tests/fixtures/bloom_vectors.json";
import { bloomContains, bloomIndices, crc32, hashPair, parsePAFL } from "../src/bloomReader";

function bytesFromHex(hex: string): Uint8Array {
  const bytes = new Uint8Array(hex.length / 2);
  for (let i = 0; i < bytes.length; i++) bytes[i] = Number.parseInt(hex.slice(i * 2, i * 2 + 2), 16);
  return bytes;
}

describe("PAFL compatibility vectors (core/bloom.py)", () => {
  it("matches all SHA-256 hash-pair vectors", async () => {
    for (const vector of vectors.hash_cases) {
      const actual = await hashPair(vector.input);
      expect(actual.sha256).toBe(vector.sha256);
      expect(actual.h1).toBe(vector.h1);
      expect(actual.h2).toBe(vector.h2);
    }
  });

  it("matches all double-hash index vectors", async () => {
    for (const vector of vectors.index_cases) {
      await expect(bloomIndices(vector.input, vector.m_bits, vector.k_hashes)).resolves.toEqual(vector.indices);
    }
  });

  it("matches CRC-32 vectors and every PAFL frame/membership query", async () => {
    for (const vector of vectors.crc_cases) expect(crc32(bytesFromHex(vector.hex))).toBe(vector.crc32);
    for (const testCase of vectors.bloom_cases) {
      const filter = parsePAFL(bytesFromHex(testCase.frame_hex));
      expect(filter.mBits).toBe(testCase.m_bits);
      expect(filter.kHashes).toBe(testCase.k_hashes);
      expect(filter.nItems).toBe(testCase.n_items);
      expect(filter.crc32).toBe(testCase.crc32);
      for (const [query, expected] of testCase.queries as Array<[string, boolean]>) {
        await expect(bloomContains(filter, query)).resolves.toBe(expected);
      }
    }
  });

  it("rejects all malformed PAFL frames", () => {
    for (const invalid of vectors.malformed_frames) expect(() => parsePAFL(bytesFromHex(invalid.frame_hex))).toThrow();
  });
});
