"""Sinh ``tests/fixtures/bloom_vectors.json`` từ ``core.bloom`` (nguồn chuẩn Python).

Chạy lại khi (và chỉ khi) đặc tả hàm băm/định dạng PAFL thay đổi::

    python tests/fixtures/generate_bloom_vectors.py

Bộ vector được dùng cho cross-check Python ↔ JS/TS (``tests/test_bloom.py`` và
``tests/js/bloom_crosscheck.js``). Các test Python còn tự tính lại từng trường
từ ``core.bloom`` nên fixture lỗi thời sẽ bị phát hiện.
"""
from __future__ import annotations

import hashlib
import json
import struct
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.bloom import (  # noqa: E402
    BloomFilter,
    FORMAT_VERSION,
    HASH_SHA256_DOUBLE,
    HEADER_SIZE,
    MAGIC,
    hash_pair,
    bloom_indices,
    optimal_params,
    theoretical_fpr,
)

OUT_PATH = Path(__file__).with_name("bloom_vectors.json")

HASH_INPUTS = [
    "",
    "a",
    "b",
    "password",
    "P@ssw0rd!",
    "123456",
    "mật khẩu",
    "Mật Khẩu 123!",
    "пароль",
    "密码123",
    "😀🔐",
    "with space ",
    "\t\n",
    "a" * 55,   # biên padding SHA-256 (55 + 1 + 8 = 64)
    "a" * 56,   # 56 ký tự → cần thêm 1 block
    "a" * 63,
    "a" * 64,
    "a" * 65,
    "a" * 200,
]

INDEX_SPECS = [
    ("password", 152_000_000, 11),
    ("password", 64, 5),
    ("mật khẩu", 152_000_000, 11),
    ("😀🔐", 152_000_000, 11),
    ("x", 1, 3),
    ("abc", 13, 4),
    ("", 8, 8),
    ("P@ssw0rd!", 1000, 7),
]

BLOOM_SPECS = [
    (
        "small_1024",
        1024,
        5,
        ["password", "123456", "qwerty", "mật khẩu", "😀🔐", ""],
        ["Password", "password", "", "không có", "123456", "qwerty", "mật khẩu", "😀🔐", "letmein", "1234567"],
    ),
    (
        "odd_bits_13",
        13,
        3,
        ["a", "b", "c"],
        ["a", "b", "c", "d", "e", "ab", ""],
    ),
    (
        "single_bit",
        1,
        1,
        ["anything"],
        ["anything", "other", ""],
    ),
]

CRC_INPUTS = [
    b"",
    b"123456789",
    MAGIC,
    b"The quick brown fox jumps over the lazy dog",
]


def build_vectors() -> dict:
    """Dựng toàn bộ bộ vector tất định (không phụ thuộc thời gian/ngẫu nhiên)."""
    hash_cases = []
    for text in HASH_INPUTS:
        raw = text.encode("utf-8")
        h1, h2 = hash_pair(text)
        hash_cases.append(
            {
                "input": text,
                "utf8_hex": raw.hex(),
                "sha256": hashlib.sha256(raw).hexdigest(),
                "h1": h1,
                "h2": h2,
            }
        )

    index_cases = []
    for text, m_bits, k_hashes in INDEX_SPECS:
        index_cases.append(
            {
                "input": text,
                "m_bits": m_bits,
                "k_hashes": k_hashes,
                "indices": list(bloom_indices(text, m_bits, k_hashes)),
            }
        )

    bloom_cases = []
    for name, m_bits, k_hashes, members, queries in BLOOM_SPECS:
        bloom = BloomFilter(m_bits, k_hashes)
        for member in members:
            bloom.add(member)
        frame = bloom.to_bytes()
        bloom_cases.append(
            {
                "name": name,
                "m_bits": m_bits,
                "k_hashes": k_hashes,
                "n_items": len(members),
                "members": members,
                "queries": [[q, q in bloom] for q in queries],
                "bitset_hex": frame[HEADER_SIZE:].hex(),
                "frame_hex": frame.hex(),
                "file_bytes": len(frame),
                "crc32": struct.unpack_from("<I", frame, 28)[0],
                "bit_count": bloom.bit_count(),
            }
        )

    crc_cases = [{"hex": raw.hex(), "crc32": zlib.crc32(raw) & 0xFFFFFFFF} for raw in CRC_INPUTS]

    base = bytes.fromhex(bloom_cases[0]["frame_hex"])
    malformed = []

    def add_malformed(name: str, data: bytes) -> None:
        malformed.append({"name": name, "frame_hex": data.hex()})

    mutated = bytearray(base)
    mutated[0] ^= 0x01
    add_malformed("bad_magic", bytes(mutated))
    mutated = bytearray(base)
    struct.pack_into("<H", mutated, 4, 2)
    add_malformed("bad_version", bytes(mutated))
    mutated = bytearray(base)
    struct.pack_into("<H", mutated, 6, 2)
    add_malformed("bad_hash_id", bytes(mutated))
    mutated = bytearray(base)
    struct.pack_into("<I", mutated, 8, 0)
    add_malformed("k_zero", bytes(mutated))
    mutated = bytearray(base)
    struct.pack_into("<Q", mutated, 12, 0)
    add_malformed("m_zero", bytes(mutated))
    mutated = bytearray(base)
    mutated[-1] ^= 0x01
    add_malformed("bad_crc_payload", bytes(mutated))
    mutated = bytearray(base)
    mutated[20] ^= 0x01
    add_malformed("bad_crc_header", bytes(mutated))
    add_malformed("truncated", base[:-1])
    add_malformed("trailing", base + b"\x00")
    add_malformed("short", base[:10])
    add_malformed("empty", b"")

    design_m, design_k = optimal_params(10_000_000, 20_000_000)
    empty = BloomFilter(design_m, design_k)
    design = {
        "n_items": 10_000_000,
        "max_bytes": 20_000_000,
        "reserve_ratio": 0.05,
        "m_bits": design_m,
        "k_hashes": design_k,
        "payload_bytes": design_m // 8,
        "file_bytes": empty.size_bytes,
        "theoretical_fpr": theoretical_fpr(design_m, design_k, 10_000_000),
    }

    return {
        "format": "passaudit-bloom-vectors-v1",
        "spec": {
            "magic": MAGIC.decode("ascii"),
            "version": FORMAT_VERSION,
            "hash_id": HASH_SHA256_DOUBLE,
            "header_bytes": HEADER_SIZE,
            "hash": "SHA-256(UTF-8(input)); h1=uint32be(d[0:4]); h2=uint32be(d[4:8])|1",
            "index": "idx_i = (h1 + i*h2) mod m_bits, i = 0..k-1 (double hashing)",
            "bit_order": "byte = idx >> 3; mask = 1 << (idx & 7) (LSB-first); padding bits >= m_bits are zero",
            "crc32": "IEEE 802.3 (zlib.crc32, poly 0xEDB88320) over header[0:28] + payload[32:]",
            "header_layout_le": [
                "magic[4]",
                "version:u16",
                "hash_id:u16",
                "k_hashes:u32",
                "m_bits:u64",
                "n_items:u64",
                "crc32:u32",
            ],
        },
        "design": design,
        "hash_cases": hash_cases,
        "index_cases": index_cases,
        "bloom_cases": bloom_cases,
        "crc_cases": crc_cases,
        "malformed_frames": malformed,
    }


def main() -> None:
    vectors = build_vectors()
    OUT_PATH.write_text(json.dumps(vectors, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    # In ASCII để không lỗi mã hoá console Windows (cp1252).
    print(f"Wrote {OUT_PATH} ({OUT_PATH.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
