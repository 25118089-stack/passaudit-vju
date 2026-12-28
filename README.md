# PassAudit — Đánh giá chính sách mật khẩu bằng phép đếm

Ứng dụng PassAudit thuộc Đề tài 15 — bộ đề bài tập lớn Học phần Toán rời rạc, Trường Đại học Việt Nhật (VJU). Dự án mô hình hóa chính sách mật khẩu như một ngôn ngữ xâu, sử dụng bù trừ, DFA/Aho–Corasick, mẫu ngẫu nhiên, Bloom filter, Markov/Monte Carlo, PCFG và thống kê PIN/mẫu mở khóa.

Hệ thống gồm FastAPI, React + TypeScript, tiện ích trình duyệt Manifest V3 và lõi thuật toán Python tự cài đặt. Đánh giá mật khẩu cụ thể chạy 100% trên máy người dùng; web và extension không gửi mật khẩu thô tới API.

> Phiên bản nộp: `v1.0` — tài liệu nguồn: `Bộ đề bài tập lớn Toán rời rạc – Trường Đại học Việt Nhật, tháng 12/2026`.

## Nội dung chính

- Đếm chính xác số mật khẩu hợp lệ theo độ dài, lớp ký tự bắt buộc, giới hạn chuỗi lặp và nhiều chuỗi cấm.
- Tính entropy lý thuyết, bước tính bù trừ, thời gian dò và so sánh hai chính sách.
- Sinh mật khẩu đều theo không gian chính sách và sinh cụm từ tiếng Việt.
- Ước lượng độ mạnh bằng Markov, Monte Carlo và mô hình PCFG.
- Kiểm tra mật khẩu đã lộ bằng Bloom filter nhúng cục bộ.
- Đếm PIN và mẫu mở khóa lưới 3×3.
- Chứng minh Lean 4, unit/property/mutation test, benchmark, Docker và GitHub Actions.

## Yêu cầu môi trường

### Chạy native

- Python 3.10 trở lên (đã kiểm thử Python 3.14.4).
- Node.js 20 trở lên và npm cho frontend/extension.
- Git để clone, Pull Request và gắn thẻ.
- Docker Desktop/Engine là tùy chọn.

### Dữ liệu và dữ liệu nhạy cảm

- `data/vi_wordlist.txt`: wordlist tiếng Việt đã lọc, dùng cho passphrase.
- `data/raw/`: thư mục dữ liệu thô; không commit dữ liệu mật khẩu nhạy cảm.
- `data/raw/rockyou.txt`: dữ liệu tài liệu/đã tải, không commit.
- `data/raw/xato-net-10-million-passwords.txt`: corpus đối chứng M5/N2 nếu có.
- Ghi nguồn, checksum, giấy phép và ngày truy cập trong `data/README.md`.

## Cài đặt nhanh trên Windows

Từ thư mục gốc:

```powershell
python -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
```

## Chạy ứng dụng

### Cách 1 — một lệnh trên Windows PowerShell

```powershell
powershell -ExecutionPolicy Bypass -File .\run.ps1
```

Script tự:

1. cài frontend dependencies nếu cần;
2. build React/Vite vào `frontend/dist/`;
3. khởi động FastAPI/Uvicorn;
4. đợi `/api/health`; và
5. mở trình duyệt.

Có thể đổi cổng bằng:

```powershell
$env:PORT="8080"
powershell -ExecutionPolicy Bypass -File .\run.ps1
```

### Cách 2 — backend và frontend phát triển riêng

Terminal 1:

```bash
python -m uvicorn api.main:app --host 127.0.0.1 --port 8000
```

Terminal 2:

```bash
cd frontend
npm install
npm run dev
```

Mặc định:

- Web app/FastAPI: `http://127.0.0.1:8000`
- API docs: `http://127.0.0.1:8000/docs`
- Vite dev server: `http://127.0.0.1:5173`

Chạy hoàn toàn bằng các script có sẵn:

- Windows: `run.bat`
- Linux/macOS: `./run.sh`
- PowerShell: `run.ps1`

### Cách 3 — Docker

```bash
docker compose up --build
```

Mặc định truy cập `http://127.0.0.1:8000`. Đổi cổng:

```bash
PORT=8080 docker compose up --build
```

Dừng:

```bash
docker compose down
```

Dockerfile build frontend bằng Node 20 rồi chạy FastAPI bằng Python 3.12.

## Cấu trúc thư mục

```text
core/          Lõi đếm, DFA, Aho–Corasick, Bloom, Markov, MC, PCFG
api/           FastAPI, Pydantic schema và endpoint REST
frontend/      React + TypeScript + Vite
extension/     Tiện ích Chrome/Edge Manifest V3 bằng TypeScript
data/          Wordlist và tài liệu nguồn dữ liệu
docs/          Chứng minh, báo cáo, slide, Bloom, khai báo AI
experiments/   Script thực nghiệm, benchmark và sinh Bloom
lean/          Chứng minh Lean 4
mutants/       Dữ liệu/test phục vụ mutation testing
tests/         Unit, property và API test
results/m12/   Kết quả benchmark và thực nghiệm có thể tái lập
```

## Cài tiện ích trình duyệt

```bash
cd extension
npm install
npm run build
```

Sau đó:

1. Mở `chrome://extensions` trong Chrome hoặc trang quản lý tiện ích tương ứng trong Edge.
2. Bật **Developer mode**.
3. Chọn **Load unpacked**.
4. Chọn thư mục `extension/`.
5. Mở popup để kiểm tra đánh giá cục bộ.

Tiện ích giữ CSP `connect-src 'none'`, không khai báo host permission ra ngoài và không gửi mật khẩu vào mạng.

## Thực nghiệm tái lập

Chạy thực nghiệm nhanh với dữ liệu synthetic và seed cố định:

```bash
python experiments/run_all.py --quick
```

Chạy đầy đủ:

```bash
python experiments/run_all.py
```

Quick mode dùng dữ liệu synthetic để smoke-test; không thay thế nghiệm thu bằng corpus thực. Full mode yêu cầu:

- corpus M5/N2; và
- gói `zxcvbn` nếu cần chạy đối chứng;
- ít nhất 100.000 mẫu test theo yêu cầu N2.

Kết quả ghi vào `results/m12/`. Benchmark độc lập:

```bash
python experiments/benchmark.py
```

Seed chuẩn: `20261228`. Báo cáo benchmark ghi median, IQR R=30, cấu hình máy và cProfile trong `results/m12/`.

## Kiểm thử

### Backend và lõi

```bash
python -m mypy core api
python -m pytest --cov=core --cov-branch --cov-fail-under=85
```

Kết quả kiểm chứng gần nhất:

- `199 passed, 3 skipped`;
- branch coverage `core/`: `90.52%` (`697/770` nhánh);
- combined coverage: `94.36%`;
- mutation testing `core/counting.py`: `359/460` mutant bị phát hiện (`78.04%`).

Ba test Bloom bị skip khi máy không có Node.js trong `PATH`. Chúng là cross-check JS, không làm sai kết quả lõi Python.

### Frontend

```bash
cd frontend
npm install
npx tsc --noEmit
npm test
npm run build
```

### Extension

```bash
cd extension
npm install
npm run typecheck
npm test
npm run build
```

### Lean 4

```bash
cd lean
lake build
```

Tệp chính thức không còn `sorry`/`axiom` tùy chế. CI cũng kiểm tra trạng thái này.

## Các API chính

| Endpoint | Chức năng |
|---|---|
| `GET /api/health` | Kiểm tra trạng thái dịch vụ |
| `POST /api/count` | Đếm mật khẩu, entropy, bước tính, thời gian dò |
| `POST /api/compare` | So sánh hai chính sách |
| `POST /api/sample` | Sinh mật khẩu ngẫu nhiên đều |
| `POST /api/passphrase` | Sinh cụm mật khẩu tiếng Việt |
| `POST /api/markov/estimate` | Ước lượng Markov/Monte Carlo |
| `POST /api/patterns` | Thống kê mẫu mở khóa 3×3 |
| `POST /api/pins` | Đếm PIN theo ràng buộc |

API không nhận mật khẩu thô để đánh giá sức mạnh; phần đánh giá riêng tư nằm trong frontend và extension.

## Đối chiếu yêu cầu đề tài

### Chức năng F1–F7

| Mục | Trạng thái | Minh chứng |
|---|---|---|
| F1 — Chính sách, đếm, entropy, tùy chỉnh | Đã triển khai | `core/counting.py`, `api/`, `frontend/src/PolicyEditor.tsx` |
| F2 — So sánh chính sách và thời gian dò | Đã triển khai | `api/main.py`, `frontend/src/PolicyComparison.tsx` |
| F3 — Evaluator tiện ích cục bộ | Đã triển khai; runtime cần Node thực tế | `extension/src/` |
| F4 — Sinh mật khẩu đều/cụm tiếng Việt | Đã triển khai | `core/sampling.py`, `frontend/src/PasswordGenerator.tsx` |
| F5 — Markov/Monte Carlo | Đã triển khai lõi và quick test | `core/markov.py`, `core/monte_carlo.py` |
| F6 — Bloom filter cục bộ | Đã triển khai | `core/bloom.py`, `extension/src/bloomReader.ts` |
| F7 — PIN và mẫu mở khóa | Đã triển khai | `core/patterns.py`, `frontend/src/PinPatternLab.tsx` |

### Thuật toán và chứng minh T1–T6

| Mục | Trạng thái | Minh chứng |
|---|---|---|
| T1 — Bù trừ | Đã triển khai và kiểm chứng | `core/counting.py`, `lean/InclusionExclusion.lean` |
| T2 — Aho–Corasick, DFA, Hopcroft, ma trận | Đã triển khai | `core/aho_corasick.py`, `core/dfa.py` |
| T3 — Sinh đều và rejection sampling | Đã triển khai | `core/sampling.py`, test chi-square |
| T4 — Bloom filter | Đã triển khai | `core/bloom.py`, `docs/bloom.md` |
| T5 — Monte Carlo trên Markov | Đã triển khai | `core/monte_carlo.py`, test Markov |
| T6 — PIN/mẫu mở khóa | Đã triển khai | `core/patterns.py`; tổng mẫu 4–9: `389.112` |

### Tiêu chí dữ liệu N1–N3

| Mục | Trạng thái | Ghi chú |
|---|---|---|
| N1 — Vét cạn nhỏ và χ² | Đạt trong test hiện có | `|Σ| ≤ 6, ℓ ≤ 7`; chi-square bằng seed cố định |
| N2 — zxcvbn trên ≥100.000 mật khẩu | Chưa nghiệm thu đủ | Cần corpus thật và gói `zxcvbn`; hiện ghi `pending` |
| N3 — Bloom 10 triệu/≤20 MB | Thiết kế và kết quả quick/real đã đạt | File thực tế `19.000.032 bytes`; benchmark extension còn pending |

### Quy định chung R1–R9

- **R1 — Tự cài lõi:** đạt; thư viện ngoài chỉ dùng cho API/thống kê/đối chứng.
- **R2 — 3 lớp:** đạt; `core/`, `api/`, `frontend/` và `extension/` tách biệt.
- **R3 — Kiểm thử:** đạt ngưỡng 85%; property và mutation test đã có.
- **R4 — Tái lập:** đã có README, requirements, script seed và Docker.
- **R5 — Dữ liệu:** đã ghi nguồn trong `data/README.md`; dữ liệu nhạy cảm không commit.
- **R6 — Xử lý lỗi/giải thích:** đạt ở API và giao diện; schema Pydantic kiểm tra input.
- **R7 — Chạy một lệnh/Docker:** script và Dockerfile đã có; cần xác minh trên máy có Docker.
- **R8 — Benchmark:** median/IQR R=30, cProfile, machine config và tối ưu trước/sau đã có.
- **R9 — CI/PR:** workflow và PR template đã chuẩn bị; cần CI xanh và review trên GitHub sau commit.

Trạng thái không thể xác nhận theo máy hiện tại sẽ được ghi rõ trong báo cáo thay vì suy diễn là đã đạt.

## Hướng mở rộng bắt buộc

Dự án đã triển khai **PCFG theo Weir–Aggarwal–de Medeiros–Glodek (2009)**:

- phân tích cấu trúc `L/U/D/S`;
- smoothing/backoff cho segment và base structure;
- ước lượng xác suất và đường cong đoán;
- so sánh cùng seed với Markov.

Xem `core/pcfg.py`, `experiments/compare_markov_pcfg.py` và `results/m12/m10/`.

Kết quả PCFG quick synthetic chỉ là kiểm chứng tích hợp. Nó không thay kết quả N2 trên corpus thật.

## CI và quy trình Pull Request

Workflow GitHub Actions chạy các job:

- `python`: pytest, coverage, mypy;
- `typescript`: TypeScript check và test/build của frontend/extension;
- `lean`: `lake build` và kiểm tra không có `sorry` tự ý.

Quy trình merge:

1. tạo nhánh riêng;
2. commit và mở Pull Request;
3. chạy CI xanh;
4. ít nhất một thành viên khác review;
5. merge vào `main`;
6. gắn thẻ `v1.0` khi hồ sơ hoàn tất.

## Tài liệu nộp

- `docs/report_outline.md`: khung báo cáo 25–40 trang.
- `docs/math_proofs.md`: chứng minh và công thức toán.
- `docs/testing_report.md`: coverage, property và mutation test.
- `docs/bloom.md`: thiết kế và kết quả Bloom.
- `docs/demo_script.md`: kịch bản demo.
- `docs/slides_outline.md`: dàn slide bảo vệ.
- `docs/ai_declaration.md`: khai báo sử dụng AI.
- `data/README.md`: nguồn dữ liệu.

Hồ sơ nộp theo yêu cầu chung gồm PDF báo cáo, link Git, bản nén chạy được, video demo ≤5 phút, slide bảo vệ và bảng phân công có chữ ký.
