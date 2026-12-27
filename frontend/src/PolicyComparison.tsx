import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { ComparisonResult } from "./types";

export default function PolicyComparison({ result, loading, error }: { result: ComparisonResult | null; loading: boolean; error: string | null }) {
  if (loading) return <div className="empty-state">Đang tính và so sánh hai chính sách…</div>;
  if (error) return <div className="error-box">Không thể so sánh: {error}</div>;
  if (!result) return <div className="empty-state">Chưa có dữ liệu so sánh.</div>;
  const delta = result.entropy_difference_bits_a_minus_b;
  const ratio = result.count_ratio_a_to_b;
  const ratioNumber = Number(ratio);
  const ratioLabel = ratio === "infinity" ? "∞" : ratio === "undefined" ? "—"
    : !Number.isFinite(ratioNumber) ? (ratio.length > 32 ? `${ratio.slice(0, 12)}…${ratio.slice(-8)}` : ratio)
    : ratioNumber > 1e9 ? ratioNumber.toExponential(3) : ratioNumber.toLocaleString("vi-VN", { maximumFractionDigits: 4 });
  const entropy = (count: string) => {
    const n = BigInt(count);
    if (n <= 0n) return null;
    const bits = n.toString(2).length;
    return bits <= 53 ? Math.log2(Number(n)) : Math.log2(Number(n >> BigInt(bits - 53))) + bits - 53;
  };
  const curve = result.curve.map((point) => ({ length: point.length, a: entropy(point.a), b: entropy(point.b) }));
  return <div className="comparison">
    <div className="metric-grid"><div className="metric-card"><span>Tỷ số số mật khẩu A / B</span><strong>{ratioLabel}</strong><small>{ratio === "infinity" ? "Chính sách B không có nghiệm" : "A có số khả năng này so với B"}</small></div><div className="metric-card"><span>Chênh lệch entropy A − B</span><strong>{delta === null ? "—" : `${delta > 0 ? "+" : ""}${delta.toFixed(3)} bit`}</strong><small>{delta === null ? "Không đủ mật khẩu hợp lệ để xác định" : delta > 0 ? "A có entropy không gian lớn hơn" : "B có entropy không gian lớn hơn"}</small></div></div>
    <div className="chart-wrap"><div className="chart-title"><h3>Entropy theo độ dài</h3><span><i className="legend-dot dot-a" /> A <i className="legend-dot dot-b" /> B</span></div><ResponsiveContainer width="100%" height={280}><LineChart data={curve} margin={{ top: 10, right: 12, bottom: 4, left: 0 }}><CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="length" label={{ value: "Độ dài ký tự", position: "insideBottom", offset: -2 }} tickLine={false} /><YAxis label={{ value: "Entropy (bit)", angle: -90, position: "insideLeft" }} tickLine={false} width={52} /><Tooltip formatter={(value) => value == null ? "—" : `${Number(value).toFixed(2)} bit`} /><Line type="monotone" dataKey="a" name="Chính sách A" stroke="#087e72" strokeWidth={3} dot={false} connectNulls /><Line type="monotone" dataKey="b" name="Chính sách B" stroke="#f08b4c" strokeWidth={3} dot={false} connectNulls /></LineChart></ResponsiveContainer></div>
  </div>;
}
