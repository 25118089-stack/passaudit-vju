"""Bộ lọc Bloom hai đầu Python ↔ JS/TS (M4: F6, T4, N3).

Module này tự cài đặt **toàn bộ** logic của bộ lọc Bloom (không dùng
``pybloom``/``bitarray``/thư viện ngoài): tham số tối ưu, hàm băm, đặt/kiểm
tra bit, định dạng nhị phân ``PAFL`` có CRC-32 và đọc/ghi file. Chỉ dùng thư
viện chuẩn (``hashlib``, ``struct``, ``zlib``, ``math``, ``bytearray``).

1. Tham số thiết kế (N3)
------------------------
Với ``n = 10_000_000`` mật khẩu và ngân sách ``max_bytes = 20_000_000`` byte,
:func:`optimal_params` giữ lại 5% ngân sách (1 MB) làm khoảng dự phòng cho
header/metadata/phần mở rộng, nên vùng bit là ``19_000_000`` byte:

- ``m = 152_000_000`` bit = ``19_000_000`` byte (19,00 MB / 18,12 MiB);
- ``k = round((m/n) * ln 2) = round(15,2 * 0,6931) = 11``;
- file thực tế ``bloom.bin`` = 32 byte header + 19_000_000 byte payload
  = ``19_000_032`` byte (19,000032 MB) ≤ 20 MB;
- FPR lý thuyết ``p = (1 - e^{-kn/m})^k ≈ 0,00067644`` (~0,0676%, ~1/1478).

Có thể truyền ``reserve_ratio=0`` để dùng toàn bộ ngân sách (trừ 32 byte
header); khi đó ``k`` vẫn được tính theo cùng công thức.

2. Hàm băm đồng nhất Python ↔ JS/TS (``hash_id = 1``)
----------------------------------------------------
Đặc tả chính xác (bản JS tham chiếu: ``extension/bloom.js``):

1. ``data`` = mã hoá UTF-8 của chuỗi (hoặc byte thô nếu đầu vào là ``bytes``).
2. ``d = SHA-256(data)`` (32 byte).
3. ``h1 = uint32_big_endian(d[0:4])``.
4. ``h2 = uint32_big_endian(d[4:8]) | 1`` (ép bit thấp bằng 1 để ``h2 ≠ 0``
   và ``h2`` lẻ; tránh trường hợp bước nhảy bằng 0).
5. Với ``i = 0..k-1``: ``idx_i = (h1 + i * h2) mod m`` (double hashing,
   Kirsch–Mitzenmacher 2006).
6. Bit ``idx`` nằm ở byte ``idx >> 3`` (byte đầu tiên của payload là byte 0),
   mặt nạ ``1 << (idx & 7)`` (bit thấp nhất của byte là bit 0 — LSB-first).
   Các bit ``≥ m`` trong byte cuối (nếu ``m`` không chia hết cho 8) luôn bằng 0.

Mọi phép tính trung gian đều nằm dưới ``2^53`` với ``k`` thực tế nên JS dùng
``Number`` thường (không cần ``BigInt``) vẫn cho kết quả bit-đối-bit; cài đặt
tăng dần ``idx = (idx + step) mod m`` (với ``step = h2 mod m``) tương đương
chính xác công thức trên. Bộ test vector nằm ở
``tests/fixtures/bloom_vectors.json``.

3. Vì sao không có âm tính giả (T4)
----------------------------------
Khi thêm một phần tử, ta chỉ bật bit (``0 → 1``), không bao giờ xoá. Nếu ``x``
đã được thêm thì mọi bit tại ``idx_0(x), …, idx_{k-1}(x)`` đều bằng 1 và
không thao tác thêm phần tử nào khác làm chúng trở về 0; do đó ``x in filter``
luôn đúng. Sai số chỉ có thể là dương tính giả (một phần tử chưa thêm có đủ
``k`` bit bằng 1).

4. Công thức FPR và lưu ý double hashing (T4)
---------------------------------------------
Với giả thiết ``k`` hàm băm **độc lập, ngẫu nhiên đều** (hoặc double hashing
trong mô hình Kirsch–Mitzenmacher), sau khi thêm ``n`` phần tử xác suất một
bit cố định còn bằng 0 xấp xỉ ``e^{-kn/m}``, nên

    p(m, k, n) = (1 - e^{-kn/m})^k,

và với ``m`` cố định, ``k`` tối ưu là ``(m/n) ln 2``. Double hashing chỉ dùng
2 giá trị băm (``h1``, ``h2``) để sinh ``k`` chỉ số ``(h1 + i·h2) mod m``;
Kirsch & Mitzenmacher (2006) chỉ ra rằng thay vì cần ``k`` hàm băm độc lập,
chỉ cần ``O(k)`` bit ngẫu nhiên (2 giá trị băm) là đủ để đạt cùng tiệm cận
FPR. Tuy nhiên đây là kết quả **tiệm cận** (khi ``m`` rất lớn so với ``k``):
với ``m`` nhỏ, các chỉ số trong cùng một lần băm có tương quan (cấp số cộng)
và có thể trùng nhau, khiến FPR thực tế lệch khỏi công thức lý tưởng; vì vậy
thực nghiệm N3 đo FPR trực tiếp trên tập non-member tách rời thay vì chỉ tin
công thức. Chi tiết thêm ở ``docs/bloom.md``.

5. Định dạng file nhị phân ``PAFL`` (version 1, little-endian)
--------------------------------------------------------------
Header cố định 32 byte, sau đó là payload ``ceil(m_bits / 8)`` byte::

    offset  size  field      kiểu        ghi chú
    0       4     magic      char[4]     b"PAFL" (50 41 46 4C)
    4       2     version    uint16 LE   1
    6       2     hash_id    uint16 LE   1 = SHA-256 + double hashing
    8       4     k_hashes   uint32 LE   số hàm băm k (≥ 1)
    12      8     m_bits     uint64 LE   số bit của bộ lọc (≥ 1)
    20      8     n_items    uint64 LE   số lượt add() (gồm cả trùng lặp)
    28      4     crc32      uint32 LE   CRC-32 IEEE (zlib.crc32) của
                                         header[0:28] nối payload[32:]
    32      ...   bits       byte[]      ceil(m_bits / 8) byte, LSB-first

File phải có kích thước **đúng bằng** ``32 + ceil(m_bits / 8)`` byte; CRC-32
dùng đa thức 0xEDB88320 (giống ``zlib.crc32``/PNG/zip). Khi đọc, mọi lỗi
định dạng hoặc sai CRC đều ném :class:`BloomFormatError`.
"""
from __future__ import annotations

import hashlib
import math
import os
import struct
import tempfile
import zlib
from fractions import Fraction
from pathlib import Path
from typing import Iterable, Union

__all__ = [
    "BloomFilter",
    "BloomFormatError",
    "DEFAULT_MAX_BYTES",
    "DEFAULT_RESERVE_RATIO",
    "DESIGN_N",
    "FORMAT_VERSION",
    "HASH_SHA256_DOUBLE",
    "HEADER_SIZE",
    "MAGIC",
    "bloom_indices",
    "hash_pair",
    "optimal_k",
    "optimal_params",
    "theoretical_fpr",
]

Item = Union[str, bytes, bytearray, memoryview]

MAGIC = b"PAFL"
FORMAT_VERSION = 1
HASH_SHA256_DOUBLE = 1
SUPPORTED_HASH_IDS = (HASH_SHA256_DOUBLE,)
HEADER_SIZE = 32

#: Ngân sách kích thước file mặc định cho N3 (20 MB thập phân).
DEFAULT_MAX_BYTES = 20_000_000
#: Số phần tử thiết kế của N3.
DESIGN_N = 10_000_000
#: Tỉ lệ ngân sách giữ lại làm dự phòng (5% của 20 MB = 1 MB).
DEFAULT_RESERVE_RATIO = 0.05

# magic, version, hash_id, k_hashes, m_bits, n_items, crc32  (4+2+2+4+8+8+4)
_HEADER_STRUCT = struct.Struct("<4sHHIQQI")
# Phần đầu header không gồm crc32 (28 byte) — dùng để tính/kiểm tra CRC.
_HEADER_PREFIX_STRUCT = struct.Struct("<4sHHIQQ")
_U32_STRUCT = struct.Struct("<I")
_U64_MAX = (1 << 64) - 1
_U32_MAX = (1 << 32) - 1
_U32_PAIR_BE = struct.Struct(">II")
_LN2 = math.log(2.0)


class BloomFormatError(ValueError):
    """File/byte PAFL sai định dạng, sai phiên bản, sai kích thước hoặc sai CRC-32."""


# ---------------------------------------------------------------------------
# Kiểm tra tham số
# ---------------------------------------------------------------------------

def _require_int(name: str, value, minimum: int | None = None, maximum: int | None = None) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} phải là số nguyên, nhận {value!r}")
    if minimum is not None and value < minimum:
        raise ValueError(f"{name} phải ≥ {minimum}, nhận {value}")
    if maximum is not None and value > maximum:
        raise ValueError(f"{name} phải ≤ {maximum}, nhận {value}")
    return value


def _as_bytes(item: Item) -> bytes:
    """Chuẩn hoá đầu vào: ``str`` → UTF-8; bytes-like → byte thô (không đổi)."""
    if isinstance(item, str):
        return item.encode("utf-8")
    if isinstance(item, bytes):
        return item
    if isinstance(item, (bytearray, memoryview)):
        return bytes(item)
    raise TypeError(f"item phải là str (UTF-8) hoặc bytes-like, nhận {type(item).__name__}")


# ---------------------------------------------------------------------------
# Tham số tối ưu và FPR lý thuyết
# ---------------------------------------------------------------------------

def optimal_params(
    n_items: int,
    max_bytes: int = DEFAULT_MAX_BYTES,
    *,
    reserve_ratio: float | Fraction = DEFAULT_RESERVE_RATIO,
    header_bytes: int = HEADER_SIZE,
) -> tuple[int, int]:
    """Chọn ``(m_bits, k_hashes)`` tối ưu cho ``n_items`` trong ngân sách ``max_bytes``.

    Quy tắc (tất định, khớp thông số thiết kế N3):

    1. Giữ lại ``reserve_ratio`` (mặc định 5%) của ``max_bytes`` làm khoảng dự
       phòng cho header/metadata/phần mở rộng: ``usable_bytes =
       floor(max_bytes * (1 - reserve_ratio))``. Dùng số học phân số chính xác
       nên ``0.05`` không gây lỗi làm tròn dấu phẩy động.
    2. Vùng payload không được vượt quá ``max_bytes - header_bytes``:
       ``payload_bytes = min(usable_bytes, max_bytes - header_bytes)``.
       Nhờ vậy tổng kích thước file luôn ``≤ max_bytes`` kể cả ngân sách nhỏ.
    3. ``m_bits = 8 * payload_bytes`` (luôn chia hết cho 8) và
       ``k_hashes = max(1, floor((m_bits / n_items) * ln 2 + 0.5))``.

    Với ``n_items = 10_000_000``, ``max_bytes = 20_000_000``,
    ``reserve_ratio = 0.05``: ``m_bits = 152_000_000`` (19_000_000 byte) và
    ``k_hashes = 11``; file đầy đủ là 32 + 19_000_000 = 19_000_032 byte.

    Ném ``ValueError`` nếu tham số không hợp lệ hoặc ngân sách không đủ chứa
    header và ít nhất 1 byte payload.
    """
    _require_int("n_items", n_items, minimum=1)
    _require_int("max_bytes", max_bytes, minimum=1)
    _require_int("header_bytes", header_bytes, minimum=0)
    if isinstance(reserve_ratio, bool) or not isinstance(reserve_ratio, (int, float, Fraction)):
        raise ValueError(f"reserve_ratio phải là số trong [0, 1), nhận {reserve_ratio!r}")
    try:
        reserve = reserve_ratio if isinstance(reserve_ratio, Fraction) else Fraction(str(reserve_ratio))
    except (ValueError, ZeroDivisionError) as exc:
        raise ValueError(f"reserve_ratio không hợp lệ: {reserve_ratio!r}") from exc
    if not 0 <= reserve < 1:
        raise ValueError(f"reserve_ratio phải nằm trong [0, 1), nhận {reserve_ratio!r}")

    # floor(max_bytes * (1 - reserve)) bằng số học nguyên chính xác.
    keep_num = reserve.denominator - reserve.numerator
    usable_bytes = (max_bytes * keep_num) // reserve.denominator
    payload_cap = max_bytes - header_bytes
    payload_bytes = min(usable_bytes, payload_cap)
    if payload_bytes < 1:
        raise ValueError(
            f"max_bytes={max_bytes} quá nhỏ: cần > {header_bytes} byte để chứa header và payload"
        )

    m_bits = payload_bytes * 8
    return m_bits, optimal_k(m_bits, n_items)


def optimal_k(m_bits: int, n_items: int) -> int:
    """Số hàm băm tối ưu ``max(1, floor((m/n) ln 2 + 0.5))`` (làm tròn nửa lên)."""
    _require_int("m_bits", m_bits, minimum=1)
    _require_int("n_items", n_items, minimum=1)
    k = math.floor((m_bits / n_items) * _LN2 + 0.5)
    return max(1, k)


def theoretical_fpr(m_bits: int, k_hashes: int, n_items: int) -> float:
    """FPR lý thuyết ``(1 - e^{-k n / m})^k`` của Bloom filter ``m`` bit, ``k`` hàm băm, ``n`` phần tử.

    Đây là xác suất một phần tử **không thuộc tập** bị báo nhầm (dương tính
    giả) dưới giả thiết ``k`` hàm băm độc lập ngẫu nhiên đều (hoặc double
    hashing theo Kirsch–Mitzenmacher, xem docstring module). ``n_items = 0``
    cho ``0.0``. Dùng ``-expm1(-x)`` để tránh mất độ chính xác khi ``x`` nhỏ.
    """
    _require_int("m_bits", m_bits, minimum=1)
    _require_int("k_hashes", k_hashes, minimum=1)
    _require_int("n_items", n_items, minimum=0)
    if n_items == 0:
        return 0.0
    prob_zero = -math.expm1(-(k_hashes * n_items) / m_bits)
    return min(1.0, max(0.0, prob_zero)) ** k_hashes


# ---------------------------------------------------------------------------
# Hàm băm đồng nhất Python ↔ JS/TS (hash_id = 1)
# ---------------------------------------------------------------------------

def hash_pair(item: Item) -> tuple[int, int]:
    """Trả về ``(h1, h2)`` theo đặc tả ``hash_id = 1``.

    ``h1 = uint32_be(SHA-256(data)[0:4])``, ``h2 = uint32_be(SHA-256(data)[4:8]) | 1``.
    ``data`` là UTF-8 của ``str`` hoặc byte thô của bytes-like.
    """
    digest = hashlib.sha256(_as_bytes(item)).digest()
    h1, h2 = _U32_PAIR_BE.unpack_from(digest)
    return h1, (h2 | 1) & _U32_MAX


def bloom_indices(item: Item, m_bits: int, k_hashes: int) -> tuple[int, ...]:
    """Tuple ``k`` chỉ số bit ``(h1 + i*h2) mod m`` (``i = 0..k-1``) của ``item``.

    Tiện cho kiểm thử/đối chiếu; lớp :class:`BloomFilter` tính chỉ số trực
    tiếp trong vòng lặp để tránh cấp phát tuple mỗi lần tra cứu.
    """
    _require_int("m_bits", m_bits, minimum=1)
    _require_int("k_hashes", k_hashes, minimum=1)
    h1, h2 = hash_pair(item)
    idx = h1 % m_bits
    step = h2 % m_bits
    out = []
    for _ in range(k_hashes):
        out.append(idx)
        idx += step
        if idx >= m_bits:
            idx -= m_bits
    return tuple(out)


# ---------------------------------------------------------------------------
# Bộ lọc Bloom
# ---------------------------------------------------------------------------

class BloomFilter:
    """Bộ lọc Bloom tĩnh trên ``bytearray`` với hàm băm ``hash_id = 1``.

    Tham số:
    - ``m_bits``: số bit (≥ 1); payload dài ``ceil(m_bits / 8)`` byte.
    - ``k_hashes``: số hàm băm (≥ 1) sinh bởi double hashing.
    - ``n_items``: số lượt ``add()`` đã thực hiện (ghi vào header ``PAFL``).
    - ``hash_id``: định danh hàm băm; hiện chỉ hỗ trợ ``1``.

    Ví dụ::

        bloom = BloomFilter.for_capacity(10_000_000, 20_000_000)
        bloom.add("password")
        assert "password" in bloom
        bloom.save("data/raw/bloom.bin")
        loaded = BloomFilter.load("data/raw/bloom.bin")

    Ghi chú: ``add``/``in`` nhận ``str`` (băm UTF-8) hoặc ``bytes``/``bytearray``/
    ``memoryview`` (băm byte thô). Không chuẩn hoá hoa/thường hay Unicode.
    """

    __slots__ = ("m_bits", "k_hashes", "hash_id", "n_items", "_bits")

    def __init__(
        self,
        m_bits: int,
        k_hashes: int,
        *,
        n_items: int = 0,
        hash_id: int = HASH_SHA256_DOUBLE,
    ) -> None:
        _require_int("m_bits", m_bits, minimum=1, maximum=_U64_MAX)
        _require_int("k_hashes", k_hashes, minimum=1, maximum=_U32_MAX)
        _require_int("n_items", n_items, minimum=0, maximum=_U64_MAX)
        _require_int("hash_id", hash_id, minimum=0)
        if hash_id not in SUPPORTED_HASH_IDS:
            raise ValueError(f"hash_id không được hỗ trợ: {hash_id} (hỗ trợ: {SUPPORTED_HASH_IDS})")
        self.m_bits = m_bits
        self.k_hashes = k_hashes
        self.hash_id = hash_id
        self.n_items = n_items
        self._bits = bytearray((m_bits + 7) // 8)

    # -- Khởi tạo theo ngân sách -------------------------------------------------

    @classmethod
    def for_capacity(
        cls,
        n_items: int,
        max_bytes: int = DEFAULT_MAX_BYTES,
        *,
        reserve_ratio: float | Fraction = DEFAULT_RESERVE_RATIO,
        hash_id: int = HASH_SHA256_DOUBLE,
    ) -> "BloomFilter":
        """Tạo bộ lọc rỗng với ``(m, k) = optimal_params(n_items, max_bytes, ...)``."""
        m_bits, k_hashes = optimal_params(n_items, max_bytes, reserve_ratio=reserve_ratio)
        return cls(m_bits, k_hashes, n_items=0, hash_id=hash_id)

    # -- Thuộc tính ---------------------------------------------------------------

    @property
    def payload_bytes(self) -> int:
        """Số byte của mảng bit: ``ceil(m_bits / 8)``."""
        return (self.m_bits + 7) // 8

    @property
    def size_bytes(self) -> int:
        """Tổng kích thước file PAFL: ``32 + ceil(m_bits / 8)``."""
        return HEADER_SIZE + self.payload_bytes

    def __len__(self) -> int:
        """Số lượt ``add()`` đã thực hiện (``n_items``)."""
        return self.n_items

    def __repr__(self) -> str:
        return (
            f"BloomFilter(m_bits={self.m_bits}, k_hashes={self.k_hashes}, "
            f"n_items={self.n_items}, hash_id={self.hash_id}, size_bytes={self.size_bytes})"
        )

    # -- Thêm / tra cứu -----------------------------------------------------------

    def add(self, item: Item) -> bool:
        """Thêm ``item`` vào bộ lọc (bật ``k`` bit) và tăng ``n_items`` lên 1.

        Trả về ``True`` nếu có ít nhất một bit chuyển từ 0 sang 1 (chắc chắn
        ``item`` chưa từng được thêm trước đó), ``False`` nếu mọi bit đích đã
        bằng 1 (``item`` có thể đã có hoặc là dương tính giả).
        """
        # _as_bytes trước để báo TypeError trước khi thay đổi n_items.
        h1, h2 = hash_pair(item)
        bits = self._bits
        m_bits = self.m_bits
        idx = h1 % m_bits
        step = h2 % m_bits
        changed = False
        for _ in range(self.k_hashes):
            byte_index = idx >> 3
            mask = 1 << (idx & 7)
            if not bits[byte_index] & mask:
                bits[byte_index] |= mask
                changed = True
            idx += step
            if idx >= m_bits:
                idx -= m_bits
        self.n_items += 1
        return changed

    def add_many(self, items: Iterable[Item]) -> int:
        """Thêm lần lượt mọi phần tử trong ``items``; trả về số phần tử làm đổi bit."""
        add = self.add
        return sum(1 for item in items if add(item))

    def __contains__(self, item: Item) -> bool:
        """Trả về ``True`` nếu mọi bit đích đều bằng 1 (thành viên hoặc dương tính giả).

        Không bao giờ trả ``False`` với phần tử đã được thêm (0 âm tính giả).
        """
        h1, h2 = hash_pair(item)
        bits = self._bits
        m_bits = self.m_bits
        idx = h1 % m_bits
        step = h2 % m_bits
        for _ in range(self.k_hashes):
            if not (bits[idx >> 3] >> (idx & 7)) & 1:
                return False
            idx += step
            if idx >= m_bits:
                idx -= m_bits
        return True

    # -- Thống kê -----------------------------------------------------------------

    def bit_count(self) -> int:
        """Số bit đang bằng 1 (bỏ qua các bit đệm ≥ ``m_bits``)."""
        extra = self.m_bits & 7
        if not extra:
            return sum(b.bit_count() for b in self._bits)
        last_mask = (1 << extra) - 1
        return sum(b.bit_count() for b in self._bits[:-1]) + (self._bits[-1] & last_mask).bit_count()

    def fill_ratio(self) -> float:
        """Tỉ lệ bit bằng 1: ``bit_count() / m_bits`` (kỳ vọng ``1 - e^{-kn/m}``)."""
        return self.bit_count() / self.m_bits

    def theoretical_fpr(self) -> float:
        """FPR lý thuyết :func:`theoretical_fpr` với ``(m, k, n_items)`` hiện tại."""
        return theoretical_fpr(self.m_bits, self.k_hashes, self.n_items)

    # -- Tuần tự hoá PAFL ---------------------------------------------------------

    def to_bytes(self) -> bytes:
        """Trả về ảnh nhị phân PAFL đầy đủ: header 32 byte + CRC-32 + payload."""
        prefix = _HEADER_PREFIX_STRUCT.pack(
            MAGIC, FORMAT_VERSION, self.hash_id, self.k_hashes, self.m_bits, self.n_items
        )
        crc = zlib.crc32(prefix)
        crc = zlib.crc32(self._bits, crc) & _U32_MAX
        return prefix + _U32_STRUCT.pack(crc) + bytes(self._bits)

    def save(self, path: str | os.PathLike[str]) -> None:
        """Ghi bộ lọc ra ``path`` theo định dạng PAFL (ghi nguyên tử qua file tạm)."""
        target = Path(path)
        data = self.to_bytes()
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(prefix=target.name + ".", suffix=".tmp", dir=str(target.parent))
        try:
            with os.fdopen(fd, "wb") as fh:
                fh.write(data)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp_name, target)
        except BaseException:
            try:
                os.unlink(tmp_name)
            except OSError:  # pragma: no cover - dọn dẹp tối đa
                pass
            raise

    @classmethod
    def from_bytes(cls, data: bytes | bytearray | memoryview) -> "BloomFilter":
        """Đọc và kiểm tra ảnh PAFL trong bộ nhớ; ném :class:`BloomFormatError` nếu hỏng."""
        if not isinstance(data, (bytes, bytearray, memoryview)):
            raise TypeError(f"data phải là bytes-like, nhận {type(data).__name__}")
        view = memoryview(data)
        if view.ndim != 1 or view.itemsize != 1:
            # memoryview của mảng nhiều chiều/kiểu khác: ép về bytes.
            view = memoryview(bytes(view))
        if len(view) < HEADER_SIZE:
            raise BloomFormatError(
                f"PAFL quá ngắn: {len(view)} byte < header {HEADER_SIZE} byte"
            )
        magic, version, hash_id, k_hashes, m_bits, n_items, crc_stored = _HEADER_STRUCT.unpack_from(view, 0)
        if magic != MAGIC:
            raise BloomFormatError(f"sai magic: {bytes(magic)!r} (mong đợi {MAGIC!r})")
        if version != FORMAT_VERSION:
            raise BloomFormatError(f"phiên bản PAFL không hỗ trợ: {version} (hỗ trợ: {FORMAT_VERSION})")
        if hash_id not in SUPPORTED_HASH_IDS:
            raise BloomFormatError(f"hash_id không hỗ trợ: {hash_id} (hỗ trợ: {SUPPORTED_HASH_IDS})")
        if k_hashes < 1:
            raise BloomFormatError(f"k_hashes phải ≥ 1, nhận {k_hashes}")
        if m_bits < 1:
            raise BloomFormatError(f"m_bits phải ≥ 1, nhận {m_bits}")
        payload_bytes = (m_bits + 7) // 8
        expected_size = HEADER_SIZE + payload_bytes
        if len(view) != expected_size:
            raise BloomFormatError(
                f"kích thước PAFL sai: {len(view)} byte, mong đợi {expected_size} byte "
                f"(32 header + {payload_bytes} payload cho m_bits={m_bits})"
            )
        # CRC-32 phủ header[0:28] rồi payload[32:] (bỏ qua chính trường crc32).
        crc = zlib.crc32(view[: HEADER_SIZE - 4])
        crc = zlib.crc32(view[HEADER_SIZE:], crc) & _U32_MAX
        if crc != crc_stored:
            raise BloomFormatError(
                f"sai CRC-32: lưu 0x{crc_stored:08x}, tính được 0x{crc:08x}"
            )
        bits = bytearray(view[HEADER_SIZE:])
        extra = m_bits & 7
        if extra:
            # Bit đệm ngoài vùng m_bits không bao giờ được dùng; chuẩn hoá về 0.
            bits[-1] &= (1 << extra) - 1
        obj = cls(m_bits, k_hashes, n_items=n_items, hash_id=hash_id)
        obj._bits = bits
        return obj

    @classmethod
    def load(cls, path: str | os.PathLike[str]) -> "BloomFilter":
        """Đọc file PAFL từ đĩa và kiểm tra toàn vẹn (magic, phiên bản, kích thước, CRC-32)."""
        return cls.from_bytes(Path(path).read_bytes())
