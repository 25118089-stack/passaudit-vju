# PassAudit

Ứng dụng phân tích không gian mật khẩu với FastAPI, giao diện React + TypeScript và tiện ích trình duyệt. Đánh giá mật khẩu trong giao diện web chạy hoàn toàn trong trình duyệt; nội dung không được gửi tới API.

## Chạy giao diện phát triển

Cần Python 3.10+ và Node.js/npm.

1. Cài frontend một lần: `cd frontend && npm install`
2. Khởi động API bằng `run.bat` (Windows) hoặc `./run.sh` (macOS/Linux), mặc định tại `http://127.0.0.1:8000`.
3. Trong terminal khác: `cd frontend && npm run dev`, rồi mở URL Vite hiển thị (mặc định `http://127.0.0.1:5173`). API và báo cáo thực nghiệm được proxy tới FastAPI.

## Build giao diện để FastAPI phục vụ

```sh
cd frontend
npm install
npm run typecheck
npm run build
```

Sau đó khởi động FastAPI như bình thường và mở `http://127.0.0.1:8000`; ứng dụng lấy bundle từ `frontend/dist/`. Build trước khi khởi động tiến trình API để FastAPI gắn static assets. Khi chưa build, trang gốc hướng dẫn build và API docs vẫn dùng được.

## Kiểm thử

- Backend: `python -m pytest tests -q` và `python test_web.py`
- TypeScript/frontend: `cd frontend && npm run typecheck && npm run build`
- Tiện ích: `chrome://extensions` → Developer mode → Load unpacked → thư mục `extension/`

## Ví dụ tính tay
Σ={a,b,1}, bắt buộc có chữ và số.
ℓ=3: 27 − 1 (không chữ) − 8 (không số) + 0 = 18. ℓ=2: 9 − 1 − 4 = 4. Tổng 22, H = log2 22 ≈ 4,459 bit.

## Chứng minh bù trừ
Gọi A_j là tập xâu độ dài ℓ không chứa ký tự lớp C_j. Cần đếm phần bù của ∪A_j.
Với J tập chỉ số, ∩_{j∈J} A_j gồm các xâu trên Σ \ ∪_{j∈J} C_j; vì các lớp rời nhau nên có (|Σ| − Σ|C_j|)^ℓ xâu.
Áp dụng nguyên lý bù trừ được N(ℓ).

