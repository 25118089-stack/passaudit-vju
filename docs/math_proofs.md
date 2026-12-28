# Cơ sở Toán học PassAudit

Tài liệu này mô tả ánh xạ giữa yêu cầu thực tế, mô hình rời rạc và kết quả có thể tái lập trong repo. Các hằng số thực nghiệm chỉ được lấy từ `experiments/run_all.py` hoặc tệp con mà script đó tạo ra.

## 1. Ánh xạ đối tượng thực tiễn–toán học

| Đối tượng thực tiễn | Mô hình toán học | Triển khai tham chiếu |
|---|---|---|
| Bảng chữ cái mật khẩu | Tập hữu hạn `Σ`, `|Σ|` phần tử | `core/alphabets.py`, `core/counting.py` |
| Chính sách độ dài và bắt buộc lớp ký tự | Các lớp rời nhau `C_j ⊆ Σ`; độ dài `ℓ` | `count_len`, `count_len_steps` |
| Chuỗi cấm | Aho–Corasick trie với failure links | `core/aho_corasick.py` |
| Chính sách gồm lớp, chuỗi cấm và giới hạn lặp | DFA tích | `core/dfa.py`, `core/advanced.py` |
| Sinh mật khẩu hợp lệ | Lấy mẫu đều trong ngôn ngữ DFA | `core/sampling.py` |
| Mật khẩu đã lộ | Tập thành viên bộ lọc Bloom | `core/bloom.py`, `extension/bloom.js` |
| Mô hình học cách đoán | Chuỗi Markov và rank Monte Carlo | `core/markov.py`, `core/monte_carlo.py` |
| Mẫu mở khóa 3×3 | Quỹ đạo Hamilton từng tiền tố, không lặp đỉnh | `core/patterns.py` |

## M1 — T1: Bù trừ và mức giảm

Cho `m` lớp ký tự rời nhau `C_1,...,C_m ⊆ Σ`. Gọi `A_j` là tập các xâu độ dài `ℓ` không chứa ký tự thuộc `C_j`. Ta cần đếm các xâu chứa ít nhất một ký tự từ mỗi lớp:

`N(ℓ) = |Σ^ℓ \ (A_1 ∪ ... ∪ A_m)|`.

Với `J ⊆ {1,...,m}`:

`|∩_{j∈J} A_j| = (|Σ| - ∑_{j∈J}|C_j|)^ℓ`.

Vì các lớp rời nhau nên hợp kích thước của lớp bằng tổng kích thước. Nguyên lý bù trừ cho:

`N(ℓ) = ∑_{J⊆[m]} (-1)^|J| (|Σ| - ∑_{j∈J}|C_j|)^ℓ`.

Số phần bị loại so với chính sách chỉ quy định độ dài là `|Σ|^ℓ - N(ℓ)`, cùng tỷ lệ mất số lượng và entropy. Trong thực thi, `count_len_steps` trả từng số hạng và `count_len` cộng theo đủ tổ hợp.

**Phát biểu điều kiện dấu bằng/chặt:** với `m` lớp rời nhau và `ℓ ≥ 1`,

`N(ℓ) = |Σ|^ℓ` **chỉ khi**:

1. `m = 0`, tức không có lớp bắt buộc; hoặc
2. `m = 1` và lớp duy nhất là `C_1 = Σ`.

Trong mọi trường hợp còn lại, `N(ℓ) < |Σ|^ℓ`.

- Nếu `m = 1` nhưng `C_1 ≠ Σ`, tồn tại `b ∉ C_1`; xâu hằng `b…b` không thỏa yêu cầu nên bị loại.
- Nếu `m ≥ 2` và các lớp khác rỗng, với bất kỳ hai lớp `C_i, C_j` rời nhau, lặp một ký tự thuộc `C_i` tạo xâu không chứa `C_j`. Trường hợp này vẫn luôn tạo ít nhất một xâu không hợp lệ, **kể cả khi hợp các lớp phủ toàn `Σ`**; sự chồng phủ không cần thiết vì các lớp là rời nhau.
- Nếu một số lớp rỗng trong `m ≥ 1`, chính sách không thể thỏa khi lớp rỗng được yêu cầu, nên `N(ℓ) = 0 < |Σ|^ℓ`.
- Với `m ≥ 1` nhưng `ℓ = 0`, xâu rỗng không chứa ký tự của bất kỳ lớp nào, nên cũng cần xét riêng như trường hợp không thỏa; công thức dấu bằng chỉ được phát biểu trong miền `ℓ ≥ 1` ở trên.

Kết luận này đồng bộ Lean 4 trong `lean/InclusionExclusion.lean`: phản ví dụ tạo xâu hằng; trường hợp `m = 1, C_1 = Σ` là trường hợp đẳng thức suy biến cần loại khỏi mệnh đề giảm nghiêm.

**Lean 4:** `lean/InclusionExclusion.lean` chứng minh `card_avoid`, công thức bù trừ cho họ lớp rời nhau, và hai mệnh đề giảm số lượng. Lệnh xác minh là `cd lean && lake build`; mục tiêu dự án là không còn `sorry` hay `axiom` tùy chế.

## M2 — T2: Aho–Corasick, DFA tích, Hopcroft và ma trận

Aho–Corasick dựng trie cho tập chuỗi cấm, failure link đưa mọi tiền tố đúng trạng thái và output trạng thái truy cập được. Truy xuất một chuỗi độ dài `n` tốn `O(n + z)` (nếu liệt kê đủ output), còn khởi tạo tập lưu failure/output phụ thuộc cài đặt; kích thước trạng thái tách được từ tập tiền tố.

DFA tích lưu trạng thái gồm:

- trạng thái Aho–Corasick;
- mask các lớp bắt buộc đã xuất hiện;
- ký tự nhóm cuối/lặp liên tiếp;
- độ dài chạy hiện tại.

Nghiệm chấp nhận đòi hỏi mask đầy đủ, không ở trạng thái cấm, và không vi phạm ràng buộc `r`. Hopcroft tối thiểu hóa DFA với số cỡ `|Q||Σ_min| log |Q|` theo mô hình lý thuyết trên bảng ký tự tương đương có trọng số. Lệnh lũy thừa ma trận tính `e_s^T A^ℓ f` bằng bình phương ma trận; thời gian thô là `O(|Q|^3 log ℓ)`, mã đi bộ chỉ nhân phần tử khác 0 để lợi dụng ma trận thưa.

## M3 — T3: Lấy mẫu đều

Giả sử `N(l)` là số chuỗi hợp lệ độ dài `l`. Với DP từ trạng thái `q`, `d[q,k]` đếm số hậu tố hợp lệ dài `k`. Chọn một ký tự cạnh `a` có xác suất `d[q',k-1]/d[q,k]`; quy nạp trạng thái sau chọn mỗi ký tự cho đúng xác suất hậu tố. Do mọi chuỗi hợp lệ tương ứng với đúng một đường trong DFA, xác suất từng chuỗi bằng tích xác suất trên đường và bằng `1/N(l)`. Thuật toán không đệ quy.

Rejection sampling chọn đều trong `Σ^ℓ` bằng vô hướng/ASCII rời rạc rồi kiểm policy. Nếu có `N` chuỗi hợp lệ trong `|Σ|^ℓ` trường hợp, số lần thử đến khi nhận là biến hình học với kỳ vọng `|Σ|^ℓ/N`, xác suất nhận `N/|Σ|^ℓ`. Cách này dễ hiểu nhưng kém hơn lấy mẫu đường DFA khi chính sách nghiêm ngặt.

Kiểm định `χ²` trong M3/M11 đối chiếu tần suất xấp xỉ phân phối đều, với seed cố định và chính sách có không gian nhỏ hơn `10^4`. `scipy.stats.chisquare` chỉ dùng làm thống kê đối chứng; lõi sinh vẫn tự cài trong repo.

## M4 — T4: Bloom filter và tính xấp xỉ

Bloom filter thêm `n` phần tử vào `m` bit bằng `k` vị trí hàm băm. Với tham số lý tưởng `m,n,k` và hàm băm ngẫu nhiên độc lập:

`p ≈ (1 - exp(-kn/m))^k`.

Giá trị tối ưu theo `n,m` là `k ≈ (m/n) ln 2`. Thiết kế mục tiêu 10 triệu phần tử dùng `m=152,000,000` bit, `k=11`; kích thước payload 19,000,000 byte và tối đa 20,000,000 byte cho cả header. Cấu trúc `PAFL` lưu header 32 byte, số bit, số hàm băm, số phần tử và CRC32.

Không có false negative khi không sửa bộ: nếu phần tử được thêm, mọi bit do nó đặt đều tiếp tục bằng `1`. Bloom filter có false positive vì một phần tử chưa thêm có thể trùng toàn bộ bit. Công thức trên là xấp xỉ: double hashing dùng trạng thái phụ thuộc hàm băm và bit không hoàn toàn độc lập; báo cáo cũng kiểm tra bằng tập thực hoặc synthetic rời khỏi tập thành viên.

## M5 — T5: Monte Carlo không chệch và phương sai

Trên chuỗi Markov có xác suất mục tiêu `p(x)`, rank `r(x)` của x theo phân bố xếp hạng từ cao xuống thấp. Theo Dell'Amico–Filippone, lấy mẫu hoặc ước lượng qua phân phối mẫu và rank để có ước lượng số lần đoán. Trong kiểm tra nhỏ dùng oracle biết toàn tập, estimator là hàm của mẫu làm tròn/trung bình sao cho kỳ vọng bằng rank/hàm rank cần ước lượng.

Nếu `X_i` độc lập có kỳ vọng `μ` và phương sai hữu hạn `σ²`, thì:

`E[X̄] = μ`, `Var(X̄) = σ²/s`, `SE = σ/√s`.

Khoảng tin cậy xấp xỉ 95% là `X̄ ± 1.96 SE` với mẫu đủ lớn. Đây là không chệch với thiết kế Monte Carlo đúng; lỗi chệch mô hình và smoothing của Markov là nguồn khác, không diệt được bằng Monte Carlo. `ci_*` trong `core/monte_carlo.py` ghi rõ khoảng ước lượng này.

Ba loại kết quả tách bạch trong báo cáo:
1. kết quả xác định (đếm, bù trừ, DFA, PIN/pattern);
2. kết quả thống kê mô hình (Monte Carlo, khoảng tin cậy, Spearman, FPR); 
3. kết quả chạy trên máy (median/IQR, thời gian, 0 network request).

## M6 — T6: QHĐ mẫu mở khóa

Gọi `dp[mask][v]` là số tiền tố hợp lệ với tập đỉnh đã dùng `mask` và đỉnh cuối `v`. Chuyển sang đỉnh chưa dùng `u` có điều kiện đi qua đỉnh trung gian `w`:

- nếu `u` kề trực tiếp và không có đỉnh trung gian, chuyển;
- nếu tồn tại trung gian, chỉ chuyển nếu `w ∈ mask`.

Quan hệ truy hồi cộng số tiền tố: `dp[mask|{u}][u] += dp[mask][v]` với điều kiện trên. Cỡ trạng thái chỉ `9·2^9`, dễ chạy. Tổng độ dài 4–9 theo quy tắc Android là `389112`; toàn bộ 1–9 là 1.985.824 = tổng các dòng trong bảng mẫu. Hàng/đường chéo, entropy và từng độ dài có thể lấy trực tiếp từ `unlock_pattern_counts`.

## M7 — cận dưới và độ phức tạp #NFA

Bài toán đếm chuỗi độ dài trong ngôn ngữ NFA là #P-khó nói chung. Giảm mẫu mở tập bằng quan hệ chấp nhận tự cài: mỗi xâu tương ứng bậc ma trận đường đi trong graph NFA. Vì tập đỉnh/mũi tên tường minh có thể biểu diễn bởi phân tích, cận dưới không đảm bảo công thức đóng hoặc hop mà đòi hỏi đếm chính xác; cài đặt này không dùng giả định P=NP.

Với thuật toán sinh lũy thừa ma trận, ma trận chuyển trong chiều số trạng thái. Khi số trạng thái phải cố định, DP tuyến tính theo độ dài; khi biểu diễn công khai không có giới hạn, đếm không chấp nhận thuật toán tuyến tính tổng quát và #NFA vẫn #P-khó. FPRAS/AAP là hướng mở rộng độc lập; repo không bao giờ gọi Bloom hoặc Monte Carlo một cách chính xác tuyệt đối.

## M10 — hướng mở rộng PCFG

Triển khai PCFG theo Weir–Aggarwal–de Medeiros–Glodek (2009) học cấu trúc base/digit/special và mẫu độ dài rồi ước lượng xác suất chuỗi. Đây là mô hình đối chứng thứ hai cho mật khẩu, không thay thế đếm chính sách. Khi corpus toàn bộ không đủ, báo cáo chỉ ghi kết quả synthetic/đối chứng và không công bố Spearman hoặc 100.000 test là đã đạt.

## Tài liệu tham khảo

- Aho, A. V., và Corasick, M. J. (1975). Efficient string matching. *Communications of ACM, 18*(6), 333–340.
- Bloom, B. H. (1970). Space/time trade-offs in hash coding with allowable errors. *Communications of ACM, 13*(7), 422–426.
- Dell'Amico, M., và Filippone, M. (2015). Monte Carlo strength estimation. *Proceedings of ACM CCS*, 1589–1600.
- Hopcroft, J. E. (1971). An n log n algorithm for minimizing the number of states in a finite automaton.
- Kirsch, A., và Mitzenmacher, M. (2006). Less hashing, same performance: building a better Bloom filter. *Random Structures & Algorithms, 29*(2), 1–20.
- Valiant, L. G. (1979). The complexity of enumeration and reliability problems. *SIAM Journal on Computing, 8*(3), 410–421.
- Weir, C., Aggarwal, S., de Medeiros, M., và Glodek, B. (2009). Password cracking using probabilistic context-free grammars. *IEEE Symposium on Security and Privacy*.
