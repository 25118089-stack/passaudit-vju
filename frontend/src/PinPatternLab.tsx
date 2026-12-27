import { useEffect, useState } from "react";
import { api } from "./api";
import { formatBigCount } from "./utils";

type PatternStats = { by_length: number[]; entropy_by_length: Array<number | null>; total_4_to_9: number; entropy_4_to_9: number };
type PinStats = { total: string; entropy_bits: number | null; by_length: Record<string, string>; entropy_by_length: Record<string, number | null>; entropy_loss_bits: number | null };
const clampInteger = (raw: string, min: number, max: number, fallback: number) => {
  if (!raw.trim()) return fallback;
  const parsed = Number(raw);
  return Number.isFinite(parsed) ? Math.max(min, Math.min(max, Math.trunc(parsed))) : fallback;
};
export default function PinPatternLab() {
  const [patterns, setPatterns] = useState<PatternStats | null>(null);
  const [pin, setPin] = useState<PinStats | null>(null);
  const [options, setOptions] = useState({ min_len: 4, max_len: 6, no_repeat: false, no_adj_repeat: false, no_sequential: false, ban_years: false });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => { let alive = true; api.patterns().then((data) => { if (alive) setPatterns(data); }).catch((e: unknown) => { if (alive) setError(e instanceof Error ? e.message : "Không tải được thống kê mẫu."); }); return () => { alive = false; }; }, []);
  useEffect(() => { let alive = true; setLoading(true); api.pins(options).then((data) => { if (alive) { setPin(data); setError(""); } }).catch((e: unknown) => { if (alive) setError(e instanceof Error ? e.message : "Không đếm được PIN."); }).finally(() => { if (alive) setLoading(false); }); return () => { alive = false; }; }, [options]);
  const toggle = (key: "no_repeat" | "no_adj_repeat" | "no_sequential" | "ban_years") => setOptions((old) => ({ ...old, [key]: !old[key] }));
  const patternValues = patterns?.by_length ?? [9, 56, 320, 1624, 7152, 26016, 72912, 140704, 140704];
  return <div className="pin-lab-grid">
    <div className="pattern-card"><div className="section-intro"><div><span className="eyebrow">ANDROID PATTERN</span><h3>Mẫu mở khóa 3 × 3</h3></div></div><div className="pattern-board" role="img" aria-label="Lưới chín nút đánh số từ 1 đến 9">{Array.from({ length: 9 }, (_, i) => <button key={i} type="button" tabIndex={-1} aria-hidden="true">{i + 1}</button>)}</div><div className="pattern-total"><span>Tổng số mẫu độ dài 4–9</span><strong>{formatBigCount(patterns?.total_4_to_9 ?? 389112)}</strong><small>{patterns ? `${patterns.entropy_4_to_9.toFixed(2)} bit entropy` : "Giá trị đã biết; tải thêm bảng chi tiết từ API"}</small></div><div className="length-table"><div className="table-head"><span>Độ dài</span><span>Số mẫu</span><span>Entropy</span></div>{patternValues.map((count, i) => <div className={`table-row ${i >= 3 ? "highlight" : ""}`} key={i}><span>{i + 1}</span><b>{formatBigCount(count)}</b><span>{patterns?.entropy_by_length[i]?.toFixed(2) ?? "—"} bit</span></div>)}</div></div>
    <div className="pin-card"><span className="eyebrow">PIN THẬP PHÂN</span><h3>Đếm theo ràng buộc</h3><p className="muted">Số 0 ở đầu được giữ nguyên. Bộ đếm chạy phía máy chủ local.</p><div className="field-row"><label className="input-label">Độ dài từ<input type="number" min="1" max={options.max_len} step="1" value={options.min_len} onChange={(e) => setOptions((old) => ({ ...old, min_len: Math.min(clampInteger(e.target.value, 1, 128, old.min_len), old.max_len) }))} /></label><label className="input-label">Đến<input type="number" min={options.min_len} max="128" step="1" value={options.max_len} onChange={(e) => setOptions((old) => ({ ...old, max_len: Math.max(clampInteger(e.target.value, 1, 128, old.max_len), old.min_len) }))} /></label></div><div className="pin-options"><label className="check-option"><input type="checkbox" checked={options.no_repeat} onChange={() => toggle("no_repeat")} />Không lặp chữ số</label><label className="check-option"><input type="checkbox" checked={options.no_adj_repeat} onChange={() => toggle("no_adj_repeat")} />Không lặp liền kề</label><label className="check-option"><input type="checkbox" checked={options.no_sequential} onChange={() => toggle("no_sequential")} />Không có cặp liên tiếp ±1</label><label className="check-option"><input type="checkbox" checked={options.ban_years} onChange={() => toggle("ban_years")} />Cấm năm 1900–2099</label></div>{error && <div className="error-box">{error}</div>}{loading && <div className="muted">Đang đếm…</div>}{pin && <><div className="pin-total"><span>Số PIN thỏa điều kiện</span><strong>{formatBigCount(pin.total)}</strong><small>{pin.entropy_bits?.toFixed(2) ?? "—"} bit · giảm {pin.entropy_loss_bits?.toFixed(2) ?? "—"} bit so với không ràng buộc</small></div><div className="length-table"><div className="table-head"><span>Độ dài</span><span>Số PIN</span><span>Entropy</span></div>{Object.entries(pin.by_length).map(([length, count]) => <div className="table-row" key={length}><span>{length}</span><b>{formatBigCount(count)}</b><span>{pin.entropy_by_length[length]?.toFixed(2) ?? "—"} bit</span></div>)}</div></>}</div>
  </div>;
}
