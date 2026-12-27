import { describe, expect, it } from "vitest";
import { bloomContains, crc32, loadBundledBloom, resetBloomCacheForTests } from "../src/bloomReader";
import { checkBreachedLocally, evaluatePassword } from "../src/evaluator";

describe("password evaluator", () => {
  it("estimates entropy in log10 and explains all recognized matches", () => {
    const result = evaluatePassword("welcome-P@ssw0rd!");
    expect(result.log10Guesses).toBeGreaterThanOrEqual(0);
    expect(result.matches.some((match) => match.kind === "dictionary")).toBe(true);
    expect(result.matches.some((match) => match.kind === "leet")).toBe(true);
    expect(result.explanation.length).toBeGreaterThan(1);
  });

  it("uses the unmatched remainder to determine charset", () => {
    const result = evaluatePassword("password?");
    expect(result.matches.some((match) => match.kind === "dictionary" && match.token.toLowerCase() === "password")).toBe(true);
    expect(result.residual).toBe("?");
    expect(result.charsetSize).toBe(32);
  });

  it("handles empty and Unicode input without throwing", () => {
    expect(evaluatePassword("").log10Guesses).toBe(0);
    expect(evaluatePassword("mật khẩu 🔐").length).toBe(10);
  });

  it("fails closed when no bundled filter is present", async () => {
    expect(await checkBreachedLocally("not-a-password")).toBeNull();
  });

  it("benchmarks pattern evaluation plus k=11 local Bloom membership (median and p95 below 50 ms)", async () => {
    // Small all-ones PAFL fixture: membership executes the production SHA-256 + 11 probes.
    const frame = new Uint8Array(32 + 128);
    frame.set([0x50, 0x41, 0x46, 0x4c]);
    const view = new DataView(frame.buffer);
    view.setUint16(4, 1, true);
    view.setUint16(6, 1, true);
    view.setUint32(8, 11, true);
    view.setBigUint64(12, 1024n, true);
    view.setBigUint64(20, 1n, true);
    frame.fill(0xff, 32);
    const crcInput = new Uint8Array(28 + frame.length - 32);
    crcInput.set(frame.subarray(0, 28));
    crcInput.set(frame.subarray(32), 28);
    view.setUint32(28, crc32(crcInput), true);
    globalThis.PassAuditBloomData = btoa(String.fromCharCode(...frame));
    resetBloomCacheForTests();
    try {
      const filter = loadBundledBloom();
      expect(filter).not.toBeNull();
      expect(await bloomContains(filter!, "warmup-password")).toBe(true);
      const samples: number[] = [];
      for (let i = 0; i < 300; i++) {
        const sample = `PassAudit-${i.toString(36)}-Qwerty123!`;
        const start = performance.now();
        evaluatePassword(sample);
        await checkBreachedLocally(sample);
        samples.push(performance.now() - start);
      }
      samples.sort((a, b) => a - b);
      const median = samples[Math.floor(samples.length * 0.5)]!;
      const p95 = samples[Math.floor(samples.length * 0.95)]!;
      console.info(`[PassAudit benchmark] n=${samples.length} median=${median.toFixed(3)}ms p95=${p95.toFixed(3)}ms (pattern + SHA-256 + 11 Bloom probes)`);
      expect(median).toBeLessThan(50);
      expect(p95).toBeLessThan(50);
    } finally {
      globalThis.PassAuditBloomData = undefined;
      resetBloomCacheForTests();
    }
  });
});
