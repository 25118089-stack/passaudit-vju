export interface PAFLFilter {
  version: number;
  hashId: number;
  kHashes: number;
  mBits: number;
  nItems: number;
  crc32: number;
  bits: Uint8Array;
}

export interface HashPair { sha256: string; h1: number; h2: number; }

declare global {
  // Set by a packaged, same-extension script. No fetch/XHR is used (connect-src stays 'none').
  var PassAuditBloomData: string | undefined;
}

const HEADER_BYTES = 32;
const UTF8 = new TextEncoder();
let cachedFilter: PAFLFilter | null = null;

const CRC_TABLE = new Uint32Array(256);
for (let n = 0; n < 256; n++) {
  let value = n;
  for (let bit = 0; bit < 8; bit++) value = value & 1 ? 0xedb88320 ^ (value >>> 1) : value >>> 1;
  CRC_TABLE[n] = value >>> 0;
}

export function crc32(bytes: Uint8Array): number {
  let crc = 0xffffffff;
  for (const byte of bytes) crc = CRC_TABLE[(crc ^ byte) & 0xff] ^ (crc >>> 8);
  return (crc ^ 0xffffffff) >>> 0;
}

function crcPAFL(bytes: Uint8Array): number {
  let crc = 0xffffffff;
  for (let i = 0; i < 28; i++) crc = CRC_TABLE[(crc ^ bytes[i]!) & 0xff] ^ (crc >>> 8);
  for (let i = HEADER_BYTES; i < bytes.length; i++) crc = CRC_TABLE[(crc ^ bytes[i]!) & 0xff] ^ (crc >>> 8);
  return (crc ^ 0xffffffff) >>> 0;
}

export async function hashPair(input: string): Promise<HashPair> {
  const digest = new Uint8Array(await crypto.subtle.digest("SHA-256", UTF8.encode(input)));
  const view = new DataView(digest.buffer, digest.byteOffset, digest.byteLength);
  const h1 = view.getUint32(0, false);
  const h2 = (view.getUint32(4, false) | 1) >>> 0;
  return { sha256: [...digest].map((b) => b.toString(16).padStart(2, "0")).join(""), h1, h2 };
}

export async function bloomIndices(input: string, mBits: number, kHashes: number): Promise<number[]> {
  if (!Number.isSafeInteger(mBits) || mBits < 1 || !Number.isSafeInteger(kHashes) || kHashes < 1) {
    throw new RangeError("mBits and kHashes must be positive safe integers");
  }
  const { h1, h2 } = await hashPair(input);
  const indices: number[] = [];
  let index = h1 % mBits;
  const step = h2 % mBits;
  for (let i = 0; i < kHashes; i++) {
    indices.push(index);
    index += step;
    if (index >= mBits) index -= mBits;
  }
  return indices;
}

function toBytes(input: ArrayBuffer | Uint8Array): Uint8Array {
  return input instanceof Uint8Array ? input : new Uint8Array(input);
}

export function parsePAFL(input: ArrayBuffer | Uint8Array): PAFLFilter {
  const bytes = toBytes(input);
  if (bytes.byteLength < HEADER_BYTES) throw new Error("PAFL: file shorter than 32-byte header");
  if (bytes[0] !== 0x50 || bytes[1] !== 0x41 || bytes[2] !== 0x46 || bytes[3] !== 0x4c) throw new Error("PAFL: bad magic");
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  const version = view.getUint16(4, true);
  const hashId = view.getUint16(6, true);
  const kHashes = view.getUint32(8, true);
  const mBitsValue = view.getBigUint64(12, true);
  const nItemsValue = view.getBigUint64(20, true);
  const storedCrc = view.getUint32(28, true);
  if (version !== 1) throw new Error(`PAFL: unsupported version ${version}`);
  if (hashId !== 1) throw new Error(`PAFL: unsupported hash id ${hashId}`);
  if (kHashes < 1 || mBitsValue < 1n) throw new Error("PAFL: k_hashes and m_bits must be positive");
  if (mBitsValue > BigInt(Number.MAX_SAFE_INTEGER) || nItemsValue > BigInt(Number.MAX_SAFE_INTEGER)) throw new RangeError("PAFL: 64-bit value exceeds safe integer range");
  const mBits = Number(mBitsValue);
  const expectedSize = HEADER_BYTES + Math.ceil(mBits / 8);
  if (bytes.byteLength !== expectedSize) throw new Error(`PAFL: invalid size ${bytes.byteLength}; expected ${expectedSize}`);
  const computedCrc = crcPAFL(bytes);
  if (storedCrc !== computedCrc) throw new Error(`PAFL: CRC mismatch (${storedCrc.toString(16)} != ${computedCrc.toString(16)})`);
  return { version, hashId, kHashes, mBits, nItems: Number(nItemsValue), crc32: storedCrc, bits: bytes.subarray(HEADER_BYTES) };
}

export function bloomContains(filter: PAFLFilter, input: string, pair?: Pick<HashPair, "h1" | "h2">): Promise<boolean> {
  return (async () => {
    const { h1, h2 } = pair ?? await hashPair(input);
    let index = h1 % filter.mBits;
    const step = h2 % filter.mBits;
    for (let i = 0; i < filter.kHashes; i++) {
      if (((filter.bits[index >>> 3]! >>> (index & 7)) & 1) === 0) return false;
      index += step;
      if (index >= filter.mBits) index -= filter.mBits;
    }
    return true;
  })();
}

/** Decode and validate the bundled filter once; subsequent calls reuse the in-memory view. */
export function loadBundledBloom(): PAFLFilter | null {
  if (cachedFilter) return cachedFilter;
  const encoded = globalThis.PassAuditBloomData;
  if (!encoded) return null;
  const binary = atob(encoded);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
  cachedFilter = parsePAFL(bytes);
  // Drop the base64 copy after decoding; keep only the validated Uint8Array in memory.
  globalThis.PassAuditBloomData = undefined;
  return cachedFilter;
}

export function resetBloomCacheForTests(): void { cachedFilter = null; }
