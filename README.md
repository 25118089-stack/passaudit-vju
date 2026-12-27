# PassAudit

Ứng dụng phân tích không gian mật khẩu với FastAPI, giao diện React + TypeScript và tiện ích trình duyệt. Đánh giá mật khẩu trong giao diện web chạy hoàn toàn trong trình duyệt; nội dung không được gửi tới API.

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
- Nạp tiện ích thủ công: `chrome://extensions` → Developer mode → Load unpacked → thư mục `extension/`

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

