# Báo cáo kiểm thử — M11 / R3

**Ngày đo:** 2026-12-28
**Môi trường:** Windows, Python 3.14.4, pytest 9.2.0, pytest-cov 7.1.0, coverage.py 7.18.1, Hypothesis 6.179.0, mutmut 3.10.0.

## Kết quả tổng quan

| Hạng mục | Kết quả |
|---|---:|
| Unit/property tests | **199 passed, 3 skipped** |
| Line coverage toàn `core/` | **1,731 / 1,803 = 96.01%** |
| Branch coverage toàn `core/` | **697 / 770 = 90.52%** |
| Statement + branch coverage tổng hợp | **94.36%** |
| Ngưỡng bắt buộc | 85% — **đạt** |
| Mục tiêu mở rộng | 90% — **đạt** |
| Mutation testing `core/counting.py` | **359 killed / 460 mutant = 78.04%** |
| Mutant sống sót | **101** |
| Mutant không có test / timeout | **0 / 0** |

Lượt kiểm chứng sau tối ưu M12 chạy `python -m pytest --cov=core --cov-branch --cov-fail-under=85 --cov-report=term-missing`: **199 passed, 3 skipped**, line coverage **96.01%**, branch coverage **90.52%**, coverage tổng hợp **94.36%**. Có một cảnh báo deprecation từ `starlette.testclient`/`httpx`; test suite vẫn thành công. Mutation testing không chạy lại theo yêu cầu; số liệu mutmut ở trên được giữ nguyên vì `core/` không thay đổi.

Coverage theo một số mô-đun lõi:

| Mô-đun | Coverage tổng hợp |
|---|---:|
| `core/counting.py` | 95% |
| `core/dfa.py` | 95% |
| `core/bloom.py` | 99% |
| `core/markov.py` | 85% |
| `core/pcfg.py` | 92% |
| `core/sampling.py` | 96% |

## Lệnh tái lập

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -rs --cov=core --cov-branch --cov-fail-under=85 --cov-report=term-missing
mutmut run --max-children 1
mutmut results --all true
```

`setup.cfg` giới hạn pytest collection vào `tests/`, đồng thời cấu hình mutmut chỉ tạo mutant cho `core/counting.py` và chạy `tests/test_counting.py` cùng `tests/test_properties.py`. Dùng entry point `mutmut` (trên Windows là `mutmut.exe`); `python -m mutmut` gặp lỗi spawn worker với Python 3.14 trên môi trường đo này. `--max-children 1` giúp chạy ổn định trên Windows. Có một cảnh báo deprecation từ `starlette.testclient`/`httpx`, không ảnh hưởng kết quả.

### Ba test bị skip (`pytest -rs`)

Cả ba là test tích hợp JavaScript tùy chọn trong `tests/test_bloom.py`; không phải test lõi Python:

| Test | Lý do skip |
|---|---|
| `test_js_matches_vectors_and_python` | Không tìm thấy Node.js ≥ 18 trong `PATH` hoặc `PASSAUDIT_NODE` |
| `test_js_reads_python_written_pafl_and_rejects_corruption` | Cùng điều kiện: thiếu Node.js ≥ 18 trong `PATH` hoặc `PASSAUDIT_NODE` |
| `test_js_frame_runner_handles_real_design_header` | Cùng điều kiện: thiếu Node.js ≥ 18 trong `PATH` hoặc `PASSAUDIT_NODE` |

Đây là cross-check liên ngôn ngữ có chủ đích; các kiểm thử Bloom/Python bắt buộc vẫn chạy. Để chạy ba test này, cài Node.js 18+ và thêm vào `PATH`, hoặc đặt `PASSAUDIT_NODE` trỏ tới executable Node.

## Các bất biến Hypothesis

`tests/test_properties.py` dùng miền nhỏ có thể vét cạn và oracle độc lập; mỗi property chạy tối đa 45 ví dụ với deadline tắt để tránh flaky do thời gian.

- **T1 — đếm bù trừ:** sinh `sigma ≤ 6`, tổng kích thước các lớp bắt buộc `≤ sigma`, và `length ≤ 6`; đối chiếu `count_len` với brute force; kiểm tra `sum(count_len_steps)`, cận `count_len ≤ sigma**length`, điều kiện dấu bằng chính xác, và bất biến hoán vị thứ tự `req`.
- **T2 — Aho–Corasick/DFA:** kết quả `contains`/`accepts` đối chiếu phép tìm chuỗi con trực tiếp; đếm DFA tích trước Hopcroft bằng đếm sau tối thiểu hóa; đối chiếu matrix exponentiation với DP; thêm mẫu cấm không làm tăng số lượng xâu hợp lệ.
- **T3 — sampling:** mọi kết quả `sample_uniform` nằm trong `[lo, hi]` và thỏa checker độc lập cho lớp bắt buộc, chuỗi cấm và run-length.
- **T4 — Bloom:** thêm tập phần tử sinh ngẫu nhiên, sau đó xác nhận mọi phần tử đã thêm vẫn được membership query nhận diện (không false negative).
- **T5 — Monte Carlo:** trên mô hình hai mật khẩu có xác suất biết trước, liệt kê toàn bộ các chuỗi mẫu ngắn và kiểm tra kỳ vọng chính xác của ước lượng bằng rank chuẩn; đồng thời phương sai ước lượng không âm.
- **T6 — PIN/mẫu mở khóa:** DP mẫu Android khớp DFS độc lập với độ dài tối đa 6; số PIN khớp vét cạn với các tổ hợp ràng buộc; bật thêm bất kỳ ràng buộc PIN nào không làm tăng số lượng.

### Điều kiện dấu bằng và giảm nghiêm T1

Với các lớp bắt buộc khác rỗng, đôi một rời nhau, và `length ≥ 0`, điều kiện dấu bằng `N(length) = sigma**length` là chính xác khi:

1. `m = 0` (không có lớp bắt buộc); hoặc
2. `m = 1`, lớp bắt buộc duy nhất phủ toàn bộ bảng chữ cái (`req[0] = sigma`), và `length ≥ 1`.

Mọi trường hợp còn lại có ít nhất một xâu không hợp lệ, nên `N(length) < sigma**length`. Cụ thể, nếu `m ≥ 2` và `length ≥ 1`, chọn một ký tự thuộc một lớp bắt buộc rồi lặp lại thành xâu: xâu đó không chứa ký tự từ lớp bắt buộc khác, kể cả khi hợp các lớp phủ toàn bộ `Σ`. Với `m = 1` nhưng lớp không phủ toàn bộ `Σ`, xâu chỉ dùng ký tự ngoài lớp cũng không hợp lệ. Với yêu cầu không rỗng và `length = 0`, xâu rỗng không chứa lớp bắt buộc nào nên cũng giảm nghiêm.

## Phân tích mutation testing

Lần đo mutmut 3.10.0 sinh **460 mutant** cho `core/counting.py`. Kết quả thực đo: **359 killed**, **101 survived**, **0 no-tests**, **0 timeout**. Tỷ lệ mutant bị phát hiện tính trên toàn bộ mutant sinh ra là `359 / 460 = 78.04%` (mutation score chuẩn `killed / (killed + survived)` cũng bằng 78.04%).

Phân loại 101 mutant sống sót theo hàm bị tác động:

| Nhóm | Số mutant sống |
|---|---:|
| `_format_big_sci` | 28 |
| `policy_reduction` | 26 |
| `format_duration` | 20 |
| `_format_small` | 9 |
| `_validate_range` | 4 |
| `_validate` | 4 |
| `entropy_big` | 3 |
| `CountSteps.__init__` | 2 |
| `count_len_steps` | 2 |
| `CountSteps.__getitem__` | 1 |
| `count_len` | 1 |
| `count_policy` | 1 |

Một mutant sống của `count_len` tăng cận vòng lặp số tổ hợp từ `len(req) + 1` lên `len(req) + 2`; tổ hợp ở chỉ số vượt quá số phần tử luôn rỗng nên mutant này tương đương về giá trị đếm. Phần lớn mutant còn lại tập trung ở biên định dạng thời gian/ký hiệu khoa học, nhánh tỷ lệ và entropy của `policy_reduction`, hoặc các giá trị biên validation chưa được phân biệt bởi test hiện tại. Chúng **không được xem mặc nhiên là tương đương**; đặc biệt các mutant đổi ngưỡng 128/129 và các nhánh làm tròn vẫn là khoảng trống cần thêm test biên nếu tiếp tục tăng mutation score. Không có mutant nào bị bỏ qua do thiếu test hay timeout trong lần chạy này.

Coverage/property suite đạt ngưỡng bắt buộc và vượt mục tiêu 90%; mutation score 78.04% cho thấy phần thuật toán đếm chính được kiểm tra tốt nhưng các nhánh trình bày/biên của cùng mô-đun vẫn là khu vực ưu tiên nếu nâng cấp tiêu chí mutation ở vòng sau.
