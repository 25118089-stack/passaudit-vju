## Tóm tắt

<!-- Mô tả ngắn gọn thay đổi và lý do. -->

## Checklist review (R9)

- [ ] Thay đổi nằm trong phạm vi PR; đã tự review diff và cập nhật tài liệu cần thiết.
- [ ] Python: `mypy core api` và pytest branch coverage (`--cov-fail-under=85`) xanh.
- [ ] TypeScript: typecheck, `npm test` và build xanh cho `extension/` và `frontend/`.
- [ ] Lean: `lake build` xanh; không có `sorry` hoặc khai báo `axiom` ngoài ý muốn.
- [ ] CI GitHub Actions xanh trên PR.
- [ ] Đã kiểm tra các trường hợp lỗi/biên liên quan; không làm lộ dữ liệu nhạy cảm.
- [ ] Có ít nhất một reviewer độc lập; đã xử lý feedback và hội thoại review.

## Kiểm thử thủ công (nếu có)

<!-- Ghi lệnh/kết quả kiểm thử thủ công hoặc N/A. -->
