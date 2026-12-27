"""Kiểm thử M4 — bộ lọc Bloom (F6, T4, N3).

Phạm vi:
- Tham số tối ưu ``m, k`` và FPR lý thuyết ``(1 - e^{-kn/m})^k`` (T4, N3).
- Hàm băm ``hash_id = 1`` tất định, đồng nhất Python ↔ JS (test vector JSON).
- Định dạng PAFL v1: header 32 byte, CRC-32, phát hiện mọi hỏng hóc 1 bit.
- 0 âm tính giả, kể cả đầu vào biên (rỗng, Unicode, byte thô, chuỗi dài).
- FPR thực nghiệm trên tập lớn (500.000 thành viên, 1.000.000 non-member)
  khớp lý thuyết (cùng tỉ lệ m/n = 15,2; k = 11 như thiết kế N3).
- ``experiments/build_bloom.py``: chế độ synthetic, chế độ file (xác minh
  non-member vắng mặt), CLI, tính tất định và báo cáo.
- Cross-check ``extension/bloom.js`` với Python qua Node.js.

Ghi chú: các test JS cần Node.js ≥ 18 trong PATH (hoặc biến môi trường
``PASSAUDIT_NODE`` trỏ tới ``node``/``node.exe``); nếu thiếu sẽ được skip
rõ ràng (không fail), còn các test Python vẫn chạy đầy đủ.
"""
from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import math
import os
import random
import shutil
import struct
import subprocess
import sys
import zlib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.bloom import (  # noqa: E402
    DEFAULT_MAX_BYTES,
    DEFAULT_RESERVE_RATIO,
    DESIGN_N,
    FORMAT_VERSION,
    HASH_SHA256_DOUBLE,
    HEADER_SIZE,
    MAGIC,
    BloomFilter,
    BloomFormatError,
    bloom_indices,
    hash_pair,
    optimal_k,
    optimal_params,
    theoretical_fpr,
)

FIXTURES_DIR = ROOT / "tests" / "fixtures"
VECTORS_PATH = FIXTURES_DIR / "bloom_vectors.json"
GENERATOR_PATH = FIXTURES_DIR / "generate_bloom_vectors.py"
JS_RUNNER = ROOT / "tests" / "js" / "bloom_crosscheck.js"
NODE = os.environ.get("PASSAUDIT_NODE") or shutil.which("node")
NODE_SKIP_REASON = (
    "Cần Node.js ≥ 18 trong PATH hoặc biến môi trường PASSAUDIT_NODE để chạy cross-check JS"
)
PNG_CRC_CHECK = 0xCBF43926  # CRC-32 của b"123456789"


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _load_vectors() -> dict:
    return json.loads(VECTORS_PATH.read_text(encoding="utf-8"))


def _load_module_from_path(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def vectors() -> dict:
    return _load_vectors()


@pytest.fixture(scope="module")
def build_mod():
    return _load_module_from_path("passaudit_build_bloom_m4", ROOT / "experiments" / "build_bloom.py")


def _run_node(*args: object, timeout: int = 180) -> tuple[int, str, str]:
    proc = subprocess.run(
        [NODE, str(JS_RUNNER), *(str(a) for a in args)],
        capture_output=True,
        timeout=timeout,
    )
    return proc.returncode, proc.stdout.decode("utf-8"), proc.stderr.decode("utf-8", "replace")


# ---------------------------------------------------------------------------
# 1. Tham số tối ưu, FPR lý thuyết
# ---------------------------------------------------------------------------

def test_design_parameters_match_n3(vectors):
    """Thiết kế chốt: n=10^7, ngân sách 20 MB → m=152.000.000 bit, k=11, file 19.000.032 byte."""
    m, k = optimal_params(DESIGN_N, DEFAULT_MAX_BYTES)
    assert (m, k) == (152_000_000, 11)
    assert DEFAULT_RESERVE_RATIO == 0.05

    bloom = BloomFilter.for_capacity(10_000_000, 20_000_000)
    assert (bloom.m_bits, bloom.k_hashes, bloom.n_items) == (152_000_000, 11, 0)
    assert bloom.payload_bytes == 19_000_000
    assert bloom.size_bytes == 19_000_032  # 19,000032 MB thập phân
    assert bloom.size_bytes <= 20_000_000  # ≤ 20 MB thập phân
    assert bloom.size_bytes == 32 + 19_000_000 * 8 // 8
    assert bloom.size_bytes / (1 << 20) == pytest.approx(18.1198, abs=1e-3)
    assert bloom.size_bytes < 20_000_000 - 900_000  # còn dư gần 1 MB dự phòng

    p = theoretical_fpr(m, k, 10_000_000)
    assert p == pytest.approx(0.0006764405168941741, rel=1e-12)
    assert p == pytest.approx(0.000674, rel=0.01)  # giá trị làm tròn trong plan.md
    assert 0.00067 < p < 0.00068
    assert 1.0 / p == pytest.approx(1478.3, abs=0.5)  # ~1/1484 trong plan.md

    # Fixture phải ghi đúng thông số thiết kế.
    design = vectors["design"]
    assert design["m_bits"] == m
    assert design["k_hashes"] == k
    assert design["payload_bytes"] == 19_000_000
    assert design["file_bytes"] == 19_000_032
    assert design["theoretical_fpr"] == pytest.approx(p, rel=1e-12)


@pytest.mark.parametrize(
    "n_items,max_bytes,reserve_ratio,expected",
    [
        (10_000_000, 20_000_000, 0.05, (152_000_000, 11)),
        (500_000, 950_032, 0.0, (7_600_000, 11)),          # cấu hình test FPR lớn
        (5_189_454, 20_000_000, 0.05, (152_000_000, 20)),  # xato 5,19M: k tối ưu tăng lên 20
        (10, 1_000, 0.05, (7_600, 527)),
        (3, 40, 0.0, (64, 15)),
        (100, 1_000, 0.0, (7_744, 54)),
        (1, 100_000, 0.0, (799_744, 554_340)),
        (7, 33, 0.0, (8, 1)),
        (1, 100, 0.0, (544, 377)),
        (1, 132, 0.0, (800, 555)),
        (10, 100, 0.5, (400, 28)),
    ],
)
def test_optimal_params_formula_and_budget(n_items, max_bytes, reserve_ratio, expected):
    m_bits, k_hashes = optimal_params(n_items, max_bytes, reserve_ratio=reserve_ratio)
    exp_m, exp_k = expected
    assert (m_bits, k_hashes) == (exp_m, exp_k)
    # m luôn là bội số của 8 (căn theo byte) và k theo công thức làm tròn nửa lên.
    assert m_bits % 8 == 0
    assert k_hashes == max(1, math.floor((m_bits / n_items) * math.log(2) + 0.5))
    assert k_hashes == max(1, optimal_k(m_bits, n_items))
    payload_bytes = m_bits // 8
    usable_bytes = math.floor(max_bytes * (1 - reserve_ratio) + 1e-9)
    assert payload_bytes <= usable_bytes
    assert HEADER_SIZE + payload_bytes <= max_bytes
    # Công thức payload: min(floor(max_bytes*(1-reserve)), max_bytes-HEADER_SIZE)
    assert payload_bytes == min(usable_bytes, max_bytes - HEADER_SIZE)


def test_optimal_params_uses_exact_fraction_arithmetic():
    """0.05 là số thập phân hữu hạn; không được mất 1 byte vì sai số dấu phẩy động."""
    for max_bytes in (100_000, 1_000_000, 20_000_000, 950_032, 123_456_789):
        m_bits, _ = optimal_params(1_000, max_bytes, reserve_ratio=0.05)
        assert m_bits // 8 == (max_bytes * 95) // 100
    # Tỉ lệ dự phòng dạng phân số cũng được hỗ trợ.
    from fractions import Fraction
    assert optimal_params(10, 1_000, reserve_ratio=Fraction(1, 2))[0] == (500 * 8)
    # reserve_ratio=0 dùng tối đa ngân sách trừ header.
    assert optimal_params(10, 1_000, reserve_ratio=0) == (968 * 8, optimal_k(968 * 8, 10))
    # header_bytes tùy chỉnh: payload = min(usable, max_bytes - header_bytes).
    assert optimal_params(10, 100, reserve_ratio=0.0, header_bytes=0)[0] == 800
    assert optimal_params(10, 100, reserve_ratio=0.0, header_bytes=20)[0] == 640


@pytest.mark.parametrize(
    "args,kwargs",
    [
        ((0, 100), {}),
        ((-1, 100), {}),
        ((True, 100), {}),
        ((10.0, 100), {}),
        (("10", 100), {}),
        ((10, 0), {}),
        ((10, 32), {}),      # chỉ đủ header, không có payload
        ((10, 31), {}),
        ((10, 100), {"reserve_ratio": -0.01}),
        ((10, 100), {"reserve_ratio": 1.0}),
        ((10, 100), {"reserve_ratio": 1.5}),
        ((10, 100), {"reserve_ratio": 0.99999999}),
        ((10, 100), {"reserve_ratio": True}),
        ((10, 100), {"reserve_ratio": "0.05"}),
        ((10, 100), {"reserve_ratio": float("nan")}),
        ((10, 100), {"reserve_ratio": float("inf")}),
        ((10, 100), {"header_bytes": -1}),
        ((10, 100), {"header_bytes": 101}),
    ],
)
def test_optimal_params_rejects_invalid_arguments(args, kwargs):
    with pytest.raises(ValueError):
        optimal_params(*args, **kwargs)


def test_theoretical_fpr_formula_and_edges():
    cases = [
        (152_000_000, 11, 10_000_000),
        (1_024, 5, 6),
        (7_600_000, 11, 500_000),
        (100, 1, 1),
        (64, 20, 3),
    ]
    for m, k, n in cases:
        direct = (1.0 - math.exp(-k * n / m)) ** k
        assert theoretical_fpr(m, k, n) == pytest.approx(direct, rel=1e-12, abs=1e-15)
        assert 0.0 <= theoretical_fpr(m, k, n) <= 1.0

    # n = 0 → không thể có dương tính giả.
    assert theoretical_fpr(152_000_000, 11, 0) == 0.0
    # Bão hoà: kn/m rất lớn → FPR tiến tới 1 (không OverflowError).
    assert theoretical_fpr(8, 1, 10**6) == 1.0
    assert theoretical_fpr(1, 10, 5) == 1.0
    # k càng lớn chưa chắc tốt hơn khi đã vượt k*; kiểm tra tính đơn điệu đúng chiều.
    assert theoretical_fpr(1_000, 5, 10) < theoretical_fpr(1_000, 5, 20)   # n tăng → FPR tăng
    assert theoretical_fpr(2_000, 5, 20) < theoretical_fpr(1_000, 5, 20)   # m tăng → FPR giảm
    # Với n rất nhỏ, -expm1 giữ độ chính xác (không bị 1 - exp(-x) ≈ 0).
    tiny = theoretical_fpr(10**12, 3, 1)
    assert tiny == pytest.approx((3 / 10**12) ** 3, rel=1e-4)  # ≈ 2,7e-35, không bị underflow về 0
    assert tiny > 0.0


@pytest.mark.parametrize(
    "args",
    [
        (0, 1, 1),
        (-1, 1, 1),
        (1, 0, 1),
        (1, -1, 1),
        (1, 1, -1),
        (1.0, 1, 1),
        (1, True, 1),
        (1, 1, "3"),
    ],
)
def test_theoretical_fpr_rejects_invalid_arguments(args):
    with pytest.raises(ValueError):
        theoretical_fpr(*args)


# ---------------------------------------------------------------------------
# 2. Hàm băm, chỉ số bit và bộ test vector
# ---------------------------------------------------------------------------

def test_vectors_file_is_in_sync_with_generator(vectors):
    generator = _load_module_from_path("passaudit_bloom_vector_generator", GENERATOR_PATH)
    assert generator.build_vectors() == vectors


def test_hash_pair_matches_fixture_and_utf8(vectors):
    assert len(vectors["hash_cases"]) >= 15
    for case in vectors["hash_cases"]:
        text = case["input"]
        raw = text.encode("utf-8")
        assert raw.hex() == case["utf8_hex"]
        digest = hashlib.sha256(raw).hexdigest()
        assert digest == case["sha256"]
        h1, h2 = hash_pair(text)
        assert h1 == case["h1"]
        assert h2 == case["h2"]
        assert 0 <= h1 <= 0xFFFFFFFF
        assert 0 <= h2 <= 0xFFFFFFFF
        assert h2 & 1 == 1  # h2 luôn lẻ để khác 0 và tránh bước nhảy chia hết cho 2
        # bytes/bytearray/memoryview cho cùng kết quả với str (UTF-8).
        assert hash_pair(raw) == (h1, h2)
        assert hash_pair(bytearray(raw)) == (h1, h2)
        assert hash_pair(memoryview(raw)) == (h1, h2)
        # Công thức trực tiếp từ digest SHA-256.
        digest_bytes = hashlib.sha256(raw).digest()
        assert h1 == int.from_bytes(digest_bytes[:4], "big")
        assert h2 == (int.from_bytes(digest_bytes[4:8], "big") | 1)


def test_hash_pair_covers_sha256_padding_boundaries(vectors):
    lengths = {len(c["input"].encode("utf-8")) for c in vectors["hash_cases"]}
    assert {55, 56, 63, 64, 65}.issubset(lengths)
    # Các chuỗi khác nhau (kể cả khác hoa/thường, NFC/NFD) phải cho hash khác nhau.
    assert hash_pair("password") != hash_pair("Password")
    assert hash_pair("mật khẩu") != hash_pair("mật khẩu ")
    assert hash_pair("") == (int.from_bytes(hashlib.sha256(b"").digest()[:4], "big"),
                             int.from_bytes(hashlib.sha256(b"").digest()[4:8], "big") | 1)


@pytest.mark.parametrize("bad", [123, None, 3.5, ["a"], object()])
def test_hash_and_filter_reject_non_string_non_bytes(bad):
    with pytest.raises(TypeError):
        hash_pair(bad)
    with pytest.raises(TypeError):
        bloom_indices(bad, 100, 3)
    bloom = BloomFilter(100, 3)
    with pytest.raises(TypeError):
        bloom.add(bad)
    assert bloom.n_items == 0  # add lỗi không được tăng n_items
    with pytest.raises(TypeError):
        bad in bloom  # __contains__ ném TypeError, không trả bool


def test_bloom_indices_match_fixture_and_direct_formula(vectors):
    assert len(vectors["index_cases"]) >= 6
    for case in vectors["index_cases"]:
        m_bits, k_hashes = case["m_bits"], case["k_hashes"]
        indices = bloom_indices(case["input"], m_bits, k_hashes)
        assert isinstance(indices, tuple)
        assert list(indices) == case["indices"]
        assert len(indices) == k_hashes
        h1, h2 = hash_pair(case["input"])
        assert list(indices) == [(h1 + i * h2) % m_bits for i in range(k_hashes)]
        assert all(0 <= idx < m_bits for idx in indices)
    assert bloom_indices("x", 1, 3) == (0, 0, 0)


@pytest.mark.parametrize("bad_m,bad_k", [(0, 1), (10, 0), (-5, 2), (10.0, 2), (10, True)])
def test_bloom_indices_rejects_invalid_params(bad_m, bad_k):
    with pytest.raises(ValueError):
        bloom_indices("x", bad_m, bad_k)


# ---------------------------------------------------------------------------
# 3. BloomFilter: 0 âm tính giả, thêm/tra cứu, thống kê
# ---------------------------------------------------------------------------

EDGE_ITEMS = [
    "",
    "a",
    "password",
    "Password",
    "mật khẩu",
    "MẬT KHẨU",
    "mật khẩu ",
    "😀🔐",
    "x" * 1000,
    "with space",
    "\t\n",
    "line\r\nbreak",
    "пароль",
    "密码123",
]


def test_zero_false_negatives_on_edge_inputs():
    bloom = BloomFilter(65_536, 7)
    assert bloom.n_items == 0 and len(bloom) == 0 and bloom.bit_count() == 0
    assert "password" not in bloom
    assert "" not in bloom

    all_items = [s.encode("utf-8") for s in EDGE_ITEMS] + [
        b"\xff\xfe\x00 raw bytes",
        bytes(range(256)),
        b"password",  # trùng nội dung với "password" ở dạng bytes
    ]
    first_changed = bloom.add(EDGE_ITEMS[0])
    assert first_changed is True  # bộ lọc rỗng: bit đầu tiên chắc chắn đổi 0 → 1
    for item in all_items:
        bloom.add(item)
        assert item in bloom
    assert bloom.n_items == 1 + len(all_items)

    # Mọi thành viên (cả str và dạng bytes tương ứng) đều không bị âm tính giả.
    for text in EDGE_ITEMS:
        assert text in bloom
        assert text.encode("utf-8") in bloom
    for raw in (b"\xff\xfe\x00 raw bytes", bytes(range(256))):
        assert raw in bloom

    # Thêm lại một thành viên đã có: không đổi bit nào và n_items vẫn tăng.
    before_bits = bloom.bit_count()
    assert bloom.add("password") is False
    assert bloom.bit_count() == before_bits
    assert bloom.n_items == 2 + len(all_items)

    # Khác hoa/thường hoặc khác chuẩn hoá Unicode là các phần tử khác nhau.
    assert bloom.add("mật khẩu") is False
    assert hash_pair("mật khẩu") != hash_pair("MẬT KHẨU")


def test_add_many_and_statistics():
    bloom = BloomFilter(4_096, 5)
    items = [f"item-{i}" for i in range(150)]
    changed = bloom.add_many(items)
    assert 1 <= changed <= len(items)
    assert bloom.n_items == len(items)
    assert len(bloom) == len(items)
    assert all(item in bloom for item in items)
    # Thêm lại toàn bộ: không phần tử nào làm đổi bit.
    assert bloom.add_many(items) == 0
    assert bloom.n_items == 2 * len(items)

    bits = bloom.bit_count()
    assert 0 < bits <= bloom.m_bits
    assert bloom.fill_ratio() == pytest.approx(bits / bloom.m_bits)
    assert bloom.theoretical_fpr() == pytest.approx(theoretical_fpr(4_096, 5, bloom.n_items))
    assert bloom.add_many([]) == 0
    assert repr(bloom).startswith("BloomFilter(m_bits=4096, k_hashes=5")

    empty = BloomFilter(8, 1)
    assert empty.bit_count() == 0 and empty.fill_ratio() == 0.0
    assert empty.theoretical_fpr() == 0.0
    assert "anything" not in empty


def test_bit_layout_is_lsb_first_and_little_payload():
    m_bits, k_hashes = 1_000, 4
    bloom = BloomFilter(m_bits, k_hashes)
    members = ["alpha", "beta", "gamma", "mật khẩu", ""]
    for member in members:
        bloom.add(member)
    raw = bloom.to_bytes()
    payload = raw[HEADER_SIZE:]
    assert len(payload) == math.ceil(m_bits / 8)

    expected = bytearray(len(payload))
    for member in members:
        for idx in bloom_indices(member, m_bits, k_hashes):
            expected[idx >> 3] |= 1 << (idx & 7)
    assert bytes(payload) == bytes(expected)
    assert raw[HEADER_SIZE:] == bytes(bloom.to_bytes()[HEADER_SIZE:])

    # Bit đệm ngoài m_bits (m không chia hết cho 8) luôn bằng 0.
    odd = BloomFilter(13, 3)
    for i in range(50):
        odd.add(f"v{i}")
    odd_raw = odd.to_bytes()
    assert len(odd_raw) == HEADER_SIZE + 2
    assert odd_raw[-1] & 0b1110_0000 == 0
    assert odd.bit_count() == (odd_raw[32] & 0xFF).bit_count() + (odd_raw[33] & 0x1F).bit_count()


# ---------------------------------------------------------------------------
# 4. Định dạng PAFL, CRC-32, kiểm tra toàn vẹn
# ---------------------------------------------------------------------------

def test_pafl_layout_offsets_crc_and_save_load(tmp_path):
    m_bits, k_hashes = 1_021, 5
    bloom = BloomFilter(m_bits, k_hashes)
    members = [f"user-{i}" for i in range(16)] + ["mật khẩu", "😀🔐", ""]
    for member in members:
        bloom.add(member)
    assert bloom.n_items == 19

    raw = bloom.to_bytes()
    assert len(raw) == HEADER_SIZE + math.ceil(m_bits / 8) == 32 + 128 == 160
    assert raw[0:4] == b"PAFL" == MAGIC
    assert raw[4:6] == b"\x01\x00"  # version = 1, little-endian
    assert raw[6:8] == b"\x01\x00"  # hash_id = 1, little-endian
    assert raw[8:12] == struct.pack("<I", k_hashes)
    assert raw[12:20] == struct.pack("<Q", m_bits)
    assert raw[20:28] == struct.pack("<Q", 19)

    (crc_stored,) = struct.unpack_from("<I", raw, 28)
    # CRC phủ cả header[0:28] lẫn payload[32:], không phủ chính trường crc32.
    crc_expected = zlib.crc32(raw[:28] + raw[32:]) & 0xFFFFFFFF
    assert crc_stored == crc_expected
    # Đổi bất kỳ byte nào ở phần header được CRC phủ cũng làm CRC khác đi.
    assert crc_expected != zlib.crc32(raw[:28] + raw[32:] + b"\x00") & 0xFFFFFFFF

    # save(): tạo thư mục cha, ghi nguyên tử, không để lại file tạm, ghi đè được.
    target = tmp_path / "nested" / "dir" / "bloom.bin"
    bloom.save(target)
    assert target.read_bytes() == raw
    assert [p.name for p in target.parent.iterdir()] == ["bloom.bin"]
    bloom.add("after-first-save")
    bloom.save(target)
    assert target.read_bytes() == bloom.to_bytes()
    assert bloom.to_bytes() != raw

    loaded = BloomFilter.load(target)
    assert (loaded.m_bits, loaded.k_hashes, loaded.n_items, loaded.hash_id) == (
        m_bits, k_hashes, 20, HASH_SHA256_DOUBLE
    )
    assert loaded.bit_count() == bloom.bit_count()
    assert loaded.to_bytes() == bloom.to_bytes()
    for member in members + ["after-first-save"]:
        assert member in loaded
    assert "definitely-not-in-filter-xyz" not in loaded

    # from_bytes nhận bytes/bytearray/memoryview.
    for buf in (raw, bytearray(raw), memoryview(raw)):
        clone = BloomFilter.from_bytes(buf)
        assert clone.to_bytes() == raw
        assert all(member in clone for member in members)


def test_from_bytes_accepts_crc_zeroing_equivalence_and_masks_padding():
    bloom = BloomFilter(13, 3)
    for member in ("a", "b", "c", "mật khẩu"):
        bloom.add(member)
    raw = bytearray(bloom.to_bytes())
    assert len(raw) == 34
    # Cố tình bật các bit đệm (13..15) rồi tính lại CRC hợp lệ.
    raw[-1] |= 0xE0
    crc = zlib.crc32(raw[:28] + raw[32:]) & 0xFFFFFFFF
    struct.pack_into("<I", raw, 28, crc)
    loaded = BloomFilter.from_bytes(raw)
    assert loaded.bit_count() == bloom.bit_count()  # bit đệm bị bỏ qua/chuẩn hoá về 0
    assert loaded.to_bytes()[-1] == bloom.to_bytes()[-1]
    for member in ("a", "b", "c", "mật khẩu", ""):
        assert (member in loaded) == (member in bloom)


def test_every_single_bit_corruption_is_detected():
    bloom = BloomFilter(1_021, 5)
    for member in ("alpha", "beta", "gamma", "mật khẩu", ""):
        bloom.add(member)
    raw = bloom.to_bytes()
    assert len(raw) == 160
    for pos in range(len(raw)):
        for bit in range(8):
            corrupt = bytearray(raw)
            corrupt[pos] ^= 1 << bit
            with pytest.raises(BloomFormatError):
                BloomFilter.from_bytes(corrupt)


def test_all_malformed_fixture_frames_rejected(vectors):
    names = []
    for case in vectors["malformed_frames"]:
        names.append(case["name"])
        frame = bytes.fromhex(case["frame_hex"])
        with pytest.raises(BloomFormatError):
            BloomFilter.from_bytes(frame)
    assert {"bad_magic", "bad_version", "bad_hash_id", "bad_crc_payload", "bad_crc_header",
            "truncated", "trailing", "short", "empty"}.issubset(names)


def test_specific_format_error_messages():
    bloom = BloomFilter(64, 2)
    bloom.add("x")
    raw = bytearray(bloom.to_bytes())

    bad_magic = bytearray(raw)
    bad_magic[0] = ord("X")
    with pytest.raises(BloomFormatError, match="magic"):
        BloomFilter.from_bytes(bad_magic)

    bad_crc = bytearray(raw)
    bad_crc[-1] ^= 0x01
    with pytest.raises(BloomFormatError, match="CRC-32"):
        BloomFilter.from_bytes(bad_crc)

    with pytest.raises(BloomFormatError, match="quá ngắn"):
        BloomFilter.from_bytes(b"PAFL")
    with pytest.raises(BloomFormatError, match="phiên bản"):
        BloomFilter.from_bytes(struct.pack("<4sH", b"PAFL", 9) + raw[6:])
    with pytest.raises(BloomFormatError, match="hash_id"):
        BloomFilter.from_bytes(raw[:6] + struct.pack("<H", 2) + raw[8:])
    with pytest.raises(BloomFormatError, match="kích thước"):
        BloomFilter.from_bytes(bytes(raw) + b"\x00")
    with pytest.raises(BloomFormatError, match="k_hashes"):
        BloomFilter.from_bytes(raw[:8] + struct.pack("<I", 0) + raw[12:])
    with pytest.raises(BloomFormatError, match="m_bits"):
        BloomFilter.from_bytes(raw[:12] + struct.pack("<Q", 0) + raw[20:])
    with pytest.raises(TypeError):
        BloomFilter.from_bytes("not bytes")  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "kwargs",
    [
        {"m_bits": 0, "k_hashes": 1},
        {"m_bits": 8, "k_hashes": 0},
        {"m_bits": -1, "k_hashes": 1},
        {"m_bits": 8.0, "k_hashes": 1},
        {"m_bits": 8, "k_hashes": True},
        {"m_bits": 8, "k_hashes": 1, "hash_id": 2},
        {"m_bits": 8, "k_hashes": 1, "n_items": -1},
        {"m_bits": 8, "k_hashes": 1, "n_items": 1.0},
        {"m_bits": 8, "k_hashes": 1, "n_items": True},
    ],
)
def test_constructor_rejects_invalid_arguments(kwargs):
    with pytest.raises(ValueError):
        BloomFilter(**kwargs)


def test_core_bloom_uses_only_stdlib_not_pybloom_or_bitarray():
    source = (ROOT / "core" / "bloom.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert {"pybloom", "pybloom_live", "bitarray", "numpy", "scipy"}.isdisjoint(imported)
    for required in ("hashlib", "struct", "zlib", "math", "fractions"):
        assert required in imported


# ---------------------------------------------------------------------------
# 5. FPR thực nghiệm trên tập lớn (cùng tỉ lệ thiết kế N3)
# ---------------------------------------------------------------------------

def test_large_scale_fpr_matches_theory_and_zero_false_negatives(build_mod):
    """500k thành viên, 1M non-member, m=7,6M bit, k=11 (m/n = 15,2 như N3).

    FPR lý thuyết giống hệt thiết kế 10^7: 0,00067644 (≈ 676,4 dương tính giả
    kỳ vọng trên 10^6). Kiểm định z với ngưỡng 4σ.
    """
    seed = 20261228
    n_members, n_negatives = 500_000, 1_000_000
    m_bits, k_hashes = 7_600_000, 11
    # 950.032 = 950.000 byte payload + 32 header; reserve_ratio=0 để dùng trọn ngân sách.
    assert optimal_params(n_members, 950_032, reserve_ratio=0.0) == (m_bits, k_hashes)

    bloom = BloomFilter(m_bits, k_hashes)
    member = build_mod.synthetic_member
    add = bloom.add
    for i in range(n_members):
        add(member(seed, i))
    assert bloom.n_items == n_members

    # 0 âm tính giả trên mẫu thành viên trải đều (mỗi 10 phần tử).
    contains = bloom.__contains__
    checked_members = 0
    for i in range(0, n_members, 10):
        assert contains(member(seed, i))
        checked_members += 1
    assert checked_members == 50_000

    # Đo FPR trên 1.000.000 non-member tách rời theo cấu trúc.
    nonmember = build_mod.synthetic_nonmember
    false_positives = 0
    for i in range(n_negatives):
        if contains(nonmember(seed, i)):
            false_positives += 1

    p0 = theoretical_fpr(m_bits, k_hashes, n_members)
    assert p0 == pytest.approx(0.0006764405168941741, rel=1e-12)
    expected = n_negatives * p0
    sd = math.sqrt(n_negatives * p0 * (1.0 - p0))
    z = (false_positives - expected) / sd
    assert abs(z) <= 4.0, (false_positives, expected, sd, z)
    assert 450 <= false_positives <= 900
    assert false_positives / n_negatives == pytest.approx(p0, rel=0.20)

    # Tỉ lệ bit bật và FPR suy ra từ tỉ lệ bit bật cũng khớp lý thuyết.
    fill = bloom.fill_ratio()
    fill_theory = -math.expm1(-k_hashes * n_members / m_bits)
    assert fill == pytest.approx(fill_theory, abs=5e-3)
    assert fill ** k_hashes == pytest.approx(p0, rel=0.03)


# ---------------------------------------------------------------------------
# 6. experiments/build_bloom.py
# ---------------------------------------------------------------------------

def test_builder_synthetic_small_and_deterministic(tmp_path, build_mod):
    kwargs = dict(
        synthetic_count=20_000,
        negatives=20_000,
        member_sample=2_000,
        max_bytes=100_000,
        seed=12345,
        verbose=False,
    )
    out_a = tmp_path / "a" / "bloom.bin"
    out_b = tmp_path / "b" / "bloom.bin"
    report_path = tmp_path / "report.json"

    report = build_mod.run_build(output_path=out_a, report_path=report_path, **kwargs)
    assert report["mode"] == "synthetic"
    assert report["source"] == {"kind": "synthetic", "seed": 12345}
    assert report["passed"] is True, report["checks"]
    assert all(report["checks"].values())
    assert report["params"]["n_items"] == 20_000
    assert report["params"]["m_bits"] % 8 == 0
    assert report["params"]["m_bits"] // 8 == (100_000 * 95 // 100)
    assert report["file"]["bytes"] == 32 + report["params"]["payload_bytes"]
    assert report["file"]["bytes"] == out_a.stat().st_size <= 100_000
    assert report["file"]["sha256"] == hashlib.sha256(out_a.read_bytes()).hexdigest()
    assert report["observed"]["false_negatives"] == 0
    assert report["observed"]["member_sample_checked"] == 2_000
    assert report["observed"]["negative_sample_checked"] == 20_000
    assert report["negatives"]["excluded_collisions_with_members"] == 0
    assert report["theory"]["expected_false_positives"] == pytest.approx(
        20_000 * report["theory"]["fpr"]
    )
    assert abs(report["observed"]["fpr_z_score"]) <= 4.0
    assert report["observed"]["fpr_ci95_wilson"][0] <= report["observed"]["measured_fpr"] <= report["observed"]["fpr_ci95_wilson"][1]

    on_disk = json.loads(report_path.read_text(encoding="utf-8"))
    assert on_disk["passed"] is True
    assert on_disk["file"]["sha256"] == report["file"]["sha256"]
    assert on_disk["observed"] == report["observed"]
    assert on_disk["checks"] == report["checks"]

    # Cùng seed + tham số → file PAFL bit-đối-bit giống nhau; khác seed → khác.
    report_b = build_mod.run_build(output_path=out_b, **kwargs)
    assert out_a.read_bytes() == out_b.read_bytes()
    assert report_b["file"]["sha256"] == report["file"]["sha256"]
    out_c = tmp_path / "c" / "bloom.bin"
    build_mod.run_build(output_path=out_c, **{**kwargs, "seed": 54321})
    assert out_c.read_bytes() != out_a.read_bytes()

    loaded = BloomFilter.load(out_a)
    assert loaded.m_bits == report["params"]["m_bits"]
    assert loaded.k_hashes == report["params"]["k_hashes"]
    assert loaded.n_items == 20_000
    assert "pafl|12345|member|00000000" in loaded
    assert "pafl|12345|member|00019999" in loaded


def test_builder_file_mode_raw_bytes_and_absent_negatives(tmp_path, build_mod):
    seed = 777
    collision = build_mod.synthetic_nonmember(seed, 0)  # cố tình đưa non-member vào file thành viên
    raw_lines = [
        b"alpha",
        b"beta",
        b"",  # dòng rỗng bị bỏ
        collision,
        b"gamma",
        "mật khẩu".encode("utf-8"),
        b"password",
        b"\xff\xfe raw latin1 bytes",  # không phải UTF-8: vẫn băm byte thô
        b"  spaces kept  ",
    ]
    member_file = tmp_path / "members.txt"
    member_file.write_bytes(b"\r\n".join(raw_lines))  # CRLF + dòng rỗng
    expected_members = [line for line in raw_lines if line]

    out = tmp_path / "bloom.bin"
    report = build_mod.run_build(
        input_path=member_file,
        output_path=out,
        negatives=25,
        member_sample=4,
        max_bytes=20_000,
        seed=seed,
        verbose=False,
    )
    assert report["mode"] == "file"
    assert len(expected_members) == 8  # 9 dòng, 1 dòng rỗng bị bỏ
    assert report["source"]["lines_used"] == len(expected_members) == 8
    assert report["source"]["sha256"] == hashlib.sha256(member_file.read_bytes()).hexdigest()
    assert report["params"]["n_items"] == 8
    # Non-member i=0 bị loại vì đã xuất hiện như một dòng thành viên.
    assert report["negatives"]["excluded_collisions_with_members"] == 1
    assert report["observed"]["negative_sample_checked"] == 24
    assert report["observed"]["false_negatives"] == 0
    assert report["passed"] is True, report["checks"]

    # File PAFL phải khớp chính xác với việc thêm 8 dòng byte thô (CRLF đã cắt, bỏ dòng rỗng).
    m_bits, k_hashes = optimal_params(len(expected_members), 20_000)
    reference = BloomFilter(m_bits, k_hashes)
    for line in expected_members:
        reference.add(line)
    assert out.read_bytes() == reference.to_bytes()
    loaded = BloomFilter.load(out)
    for line in expected_members:
        assert line in loaded
    assert b"alpha\r\n" not in loaded
    assert b"" not in loaded  # dòng rỗng không được thêm


def test_builder_file_mode_with_negatives_file_and_limit(tmp_path, build_mod):
    members = [f"user{i}".encode() for i in range(10)]
    member_file = tmp_path / "members.txt"
    member_file.write_bytes(b"\n".join(members) + b"\n")
    neg_file = tmp_path / "negatives.txt"
    neg_file.write_bytes(b"\n".join([b"user0", b"user1", b"neg-a", b"neg-b", b"neg-c", b"neg-b", b""]))

    out = tmp_path / "bloom.bin"
    report = build_mod.run_build(
        input_path=member_file,
        limit=5,
        negatives_file=neg_file,
        member_sample=5,
        max_bytes=20_000,
        output_path=out,
        verbose=False,
    )
    assert report["params"]["n_items"] == 5  # chỉ 5 dòng đầu
    assert report["source"]["limit"] == 5
    assert report["negatives"]["kind"] == "file"
    assert report["negatives"]["checked"] == 3  # user0/user1 bị loại; neg-b trùng được dedupe
    assert report["negatives"]["excluded_collisions_with_members"] is None
    assert report["observed"]["false_positives"] == 0
    assert report["passed"] is True, report["checks"]

    m_bits, k_hashes = optimal_params(5, 20_000)
    reference = BloomFilter(m_bits, k_hashes)
    for line in members[:5]:
        reference.add(line)
    assert out.read_bytes() == reference.to_bytes()
    loaded = BloomFilter.load(out)
    assert all(line in loaded for line in members[:5])
    assert b"neg-a" not in loaded and b"neg-b" not in loaded and b"neg-c" not in loaded


def test_builder_synthetic_with_negatives_file_filters_members(tmp_path, build_mod):
    seed = 5
    neg_file = tmp_path / "negatives.txt"
    neg_file.write_bytes(
        build_mod.synthetic_member(seed, 3) + b"\nother-1\nother-2\n"
    )
    out = tmp_path / "bloom.bin"
    report = build_mod.run_build(
        synthetic_count=10,
        seed=seed,
        negatives_file=neg_file,
        member_sample=10,
        max_bytes=20_000,
        output_path=out,
        verbose=False,
    )
    assert report["params"]["n_items"] == 10
    assert report["negatives"]["checked"] == 2  # synthetic_member(seed, 3) bị loại
    assert report["observed"]["false_negatives"] == 0
    assert report["passed"] is True, report["checks"]


def test_builder_validation_errors(tmp_path, build_mod):
    out = tmp_path / "out.bin"
    with pytest.raises(ValueError):
        build_mod.run_build(output_path=out, verbose=False)  # thiếu nguồn
    with pytest.raises(ValueError):
        build_mod.run_build(synthetic_count=10, input_path=tmp_path / "x", output_path=out, verbose=False)
    with pytest.raises(ValueError):
        build_mod.run_build(synthetic_count=0, output_path=out, verbose=False)
    with pytest.raises(ValueError):
        build_mod.run_build(synthetic_count=10, negatives=-1, output_path=out, verbose=False)
    with pytest.raises(ValueError):
        build_mod.run_build(synthetic_count=10, member_sample=-1, output_path=out, verbose=False)
    with pytest.raises(ValueError):
        build_mod.run_build(synthetic_count=10, limit=5, output_path=out, verbose=False)
    with pytest.raises(ValueError):
        build_mod.run_build(synthetic_count=10, seed=-1, output_path=out, verbose=False)
    with pytest.raises(ValueError):
        build_mod.run_build(synthetic_count=10, max_bytes=1, output_path=out, verbose=False)
    with pytest.raises(ValueError):
        build_mod.run_build(input_path=tmp_path / "missing.txt", output_path=out, verbose=False)
    empty = tmp_path / "empty.txt"
    empty.write_bytes(b"\n\r\n\n")
    with pytest.raises(ValueError):
        build_mod.run_build(input_path=empty, output_path=out, verbose=False)
    with pytest.raises(ValueError):
        build_mod.run_build(synthetic_count=10, demo_check=True, member_sample=0, output_path=out, verbose=False)
    with pytest.raises(ValueError):
        build_mod.run_build(synthetic_count=10, demo_check=True, negatives=0, output_path=out, verbose=False)
    neg_file = tmp_path / "neg.txt"
    neg_file.write_bytes(b"a\n")
    with pytest.raises(ValueError):
        build_mod.run_build(synthetic_count=10, demo_check=True, negatives_file=neg_file, output_path=out, verbose=False)
    assert not out.exists()


def test_generated_negative_detection_is_exact(build_mod):
    seed, count = 777, 100
    assert build_mod.synthetic_nonmember(seed, 0) == b"pafl|777|nonmember|00000000"
    assert build_mod.synthetic_member(seed, 42) == b"pafl|777|member|00000042"

    idx = build_mod._generated_negative_index
    assert idx(build_mod.synthetic_nonmember(seed, 0), seed, count) == 0
    assert idx(build_mod.synthetic_nonmember(seed, 99), seed, count) == 99
    assert idx(build_mod.synthetic_nonmember(seed, 100), seed, count) is None   # ngoài phạm vi
    assert idx(build_mod.synthetic_nonmember(seed + 1, 5), seed, count) is None  # khác seed
    assert idx(build_mod.synthetic_member(seed, 5), seed, count) is None         # khác vai trò
    assert idx(b"pafl|777|nonmember|5", seed, count) is None                     # thiếu số 0 đệm
    assert idx(b"pafl|777|nonmember|000000005", seed, count) is None             # thừa số 0 đệm
    assert idx(b"pafl|777|nonmember|0000000a", seed, count) is None
    assert idx(b"x" + build_mod.synthetic_nonmember(seed, 5), seed, count) is None
    assert idx(build_mod.synthetic_nonmember(seed, 5) + b"\r", seed, count) is None
    assert idx(build_mod.synthetic_nonmember(seed, 5), seed, 0) is None
    assert idx(build_mod.synthetic_nonmember(0, 12_345_678), 0, 20_000_000) == 12_345_678

    midx = build_mod._synthetic_member_index
    assert midx(build_mod.synthetic_member(seed, 7), seed, count) == 7
    assert midx(build_mod.synthetic_member(seed, count), seed, count) is None
    assert midx(build_mod.synthetic_nonmember(seed, 7), seed, count) is None


def test_wilson_interval_properties(build_mod):
    lo, hi = build_mod.wilson_interval(676, 1_000_000)
    assert 0.0 <= lo < 676 / 1_000_000 < hi <= 1.0
    assert lo == pytest.approx(0.0006266, abs=2e-4)
    assert hi == pytest.approx(0.0007289, abs=2e-4)
    lo0, hi0 = build_mod.wilson_interval(0, 1_000_000)
    assert lo0 == 0.0 and 0.0 < hi0 < 1e-5
    lo1, hi1 = build_mod.wilson_interval(1_000_000, 1_000_000)
    assert hi1 == 1.0 and lo1 > 0.99999
    with pytest.raises(ValueError):
        build_mod.wilson_interval(0, 0)


def test_builder_cli_end_to_end(tmp_path):
    script = ROOT / "experiments" / "build_bloom.py"
    out = tmp_path / "cli" / "bloom.bin"
    rep = tmp_path / "cli" / "report.json"
    base = [
        sys.executable, str(script),
        "--synthetic", "3000", "--negatives", "3000", "--member-sample", "200",
        "--max-bytes", "40000", "--output", str(out), "--report", str(rep),
        "--seed", "424242",
    ]
    ok = subprocess.run(base + ["--quiet", "--strict"], capture_output=True, timeout=120)
    assert ok.returncode == 0, ok.stderr.decode("utf-8", "replace")
    assert ok.stdout == b""  # --quiet không in gì
    report = json.loads(rep.read_text(encoding="utf-8"))
    assert report["passed"] is True and report["mode"] == "synthetic"
    assert report["source"]["seed"] == 424242
    assert out.stat().st_size == report["file"]["bytes"] <= 40_000
    assert out.read_bytes()[:4] == b"PAFL"

    # In tóm tắt ASCII ra stdout khi không --quiet.
    verbose = subprocess.run(base, capture_output=True, timeout=120)
    assert verbose.returncode == 0
    stdout = verbose.stdout.decode("ascii")  # phải là ASCII thuần (an toàn console Windows)
    assert "[PAFL] RESULT: PASS" in stdout
    assert "false negatives: 0/200" in stdout

    # --negatives 0 → không đo được FPR: không --strict vẫn rc=0 nhưng passed=False; --strict rc=1.
    no_neg = [sys.executable, str(script), "--synthetic", "1000", "--negatives", "0",
              "--max-bytes", "20000", "--output", str(tmp_path / "x.bin"), "--report", str(tmp_path / "x.json"), "--quiet"]
    res = subprocess.run(no_neg, capture_output=True, timeout=120)
    assert res.returncode == 0
    assert json.loads((tmp_path / "x.json").read_text(encoding="utf-8"))["passed"] is False
    res_strict = subprocess.run(no_neg + ["--strict"], capture_output=True, timeout=120)
    assert res_strict.returncode == 1

    # Tham số sai → mã thoát 2, thông báo lỗi ASCII trên stderr.
    bad = subprocess.run(
        [sys.executable, str(script), "--synthetic", "0", "--output", str(tmp_path / "bad.bin"), "--quiet"],
        capture_output=True, timeout=120,
    )
    assert bad.returncode == 2
    assert b"[PAFL] ERROR" in bad.stderr
    combo = subprocess.run(
        [sys.executable, str(script), "--demo-check", "--input", str(tmp_path / "m.txt"), "--quiet"],
        capture_output=True, timeout=120,
    )
    assert combo.returncode == 2  # argparse: hai nguồn xung đột


# ---------------------------------------------------------------------------
# 7. Cross-check Python ↔ JavaScript (extension/bloom.js)
# ---------------------------------------------------------------------------

@pytest.mark.skipif(NODE is None, reason=NODE_SKIP_REASON)
def test_js_matches_vectors_and_python(vectors):
    rc, stdout, stderr = _run_node("vectors", VECTORS_PATH)
    assert rc == 0, stderr
    out = json.loads(stdout)
    assert out["node_crypto_ok"] is True  # SHA-256 thuần JS khớp crypto của Node

    # Hash: JS == fixture == Python (hashlib).
    assert len(out["hash_cases"]) == len(vectors["hash_cases"]) >= 15
    for case, js in zip(vectors["hash_cases"], out["hash_cases"]):
        assert js["utf8_hex"] == case["utf8_hex"], case["input"]
        assert js["sha256"] == case["sha256"] == js["node_crypto_sha256"], case["input"]
        assert js["h1"] == case["h1"] and js["h2"] == case["h2"], case["input"]
        assert hash_pair(case["input"]) == (js["h1"], js["h2"])

    # Chỉ số bit: JS == fixture == Python.
    for case, js in zip(vectors["index_cases"], out["index_cases"]):
        assert list(js["indices"]) == case["indices"]
        assert tuple(js["indices"]) == bloom_indices(case["input"], case["m_bits"], case["k_hashes"])

    # Dựng bit, frame PAFL, CRC, parse và tra cứu: JS == fixture == Python.
    for case, js in zip(vectors["bloom_cases"], out["bloom_cases"]):
        name = case["name"]
        assert js["built_bitset_hex"] == case["bitset_hex"], name
        assert js["bitset_hex"] == case["bitset_hex"], name
        assert js["frame_hex"] == case["frame_hex"], name
        assert js["file_bytes"] == case["file_bytes"], name
        assert js["crc32"] == case["crc32"], name
        assert js["bit_count"] == case["bit_count"], name
        assert js["queries"] == [list(q) for q in case["queries"]], name
        assert js["parsed"] == {
            "version": FORMAT_VERSION,
            "hashId": HASH_SHA256_DOUBLE,
            "kHashes": case["k_hashes"],
            "mBits": case["m_bits"],
            "nItems": case["n_items"],
            "crc32": case["crc32"],
        }, name

    # CRC-32: JS == chính thức (123456789 → 0xCBF43926) == fixture == zlib.crc32.
    assert out["crc_cases"] == [c["crc32"] for c in vectors["crc_cases"]]
    assert vectors["crc_cases"][0] == {"hex": "", "crc32": 0}
    assert vectors["crc_cases"][1] == {"hex": b"123456789".hex(), "crc32": PNG_CRC_CHECK}

    # ArrayBuffer, DataView và Uint8Array subarray có byteOffset > 0 phải parse như nhau.
    assert out["view_parsing"] == {
        "data_view_matches_arraybuffer": True,
        "offset_uint8array_matches_arraybuffer": True,
    }

    # Mọi frame hỏng đều bị JS từ chối.
    assert out["malformed_rejected"] == [True] * len(vectors["malformed_frames"])
    assert len(vectors["malformed_frames"]) >= 10


@pytest.mark.skipif(NODE is None, reason=NODE_SKIP_REASON)
def test_js_reads_python_written_pafl_and_rejects_corruption(tmp_path):
    bloom = BloomFilter(50_000, 7)
    members = (
        ["", "password", "mật khẩu", "MẬT KHẨU", "😀🔐", "пароль", "密码123", "with space "]
        + [f"user-{i}" for i in range(500)]
    )
    for member in members:
        bloom.add(member)
    negatives = [f"nonmember-{i}" for i in range(500)] + ["Password", "mật khẩu!", "user-500", "😀"]
    queries = members + negatives
    expected = [q in bloom for q in queries]
    assert all(expected[: len(members)])  # mọi thành viên đều được tìm thấy
    assert not any(expected[len(members):])  # 500k bit / 7 hàm băm: không có FP ở đây (có kiểm chứng)

    bin_path = tmp_path / "bloom.bin"
    bloom.save(bin_path)
    queries_path = tmp_path / "queries.json"
    queries_path.write_text(json.dumps(queries, ensure_ascii=False), encoding="utf-8")

    rc, stdout, stderr = _run_node("frame", bin_path, queries_path)
    assert rc == 0, stderr
    out = json.loads(stdout)
    raw = bin_path.read_bytes()
    assert out["header"] == {
        "version": FORMAT_VERSION,
        "hashId": HASH_SHA256_DOUBLE,
        "kHashes": 7,
        "mBits": 50_000,
        "nItems": len(members),
        "crc32": struct.unpack_from("<I", raw, 28)[0],
    }
    assert out["bits_sha256"] == hashlib.sha256(raw[32:]).hexdigest()
    assert out["results"] == expected

    # Hỏng 1 bit payload → JS phải từ chối (CRC), thoát mã khác 0.
    corrupt = bytearray(raw)
    corrupt[32 + 100] ^= 0x01
    corrupt_path = tmp_path / "corrupt.bin"
    corrupt_path.write_bytes(corrupt)
    rc2, stdout2, stderr2 = _run_node("frame", corrupt_path, queries_path)
    assert rc2 != 0 and stdout2 == ""
    assert "CRC" in stderr2
    # File bị cắt → từ chối.
    truncated = tmp_path / "truncated.bin"
    truncated.write_bytes(raw[:-1])
    rc3, stdout3, stderr3 = _run_node("frame", truncated, queries_path)
    assert rc3 != 0 and stdout3 == ""
    assert "kích thước" in stderr3 or "PAFL" in stderr3


@pytest.mark.skipif(NODE is None, reason=NODE_SKIP_REASON)
def test_js_frame_runner_handles_real_design_header(tmp_path):
    """Frame cỡ thiết kế (152.000.000 bit) đọc được bằng JS, header/CRC khớp (không thêm 10^7 phần tử)."""
    bloom = BloomFilter.for_capacity(DESIGN_N, DEFAULT_MAX_BYTES)
    bloom.add("password")
    bin_path = tmp_path / "design.bin"
    bloom.save(bin_path)
    assert bin_path.stat().st_size == 19_000_032
    queries_path = tmp_path / "q.json"
    queries_path.write_text(json.dumps(["password", "not-password"], ensure_ascii=False), encoding="utf-8")
    rc, stdout, stderr = _run_node("frame", bin_path, queries_path)
    assert rc == 0, stderr
    out = json.loads(stdout)
    assert out["header"]["mBits"] == 152_000_000
    assert out["header"]["kHashes"] == 11
    assert out["header"]["nItems"] == 1
    assert out["results"][0] is True
    assert out["results"] == ["password" in bloom, "not-password" in bloom]


def test_bloom_integer_upper_bound_and_multidimensional_memoryview():
    with pytest.raises(ValueError):
        BloomFilter(1, 1 << 32)

    original = BloomFilter(17, 3)
    original.add("branch-case")
    encoded = original.to_bytes()
    two_dimensional = memoryview(encoded).cast("B", shape=[1, len(encoded)])
    restored = BloomFilter.from_bytes(two_dimensional)
    assert restored.to_bytes() == encoded
