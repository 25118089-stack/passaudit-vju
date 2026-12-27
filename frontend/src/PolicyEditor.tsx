import { useState, type KeyboardEvent } from "react";
import type { Policy, RequiredClass } from "./types";

interface Props { label: string; value: Policy; onChange: (value: Policy) => void; }
const classLabels: Array<{ key: RequiredClass; label: string }> = [
  { key: "lower", label: "Chữ thường" }, { key: "upper", label: "Chữ hoa" },
  { key: "digit", label: "Chữ số" }, { key: "symbol", label: "Ký hiệu" },
];
const presetSpeeds = [100, 1_000_000_000, 10_000_000_000];
const clampInteger = (raw: string, min: number, max: number, fallback: number) => {
  if (!raw.trim()) return fallback;
  const parsed = Number(raw);
  return Number.isFinite(parsed) ? Math.max(min, Math.min(max, Math.trunc(parsed))) : fallback;
};

export default function PolicyEditor({ label, value, onChange }: Props) {
  const [banDraft, setBanDraft] = useState("");
  const [customSpeedMode, setCustomSpeedMode] = useState(false);
  const [customSpeedDraft, setCustomSpeedDraft] = useState(String(value.speed));
  const patch = (next: Partial<Policy>) => onChange({ ...value, ...next });
  const showCustomSpeed = customSpeedMode || !presetSpeeds.includes(value.speed);
  const addBan = () => {
    const ban = banDraft.trim();
    if (ban && !value.bans.includes(ban) && ban.length <= 20 && value.bans.length < 32) patch({ bans: [...value.bans, ban] });
    setBanDraft("");
  };
  const onBanKey = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "Enter" || event.key === ",") { event.preventDefault(); addBan(); }
  };
  const toggleRequired = (key: RequiredClass) => patch({ required: value.required.includes(key) ? value.required.filter((item) => item !== key) : [...value.required, key] });
  const changeSpeed = (raw: string) => {
    setCustomSpeedDraft(raw);
    if (!raw.trim()) return;
    const parsed = Number(raw);
    if (Number.isFinite(parsed) && parsed >= 1) patch({ speed: parsed });
  };
  const commitSpeed = () => {
    const parsed = Number(customSpeedDraft);
    if (!customSpeedDraft.trim() || !Number.isFinite(parsed) || parsed < 1) setCustomSpeedDraft(String(value.speed));
  };

  return <section className="policy-editor">
    <div className="editor-heading"><span className={`policy-badge ${label === "A" ? "badge-a" : "badge-b"}`}>{label}</span><div><h3>Chính sách {label}</h3><p>Thiết lập không gian mật khẩu cần phân tích</p></div></div>
    <label className="field-label">Bảng chữ cái</label>
    <div className="segmented">
      {[ ["ascii94", "ASCII 94"], ["ascii95", "ASCII 95"], ["custom", "Tùy chỉnh"] ].map(([mode, text]) => <button key={mode} type="button" className={value.alphabet_mode === mode ? "selected" : ""} onClick={() => patch({ alphabet_mode: mode as Policy["alphabet_mode"], required: mode === "custom" ? (value.required.includes("custom") ? ["custom" as const] : []) : value.required.filter((key) => key !== "custom"), custom_alphabet: mode === "custom" ? (value.custom_alphabet || "abc123!") : undefined })}>{text}</button>)}
    </div>
    {value.alphabet_mode === "custom" && <label className="input-label">Ký tự được phép<input value={value.custom_alphabet ?? ""} maxLength={512} onChange={(e) => patch({ custom_alphabet: [...new Set(e.target.value)].join("") })} placeholder="abcXYZ123!" /><small>Ký tự trùng sẽ tự loại bỏ.</small></label>}
    <div className="field-row">
      <label className="input-label">Độ dài từ<input type="number" min="0" max={value.max} step="1" value={value.min} onChange={(e) => patch({ min: Math.min(clampInteger(e.target.value, 0, 128, value.min), value.max) })} /></label>
      <label className="input-label">Đến<input type="number" min={value.min} max="128" step="1" value={value.max} onChange={(e) => patch({ max: Math.max(clampInteger(e.target.value, 0, 128, value.max), value.min) })} /></label>
      <label className="input-label">Lặp tối đa r<input type="number" min="0" max="10" step="1" value={value.r} onChange={(e) => patch({ r: clampInteger(e.target.value, 0, 10, value.r) })} /><small>0 = không giới hạn</small></label>
    </div>
    <label className="field-label">Bắt buộc có lớp ký tự</label>
    <div className="check-grid">
      {(value.alphabet_mode === "custom" ? [{ key: "custom" as const, label: "Ký tự tùy chỉnh" }] : classLabels).map(({ key, label: text }) => <label className="check-option" key={key}><input type="checkbox" checked={value.required.includes(key)} onChange={() => toggleRequired(key)} />{text}</label>)}
    </div>
    <label className="field-label">Chuỗi cấm <span className="muted">(tối đa 32, mỗi chuỗi 20 ký tự)</span></label>
    <div className="chip-input">{value.bans.map((ban) => <button type="button" className="chip" key={ban} onClick={() => patch({ bans: value.bans.filter((item) => item !== ban) })} title="Nhấn để xóa">{ban}<span>×</span></button>)}<input value={banDraft} maxLength={20} onChange={(e) => setBanDraft(e.target.value)} onKeyDown={onBanKey} onBlur={addBan} placeholder="Nhập rồi nhấn Enter" /></div>
    <label className="input-label">Tốc độ dò ước tính
      <select value={showCustomSpeed ? "custom" : String(value.speed)} onChange={(e) => {
        if (e.target.value === "custom") {
          setCustomSpeedMode(true);
          setCustomSpeedDraft(String(value.speed));
          return;
        }
        const speed = Number(e.target.value);
        if (Number.isFinite(speed) && speed >= 1) {
          setCustomSpeedMode(false);
          patch({ speed });
        }
      }}>
        <option value="100">Trực tuyến · 100 / giây</option><option value="1000000000">Máy tính · 10⁹ / giây</option><option value="10000000000">GPU · 10¹⁰ / giây</option><option value="custom">Tùy chỉnh…</option>
      </select>
    </label>
    {showCustomSpeed && <label className="input-label">Tốc độ tùy chỉnh (lần/giây)<input type="number" inputMode="decimal" min="1" step="any" value={customSpeedDraft} onChange={(e) => changeSpeed(e.target.value)} onBlur={commitSpeed} /></label>}
  </section>;
}
