import { useEffect, useState } from "react";
import { api } from "./api";
import CountingBreakdown from "./CountingBreakdown";
import LocalEvaluator from "./LocalEvaluator";
import MarkovAnalysis from "./MarkovAnalysis";
import PasswordGenerator from "./PasswordGenerator";
import PinPatternLab from "./PinPatternLab";
import PolicyComparison from "./PolicyComparison";
import PolicyEditor from "./PolicyEditor";
import type { ComparisonResult, Policy } from "./types";

const initialA: Policy = { min: 8, max: 12, required: ["lower", "upper", "digit"], r: 0, bans: [], alphabet_mode: "ascii95", speed: 1_000_000_000 };
const initialB: Policy = { min: 12, max: 16, required: ["lower", "upper", "digit", "symbol"], r: 0, bans: [], alphabet_mode: "ascii94", speed: 10_000_000_000 };
const nav = [{ id: "policy", icon: "◈", text: "Chính sách" }, { id: "generator", icon: "✳", text: "Sinh mật khẩu" }, { id: "evaluator", icon: "◎", text: "Đánh giá cục bộ" }, { id: "markov", icon: "⌁", text: "Markov & zxcvbn" }, { id: "pin-lab", icon: "▦", text: "PIN & mẫu mở khóa" }];

export default function App() {
  const [a, setA] = useState(initialA);
  const [b, setB] = useState(initialB);
  const [comparison, setComparison] = useState<ComparisonResult | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [active, setActive] = useState("policy");
  useEffect(() => {
    let alive = true;
    const timer = window.setTimeout(() => {
      setLoading(true); setError("");
      api.compare(a, b).then((data) => { if (alive) setComparison(data); }).catch((e: unknown) => { if (alive) setError(e instanceof Error ? e.message : "Không thể kết nối API. Hãy kiểm tra FastAPI ở cổng 8000."); }).finally(() => { if (alive) setLoading(false); });
    }, 180);
    return () => { alive = false; window.clearTimeout(timer); };
  }, [a, b]);
  useEffect(() => {
    const observer = new IntersectionObserver((entries) => { const visible = entries.filter((entry) => entry.isIntersecting).sort((x, y) => y.intersectionRatio - x.intersectionRatio)[0]; if (visible) setActive(visible.target.id); }, { rootMargin: "-20% 0px -65% 0px", threshold: [0, 0.2, 0.5] });
    nav.forEach(({ id }) => { const el = document.getElementById(id); if (el) observer.observe(el); });
    return () => observer.disconnect();
  }, []);
  const jump = (id: string) => document.getElementById(id)?.scrollIntoView({ behavior: "smooth" });

  return <div className="app-shell">
    <aside className="sidebar"><a href="#top" className="brand"><span className="brand-mark">P</span><span>pass<span className="brand-accent">audit</span><small>KHÔNG GIAN MẬT KHẨU</small></span></a><div className="workspace-label">WORKSPACE</div><nav>{nav.map((item) => <button key={item.id} className={active === item.id ? "active" : ""} onClick={() => jump(item.id)}><span>{item.icon}</span>{item.text}</button>)}</nav><div className="sidebar-bottom"><span className="live-dot" /> Xử lý riêng tư<div>Không gửi mật khẩu đánh giá</div></div></aside>
    <main id="top" className="main-content"><header className="topbar"><div><span className="breadcrumb">PassAudit <span>/</span> Phân tích</span><h1>Không gian mật khẩu</h1></div><div className="api-status"><span className={`status-dot ${error ? "offline" : ""}`} />{error ? "API chưa sẵn sàng" : "Chế độ phân tích"}</div></header>
      <div className="hero"><div className="hero-copy"><span className="eyebrow">BỘ CÔNG CỤ PHÂN TÍCH · M9</span><h2>Hiểu rõ mỗi <em>bit</em><br />bảo mật của bạn.</h2><p>Khám phá không gian chính sách, so sánh entropy và đánh giá ngay trên thiết bị — minh bạch từ phép đếm đến kết quả.</p><button className="button hero-button" onClick={() => jump("policy")}>Bắt đầu phân tích <span>↓</span></button></div><div className="hero-art" aria-hidden="true"><div className="art-orbit orbit-one"/><div className="art-orbit orbit-two"/><div className="art-lock"><div className="lock-shackle"/><div className="lock-body"><span>✳</span></div></div><span className="art-label label-one">H = log₂ N</span><span className="art-label label-two">100% LOCAL</span><span className="art-spark spark-one">✳</span><span className="art-spark spark-two">·</span></div></div>
      {error && <div className="error-box api-error"><b>Không thể cập nhật chính sách.</b> {error} <button className="text-button" onClick={() => { setA({ ...a }); setB({ ...b }); }}>Thử lại</button></div>}
      <section id="policy" className="content-section"><div className="section-heading"><div><span className="eyebrow">01 — THIẾT KẾ KHÔNG GIAN</span><h2>Soạn chính sách</h2><p>Điều chỉnh hai cấu hình để thấy tác động của từng quy tắc.</p></div><span className="section-index">01 / 05</span></div><div className="policy-grid"><PolicyEditor label="A" value={a} onChange={setA} /><PolicyEditor label="B" value={b} onChange={setB} /></div><div className="result-panel"><div className="panel-heading"><div><span className="eyebrow">KẾT QUẢ ĐẾM CHÍNH XÁC</span><h3>Phân tích & so sánh</h3></div>{loading && <span className="loading-tag"><span className="spinner" /> Đang tính</span>}</div><PolicyComparison result={comparison} loading={loading} error={error || null} /><div className="breakdown-grid"><div><h3 className="subsection-title">Chính sách A</h3><CountingBreakdown result={comparison?.a ?? null} /></div><div><h3 className="subsection-title">Chính sách B</h3><CountingBreakdown result={comparison?.b ?? null} /></div></div></div></section>
      <section id="generator" className="content-section"><div className="section-heading"><div><span className="eyebrow">02 — LẤY MẪU</span><h2>Sinh mật khẩu</h2><p>Sinh đều theo chính sách A hoặc tạo cụm từ dễ nhớ.</p></div><span className="section-index">02 / 05</span></div><PasswordGenerator policy={a} /></section>
      <section id="evaluator" className="content-section"><div className="section-heading"><div><span className="eyebrow">03 — RIÊNG TƯ TRƯỚC TIÊN</span><h2>Đánh giá cục bộ</h2><p>Nhận diện từ phổ biến, mẫu bàn phím, ngày tháng và chuỗi lặp.</p></div><span className="section-index">03 / 05</span></div><div className="result-panel"><LocalEvaluator /></div></section>
      <section id="markov" className="content-section"><div className="section-heading"><div><span className="eyebrow">04 — THỰC NGHIỆM</span><h2>Đoán & entropy</h2><p>Đặt đường cong Markov, zxcvbn và giới hạn entropy cạnh nhau.</p></div><span className="section-index">04 / 05</span></div><div className="result-panel"><MarkovAnalysis /></div></section>
      <section id="pin-lab" className="content-section"><div className="section-heading"><div><span className="eyebrow">05 — MẪU HÌNH & PIN</span><h2>Phòng thí nghiệm mở khóa</h2><p>Thống kê mẫu Android 3 × 3 và số PIN còn lại dưới các ràng buộc.</p></div><span className="section-index">05 / 05</span></div><PinPatternLab /></section>
      <footer className="footer"><a href="#top" className="brand footer-brand"><span className="brand-mark">P</span><span>pass<span className="brand-accent">audit</span></span></a><span>Công cụ nghiên cứu giáo dục · Không thay thế kiểm thử bảo mật chuyên sâu</span><span>Build M9</span></footer>
    </main>
  </div>;
}
