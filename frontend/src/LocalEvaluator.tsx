import { useMemo, useState } from "react";
import { evaluatePassword } from "../../extension/src/evaluator";

const strengthClass: Record<string, string> = { "Rất yếu": "weak", "Yếu": "weak", "Trung bình": "medium", "Mạnh": "strong", "Rất mạnh": "strong" };

export default function LocalEvaluator() {
  const [password, setPassword] = useState("");
  const [revealed, setRevealed] = useState(false);
  const result = useMemo(() => password ? evaluatePassword(password) : null, [password]);
  const matchLabels: Record<string, string> = { dictionary: "Từ phổ biến", leet: "Biến thể leet", reversed: "Từ đảo ngược", keyboard: "Bàn phím", date: "Ngày tháng", repeat: "Lặp", sequence: "Dãy" };
  return <div className="local-evaluator">
    <div className="privacy-banner"><span className="privacy-icon">✓</span><div><b>100% chạy trên thiết bị này</b><span>Không API · Không gửi request khi gõ · Nội dung không lưu trữ</span></div><span className="local-tag">LOCAL ONLY</span></div>
    <label className="input-label evaluator-input">Mật khẩu cần phân tích<div className="password-field"><input type={revealed ? "text" : "password"} autoComplete="off" spellCheck={false} value={password} onChange={(e) => setPassword(e.target.value)} placeholder="Nhập để phân tích cục bộ…" /><button type="button" className="text-button" onClick={() => setRevealed(!revealed)}>{revealed ? "Ẩn" : "Hiện"}</button></div></label>
    {result ? <div className="evaluation-result">
      <div className="evaluation-top"><div><span className="eyebrow">Độ mạnh ước tính</span><strong className={`strength ${strengthClass[result.strength]}`}>{result.strength}</strong></div><div><span className="eyebrow">log₁₀ số lần đoán</span><strong>{result.log10Guesses.toFixed(2)}</strong></div><div><span className="eyebrow">Độ dài</span><strong>{result.length} ký tự</strong></div></div>
      <div className="meter"><span className={strengthClass[result.strength]} style={{ width: `${Math.min(100, result.log10Guesses / 18 * 100)}%` }} /></div>
      <h4>Giải thích các mẫu nhận diện</h4>{result.matches.length ? <div className="findings">{result.matches.map((match, index) => <div className="finding" key={`${match.kind}-${match.start}-${index}`}><span className="finding-tag">{matchLabels[match.kind] ?? match.kind}</span><code>{match.token}</code><span>{match.detail}</span></div>)}</div> : <p className="muted">Không nhận ra mẫu từ điển/ngày/bàn phím/dãy yếu đã biết.</p>}
      {result.residual && <div className="residual-note">Phần còn lại <code>{result.residual}</code> · bảng chữ cái ước tính {result.charsetSize} ký tự.</div>}
      <p className="disclaimer">Đây là heuristic giải thích mẫu, không phải kiểm chứng độ an toàn tuyệt đối hay dịch vụ kiểm tra rò rỉ.</p>
    </div> : <div className="empty-state">Kết quả cục bộ sẽ hiện tại đây; mật khẩu không rời khỏi trình duyệt.</div>}
  </div>;
}
