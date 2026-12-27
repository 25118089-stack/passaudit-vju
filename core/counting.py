"""Đếm mật khẩu bắt buộc đủ lớp ký tự bằng bù trừ (số nguyên lớn).

Quy ước:
- ``sigma = |Σ|`` là kích thước bảng chữ cái.
- ``req = [|C_0|, ..., |C_{m-1}|]`` là cỡ của các lớp ký tự đôi một rời nhau.
- ``N(ℓ)`` là số xâu độ dài ``ℓ`` có mặt ít nhất một ký tự của mỗi lớp.

Công thức bù trừ:
    N(ℓ) = Σ_{J ⊆ {0..m-1}} (-1)^{|J|} (|Σ| - Σ_{j∈J} |C_j|)^ℓ

Khi ``m > ℓ`` thì không thể chứa đủ ``m`` lớp khác rỗng trong xâu độ dài ``ℓ``,
nên ``N(ℓ) = 0``; tổng bù trừ vẫn cho đúng 0 do các số hạng triệt tiêu nhau.
"""
import math
from itertools import combinations

__all__ = [
    "CountStep",
    "CountSteps",
    "count_len",
    "count_len_steps",
    "count_policy",
    "policy_reduction",
    "entropy",
    "entropy_big",
    "format_duration",
]


class CountStep(dict):
    """Một nhóm số hạng bù trừ theo ``k = |J|``.

    Vừa truy cập được như ``dict`` (``k``, ``sign``, ``terms``, ``subtotal``),
    vừa cộng như số nguyên bằng ``subtotal`` để ``sum(count_len_steps(...))``
    trả về đúng ``N(ℓ)``.
    """

    __slots__ = ()

    @property
    def subtotal(self):
        return self["subtotal"]

    def __add__(self, other):
        return self["subtotal"] + other

    def __radd__(self, other):
        return other + self["subtotal"]

    def __int__(self):
        return self["subtotal"]


class CountSteps(list):
    """Danh sách các nhóm số hạng bù trừ kèm ``total`` và giải thích khả thi.

    - Lặp/đánh số như ``list`` các :class:`CountStep` (mỗi phần tử ứng với một
      ``k = |J|`` từ ``0`` đến ``m``).
    - ``steps.total`` là tổng cuối ``N(ℓ)`` (cũng có thể truy cập
      ``steps["total"]``).
    - ``sum(steps)`` cũng bằng ``total`` nhờ :meth:`CountStep.__radd__`.
    - ``steps.feasible`` / ``steps.explanation`` giải thích trường hợp ``m > ℓ``.
    """

    def __init__(self, steps, total, feasible=True, explanation=""):
        super().__init__(steps)
        self.total = total
        self.feasible = feasible
        self.explanation = explanation

    def __getitem__(self, key):
        if isinstance(key, str):
            if key in ("total", "feasible", "explanation"):
                return getattr(self, key)
            if key == "steps":
                return list(self)
            raise KeyError(key)
        return super().__getitem__(key)

    def as_dict(self):
        """Biểu diễn thuần JSON-serializable để API/UI hiển thị từng bước."""
        return {
            "steps": [dict(step) for step in self],
            "total": self.total,
            "feasible": self.feasible,
            "explanation": self.explanation,
        }


def _validate(sigma, req, length):
    if (
        length < 0
        or sigma < 0
        or any(c <= 0 for c in req)
        or sum(req) > sigma
    ):
        raise ValueError("Tham số không hợp lệ")


def _validate_range(lo, hi):
    if not 0 <= lo <= hi <= 128:
        raise ValueError("Cần 0 ≤ tối thiểu ≤ tối đa ≤ 128")


def count_len(sigma, req, l):
    """``N(l)``: sigma=|Σ|; req=cỡ các lớp bắt buộc (rời nhau); l=độ dài.

    Độ phức tạp ``O(2^m)`` số hạng. Nếu ``m > l`` thì ``N(l) = 0``.
    """
    _validate(sigma, req, l)
    if len(req) > l:
        return 0
    return sum(
        (-1) ** k * (sigma - sum(J)) ** l
        for k in range(len(req) + 1)
        for J in combinations(req, k)
    )


def count_len_steps(sigma, req, l):
    """Khai triển từng bước bù trừ của ``N(l)`` theo ``k = |J|``.

    Trả về :class:`CountSteps` gồm các :class:`CountStep` cho từng ``k``::

        {
          "k": k,
          "sign": (-1)^k,
          "terms": [
            {"indices": (j...), "classes": (|C_j|...), "excluded": Σ|C_j|,
             "base": |Σ| - Σ|C_j|, "value": (-1)^k * base^l},
            ...
          ],
          "subtotal": tổng các "value" của nhóm k,
        }

    Tổng cuối nằm ở ``steps.total`` (và ``sum(steps) == steps.total``).
    Nếu ``m > l``, ``steps.feasible`` là ``False``, ``total == 0`` và
    ``steps.explanation`` giải thích vì sao không khả thi.
    """
    _validate(sigma, req, l)
    req = list(req)
    m = len(req)
    steps = []
    total = 0
    for k in range(m + 1):
        sign = -1 if k % 2 else 1
        terms = []
        subtotal = 0
        for J in combinations(range(m), k):
            excluded = sum(req[j] for j in J)
            base = sigma - excluded
            value = sign * base ** l
            terms.append(
                {
                    "indices": J,
                    "classes": tuple(req[j] for j in J),
                    "excluded": excluded,
                    "base": base,
                    "value": value,
                }
            )
            subtotal += value
        steps.append(CountStep(k=k, sign=sign, terms=terms, subtotal=subtotal))
        total += subtotal
    feasible = m <= l
    if feasible:
        explanation = ""
    else:
        explanation = (
            f"Không khả thi: cần {m} lớp ký tự khác rỗng nhưng xâu chỉ dài {l}; "
            f"N({l}) = 0 và các số hạng bù trừ triệt tiêu nhau."
        )
    return CountSteps(steps, total, feasible=feasible, explanation=explanation)


def count_policy(sigma, req, lo, hi):
    """Tổng ``N(l)`` cho ``lo ≤ l ≤ hi`` (``0 ≤ lo ≤ hi ≤ 128``)."""
    _validate_range(lo, hi)
    return sum(count_len(sigma, req, l) for l in range(lo, hi + 1))


def policy_reduction(sigma, req, l=None, hi=None, *, lo=None):
    """Mức giảm số lượng do chính sách bắt buộc lớp ký tự.

    Gọi ``policy_reduction(sigma, req, l)`` cho một độ dài, hoặc
    ``policy_reduction(sigma, req, lo, hi)`` cho cả khoảng ``lo..hi``
    (cũng chấp nhận từ khóa ``l=`` / ``lo=``).

    Trả về ``dict`` gồm:
    - ``unrestricted``: ``|Σ|^l`` (hoặc tổng ``|Σ|^l`` trên khoảng);
    - ``restricted``: ``N(l)`` (hoặc tổng ``N(l)`` trên khoảng);
    - ``lost``: ``unrestricted - restricted``;
    - ``ratio``: ``lost / unrestricted`` (tỷ lệ giảm, ``0.0`` nếu mẫu số 0);
    - ``entropy_loss_bits``: ``log2(unrestricted) - log2(restricted)``; là
      ``None`` khi ``restricted == 0`` (không còn mật khẩu nào, entropy không
      xác định) và ``0.0`` khi cả hai đều bằng 0.

    Lưu ý: nếu ``m = len(req) > l`` thì ``N(l) = 0`` (không khả thi), do đó
    ``restricted = 0``, ``lost = unrestricted``, ``ratio = 1.0`` và
    ``entropy_loss_bits = None``.
    """
    if lo is not None:
        if l is not None:
            raise TypeError("Không truyền đồng thời cả l và lo")
        l = lo
    if l is None:
        raise TypeError("Thiếu độ dài l (hoặc lo)")
    if hi is None:
        _validate(sigma, req, l)
        if not 0 <= l <= 128:
            raise ValueError("Cần 0 ≤ độ dài ≤ 128")
        unrestricted = sigma ** l
        restricted = count_len(sigma, req, l)
    else:
        _validate_range(l, hi)
        _validate(sigma, req, l)
        unrestricted = sum(sigma ** n for n in range(l, hi + 1))
        restricted = sum(count_len(sigma, req, n) for n in range(l, hi + 1))

    lost = unrestricted - restricted
    if not unrestricted:
        ratio = 0.0
    elif unrestricted.bit_length() > 53:
        # Chia an toàn với số nguyên lớn: đưa cả tử và mẫu về ~53 bit đầu
        # để tránh OverflowError khi ép sang float.
        shift = unrestricted.bit_length() - 53
        den = unrestricted >> shift
        num = lost >> shift
        if num:
            ratio = num / den
        elif lost > 0:
            # lost dương nhưng quá nhỏ so với mẫu sau khi dịch: giữ tỷ lệ dương.
            ratio = 1.0 / den
        else:
            ratio = 0.0
    else:
        ratio = lost / unrestricted
    if restricted > 0:
        entropy_loss_bits = entropy_big(unrestricted) - entropy_big(restricted)
    elif unrestricted > 0:
        entropy_loss_bits = None
    else:
        entropy_loss_bits = 0.0
    return {
        "unrestricted": unrestricted,
        "restricted": restricted,
        "lost": lost,
        "ratio": ratio,
        "entropy_loss_bits": entropy_loss_bits,
    }


def entropy_big(n):
    """``log2(n)`` an toàn với số nguyên lớn (không ép cả ``n`` sang float).

    Trả về ``None`` nếu ``n ≤ 0``. Với số nguyên lớn, chỉ lấy 53 bit đầu của
    ``n`` rồi cộng phần mũ, tránh ``OverflowError`` của ``float(n)``.
    """
    if n <= 0:
        return None
    bits = n.bit_length()
    if bits <= 53:
        return math.log2(n)
    shift = bits - 53
    top = n >> shift
    return math.log2(top) + shift


def entropy(n):
    """Bit, giả thiết chọn đều; None nếu không có mật khẩu nào (``n ≤ 0``)."""
    return entropy_big(n)


_YEAR_SECONDS = 31_536_000  # 365 ngày


def _format_small(x):
    """Định dạng số thực nhỏ gọn, bỏ ``.00`` thừa."""
    if x == 0:
        return "0"
    if abs(x) >= 1:
        s = f"{x:.2f}".rstrip("0").rstrip(".")
    else:
        s = f"{x:.4f}".rstrip("0").rstrip(".")
    return s or "0"


def _format_big_sci(n):
    """Ký hiệu khoa học cho số nguyên không âm lớn mà không gọi ``str(n)``."""
    if n == 0:
        return "0"
    if n < 10 ** 15:
        return str(n)
    bits = n.bit_length()
    shift = bits - 53
    top = n >> shift
    log10n = math.log10(top) + shift * math.log10(2)
    exp = int(math.floor(log10n))
    mant = 10 ** (log10n - exp)
    if mant >= 10:
        mant /= 10
        exp += 1
    elif mant < 1:
        mant *= 10
        exp -= 1
    if round(mant, 2) >= 10:
        mant = 1.0
        exp += 1
    return f"{mant:.2f}×10^{exp}"


def format_duration(seconds):
    """Định dạng thời gian dò (giây) an toàn với số nguyên lớn.

    Nhận ``int`` hoặc ``float`` không âm. Với số nguyên khổng lồ (ví dụ
    ``10**400`` giây), không chuyển sang ``float`` mà dùng phép chia nguyên và
    ký hiệu khoa học, nên không bao giờ ``OverflowError``.
    """
    if isinstance(seconds, bool) or not isinstance(seconds, (int, float)):
        raise TypeError("Thời gian phải là số (int hoặc float)")
    if isinstance(seconds, float) and not math.isfinite(seconds):
        raise ValueError("Thời gian phải là số hữu hạn")
    if seconds < 0:
        raise ValueError("Thời gian không âm")

    if seconds == 0:
        return "0 giây"

    if isinstance(seconds, int):
        if seconds < 60:
            return f"{seconds} giây"
        if seconds < 3600:
            return f"{_format_small(seconds / 60)} phút"
        if seconds < 86_400:
            return f"{_format_small(seconds / 3600)} giờ"
        if seconds < _YEAR_SECONDS:
            return f"{_format_small(seconds / 86_400)} ngày"
        if seconds < 10 ** 15:
            return f"{_format_small(seconds / _YEAR_SECONDS)} năm"
        years = seconds // _YEAR_SECONDS
        return f"{_format_big_sci(years)} năm"

    # float hữu hạn, dương
    if seconds < 1e-4:
        return "< 0.0001 giây"
    if seconds < 60:
        return f"{_format_small(seconds)} giây"
    if seconds < 3600:
        return f"{_format_small(seconds / 60)} phút"
    if seconds < 86_400:
        return f"{_format_small(seconds / 3600)} giờ"
    if seconds < _YEAR_SECONDS:
        return f"{_format_small(seconds / 86_400)} ngày"
    return f"{_format_small(seconds / _YEAR_SECONDS)} năm"
