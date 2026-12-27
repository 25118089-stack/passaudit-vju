# Kịch bản video demo — tối đa 5 phút

## Chuẩn bị

- Chrome/Edge đã nạp extension Development mode từ thư mục `extension/`.
- FastAPI và frontend đã chạy tại `http://127.0.0.1:8000` hoặc dev server.
- Mở tab DevTools → Network, đóng hộp lọc request ngoại trừ `All`.
- Thời gian trình bày: 15 giây mở đầu, 3 phút luồng chính, 1 phút kiểm chứng, 30 giây kết thúc.

## 0:00–0:20 — Mục tiêu

“PassAudit đếm không gian chính sách, sinh mật khẩu đều, đánh giá cục bộ và kiểm tra Bloom; phần đánh giá mật khẩu không gửi dữ liệu qua API.”

## 0:20–1:30 — Luồng chính

1. Mở trang Policy Editor.
2. Chọn bảng chữ cái 94 ký tự, độ dài `lo=8`, `hi=12`, các lớp bắt buộc chữ thường/chữ hoa/số/ký tự đặc biệt.
3. Nhập chuỗi cấm như `password`, `1234`; chạy Count.
4. Chỉ ra `count`, bước bù trừ/mức giảm, entropy, thời gian dò và DFA trước/sau tối thiểu hóa.
5. Mở Password Generator; sinh 2–3 mật khẩu bằng `POST /api/sample` hoặc sinh giao diện; mô tả dùng DP/DFA nên mỗi kết quả theo phân phối đều.

## 1:30–2:20 — So sánh và dạng mẫu

1. Nhập chính sách A/B và mở Policy Comparison.
2. Chỉ ra tỷ số số lượng, chênh lệch entropy và hai đường theo độ dài.
3. Mở Pin/Pattern: chọn 3×3, chuyển đổi độ dài từ 4–9; nhấn mạnh tổng `389112` mẫu chỉ độ dài 4–9.

## 2:20–3:30 — Ca kiểm chứng tính đúng

Chọn chính sách nhỏ để biết kết quả tay:

- `Σ={a,b,1}`, ba ký tự, độ dài 3, bắt buộc chữ và số.
- Kết quả: `27 - 8 - 3^?`? Trên repo dùng công thức chuẩn: `27 - 1 - 8 + 0 = 18`.
- Giải thích: xâu độ dài 3 không chữ: `1`; không số: `8`; giao rỗng; phần hợp lệ `18`.
- Nhập hoặc gọi đếm và đối chiếu số `18`; nếu hệ hiển thị bước bù trừ thì trình chiếu từng số hạng.

## 3:30–4:20 — DevTools, Bloom và 0 request

1. Trước khi gõ mật khẩu, giữ tab Network mở và bật Preserve log.
2. Gõ `Password123!` vào Local Evaluator hoặc extension popup.
3. Luôn giữ kết quả evaluator mà không có `POST`/`GET` nào tới server; hiển thị Bloom lookup vẫn chỉ đọc dữ liệu nhúng cục bộ.
4. Chỉ ra extension manifest không khai báo host permission ngoài hoặc `connect-src 'none'`.

## 4:20–4:50 — Kết quả tái lập

Mở nhanh `results/m12/run_all.json` hoặc `run_all.md`:

- seed `20261228`;
- benchmark quick đã qua hoặc chỉ trạng thái thực tế của từng thí nghiệm;
- `docs/bloom.md` nêu real 10M hoặc ghi rõ quick synthetic;
- coverage/mutation trong `docs/testing_report.md`.

## 4:50–5:00 — Kết luận

“PassAudit tách rõ đếm xác định, kết quả thống kê và benchmark máy; repo cung cấp seed, script và output để người xem tái lập.”

## Biên tập

- Không xuất mật khẩu thật hoặc dữ liệu rò rỉ thô.
- Không ghi phí overlay DevTools che kết quả.
- Dừng clip ở 4:55–5:00 để sai lệch phân loại thời lượng vẫn ≤5 phút.
- Lưu video ở định dạng MP4, ghi tên phiên bản `v1.0-demo.mp4` và checksum nếu nộp.
