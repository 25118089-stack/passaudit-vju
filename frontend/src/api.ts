import type { ComparisonResult, Policy, PolicyResult } from "./types";

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, "") ?? "";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
  });
  let body: unknown;
  try { body = await response.json(); } catch { body = null; }
  if (!response.ok) {
    const detail = body && typeof body === "object" && "detail" in body
      ? String((body as { detail: unknown }).detail)
      : `Yêu cầu thất bại (${response.status})`;
    throw new Error(detail);
  }
  return body as T;
}

export const api = {
  count: (policy: Policy) => request<PolicyResult>("/api/count", { method: "POST", body: JSON.stringify(policy) }),
  compare: (a: Policy, b: Policy) => request<ComparisonResult>("/api/compare", { method: "POST", body: JSON.stringify({ a, b }) }),
  sample: (policy: Policy) => request<{ password: string; length: number; uniform: boolean }>("/api/sample", { method: "POST", body: JSON.stringify(policy) }),
  passphrase: (num_words: number, separator: string, add_digit: boolean) => request<{ passphrase: string; entropy_bits: number; wordlist_size: number }>("/api/passphrase", { method: "POST", body: JSON.stringify({ num_words, separator, add_digit }) }),
  patterns: () => request<{ by_length: number[]; entropy_by_length: Array<number | null>; total_4_to_9: number; entropy_4_to_9: number }>("/api/patterns", { method: "POST", body: "{}" }),
  pins: (options: { min_len: number; max_len: number; no_repeat: boolean; no_adj_repeat: boolean; no_sequential: boolean; ban_years: boolean }) => request<{ total: string; entropy_bits: number | null; by_length: Record<string, string>; entropy_by_length: Record<string, number | null>; entropy_loss_bits: number | null }>("/api/pins", { method: "POST", body: JSON.stringify(options) }),
};
