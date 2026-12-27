export function formatBigCount(value: string | number): string {
  const text = typeof value === "number" && Number.isFinite(value) && Number.isInteger(value)
    ? BigInt(value).toString()
    : String(value);
  const negative = text.startsWith("-");
  const digits = negative ? text.slice(1) : text;
  if (!/^\d+$/.test(digits)) return text;
  if (digits.length < 16) return BigInt(text).toLocaleString("vi-VN");
  const shortened = `${digits.slice(0, 5)}…${digits.slice(-4)} (${digits.length} chữ số)`;
  return negative ? `-${shortened}` : shortened;
}
