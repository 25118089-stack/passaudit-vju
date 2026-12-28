# Kế hoạch hoàn thiện PassAudit (Đề tài 15 – Toán rời rạc VJU)

> Tài liệu này được thiết kế để dùng với **OpenCode**: mỗi **Milestone (M0–M14)** có phạm vi rõ ràng, checklist cụ thể, lệnh kiểm chứng và **prompt mẫu** để giao từng bước gọn gàng, tránh quá tải ngữ cảnh.

---

## 1. Tổng quan hiện trạng repo (`e:\passaudit-vju`)

Cấu trúc hiện tại:
- `core/`: `counting.py` (19 dòng), `advanced.py` (96 dòng)
- `web/`: `app.py` (50 dòng, `http.server`), `index.html` (58 dòng, inline JS)
- `extension/`: `manifest.json`, `popup.html`, `check.js` (17 dòng)
- `lean/`: `InclusionExclusion.lean` (17 dòng, **chưa biên dịch**)
- Tests: `test_counting.py` (36 dòng), `test_web.py` (30 dòng) — dùng `unittest`
- Khác: `README.md`, `run.bat`, `run.sh`, `VERSION`, `.gitignore`, `ket_qua_test.txt`, `ket_qua_test_web.txt`

### Đánh giá nhanh
- **Đã có (mức prototype lõi):** công thức bù trừ $N(\ell)$ và kiểm thử vét cạn ($\lvert\Sigma\rvert \le 6, \ell \le 7$); prototype đếm/sinh trên ô-tô-mát cho 1 chuỗi cấm `ban` và lặp `r`; đếm mẫu mở khóa $3\times 3$ khớp `389,112`; web demo và extension demo chạy cục bộ (`connect-src 'none'`).
- **Còn thiếu nghiêm trọng (ảnh hưởng trực tiếp điểm trần theo Mục 1.7):**
  1. **Lean 4 (M6):** chưa có `lakefile.toml`/`lean-toolchain`, chưa biên dịch được, chưa chứng minh đúng công thức $N(\ell)$ → nếu thiếu sẽ bị **khống chế tiêu chí Mô hình toán & chứng minh ≤ 6,0**.
  2. **Nghiệm thu quy mô N1–N3:** thiếu kiểm định $\chi^2$ (N1), thiếu **Markov + Monte Carlo + so sánh `zxcvbn` trên $\ge 10^5$ mật khẩu** (N2), thiếu **Bloom filter $10^7$ mật khẩu đã lộ $\le 20\text{ MB}$** và benchmark extension `< 50 ms`/keystroke (N3) → nếu thiếu sẽ bị **khống chế tiêu chí Kiểm thử & thực nghiệm ≤ 6,0**.
  3. **Hướng mở rộng bắt buộc:** Đề 15 mức `★★☆☆ (khá)` **bắt buộc hoàn thành ít nhất 1 hướng mở rộng** (PCFG hoặc #NFA FPRAS) mới có thể đạt điểm tối đa tiêu chí sản phẩm (trang 8 bộ đề).
  4. **Thuật toán lõi T2–T5:** thiếu Aho–Corasick (nhiều chuỗi cấm), tối thiểu hóa Hopcroft, lũy thừa nhanh ma trận $\mathbf{e}_{q_0}^\top A^\ell \mathbf{f}$, so sánh rejection sampling, Bloom filter, Markov + Monte Carlo Dell'Amico–Filippone.
  5. **Kỹ thuật phần mềm R2–R9:** chưa có FastAPI, React, TypeScript (extension), `pyproject.toml`/`requirements.txt`, `pytest` + branch coverage $\ge 85\%$, `hypothesis`, mutation testing, profiler/benchmark trước–sau, Docker, GitHub Actions CI, `data/README.md`, báo cáo LaTeX 25–40 trang.

---

## 2. Danh sách bug & vấn đề cụ thể phát hiện trong code hiện tại

| File | Vị trí | Vấn đề / Bug | Mức độ | Milestone xử lý |
|------|--------|--------------|--------|-----------------|
| `core/advanced.py` | L5 | `CLASSES` có **95 ký tự** (gồm dấu cách `" "`), lệch với `test_counting.py` L32 dùng **94 ký tự** (`[26, 26, 10, 32]`). | Trung bình | M0 |
| `core/advanced.py` | L9–48 | Chỉ nhận **1 chuỗi cấm `ban`**, chưa validate `req` nằm trong `0..len(classes)-1`, chưa kiểm tra ký tự trùng trong `classes`. | Cao | M2 |
| `core/advanced.py` | L42–46 | Đếm bằng đệ quy `@lru_cache(None)`, không tối thiểu hóa Hopcroft, không lũy thừa nhanh ma trận → có nguy cơ quá 1 giây / bùng nổ trạng thái với $\ell=128$, `r` và `len(ban)` lớn. | Cao | M2 |
| `core/advanced.py` | L74 | `pool = chars.replace(out[-1], "")` có thể gây `IndexError` nếu `classes` tùy chỉnh chứa ký tự trùng. | Trung bình | M0 / M3 |
| `core/counting.py` | L12–15 | Chưa trả về các bước tính bù trừ / mức giảm so với chính sách chỉ quy định độ dài ($|\Sigma|^\ell - N(\ell)$); giới hạn cứng `<= 128`. | Thấp | M1 |
| `web/app.py` | L2, L49 | Dùng `http.server.HTTPServer` đơn luồng thay vì FastAPI (R2); một request nặng sẽ chặn toàn bộ server. | Cao | M7 |
| `web/app.py` | L17 | `speed = int(d["speed"])` lỗi `ValueError` khi nhập ký hiệu khoa học (`"1e11"`); thiếu validate kiểu `required` là list. | Trung bình | M0 / M7 |
| `web/app.py` | L21 | `n / (2 * speed)` chia số thực → nguy cơ `OverflowError` nếu mở rộng `hi > 155` ($95^{156} > 1.8 \times 10^{308}$). | Trung bình | M0 / M7 |
| `web/index.html` | L18, L33 | Dùng `const ent = []` như object map và `delete ent[n]` (anti-pattern). | Thấp | M9 |
| `web/index.html` | L46–55 | Hàm đánh giá mật khẩu: chỉ có 9 từ từ điển; điểm `Math.log10((i+1)*10)` quá thô; chỉ thay `@→a` (thiếu `4,0,1,!,3,$,5,7...`); **bug tính charset ở L53** dùng biến gốc `pw.value` thay vì phần còn lại `rest` (vd `"password!"` tính charset `26+33=59` cho `"!"` thay vì `33`); regex năm thiếu `dd/mm/yyyy`, `ddmmyyyy`, regex bàn phím thiếu `4321`, `rewq`, `1qaz`. | Cao | M8 / M9 |
| `web/index.html` | L42–44 | Danh sách từ tiếng Việt `W` chỉ có **120 từ** (~6,9 bit/từ); gọi đệ quy `return ph.onclick()` khi rejection sampling. | Trung bình | M3 / M9 |
| `web/index.html` | L56 | Thống kê PIN/mẫu mở khóa chưa hiển thị tổng độ dài 4–9 (`389,112`) và entropy, chưa có ràng buộc PIN. | Thấp | M6 / M9 |
| `extension/check.js` | L1–11 | Chỉ 7 từ từ điển; regex ngày `/(19\|20)\d\d\|(0[1-9]\|[12]\d\|3[01])(0[1-9]\|1[0-2])\d\d/` bắt nhầm ngày vô lý (`310299`) và bỏ sót dấu phân cách; `if...else if` bỏ sót khi mật khẩu vừa có từ thường vừa có leet; dùng biến DOM toàn cục `pw`, `out`; thiếu ước lượng số lần đoán và thiếu Bloom filter. | Cao | M8 |
| `extension/manifest.json` | L1–2 | Chưa có icons, chưa có build từ TypeScript, chưa có kiểm thử tự động chứng minh `< 50 ms`/lần gõ và không phát sinh network request (dù đã có `connect-src 'none'`). | Trung bình | M8 |
| `lean/InclusionExclusion.lean` | L1–17 | Chưa biên dịch được, thiếu `lean-toolchain` & `lakefile.toml`; mới chỉ gọi `inclusion_exclusion_card_inf_compl` trừu tượng, chưa liên kết với công thức $N(\ell)$ trên các lớp rời nhau và chưa chứng minh bất đẳng thức giảm số lượng của T1. | Rất cao | M1 |
| `test_counting.py` | L21–27 | `ket_qua_test.txt` chạy mất **15.051s**; chưa dùng `pytest`, thiếu branch coverage $\ge 85\%$, thiếu Hypothesis, thiếu mutation testing. | Cao | M0 / M11 |
| Hạ tầng repo | Toàn bộ | Thiếu `.github/workflows/`, `pyproject.toml`/`requirements.txt`, `Dockerfile`, `experiments/`, `data/README.md`, `docs/`, `.gitignore` còn thiếu nhiều mục. | Cao | M0, M12, M13, M14 |

---

## 3. Bảng đối chiếu yêu cầu Đề tài 15 & Quy định chung

### Chức năng (F1–F7)
- [ ] **F1** Trình soạn chính sách; số mật khẩu hợp lệ (big int), entropy, tùy chỉnh bảng chữ cái & nhiều chuỗi cấm — *M1, M2, M7, M9*
- [ ] **F2** So sánh 2 chính sách; thời gian dò vét cạn theo tốc độ nhập / preset — *M7, M9*
- [ ] **F3** Tiện ích trình duyệt cục bộ: từ điển, bàn phím, ngày tháng, leet `a→@` — *M8*
- [ ] **F4** Sinh mật khẩu ngẫu nhiên đều thỏa chính sách + sinh cụm mật khẩu tiếng Việt chuẩn — *M3, M7, M9*
- [ ] **F5** Ước lượng độ đoán bằng mô hình Markov bậc $n$ trên dữ liệu công khai; so sánh với entropy lý thuyết — *M5, M7, M9*
- [ ] **F6** Kiểm tra mật khẩu đã lộ bằng Bloom filter nhúng trong tiện ích, hoàn toàn cục bộ — *M4, M8*
- [ ] **F7** Đếm mã PIN và mẫu mở khóa lưới $3\times 3$, thống kê theo độ dài — *M6, M7, M9*

### Thuật toán & Chứng minh (T1–T6)
- [ ] **T1** Chứng minh bù trừ $N(\ell)$ (Lean 4 M6), kiểm tra vét cạn, chứng minh & định lượng mức giảm; dấu bằng xảy ra khi $m=0$, hoặc $m=1$, lớp duy nhất phủ $\Sigma$ và $\ell\ge1$ — *M1*
- [ ] **T2** Aho–Corasick + DFA tích + Hopcroft $\mathcal{O}(|Q||\Sigma|\log|Q|)$ + lũy thừa nhanh ma trận $\mathcal{O}(|Q|^3\log\ell)$ — *M2*
- [ ] **T3** Chứng minh lấy mẫu đều theo số đếm trên ô-tô-mát; so sánh rejection sampling — *M3*
- [ ] **T4** Bloom filter: chứng minh không false negative, xấp xỉ $(1-e^{-kn/m})^k$, $k\approx (m/n)\ln 2$ — *M4*
- [ ] **T5** Monte Carlo Dell'Amico & Filippone (2015) trên Markov: chứng minh không chệch, phương sai — *M5*
- [ ] **T6** QHĐ mẫu mở khóa $3\times 3$, kiểm chứng `389,112` — *M6*

### Dữ liệu & Tiêu chí nghiệm thu (N1–N3)
- [ ] **N1** Khớp vét cạn với $|\Sigma|\le 6, \ell\le 7$; $\ell \le 128$ chạy **< 1 giây**; kiểm định $\chi^2$ tính đều ($\le 10^4$ mật khẩu) — *M1, M2, M3*
- [ ] **N2** So sánh với `zxcvbn` trên $\ge 10^5$ mật khẩu: Spearman, phân tích ca lệch lớn, khoảng tin cậy Monte Carlo — *M5*
- [ ] **N3** Bloom filter $\ge 10^7$ mật khẩu đã lộ, **$\le 20\text{ MB}$**, FPR khớp lý thuyết; tiện ích `< 50 ms`/lần gõ, 0 network request — *M4, M8*

### Quy định chung (M1–M7, R1–R9, Hướng mở rộng)
- [ ] **M1–M5, M7** Tài liệu phát biểu hình thức, chứng minh, độ phức tạp, cận dưới, phạm vi kết luận — *M14*
- [ ] **M6** Lean 4 biên dịch xanh, không còn `sorry` — *M1, M13*
- [ ] **R1** Lõi tự cài đặt (`zxcvbn`, `scipy`, v.v. chỉ dùng đối chứng/thống kê) — *Xuyên suốt*
- [ ] **R2** Tách 3 lớp: `core/` (Python), `api/` (FastAPI), `web/` (React) + `extension/` (TypeScript) — *M7, M8, M9*
- [x] **R3** Unit test + branch coverage $\ge 85\%$ + Hypothesis + mutation testing — *M0, M11*
- [ ] **R4** `README.md`, deps có version, script chạy lại toàn bộ thực nghiệm, Docker, seed cố định — *M0, M12*
- [ ] **R5** Ghi nguồn, giấy phép, ngày truy cập cho mọi dữ liệu; không commit dữ liệu thô nhạy cảm — *M0, M3, M4, M5, M14*
- [ ] **R6** Xử lý lỗi input không crash, hiển thị bước tính/chứng nhận/trực quan hóa — *M7, M8, M9*
- [ ] **R7** Chạy 1 lệnh / Docker / sẵn sàng demo — *M12*
- [x] **R8** Benchmark median & IQR, cấu hình máy, profiler, ít nhất 1 vòng tối ưu trước/sau — *M12*
- [ ] **R9** GitHub Actions CI (`pytest`, coverage, `mypy`, `tsc`, Lean 4) + quy trình PR review — *M13*
- [ ] **Hướng mở rộng (bắt buộc $\ge 1$)** Chọn **PCFG (Weir et al., 2009)** làm chính (tùy chọn bonus: #NFA FPRAS) — *M10*

---

## 4. Quy ước làm việc với OpenCode

- Mỗi lần chạy OpenCode, chỉ giao **1 milestone** (hoặc 1 phần nhỏ nếu milestone dài).
- Mọi thay đổi đi qua nhánh riêng (`feat/mX-...`) và PR có ít nhất 1 thành viên review (R9).
- **Không commit** file dữ liệu mật khẩu lớn/nhạy cảm hoặc file Bloom binary $> 20\text{ MB}$ chưa kiểm tra giấy phép; dùng script tái lập + `.gitignore` (R4, R5).
- Mọi bộ sinh ngẫu nhiên trong thực nghiệm/test phải cố định `seed` (R4).
- Không dùng thư viện ngoài thay thế thuật toán lõi (`core/`) (R1).

---

## 5. Lộ trình Milestones chi tiết

### M0 — Chuẩn hóa repo, phụ thuộc, test runner & sửa bug nền tảng
**Mục tiêu:** Thiết lập môi trường Python/dev chuẩn, sửa các bug nhỏ rõ ràng và dọn cấu trúc để các milestone sau chạy trơn tru.

**File tạo/sửa:**
- `pyproject.toml` (dependencies ghim version cho runtime + dev: `pytest`, `pytest-cov`, `hypothesis`, `mypy`, `ruff`, `mutmut`, `scipy`, `zxcvbn`)
- `.gitignore` (thêm `.venv/`, `node_modules/`, `dist/`, `.lake/`, `data/raw/`, `*.bin`, `*.bloom`, `.coverage`, `htmlcov/`, `.mypy_cache/`, `.pytest_cache/`, `mutants/`)
- `data/README.md` (khung ghi nguồn, giấy phép, ngày truy cập theo R5)
- `core/alphabets.py` (tách định nghĩa bảng chữ cái chuẩn `ASCII_94` không dấu cách và `ASCII_95` có dấu cách, kèm helper validate ký tự không trùng)
- `core/counting.py`, `core/advanced.py`, `web/app.py` (chỉ sửa bug nền: validate `req`, duplicate chars, `speed` hỗ trợ khoa học `1e11`, tính thời gian dò tránh `OverflowError` bằng số nguyên/log)
- `tests/` (di chuyển hoặc wrapper chạy `test_counting.py`, `test_web.py` qua `pytest`)

**Checklist:**
- [ ] Tạo `pyproject.toml` (Python >= 3.10) với cấu hình `pytest`, `coverage` (bật `branch = true`), `mypy`.
- [ ] Cập nhật `.gitignore`.
- [ ] Thống nhất `ASCII_94` vs `ASCII_95` trong `core/alphabets.py` và sửa sự lệch giữa `core/advanced.py` và `test_counting.py`.
- [ ] Validate `req` (không âm, không vượt số lớp), validate `classes` (không trùng ký tự, các lớp rời nhau).
- [ ] Sửa parsing `speed` (hỗ trợ `"1e11"`, số thực dương) và format thời gian dò lớn không overflow.
- [ ] Tạo `data/README.md` mẫu bảng trích dẫn dữ liệu.

**Kiểm chứng:**
```bash
pytest --cov=core --cov-branch
mypy core web
```

**Prompt mẫu cho OpenCode:**
> Thực hiện Milestone M0 trong `plan.md`: tạo `pyproject.toml`, cập nhật `.gitignore`, tạo `data/README.md`, tạo `core/alphabets.py` để thống nhất `ASCII_94` và `ASCII_95`, sửa các bug validate nhỏ trong `core/counting.py`, `core/advanced.py`, `web/app.py` (hỗ trợ `speed` dạng khoa học, tránh float overflow khi tính thời gian dò, kiểm tra `classes` rời nhau). Đảm bảo `pytest` và `mypy` pass trên toàn bộ test hiện có.

---

### M1 — Hoàn thiện Lõi Đếm & Bù trừ + Hình thức hóa Lean 4 (F1, T1, M6)
**Mục tiêu:** Đóng trọn vẹn yêu cầu bù trừ, định lượng mức giảm của chính sách bắt buộc lớp ký tự, và làm **Lean 4 biên dịch xanh không `sorry`** cho đúng định lý T1.

**File tạo/sửa:**
- `core/counting.py` (bổ sung `count_len_steps()` trả về từng số hạng bù trừ theo $k = |J|$ để UI giải thích theo R6; `policy_reduction()` tính $|\Sigma|^\ell$, $N(\ell)$, lượng giảm và tỷ lệ giảm; `entropy_big()`/`format_duration()` an toàn với số nguyên lớn)
- `lean/lean-toolchain`, `lean/lakefile.toml`, `lean/InclusionExclusion.lean`
- `tests/test_counting.py` (test `count_len_steps`, `policy_reduction`, kiểm chứng `lo=0..128` < 1s)

**Checklist:**
- [x] `count_len_steps(sigma, req, l)` trả về danh sách các số hạng $(-1)^{|J|}(|\Sigma| - \sum_{j \in J} |C_j|)^\ell$ và tổng cuối.
- [x] `policy_reduction(sigma, req, l)` (và khoảng `lo..hi`) trả về `unrestricted`, `restricted`, `lost`, `ratio`, `entropy_loss_bits`.
- [x] Xử lý và giải thích trường hợp không khả thi ($m > \ell$ thì $N(\ell) = 0$).
- [x] Thiết lập Lean 4 project (`lean-toolchain` + `lakefile.toml` trỏ Mathlib cùng phiên bản ổn định).
- [x] Trong `lean/InclusionExclusion.lean`, chứng minh **không `sorry`**:
  1. Bổ đề đếm xâu tránh tập ký tự $B$: `card_avoid`.
  2. Định lý bù trừ áp trực tiếp vào $m$ lớp ký tự **đôi một rời nhau** `C : Fin m → Finset α`:
     $$N(\ell) = \sum_{J \subseteq \text{Fin } m} (-1)^{|J|} \left(|\Sigma| - \sum_{j \in J} |C_j|\right)^\ell$$
  3. Mệnh đề giảm số lượng (T1): nếu $m \ge 1, \ell \ge 1$, tồn tại $i$ sao cho $C_i \neq \emptyset$, và $\exists i, C_i \neq \text{Finset.univ}$ (tức có một lớp thực sự nằm trong $\Sigma$) thì $N(\ell) < |\Sigma|^\ell$.
     - *Ghi chú:* giả thiết $\exists i, C_i \neq \text{Finset.univ}$ là cần thiết để tránh phản ví dụ suy biến $m = 1, C_0 = \text{univ}$ (khi đó mọi xâu đều thỏa nên $N(\ell) = |\Sigma|^\ell$). Với lớp ký tự thực tế (chữ thường, chữ số, ... là tập con thực sự của bảng chữ cái) giả thiết này luôn đúng.

**Kiểm chứng:**
```bash
pytest tests/test_counting.py
cd lean && lake build
```
*(và grep xác nhận không có `sorry` hay `axiom` tự chế trong `lean/`)*

**Prompt mẫu cho OpenCode:**
> Thực hiện Milestone M1 trong `plan.md`: mở rộng `core/counting.py` với `count_len_steps` và `policy_reduction` (kèm unit test). Hoàn thiện thư mục `lean/` với `lean-toolchain`, `lakefile.toml` và chứng minh trong `InclusionExclusion.lean` đúng công thức $N(\ell)$ cho các lớp ký tự rời nhau cùng mệnh đề $N(\ell) < |\Sigma|^\ell$, biên dịch sạch bằng `lake build` không dùng `sorry`.

---

### M2 — Lõi Ô-tô-mát: Aho–Corasick, DFA tích, Hopcroft & Matrix Exponentiation (T2, N1)
**Mục tiêu:** Tự cài đặt trọn bộ pipeline biên dịch chính sách ở T2 và đạt ngưỡng $\ell = 128$ dưới 1 giây ngay cả với nhiều chuỗi cấm và `r > 0`.

**File tạo/sửa:**
- `core/aho_corasick.py` (tự cài trie + failure links + output/forbidden state cho tập nhiều chuỗi cấm)
- `core/dfa.py` (lớp `PolicyDFA`: gộp ký tự tương đương, xây DFA tích `(class_mask, ac_state, last_group, run_len)`, **tối thiểu hóa Hopcroft** $\mathcal{O}(|Q||\Sigma|\log|Q|)$, tạo ma trận chuyển $A$ trên số nguyên lớn, **lũy thừa nhanh ma trận** $\mathcal{O}(|Q|^3\log\ell)$ và tính tổng $\sum_{\ell=lo}^{hi} \mathbf{e}_{q_0}^\top A^\ell \mathbf{f}$)
- `core/advanced.py` (cập nhật `Policy` hỗ trợ `bans: list[str]` đồng thời giữ tương thích ngược nếu truyền `ban: str`)
- `tests/test_automaton.py` (đối chiếu vét cạn với nhiều `bans`, kiểm chứng số đếm trước == sau Hopcroft, kiểm chứng `matrix_exp == dp`, benchmark $\ell = 128$ < 1s)

**Checklist:**
- [x] Cài `AhoCorasick` từ đầu (xử lý danh sách chuỗi rỗng, chuỗi trùng, chuỗi là tiền tố/chuỗi con của nhau, ký tự ngoài bảng chữ cái).
- [x] Nhóm ký tự tương đương theo `(lớp ký tự, có xuất hiện trong bất kỳ chuỗi cấm nào hay không)`.
- [x] Xây dựng DFA tích có xét `required_classes`, `max_run = r`, `bans`.
- [x] Cài thuật toán **Hopcroft** tối thiểu hóa DFA (từ bảng nhóm ký tự tương đương, lưu trọng số ký tự mỗi cạnh).
  - *Lưu ý:* chú ý tách ký tự khi có ràng buộc `run <= r` (mỗi cạnh có thể lặp đúng ký tự vừa chọn với trọng số 1, hoặc chọn ký tự khác trong cùng nhóm với trọng số `len(chars) - 1`). Đảm bảo bất biến này đúng 100% trước khi gộp lớp tương đương trong Hopcroft!
- [x] Cài `mat_mul` và `mat_pow` số nguyên lớn (tối ưu bỏ qua phần tử 0 vì ma trận $A$ thường rất thưa!) và mẹo cộng dồn $\ell_1..\ell_2$ bằng thêm 1 trạng thái hút/tích lũy hoặc nhân vector theo từng bước khi khoảng ngắn.
- [x] Kiểm thử vét cạn trên bảng chữ nhỏ với **nhiều chuỗi cấm cùng lúc** (vd `["aa", "ab", "ba"]`).
- [x] Đảm bảo `count(0, 128)` chạy **< 1 giây** cho chính sách tiêu biểu có `r=2` và `bans=["admin", "1234", "qwerty"]`.

**Kiểm chứng:**
```bash
pytest tests/test_automaton.py
```

**Prompt mẫu cho OpenCode:**
> Thực hiện Milestone M2 trong `plan.md`: tự cài `core/aho_corasick.py`, `core/dfa.py` (DFA tích với class mask, run length limit, Aho–Corasick; tối thiểu hóa Hopcroft có trọng số cạnh; lũy thừa nhanh ma trận số nguyên lớn) và cập nhật `core/advanced.py` để hỗ trợ danh sách nhiều chuỗi cấm `bans`. Viết `tests/test_automaton.py` đối chiếu vét cạn trước/sau Hopcroft, đối chiếu matrix exponentiation với DP, và kiểm tra thời gian $\ell=128$ dưới 1 giây.

---

### M3 — Sinh mật khẩu ngẫu nhiên đều, Rejection Sampling & Cụm từ tiếng Việt (F4, T3, N1)
**Mục tiêu:** Đảm bảo bộ sinh mật khẩu đều theo chứng minh T3, đối chiếu rejection sampling, vượt qua kiểm định $\chi^2$ (N1), và nâng cấp wordlist tiếng Việt chuẩn (F4).

**File tạo/sửa:**
- `core/sampling.py` (lấy mẫu đều lặp/không đệ quy trên `PolicyDFA` dùng bảng DP; `rejection_sample()` + `expected_rejection_tries()` để so sánh; `generate_passphrase()` từ file wordlist với `secrets`)
- `data/vi_wordlist.txt` (danh sách từ/âm tiết tiếng Việt không dấu chuẩn có $\ge 2048$ từ để mỗi từ $\ge 11$ bit, ghi nguồn/giấy phép trong `data/README.md`)
- `tests/test_sampling.py` (kiểm định $\chi^2$ trên các chính sách có $\le 10^4$ mật khẩu với seed cố định + so sánh số lần lặp thực nghiệm vs lý thuyết của rejection sampling)

**Checklist:**
- [x] `sample_uniform(policy, lo, hi, rng=None)` hỗ trợ cả `secrets` (production) lẫn `random.Random(seed)` (test tái lập).
- [x] Không dùng đệ quy sâu khi `hi=128`; xác thực không bao giờ lỗi `IndexError` ngay cả khi có nhiều chuỗi cấm & `r > 0`.
- [x] Cài `rejection_sample()` và hàm tính số lần lặp kỳ vọng $|\Sigma|^\ell / N(\ell)$ (dùng cho T3 & báo cáo).
- [x] Kiểm định $\chi^2$ (dùng `scipy.stats.chisquare` chỉ làm thống kê test, R1) cho ít nhất 5 chính sách khác nhau có $N \le 10^4$ (cả có `r`, có `bans`, và `lo < hi`), đảm bảo p-value hợp lý (vd $p > 0.01$ trên seed cố định).
- [x] Chuẩn bị `data/vi_wordlist.txt` (lọc sạch, không trùng lặp, ghi rõ nguồn + giấy phép + ngày truy cập vào `data/README.md`).
- [x] `generate_passphrase(num_words=6, separator="-", add_digit=False)` dùng `secrets.randbelow` (không bias modulo), trả về kèm entropy $\log_2(|W|^k)$ chính xác.

**Kiểm chứng:**
```bash
pytest tests/test_sampling.py
```

**Prompt mẫu cho OpenCode:**
> Thực hiện Milestone M3 trong `plan.md`: tạo `core/sampling.py` với `sample_uniform` trên `PolicyDFA` (không đệ quy), `rejection_sample` kèm tính số lần lặp kỳ vọng, và `generate_passphrase` dùng wordlist tiếng Việt lớn không bias. Chuẩn bị `data/vi_wordlist.txt` (ghi nguồn vào `data/README.md`). Viết `tests/test_sampling.py` gồm kiểm định $\chi^2$ trên các chính sách $\le 10^4$ mật khẩu và so sánh số lần lặp rejection sampling thực nghiệm với lý thuyết.

---

### M4 — Bộ lọc Bloom $10^7$ mật khẩu $\le 20\text{ MB}$ (F6, T4, N3)
**Mục tiêu:** Tự cài đặt Bloom filter hai đầu (Python builder + định dạng nhị phân gọn để extension TS/JS đọc cục bộ), chứng minh thực nghiệm N3 ($\ge 10^7$ phần tử, $\le 20\text{ MB}$, FPR khớp lý thuyết).

**Thông số thiết kế (chắc chắn $\le 20\text{ MB}$ cả hệ 10 lẫn hệ 2):**
- Với $n = 10{,}000{,}000$:
  - Chọn `m = 152_000_000` bit = `19,000,000` byte (**19.00 MB / 18.12 MiB**, còn dư 1 MB cho header/metadata/extension!)
  - Số hàm băm tối ưu: $k = \text{round}\left(\frac{m}{n}\ln 2\right) = \text{round}(15.2 \times 0.6931) = 11$
  - FPR lý thuyết: $p \approx \left(1 - e^{-kn/m}\right)^k = \left(1 - e^{-11/15.2}\right)^{11} \approx 0.00067644$ (**~0.067644%**, tức ~1/1478).
- Hash function dùng chung được giữa Python và TypeScript (tránh lệch bit!): **double hashing** với 2 giá trị 32-bit/64-bit từ **SHA-256** hoặc **MurmurHash3-x64-128** (hoặc WebCrypto/pure JS Murmur3/FNV+SHA256 đồng bộ!). *Lưu ý trong báo cáo T4:* giải thích rõ sai số của double hashing (Kirsch–Mitzenmacher 2006) so với giả thiết băm ngẫu nhiên độc lập lý tưởng!
- Format file nhị phân `bloom.bin`: Header cố định (vd 32 bytes: magic `PAFL`, version, `m_bits`, `k_hashes`, `n_items`, `hash_id`, `crc32`) + mảng bit raw bytes.

**File tạo/sửa:**
- `core/bloom.py` (tự cài `BloomFilter`: `optimal_params(n, max_bytes)`, `theoretical_fpr(m, k, n)`, `add`, `__contains__`, `save`, `load`, hash đồng bộ sang JS/TS)
- `experiments/build_bloom.py` (CLI xây dựng `bloom.bin` từ file danh sách mật khẩu công khai hoặc chế độ synthetic seed cố định để kiểm thử khi chưa tải dataset ngoài; đo FPR trên tập non-members tách rời)
- `tests/test_bloom.py` (test 0 false negative, test vector cross-check hash giữa Python & JS, test công thức $m, k$, test FPR trên tập lớn)

**Checklist:**
- [x] Cài `core/bloom.py` tự viết (không dùng `pybloom`/`bitarray` cho logic băm/chỉ số; dùng `bytearray` tiêu chuẩn).
- [x] Chốt hàm băm **tất định & đồng nhất** 100% giữa Python và TypeScript (kèm bộ test vector JSON trong `tests/fixtures/bloom_vectors.json`).
- [x] Thiết kế định dạng nhị phân `PAFL` có CRC-32 kiểm tra toàn vẹn.
- [x] Tải/chuẩn bị nguồn mật khẩu công khai cho $10^7$ mục (vd HIBP Pwned Passwords NTLM/SHA-1 subset hoặc RockYou/SecLists công khai — **ghi rõ nguồn, giấy phép, ngày truy cập vào `data/README.md`**, lưu binary/raw ở thư mục gitignored!).
- [x] Viết `experiments/build_bloom.py` xuất `bloom.bin` ($\le 20\text{ MB}$), đo: kích thước file thực tế, 0 false negative trên mẫu thành viên, FPR đo trên $\ge 10^6$ mật khẩu ngẫu nhiên không thuộc tập so với FPR lý thuyết.

**Kết quả thực đo (chi tiết trong `docs/bloom.md`):** `bloom.bin` 19.000.032 byte (19,000032 MB); `--demo-check` 10^7 thành viên synthetic + 2×10^6 non-member: 0/200.000 âm tính giả, 1.259 FP (`p̂=0,00062950`, `z=−2,55`, |z|≤4); nguồn RockYou 10^7 mục thực (SecLists, MIT, 2026-12-28): 0/100.000 âm tính giả, 642 FP/10^6 (`p̂=0,00064200`, `z=−1,32`, |z|≤4); JS (`extension/bloom.js`) đọc/kiểm CRC và tra cứu khớp 100% test vector.

**Kiểm chứng:**
```bash
pytest tests/test_bloom.py
python experiments/build_bloom.py --demo-check
```

**Prompt mẫu cho OpenCode:**
> Thực hiện Milestone M4 trong `plan.md`: tự cài `core/bloom.py` với thông số $m=152{,}000{,}000$ bit ($\approx 19\text{ MB}$), $k=11$, định dạng file `PAFL` có header + CRC32, hàm băm đồng nhất dễ port sang TypeScript (kèm test vector JSON). Viết `experiments/build_bloom.py` để xây filter từ file đầu vào (hoặc tạo tập synthetic $10^7$ có seed cố định để kiểm chứng quy mô/FPR) và viết `tests/test_bloom.py` kiểm chứng không có âm tính giả và FPR khớp lý thuyết.

---

### M5 — Mô hình Markov bậc $n$, Monte Carlo Dell'Amico–Filippone & So sánh `zxcvbn` (F5, T5, N2)
**Mục tiêu:** Xây dựng hoàn chỉnh bộ ước lượng độ đoán được bằng Markov + Monte Carlo có khoảng tin cậy, và thực nghiệm đối chứng với `zxcvbn` trên $\ge 10^5$ mật khẩu (N2).

**File tạo/sửa:**
- `core/markov.py` (mô hình Markov bậc $n$ tự cài đặt: huấn luyện với ký tự bắt đầu `<BOS>` / kết thúc `<EOS>`, Laplace/add-$\alpha$ smoothing & backoff, `log_prob(pw)`, `sample_password(rng)`, tính xác suất chính xác)
- `core/monte_carlo.py` (ước lượng số lần đoán theo **Dell'Amico & Filippone (2015)** trên mô hình Markov: trả về `guess_number`, `log10_guesses`, `variance`, `std_err`, `ci_95_low`, `ci_95_high`, `n_samples`; hỗ trợ cả so sánh với entropy lý thuyết $\log_2$ của chính sách!)
- `experiments/eval_strength.py` (huấn luyện Markov trên tập train, tách tập test $\ge 10^5$ mật khẩu theo seed cố định; chạy đồng thời Markov Monte Carlo + bộ heuristic cục bộ + `zxcvbn` làm đối chứng; tính tương quan hạng **Spearman $\rho$**, xuất top các ca lệch lớn nhất kèm phân tích, xuất CSV/JSON và biểu đồ đường cong đoán vs entropy lý thuyết)
- `tests/test_markov.py` (test tổng xác suất = 1 trên bảng chữ nhỏ, test ước lượng Monte Carlo không chệch trên bài toán nhỏ đếm được chính xác toàn bộ không gian, test tái lập với seed)

**Checklist:**
- [x] Cài `MarkovModel(order=n, alpha=...)` lưu/tải model JSON gọn.
- [x] Chia train/test chặt chẽ bằng hash xác định (không rò rỉ dữ liệu giữa tập huấn luyện và tập kiểm thử $10^5$ mật khẩu).
- [x] Cài `MonteCarloGuessEstimator` theo Dell'Amico & Filippone (2015): trả về ước lượng không chệch, phương sai mẫu, sai số chuẩn và khoảng tin cậy 95% xấp xỉ.
- [x] Kiểm thử toán học trên phân bố hữu hạn vét cạn được: tổng xác suất Markov chuẩn hóa và trung bình nhiều lần Monte Carlo hội tụ về hạng thực.
- [ ] Script `experiments/eval_strength.py` chạy trên $\ge 10^5$ mật khẩu, báo cáo Spearman $\rho$, phân tích ít nhất 3 nhóm trường hợp lệch lớn giữa Markov / heuristic và `zxcvbn` (vd: mật khẩu ngắn nhưng lạ, dài có cấu trúc ngày tháng/tên, chuỗi ngẫu nhiên ký tự đặc biệt). *(Chưa chạy: môi trường chưa cài `zxcvbn`; script đã có sẵn.)*

**Kiểm chứng:**
```bash
pytest tests/test_markov.py
python experiments/eval_strength.py --help
```

**Prompt mẫu cho OpenCode:**
> Thực hiện Milestone M5 trong `plan.md`: tự cài `core/markov.py` (Markov bậc $n$ với add-$\alpha$ smoothing và BOS/EOS) và `core/monte_carlo.py` (ước lượng số lần đoán Monte Carlo theo Dell'Amico & Filippone 2015 kèm phương sai và khoảng tin cậy 95%). Viết `tests/test_markov.py` kiểm chứng tổng xác suất = 1 và tính không chệch của Monte Carlo trên không gian nhỏ. Viết `experiments/eval_strength.py` để so sánh với `zxcvbn` trên $\ge 10^5$ mật khẩu (seed cố định), tính Spearman và xuất các ca lệch lớn.

---

### M6 — Mở rộng PIN & Mẫu mở khóa lưới $3 \times 3$ (F7, T6)
**Mục tiêu:** Hoàn thiện phân tích thống kê độ dài, entropy và kiểm chứng vét cạn cho mẫu mở khóa Android $3 \times 3$ và mã PIN có ràng buộc.

**File tạo/sửa:**
- `core/patterns.py` (hoặc mở rộng `core/advanced.py` và re-export):
  - `unlock_pattern_counts()` bằng QHĐ `(used_mask, last_node)` trả về chi tiết từng độ dài 1..9, tổng 4..9 = `389,112`, entropy từng độ dài và tổng.
  - `unlock_pattern_brute_check(max_len=...)` để đối chiếu vét cạn trong test.
  - `count_pins(min_len, max_len, no_repeat=False, no_adj_repeat=False, no_sequential=False, ban_years=False)` đếm chính xác mã PIN có ràng buộc (số nguyên lớn + entropy).
- `tests/test_patterns.py` (kiểm chứng `sum(counts[3:]) == 389112`, đối chiếu QHĐ với vét cạn, test từng loại ràng buộc PIN)

**Checklist:**
- [x] Đối chiếu QHĐ `unlock_pattern_counts()` với duyệt vét cạn DFS (đến độ dài 9 vẫn chạy nhanh chỉ mất vài giây hoặc tối thiểu đối chiếu đầy đủ 1..7 + tổng 389,112!).
- [x] Trả về cấu trúc có `by_length`, `total_4_to_9 = 389112`, `entropy_4_to_9`.
- [x] Đếm PIN có các tùy chọn ràng buộc thực tế và tính mức giảm entropy.
- [x] Giữ hàm `patterns()` cũ trong `core/advanced.py` tương thích ngược (trả về list 9 số).

**Kiểm chứng:**
```bash
pytest tests/test_patterns.py
```

**Prompt mẫu cho OpenCode:**
> Thực hiện Milestone M6 trong `plan.md`: tạo `core/patterns.py` chứa thống kê chi tiết mẫu mở khóa $3\times 3$ (kèm entropy, tổng 4–9 = 389112), hàm đối chiếu vét cạn DFS, và hàm đếm mã PIN theo nhiều ràng buộc (không lặp, không lặp kề, không dãy liên tiếp). Giữ tương thích ngược cho `patterns()` trong `core/advanced.py` và viết `tests/test_patterns.py`.

---

### M7 — Chuyển lớp dịch vụ API sang FastAPI (R2, R6, F1, F2, F4, F5, F7)
**Mục tiêu:** Thay `http.server` đơn luồng bằng **FastAPI** có Pydantic validation chặt chẽ, xử lý lỗi không crash (R6), CORS rõ ràng và tài liệu OpenAPI tự sinh.

**File tạo/sửa:**
- `api/__init__.py`, `api/schemas.py`, `api/main.py`
- `web/app.py` (có thể giữ wrapper gọi FastAPI qua `uvicorn` để không phá `run.bat`/`run.sh` cũ)
- `tests/test_api.py` (dùng `fastapi.testclient.TestClient`, test mọi endpoint + lỗi input sai định dạng)
- Cập nhật `test_web.py` nếu cần để không bị gãy.

**Endpoints đề xuất:**
- `GET /api/health`
- `POST /api/count` — nhận `{min, max, required, r, bans, alphabet_mode, custom_alphabet, speed}` → trả `count` (str), `entropy`, `steps` (nếu không có `r`/`bans`), `reduction`, `expected_crack_time` (an toàn không overflow), `presets` (online/GPU speeds), `dfa_stats` (`states_raw`, `states_min`, `elapsed_ms`)
- `POST /api/compare` — so sánh 2 chính sách A và B (tỷ số số mật khẩu, chênh lệch entropy, chênh lệch thời gian dò, chuỗi điểm theo từng độ dài để vẽ biểu đồ)
- `POST /api/sample` — sinh mật khẩu ngẫu nhiên đều thỏa chính sách
- `POST /api/passphrase` — sinh cụm mật khẩu tiếng Việt (`num_words`, `separator`, `add_digit`)
- `POST /api/markov/estimate` — ước lượng độ đoán bằng mô hình Markov + Monte Carlo (nếu model đã được build; nếu chưa có trả thông báo 503 thân thiện thay vì crash!)
- `POST /api/patterns` & `POST /api/pins` — thống kê mẫu mở khóa $3\times 3$ và đếm PIN

**Checklist:**
- [x] Mọi input sai định dạng (chuỗi rỗng, số âm, `min > max`, `hi > 128`, `speed <= 0`, JSON lỗi, body quá lớn) đều trả HTTP `400`/`422` kèm thông báo tiếng Việt dễ hiểu, không stack trace.
- [x] Tự động có Swagger docs tại `/docs`.
- [x] CORS chỉ bật cho localhost dev.
- [x] **Không** tạo endpoint nhận mật khẩu thô của người dùng để kiểm tra sức mạnh/Bloom (giữ đúng cam kết quyền riêng tư của Đề 15 — việc đánh giá 1 mật khẩu cụ thể chạy 100% ở client/extension!).
- [x] Mọi test API pass.

**Kiểm chứng:**
```bash
pytest tests/test_api.py
mypy api
```

**Prompt mẫu cho OpenCode:**
> Thực hiện Milestone M7 trong `plan.md`: xây dựng lớp API bằng FastAPI trong thư mục `api/` (`schemas.py`, `main.py`) với đầy đủ endpoint `/api/health`, `/api/count`, `/api/compare`, `/api/sample`, `/api/passphrase`, `/api/markov/estimate`, `/api/patterns`, `/api/pins`. Tuyệt đối không tạo endpoint nhận mật khẩu người dùng để đánh giá. Xử lý lỗi input chặt chẽ (R6) và viết `tests/test_api.py` bằng `TestClient`.

---

### M8 — Nâng cấp Tiện ích Trình duyệt sang TypeScript + Bloom Filter cục bộ (F3, F6, N3)
**Mục tiêu:** Biến `extension/` từ script demo 17 dòng thành tiện ích Manifest V3 hoàn chỉnh bằng **TypeScript**, phát hiện mẫu yếu đầy đủ, nhúng Bloom filter cục bộ ($\le 20\text{ MB}$), phản hồi `< 50 ms`/lần gõ và đảm bảo 0 outbound network request.

**File tạo/sửa:**
- `extension/package.json`, `extension/tsconfig.json`, `extension/vite.config.ts` (hoặc `esbuild` gọn nhẹ)
- `extension/src/bloomReader.ts` (đọc header `PAFL` + kiểm tra membership khớp 100% test vector JSON từ M4, dùng `ArrayBuffer`/`Uint8Array`, lazy-load & cache trong bộ nhớ)
- `extension/src/dictionary.ts` (từ điển cục bộ nhỏ gọn có mật khẩu/từ tiếng Việt & quốc tế phổ biến kèm rank)
- `extension/src/patterns.ts` (phát hiện: từ điển + leet đầy đủ + đảo ngược, **đồ thị bàn phím QWERTY** ngang/dọc/chéo/ngược, **ngày tháng hợp lệ** nhiều định dạng `ddmmyyyy`, `dd/mm/yyyy`, `yyyy-mm-dd`, `ddmmyy`, dãy lặp/tăng giảm)
- `extension/src/evaluator.ts` (ước lượng `log10(guesses)`, phân loại mức mạnh, giải thích chi tiết từng đoạn trùng, kiểm tra Bloom filter — fix triệt để bug tính charset từ `rest` thay vì chuỗi gốc!)
- `extension/src/popup.ts`, `extension/popup.html`, `extension/manifest.json` (giữ `content_security_policy` `connect-src 'none'`, bổ sung icon)
- `extension/tests/` (Vitest: test khớp `bloom_vectors.json`, test phát hiện từng mẫu yếu, benchmark tốc độ đánh giá `< 50 ms`/lần gõ)

**Checklist:**
- [x] Sửa bug từ `extension/check.js`: kiểm tra ngày lịch hợp lệ (từ chối `31/02/2025`), leet đa dạng, nhiều mẫu cùng lúc, không dùng biến DOM toàn cục.
- [ ] Xác minh chạy thực tế `bloomReader.ts` khớp 100% với `core/bloom.py` qua `tests/fixtures/bloom_vectors.json` (Vitest đã được thêm).
- [x] Build đọc `data/bloom.bin` hoặc `data/raw/bloom.bin`, từ chối file nguồn >20 MB và đóng gói Bloom cục bộ trong `bloom-data.js` (không copy bản nhị phân thừa vào `dist/`); nguồn hiện có là 19.000.032 byte.
- [ ] Benchmark thực tế: đánh giá mỗi lần gõ mật khẩu `< 50 ms` (test báo trung vị + p95 đã được thêm; chưa chạy trên máy này).
- [x] Giữ CSP `connect-src 'none'`, không khai báo host permissions, thêm kiểm tra tĩnh và hướng dẫn DevTools Network để xác nhận **0 request gửi ra ngoài**.

> Runtime pending: (chờ chạy trên máy có Node.js: `npm install && npm run typecheck && npm test && npm run build` + xác nhận DevTools Network). Trong môi trường hiện tại chưa có `node`/`npm`; các mục kiểm tra runtime/benchmark vẫn để mở.

**Kiểm chứng:**
```bash
cd extension && npm run typecheck && npm test && npm run build
```

**Prompt mẫu cho OpenCode:**
> Thực hiện Milestone M8 trong `plan.md`: chuyển `extension/` sang TypeScript + build sạch Manifest V3 (`esbuild` hoặc `vite`). Cài đặt `bloomReader.ts` khớp 100% `tests/fixtures/bloom_vectors.json` từ M4, `patterns.ts` (sửa bug ngày tháng, leet đầy đủ, bàn phím QWERTY, từ điển có rank), `evaluator.ts` (fix bug tính charset trên phần còn lại), `popup.ts`. Giữ `connect-src 'none'`, viết unit test + benchmark `< 50 ms`/keystroke.

---

### M9 — Nâng cấp Giao diện Web bằng React + TypeScript (F1, F2, F4, F5, F7, R2, R6)
**Mục tiêu:** Thay `web/index.html` vanilla inline JS bằng ứng dụng **React + TypeScript + Vite** rõ ràng, có giải thích bước tính, trực quan hóa và chạy cục bộ ổn định.

**File tạo/sửa:**
- `frontend/` (hoặc `web-ui/`): `package.json`, `tsconfig.json`, `vite.config.ts`, `src/`
  - `PolicyEditor.tsx` (soạn chính sách A/B: bảng chữ cái `ASCII_94`/`ASCII_95`/tùy chỉnh, độ dài, lớp bắt buộc, lặp `r`, **nhiều chuỗi cấm** dạng tag/chips, tốc độ dò + preset)
  - `CountingBreakdown.tsx` (hiển thị **bước tính bù trừ** từng số hạng, **mức giảm** so với chính sách chỉ quy định độ dài, stats DFA trước/sau Hopcroft)
  - `PolicyComparison.tsx` (so sánh A/B: tỷ số số mật khẩu, chênh lệch entropy, biểu đồ entropy theo độ dài bằng thư viện chart gọn nhẹ như Recharts/Chart.js)
  - `PasswordGenerator.tsx` (sinh mật khẩu đều theo chính sách + sinh cụm mật khẩu tiếng Việt có tùy chỉnh số từ/dấu phân cách/chữ số)
  - `LocalEvaluator.tsx` (tái sử dụng logic evaluator từ M8 để đánh giá mật khẩu **100% cục bộ trong trình duyệt**, KHÔNG gọi API!)
  - `MarkovAnalysis.tsx` (hiển thị đường cong đoán Markov vs entropy lý thuyết và kết quả so sánh `zxcvbn` từ JSON thực nghiệm)
  - `PinPatternLab.tsx` (trực quan lưới $3\times 3$, bảng thống kê 1..9, nhấn mạnh tổng 4–9 = `389,112`, đếm mã PIN có ràng buộc)
- Cấu hình build để FastAPI có thể serve static `dist/` (chạy 1 lệnh ở M12!) hoặc proxy dev.

**Checklist:**
- [ ] Giao diện tiếng Việt rõ ràng, responsive, không lỗi console.
- [ ] Mọi trạng thái loading / error hiển thị gọn gàng, không crash khi API trả 400/503.
- [ ] Không dùng anti-pattern `ent = []` như dict.
- [ ] Phần đánh giá mật khẩu cụ thể chạy **100% trong browser**, có ghi chú rõ và không gửi request nào khi gõ.

**Kiểm chứng:**
```bash
cd frontend && npm run typecheck && npm run build
```

**Prompt mẫu cho OpenCode:**
> Thực hiện Milestone M9 trong `plan.md`: xây dựng giao diện React + TypeScript + Vite trong `frontend/` gồm các component: soạn & so sánh chính sách A/B (nhiều chuỗi cấm, preset tốc độ, bước tính bù trừ, biểu đồ), sinh mật khẩu/cụm tiếng Việt, đánh giá mật khẩu 100% cục bộ (tái dùng logic TS từ `extension/src/`), phân tích Markov/zxcvbn, và phòng thí nghiệm PIN/mẫu mở khóa $3\times 3$. Cấu hình tích hợp static build với FastAPI.

---

### M10 — Hướng mở rộng bắt buộc: Mô hình PCFG (Weir et al., 2009)
**Mục tiêu:** Hoàn thành ít nhất 1 mục trong **Hướng mở rộng** của Đề 15 (bắt buộc cho đề mức `★★☆☆` khá để đạt điểm tối đa tiêu chí sản phẩm — trang 8 bộ đề).

*(Chọn **PCFG** làm chính vì gắn chặt với F5/T5/N2. Hướng #NFA FPRAS để làm bonus nếu còn thời gian.)*

**File tạo/sửa:**
- `core/pcfg.py` (tự cài bộ phân tích cấu trúc mật khẩu thành lớp `L` chữ thường, `U` chữ hoa, `D` chữ số, `S` ký tự đặc biệt — vd `Pass123!` → `U1 L3 D3 S1`; học xác suất các base structure $P(B)$ và xác suất đoạn con theo độ dài $P(s \mid \text{type}, \text{len})$; sinh/ước lượng xác suất và số lần đoán Monte Carlo)
- `experiments/compare_markov_pcfg.py` (chạy trên cùng tập train/test và seed với M5, so sánh **đường cong đoán** giữa Markov bậc $n$, PCFG và `zxcvbn`, xuất bảng & biểu đồ)
- `tests/test_pcfg.py` (kiểm chứng phân tích cấu trúc song ánh/tái tạo nguyên văn mật khẩu, kiểm chứng tổng xác suất hợp lệ, test tái lập)

**Checklist:**
- [x] Phân tích cấu trúc PCFG tách đúng `L/U/D/S` (và có thể tách ký tự đặc biệt/năm tùy chọn) sao cho nối các segment trả về đúng mật khẩu gốc.
- [x] Xử lý mật khẩu unseen (smoothing/backoff cho segment và base structure chưa gặp).
- [x] So sánh trực tiếp đường cong đoán (% mật khẩu bị đoán theo số lần đoán $10^k$) giữa Markov và PCFG trên cùng tập test, xuất biểu đồ PNG/SVG & JSON.
- [ ] *(Tùy chọn bonus nếu dư thời gian)*: `core/nfa_fpras.py` mô phỏng xấp xỉ đếm #NFA (Arenas et al., 2021).

**Kiểm chứng:**
```bash
pytest tests/test_pcfg.py
python experiments/compare_markov_pcfg.py --help
```

**Prompt mẫu cho OpenCode:**
> Thực hiện Milestone M10 trong `plan.md`: tự cài đặt mô hình PCFG (Weir et al., 2009) trong `core/pcfg.py` gồm phân tích cấu trúc L/U/D/S, học xác suất base structures và segments (có smoothing cho unseen), tính xác suất mật khẩu và ước lượng đường cong đoán. Viết `tests/test_pcfg.py` và `experiments/compare_markov_pcfg.py` để so sánh đường cong đoán với Markov trên cùng tập train/test.

---

### M11 — Kiểm thử nâng cao: Branch Coverage $\ge 85\%$, Hypothesis & Mutation Testing (R3)
**Mục tiêu:** Đáp ứng đầy đủ mọi tiêu chí kiểm thử bắt buộc của R3.

**File tạo/sửa:**
- `tests/test_properties.py` (**Hypothesis** property-based tests cho mọi bất biến toán học trong M2/T1–T6)
- Cập nhật các unit test còn thiếu để **độ phủ nhánh (branch coverage) của `core/` $\ge 85\%$** (mục tiêu $\ge 90\%$)
- `docs/testing_report.md` (báo cáo coverage, danh sách bất biến Hypothesis, **kết quả mutation testing** bằng `mutmut` trên ít nhất 1 mô-đun lõi kèm tỷ lệ đột biến bị phát hiện & phân tích các mutant sống sót)

**Kết quả kiểm chứng sau tối ưu M12 (2026-12-28):** `pytest --cov=core --cov-branch --cov-fail-under=85 --cov-report=term-missing` — **199 passed, 3 skipped**; line coverage `core/` **1,731/1,803 = 96.01%**; branch coverage **697/770 = 90.52%** (vượt ngưỡng R3 là 85%); coverage tổng hợp (combined) **94.36%**. Ba skip là cross-check Node.js tùy chọn trong `tests/test_bloom.py` (Node.js ≥18 không có trong `PATH`/`PASSAUDIT_NODE`); chi tiết xem `docs/testing_report.md`.

**Các bất biến bắt buộc cho Hypothesis:**
- **T1 (`counting`):** `count_len(s, req, l) == brute(s, req, l)` với $|Σ| \le 6, l \le 6$; `sum(count_len_steps) == count_len`; `count_len(s, req, l) <= s**l`; dấu bằng khi $m=0$, hoặc $m=1$, lớp duy nhất phủ $Σ$ và $l\ge1$; mọi trường hợp khác giảm nghiêm; bất biến hoán vị thứ tự `req`.
- **T2 (`dfa`, `aho_corasick`):** số từ chấp nhận bởi Aho–Corasick == `any(b in w for b in bans)`; số đếm trước Hopcroft == sau Hopcroft; số đếm matrix exponentiation == DP đệ quy; thêm chuỗi cấm mới không bao giờ làm *tăng* số mật khẩu hợp lệ.
- **T3 (`sampling`):** mọi mẫu từ `sample_uniform` đều hợp lệ theo checker độc lập và thuộc `[lo, hi]`.
- **T4 (`bloom`):** **không bao giờ có âm tính giả** với mọi tập phần tử ngẫu nhiên thêm vào.
- **T6 (`patterns`):** số lượng mẫu mở khóa độ dài $k$ khớp đếm vét cạn với $k \le 6$ và mọi ràng buộc PIN thỏa tính đơn điệu (thêm ràng buộc → số lượng không tăng).

**Kiểm chứng:**
```bash
pytest --cov=core --cov-branch --cov-fail-under=85 --cov-report=term-missing
mutmut run --max-children 1  # setup.cfg limits scope to core/counting.py
mutmut results --all true
```

**Prompt mẫu cho OpenCode:**
> Thực hiện Milestone M11 trong `plan.md`: viết `tests/test_properties.py` bằng Hypothesis kiểm chứng tất cả bất biến toán học T1–T6, bổ sung test để branch coverage của `core/` đạt $\ge 85\%$, chạy mutation testing (`mutmut`) trên ít nhất `core/counting.py` (và khuyến khích thêm `core/bloom.py`), rồi tổng hợp kết quả thực đo vào `docs/testing_report.md`.

---

### M12 — Profiling, Tối ưu Hiệu năng & Đóng gói Tái lập (R4, R7, R8)
**Mục tiêu:** Đo hiệu năng có hệ thống (median + IQR + cấu hình máy), chạy profiler tìm điểm nóng, có **ít nhất 1 vòng tối ưu trước/sau có số liệu**, script chạy lại toàn bộ thực nghiệm và Docker 1 lệnh.

**File tạo/sửa:**
- `experiments/benchmark.py` (ghi thông số CPU/RAM/OS/Python, lặp đủ số lần vd $R = 30$, báo cáo **median & IQR** cho: `counting` $\ell=128$, DFA DP đệ quy vs Hopcroft + Matrix Exp, Bloom lookup/build, Markov MC, Extension eval; lưu profile `cProfile` trước/sau)
- `experiments/run_all.py` (chạy lại toàn bộ thực nghiệm từ seed cố định và xuất toàn bộ bảng/biểu đồ vào `results/`)
- `Dockerfile`, `docker-compose.yml`, `.dockerignore` (multi-stage build frontend + FastAPI phục vụ API và static web)
- `run.bat`, `run.sh`, `run.ps1` (một lệnh chạy FastAPI + static frontend; tự build khi có Node/npm)
- `.gitignore` (bỏ qua binary/profile/artifact sinh trong `results/m12/`, chỉ để báo cáo nhẹ có thể được track)

**Kết quả đo M12 (2026-12-28):** máy Windows 11, CPython 3.14.4, Intel64 Family 6 Model 151, 12 logical CPU, RAM 16,890,322,944 bytes; Node/npm và Docker không có trong PATH. Với seed `20261228`, R=30: N1 `count_len(94, [26,26,10,32], 128)` max **0.0422 ms**; Bloom thiết kế 10M mục **19,000,032 / 20,000,000 bytes**. DFA đếm cùng kết quả trên policy thử nghiệm; median DP cũ **0.1996 ms**, auto sau tối ưu **0.1092 ms**, nhanh hơn **1.83×**. Full bảng/IQR và profile lưu trong `results/m12/before/`, `results/m12/after/`; lượt `run_all.py --quick` đã chạy xong. Rà soát trước commit ghi nhận 30 file, tổng 19,097,001 bytes (18.212 MiB); `bloom.bin` 19,000,032 bytes là file duy nhất >1 MiB. Các binary/profiles/biểu đồ/CSV/log và synthetic corpus đã được `.gitignore` loại khỏi Git; chỉ báo cáo `.md/.json` (và `.txt` nếu có) được giữ lại.

**Checklist:**
- [x] Ghi cấu hình CPU/RAM/OS/Python/Node trong JSON/Markdown (Node ghi `not installed`).
- [x] Báo cáo median và IQR (R=30 cho benchmark đầy đủ).
- [x] Thực hiện vòng tối ưu cost-based DP → sparse matrix, kiểm tra count không đổi và lưu cProfile trước/sau.
- [x] N1 $\ell=128 < 1\text{ s}$ và Bloom N3 $\le 20\text{ MB}$ đã đo đạt.
- [ ] Extension evaluation $< 50\text{ ms}$ chưa đo được do Node/npm vắng mặt.
- [ ] `docker compose up --build` chưa xác nhận được do Docker không có trong môi trường; Dockerfile/Compose và launcher đã được tạo.

**Kiểm chứng:**
```bash
python experiments/benchmark.py
python experiments/run_all.py --quick
docker build -t passaudit .
```

**Prompt mẫu cho OpenCode:**
> Thực hiện Milestone M12 trong `plan.md`: viết `experiments/benchmark.py` (lặp nhiều lần, median & IQR, ghi cấu hình máy, chạy `cProfile` và xuất bảng so sánh trước/sau của tối ưu Hopcroft + sparse matrix exponentiation), viết `experiments/run_all.py` với seed cố định, thêm `Dockerfile` + `docker-compose.yml` và cập nhật `run.bat`/`run.sh` để chạy cả web static + FastAPI bằng 1 lệnh.

---

### M13 — Tích hợp Liên tục GitHub Actions & Quy trình Kỹ thuật (R9)
**Mục tiêu:** Tự động kiểm tra toàn bộ code, coverage, kiểu tĩnh, extension/frontend và Lean 4 trên mỗi Pull Request.

**File tạo/sửa:**
- `.github/workflows/ci.yml`
  - Job `python`: cài deps, chạy `ruff` (nếu dùng), `mypy core api`, `pytest --cov=core --cov-branch --cov-fail-under=85`
  - Job `typescript`: cài deps, `tsc --noEmit` + `npm test` + `npm run build` cho `extension/` và `frontend/`
  - Job `lean`: cài `elan`, `cd lean && lake build`, kiểm tra không chứa `sorry` (và không thêm `axiom` ngoài ý muốn)
- `.github/pull_request_template.md` (checklist review theo R9)

**Checklist:**
- [x] Chạy trên cả `push` vào `main` và `pull_request`.
- [x] Cả 3 job (`python`, `typescript`, `lean`) được cấu hình cache (`pip`, `npm`, `lake`) để CI chạy nhanh.
- [x] Có bước fail rõ ràng nếu file `.lean` chứa từ khóa `sorry` (và chặn khai báo `axiom`).
- [x] Ghi hướng dẫn bật **Branch Protection** (yêu cầu CI xanh + $\ge 1$ review) vào `README.md`.

**Kiểm chứng:**
- Kiểm tra cú pháp YAML (hoặc chạy thử local từng lệnh trong workflow) và push branch mở PR xác nhận GitHub Actions xanh.

**Prompt mẫu cho OpenCode:**
> Thực hiện Milestone M13 trong `plan.md`: tạo `.github/workflows/ci.yml` gồm 3 job (`python` với mypy + pytest branch coverage $\ge 85\%$, `typescript` kiểm tra kiểu/test/build cho `extension/` và `frontend/`, `lean` chạy `lake build` và fail nếu có `sorry`), thêm `.github/pull_request_template.md` và bổ sung hướng dẫn PR review vào `README.md`.

---

### M14 — Tài liệu Toán học, Khung Báo cáo & Chuẩn bị Bảo vệ (M1–M7, R5, Mục 1.6, Phụ lục A)
**Mục tiêu:** Đồng bộ tài liệu và hoàn thiện hồ sơ nộp cuối kỳ (25–40 trang, gắn thẻ `v1.0`).

**File tạo/sửa:**
- `README.md` (hướng dẫn cài đặt, chạy 1 lệnh/Docker, load extension, chạy test, chạy benchmark, bảng đối chiếu F/T/N, quy trình PR)
- `docs/math_proofs.md` (đầy đủ M1–M7 & T1–T6: ánh xạ đối tượng thực tiễn–toán học, chứng minh bù trừ/mức giảm, DFA/Hopcroft/matrix exp, tính đều lấy mẫu, Bloom filter & vì sao là xấp xỉ, Monte Carlo không chệch & phương sai, QHĐ mẫu mở khóa, cận dưới/độ phức tạp #NFA là #P-khó, mô tả phần Lean 4)
- `docs/report_outline.md` (hoặc `report/main.tex` đúng 8 chương theo Phụ lục A, mục 25–40 trang, tách rõ 3 loại kết quả theo M5)
- `docs/demo_script.md` (kịch bản video demo **≤ 5 phút**: luồng chính + 1 ca kiểm chứng tính đúng + DevTools chứng minh 0 request)
- `docs/ai_declaration.md` (bảng khai báo sử dụng công cụ AI theo Mục 1.8: OpenCode, mục đích, phần chịu ảnh hưởng)
- Cập nhật bảng phân công thành viên + kiểm tra `data/README.md` đầy đủ nguồn/giấy phép/ngày truy cập.

**Checklist:**
- [x] Cập nhật README với cài đặt native/Docker, extension, test, benchmark, bảng F/T/N và quy trình PR.
- [x] Tạo `docs/math_proofs.md` cho M1–M7/T1–T6, trích dẫn tài liệu tham khảo và mô tả Lean 4.
- [x] Tạo khung báo cáo 8 chương theo Phụ lục A trong `docs/report_outline.md`, tách ba loại kết quả và bảng truy ngược output.
- [x] Tạo `docs/demo_script.md` giới hạn 5 phút và `docs/ai_declaration.md` theo Mục 1.8.
- [x] Tạo `docs/slides_outline.md` với slide 15 phút, demo, câu hỏi vấn đáp 10 phút và đề cử `v1.0`/các mục pending.
- [x] Kiểm tra `data/README.md` có nguồn, giấy phép, ngày truy cập và xử lý dữ liệu nhạy cảm.
- [ ] Điền tên/mã SV/chữ ký thành viên vào bảng phân công cuối; đã chừa trường ký tên trong khung báo cáo và khai báo AI.
- [ ] Mọi số liệu đưa vào báo cáo đều truy ngược được tới output của `experiments/run_all.py` (liêm chính học thuật Mục 1.8); khung đã quy định nguồn, còn cần ghép số liệu lúc hoàn thiện PDF.
- [ ] Hoàn thiện nội dung 25–40 trang theo 8 chương và thống nhất tài liệu tham khảo; khung hiện có 8 chương.
- [ ] Kiểm tra video demo ≤5 phút, slide bảo vệ 15 phút (và sẵn sàng vấn đáp 10 phút).
- [ ] Tạo tag git `v1.0` trên commit hoàn chỉnh cuối cùng sau khi CI xanh; đang pending vì Git/Docker/CI trên môi trường hiện tại chưa thể xác minh.

**Prompt mẫu cho OpenCode:**
> Thực hiện Milestone M14 trong `plan.md`: cập nhật `README.md` đầy đủ hướng dẫn cài đặt/chạy/kiểm thử/tái lập thực nghiệm, soạn `docs/math_proofs.md` trình bày chặt chẽ M1–M7 và T1–T6 (kèm trích dẫn), khung báo cáo 8 chương theo Phụ lục A trong `report/` (hoặc `docs/report_outline.md`), `docs/demo_script.md` ($\le 5$ phút) và `docs/ai_declaration.md`.

---

## 6. Thứ tự ưu tiên gợi ý (nếu thời gian gấp)

1. **Chặn trần điểm trước (bắt buộc):** `M0` → `M1` (Lean 4!) → `M2` → `M3` ($\chi^2$) → `M4` (Bloom 10M $\le 20\text{ MB}$) → `M5` (Markov + `zxcvbn` $10^5$)
2. **Đủ sản phẩm & tiện ích:** `M6` → `M7` (FastAPI) → `M8` (Extension TS + Bloom + `< 50 ms`) → `M9` (React UI)
3. **Đạt điểm tối đa tiêu chí sản phẩm & kỹ thuật:** `M10` (PCFG) → `M11` (Coverage 85%, Hypothesis, Mutation) → `M12` (Benchmark/Profiler/Docker) → `M13` (CI)
4. **Hoàn thiện hồ sơ nộp:** `M14` + tag `v1.0`
