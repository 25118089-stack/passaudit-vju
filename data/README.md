# Nguồn dữ liệu & giấy phép (R5)

Mọi dữ liệu dùng trong đồ án đều được ghi rõ nguồn, tác giả, giấy phép và ngày
truy cập. Không commit dữ liệu thô nhạy cảm; các file lớn đặt trong thư mục
`data/raw/` (được `.gitignore`).

## Bảng trích dẫn

| File | Nội dung | Nguồn | Tác giả / Chủ sở hữu | Giấy phép | Ngày truy cập | Ghi chú xử lý |
|------|----------|-------|----------------------|-----------|---------------|---------------|
| `data/vi_wordlist.txt` | 2.583 từ/âm tiết tiếng Việt không dấu (chỉ `a-z`, không trùng lặp, đã sắp xếp) | Dẫn xuất từ `Viet74K.txt` của [duyet/vietnamese-wordlist](https://github.com/duyet/vietnamese-wordlist) / [Ho Ngoc Duc – Vietnamese word list](https://informatik.uni-leipzig.de/~duc/software/misc/wordlist.html) | Hồ Ngọc Đức (Ho Ngoc Duc) | GNU General Public License v2.0 (GPL-2.0) theo `LICENSE` của kho nguồn | 2026-12-28 | Bỏ dấu bằng Unicode NFD (`đ`→`d`), chuyển chữ thường, giữ token khớp `^[a-z]+$`, loại trùng lặp, sắp xếp từ điển |
| `data/raw/rockyou.txt` (giải nén từ `data/raw/rockyou.txt.tar.gz`, **không commit**) | 14.344.391 dòng (1 dòng rỗng, còn 14.344.390 mật khẩu); 139.921.497 byte; mật khẩu leak phổ biến | [SecLists – `Passwords/Leaked-Databases/rockyou.txt.tar.gz`](https://raw.githubusercontent.com/danielmiessler/SecLists/master/Passwords/Leaked-Databases/rockyou.txt.tar.gz) | Daniel Miessler / SecLists (kho gốc RockYou do Rob Bowes duy trì theo `Passwords/README.md`) | MIT (theo `LICENSE` của SecLists, Copyright (c) 2018 Daniel Miessler); dữ liệu gốc là mật khẩu rò rỉ từ vụ RockYou (2009) | 2026-12-28 | Giữ nguyên byte thô từng dòng (cắt `\r\n`, bỏ dòng rỗng, **không** giải mã lại); dùng 10.000.000 dòng đầu cho bộ lọc Bloom M4 (`--limit 10000000`), xem `docs/bloom.md` |
| `data/raw/xato-net-10-million-passwords.txt` (**không commit**) | 5.189.454 dòng (1 dòng rỗng; 5.189.401 mật khẩu không rỗng duy nhất, 52 dòng trùng); 48.312.893 byte; danh sách mật khẩu phổ biến (đã lọc trùng theo SecLists) | [SecLists – `Passwords/Common-Credentials/xato-net-10-million-passwords.txt`](https://raw.githubusercontent.com/danielmiessler/SecLists/master/Passwords/Common-Credentials/xato-net-10-million-passwords.txt) | Daniel Miessler / SecLists (danh sách gốc từ Xato Network) | MIT (theo `LICENSE` của SecLists, Copyright (c) 2018 Daniel Miessler) | 2026-12-28 | Giữ nguyên byte thô từng dòng; dùng làm nguồn mật khẩu công khai thứ hai/đối chứng kích thước ~5,2 triệu mục |

### Chi tiết `data/vi_wordlist.txt` (M3, F4)

- **Nguồn gốc:** `https://raw.githubusercontent.com/duyet/vietnamese-wordlist/master/Viet74K.txt`
  (kho: `https://github.com/duyet/vietnamese-wordlist`, tệp giấy phép:
  `https://github.com/duyet/vietnamese-wordlist/blob/master/LICENSE`).
- **Giấy phép:** GNU General Public License, phiên bản 2 (GPL-2.0). File
  `data/vi_wordlist.txt` là tác phẩm phái sinh (đã lọc/biến đổi) từ `Viet74K.txt`
  nên cũng được phân phối theo GPL-2.0; giữ nguyên thông báo nguồn và giấy phép
  này khi phân phối lại.
- **Ngày truy cập:** 2026-12-28.
- **Kích thước & entropy:** 2.583 từ; `log2(2583) ≈ 11,335 bit/từ` (đạt yêu cầu
  `≥ 11` bit/từ, `≥ 2048` từ); cụm 6 từ có entropy `log2(2583^6) ≈ 68,01 bit`.
- **Từ vựng:** gồm các âm tiết/từ đơn tiếng Việt không dấu cùng một số từ mượn
  đã chuẩn hóa trong từ điển gốc (ví dụ `computer`, `alpha`, `yoga`); đã loại bỏ
  mọi cụm nhiều từ (khoảng trắng, gạch nối), chữ số, chữ hoa và ký tự ngoài `a-z`.
- **Tính toàn vẹn:** SHA-256 của `data/vi_wordlist.txt`:
  `7bcf859f0a1f510655ae05d1ce56055997f7dea97f92f1e706df322e4b529daf`.
- **Tái tạo:**

  ```bash
  mkdir -p data/raw
  curl -L -o data/raw/Viet74K.txt \
    https://raw.githubusercontent.com/duyet/vietnamese-wordlist/master/Viet74K.txt
  python data/build_vi_wordlist.py data/raw/Viet74K.txt data/vi_wordlist.txt
  ```

  Script `data/build_vi_wordlist.py` tự kiểm tra tối thiểu 2048 từ trước khi ghi.

### Chi tiết nguồn mật khẩu công khai cho M4 (F6, T4, N3)

Hai danh sách dưới đây chỉ phục vụ xây dựng/kiểm chứng bộ lọc Bloom
`bloom.bin` (M4) và được tải về `data/raw/` — thư mục **đã gitignore**, không
đưa vào lịch sử git. Không commit file thô hay `*.bin`; báo cáo chỉ ghi nguồn,
kích thước, SHA-256 và thống kê tổng hợp (không in mật khẩu thật đã lấy mẫu).

#### 1. `data/raw/rockyou.txt` (nguồn chính cho N3: 10^7 mục)

- **Nguồn:** SecLists (Daniel Miessler), thư mục `Passwords/Leaked-Databases/`:
  `https://raw.githubusercontent.com/danielmiessler/SecLists/master/Passwords/Leaked-Databases/rockyou.txt.tar.gz`.
  Đây là bản sao của danh sách RockYou nổi tiếng (vụ rò rỉ năm 2009; Rob Bowes
  duy trì danh sách theo `Passwords/README.md` của SecLists).
- **Giấy phép:** kho SecLists phát hành theo **MIT License** (`LICENSE`:
  `Copyright (c) 2018 Daniel Miessler`). Lưu ý: bản thân chuỗi mật khẩu là dữ
  liệu rò rỉ lịch sử, chỉ dùng cho nghiên cứu/đánh giá bảo mật trong đồ án;
  không phân phối lại file thô.
- **Ngày truy cập:** 2026-12-28.
- **File tải về:** `data/raw/rockyou.txt.tar.gz`, 53.291.283 byte, SHA-256
  `47c070a029bcdb4cbd0e02c69fed136ef46dce4048ddbadf177daa5e885b8172`.
- **Sau khi giải nén:** `data/raw/rockyou.txt`, 139.921.497 byte, SHA-256
  `6dfa76aa0e02303994fd1062d0ac983f0b69ece5474d85a5bba36362e19c1076`;
  14.344.391 dòng, trong đó 1 dòng rỗng, 218 dòng không phải UTF-8 hợp lệ,
  độ dài tối đa 285 byte, trung bình 8,754 byte/mật khẩu; bắt đầu bằng
  `123456`, `12345`, `123456789`.
- **Xử lý:** đọc **byte thô** từng dòng, cắt `\r\n`, bỏ dòng rỗng (còn
  14.344.390 mục); không giải mã/chuẩn hoá để giữ nguyên cả 218 dòng không
  UTF-8. Băm SHA-256 trên chính byte thô đó, trùng khớp với UTF-8 của
  extension với mọi mật khẩu ASCII. `experiments/build_bloom.py --input
  data/raw/rockyou.txt --limit 10000000` lấy 10.000.000 dòng không rỗng đầu
  tiên (vẫn ≥ 10^7 mục của N3).
- **Tái tạo:**

  ```bash
  mkdir -p data/raw
  curl -L -o data/raw/rockyou.txt.tar.gz \
    https://raw.githubusercontent.com/danielmiessler/SecLists/master/Passwords/Leaked-Databases/rockyou.txt.tar.gz
  tar -xzf data/raw/rockyou.txt.tar.gz -C data/raw
  python experiments/build_bloom.py --input data/raw/rockyou.txt --limit 10000000 \
    --negatives 1000000 --output data/raw/bloom.bin \
    --report data/raw/bloom_rockyou_report.json --strict
  ```

#### 2. `data/raw/xato-net-10-million-passwords.txt` (nguồn phụ/đối chứng)

- **Nguồn:** SecLists, `Passwords/Common-Credentials/xato-net-10-million-passwords.txt`:
  `https://raw.githubusercontent.com/danielmiessler/SecLists/master/Passwords/Common-Credentials/xato-net-10-million-passwords.txt`
  (danh sách mật khẩu phổ biến theo tần suất, nguồn gốc Xato Network;
  `Common-Credentials/README.md` ghi nhận danh sách đã lọc trùng còn
  5.189.454 mục).
- **Giấy phép:** MIT (SecLists, `Copyright (c) 2018 Daniel Miessler`); cùng
  lưu ý chỉ dùng cho nghiên cứu, không phân phối lại file thô.
- **Ngày truy cập:** 2026-12-28.
- **Kích thước & nội dung:** 48.312.893 byte, SHA-256
  `c95989fecfae9c91aa9f5c730344d5cabd6335bb094c9c60aba16bf1742a72fe`;
  5.189.454 dòng, 1 dòng rỗng → 5.189.453 dòng không rỗng; kiểm tra thực tế
  có 5.189.401 giá trị không rỗng duy nhất (52 dòng trùng lặp); toàn bộ là
  UTF-8/ASCII hợp lệ, độ dài tối đa 42 byte, trung bình 8,31 byte.
- **Xử lý:** cùng cách đọc byte thô như RockYou. Đây là phương án dự phòng
  khi chưa tải RockYou (không đạt 10^7 mục nên chỉ dùng để đối chứng thêm,
  không thay thế N3).
- **Tái tạo:**

  ```bash
  curl -L -o data/raw/xato-net-10-million-passwords.txt \
    https://raw.githubusercontent.com/danielmiessler/SecLists/master/Passwords/Common-Credentials/xato-net-10-million-passwords.txt
  python experiments/build_bloom.py --input data/raw/xato-net-10-million-passwords.txt \
    --negatives 1000000 --output data/raw/bloom_xato.bin \
    --report data/raw/bloom_xato_report.json --strict
  ```

#### Tập non-member và chế độ synthetic

- Khi dùng `--input`, `experiments/build_bloom.py` mặc định sinh non-member
  synthetic tất định `pafl|{seed}|nonmember|{i:08d}` (`seed=20261228`), rồi
  quét **toàn bộ** file đầu vào ở lượt đếm đầu để loại mọi non-member trùng
  với một dòng thành viên (trường `excluded_collisions_with_members` trong
  báo cáo). Nhờ vậy tập đo FPR thực sự rời khỏi tập thành viên. Có thể truyền
  `--negatives-file` để dùng danh sách non-member riêng (cũng được kiểm tra
  vắng mặt bằng cách loại trùng với file thành viên).
- `--demo-check` không cần tải dữ liệu ngoài: dùng 10.000.000 thành viên
  synthetic `pafl|{seed}|member|{i:08d}`, 2.000.000 non-member
  `pafl|{seed}|nonmember|{i:08d}`, kiểm tra file ≤ 20 MB, 0 âm tính giả trên
  mẫu 200.000 thành viên và FPR trên 2.000.000 non-member so với lý thuyết
  (|z| ≤ 4). Kết quả đo ghi trong `docs/bloom.md`.

<!--
Mẫu cho các milestone sau (M5, ...): thêm dòng vào bảng trên và mô tả
- Tên file, kích thước, số dòng, SHA-256
- URL nguồn, tác giả/tổ chức, giấy phép, ngày truy cập
- Quy trình lọc/tái tạo và script đi kèm
-->
