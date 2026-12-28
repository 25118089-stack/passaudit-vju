import { checkBreachedLocally, evaluatePassword } from "./evaluator";
import { loadBundledBloom } from "./bloomReader";

const passwordInput = document.querySelector<HTMLInputElement>("#password");
const showPassword = document.querySelector<HTMLInputElement>("#show-password");
const strength = document.querySelector<HTMLElement>("#strength");
const summary = document.querySelector<HTMLElement>("#summary");
const findings = document.querySelector<HTMLUListElement>("#findings");
const breach = document.querySelector<HTMLElement>("#breach");
const timing = document.querySelector<HTMLElement>("#timing");

if (!passwordInput || !showPassword || !strength || !summary || !findings || !breach || !timing) {
  throw new Error("PassAudit popup UI is incomplete");
}

const popup = { strength, summary, findings, breach, timing };

let runId = 0;
// Load the local PAFL data after the popup's first paint, before normal typing.
window.setTimeout(() => {
  try { loadBundledBloom(); } catch { /* A missing/corrupt filter is reported as unavailable. */ }
}, 0);

function clear(): void {
  popup.strength.textContent = "Nhập mật khẩu để bắt đầu";
  popup.summary.textContent = "";
  popup.findings.replaceChildren();
  popup.breach.textContent = "";
  popup.breach.className = "breach";
  popup.timing.textContent = "";
}

passwordInput.addEventListener("input", () => {
  const current = passwordInput.value;
  const id = ++runId;
  if (!current) { clear(); return; }

  const started = performance.now();
  const result = evaluatePassword(current);
  const elapsed = performance.now() - started;
  strength.textContent = `Mức độ: ${result.strength}`;
  summary.textContent = `log₁₀(ước lượng số lần đoán): ${result.log10Guesses.toFixed(2)} · ${result.length} ký tự`;
  findings.replaceChildren(...result.explanation.map((text) => {
    const item = document.createElement("li");
    item.textContent = text;
    return item;
  }));
  timing.textContent = `Thời gian đánh giá mẫu: ${elapsed.toFixed(2)} ms`;
  breach.textContent = "Đang kiểm tra bộ dữ liệu Bloom cục bộ…";
  breach.className = "breach";

  void checkBreachedLocally(current).then((found) => {
    if (id !== runId || passwordInput.value !== current) return;
    if (found === null) {
      breach.textContent = "Không có Bloom filter cục bộ trong bản build này.";
      breach.className = "breach";
    } else if (found) {
      breach.textContent = "Có trong Bloom filter mật khẩu đã lộ (có thể có dương tính giả). Hãy đổi mật khẩu.";
      breach.className = "breach hit";
    } else {
      breach.textContent = "Không tìm thấy trong Bloom filter cục bộ (không đảm bảo mật khẩu chưa từng lộ).";
      breach.className = "breach miss";
    }
  });
});

showPassword.addEventListener("change", () => {
  passwordInput.type = showPassword.checked ? "text" : "password";
});
