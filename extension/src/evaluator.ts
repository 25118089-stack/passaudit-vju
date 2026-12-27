import { bloomContains, loadBundledBloom } from "./bloomReader";
import { detectPatterns, type WeakMatch } from "./patterns";

export type Strength = "Rất yếu" | "Yếu" | "Trung bình" | "Mạnh" | "Rất mạnh";
export interface Evaluation {
  length: number;
  log10Guesses: number;
  guesses: number;
  strength: Strength;
  charsetSize: number;
  residual: string;
  matches: WeakMatch[];
  explanation: string[];
}

function charsetSize(text: string): number {
  if (!text) return 0;
  let size = 0;
  if (/[a-z]/.test(text)) size += 26;
  if (/[A-Z]/.test(text)) size += 26;
  if (/\d/.test(text)) size += 10;
  if (/[^A-Za-z0-9]/.test(text)) size += 32;
  const unicode = [...text].filter((c) => c.codePointAt(0)! > 0x7f);
  if (unicode.length) size += new Set(unicode).size;
  return Math.max(1, size);
}

function strengthFor(logGuesses: number): Strength {
  if (logGuesses < 3) return "Rất yếu";
  if (logGuesses < 6) return "Yếu";
  if (logGuesses < 8) return "Trung bình";
  if (logGuesses < 12) return "Mạnh";
  return "Rất mạnh";
}

/** Estimate guesses with a minimum-cost segmentation; all overlapping findings remain visible. */
export function evaluatePassword(password: string): Evaluation {
  const matches = detectPatterns(password);
  const covered = new Uint8Array(password.length);
  for (const match of matches) for (let i = match.start; i < match.end; i++) covered[i] = 1;
  const residual = password.split("").filter((_, index) => !covered[index]).join("");
  // Important: charset is derived from the unmatched remainder, never the original password.
  const residualCharset = charsetSize(residual);
  const fallbackCost = Math.log10(Math.max(1, residualCharset));

  const costs = new Array<number>(password.length + 1).fill(Number.POSITIVE_INFINITY);
  costs[0] = 0;
  for (let i = 0; i < password.length; i++) {
    if (!Number.isFinite(costs[i])) continue;
    costs[i + 1] = Math.min(costs[i + 1]!, costs[i]! + fallbackCost);
    for (const match of matches) {
      if (match.start === i) {
        const end = Math.min(password.length, match.end);
        costs[end] = Math.min(costs[end]!, costs[i]! + Math.log10(Math.max(1, match.guesses)));
      }
    }
  }
  const log10Guesses = password.length ? Math.max(0, costs[password.length]!) : 0;
  const guesses = log10Guesses > 15 ? Number.POSITIVE_INFINITY : 10 ** log10Guesses;
  const explanation = matches.map((match) => `${match.token}: ${match.detail}`);
  if (residual) explanation.push(`Phần không khớp “${residual}”: ước tính charset ${residualCharset}.`);
  if (!matches.length && password) explanation.push("Không nhận diện mẫu từ điển/ngày/bàn phím/dãy yếu đã biết.");
  return { length: [...password].length, log10Guesses, guesses, strength: strengthFor(log10Guesses), charsetSize: residualCharset, residual, matches, explanation };
}

/** Optional local Bloom lookup. It never makes a request; the data is a bundled script global. */
export async function checkBreachedLocally(password: string): Promise<boolean | null> {
  try {
    const filter = loadBundledBloom();
    if (!filter) return null;
    return await bloomContains(filter, password);
  } catch {
    return null;
  }
}
