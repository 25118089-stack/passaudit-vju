# Kịch bản slide bảo vệ PassAudit

## Quy ước

- Thời lượng thuyết trình: **15 phút**.
- Kết thúc phần trình bày: dành **10 phút** cho vấn đáp (dự kiến).
- Mỗi số định lượng trong slide chỉ lấy từ `results/m12/run_all.json`, `results/m12/after/benchmark.json`, `docs/testing_report.md`, `docs/bloom.md` hoặc test/report tương ứng.
- Không chèn ảnh chụp mật khẩu thô hoặc dữ liệu rò rỉ.

## Phân bổ 15 phút

| Slide | Chủ đề | Thời lượng | Nội dung bắt buộc |
|---|---|---:|---|
| 1 | Tiêu đề & phạm vi | 0:30 | Tên đề tài, nhóm, phiên bản `v1.0` dự kiến; mục tiêu F1–F7/T1–T6/N1–N3 |
| 2 | Bối cảnh & bài toán | 1:00 | Chính sách mật khẩu, không gian xâu hữu hạn, mục đích đếm/sinh/ước lượng/kiểm tra cục bộ |
| 3 | Ánh xạ thực tiễn–toán học | 1:30 | `Σ`, độ dài `ℓ`, các lớp rời nhau `C_j`, chuỗi cấm, DFA, mẫu mở khóa, bộ lọc thành viên |
| 4 | T1 — bù trừ & điều kiện dấu bằng | 1:30 | Công thức bù trừ; mức giảm; dấu bằng chỉ khi `m=0` hoặc `m=1,C_1=Σ,ℓ≥1`; trường hợp `m≥2` vẫn chặt kể cả khi hợp lớp phủ `Σ` |
| 5 | Lean 4 & chứng minh tính đúng | 1:00 | `InclusionExclusion.lean`, card_avoid, công thức bù trừ, phản ví dụ giảm nghiêm; báo cáo trạng thái `lake build` đã kiểm tra |
| 6 | T2 — Aho–Corasick & DFA tích | 1:30 | Failure link/output; trạng thái lớp-AC-chạy; many bans; logic tối thiểu hóa |
| 7 | Hopcroft & matrix exponentiation | 1:00 | Tối thiểu hóa; cạnh có trọng số; `e_s^T A^ℓ f`; so sánh DP và ma trận |
| 8 | T3–T6 — lấy mẫu, Bloom, Monte Carlo, pattern | 1:30 | Sinh đều bằng DP; Bloom không FN, FPR xấp xỉ; MC không chệch; QHĐ PIN/pattern |
| 9 | Kiến trúc sản phẩm | 1:00 | `core → api → React frontend / TypeScript extension`; evaluator cục bộ không gọi API |
| 10 | Tối ưu hiệu năng R8 & benchmark | 1:30 | Seed, R=30, Windows/CPython; `count_len` max `0.0422 ms`; PolicyDFA `0.1996→0.1092 ms`, `1.83×`; Bloom `19,000,032/20,000,000 bytes` |
| 11 | Kiểm thử R3/N1 & Live demo | 1:30 | `199 passed,3 skipped`, branch 90.52%, combined 94.36%, mutmut `359/460 (78.04%)`; demo đếm/dA/chín; trực tiếp 18 và 0 Network request |
| 12 | M5 & phạm vi kết luận | 0:45 | Tách mệnh đề/đo dữ liệu/pending; N2 100.000 mẫu bằng zxcvbn chưa đạt trong môi trường hiện tại |
| 13 | Hướng mở rộng M10 — PCFG | 1:00 | Bắt buộc để tăng điểm tiêu chí sản phẩm với đề ★★☆☆; PCFG `L/U/D/S`, smoothing, comparison Markov/PCFG; kết quả synthetic hiện tại không thay test N2 |
| 14 | Kết luận & phân công | 0:45 | Trách nhiệm, sản phẩm đã đạt/pending, hướng tiếp tục |
| 15 | Xác nhận nộp & câu hỏi | 0:45 | Tag/CI pending; nguồn tài liệu; mở phần vấn đáp |

## Cấu trúc theo luồng thuyết trình

1. **Slides 1–3:** bối cảnh, mục tiêu và mô hình hóa.
2. **Slides 4–8:** nền tảng M1–M7 và T1–T6.
3. **Slides 9–11:** kiến trúc, tối ưu, test và demo.
4. **Slides 12–14:** phạm vi M5/N2, M10 và kết luận.
5. **Slide 15:** chuyển sang vấn đáp.

## Kịch bản demo trực tiếp trong slide 11

1. Đưa chính sách nhỏ `Σ={a,b,1}`, bắt buộc chữ + số, `ℓ=3`.
2. Chỉ ra kết quả tay và ứng dụng: `27-1-8+0=18`.
3. Đưa miền nhỏ vào brute-force so sánh kết quả count/DFA.
4. Mở DevTools Network, gõ một mật khẩu thử trong Local Evaluator/extension.
5. Chụp Network: không có request mật khẩu ra ngoài; manifest/CSP ghi `connect-src 'none'`.

Bản demo có thể tham chiếu `docs/demo_script.md` để giữ tổng thời gian ≤5 phút.

## Dự kiến câu hỏi vấn đáp — 10 phút

### Câu 1 — Công thức bù trừ T1

**Hỏi:** Khi nào công thức bù trừ đếm đúng và khi nào phát sinh âm do hiện tượng trừ?  
**Trả lời trọng tâm:** Công thức dùng số hạng hữu hạn trên ngôn ngữ xâu; không có kết quả âm khi cộng theo lớp rời nhau và cỡ tập. Kết quả đếm được là bù trừ trên tập hữu hạn, có thể đối chiếu brute force với miền nhỏ. 

### Câu 2 — Điều kiện bằng/dấu bằng T1

**Hỏi:** Điều kiện nào làm `N(ℓ)=|Σ|^ℓ`?  
**Trả lời trọng tâm:** Chỉ `m=0` hoặc `m=1` với `C_1=Σ,ℓ≥1`. Nếu `m≥2`, dù hợp các lớp phủ toàn `Σ`, các lớp rời nhau vẫn cho ít nhất xâu vi phạm yêu cầu từ lớp khác, nên đếm chặt nhỏ hơn.

### Câu 3 — Hopcroft và matrix exponentiation

**Hỏi:** Hopcroft tối thiểu hóa gì; vì sao không làm mất kết quả đếm?  
**Trả lời trọng tâm:** Gộp các trạng thái có hành vi tương đương, nên ngôn ngữ qua từng input group không đổi. Ma trận chuyển giữ trọng số cạnh; `A^ℓ` cộng số đường qua DFA nên có số xâu chấp nhận. Thực nghiệm đối chiếu DP/ma trận trước/sau Hopcroft.

### Câu 4 — Bloom filter và FPR

**Hỏi:** Bloom có false negative không, công thức FPR được dùng thế nào?  
**Trả lời trọng tâm:** Không có false negative trên tập thành viên không thay đổi. Công thức lý thuyết `(1-e^{-kn/m})^k` là gần đúng do double hashing/bit phụ thuộc. Thực tế phải tách tập member/non-member và báo CI/FPR đo được.

### Câu 5 — Monte Carlo không chệch

**Hỏi:** Ước lượng Monte Carlo M5 không chệch nghĩa là gì và sai số đến từ đâu?  
**Trả lời trọng tâm:** Với mẫu độc lập và estimator đúng thiết kế, kỳ vọng bằng mục tiêu; sai số giảm theo `1/√s`, CI 95% là chênh phương sai mẫu. Chưa chứng minh mô hình Markov đúng thế giới thật; bias mô hình/smoothing là nguồn sai khác.

### Câu 6 — Lean 4 chứng minh gì

**Hỏi:** Lean đã chứng minh đầy đủ thuật toán hay chỉ công thức đại số?  
**Trả lời trọng tâm:** Lean hình thức hóa công thức bù trừ và mệnh đề giảm cho tập lớp rời nhau, phản ví dụ bằng xâu hằng. Nó không thay unit test hoặc benchmark; cài đặt Python vẫn cần kiểm tra riêng.

### Câu 7 — M5/N2 và phạm vi kết luận

**Hỏi:** Kết quả Markov/zxcvbn nào đã được nghiệm thu?  
**Trả lời trọng tâm:** Lõi Monte Carlo và test trên miền nhỏ đã có; không tuyên bố so sánh Spearman với ≥100.000 test là đạt, vì corpus/zxcvbn và lần chạy full cần có. Hướng mở rộng M10 PCFG đã cài; kết quả quick synthetic không thay kết quả full M5.

### Câu 8 dự phòng — Dữ liệu & riêng tư

**Hỏi:** Dữ liệu nào được dùng, dữ liệu nào chưa nạp?  
**Trả lời trọng tâm:** Wordlist tiếng Việt, RockYou/Xato có nguồn/giấy phép/ngày truy cập trong `data/README.md`; dữ liệu thô không commit. Bloom 10M và corpus M5 thực có thể pending/không có; synthetic quick được gắn rõ seed và không được coi là full nghiệm thu.

## Phân bố câu hỏi gợi ý

- 3 phút: T1, Hopcroft/matrix.
- 2 phút: Bloom/Monte Carlo/Lean.
- 2 phút: M5/N2 và phạm vi kết luận.
- 2 phút: M10, dữ liệu, R3/R8/R9/CI.
- 1 phút dự phòng cho câu liên quan Docker/tag/riêng tư.
