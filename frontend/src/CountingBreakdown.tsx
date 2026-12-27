import type { PolicyResult } from "./types";
import { formatBigCount } from "./utils";

export default function CountingBreakdown({ result }: { result: PolicyResult | null }) {
  if (!result) return <div className="empty-state">Chưa có kết quả tính. Kết quả sẽ xuất hiện khi API sẵn sàng.</div>;
  const steps = result.steps;
  return <div className="breakdown">
    <div className="breakdown-summary">
      <div><span className="eyebrow">Không gian hợp lệ</span><strong>{formatBigCount(result.count)}</strong></div>
      <div><span className="eyebrow">Entropy chính sách</span><strong>{result.entropy === null ? "Không xác định" : `${result.entropy.toFixed(2)} bit`}</strong></div>
      <div><span className="eyebrow">Giảm so với chỉ giới hạn độ dài</span><strong>{(result.reduction.ratio * 100).toFixed(4)}%</strong></div>
    </div>
    <div className="reduction-note">Còn {formatBigCount(result.reduction.restricted)} trên {formatBigCount(result.reduction.unrestricted)} khả năng; mất {formatBigCount(result.reduction.reduced)} lựa chọn ({result.reduction.entropy_loss_bits === null ? "entropy không xác định" : `−${result.reduction.entropy_loss_bits.toFixed(3)} bit`} so với chỉ giới hạn độ dài).</div>
    <div className="reduction-note"><b>Thời gian dò trung bình:</b> {result.expected_crack_time.formatted} · {formatBigCount(result.expected_crack_time.speed_per_second)} lần/giây (ước tính duyệt một nửa không gian).</div>
    <div className="stats-strip">{Object.entries(result.presets).map(([name, preset]) => <span key={name}>Preset {name === "online" ? "trực tuyến" : name === "gpu" ? "GPU" : name}: <b>{preset.formatted}</b> · {formatBigCount(preset.speed_per_second)} lần/giây</span>)}</div>
    <div className="stats-strip"><span>DFA trước tối giản <b>{result.dfa_stats.states_raw}</b> trạng thái</span><span>Sau Hopcroft <b>{result.dfa_stats.states_min}</b></span><span>Tính trong <b>{result.dfa_stats.elapsed_ms.toFixed(2)} ms</b></span></div>
    {steps ? <div className="step-list"><h4>Bù trừ lớp ký tự — từng độ dài</h4>{steps.map((lengthStep) => <details key={lengthStep.length} open={steps.length <= 1}>
      <summary>Độ dài {lengthStep.length}: <b>{formatBigCount(lengthStep.total)}</b> mật khẩu</summary>
      {lengthStep.explanation && <p className="muted">{lengthStep.explanation}</p>}
      <div className="formula">N(ℓ) = Σ (−1)<sup>k</sup> (|Σ| − tổng lớp bị loại)<sup>ℓ</sup></div>
      {lengthStep.steps.map((group) => <div className="term-row" key={group.k}>
        <b>k = {group.k} · dấu {group.sign > 0 ? "+" : "−"}</b><span>{group.terms.length} số hạng</span><strong>{formatBigCount(group.subtotal)}</strong>
        <details><summary>Xem các số hạng</summary><ul>{group.terms.map((term, index) => <li key={`${group.k}-${index}`}><code>{group.sign > 0 ? "+" : "−"}({term.base})<sup>{lengthStep.length}</sup> = {formatBigCount(term.value)}</code> · loại {term.excluded} ký tự</li>)}</ul></details>
      </div>)}
    </details>)}</div> : <div className="notice">Với chuỗi cấm hoặc giới hạn lặp, bộ đếm DFA tính chính xác bằng quy hoạch động; dạng khai triển bù trừ cổ điển chỉ áp dụng khi không có các ràng buộc đó.</div>}
  </div>;
}
