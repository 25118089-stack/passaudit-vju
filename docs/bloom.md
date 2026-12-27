# Bộ lọc Bloom PAFL (M4 — F6, T4, N3)

Tài liệu này mô tả thiết kế, chứng minh và kết quả thực đo của bộ lọc Bloom
dùng trong PassAudit: `core/bloom.py` (bộ dựng/phân tích bằng Python, chỉ dùng
thư viện chuẩn), `extension/bloom.js` (bộ đọc JS/TS chạy cục bộ trong tiện
ích), định dạng nhị phân `PAFL`, bộ test vector
`tests/fixtures/bloom_vectors.json` và CLI `experiments/build_bloom.py`.

## 1. Tham số thiết kế N3

Mục tiêu N3: bộ lọc chứa **≥ 10^7 mật khẩu đã lộ**, file **≤ 20 MB**, FPR khớp
lý thuyết.

`optimal_params(n_items, max_bytes, *, reserve_ratio=0.05, header_bytes=32)`
chọn tham số tất định:

1. Giữ lại `reserve_ratio` (mặc định 5% = 1 MB) làm khoảng dự phòng cho
   header/metadata/phần mở rộng:
   `usable_bytes = floor(max_bytes × (1 − reserve_ratio))`, tính bằng
   `fractions.Fraction` chính xác (không mất byte vì sai số dấu phẩy động).
2. Vùng payload không vượt `max_bytes − header_bytes`:
   `payload_bytes = min(usable_bytes, max_bytes − header_bytes)`.
3. `m_bits = 8 × payload_bytes` (luôn là bội của 8) và
   `k_hashes = max(1, floor((m_bits / n_items) × ln 2 + 0.5))` (làm tròn nửa lên).

Với `n = 10_000_000`, `max_bytes = 20_000_000`, `reserve_ratio = 0.05`:

| Đại lượng | Công thức | Giá trị |
|---|---|---|
| Payload | `floor(20.000.000 × 0,95)` | **19.000.000 byte** |
| `m_bits` | `8 × payload` | **152.000.000 bit** (19,00 MB thập phân / 18,12 MiB) |
| `k_hashes` | `round((152/10) × ln 2) = round(15,2 × 0,693147)` | **11** |
| Kích thước file | `32 + 19.000.000` | **19.000.032 byte** (19,000032 MB ≤ 20 MB, dư ~1 MB) |
| Tỉ lệ bit bị bật kỳ vọng | `1 − e^{−kn/m}` | **0,5150377424** |
| FPR lý thuyết | `(1 − e^{−kn/m})^k` | **0,0006764405168941741** (~0,06764%, ~1/1478,3) |

Ghi chú so với `plan.md`: plan ghi giá trị làm tròn `0,000674` (~1/1484); giá
trị chính xác của `(1 − e^{−11/15,2})^{11}` là `0,0006764405…` (chênh ~0,36%
do làm tròn trung gian `e^{−11/15,2}`). File vẫn nhỏ hơn 20 MB gần 1 MB.

`theoretical_fpr(m, k, n)` dùng `-math.expm1(-k*n/m)` để giữ độ chính xác khi
`k*n/m` nhỏ; trả `0.0` khi `n = 0`.

## 2. Hàm băm đồng nhất Python ↔ JS/TS (`hash_id = 1`)

Đặc tả chốt (cài đặt: `core/bloom.py`, tham chiếu: `extension/bloom.js`):

1. `data = UTF-8(input)` nếu đầu vào là chuỗi; nếu là `bytes`/`bytearray`/
   `memoryview` thì dùng nguyên byte thô. Không chuẩn hoá hoa/thường hay
   Unicode (NFC/NFD).
2. `d = SHA-256(data)` (32 byte).
3. `h1 = uint32_big_endian(d[0:4])`.
4. `h2 = uint32_big_endian(d[4:8]) | 1` (bit thấp ép bằng 1 để `h2 ≠ 0` và
   `h2` lẻ).
5. Với `i = 0 … k−1`: `idx_i = (h1 + i × h2) mod m_bits` — **double hashing**.
6. Bit `idx` nằm tại byte `idx >> 3` của payload, mặt nạ `1 << (idx & 7)`
   (bit thấp nhất của byte là bit 0, **LSB-first**). Các bit `≥ m_bits` trong
   byte cuối (khi `m` không chia hết cho 8) luôn bằng 0 khi ghi.

Cài đặt dùng cập nhật tăng dần `idx = (idx + step) mod m` với
`step = h2 mod m` (tương đương chính xác công thức trên vì
`idx + step < 2m`). Mọi giá trị trung gian < 2^53 nên JavaScript dùng
`Number` thường (không cần `BigInt`) vẫn bit-đối-bit; SHA-256 thuần JS được
viết theo FIPS 180-4 và đối chứng với `crypto.createHash("sha256")` của Node.

Bộ test vector `tests/fixtures/bloom_vectors.json` (sinh bởi
`tests/fixtures/generate_bloom_vectors.py` từ `core.bloom`) chứa:

- `hash_cases`: 19 đầu vào (rỗng, ASCII, tiếng Việt có dấu, Cyrillic, chữ
  Hán, emoji, tab/xuống dòng, các chuỗi dài 55/56/63/64/65/200 byte để phủ
  biên padding SHA-256), kèm `utf8_hex`, `sha256`, `h1`, `h2`.
- `index_cases`: 8 tổ hợp `(input, m_bits, k_hashes)`, gồm `m = 1`,
  `m = 13` (không chia hết cho 8), `m = 152_000_000`, `m = 64`.
- `bloom_cases`: 3 bộ lọc nhỏ (`m=1024,k=5`; `m=13,k=3`; `m=1,k=1`) với
  danh sách thành viên, truy vấn + kết quả mong đợi, `bitset_hex`, toàn bộ
  `frame_hex`, `crc32`, `file_bytes`, `bit_count`.
- `crc_cases`: CRC-32 IEEE của 4 chuỗi byte (rỗng → 0; `"123456789"` →
  `0xCBF43926`; `"PAFL"`; câu pangram).
- `malformed_frames`: 11 khung hỏng (`bad_magic`, `bad_version`,
  `bad_hash_id`, `k_zero`, `m_zero`, `bad_crc_payload`, `bad_crc_header`,
  `truncated`, `trailing`, `short`, `empty`).

`tests/test_bloom.py` kiểm tra cả Python lẫn JS (`tests/js/bloom_crosscheck.js`
qua Node.js) khớp 100% từng trường của fixture; nếu máy không có Node.js ≥ 18
(hoặc biến `PASSAUDIT_NODE`), các test JS được skip rõ ràng còn test Python
vẫn chạy đủ.

## 3. Định dạng nhị phân `PAFL` (version 1)

Header cố định **32 byte**, little-endian, theo sau là payload
`ceil(m_bits / 8)` byte:

| Offset | Kích thước | Trường | Kiểu | Ghi chú |
|---:|---:|---|---|---|
| 0 | 4 | `magic` | `char[4]` | `PAFL` (`50 41 46 4C`) |
| 4 | 2 | `version` | `uint16` LE | `1` |
| 6 | 2 | `hash_id` | `uint16` LE | `1` = SHA-256 + double hashing |
| 8 | 4 | `k_hashes` | `uint32` LE | số hàm băm `k ≥ 1` |
| 12 | 8 | `m_bits` | `uint64` LE | số bit `m ≥ 1` |
| 20 | 8 | `n_items` | `uint64` LE | số lượt `add()` (kể cả trùng lặp) |
| 28 | 4 | `crc32` | `uint32` LE | CRC-32 IEEE của `header[0:28] ‖ payload[32:]` |
| 32 | `ceil(m/8)` | `bits` | `byte[]` | mảng bit LSB-first, bit đệm ngoài `m` = 0 |

- Struct Python: `struct.Struct("<4sHHIQQI")`.
- **CRC-32** dùng đa thức `0xEDB88320` (IEEE 802.3, giống `zlib.crc32`, PNG,
  zip), phủ 28 byte header đầu (magic → `n_items`, **không** phủ chính trường
  `crc32`) nối toàn bộ payload.
- Khi đọc, cả Python và JS kiểm tra: magic, `version`, `hash_id`, `k_hashes ≥ 1`,
  `m_bits ≥ 1`, kích thước file **đúng bằng** `32 + ceil(m/8)`, và CRC-32.
  Mọi sai lệch ném `BloomFormatError` (Python, lớp con `ValueError`) hoặc
  `Error` (JS). Nhờ CRC-32, mọi hỏng hóc 1 bit trong 160 byte đầu (và mọi bit
  payload) đều bị phát hiện (test xoay từng bit ở byte đầu/cuối mọi vị trí).
- Khi tải, Python chuẩn hoá các bit đệm `≥ m_bits` về 0; `bit_count()` bỏ qua
  chúng.
- `BloomFilter.save(path)` ghi nguyên tử (file tạm cùng thư mục + `fsync` +
  `os.replace`), tự tạo thư mục cha, không để lại file tạm khi lỗi.

## 4. Vì sao không có âm tính giả (T4)

Mỗi lần `add(x)` chỉ bật các bit (`0 → 1`) tại `idx_0(x), …, idx_{k−1}(x)`,
không bao giờ xoá bit. Nếu `x` đã được thêm, mọi bit đích của nó đều bằng 1;
các thao tác thêm phần tử khác chỉ có thể bật thêm bit, không thể làm bit trở
về 0. Do đó `x in filter` luôn trả `True` sau khi `add(x)` — **0 âm tính
giả**, bất kể va chạm băm hay mức đầy của bộ lọc. Sai số duy nhất có thể xảy
ra là **dương tính giả**: một phần tử chưa thêm có đủ `k` bit đích bằng 1.
Điều này đúng với cả `str` lẫn `bytes` (cùng một hàm băm trên byte UTF-8/thô),
kể cả chuỗi rỗng, Unicode, chuỗi dài, và với `m = 1`.

## 5. FPR lý thuyết và `k` tối ưu (T4)

Giả sử `k` hàm băm độc lập, ngẫu nhiên đều trên `m` bit. Sau khi thêm `n`
phần tử, xác suất một bit cố định còn bằng 0 xấp xỉ
`(1 − 1/m)^{kn} ≈ e^{−kn/m}`; một phần tử lạ có đủ `k` bit bằng 1 với xác
suất

```
p(m, k, n) = (1 − e^{−kn/m})^k.
```

Với `m` cố định, tối ưu hoá theo `k` cho `k* = (m/n) ln 2 ≈ 0,6931 m/n`,
khi đó `p ≈ (1/2)^{k*} ≈ 0,6185^{m/n}` (với `m/n = 15,2` → `k* = 10,535`,
làm tròn `k = 11`, `p ≈ 6,7644 × 10^{−4}`). Tăng `k` vượt `k*` làm FPR tăng
lại; giảm `m` làm FPR tăng theo hàm mũ.

Đây là **xấp xỉ** (không phải đẳng thức) vì bỏ qua tương quan giữa các bit
và giả thiết băm độc lập. Vì vậy N3 đo FPR thực nghiệm trên tập non-member
tách rời và kiểm định z (xem §6–§7).

## 6. Lưu ý double hashing: Kirsch–Mitzenmacher (2006) so với băm độc lập

Plan yêu cầu giải thích rõ sai số của double hashing so với giả thiết băm
ngẫu nhiên độc lập lý tưởng. Tóm tắt:

- **Mô hình lý tưởng:** `k` hàm băm độc lập, ngẫu nhiên đều đòi hỏi lưu/tính
  `k` giá trị băm độc lập (hoặc `k` lần băm). Khi đó công thức
  `(1 − e^{−kn/m})^k` chính xác trong giới hạn xấp xỉ `e^{−x}` ở trên.
- **Double hashing:** chỉ dùng 2 giá trị `h1, h2` rồi sinh
  `g_i(x) = (h1(x) + i·h2(x)) mod m`. Kirsch & Mitzenmacher, *Less Hashing,
  Same Performance: Building a Better Bloom Filter* (ESA 2006) chứng minh
  double hashing đạt **cùng tiệm cận** FPR với mô hình `k` hàm băm độc lập
  khi `m` lớn (với `k` cố định). Cách này cần hai giá trị băm — `O(log m)` bit
  ngẫu nhiên nếu mỗi giá trị có độ rộng `O(log m)` — thay vì `k` giá trị độc
  lập. Định lý là tiệm cận, không nói FPR bằng chính xác với mọi `m,k`; không
  gán một cận sai số hữu hạn `O(k/m)` cho cấu hình chung.
- **Nguồn sai số thực tế:** (a) các chỉ số trong cùng một lần băm nằm trên
  một **cấp số cộng** modulo `m` nên không độc lập thực sự; nếu `h2` có ước
  chung lớn với `m` (đặc biệt khi `m` chia hết cho nhiều số nguyên tố nhỏ
  hoặc `m` nhỏ) các chỉ số có thể trùng nhau hoặc phủ không đều; (b) xác
  suất `k` bit đích cùng được bật không đúng bằng tích các xác suất biên do
  tương quan giữa các bit trong bộ lọc; (c) với `m` cố định, `(1 − 1/m)^{kn}`
  khác `e^{−kn/m}` một lượng `O(kn/m^2)`.
- **Giảm thiểu trong đồ án:** `h2` được ép **lẻ** (`| 1`) để tránh `h2 = 0`
  hoặc bước nhảy chẵn (điều này không loại bỏ mọi ước chung với `m`); cấu hình
  dùng `m = 152.000.000 = 2^9 × 5^6 × 19`, `k = 11`. Không suy diễn một cận
  sai số hữu hạn chỉ từ tỉ lệ `m/k`; quan trọng nhất, FPR được **đo trực tiếp**
  trên ≥ 10^6 non-member tách rời rồi so với công thức bằng kiểm định z, thay
  vì chỉ tin công thức.
- **Kết luận:** double hashing là xấp xỉ hợp lệ và thực nghiệm khớp lý thuyết
  trong sai số lấy mẫu; công thức `(1 − e^{−kn/m})^k` nên được trình bày là
  xấp xỉ lý tưởng hoá, không phải bảo đảm chính xác tuyệt đối cho mọi `m, k`.

## 7. Kết quả thực đo

Các kết quả dưới đây là số đo thực tế của CLI/test, không phải số mô phỏng từ
công thức. Tập non-member dùng namespace synthetic riêng
`pafl|{seed}|nonmember|...`; khi builder nhận file thành viên, nó quét và loại
mọi va chạm chính xác trước khi tính FPR. Ngưỡng PASS của builder là
`|z| ≤ 4`, với `z = (FP − Np) / sqrt(Np(1−p))`.

### `--demo-check`: 10 triệu thành viên synthetic

- Seed `20261228`; 10.000.000 thành viên, 2.000.000 non-member;
  bộ lọc `m=152.000.000`, `k=11`, file **19.000.032 byte** (19,000 MB / 18,120 MiB).
- 0 âm tính giả trên **200.000** thành viên kiểm tra.
- FPR lý thuyết `p=0,0006764405`; số dương tính giả kỳ vọng `1.352,88`;
  thực đo **1.259 / 2.000.000 = 0,00062950** (0,06295%), `z = −2,55σ`,
  95% Wilson CI `[0,00059568; 0,00066523]` — đạt ngưỡng `|z| ≤ 4`.
- Fill thực tế `78.287.785 / 152.000.000 = 0,515051`; fill lý thuyết
  `0,515038`; FPR suy từ fill thực tế `0,00067664`.
- Build 76,98 s; lưu 0,04 s; reload/verify + kiểm thử 12,05 s; tổng 90,34 s.
  CRC được xác minh khi nạp lại; `checks: 10/10 PASS`.

Kết quả FPR thấp hơn giá trị kỳ vọng 2,55 độ lệch chuẩn nhưng nằm trong
khoảng dao động lấy mẫu đặt trước; **không** diễn giải đây là FPR tốt hơn có
ý nghĩa thống kê.

### Test quy mô lớn, cùng mật độ bit thiết kế

`tests/test_bloom.py` cũng thêm 500.000 thành viên và tra 1.000.000 non-member
với `m=7.600.000`, `k=11` (cùng `m/n=15,2` như N3): lý thuyết `p=0,00067644`,
ước lượng thực nghiệm tại lần chạy kiểm chứng **690 FP / 1.000.000**
(`p̂=0,000690`, `z=+0,52σ`); fill `0,515053` so với lý thuyết `0,515038`.
Test kiểm tra 50.000 thành viên (mẫu 1/10) và không có âm tính giả.

### Nguồn thật RockYou/SecLists

Chạy CLI trên **10.000.000 dòng không rỗng đầu tiên** của `data/raw/rockyou.txt`
(SHA-256 của file nguồn `6dfa76aa…19c1076`, đầy đủ provenance tại
`data/README.md`):

- `n=10.000.000`, `m=152.000.000`, `k=11`; file **19.000.032 byte**
  (19,000 MB / 18,120 MiB), SHA-256 bắt đầu `92529317c2262359…`.
- 0 âm tính giả trên **100.000** thành viên mẫu.
- Trên **1.000.000** non-member synthetic sau khi quét file để loại các
  giá trị trùng với thành viên: lý thuyết kỳ vọng `676,44` FP;
  thực đo **642 FP**, `p̂=0,00064200` (0,06420%), `z=−1,32σ`, 95% Wilson CI
  `[0,00059424; 0,00069360]` — đạt ngưỡng `|z| ≤ 4`.
- Fill thực tế `78.284.211 / 152.000.000 = 0,515028`; fill lý thuyết
  `0,515038`; FPR suy từ fill `0,00067630`.
- Build 78,48 s; lưu 0,05 s; reload/verify + kiểm tra 7,75 s; tổng 94,25 s;
  `checks: 6/6 PASS`.
- Đã đọc chính file `bloom_rockyou.bin` bằng `extension/bloom.js` trên Node.js:
  header `n_items=10.000.000`, CRC hợp lệ, thành viên mẫu truy vấn cho kết quả
  `true` và một non-member đối chứng cho `false`.
- File kết quả và JSON report ở `data/raw/bloom_rockyou.bin` và
  `data/raw/bloom_rockyou_report.json`; cả hai được gitignore cùng dữ liệu thô.


## 8. Cách dùng nhanh

### Python

```python
from core.bloom import BloomFilter, optimal_params, theoretical_fpr

m, k = optimal_params(10_000_000, 20_000_000)
bloom = BloomFilter.for_capacity(10_000_000, 20_000_000)  # m=152_000_000, k=11
bloom.add("password")
assert "password" in bloom
bloom.save("data/raw/bloom.bin")
loaded = BloomFilter.load("data/raw/bloom.bin")
```

### JavaScript / tiện ích (cục bộ, không mạng)

```js
// extension/bloom.js (UMD: <script> → globalThis.PassAuditBloom, hoặc require)
const bloom = require("./extension/bloom.js");
const filter = bloom.parsePAFL(arrayBuffer);   // kiểm tra magic/version/size/CRC-32
bloom.bloomContains(filter, "password");       // true/false, không phụ thuộc mạng
```

### CLI

```bash
pytest tests/test_bloom.py
python experiments/build_bloom.py --demo-check
python experiments/build_bloom.py --input data/raw/rockyou.txt --limit 10000000 \
  --negatives 1000000 --output data/raw/bloom.bin \
  --report data/raw/bloom_rockyou_report.json --strict
python experiments/build_bloom.py --help
```

Mã thoát của CLI: `0` thành công (hoặc có kiểm tra thất bại nhưng không bật
`--strict`/`--demo-check`), `1` có kiểm tra thất bại khi bật `--strict`
(luôn bật với `--demo-check`), `2` tham số/dữ liệu vào không hợp lệ.

## 9. Kiểm thử

`tests/test_bloom.py` gồm 84 test:

- tham số tối ưu `m, k` (kể cả số học phân số chính xác cho `reserve_ratio`),
  công thức FPR, các biên và lỗi tham số;
- hàm băm/chỉ số khớp fixture, phủ biên padding SHA-256, từ chối kiểu dữ
  liệu không hợp lệ, không chuẩn hoá hoa/thường/Unicode;
- 0 âm tính giả trên đầu vào biên (rỗng, Unicode, byte thô không UTF-8, chuỗi
  1000 ký tự), `add`/`add_many`/`bit_count`/`fill_ratio`, bố cục bit LSB-first;
- PAFL: offset header, CRC-32, bit đệm, `save` nguyên tử, round-trip, phát
  hiện mọi hỏng 1 bit, toàn bộ frame hỏng trong fixture;
- FPR thực nghiệm quy mô trung bình 500.000 thành viên + 1.000.000 non-member
  (cùng tỉ lệ `m/n = 15,2`, `k = 11` như N3) — xem §7;
- `experiments/build_bloom.py`: synthetic, file byte thô, `--negatives-file`,
  `--limit`, loại non-member trùng thành viên, CLI và mã thoát;
- cross-check `extension/bloom.js` qua Node.js: vector JSON, đọc file PAFL do
  Python ghi (kể cả header thiết kế 19.000.032 byte), từ chối file hỏng/cắt.

`core/bloom.py` chỉ import thư viện chuẩn (`hashlib`, `struct`, `zlib`, `math`,
`fractions`, `os`, `tempfile`, `pathlib`, `typing`) — test dùng `ast` xác nhận
không có `pybloom`, `bitarray`, `numpy`, `scipy`.
