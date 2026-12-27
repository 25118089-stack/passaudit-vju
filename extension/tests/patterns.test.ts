import { describe, expect, it } from "vitest";
import { DICTIONARY } from "../src/dictionary";
import { detectPatterns, normalizeLeet } from "../src/patterns";

describe("weak password patterns", () => {
  it("keeps dictionary entries unique", () => {
    const words = DICTIONARY.map(({ word }) => word);
    expect(new Set(words).size).toBe(words.length);
  });

  it("finds dictionary words and reports separate simultaneous leet matches", () => {
    const matches = detectPatterns("welcome-P@ssw0rd!");
    expect(matches.some((m) => m.kind === "dictionary" && m.token.toLowerCase() === "welcome")).toBe(true);
    expect(matches.some((m) => m.kind === "leet" && /P@ssw0rd/i.test(m.token))).toBe(true);
  });

  it("normalizes varied leet substitutions", () => {
    expect(normalizeLeet("P@55W0rd! 4dm1n")).toBe("passwordi admin");
    expect(detectPatterns("P@55w0rd").some((m) => m.kind === "leet")).toBe(true);
    expect(detectPatterns("4dm1n").some((m) => m.kind === "leet")).toBe(true);
  });

  it("finds reversed dictionary words", () => {
    expect(detectPatterns("drowssap").some((m) => m.kind === "reversed")).toBe(true);
  });

  it.each(["qwer", "rewq", "1qaz", "zaq1", "4321", "asdf", "zxcv"])("finds QWERTY paths in either direction: %s", (password) => {
    expect(detectPatterns(password).some((m) => m.kind === "keyboard")).toBe(true);
  });

  it.each(["29022024", "29/02/2024", "2024-02-29", "311299", "01012000"])("accepts valid date-like pattern %s", (password) => {
    expect(detectPatterns(password).some((m) => m.kind === "date" && m.token.length === password.length)).toBe(true);
  });

  it.each(["31/02/2025", "31022025", "2025-02-29", "311399", "00012020"])("rejects invalid calendar date %s", (password) => {
    expect(detectPatterns(password).some((m) => m.kind === "date")).toBe(false);
  });

  it("finds repeated characters and ascending/descending sequences", () => {
    expect(detectPatterns("xxaaaa!").some((m) => m.kind === "repeat" && m.token === "aaaa")).toBe(true);
    expect(detectPatterns("abc").some((m) => m.kind === "sequence")).toBe(true);
    expect(detectPatterns("9876").some((m) => m.kind === "sequence")).toBe(true);
  });
});
