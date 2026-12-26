# PassAudit (bản lõi)
Cần Python 3.10+, không cần thư viện ngoài.
- Test: `python3 test_counting.py`
- Web: Windows bấm đúp `run.bat`; macOS/Linux chạy `./run.sh`; mở http://127.0.0.1:8000
- Test web: `python3 test_web.py`
- Tiện ích: chrome://extensions → Developer mode → Load unpacked → thư mục `extension/`

## Ví dụ tính tay
Σ={a,b,1}, bắt buộc có chữ và số.
ℓ=3: 27 − 1 (không chữ) − 8 (không số) + 0 = 18. ℓ=2: 9 − 1 − 4 = 4. Tổng 22, H = log2 22 ≈ 4,459 bit.

## Chứng minh bù trừ
Gọi A_j là tập xâu độ dài ℓ không chứa ký tự lớp C_j. Cần đếm phần bù của ∪A_j.
Với J tập chỉ số, ∩_{j∈J} A_j gồm các xâu trên Σ \ ∪_{j∈J} C_j; vì các lớp rời nhau nên có (|Σ| − Σ|C_j|)^ℓ xâu.
Áp dụng nguyên lý bù trừ được N(ℓ).

## Khai báo AI
Công cụ: Claude. Mục đích: viết mã, test, Lean, ghi chú. Phần chịu ảnh hưởng: toàn bộ bản này. Nhóm cần cập nhật sau khi sửa.
