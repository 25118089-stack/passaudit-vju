# Quyền riêng tư và kiểm tra không phát sinh network

- Popup chỉ chạy `popup.js`, CSS, icon và `bloom-data.js` được đóng gói cùng extension.
- Mật khẩu không được ghi vào storage, console, telemetry hay request. Bloom được đọc từ dữ liệu nhúng trong script nội bộ; code extension không gọi `fetch`, XHR, WebSocket hoặc API mạng.
- `manifest.json` khóa `connect-src 'none'`; extension không khai báo host permissions.
- Bloom là phép kiểm tra xác suất: kết quả có thể dương tính giả, và kết quả âm tính không chứng minh mật khẩu chưa từng bị lộ.
- File nhị phân `bloom.bin` gốc là **19.000.032 byte** (≤20 MB theo N3). `bloom-data.js` mã hóa dữ liệu thành base64 để nạp cục bộ dưới `connect-src 'none'`, nên phần dữ liệu này nặng khoảng **25,3 MB**. Nếu cần tối ưu tốc độ mở popup/kích thước đóng gói, có thể cân nhắc nới CSP thành `connect-src 'self'` rồi đọc trực tiếp `bloom.bin`; thay đổi đó làm mức cô lập mạng kém chặt hơn và hiện chưa được áp dụng.

## Kiểm tra thủ công bằng Chrome DevTools

1. Chạy `npm run build`, mở `chrome://extensions`, bật Developer mode và chọn **Load unpacked** trỏ tới `extension/dist`.
2. Mở popup, nhấp phải → **Inspect popup**. Trong DevTools mở **Network**, bật **Preserve log**, xóa log và nhập/xóa nhiều mật khẩu.
3. Chọn bộ lọc **All** (không chỉ Fetch/XHR). Danh sách phải không có request; nếu chỉ thấy `chrome-extension://...` khi tải asset, đó là tài nguyên nội bộ, không phải outbound request.
4. Trong **Console**, có thể xác nhận CSP hoạt động: `fetch('https://example.invalid/')` phải bị chặn bởi `connect-src 'none'`. Không thử với mật khẩu thật; không cần gửi dữ liệu kiểm thử đi đâu.
5. Xem `chrome://extensions` → extension → **Inspect views** và kiểm tra không có host permissions. Không cấp quyền bổ sung.

## Kiểm tra tự động

`npm test` so khớp thuật toán PAFL với `tests/fixtures/bloom_vectors.json`; CSP và không có host permissions nằm trong manifest. Build chỉ đóng gói file dữ liệu, không tải dữ liệu từ mạng. Cần xác nhận Network trong trình duyệt mục tiêu trước khi tuyên bố kiểm chứng runtime tuyệt đối.
