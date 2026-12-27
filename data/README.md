# Nguồn dữ liệu & giấy phép (R5)

Mọi dữ liệu dùng trong đồ án đều được ghi rõ nguồn, tác giả, giấy phép và ngày
truy cập. Không commit dữ liệu thô nhạy cảm; các file lớn đặt trong thư mục
`data/raw/` (được `.gitignore`).

## Bảng trích dẫn

| File | Nội dung | Nguồn | Tác giả / Chủ sở hữu | Giấy phép | Ngày truy cập | Ghi chú xử lý |
|------|----------|-------|----------------------|-----------|---------------|---------------|
| `data/vi_wordlist.txt` | 2.583 từ/âm tiết tiếng Việt không dấu (chỉ `a-z`, không trùng lặp, đã sắp xếp) | Dẫn xuất từ `Viet74K.txt` của [duyet/vietnamese-wordlist](https://github.com/duyet/vietnamese-wordlist) / [Ho Ngoc Duc – Vietnamese word list](https://informatik.uni-leipzig.de/~duc/software/misc/wordlist.html) | Hồ Ngọc Đức (Ho Ngoc Duc) | GNU General Public License v2.0 (GPL-2.0) theo `LICENSE` của kho nguồn | 2026-12-28 | Bỏ dấu bằng Unicode NFD (`đ`→`d`), chuyển chữ thường, giữ token khớp `^[a-z]+$`, loại trùng lặp, sắp xếp từ điển |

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

<!--
Mẫu cho các milestone sau (M4, M5, ...): thêm dòng vào bảng trên và mô tả
- Tên file, kích thước, số dòng, SHA-256
- URL nguồn, tác giả/tổ chức, giấy phép, ngày truy cập
- Quy trình lọc/tái tạo và script đi kèm
-->
