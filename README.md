# PassAudit — M1–M14

Ứng dụng phân tích không gian mật khẩu với FastAPI, giao diện React + TypeScript và tiện ích trình duyệt. Phiên bản nộp cuối kỳ: `v1.0` (chỉ gắn thẻ sau khi commit hoàn chỉnh và CI xanh).

Đánh giá một mật khẩu cụ thể chạy hoàn toàn trong trình duyệt/extension; mật khẩu không được gửi tới API. Tài liệu toán, khung báo cáo, demo và khai báo AI nằm tại `docs/`.

## Cài đặt native

Yêu cầu khuyến nghị:

- Python 3.10+ (đã kiểm thử 3.14.4);
- Node.js 20+ và npm cho frontend/extension;
- Docker Desktop/Engine nếu chạy container;
- Git nếu cần clone, PR và tag.

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS/Linux
# source .venv/bin/activate
python -m pip install -r requirements-dev.txt
cd frontend && npm install && npm run build
cd ..
python -m uvicorn api.main:app --host 127.0.0.1 --port 8000
```

Mở `http://127.0.0.1:8000`. Khi frontend chưa build, API docs vẫn chạy tại `/docs`.

## Chạy giao diện phát triển

Cần Python 3.10+ và Node.js/npm.

1. Cài frontend một lần: `cd frontend && npm install`
2. Khởi động API bằng `run.bat` (Windows), `./run.sh` (macOS/Linux), hoặc `powershell -ExecutionPolicy Bypass -File .\run.ps1` (Windows PowerShell), mặc định tại `http://127.0.0.1:8000`.
3. Trong terminal khác: `cd frontend && npm run dev`, rồi mở URL Vite hiển thị (mặc định `http://127.0.0.1:5173`). API và báo cáo thực nghiệm được proxy tới FastAPI.

## Chạy app hoàn chỉnh bằng một lệnh trên Windows PowerShell

Tại thư mục gốc repo, chạy:

```powershell
powershell -ExecutionPolicy Bypass -File .\run.ps1
```

`run.ps1` sẽ cài frontend dependencies nếu chưa có, build React/Vite thành `frontend/dist/`, khởi động FastAPI/Uvicorn, đợi health endpoint sẵn sàng rồi mở trình duyệt. Cần Python 3.10+ và Node.js 20+ cùng npm; có thể đặt biến môi trường `PORT` để đổi cổng. Nếu npm không có nhưng `frontend/dist/index.html` đã tồn tại, script dùng bundle đã build.

## Build giao diện để FastAPI phục vụ

```sh
cd frontend
npm install
npm run typecheck
npm run build
```

Sau đó khởi động FastAPI như bình thường và mở `http://127.0.0.1:8000`; ứng dụng lấy bundle từ `frontend/dist/`. Build trước khi khởi động tiến trình API để FastAPI gắn static assets. Khi chưa build, trang gốc hướng dẫn build và API docs vẫn dùng được.

## Chạy bằng Docker

```bash
docker compose up --build
```

Mặc định truy cập `http://127.0.0.1:8000`; đổi cổng bằng `PORT=8080 docker compose up --build`. Dừng bằng `docker compose down`. Dockerfile tự build frontend và chạy Uvicorn.

## Nạp extension

1. Chạy `cd extension && npm install && npm run build` nếu muốn build lại.
2. Mở `chrome://extensions` ở Chrome/Edge.
3. Bật **Developer mode**.
4. Chọn **Load unpacked** và chọn thư mục `extension/`.
5. Mở popup; trên DevTools Network, xác nhận đánh giá cục bộ không tạo outbound request.
6. Cài đặt CSP giữ `connect-src 'none'`; không cấp host permission ra ngoài.

## Thực nghiệm tái lập M12

Chạy nhanh với dữ liệu synthetic và seed cố định:

```bash
python experiments/run_all.py --quick
```

Chạy đầy đủ:

```bash
python experiments/run_all.py
```

Chế độ đầy đủ chạy M5/N2 với corpus cục bộ và **100.000 mẫu test**, cùng các thí nghiệm M10 và Bloom 10M. M5 cần corpus `data/raw/xato-net-10-million-passwords.txt` và package tùy chọn `zxcvbn`; nếu không có thì kết quả ghi rõ hạng mục bị bỏ qua. Kết quả, log và biểu đồ được ghi vào `results/m12/`. Benchmark độc lập (R=30, median/IQR, cấu hình máy và cProfile): `python experiments/benchmark.py`.

## Kiểm thử

- Backend: `mypy core api` và `python -m pytest --cov=core --cov-branch --cov-fail-under=85`
- Coverage `core/` đã đo: **branch coverage 90.52%** (697/770 nhánh, vượt ngưỡng R3 là 85%); **coverage tổng hợp (combined) 94.36%**. Hai số liệu này là hai chỉ số khác nhau.
- Extension: `cd extension && npm install && npx tsc --noEmit && npm test && npm run build`
- Frontend: `cd frontend && npm install && npx tsc --noEmit && npm test && npm run build`
- Lean 4: `cd lean && lake build` và xác nhận không còn `sorry`/`axiom` tùy chế.
- Nạp tiện ích thủ công: `chrome://extensions` → Developer mode → Load unpacked → thư mục `extension/`

## Hướng mở rộng bắt buộc M10 — PCFG

Đề mức `★★☆☆` yêu cầu ít nhất một hướng mở rộng để đạt điểm tối đa tiêu chí sản phẩm. PassAudit đã triển khai **PCFG theo Weir–Aggarwal–de Medeiros–Glodek (2009)** trong mô-đun cốt lõi, tách cấu trúc `L/U/D/S`, smoothing, xác suất segment/độ dài và đường cong đoán; triển khai được kiểm thử bằng unit test và script so sánh cùng seed với Markov.

Kết quả PCFG quick synthetic chỉ là kiểm chứng tích hợp. Nó **không thay thế** nghiệm thu M5/N2 cần corpus thật và ≥100.000 mật khẩu test cùng đối chứng `zxcvbn`. Trạng thái M10 hiện tại: đã triển khai; kết quả N2 full với corpus/zxcvbn vẫn **pending**.

## Dữ liệu, nguồn và giấy phép (R5)

Nguồn đầy đủ, checksum và ngày truy cập được ghi trong `data/README.md`. Bảng dưới đây tách dữ liệu đang dùng thật khỏi dữ liệu tổng hợp/synthetic:

| Dữ liệu | Trạng thái | Nguồn/giấy phép | Ngày truy cập | Ghi chú |
|---|---|---|---|---|
| `data/vi_wordlist.txt` | Đã nạp 2.583 từ | Việt WordList/Viet74K, GPL-2.0 | 2026-12-28 | Lọc NFD, `a-z`, loại trùng; dùng passphrase |
| `data/raw/rockyou.txt` | Tài liệu/đã tải, không commit | SecLists/MIT; dữ liệu gốc RockYou | 2026-12-28 | M4 có thể dùng 10 triệu mục; dữ liệu thô nhạy cảm, không commit |
| `data/raw/xato-net-10-million-passwords.txt` | Đã nạp/dùng làm corpus đối chứng; corpus không commit | SecLists/MIT/Xato | 2026-12-28 | Cần chạy full M5 với ≥100.000 test và zxcvbn; trạng thái N2: pending |
| Tập synthetic Bloom/M10 | Tổng hợp, có seed `20261228` | Sinh từ script trong repository | Không áp dụng nguồn bên ngoài | Không dùng thay thế corpus mật khẩu rò rỉ hoặc N2 full |

Mọi dữ liệu thô nhạy cảm nằm trong `data/raw/` hoặc được gitignore. Các báo cáo chỉ xuất kích thước, thống kê tổng hợp và không dán plaintext.

## Đối chiếu yêu cầu

| Nhóm | Mục | Trạng thái repo | Ghi chú bằng chứng |
|---|---|---|---|
| F1–F7 | Chính sách, so sánh, extension, sinh, Markov, Bloom, PIN/pattern | Phần lớn đã cài đặt | Xem API/frontend/extension và tests |
| T1–T6 | Bù trừ, DFA, mẫu đều, Bloom, MC, pattern | Đã mô tả/cài | `docs/math_proofs.md`; Lean và tests tương ứng |
| N1 | Đếm vét cạn, chiều dài, χ² | Đạt trong test hiện có | `docs/testing_report.md`, test suite |
| N2 | zxcvbn ≥100.000 | Chưa nghiệm thu đủ | `run_all.py` skip khi `zxcvbn`/corpus chưa có |
| N3 | Bloom 10M/20 MB và extension | Bloom quick/real đã có chứng minh; runtime Node/extension còn cần máy có Node | `docs/bloom.md`, `results/m12/bloom/build_report.json` |
| R3 | Coverage/mutation | Đạt mức hiện tại | `199 passed, 3 skipped`; combined 94.36%; branch 90.52%; mutmut `359/460 (78.04%)` |
| R4/R5 | Reproduce + nguồn dữ liệu | Đạt mức tài liệu | `data/README.md`, seed 20261228 |
| R7 | Chạy Docker/1 lệnh | Dockerfile có sẵn; chưa xác minh trên máy không có Docker | `docker-compose.yml`, `run.ps1` |
| R9 | CI/PR | Workflow cần kiểm tra trên GitHub sau commit | `.github/workflows/`/PR template |

## CI và quy trình Pull Request (R9)

GitHub Actions chạy các job `python`, `typescript` và `lean` khi có push lên `main` hoặc mở/cập nhật Pull Request. PR cần CI xanh và ít nhất một review được chấp thuận trước khi merge.

Để bật bảo vệ nhánh trên GitHub:

1. Mở **Settings → Rules → Rulesets** (hoặc **Branches → Branch protection rules**) và tạo rule áp dụng cho `main`.
2. Bật yêu cầu Pull Request trước khi merge và đặt **Required approvals** là `1` hoặc cao hơn.
3. Bật **Require status checks to pass** rồi chọn đủ các job `python`, `typescript`, `lean` sau khi workflow đã chạy ít nhất một lần.
4. (Khuyến nghị) Bật **Require conversation resolution** và yêu cầu nhánh cập nhật với `main` trước khi merge.
5. Lưu ruleset/rule. Có thể bật áp dụng cả với administrators nếu muốn không cho phép bypass.

PR mới dùng checklist ở `.github/pull_request_template.md`.

## Ví dụ tính tay
Σ={a,b,1}, bắt buộc có chữ và số.
ℓ=3: 27 − 1 (không chữ) − 8 (không số) + 0 = 18. ℓ=2: 9 − 1 − 4 = 4. Tổng 22, H = log2 22 ≈ 4,459 bit.

## Chứng minh bù trừ
Gọi A_j là tập xâu độ dài ℓ không chứa ký tự lớp C_j. Cần đếm phần bù của ∪A_j.
Với J tập chỉ số, ∩_{j∈J} A_j gồm các xâu trên Σ \ ∪_{j∈J} C_j; vì các lớp rời nhau nên có (|Σ| − Σ|C_j|)^ℓ xâu.
Áp dụng nguyên lý bù trừ được N(ℓ).

