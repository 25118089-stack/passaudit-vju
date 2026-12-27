# Khai báo sử dụng công cụ AI — Mục 1.8

Tài liệu này ghi rõ công cụ AI hỗ trợ, phạm vi sử dụng và trách nhiệm xác minh của con người. Công cụ AI không thay thế quy trình kiểm thử, kiểm chứng hoặc phê duyệt nội dung học thuật.

## Bảng khai báo

| Công cụ | Phiên bản / môi trường | Mục đích sử dụng | Phần chịu ảnh hưởng | Phê duyệt con người |
|---|---|---|---|---|
| OpenCode (mai-code-2-flash) | Phiên làm việc trong workspace PassAudit, 2026-12-28 | Lập luận tài liệu; rà soát kết quả output; soạn README, chứng minh, khung báo cáo, kịch bản demo/slides và khai báo AI | `README.md`: hướng dẫn, R8/R9, trạng thái pending; `plan.md`: checklist M14; `docs/math_proofs.md`: trình bày T1–T6; `docs/report_outline.md`: cấu trúc 8 chương/M5/M10/R5; `docs/demo_script.md`: luồng 5 phút và 0 request; `docs/slides_outline.md`: phân bổ slide và vấn đáp; `docs/ai_declaration.md`: mẫu khai báo | Thành viên đồ án rà soát công thức, nguồn trích dẫn, số liệu, phạm vi pending và commit |
| Công cụ AI trong IDE (nếu nhóm sử dụng) | Điền khi nộp | Điền chỗ: hoàn thành mã, sửa test, soạn văn bản | Điền file/function cụ thể | Điền người kiểm tra, ngày |

## Nguyên tắc sử dụng

1. AI chỉ được dùng làm trợ lý soạn thảo, phân tích hoặc kiểm tra; không thay quyền xác nhận học thuật của nhóm.
2. Mọi số liệu báo cáo phải đối chiếu tới script và JSON/MD/CSV trong `results/` hoặc test output đã lưu.
3. Không đưa mật khẩu thô hoặc dữ liệu nhạy cảm vào prompt nếu không cần thiết.
4. Không công nhận chứng minh Lean 4 khi chưa chạy `lake build` hoặc còn `sorry`.
5. Thành viên chịu trách nhiệm về phần triển khai, thực nghiệm và nội dung mà họ ký tên.

## Kiểm soát hiện hành

- Số liệu trong tài liệu M14 được tách thành xác định, thống kê và benchmark máy.
- `run_all.py` là nguồn pipeline thực nghiệm; kết quả N2 không được ghi là đạt nếu script bị skip.
- Node.js/Docker chưa được ghi là đã chạy khi môi trường thực tế không có executable.
- Git tag `v1.0` chỉ được tạo sau commit hoàn tất và CI xanh, không trên tài liệu thô chưa kiểm tra.

## Xác nhận của nhóm

| Thành viên | Phần chịu trách nhiệm | Đã kiểm tra lại AI output | Chữ ký / ngày |
|---|---|---|---|
| Điền tên 1 | Cơ sở toán và Lean | ☐ |  |
| Điền tên 2 | Dữ liệu và Bloom | ☐ |  |
| Điền tên 3 | Markov/PCFG | ☐ |  |
| Điền tên 4 | API/UI/extension | ☐ |  |
| Điền tên 5 | Test/CI/báo cáo | ☐ |  |
