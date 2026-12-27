import { useState } from "react";
import { api } from "./api";
import type { Policy } from "./types";

export default function PasswordGenerator({ policy }: { policy: Policy }) {
  const [password, setPassword] = useState("");
  const [phrase, setPhrase] = useState("");
  const [words, setWords] = useState(6);
  const [separator, setSeparator] = useState("-");
  const [addDigit, setAddDigit] = useState(true);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [phraseInfo, setPhraseInfo] = useState("");
  const generate = async () => { setBusy("password"); setError(""); try { const result = await api.sample(policy); setPassword(result.password); } catch (e) { setError(e instanceof Error ? e.message : "Không thể sinh mật khẩu."); } finally { setBusy(""); } };
  const generatePhrase = async () => { setBusy("phrase"); setError(""); try { const result = await api.passphrase(words, separator, addDigit); setPhrase(result.passphrase); setPhraseInfo(`${result.entropy_bits.toFixed(2)} bit · wordlist ${result.wordlist_size.toLocaleString("vi-VN")} từ`); } catch (e) { setError(e instanceof Error ? e.message : "Không thể sinh cụm từ."); } finally { setBusy(""); } };
  return <div className="generator-grid">
    <div className="generator-card"><div className="card-kicker">01 · LẤY MẪU ĐỀU</div><h3>Mật khẩu theo chính sách</h3><p>Mỗi mật khẩu hợp lệ có xác suất như nhau trên toàn bộ không gian đã đếm.</p><div className="generated-value">{password || <span>Chưa tạo mật khẩu</span>}</div><button className="button primary" onClick={generate} disabled={!!busy}>{busy === "password" ? "Đang sinh…" : "Sinh mật khẩu"}</button></div>
    <div className="generator-card"><div className="card-kicker">02 · CỤM TỪ TIẾNG VIỆT</div><h3>Dễ nhớ, ngẫu nhiên</h3><div className="field-row"><label className="input-label">Số từ<input type="number" min="1" max="32" value={words} onChange={(e) => setWords(Math.max(1, Math.min(32, Number(e.target.value))))} /></label><label className="input-label">Dấu ngăn cách<input maxLength={8} value={separator} onChange={(e) => setSeparator(e.target.value)} /></label></div><label className="check-option"><input type="checkbox" checked={addDigit} onChange={(e) => setAddDigit(e.target.checked)} />Thêm một chữ số cuối</label><div className="generated-value">{phrase || <span>Chưa tạo cụm từ</span>}</div><div className="generator-footer"><button className="button primary" onClick={generatePhrase} disabled={!!busy}>{busy === "phrase" ? "Đang sinh…" : "Sinh cụm từ"}</button><small>{phraseInfo || "Chọn từ độc lập, có hoàn lại"}</small></div></div>
    {error && <div className="error-box span-all">{error}</div>}
    <p className="privacy-note span-all">Thông tin sinh được xử lý bởi API cục bộ của bạn; mật khẩu đánh giá không được gửi đi.</p>
  </div>;
}
