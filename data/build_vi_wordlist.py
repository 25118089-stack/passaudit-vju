"""Tái tạo ``data/vi_wordlist.txt`` từ danh sách gốc Viet74K (GPL-2.0).

Cách dùng::

    # Tải file gốc (không commit vào repo) rồi chạy:
    python data/build_vi_wordlist.py data/raw/Viet74K.txt

Quy tắc làm sạch:
- Bỏ dấu tiếng Việt bằng Unicode NFD (``đ``/``Đ`` -> ``d``/``D`` trước khi NFD);
- Chuyển chữ thường;
- Chỉ giữ token toàn chữ cái ASCII ``a-z`` (loại bỏ khoảng trắng, dấu gạch
  nối, chữ số, ký tự đặc biệt của các cụm từ/phiên âm nhiều từ);
- Loại trùng lặp và sắp xếp theo thứ tự từ điển.
"""
from __future__ import annotations

import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DEFAULT_SOURCE = ROOT / "raw" / "Viet74K.txt"
DEFAULT_OUTPUT = ROOT / "vi_wordlist.txt"
WORD_RE = re.compile(r"[a-z]+")


def strip_vietnamese_accents(text: str) -> str:
    text = text.replace("đ", "d").replace("Đ", "D")
    decomposed = unicodedata.normalize("NFD", text)
    return "".join(
        ch for ch in decomposed if unicodedata.category(ch) != "Mn"
    )


def build_wordlist(source_path: Path) -> list[str]:
    words = set()
    for line in source_path.read_text(encoding="utf-8").splitlines():
        candidate = strip_vietnamese_accents(line.strip()).lower()
        if WORD_RE.fullmatch(candidate):
            words.add(candidate)
    return sorted(words)


def main(argv: list[str]) -> int:
    source = Path(argv[1]) if len(argv) > 1 else DEFAULT_SOURCE
    output = Path(argv[2]) if len(argv) > 2 else DEFAULT_OUTPUT
    words = build_wordlist(source)
    if len(words) < 2048:
        raise SystemExit(f"Chỉ có {len(words)} từ (< 2048); kiểm tra lại file nguồn")
    output.write_text("\n".join(words) + "\n", encoding="utf-8", newline="\n")
    print(f"Wrote {len(words)} words to {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
