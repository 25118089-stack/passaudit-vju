import { DICTIONARY_RANK } from "./dictionary";

export type MatchKind = "dictionary" | "leet" | "reversed" | "keyboard" | "date" | "repeat" | "sequence";
export interface WeakMatch {
  kind: MatchKind;
  start: number;
  end: number;
  token: string;
  detail: string;
  guesses: number;
  rank?: number;
}

const LEET: Readonly<Record<string, string>> = {
  "@": "a", "4": "a", "8": "b", "(": "c", "<": "c", "3": "e", "€": "e",
  "6": "g", "9": "g", "#": "h", "1": "i", "!": "i", "|": "i", "0": "o",
  "$": "s", "5": "s", "7": "t", "+": "t", "2": "z", "[": "l",
};

export function normalizeLeet(input: string): string {
  return input.toLowerCase().replace(/[@148369#!|0$572+€(<\[]/g, (c) => LEET[c] ?? c);
}

function escaped(value: string): string { return value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"); }

function addMatches(target: WeakMatch[], matches: WeakMatch[]): void {
  const keys = new Set(target.map((m) => `${m.kind}:${m.start}:${m.end}:${m.token}`));
  for (const match of matches) {
    const key = `${match.kind}:${match.start}:${match.end}:${match.token}`;
    if (!keys.has(key)) { target.push(match); keys.add(key); }
  }
}

function dictionaryMatches(password: string): WeakMatch[] {
  const lower = password.toLowerCase();
  const normalized = normalizeLeet(password);
  const out: WeakMatch[] = [];
  for (const [word, rank] of DICTIONARY_RANK) {
    if (word.length < 3) continue;
    const regex = new RegExp(escaped(word), "g");
    let found: RegExpExecArray | null;
    while ((found = regex.exec(lower))) {
      out.push({ kind: "dictionary", start: found.index, end: found.index + word.length, token: found[0], detail: `Từ/mật khẩu phổ biến “${word}” (hạng xấp xỉ ${rank}).`, guesses: rank, rank });
    }
    if (normalized !== lower) {
      const normalizedRegex = new RegExp(escaped(word), "g");
      while ((found = normalizedRegex.exec(normalized))) {
        out.push({ kind: "leet", start: found.index, end: found.index + found[0].length, token: password.slice(found.index, found.index + found[0].length), detail: `Biến thể leet của “${word}” (hạng xấp xỉ ${rank}).`, guesses: rank * 30, rank });
      }
    }
    const reverse = [...word].reverse().join("");
    const reversedRegex = new RegExp(escaped(reverse), "g");
    while ((found = reversedRegex.exec(lower))) {
      out.push({ kind: "reversed", start: found.index, end: found.index + reverse.length, token: found[0], detail: `Từ phổ biến bị đảo ngược (“${word}”).`, guesses: rank * 20, rank });
    }
  }
  return out;
}

const KEY_ROWS = ["1234567890", "qwertyuiop", "asdfghjkl", "zxcvbnm"];
interface Key { char: string; row: number; x: number; }
const keys: Key[] = KEY_ROWS.flatMap((row, r) => [...row].map((char, i) => ({ char, row: r, x: i + (r === 2 ? 0.35 : r === 3 ? 0.8 : 0) })));

function keyboardMatches(password: string): WeakMatch[] {
  const lower = password.toLowerCase();
  const out: WeakMatch[] = [];
  // Generate straight walks in all 8 directions over the staggered QWERTY geometry.
  for (const start of keys) {
    for (const [dr, dx] of [[0, 1], [0, -1], [1, 0], [-1, 0], [1, 1], [-1, -1], [1, -1], [-1, 1]] as const) {
      const walk: Key[] = [start];
      let current = start;
      for (let step = 0; step < 9; step++) {
        const next = keys.find((candidate) => candidate.row === current.row + dr && Math.abs(candidate.x - (current.x + dx)) < 0.51);
        if (!next) break;
        walk.push(next);
        current = next;
      }
      if (walk.length < 3) continue;
      const sequence = walk.map((k) => k.char).join("");
      for (let size = 3; size <= sequence.length; size++) {
        const token = sequence.slice(0, size);
        let from = 0;
        while ((from = lower.indexOf(token, from)) !== -1) {
          out.push({ kind: "keyboard", start: from, end: from + size, token: password.slice(from, from + size), detail: `Chuỗi phím QWERTY liền kề (“${token}”).`, guesses: Math.max(10, 4 ** size) });
          from++;
        }
      }
    }
  }
  return out;
}

function validDate(year: number, month: number, day: number): boolean {
  if (month < 1 || month > 12 || day < 1 || day > 31) return false;
  const date = new Date(0);
  date.setUTCHours(0, 0, 0, 0);
  date.setUTCFullYear(year, month - 1, day);
  return date.getUTCFullYear() === year && date.getUTCMonth() === month - 1 && date.getUTCDate() === day;
}

interface DateCandidate { text: string; year: number; month: number; day: number; }
function dateMatches(password: string): WeakMatch[] {
  const out: WeakMatch[] = [];
  const candidates: Array<{ regex: RegExp; decode: (m: RegExpExecArray) => DateCandidate }> = [
    { regex: /(?<!\d)(\d{2})(\d{2})(\d{4})(?!\d)/g, decode: (m) => ({ text: m[0], day: +m[1], month: +m[2], year: +m[3] }) },
    { regex: /(?<!\d)(\d{2})[/-](\d{2})[/-](\d{4})(?!\d)/g, decode: (m) => ({ text: m[0], day: +m[1], month: +m[2], year: +m[3] }) },
    { regex: /(?<!\d)(\d{4})-(\d{2})-(\d{2})(?!\d)/g, decode: (m) => ({ text: m[0], year: +m[1], month: +m[2], day: +m[3] }) },
    { regex: /(?<!\d)(\d{2})(\d{2})(\d{2})(?!\d)/g, decode: (m) => ({ text: m[0], day: +m[1], month: +m[2], year: +m[3] >= 70 ? 1900 + +m[3] : 2000 + +m[3] }) },
  ];
  for (const { regex, decode } of candidates) {
    let match: RegExpExecArray | null;
    while ((match = regex.exec(password))) {
      const date = decode(match);
      if (validDate(date.year, date.month, date.day)) {
        out.push({ kind: "date", start: match.index, end: match.index + match[0].length, token: date.text, detail: `Ngày tháng hợp lệ (${String(date.day).padStart(2, "0")}/${String(date.month).padStart(2, "0")}/${date.year}).`, guesses: 365 * 100 });
      }
    }
  }
  // Four-digit standalone years are weak date-like tokens.
  const yearRegex = /(?<!\d)(?:19|20)\d{2}(?!\d)/g;
  let yearMatch: RegExpExecArray | null;
  while ((yearMatch = yearRegex.exec(password))) {
    const before = password.slice(Math.max(0, yearMatch.index - 6), yearMatch.index);
    const after = password.slice(yearMatch.index + 4);
    const partOfCalendarDate = /\d{2}[/-]\d{2}[/-]$/.test(before) || /^-\d{2}-\d{2}(?!\d)/.test(after);
    if (!partOfCalendarDate) out.push({ kind: "date", start: yearMatch.index, end: yearMatch.index + 4, token: yearMatch[0], detail: `Năm phổ biến (${yearMatch[0]}).`, guesses: 100 });
  }
  return out;
}

function repetitionAndSequences(password: string): WeakMatch[] {
  const out: WeakMatch[] = [];
  const repeated = /(.)\1{2,}/gu;
  let match: RegExpExecArray | null;
  while ((match = repeated.exec(password))) out.push({ kind: "repeat", start: match.index, end: match.index + match[0].length, token: match[0], detail: `Lặp cùng ký tự ${match[0].length} lần.`, guesses: 10 ** Math.min(5, match[0].length) });

  const text = password.toLowerCase();
  for (let start = 0; start < text.length; start++) {
    for (const direction of [1, -1]) {
      let end = start + 1;
      while (end < text.length) {
        const a = text.charCodeAt(end - 1), b = text.charCodeAt(end);
        if ((b - a) !== direction || !(/[a-z]/.test(text[end]) || /\d/.test(text[end]))) break;
        end++;
      }
      if (end - start >= 3) {
        const token = password.slice(start, end);
        out.push({ kind: "sequence", start, end, token, detail: direction > 0 ? "Dãy ký tự tăng liên tiếp." : "Dãy ký tự giảm liên tiếp.", guesses: Math.max(10, 10 * (end - start)) });
      }
    }
  }
  return out;
}

/** Return all known weak-pattern matches; overlapping findings are retained for explanation. */
export function detectPatterns(password: string): WeakMatch[] {
  const matches: WeakMatch[] = [];
  addMatches(matches, dictionaryMatches(password));
  addMatches(matches, keyboardMatches(password));
  addMatches(matches, dateMatches(password));
  addMatches(matches, repetitionAndSequences(password));
  return matches.sort((a, b) => a.start - b.start || b.end - a.end || a.kind.localeCompare(b.kind));
}
