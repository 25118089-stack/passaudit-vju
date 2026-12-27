import { useEffect, useState } from "react";
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

type Report = { model?: { order?: number; mc_samples_per_target?: number }; split?: { test_unique_passwords?: number }; spearman_rho?: { markov_vs_zxcvbn?: number; local_heuristic_vs_zxcvbn?: number }; guess_curve?: Array<{ entropy_bin_bits: number; count: number; mean_markov_log10_guesses: number | null; ideal_uniform_log10_guesses: number; mean_zxcvbn_log10_guesses: number | null }> };
export default function MarkovAnalysis() {
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  useEffect(() => { let alive = true; fetch("/results/m5/eval_strength.json").then((response) => { if (!response.ok) throw new Error("Chưa có tệp results/m5/eval_strength.json"); return response.json() as Promise<Report>; }).then((data) => { if (alive) setReport(data); }).catch((e: unknown) => { if (alive) setError(e instanceof Error ? e.message : "Không đọc được báo cáo thực nghiệm."); }).finally(() => { if (alive) setLoading(false); }); return () => { alive = false; }; }, []);
  return <div className="markov-panel">
    <div className="section-intro"><div><span className="eyebrow">MÔ HÌNH THỰC NGHIỆM</span><h3>Đoán Markov so với entropy</h3></div><span className="source-tag">JSON cục bộ</span></div>
    {loading ? <div className="empty-state">Đang đọc báo cáo thực nghiệm…</div> : error ? <div className="notice">{error}. Hãy chạy <code>experiments/eval_strength.py</code> để tạo báo cáo. Không có dữ liệu cá nhân nào được tải lên.</div> : report?.guess_curve?.length ? <>
      <div className="stats-strip"><span>Bậc Markov <b>{report.model?.order ?? "—"}</b></span><span>Mẫu test <b>{report.split?.test_unique_passwords?.toLocaleString("vi-VN") ?? "—"}</b></span><span>ρ Markov / zxcvbn <b>{report.spearman_rho?.markov_vs_zxcvbn?.toFixed(3) ?? "—"}</b></span><span>ρ heuristic / zxcvbn <b>{report.spearman_rho?.local_heuristic_vs_zxcvbn?.toFixed(3) ?? "—"}</b></span></div>
      <div className="chart-wrap"><ResponsiveContainer width="100%" height={300}><LineChart data={report.guess_curve} margin={{ top: 10, right: 16, bottom: 4, left: 8 }}><CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="entropy_bin_bits" label={{ value: "Entropy (bit, nhóm 5 bit)", position: "insideBottom", offset: -2 }} /><YAxis label={{ value: "log₁₀ số lần đoán", angle: -90, position: "insideLeft" }} width={58} /><Tooltip /><Legend /><Line dataKey="mean_markov_log10_guesses" name="Markov + Monte Carlo" stroke="#087e72" strokeWidth={3} dot={false} connectNulls /><Line dataKey="mean_zxcvbn_log10_guesses" name="zxcvbn (đối chứng)" stroke="#f08b4c" strokeWidth={2} dot={false} connectNulls /><Line dataKey="ideal_uniform_log10_guesses" name="Lý tưởng đều: H·log₁₀2" stroke="#75817e" strokeDasharray="5 5" dot={false} /></LineChart></ResponsiveContainer></div>
      <p className="muted">Đường Markov/zxcvbn là trung bình theo nhóm entropy; đường lý tưởng quy đổi entropy Shannon sang log₁₀ số khả năng. zxcvbn là kết quả đối chứng trong JSON, không chạy trên mật khẩu người dùng.</p>
    </> : <div className="notice">JSON có tồn tại nhưng chưa có guess_curve để vẽ.</div>}
  </div>;
}
