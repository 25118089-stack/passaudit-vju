# Khung báo cáo đồ án — 8 chương (25–40 trang)

Tài liệu này là khung bắt buộc để hoàn thiện `report/main.tex` hoặc sao sang PDF. Dùng tài liệu tham khảo thống nhất IEEE hoặc APA; khuyến nghị IEEE cho phần công nghệ/công thức.

## Danh mục 8 chương

### Chương 1 — Giới thiệu và phát biểu bài toán
- bối cảnh kiểm tra chính sách và riêng tư cục bộ;
- mục tiêu: đếm chính xác, sinh đều, mô hình đoán, Bloom, PIN/pattern;
- phạm vi F1–F7, T1–T6, N1–N3, R1–R9;
- cấu trúc báo cáo và định nghĩa các thuật ngữ.

### Chương 2 — Tổng quan và cơ sở lý thuyết
- ánh xạ bảng chữ cái/độ dài/chính sách sang tập xâu và ngôn ngữ;
- bù trừ, DFA, Hopcroft, ma trận, mẫu đều, Bloom, Markov/MC, #P;
- các công trình tham chiếu trong `docs/math_proofs.md`.

### Chương 3 — Phân tích yêu cầu, kiến trúc và thiết kế
- use case F1–F7;
- kiến trúc `core → api → frontend/extension`;
- định dạng dữ liệu, API, CSP, quyền riêng tư;
- mô hình rủi ro và xử lý lỗi input.

### Chương 4 — Thiết kế và cài đặt thuật toán
- T1–T6, chi tiết tự cài; trích đoạn Lean 4;
- **Hướng mở rộng bắt buộc M10 — PCFG:** Đề mức `★★☆☆` yêu cầu ít nhất một hướng mở rộng để đạt điểm tối đa tiêu chí sản phẩm; repo đã triển khai PCFG theo Weir–Aggarwal–de Medeiros–Glodek (2009), tách `L/U/D/S`, smoothing và đường cong đoán. Kết quả quick synthetic chỉ là kiểm chứng tích hợp, không thay N2 full;
- định dạng Bloom `PAFL`, hash đồng nhất Python/JS;
- link đến tệp mã nguồn, không paste toàn bộ mã.

### Chương 5 — Kiểm thử và thực nghiệm
Tách tối thiểu ba loại kết quả:

**A. Kết quả xác định / chính xác**
- bù trừ đối chiếu brute-force `Σ ≤ 6, ℓ ≤ 7`;
- DFA/DP/matrix trước/sau Hopcroft;
- PIN/mẫu mở khóa: tổng 4–9 = `389112`;
- unit/property/mutation testing.

**B. Kết quả thống kê / mô hình**
- Markov, Monte Carlo, CI 95%, Spearman;
- `χ²` tính đều; FPR Bloom, 0 false negative và CI;
- mọi kết quả Markov/zxcvbn chỉ được ghi khi đã chạy đủ ≥100.000 test trong `experiments/run_all.py --seed` và corpus tồn tại.

**C. Kết quả hiệu năng / môi trường**
- machine, seed, median/IQR R=30;
- benchmark được lấy từ `results/m12/after/benchmark.json`;
- benchmark extension chỉ ghi khi Node/thiết bị thực đã chạy.

Tránh trộn kết quả synthetic và full. Ghi nguồn output, không nhập số thủ công ngoài script.

### Chương 6 — Đánh giá sản phẩm và quy trình an toàn
- khớp F1–F7;
- kết quả N1–N3; ghi rõ N2/N3 node còn pending nếu chưa có dữ liệu;
- phân tích quyền riêng tư, 0 network request, Bloom không gửi mật khẩu thô;
- lỗi còn hạn chế và phạm vi kết luận.

### Chương 7 — Lập trình phần mềm, CI và tái lập
- Docker và một lệnh chạy;
- test/coverage/mutation;
- GitHub Actions, quy trình PR;
- hướng dẫn rerun: `python experiments/run_all.py --quick`, sau đó full;
- bảng thư mục output và seed.

**Chia đúng ba nhóm kết quả M5**

#### (a) Mệnh đề đã chứng minh
- Với mẫu Monte Carlo độc lập và estimator đúng thiết kế, kỳ vọng trung bình bằng mục tiêu; phương sai là `σ²/s` và sai số chuẩn là `σ/√s`.
- Kết luận này chứng minh tính không chệch của thiết kế Monte Carlo trên mô hình nhỏ; không chứng minh mô hình Markov mô tả xác suất mật khẩu thực tế.

#### (b) Kết quả tính toán trên dữ liệu thử nghiệm
- Test/property hiện tại: `199 passed, 3 skipped`.
- Combined coverage `94.36%`; branch coverage `90.52%`; mutation `core/counting.py`: `359/460 (78.04%)`.
- Benchmark M12: `count_len` max `0.0422 ms`; Bloom `19,000,032/20,000,000 bytes`; PolicyDFA `0.1996→0.1092 ms`, nhanh `1.83×`.
- Kết quả quick M10/PCFG synthetic được ghi rõ, không gắn nhãn thành N2 full.

#### (c) Nhận định cần kiểm chứng thêm
- Spearman M5, top 3 ca lệch, CI và tỷ lệ nát mật khẩu theo entropy: **pending** cho corpus thật ≥100.000 test + zxcvbn.
- Benchmark extension `<50 ms` trên Node/npm: **pending** đến khi môi trường thực chạy được.
- Docker build/run, CI xanh GitHub và tag `v1.0`: **pending** đến khi commit/PR tương ứng hoàn tất.
- Không ghi N2 là đạt chỉ vì có script hoặc kết quả synthetic.

### Chương 8 — Kết luận và hướng phát triển
- tổng kết bài toán đã giải và bằng chứng đạt;
- hạn chế: dataset, không gian mẫu, model, thiết bị;
- nêu rõ PCFG M10 là hướng mở rộng bắt buộc đã thực hiện;
- hướng mở rộng tiếp theo là #NFA FPRAS hoặc cải thiện PCFG.

## Trang bắt buộc

- Trang bìa, lời cảm ơn, tóm tắt (khuyến nghị 1–2 trang);
- mục lục, danh mục hình/bảng;
- danh sách ký hiệu;
- tài liệu tham khảo;
- phụ lục A: lệnh tái lập, mã tham chiếu;
- phụ lục B: bảng phân công;
- phụ lục C: khai báo AI;
- phụ lục D: dữ liệu/giấy phép;
- chữ ký thành viên.

## Bảng phân công

| Thành viên | Mã SV | Nhiệm vụ chính | Milestone | Trách nhiệm kiểm tra | Chữ ký |
|---|---|---|---|---|---|
| Điền tên 1 | Điền mã | M1–M2, Lean/DFA | M1–M2 | đối chiếu T1/T2 |  |
| Điền tên 2 | Điền mã | F4/M3 & dữ liệu | M3–M4 | sampling/Bloom |  |
| Điền tên 3 | Điền mã | Markov/PCFG | M5, M10 | M5/N2 |  |
| Điền tên 4 | Điền mã | API/frontend/extension | M7–M9 | R6/R7 |  |
| Điền tên 5 | Điền mã | test/CI/report | M11–M14 | R3/R9/M14 |  |

## Nguồn số liệu bắt buộc truy ngược

| Số liệu | Nguồn output |
|---|---|
| Machine, seed, benchmark 30 vòng | `results/m12/after/benchmark.json` |
| Tổng số chạy và trạng thái thí nghiệm | `results/m12/run_all.json` |
| M10 synthetic/PCFG quick | `results/m12/m10/markov_pcfg_comparison.json` |
| Coverage/mutation | `docs/testing_report.md` |
| Bloom real/quick | `docs/bloom.md` và `results/m12/bloom/build_report.json` |

## Bảng nguồn dữ liệu R5

| Dữ liệu | Tình trạng | Nguồn/giấy phép | Ngày truy cập | Phạm vi sử dụng |
|---|---|---|---|---|
| `data/vi_wordlist.txt` | Đã nạp, tổng hợp | Viet74K/duyet GPL-2.0 | 2026-12-28 | Passphrase, không commit dữ liệu thô |
| RockYou/SecLists | Đã tải tài liệu, dữ liệu thô không commit | RockYou/SecLists MIT | 2026-12-28 | M4/Bloom 10M, phân tích tổng hợp |
| Xato/SecLists | Dữ liệu corpus có cục bộ; dữ liệu thô không commit | Xato/SecLists MIT | 2026-12-28 | M5/M10; chạy full ≥100.000 test còn pending |
| Synthetic quick | Sinh tất định, seed `20261228` | Script repository | Không áp dụng | Smoke test/M10 quick; không thay corpus thật |

Nguyên tắc R5: ghi kích thước, checksum khi có, nguồn, giấy phép, ngày truy cập và phương pháp lọc trong `data/README.md`; không xuất plaintext trong báo cáo.
| 0 false negative Bloom | báo cáo tương ứng trong JSON/MD |

Mọi số trong chương kết quả bắt buộc ghi tên tệp, script và ngày chạy. Không dùng số không có output.
