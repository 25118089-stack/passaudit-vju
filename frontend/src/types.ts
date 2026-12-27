export type AlphabetMode = "ascii94" | "ascii95" | "custom";
export type RequiredClass = "lower" | "upper" | "digit" | "symbol" | "custom";

export interface Policy {
  min: number;
  max: number;
  required: RequiredClass[];
  r: number;
  bans: string[];
  alphabet_mode: AlphabetMode;
  custom_alphabet?: string;
  speed: number;
}

export interface CountTerm { indices: number[]; classes: number[]; excluded: number; base: number; value: string | number; }
export interface CountGroup { k: number; sign: number; terms: CountTerm[]; subtotal: string | number; }
export interface InclusionSteps { steps: CountGroup[]; total: string | number; feasible: boolean; explanation: string; }
export interface LengthCount { length: number; count: string; entropy: number | null; }
export interface PolicyResult {
  count: string;
  entropy: number | null;
  steps: Array<{ length: number } & InclusionSteps> | null;
  reduction: { unrestricted: string; restricted: string; reduced: string; ratio: number; entropy_loss_bits: number | null };
  expected_crack_time: { speed_per_second: string; seconds: string; formatted: string };
  presets: Record<string, { speed_per_second: string; seconds: string; formatted: string }>;
  dfa_stats: { states_raw: number; states_min: number; elapsed_ms: number };
  by_length: LengthCount[];
}

export interface ComparisonResult {
  a: PolicyResult;
  b: PolicyResult;
  count_ratio_a_to_b: string;
  entropy_difference_bits_a_minus_b: number | null;
  curve: Array<{ length: number; a: string; b: string }>;
}
